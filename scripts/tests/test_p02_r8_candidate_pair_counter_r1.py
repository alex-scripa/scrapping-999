from __future__ import annotations

from copy import deepcopy
import unittest
from unittest import mock

from scripts import p02_r8_research_export_r6 as r6
from scripts.p02_r8_candidate_pair_counter_r1 import (
    CountBudgetExceeded, CountBudgets, CountInputInvalid, CountWork, _Guard, _row_block_keys,
    count_blocked_pairs,
)


def synthetic_rows(n: int, *, block_size: int = 12, coordinates: bool = True) -> list[dict]:
    rows = []
    for i in range(n):
        block = i // block_size
        rows.append({
            "listing_id_internal": f"row-{i:06d}",
            "property_type": "HOUSE" if i % 13 == 0 else "APARTMENT",
            "offer_type": "SALE",
            "country_internal": "Moldova",
            "region_internal": "Chisinau",
            "street_internal": "Synthetic Street",
            "street_number_internal": str(block),
            "city_internal": f"City {i % 5}",
            "locality_internal": f"Locality {i % 7}",
            "district_internal": f"District {i % 3}",
            "latitude_internal": 47.01 + (i % 8) * 0.00008 if coordinates else None,
            "longitude_internal": 28.86 + (i % 8) * 0.00008 if coordinates else None,
            "total_area_m2": 60 + i % 5,
            "rooms": 2 if i % 4 else 3,
            "floor": 3 if i % 6 else 4,
            "linked_object_id_internal": f"object-{i // 9}" if i % 9 in (0, 1) else None,
        })
    return rows


def singleton_volume(n: int) -> list[dict]:
    rows = []
    for i in range(n):
        rows.append({
            "listing_id_internal": f"single-{i:06d}",
            "country_internal": "Moldova", "region_internal": "Chisinau",
            "street_internal": "Unique Street", "street_number_internal": str(i),
            "city_internal": f"City-{i}", "locality_internal": f"Locality-{i}",
            "district_internal": f"District-{i}",
            "latitude_internal": None, "longitude_internal": None,
        })
    return rows


def mixed_volume(dense_rows: int, total_rows: int) -> list[dict]:
    rows = []
    for i in range(total_rows):
        if i < dense_rows:
            number = "shared-dense-block"
            city, locality, district = "Shared City", "Shared Locality", "Shared District"
            lat, lon = 47.0101, 28.8601
        else:
            pair = (i - dense_rows) // 2
            number = f"sparse-pair-{pair}"
            city, locality, district = "Sparse City", "Sparse Locality", "Sparse District"
            lat = lon = None
        rows.append({
            "listing_id_internal": f"mixed-{i:06d}",
            "country_internal": "Moldova", "region_internal": "Chisinau",
            "street_internal": "Mixed Street", "street_number_internal": number,
            "city_internal": city, "locality_internal": locality, "district_internal": district,
            "latitude_internal": lat, "longitude_internal": lon,
        })
    return rows


class BudgetedPairCounterTests(unittest.TestCase):
    def setUp(self):
        self.budgets = CountBudgets()
        self.resident = lambda: 0

    def test_small_adversarial_blocker_union_matches_r6_without_reason_evaluation(self):
        rows = synthetic_rows(180, block_size=17)
        reference_metrics: dict[str, int] = {}
        r6.group_candidates(deepcopy(rows), reference_metrics)
        with mock.patch.object(r6, "_candidate_reason", side_effect=AssertionError("reason evaluation forbidden")):
            count, work = count_blocked_pairs(deepcopy(rows), budgets=self.budgets, resident_probe=self.resident)
        self.assertEqual(count, reference_metrics["unique_candidate_pairs"])
        self.assertTrue(work["exact_total"])

    def test_sparse_singletons_at_full_input_size_allocate_no_dense_masks(self):
        rows = singleton_volume(74_698)
        count, work = count_blocked_pairs(rows, budgets=self.budgets, resident_probe=self.resident)
        self.assertEqual(count, 0)
        self.assertEqual(work["source_rows"], 74_698)
        self.assertEqual(work["dense_postings"], 0)
        self.assertEqual(work["dense_bitmap_bytes"], 0)
        self.assertGreater(work["sparse_postings"], 200_000)

    def test_full_scan_polls_resource_guard_at_bounded_row_cadence(self):
        rows = singleton_volume(74_698)
        probes = 0
        def resident():
            nonlocal probes
            probes += 1
            return 0
        count, _ = count_blocked_pairs(rows, budgets=self.budgets, resident_probe=resident)
        self.assertEqual(count, 0)
        self.assertGreaterEqual(probes, 500)

    def test_block_key_phase_forces_rss_probe_every_configured_row_interval(self):
        rows = synthetic_rows(512)
        probes = 0
        def resident():
            nonlocal probes
            probes += 1
            return 0
        guard = _Guard(self.budgets, monotonic=lambda: 0.0, resident_probe=resident)
        _row_block_keys(rows, self.budgets, CountWork(), guard)
        # One forced entry probe plus one actual probe at each of 128-row boundaries.
        self.assertEqual(probes, 5)

    def test_dense_full_input_counts_pairs_exactly_with_four_dense_postings(self):
        rows = mixed_volume(74_698, 74_698)
        count, work = count_blocked_pairs(rows, budgets=self.budgets, resident_probe=self.resident)
        self.assertEqual(count, 74_698 * 74_697 // 2)
        self.assertEqual(work["dense_postings"], 4)
        self.assertLessEqual(work["dense_bitmap_bytes"], self.budgets.max_dense_bitmap_bytes)
        self.assertLessEqual(work["dense_word_bytes"], self.budgets.max_dense_word_bytes)

    def test_mixed_full_input_deduplicates_dense_and_sparse_overlaps(self):
        dense_n, total_n = 6_000, 74_698
        rows = mixed_volume(dense_n, total_n)
        remainder = total_n - dense_n
        expected = dense_n * (dense_n - 1) // 2 + remainder // 2
        count, work = count_blocked_pairs(rows, budgets=self.budgets, resident_probe=self.resident)
        self.assertEqual(count, expected)
        self.assertEqual(work["dense_postings"], 4)
        self.assertGreater(work["sparse_postings"], 0)

    def test_mixed_pair_union_matches_r6_on_adversarial_fixture(self):
        rows = mixed_volume(48, 128)
        reference_metrics: dict[str, int] = {}
        r6.group_candidates(deepcopy(rows), reference_metrics)
        count, _ = count_blocked_pairs(deepcopy(rows), budgets=self.budgets, resident_probe=self.resident)
        self.assertEqual(count, reference_metrics["unique_candidate_pairs"])

    def test_dense_sparse_overlap_membership_work_is_charged(self):
        rows = []
        for i in range(256):
            rows.append({
                "listing_id_internal": f"overlap-{i:04d}", "country_internal": "Moldova",
                "region_internal": "Chisinau", "street_internal": "Common Street",
                "street_number_internal": "1", "city_internal": "Dense City",
                "locality_internal": f"pair-{i // 2}", "district_internal": f"district-{i}",
                "latitude_internal": None, "longitude_internal": None,
            })
        count, work = count_blocked_pairs(rows, budgets=self.budgets, resident_probe=self.resident)
        self.assertEqual(count, 256 * 255 // 2)
        self.assertGreater(work["dense_sparse_overlap_checks"], 0)
        self.assertGreaterEqual(work["dense_word_bytes"],
                                work["dense_sparse_overlap_checks"] * __import__("sys").getsizeof(0))

    def test_budget_breach_returns_no_count_and_never_claims_exactness(self):
        rows = mixed_volume(32, 64)
        budgets = CountBudgets(dense_threshold=10_000, max_sparse_member_visits=1)
        with self.assertRaisesRegex(CountBudgetExceeded, "SPARSE_POSTING_WORK_BUDGET_EXCEEDED") as raised:
            count_blocked_pairs(rows, budgets=budgets, resident_probe=self.resident)
        self.assertFalse(hasattr(raised.exception, "candidate_pairs"))
        self.assertFalse(hasattr(raised.exception, "exact_total"))

    def test_dense_bitmap_word_budget_breach_fails_closed(self):
        budgets = CountBudgets(dense_threshold=2, max_dense_word_bytes=1)
        with self.assertRaisesRegex(CountBudgetExceeded, "DENSE_BITMAP_WORK_BUDGET_EXCEEDED"):
            count_blocked_pairs(mixed_volume(20, 40), budgets=budgets, resident_probe=self.resident)

    def test_deadline_memory_and_posting_guards_fail_closed(self):
        with self.assertRaisesRegex(CountBudgetExceeded, "COUNT_DEADLINE_EXCEEDED"):
            count_blocked_pairs(synthetic_rows(10), budgets=CountBudgets(max_count_seconds=0),
                                resident_probe=self.resident)
        with self.assertRaisesRegex(CountBudgetExceeded, "COUNT_MEMORY_BUDGET_EXCEEDED"):
            count_blocked_pairs(synthetic_rows(10), budgets=CountBudgets(max_resident_bytes=1),
                                resident_probe=lambda: 2)
        with self.assertRaisesRegex(CountBudgetExceeded, "POSTING_COUNT_BUDGET_EXCEEDED"):
            count_blocked_pairs(synthetic_rows(10), budgets=CountBudgets(max_postings=1),
                                resident_probe=self.resident)

    def test_duplicate_or_missing_listing_ids_fail_closed(self):
        rows = synthetic_rows(3)
        rows[1]["listing_id_internal"] = rows[0]["listing_id_internal"]
        with self.assertRaisesRegex(CountInputInvalid, "SOURCE_LISTING_IDS_INVALID"):
            count_blocked_pairs(rows, budgets=self.budgets, resident_probe=self.resident)


if __name__ == "__main__":
    unittest.main()
