import contextlib
import io
import json
from pathlib import Path
import re
import unittest

from scripts import p02_r8_research_export_runtime as runtime
from scripts import p02_r8_research_export_worker as worker


class P02R8ResearchExportWorkerTest(unittest.TestCase):
    def test_full_worker_entrypoint_runs_synthetic_schema_to_closed_export(self):
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            exit_code = worker.main(["--self-check"])
        self.assertEqual(0, exit_code)
        result = json.loads(stdout.getvalue())
        self.assertEqual("PASS_SYNTHETIC_OFFLINE_ONLY", result["status"])
        self.assertEqual(32, result["schema_columns_checked"])
        self.assertEqual(9, result["synthetic_source_rows"])
        self.assertGreater(result["primary_rows"], 0)
        self.assertFalse(result["database_or_docker"])
        self.assertFalse(result["real_data"])

    def test_runtime_controller_entrypoint_delegates_complete_synthetic_path(self):
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            exit_code = runtime.main(["--self-check"])
        self.assertEqual(0, exit_code)
        self.assertEqual("PASS_SYNTHETIC_OFFLINE_ONLY", json.loads(stdout.getvalue())["status"])

    def test_preflight_reports_missing_cached_python_runtime_without_docker(self):
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            exit_code = runtime.main(["--preflight-only"])
        result = json.loads(stdout.getvalue())
        self.assertEqual(0, exit_code)
        self.assertEqual("METADATA_REQUIRED", result["status"])
        self.assertIn("cached_combined_image_id_and_repo_digest", result["missing_metadata"])
        self.assertIn("python3_version_and_stdlib_inventory", result["missing_metadata"])
        self.assertIn("psql_client_version_in_same_image", result["missing_metadata"])
        self.assertFalse(result["docker_started"])
        self.assertFalse(result["real_data_read"])

    def test_runtime_mode_refuses_before_any_runtime_action(self):
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            exit_code = runtime.main(["--run"])
        result = json.loads(stderr.getvalue())
        self.assertEqual(3, exit_code)
        self.assertEqual("REFUSED_RUNTIME_NOT_PINNED_OR_AUTHORIZED", result["status"])
        self.assertFalse(result["docker_started"])
        self.assertFalse(result["database_started"])
        self.assertFalse(result["grant_consumed"])

    def test_schema_guard_rejects_a_missing_or_wrong_type_column(self):
        lines = [
            json.dumps({"table_name": table, "column_name": column, "formatted_type": value}).encode() + b"\n"
            for (table, column), value in worker.SCHEMA_FORMATTED_TYPES.items()
        ]
        with self.assertRaisesRegex(worker.WorkerError, "SOURCE_SCHEMA_MISMATCH"):
            worker._schema_records(lines[:-1])
        wrong = list(lines)
        wrong[0] = json.dumps({"table_name": "property_listing", "column_name": "id", "formatted_type": "text"}).encode() + b"\n"
        with self.assertRaisesRegex(worker.WorkerError, "SOURCE_SCHEMA_MISMATCH"):
            worker._schema_records(wrong)

    def test_source_rows_reject_unknown_keys_truncation_and_byte_overflow(self):
        valid = worker._fixture_jsonl()[0]
        extra = json.loads(valid)
        extra["raw_address"] = "sensitive"
        with self.assertRaisesRegex(worker.WorkerError, "SOURCE_ROW_SCHEMA_MISMATCH"):
            list(worker._json_lines([json.dumps(extra).encode() + b"\n"], worker.MAX_RAW_JSONL_BYTES))
        with self.assertRaisesRegex(worker.WorkerError, "TRUNCATED_SOURCE_STREAM"):
            list(worker._json_lines([valid.rstrip(b"\n")], worker.MAX_RAW_JSONL_BYTES))
        with self.assertRaisesRegex(worker.WorkerError, "RAW_STREAM_LIMIT_EXCEEDED"):
            list(worker._json_lines([valid], 1))

    def test_incomplete_source_stream_never_sets_full_search_assertion_or_emits_output(self):
        lines = worker._fixture_jsonl()

        def incomplete():
            yield from lines
            raise worker.WorkerError("PSQL_QUERY_FAILED")

        with self.assertRaisesRegex(worker.WorkerError, "PSQL_QUERY_FAILED"):
            worker._make_export(incomplete(), b"synthetic-only-secret-key", dict(worker._segment_counts(list(worker._json_lines(lines, worker.MAX_RAW_JSONL_BYTES)))))

    def test_runtime_queries_are_explicit_and_read_only(self):
        root = Path("docs/evidence/p02/r8-export/runtime-package")
        schema_sql = (root / "r8_schema_guard.sql").read_text(encoding="utf-8")
        projection_sql = (root / "r8_internal_research_candidates.sql").read_text(encoding="utf-8")
        for sql in (schema_sql, projection_sql):
            self.assertRegex(sql, r"(?is)^\s*--.*?BEGIN TRANSACTION READ ONLY;")
            self.assertRegex(sql, r"(?is)\bCOMMIT\s*;\s*$")
            self.assertNotRegex(sql, r"(?im)^\s*(INSERT|UPDATE|DELETE|ALTER|CREATE|DROP|TRUNCATE)\b")
        self.assertIn("pg_catalog.pg_attribute", schema_sql)
        self.assertIn("public.property_listing AS p", projection_sql)
        self.assertIn("jsonb_build_object", projection_sql)


if __name__ == "__main__":
    unittest.main()
