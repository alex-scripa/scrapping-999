import copy
import math
import unittest

from scripts.p02_experiment_protocol import (
    ProtocolError,
    SEGMENTS,
    audit_rows,
    derive_eur_label,
    fit_train_only_segment_median,
    group_splits,
    metrics,
    model_features,
    paired_comparison,
    expected_fx_record_sha256,
    self_check,
    spatial_splits,
    synthetic_fixture,
    validate_rows,
)


class P02ExperimentProtocolTest(unittest.TestCase):
    def test_synthetic_self_check_covers_six_segments_and_seals_final_groups(self):
        result = self_check()
        self.assertEqual("PASS_SYNTHETIC_OFFLINE_ONLY", result["status"])
        self.assertEqual(6, len(result["segments"]))
        self.assertEqual(60, result["rows"])
        self.assertTrue(result["legacy_review_policy_checked"])

    def test_eur_label_uses_eur_amount_without_fx(self):
        row = {"source_amount": 120000, "source_currency": "EUR", "target_date": "2026-10-01"}
        self.assertEqual(120000.0, derive_eur_label(row))

    def test_mdl_label_requires_source_hash_and_validity_interval_covering_target(self):
        row = {
            "source_amount": 1000,
            "source_currency": "MDL",
            "fx_rate_to_eur": 0.05,
            "fx_rate_date": "2026-10-01",
            "fx_valid_through": "2026-10-05",
            "fx_source": "BNM_OFFICIAL_DAILY",
            "fx_record_sha256": expected_fx_record_sha256(0.05, "2026-10-01", "2026-10-05"),
            "target_date": "2026-10-02",
        }
        self.assertEqual(50.0, derive_eur_label(row))
        row["fx_rate_to_eur"] = 0.06
        self.assertIsNone(derive_eur_label(row))
        row["fx_rate_to_eur"] = 0.05
        row["target_date"] = "2026-10-06"
        self.assertIsNone(derive_eur_label(row))
        row["target_date"] = "2026-09-30"
        self.assertIsNone(derive_eur_label(row))

    def test_fx_without_provenance_or_with_future_rate_is_not_labelled(self):
        row = synthetic_fixture()[1]
        row["fx_record_sha256"] = None
        self.assertIsNone(derive_eur_label(row))
        row["fx_record_sha256"] = "a" * 64
        self.assertIsNone(derive_eur_label(row))
        row["fx_record_sha256"] = expected_fx_record_sha256(0.05, "2026-10-01", "2026-10-10")
        row["fx_rate_date"] = "2026-10-11"
        self.assertIsNone(derive_eur_label(row))

    def test_invalid_target_date_is_rejected_in_closed_schema_even_for_eur(self):
        rows = synthetic_fixture()
        rows[0]["target_date"] = "2026-99-99"
        with self.assertRaisesRegex(ProtocolError, "target_date"):
            validate_rows(rows)

    def test_nonfinite_target_and_feature_values_are_rejected(self):
        rows = synthetic_fixture()
        rows[0]["source_amount"] = float("nan")
        with self.assertRaisesRegex(ProtocolError, "source_amount"):
            validate_rows(rows)
        rows = synthetic_fixture()
        rows[0]["source_amount"] = 10**1000
        with self.assertRaisesRegex(ProtocolError, "source_amount"):
            validate_rows(rows)
        rows = synthetic_fixture()
        rows[0]["features"]["area_sqm"] = float("inf")
        with self.assertRaisesRegex(ProtocolError, "finite numeric"):
            validate_rows(rows)

    def test_closed_schema_rejects_extra_and_missing_fields(self):
        rows = synthetic_fixture()
        rows[0]["address"] = "synthetic"
        with self.assertRaisesRegex(ProtocolError, "closed schema"):
            validate_rows(rows)
        rows = synthetic_fixture()
        del rows[0]["review_status"]
        with self.assertRaisesRegex(ProtocolError, "closed schema"):
            validate_rows(rows)

    def test_nested_non_scalar_feature_value_is_rejected(self):
        rows = synthetic_fixture()
        rows[0]["features"]["area_sqm"] = {"contact": "synthetic"}
        with self.assertRaisesRegex(ProtocolError, "finite numeric"):
            validate_rows(rows)

    def test_unknown_feature_and_target_derived_feature_are_rejected(self):
        for feature in ("title", "price_per_sqm"):
            rows = synthetic_fixture()
            rows[0]["feature_names"].append(feature)
            rows[0]["features"][feature] = "synthetic"
            with self.assertRaisesRegex(ProtocolError, "non-allowlisted"):
                validate_rows(rows)

    def test_unknown_legacy_review_is_excluded_with_group_counts(self):
        rows = synthetic_fixture()
        rows[0]["review_status"] = "UNKNOWN_LEGACY"
        rows[0]["review_evidence_key"] = None
        report = audit_rows(rows)
        self.assertEqual(59, len(report["eligible_rows"]))
        seg = report["segment_report"][rows[0]["segment"]]
        self.assertEqual(1, seg["excluded_groups_unique"])
        self.assertEqual(1, seg["groups_wholly_excluded"])
        self.assertEqual(1, seg["excluded_groups_by_reason"]["REVIEW_UNKNOWN_LEGACY"])

    def test_absent_legacy_review_schema_maps_all_rows_to_excluded_unknown(self):
        rows = synthetic_fixture()
        for row in rows:
            row["review_status"] = "UNKNOWN_LEGACY"
            row["review_evidence_key"] = None
        report = audit_rows(rows)
        self.assertEqual([], report["eligible_rows"])
        for segment in SEGMENTS:
            stats = report["segment_report"][segment]
            self.assertEqual(0, stats["eligible_groups"])
            self.assertEqual(10, stats["groups_wholly_excluded"])

    def test_pending_and_unresolved_duplicate_candidates_are_excluded(self):
        rows = synthetic_fixture()
        rows[0]["review_status"] = "PENDING"
        rows[0]["review_evidence_key"] = None
        rows[1]["duplicate_status"] = "UNRESOLVED_CANDIDATE"
        rows[1]["duplicate_evidence_key"] = None
        report = audit_rows(rows)
        self.assertEqual(58, len(report["eligible_rows"]))
        stats = report["segment_report"][rows[0]["segment"]]
        self.assertEqual(2, stats["excluded_groups_unique"])
        self.assertEqual(1, stats["unresolved_duplicate_candidate_groups"])

    def test_group_review_and_duplicate_state_must_be_consistent(self):
        rows = synthetic_fixture()
        rows[1]["group_key"] = rows[0]["group_key"]
        rows[1]["review_status"] = "UNKNOWN_LEGACY"
        rows[1]["review_evidence_key"] = None
        with self.assertRaisesRegex(ProtocolError, "inconsistent review/duplicate"):
            audit_rows(rows)

    def test_group_split_is_deterministic_and_group_indivisible(self):
        rows = validate_rows(synthetic_fixture())
        first = group_splits(rows)
        self.assertEqual(first, group_splits(rows))
        extra = dict(rows[0], row_key="b" * 64)
        self.assertEqual(first[rows[0]["group_key"]], group_splits(rows + [extra])[rows[0]["group_key"]])

    def test_spatial_split_excludes_sealed_groups_and_accounts_for_bad_groups(self):
        rows = validate_rows(synthetic_fixture())[:4]
        assignments = {
            rows[0]["group_key"]: "locked_holdout",
            rows[1]["group_key"]: "train",
            rows[2]["group_key"]: "validation",
            rows[3]["group_key"]: "train",
        }
        rows[1]["spatial_cell"] = None
        rows[2]["spatial_cell"] = "C2"
        rows[3]["spatial_cell"] = "C3"
        rows.append(dict(rows[3], row_key="c" * 64, spatial_cell="C4"))
        result = spatial_splits(rows, assignments)
        self.assertNotIn(rows[0]["group_key"], result["assignments"])
        self.assertEqual(1, result["excluded_groups_by_reason"]["SEALED_ORDINARY_HOLDOUT"])
        self.assertEqual(1, result["excluded_groups_by_reason"]["MISSING_SPATIAL_CELL"])
        self.assertEqual(1, result["excluded_groups_by_reason"]["MULTIPLE_SPATIAL_CELLS"])
        self.assertEqual(3, result["excluded_groups_unique"])

    def test_spatial_split_requires_assignment_for_every_group(self):
        rows = validate_rows(synthetic_fixture())
        with self.assertRaisesRegex(ProtocolError, "missing an eligible group"):
            spatial_splits(rows, {})

    def test_train_only_baseline_predictions_do_not_depend_on_eval_targets(self):
        rows = validate_rows(synthetic_fixture())
        splits = group_splits(rows)
        train = [row for row in rows if splits[row["group_key"]] == "train"]
        evaluation = [row for row in rows if splits[row["group_key"]] == "validation"]
        if not evaluation:
            self.skipTest("deterministic synthetic fixture produced no validation rows")
        predicted_before = fit_train_only_segment_median(train, evaluation)
        mutated = copy.deepcopy(evaluation)
        for row in mutated:
            row["target_eur"] = float("nan")
            row["source_amount"] = float("inf")
        predicted_after = fit_train_only_segment_median(train, mutated)
        self.assertEqual(predicted_before, predicted_after)

    def test_baseline_rejects_train_eval_group_overlap(self):
        rows = validate_rows(synthetic_fixture())
        with self.assertRaisesRegex(ProtocolError, "groups overlap"):
            fit_train_only_segment_median(rows[:2], [dict(rows[0])])

    def test_model_feature_projection_excludes_target_and_respects_ablation(self):
        row = validate_rows(synthetic_fixture())[0]
        row["target_eur"] = 123456
        no_geo = model_features(row)
        with_geo = model_features(row, include_geo=True)
        self.assertEqual({"area_sqm", "rooms"}, set(no_geo))
        self.assertIn("district_code", with_geo)
        self.assertNotIn("target_eur", no_geo)

    def test_metrics_reject_nan_and_inf_targets_or_predictions(self):
        for actual, predicted in (([float("nan")], [1]), ([1], [float("nan")]), ([1], [float("inf")])):
            with self.assertRaises(ProtocolError):
                metrics(actual, predicted)

    def test_metrics_are_finite_and_paired_comparison_requires_same_rows(self):
        result = metrics([100, 200], [110, 180])
        self.assertTrue(all(math.isfinite(value) for value in result.values()))
        paired = paired_comparison(["r1", "r2"], ["r1", "r2"], [100, 200], [110, 180], [105, 190])
        self.assertEqual(2, paired["paired_rows"])
        with self.assertRaisesRegex(ProtocolError, "same ordered"):
            paired_comparison(["r1", "r2"], ["r2", "r1"], [100, 200], [110, 180], [105, 190])

    def test_all_six_segments_remain_explicit_strata(self):
        self.assertEqual(6, len(SEGMENTS))


if __name__ == "__main__":
    unittest.main()
