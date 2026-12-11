from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from scripts import p02_r8_candidate_pair_counter_r1 as counter
from scripts import p02_r8_export_worker_r8 as runtime_support
from scripts import p02_r8_pair_count_worker_r1 as worker
from scripts import p02_r8_research_export_r6 as r6


def _projection_rows():
    by_segment = [
        ("APARTMENT", "SALE", 42_541),
        ("APARTMENT", "RENT_DAILY", 3_203),
        ("APARTMENT", "RENT_MONTHLY", 16_463),
        ("HOUSE", "SALE", 11_009),
        ("HOUSE", "RENT_DAILY", 230),
        ("HOUSE", "RENT_MONTHLY", 1_252),
    ]
    i = 0
    for property_type, offer_type, count in by_segment:
        for _ in range(count):
            row = {field: None for field in runtime_support.SQL_ROW_FIELDS}
            row.update({
                "listing_id_internal": f"fixture-{i:06d}",
                "property_type": property_type,
                "offer_type": offer_type,
                # Missing one required address field and coordinates gives a
                # deterministic zero-pair fixture while still exercising the
                # full source projection/count path.
                "country_internal": "Moldova",
            })
            i += 1
            yield json.dumps(row, separators=(",", ":")).encode("utf-8") + b"\n"


class PairCountWorkerTests(unittest.TestCase):
    def test_exact_flat_mount_worker_import_and_help_entrypoint(self):
        source_root = Path(__file__).resolve().parents[1]
        names = ["p02_r8_research_export_r6.py", "p02_r8_candidate_pair_counter_r1.py",
                 "p02_r8_export_worker_r8.py", "p02_r8_pair_count_worker_r1.py"]
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as temp:
            mounted = Path(temp)
            for name in names:
                shutil.copyfile(source_root / name, mounted / name)
            result = subprocess.run([sys.executable, "-B",
                                     str(mounted / "p02_r8_pair_count_worker_r1.py"), "--help"],
                                    cwd=mounted, env={"SYSTEMROOT": os.environ.get("SYSTEMROOT", "")},
                                    stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, timeout=10, check=False)
        self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
        self.assertIn(b"--run", result.stdout)

    def test_actual_count_writer_exclusively_publishes_bounded_filename(self):
        payload = b'{"status":"COUNT_RESULT_STAGED"}'
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as temp:
            output = Path(temp)
            worker._write_count_result(payload, output_dir=output)
            target = output / worker.COUNT_RESULT_NAME
            self.assertEqual(target.read_bytes(), payload)
            self.assertFalse(any(path.name.endswith(".tmp") for path in output.iterdir()))
            with self.assertRaisesRegex(worker.PairCountWorkerError, "COUNT_RESULT_WRITE_BOUNDS_INVALID"):
                worker._write_count_result(payload, output_dir=output)
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as temp:
            with self.assertRaisesRegex(worker.PairCountWorkerError, "COUNT_RESULT_WRITE_BOUNDS_INVALID"):
                worker._write_count_result(b"x" * (worker.MAX_RESULT_BYTES + 1), output_dir=Path(temp))

    def test_production_worker_reads_only_exact_canonical_authorization_gate(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as temp:
            path = Path(temp) / "authorize-count.json"
            contract_sha, input_sha = "a" * 64, "b" * 64
            payload = {"authorize": True, "contract_sha256": contract_sha, "input_sha256": input_sha}
            path.write_bytes(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("ascii"))
            worker._read_count_authorization(contract_sha, input_sha, path=path)
            path.write_text(json.dumps({**payload, "authorize": False}, sort_keys=True, separators=(",", ":")))
            with self.assertRaisesRegex(worker.PairCountWorkerError, "WORKER_CONTRACT_ENV_INVALID"):
                worker._read_count_authorization(contract_sha, input_sha, path=path)

    def test_full_projection_emits_only_exact_aggregate_and_never_evaluates_reasons(self):
        contract = {"input": {
            "sha256": "a" * 64,
            "expected_total_rows": worker.EXPECTED_ROWS,
            "expected_segment_rows": worker.EXPECTED_SEGMENT_ROWS,
        }}
        with (mock.patch.object(runtime_support, "_schema_rows", return_value=[]),
              mock.patch.object(runtime_support, "_select_records", side_effect=lambda *a, **k: _projection_rows()),
              mock.patch.object(r6, "_candidate_reason", side_effect=AssertionError("reason evaluation forbidden"))):
            result = worker.count_projection(object(), "schema", "projection", contract,
                                             resident_probe=lambda: 0)
        self.assertEqual(result["candidate_pair_count"], 0)
        self.assertIs(result["exact_total"], True)
        self.assertEqual(result["source_rows"], worker.EXPECTED_ROWS)
        self.assertEqual(set(result), {
            "record_version", "status", "count_semantics", "input_sha256", "source_rows",
            "source_bytes", "source_counts_by_segment", "candidate_pair_count", "exact_total",
            "count_elapsed_seconds", "resource_budgets_passed",
        })
        encoded = json.dumps(result, sort_keys=True, separators=(",", ":")).encode("ascii")
        self.assertLessEqual(len(encoded), worker.MAX_RESULT_BYTES)

    def test_projection_deadline_failure_has_no_partial_count(self):
        contract = {"input": {
            "sha256": "a" * 64,
            "expected_total_rows": worker.EXPECTED_ROWS,
            "expected_segment_rows": worker.EXPECTED_SEGMENT_ROWS,
        }}
        ticks = iter([10.0, 10.0, 10.0, 20.0])
        with (mock.patch.object(runtime_support, "_schema_rows", return_value=[]),
              mock.patch.object(runtime_support, "_select_records", side_effect=lambda *a, **k: _projection_rows()),
              mock.patch.object(worker.time, "monotonic", side_effect=lambda: next(ticks)),
              mock.patch.object(counter, "_default_resident_bytes", return_value=0)):
            with self.assertRaises(counter.CountBudgetExceeded) as raised:
                worker.count_projection(object(), "schema", "projection", contract,
                                        budgets=counter.CountBudgets(max_count_seconds=1),
                                        resident_probe=lambda: 0)
        self.assertFalse(hasattr(raised.exception, "exact_total"))
        self.assertFalse(hasattr(raised.exception, "candidate_pairs"))


if __name__ == "__main__":
    unittest.main()
