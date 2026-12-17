"""Unit tests for segment-aware training helpers, run pruning and comparables (no database, no training)."""
import datetime as dt
import math
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import p02_predictor as predictor  # noqa: E402
import p02_trainer as trainer  # noqa: E402
import p02_v2_train as v2  # noqa: E402


def row(key, group, lat, lon, area, rooms, price, day=1, active="t"):
    return {"row_key": str(key), "group": group, "latitude": str(lat), "longitude": str(lon),
            "total_area_m2": str(area), "rooms": str(rooms), "target_eur": str(price), "floor": "", "floors_total": "",
            "is_active": active, "_first_seen": dt.datetime(2026, 12, day, tzinfo=dt.timezone.utc)}


class SegmentFiltersTest(unittest.TestCase):
    def test_rent_prices_pass_rent_filters_but_not_sale_filters(self):
        rent = {"target_eur": "550", "total_area_m2": "55", "rooms": "2", "floor": "3", "floors_total": "9",
                "latitude": "47.0", "longitude": "28.8", "first_seen_at": "2026-12-01 10:00:00+00"}
        kept, _ = v2.clean([dict(rent)], "P02_APARTMENT_RENT_MONTHLY")
        self.assertEqual(len(kept), 1)
        kept, reasons = v2.clean([dict(rent)], "P02_APARTMENT_SALE")
        self.assertEqual(kept, [])
        self.assertIn("price_outside_5000_1500000", reasons)

    def test_house_model_uses_land_area(self):
        self.assertIn("land_area_m2", v2.SEGMENTS["P02_HOUSE_SALE"]["numeric"])
        self.assertNotIn("land_area_m2", v2.SEGMENTS["P02_APARTMENT_SALE"]["numeric"])

    def test_apartment_sale_keeps_study_band_names(self):
        y = np.array([50_000, 100_000, 150_000, 200_000])
        self.assertEqual(list(v2.band_masks(y, (60_000, 120_000, 180_000))),
                         ["below_60k", "60k_120k", "120k_180k", "at_least_180k"])
        rent = v2.band_masks(np.array([300, 800]), (400, 700, 1_000))
        self.assertEqual(list(rent), ["0_400", "400_700", "700_1000", "1000_inf"])
        self.assertTrue(rent["0_400"][0] and rent["700_1000"][1])


class HouseFeaturesTest(unittest.TestCase):
    def test_distance_to_the_capital_and_utilities_enter_the_house_matrix(self):
        seg = v2.SEGMENTS["P02_HOUSE_SALE"]
        r = row(1, "a", 47.0245, 28.8323 + 10 / 75.9, 120, 4, 90_000)
        r.update({"gas_supply": "Газифицирован", "water_supply_type": "", "sewerage_type": "Есть канализация",
                  "land_area_m2": "600"})
        x, cats, names = v2.matrix([r], "full", numeric=seg["numeric"], categorical=seg["categorical"])
        self.assertAlmostEqual(x[0][names.index("dist_center_km")], 10.0, places=6)
        self.assertEqual(x[0][names.index("gas_supply")], "газифицирован")
        self.assertEqual(x[0][names.index("water_supply_type")], "__missing__")
        self.assertIn(names.index("sewerage_type"), cats)
        self.assertNotIn(names.index("dist_center_km"), cats)

    def test_apartment_matrix_is_unchanged(self):
        r = row(1, "a", 47.0, 28.8, 57, 2, 90_000)
        _, _, names = v2.matrix([r], "full")
        self.assertNotIn("gas_supply", names)
        self.assertNotIn("dist_center_km", names)


class PruneTest(unittest.TestCase):
    def test_active_and_recent_runs_keep_files(self):
        runs = [(9, False, "SUCCEEDED"), (8, False, "FAILED"), (7, True, "SUCCEEDED"),
                (6, False, "SUCCEEDED"), (5, False, "SUCCEEDED"), (4, False, "SUCCEEDED")]
        drop_data, drop_all = trainer.prune_plan(runs, keep_models=2)
        self.assertEqual(drop_data, [6])          # newest run (9) keeps its dataset, the champion keeps everything
        self.assertEqual(drop_all, [8, 5, 4])     # failed runs and runs beyond the newest two successful ones


class ComparablesTest(unittest.TestCase):
    def make(self, rows):
        segment = predictor.Segment.__new__(predictor.Segment)
        segment.key = "P02_APARTMENT_SALE"
        segment.active = rows
        segment.active_xy, _ = v2.coords(rows)
        return segment

    def test_repeats_of_one_unit_collapse_to_the_newest_and_own_unit_is_excluded(self):
        rows = [row(1, "a", 47.0, 28.8, 57, 2, 100_000, day=1), row(2, "a", 47.0, 28.8, 57, 2, 95_000, day=5),
                row(3, "b", 47.001, 28.8, 60, 2, 110_000), row(4, "own", 47.0, 28.8, 57, 2, 90_000),
                row(5, "c", 47.0, 28.8, 120, 4, 200_000), row(6, "d", 47.002, 28.8, 55, 2, 99_000),
                row(7, "e", 47.003, 28.8, 58, 2, 101_000), row(8, "f", 47.004, 28.8, 56, 2, 102_000)]
        query = {"group": "own", "latitude": "47.0", "longitude": "28.8", "rooms": "2"}
        found, widened = self.make(rows).comparables(query, 57.0)
        self.assertFalse(widened)
        ids = [c["listing_id"] for c in found]
        self.assertEqual(ids[0], 2)               # newest listing of unit a, with both listings counted
        self.assertEqual(found[0]["unit_listings"], 2)
        self.assertNotIn(1, ids)
        self.assertNotIn(4, ids)                  # the checked unit itself
        self.assertNotIn(5, ids)                  # 4 rooms, 120 m²

    def test_too_few_close_matches_widen_the_search(self):
        rows = [row(1, "a", 47.0, 28.8, 70, 3, 100_000), row(2, "b", 47.02, 28.8, 57, 2, 90_000)]
        found, widened = self.make(rows).comparables({"group": "q", "latitude": "47.0", "longitude": "28.8",
                                                      "rooms": "2"}, 57.0)
        self.assertTrue(widened)
        self.assertEqual(sorted(c["listing_id"] for c in found), [1, 2])

    def test_no_point_no_comparables(self):
        self.assertEqual(self.make([row(1, "a", 47.0, 28.8, 57, 2, 1)]).comparables({"group": "q", "latitude": ""}, 57.0),
                         ([], False))


if __name__ == "__main__":
    unittest.main()


class TextFlagsAndIntervalGroupsTest(unittest.TestCase):
    def test_flags_come_from_russian_and_romanian_descriptions(self):
        import p02_v2_train as v2
        row = {"description": "Автономное отопление, mobilă, loc de parcare. Торг уместен."}
        self.assertEqual(v2.feature(row, "kw_autonomous_heating"), 1.0)
        self.assertEqual(v2.feature(row, "kw_furniture"), 1.0)
        self.assertEqual(v2.feature(row, "kw_parking"), 1.0)
        self.assertEqual(v2.feature(row, "kw_negotiable"), 1.0)
        self.assertEqual(v2.feature(row, "kw_pool_sauna"), 0.0)
        self.assertTrue(math.isnan(v2.feature({"description": ""}, "kw_furniture")))

    def test_interval_group_uses_estimated_band_and_place(self):
        import p02_v2_train as v2
        edges = (60_000, 120_000, 180_000)
        self.assertEqual(v2.interval_group(50_000, {"region": "Кишинёв"}, edges), "0|chisinau")
        self.assertEqual(v2.interval_group(200_000, {"region": "Бельцы"}, edges), "3|other")
