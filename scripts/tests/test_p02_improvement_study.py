import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import io

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import p02_improvement_study as study
from p02_improvement_data import CATEGORICAL, NUMERIC, write_json


def row(group, i=0):
    return {"group": str(group), "row_key": f"row-{group}-{i}", "target_eur": "100000",
            "total_area_m2": "60", "rooms": "2", "floor": "3", "floors_total": "10", "construction_year": "",
            "geo_lat_cell": "2350", "geo_lon_cell": "1440", "latitude": str(47 + .000001 * i), "longitude": "28.8",
            **{k: "" for k in NUMERIC}, **{k: "__missing__" for k in CATEGORICAL}}


class StudyTests(unittest.TestCase):
    def test_partitions_deterministic_group_disjoint(self):
        rows = [row(g, i) for g in range(30) for i in range(3)]
        first, second = study.partition(rows), study.partition(rows)
        self.assertEqual(first, second)
        self.assertEqual(sum(map(len, first.values())), len(rows))
        groups = [{r["group"] for r in part} for part in first.values()]
        for i in range(3):
            for j in range(i):
                self.assertFalse(groups[i] & groups[j])

    def test_query_target_never_used_by_neighbors(self):
        refs = [row(i) for i in range(20)]
        query = [row(999)]
        expected = study.neighbor_features(query, refs, False)
        query[0]["target_eur"] = "999999999"
        np.testing.assert_array_equal(study.neighbor_features(query, refs, False), expected)

    def test_own_group_target_not_used(self):
        refs = [row(i) for i in range(20)]
        query = [row(0)]
        expected = study.neighbor_features(query, refs, False)
        refs[0]["target_eur"] = "999999999"
        np.testing.assert_array_equal(study.neighbor_features(query, refs, False), expected)

    def test_training_inner_bucket_target_not_used(self):
        refs = [row(i) for i in range(40)]
        query = [row(0)]
        expected = study.neighbor_features(query, refs, True)
        bucket = lambda g: int(study.hashlib.sha256(str(g).encode()).hexdigest()[:8], 16) % 5
        for r in refs:
            if bucket(r["group"]) == bucket(0):
                r["target_eur"] = "999999999"
        np.testing.assert_array_equal(study.neighbor_features(query, refs, True), expected)

    def test_distinct_groups_counted_once(self):
        refs = [row(i, j) for i in range(4) for j in range(5)]
        features = study.neighbor_features([row(999)], refs, False)
        self.assertEqual(features[0, 2], 4)

    def test_no_compatible_neighbors(self):
        refs = [row(i) for i in range(10)]
        q = row(999)
        q["latitude"] = "48.0"
        features = study.neighbor_features([q], refs, False)
        self.assertEqual(features[0, 2], 0)
        self.assertTrue(np.isnan(features[0, 0]))

    def test_calibration_group_max_and_rank(self):
        values = list(range(10)) + [99]
        groups = list(map(str, range(10))) + ["0"]
        correction, info = study.group_quantile(values, groups, .2)
        self.assertEqual(correction, 9)
        self.assertEqual(info["groups"], 10)
        self.assertEqual(info["rank"], 9)

    def test_calibration_insufficient(self):
        with self.assertRaises(ValueError):
            study.group_quantile([1], ["one"])

    def test_calibration_nonfinite(self):
        with self.assertRaises(ValueError):
            study.group_quantile([float("nan")] * 20, list(map(str, range(20))))

    def test_interval_group_coverage(self):
        result = study.interval_metrics(np.array([5, 15, 5]), np.array([0, 0, 0]), np.array([10, 10, 10]), ["a", "a", "b"])
        self.assertAlmostEqual(result["row_coverage_pct"], 200/3)
        self.assertEqual(result["all_rows_in_group_coverage_pct"], 50)

    def test_duplicate_conflicts_do_not_auto_approve(self):
        a, b = row(1), row(1, 1)
        b["floor"] = "4"
        result = study.duplicate_triage([a, b])
        self.assertEqual(result["counts"]["conflicting_unit_features_manual_review_not_duplicate_proof"], 1)
        self.assertIn("No auto-merge", result["decision"])

    def test_compatible_unit_still_pending(self):
        result = study.duplicate_triage([row(1), row(2)])
        self.assertEqual(result["counts"]["compatible_unit_features_possible_duplicate_manual_review"], 1)

    def test_feature_target_invariance_all_modes(self):
        refs = [row(i) for i in range(20)]
        query = [row(999)]
        for mode in {x[0] for x in study.GRID}:
            x, cats, names = study.make_features(query, refs, mode)
            altered = copy.deepcopy(query)
            altered[0]["target_eur"] = "999999999"
            y, cats_y, names_y = study.make_features(altered, refs, mode)
            self.assertEqual(cats, cats_y)
            self.assertEqual(names, names_y)
            for k in range(x.shape[1]):
                if k in cats:
                    self.assertEqual(x[0, k], y[0, k])
                else:
                    np.testing.assert_equal(float(x[0, k]), float(y[0, k]))

    def test_old_feature_contract(self):
        x, cat, names = study.make_features([row(1)], [], "old_geography")
        self.assertEqual(names, list(study.FEATURES) + ["geo_lat_cell", "geo_lon_cell"])
        self.assertEqual(cat, [])
        self.assertEqual(x.shape, (1, 7))

    def test_exclusive_marker_refuses_replay(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "marker.json"
            write_json(path, {"one": 1})
            before = path.read_bytes()
            with self.assertRaises(FileExistsError):
                write_json(path, {"two": 2})
            self.assertEqual(path.read_bytes(), before)

    def test_package_tamper_refusal_before_model_load(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp)
            (p / "training-reference.csv").write_text("tampered")
            (p / "calibration.json").write_text("{}")
            (p / "manifest.json").write_text(json.dumps({"training_reference_sha256": "invalid", "calibration_sha256": "invalid"}))
            with self.assertRaisesRegex(ValueError, "Changed package"):
                study.predict_package(p, [row(1)])

    def test_external_query_window_is_separate_and_read_only(self):
        from p02_improvement_external import generate_sql
        sql = generate_sql()
        self.assertTrue(sql.startswith("BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;"))
        self.assertTrue(sql.rstrip().endswith("ROLLBACK;"))
        self.assertIn("observation.captured_at >= TIMESTAMPTZ '2026-11-16 00:00:00+02'", sql)
        self.assertIn("observation.captured_at <= transaction_timestamp()", sql)
        self.assertIn("'attributes', jsonb_build_object", sql)
        self.assertIn("'capture_complete'", sql)
        self.assertNotIn("2026-11-09", sql)
        self.assertNotIn("2026-11-10", sql)
        self.assertNotIn("AND observation.captured_at < TIMESTAMPTZ '2026-11-16", sql)

    def test_partial_external_projection_refused_without_output(self):
        from p02_improvement_external import consume
        from p02_lightweight_experiment import digest
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "candidate").mkdir()
            manifest = root / "candidate/manifest.json"
            manifest.write_text("{}")
            stream = io.StringIO(json.dumps({"kind": "capture", "captured_at": "2026-11-18T00:00:00+02:00"}) + "\n")
            with patch("sys.stdin", stream), self.assertRaisesRegex(ValueError, "Incomplete SQL projection"):
                consume(root, Path("unused"), Path("unused"), digest(manifest))
            self.assertFalse((root / "external").exists())


if __name__ == "__main__":
    unittest.main()
