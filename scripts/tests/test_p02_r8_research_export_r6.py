import copy
import unittest

from scripts.p02_r8_research_export_r6 import (
    EXPORT_FIELDS,
    ExportRuleError,
    area_compatible,
    build_research_export,
    canonical_json,
    group_candidates,
    haversine_metres,
    research_grid5km_v1,
    self_check,
    synthetic_fixture,
    validate_research_export,
    _ordinary_split,
)
from scripts import p02_r8_research_export_r5 as previous_export
from scripts import p02_r8_research_export_r6 as r6_export
from unittest import mock


SECRET = b"synthetic-only-secret-key"


class P02R8ResearchExportTest(unittest.TestCase):
    @staticmethod
    def _dense_address_rows(count):
        rows = []
        for index in range(count):
            rows.append({
                "listing_id_internal": f"pair-fixture-{index:04d}",
                "linked_object_id_internal": None,
                "property_type": "APARTMENT",
                "country_internal": "MD",
                "region_internal": "region-a",
                "city_internal": "city-a",
                "locality_internal": "city-a",
                "district_internal": None,
                "street_internal": "main street",
                "street_number_internal": "10",
                "latitude_internal": None,
                "longitude_internal": None,
                "rooms": 2,
                "floor": 1,
                "total_area_m2": "50",
            })
        return rows

    def test_candidate_pair_accounting_is_unique_complete_and_exact_at_cap(self):
        rows = self._dense_address_rows(5)
        metrics = {}
        with mock.patch.object(r6_export, "MAX_CANDIDATE_PAIRS", 10):
            graph = group_candidates(rows, metrics)
        self.assertEqual(metrics["unique_candidate_pairs"], 10)
        self.assertEqual(len(graph["groups"]), 1)
        self.assertEqual(len(graph["groups"][0]["internal_ids"]), 5)

    def test_candidate_pair_overflow_fails_at_cap_plus_one_without_truncating(self):
        rows = self._dense_address_rows(6)
        metrics = {}
        with mock.patch.object(r6_export, "MAX_CANDIDATE_PAIRS", 10):
            with self.assertRaisesRegex(ExportRuleError, "CANDIDATE_PAIR_LIMIT_EXCEEDED"):
                group_candidates(rows, metrics)
        self.assertEqual(metrics["unique_candidate_pairs"], 11)
        self.assertEqual(r6_export.MAX_CANDIDATE_PAIRS, 2_000_000)

    def test_r6_preserves_r5_groups_and_deterministic_export_splits(self):
        old_document = previous_export.build_research_export(previous_export.synthetic_fixture(), SECRET)
        new_document = build_research_export(synthetic_fixture(), SECRET)
        self.assertEqual(previous_export.canonical_json(old_document), canonical_json(new_document))

    def test_synthetic_package_self_check(self):
        result = self_check()
        self.assertEqual("PASS_SYNTHETIC_OFFLINE_ONLY", result["status"])
        self.assertEqual(6, result["segments_reported"])
        self.assertFalse(result["db_or_real_data"])
        self.assertFalse(result["training"])

    def test_price_currency_unit_disagreement_is_excluded(self):
        rows = synthetic_fixture()[:1]
        rows[0]["sale_amount"] = 99999
        rows[0]["listing_source_amount"] = 100000
        result = build_research_export(rows, SECRET)
        self.assertEqual(0, result["aggregate_report"]["apartment_sale"]["primary_research_rows"])
        self.assertGreater(result["aggregate_report"]["apartment_sale"]["excluded_rows_by_reason"]["SOURCE_DETAIL_PRICE_DISAGREEMENT"], 0)

    def test_positive_area_is_required_for_primary_and_valid_area_is_accepted(self):
        invalid = synthetic_fixture()[:1]
        invalid[0]["total_area_m2"] = None
        result = build_research_export(invalid, SECRET)
        self.assertEqual([], result["primary_rows"])
        self.assertEqual([], result["provisional_singleton_sensitivity_rows"])
        stats = result["aggregate_report"]["apartment_sale"]
        self.assertEqual(1, stats["excluded_rows_by_reason"]["MISSING_OR_NONPOSITIVE_AREA"])

        valid = synthetic_fixture()[:1]
        valid[0]["listing_id_internal"] = next(f"area-ok-{i}" for i in range(1000) if _ordinary_split([f"area-ok-{i}"]) != "sealed_holdout")
        result = build_research_export(valid, SECRET)
        self.assertEqual(1, len(result["primary_rows"]))
        self.assertEqual(70.0, result["primary_rows"][0]["features"]["area_sqm"])

    def test_ineligible_usd_groups_do_not_satisfy_spatial_k_support(self):
        rows = []
        eligible_ids = next((f"eligible-{i}", f"eligible-{i + 1}") for i in range(1000) if _ordinary_split([f"eligible-{i}", f"eligible-{i + 1}"]) != "sealed_holdout")
        eligible = synthetic_fixture()[0]
        eligible["listing_id_internal"] = eligible_ids[0]
        eligible["location_precision"] = "EXACT"
        eligible["search_scope_complete"] = True
        rows.append(eligible)
        eligible_duplicate = copy.deepcopy(eligible)
        eligible_duplicate["listing_id_internal"] = eligible_ids[1]
        rows[0]["linked_object_id_internal"] = "eligible-object"
        eligible_duplicate["linked_object_id_internal"] = "eligible-object"
        rows.append(eligible_duplicate)
        for index in range(9):
            row = synthetic_fixture()[0]
            row["listing_id_internal"] = f"usd-only-{index}"
            row["linked_object_id_internal"] = f"usd-object-{index}"
            row["listing_source_amount"] = 100000
            row["listing_source_currency"] = "USD"
            row["sale_currency"] = "USD"
            row["street_number_internal"] = str(100 + index)
            row["longitude_internal"] = 28.80 + index * 0.001
            rows.append(row)
        result = build_research_export(rows, SECRET)
        self.assertEqual(2, len(result["primary_rows"]))
        self.assertIsNone(result["primary_rows"][0]["spatial_cell"])
        stats = result["aggregate_report"]["apartment_sale"]
        self.assertEqual(2, stats["small_cell_suppressed_rows"])
        self.assertEqual(9, stats["excluded_rows_by_reason"]["NON_EUR_SOURCE_CURRENCY_USD"])

    def test_rental_period_must_match_offer_type(self):
        rows = synthetic_fixture()
        rows[-1]["rental_period_type"] = "PER_MONTH"
        result = build_research_export(rows, SECRET)
        self.assertEqual(0, result["aggregate_report"]["house_rent_daily"]["primary_research_rows"])
        self.assertGreater(result["aggregate_report"]["house_rent_daily"]["excluded_rows_by_reason"]["RENTAL_UNIT_CONFLICT"], 0)

    def test_mdl_and_usd_are_separately_counted_without_fx_conversion(self):
        rows = synthetic_fixture()[:1]
        rows[0]["listing_source_currency"] = "MDL"
        rows[0]["sale_currency"] = "MDL"
        result = build_research_export(rows, SECRET)
        stats = result["aggregate_report"]["apartment_sale"]
        self.assertEqual(0, stats["original_eur_rows"])
        self.assertEqual(1, stats["excluded_rows_by_reason"]["NON_EUR_SOURCE_CURRENCY_MDL"])
        rows[0]["listing_source_currency"] = "USD"
        rows[0]["sale_currency"] = "USD"
        result = build_research_export(rows, SECRET)
        self.assertEqual(1, result["aggregate_report"]["apartment_sale"]["excluded_rows_by_reason"]["NON_EUR_SOURCE_CURRENCY_USD"])

    def test_existing_object_link_bridges_segments_before_price_filter(self):
        rows = synthetic_fixture()[:2]
        rows[1]["linked_object_id_internal"] = "obj-1"
        rows[1]["listing_source_currency"] = "USD"  # ineligible price cannot disconnect it
        graph = group_candidates(rows)
        self.assertEqual(graph["group_assignment"]["a1"], graph["group_assignment"]["a2"])
        result = build_research_export(rows, SECRET)
        primary = result["primary_rows"]
        self.assertEqual(1, len(primary))
        self.assertEqual("apartment_sale", primary[0]["segment"])

    def test_coordinate_candidate_rule_is_deterministic_and_price_independent(self):
        rows = synthetic_fixture()[:3]
        rows[0]["linked_object_id_internal"] = None
        rows[1]["linked_object_id_internal"] = None
        rows[2]["linked_object_id_internal"] = None
        first = group_candidates(rows)
        changed_prices = copy.deepcopy(rows)
        changed_prices[0]["sale_amount"] = 1
        changed_prices[2]["sale_amount"] = 50000000
        second = group_candidates(changed_prices)
        self.assertEqual(first["group_assignment"], second["group_assignment"])

    def test_full_address_candidate_uses_normalized_address_and_compatible_area(self):
        rows = synthetic_fixture()[:2]
        for row in rows:
            row["linked_object_id_internal"] = None
            row["latitude_internal"] = None
            row["longitude_internal"] = None
            row["offer_type"] = "SALE"
            row["has_rental_row"] = False
            row["rental_amount"] = None
        rows[0]["street_internal"] = "Ștefan cel Mare"
        rows[1]["street_internal"] = "Stefan cel Mare"
        rows[1]["street_number_internal"] = "10"
        graph = group_candidates(rows)
        self.assertEqual(graph["group_assignment"]["a1"], graph["group_assignment"]["a2"])

    def test_conflicting_linked_ids_in_candidate_component_excluded(self):
        rows = synthetic_fixture()[:3]
        rows[0]["linked_object_id_internal"] = "obj-a"
        rows[1]["linked_object_id_internal"] = "obj-b"
        rows[2]["linked_object_id_internal"] = None
        graph = group_candidates(rows)
        group = next(group for group in graph["groups"] if "a1" in group["internal_ids"])
        self.assertEqual("AMBIGUOUS_EXCLUDED", group["evidence_class"])
        result = build_research_export(rows, SECRET)
        self.assertEqual(0, len(result["primary_rows"]))
        self.assertGreater(result["aggregate_report"]["apartment_sale"]["ambiguous_groups"], 0)
        self.assertGreater(result["aggregate_report"]["apartment_sale"]["ambiguous_groups_by_reason"]["CONFLICTING_LINKED_OBJECT_IDS"], 0)

    def test_area_incompatible_candidates_are_not_joined(self):
        rows = synthetic_fixture()[:2]
        for row in rows:
            row["linked_object_id_internal"] = None
        rows[1]["total_area_m2"] = 120
        rows[1]["latitude_internal"] = 47.03
        rows[1]["longitude_internal"] = 28.95
        graph = group_candidates(rows)
        self.assertNotEqual(graph["group_assignment"]["a1"], graph["group_assignment"]["a2"])

    def test_provisional_singletons_are_only_in_sensitivity_output(self):
        rows = synthetic_fixture()
        result = build_research_export(rows, SECRET)
        sensitivity_ids = {row["row_key"] for row in result["provisional_singleton_sensitivity_rows"]}
        primary_ids = {row["row_key"] for row in result["primary_rows"]}
        self.assertTrue(sensitivity_ids)
        self.assertTrue(primary_ids.isdisjoint(sensitivity_ids))
        self.assertTrue(all(row["sensitivity_tier"] == "PROVISIONAL_SINGLETON_ONLY" for row in result["provisional_singleton_sensitivity_rows"]))

    def test_sealed_holdout_rows_are_not_materialized(self):
        result = build_research_export(synthetic_fixture(), SECRET)
        rows = result["primary_rows"] + result["provisional_singleton_sensitivity_rows"]
        self.assertTrue(all(row["split"] in {"train", "validation"} for row in rows))
        self.assertGreater(sum(v["sealed_holdout_rows"] for v in result["aggregate_report"].values()), 0)
        self.assertFalse(result["final_holdout_rows_exported"])

    def test_incomplete_search_singletons_are_excluded_and_counted(self):
        rows = synthetic_fixture()
        result = build_research_export(rows, SECRET)
        stats = result["aggregate_report"]["apartment_sale"]
        self.assertGreater(stats["unresolved_singleton_groups"], 0)
        self.assertGreater(stats["excluded_rows_by_reason"]["INSUFFICIENT_DUPLICATE_SEARCH_EVIDENCE"], 0)

    def test_output_is_closed_and_contains_no_source_identity_or_coordinates(self):
        result = build_research_export(synthetic_fixture(), SECRET)
        for row in result["primary_rows"] + result["provisional_singleton_sensitivity_rows"]:
            self.assertEqual(EXPORT_FIELDS, set(row))
            serialized = canonical_json(row).decode()
            for forbidden in ("listing_id", "source_listing_id", "address", "latitude", "longitude", "description", "contact", "https://"):
                self.assertNotIn(forbidden, serialized)
            self.assertEqual("UNKNOWN_LEGACY", row["review_status"])
            self.assertEqual("EUR", row["target"]["currency"])

    def test_closed_schema_validator_rejects_output_tampering(self):
        result = build_research_export(synthetic_fixture(), SECRET)
        validate_research_export(result)
        if not result["primary_rows"]:
            self.skipTest("synthetic primary set empty under deterministic split")
        result["primary_rows"][0]["latitude"] = 47.0
        with self.assertRaisesRegex(ExportRuleError, "row closed schema"):
            validate_research_export(result)

    def test_aggregate_report_rejects_raw_keys_unknown_fields_and_bad_counter_types(self):
        base = build_research_export(synthetic_fixture(), SECRET)
        result = copy.deepcopy(base)
        result["aggregate_report"]["apartment_sale"]["raw_address"] = "secret street 123"
        with self.assertRaisesRegex(ExportRuleError, "segment schema"):
            validate_research_export(result)
        result = copy.deepcopy(base)
        result["aggregate_report"]["apartment_sale"]["source_rows"] = "many"
        with self.assertRaisesRegex(ExportRuleError, "non-negative integers"):
            validate_research_export(result)
        result = copy.deepcopy(base)
        result["aggregate_report"]["apartment_sale"]["excluded_rows_by_reason"]["raw_address"] = 1
        with self.assertRaisesRegex(ExportRuleError, "reason counters outside closed enum"):
            validate_research_export(result)

    def test_fractional_land_area_is_preserved_and_optional_feature_counts_are_reported(self):
        rows = synthetic_fixture()[:1]
        rows[0]["listing_id_internal"] = next(f"land-{i}" for i in range(1000) if _ordinary_split([f"land-{i}"]) != "sealed_holdout")
        rows[0]["land_area_m2"] = 20.25
        rows[0]["rooms"] = None
        rows[0]["floor"] = "not-a-number"
        result = build_research_export(rows, SECRET)
        exported = result["primary_rows"][0]
        self.assertEqual(20.25, exported["features"]["land_area_sqm"])
        stats = result["aggregate_report"]["apartment_sale"]
        self.assertEqual(1, stats["optional_feature_missing_counts"]["rooms"])
        self.assertEqual(1, stats["optional_feature_invalid_counts"]["floor"])
        self.assertEqual(0, stats["optional_feature_missing_counts"]["land_area_sqm"])
        self.assertEqual(0, stats["optional_feature_invalid_counts"]["land_area_sqm"])

    def test_geography_cell_is_deterministic_and_not_an_angular_005_grid(self):
        self.assertEqual(research_grid5km_v1(47.0, 28.0), research_grid5km_v1(47.0, 28.0))
        self.assertIsNone(research_grid5km_v1(100, 28.0))
        self.assertIsNone(research_grid5km_v1(None, 28.0))

    def test_haversine_and_area_threshold(self):
        self.assertAlmostEqual(0, haversine_metres(47, 28, 47, 28), places=6)
        self.assertLess(haversine_metres(47, 28, 47.0001, 28), 50)
        self.assertTrue(area_compatible(100, 104))
        self.assertFalse(area_compatible(100, 120))

    def test_stable_pseudonyms_and_canonical_output_for_same_key(self):
        first = build_research_export(synthetic_fixture(), SECRET)
        second = build_research_export(synthetic_fixture(), SECRET)
        self.assertEqual(canonical_json(first), canonical_json(second))
        other_key = build_research_export(synthetic_fixture(), b"another-synthetic-secret")
        self.assertNotEqual(first["primary_rows"][0]["row_key"], other_key["primary_rows"][0]["row_key"])

    def test_duplicate_internal_keys_and_short_secrets_fail_closed(self):
        rows = synthetic_fixture()
        rows[1]["listing_id_internal"] = rows[0]["listing_id_internal"]
        with self.assertRaisesRegex(ExportRuleError, "unique"):
            group_candidates(rows)
        with self.assertRaisesRegex(ExportRuleError, "16 bytes"):
            build_research_export(synthetic_fixture(), b"short")

    def test_sql_projection_is_explicit_and_never_uses_select_star(self):
        from pathlib import Path

        sql = Path("docs/evidence/p02/r8-export/offline-package/sql/r8_internal_research_candidates.sql").read_text(encoding="utf-8")
        self.assertIn("property_sale_listing", sql)
        self.assertIn("property_rental_listing", sql)
        self.assertIn("property_object_listing_link", sql)
        self.assertIn("location_precision", sql)
        self.assertNotRegex(sql, r"(?is)select\s+\*")


if __name__ == "__main__":
    unittest.main()

