"""Unit tests for the P-02 trainer worker helpers (no database, no training)."""
import contextlib
import datetime as dt
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import p02_trainer as trainer  # noqa: E402
import p02_v2_train as v2  # noqa: E402


def utc(day):
    return dt.datetime(2026, 11, day, tzinfo=dt.timezone.utc)


class TeeTest(unittest.TestCase):
    def test_tee_keeps_output_when_it_is_the_redirected_stdout(self):
        log = trainer.Tee()
        with contextlib.redirect_stdout(log):
            print("training started")
        self.assertIn("training started", log.tail())


class FreshRowsTest(unittest.TestCase):
    def test_only_new_units_after_the_cutoff_count_as_fresh(self):
        rows = [
            {"group": "a", "_first_seen": utc(1)},
            {"group": "a", "_first_seen": utc(20)},  # repost of a unit the model already saw
            {"group": "b", "_first_seen": utc(21)},
            {"group": "c", "_first_seen": utc(10)},
        ]
        fresh = trainer.fresh_rows(rows, utc(15))
        self.assertEqual([r["group"] for r in fresh], ["b"])


class SharedRowsTest(unittest.TestCase):
    def test_units_the_challenger_trained_on_are_not_shared_test_rows(self):
        rows = [
            {"group": "old", "_first_seen": utc(1)},
            {"group": "mid", "_first_seen": utc(12)},  # after the champion, inside the challenger's training
            {"group": "mid", "_first_seen": utc(22)},  # its repost in the test window
            {"group": "new", "_first_seen": utc(23)},
            {"group": "edge", "_first_seen": utc(20)},  # first row of the test window
        ]
        shared = trainer.shared_rows(rows, champion_cutoff=utc(10), test_start=utc(20))
        self.assertEqual(sorted(r["group"] for r in shared), ["edge", "new"])

    def test_database_timestamps_parse_with_offset(self):
        value = trainer.parse_db_time("2026-12-11 21:55:46.197744+00")
        self.assertEqual(value.utcoffset(), dt.timedelta(0))


class EvaluationReasonTest(unittest.TestCase):
    def test_reason_says_when_there_is_nothing_to_check(self):
        self.assertIn("нужно хотя бы 20", trainer.evaluation_reason(0))
        self.assertIn("Проверено на 25", trainer.evaluation_reason(25))


class LoadOrderTest(unittest.TestCase):
    def test_rows_load_in_listing_order_whatever_the_export_order(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "dataset.csv"
            path.write_text("row_key,target_eur\n30,1\n4,2\n200,3\n", encoding="utf-8")
            self.assertEqual([r["row_key"] for r in v2.load(path)], ["4", "30", "200"])


class RollingWindowsTest(unittest.TestCase):
    def test_windows_count_back_from_the_newest_listing(self):
        valid_start, train_end, cal_end = v2.rolling_windows(dt.datetime(2026, 12, 11, 21, 55, tzinfo=dt.timezone.utc))
        self.assertEqual(cal_end.date(), dt.date(2026, 11, 20))
        self.assertEqual(train_end.date(), dt.date(2026, 11, 1))
        self.assertEqual(valid_start.date(), dt.date(2026, 10, 15))


if __name__ == "__main__":
    unittest.main()
