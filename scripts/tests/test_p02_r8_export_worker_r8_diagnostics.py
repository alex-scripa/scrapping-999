import contextlib
import io
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import types
import unittest
from unittest import mock

from scripts import p02_r8_export_worker_r8 as worker


class _Cursor:
    def execute(self, *unused):
        pass

    def fetchone(self):
        return ("170011",)

    def __enter__(self):
        return self

    def __exit__(self, *unused):
        return False


class _Connection:
    @contextlib.contextmanager
    def transaction(self):
        yield

    def cursor(self):
        return _Cursor()

    def __enter__(self):
        return self

    def __exit__(self, *unused):
        return False


class P02R8ExportWorkerR8DiagnosticsTest(unittest.TestCase):
    def test_pair_limit_overflow_preserves_cap_plus_one_as_lower_bound(self):
        rows = []
        for index in range(6):
            rows.append({
                "listing_id_internal": f"pair-failure-{index}",
                "linked_object_id_internal": None,
                "property_type": "APARTMENT",
                "country_internal": "MD",
                "region_internal": "region-a",
                "city_internal": "city-a",
                "locality_internal": None,
                "district_internal": None,
                "street_internal": "main street",
                "street_number_internal": "10",
                "latitude_internal": None,
                "longitude_internal": None,
                "rooms": 2,
                "floor": 1,
                "total_area_m2": "50",
            })
        metrics = {}
        worker.CURRENT_STAGE = "build_payload"
        worker.CURRENT_EXPORT_SUBSTAGE = "NOT_APPLICABLE"
        worker.CURRENT_EXCEPTION_CLASS = "NONE"
        worker.CURRENT_EXPORT_RULE_ID = "NONE"
        worker.CURRENT_SAFE_METRICS.update({"source_rows": 6, "source_bytes": 100,
                                            "source_counts_by_segment": {"apartment_sale": 6},
                                            "candidate_pairs": None})
        with mock.patch.object(worker.export, "MAX_CANDIDATE_PAIRS", 10):
            with self.assertRaisesRegex(worker.WorkerError, "EXPORT_VALIDATION_FAILED"):
                worker._build_and_encode_export(rows, b"synthetic-only-key-material", metrics)
        diagnostic = worker.failure_diagnostic("EXPORT_VALIDATION_FAILED")
        self.assertEqual(diagnostic["rule_id"], "CANDIDATE_PAIR_LIMIT_EXCEEDED")
        self.assertEqual(diagnostic["substage"], "EXPORT_BUILD")
        self.assertEqual(diagnostic["candidate_pairs"], 11)
        self.assertEqual(worker.export.MAX_CANDIDATE_PAIRS, 2_000_000)
        workspace = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory(dir=workspace) as temporary:
            output = Path(temporary)
            with mock.patch.object(worker, "OUTPUT_DIR", str(output)):
                worker._write_failure_diagnostic("EXPORT_VALIDATION_FAILED")
            sidecar = json.loads((output / "worker-failure.json").read_text(encoding="ascii"))
            self.assertEqual(sidecar["candidate_pairs"], 11)
            self.assertEqual(sidecar["rule_id"], "CANDIDATE_PAIR_LIMIT_EXCEEDED")
            self.assertFalse((output / "research-export.json").exists())

    def test_failure_code_allowlist_covers_worker_errors_and_unknown_codes_collapse(self):
        source = Path(worker.__file__).read_text(encoding="utf-8")
        literal_codes = set(re.findall(r'WorkerError\("([A-Z0-9_]+)"\)', source))
        self.assertTrue(literal_codes)
        self.assertLessEqual(literal_codes, worker.WORKER_FAILURE_CODES)
        self.assertEqual("WORKER_RUNTIME_FAILED", worker._safe_worker_code("never-log-this-message"))

    def test_export_rule_mapping_covers_every_static_export_rule_message(self):
        import ast
        source = Path(worker.export.__file__).read_text(encoding="utf-8")
        tree = ast.parse(source)
        messages = set()
        for node in ast.walk(tree):
            if (isinstance(node, ast.Raise) and isinstance(node.exc, ast.Call)
                    and isinstance(node.exc.func, ast.Name) and node.exc.func.id == "ExportRuleError"
                    and node.exc.args and isinstance(node.exc.args[0], ast.Constant)
                    and isinstance(node.exc.args[0].value, str)):
                messages.add(node.exc.args[0].value)
        self.assertEqual(messages, set(worker.EXPORT_RULE_IDS_BY_MESSAGE))
        self.assertEqual(len(set(worker.EXPORT_RULE_IDS_BY_MESSAGE.values())),
                         len(worker.EXPORT_RULE_IDS_BY_MESSAGE))
        for message, rule_id in worker.EXPORT_RULE_IDS_BY_MESSAGE.items():
            worker._record_export_failure(worker.export.ExportRuleError(message), "EXPORT_BUILD", {})
            diagnostic = worker.failure_diagnostic("EXPORT_VALIDATION_FAILED")
            self.assertEqual(diagnostic["rule_id"], rule_id)
            if message != rule_id:
                self.assertNotIn(message, json.dumps(diagnostic))
        worker._record_export_failure(
            worker.export.ExportRuleError("export row closed schema mismatch"),
            "EXPORT_BUILD", {"unique_candidate_pairs": 91})
        diagnostic = worker.failure_diagnostic("EXPORT_VALIDATION_FAILED")
        self.assertEqual(diagnostic["candidate_pairs"], 91)
        self.assertEqual(diagnostic["substage"], "CLOSED_VALIDATION")

    def test_unknown_export_rule_text_is_redacted_and_unknown_class_collapsed(self):
        class UserNamedSecretFailure(Exception):
            pass
        worker._record_export_failure(
            worker.export.ExportRuleError("row id 987654 secret text"), "EXPORT_BUILD", {})
        diagnostic = worker.failure_diagnostic("EXPORT_VALIDATION_FAILED")
        self.assertEqual(diagnostic["exception_class"], "EXPORT_RULE_ERROR")
        self.assertEqual(diagnostic["rule_id"], "EXPORT_RULE_UNMAPPED")
        encoded = json.dumps(diagnostic)
        self.assertNotIn("987654", encoded)
        self.assertNotIn("secret text", encoded)
        worker._record_export_failure(UserNamedSecretFailure("row id 987654 secret text"), "EXPORT_BUILD", {})
        diagnostic = worker.failure_diagnostic("EXPORT_VALIDATION_FAILED")
        self.assertEqual(diagnostic["exception_class"], "OTHER")
        self.assertEqual(diagnostic["rule_id"], "NONE")
        self.assertNotIn("UserNamedSecretFailure", json.dumps(diagnostic))

    def test_build_validation_and_encoding_failures_have_distinct_substages(self):
        cases = (
            ("EXPORT_BUILD", "build_research_export",
             worker.export.ExportRuleError("synthetic/export secret must be at least 16 bytes"),
             "SYNTHETIC_EXPORT_SECRET_INVALID", "EXPORT_RULE_ERROR"),
            ("CLOSED_VALIDATION", "validate_research_export",
             worker.export.ExportRuleError("export row closed schema mismatch"),
             "ROW_SCHEMA_MISMATCH", "EXPORT_RULE_ERROR"),
            ("CANONICAL_ENCODING", "canonical_json",
             TypeError("listing_id=887766 description=never-write-this"),
             "NONE", "TYPE_ERROR"),
        )
        failing_methods = {"build_research_export": 0, "validate_research_export": 1, "canonical_json": 2}
        for substage, method, error, rule_id, exception_class in cases:
            with self.subTest(substage=substage):
                patches = [
                    mock.patch.object(worker.export, "build_research_export", return_value={}),
                    mock.patch.object(worker.export, "validate_research_export"),
                    mock.patch.object(worker.export, "canonical_json", return_value=b"{}"),
                ]
                patch_index = failing_methods[method]
                target = ("build_research_export", "validate_research_export", "canonical_json")[patch_index]
                patches[patch_index] = mock.patch.object(worker.export, target, side_effect=error)
                worker.CURRENT_EXPORT_SUBSTAGE = "NOT_APPLICABLE"
                worker.CURRENT_EXCEPTION_CLASS = "NONE"
                worker.CURRENT_EXPORT_RULE_ID = "NONE"
                worker.CURRENT_SAFE_METRICS.update({"source_rows": 4, "source_bytes": 100,
                                                    "source_counts_by_segment": {}, "candidate_pairs": 8})
                with contextlib.ExitStack() as stack:
                    for patcher in patches:
                        stack.enter_context(patcher)
                    with self.assertRaisesRegex(worker.WorkerError, "EXPORT_VALIDATION_FAILED"):
                        worker._build_and_encode_export([], b"k" * 32, {})
                diagnostic = worker.failure_diagnostic("EXPORT_VALIDATION_FAILED")
                self.assertEqual(diagnostic["substage"], substage)
                self.assertEqual(diagnostic["exception_class"], exception_class)
                self.assertEqual(diagnostic["rule_id"], rule_id)
                encoded = json.dumps(diagnostic)
                self.assertNotIn("887766", encoded)
                self.assertNotIn("never-write-this", encoded)
                self.assertLess(len(encoded.encode("ascii")), worker.MAX_FAILURE_DIAGNOSTIC_BYTES)

    def _run_authorized_failure(self, build_error):
        workspace = Path(__file__).resolve().parents[2]
        temporary = tempfile.TemporaryDirectory(dir=workspace)
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        output = root / "output"
        output.mkdir()
        contract_sha = "a" * 64
        input_sha = "77056b0a4e148ef9ba78ad3131ecfa7c9907924d9f9af56b7632abafb0c029dc"
        (output / "authorize-export.json").write_text(json.dumps({
            "contract_sha256": contract_sha, "input_sha256": input_sha, "authorize": True,
        }, sort_keys=True), encoding="utf-8")
        key = root / "key.fixture"
        key.write_bytes(b"k" * 32)
        password = root / "reader-password.fixture"
        password.write_text("p" * 40, encoding="ascii")
        schema = root / "schema.sql"
        schema.write_text("synthetic schema", encoding="utf-8")
        projection = root / "projection.sql"
        projection.write_text("synthetic projection", encoding="utf-8")
        error = io.StringIO()
        fake_psycopg = types.SimpleNamespace(connect=lambda *a, **kw: None)
        patches = (
            mock.patch.object(worker, "runtime_canary"),
            mock.patch.object(worker, "_network_canary", return_value="net:[4026533001]"),
            mock.patch.object(worker, "_verify_reader_privileges"),
            mock.patch.object(worker, "_open_reader_connection", return_value=_Connection()),
            mock.patch.object(worker, "build_payload", side_effect=build_error),
            mock.patch.object(worker, "KEY_PATH", str(key)),
            mock.patch.object(worker, "DB_PASSWORD_PATH", str(password)),
            mock.patch.object(worker, "SCHEMA_SQL", str(schema)),
            mock.patch.object(worker, "PROJECTION_SQL", str(projection)),
            mock.patch.object(worker, "OUTPUT_DIR", str(output)),
            mock.patch.dict(os.environ, {
                "P02_R8_CONTRACT_SHA256": contract_sha,
                "P02_R8_INPUT_SHA256": input_sha,
            }),
            mock.patch.dict(sys.modules, {"psycopg": fake_psycopg}),
        )
        with contextlib.ExitStack() as stack:
            for patcher in patches:
                stack.enter_context(patcher)
            with contextlib.redirect_stderr(error):
                exit_code = worker.main(["--run"])
        return output, exit_code, error.getvalue()

    def _run_authorized_export_rule_failure(self, export_error):
        workspace = Path(__file__).resolve().parents[2]
        temporary = tempfile.TemporaryDirectory(dir=workspace)
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        output = root / "output"
        output.mkdir()
        contract_sha = "a" * 64
        input_sha = "77056b0a4e148ef9ba78ad3131ecfa7c9907924d9f9af56b7632abafb0c029dc"
        (output / "authorize-export.json").write_text(json.dumps({
            "contract_sha256": contract_sha, "input_sha256": input_sha, "authorize": True,
        }, sort_keys=True), encoding="utf-8")
        key = root / "key.fixture"
        key.write_bytes(b"k" * 32)
        password = root / "reader-password.fixture"
        password.write_text("p" * 40, encoding="ascii")
        schema = root / "schema.sql"
        schema.write_text("synthetic schema", encoding="utf-8")
        projection = root / "projection.sql"
        projection.write_text("synthetic projection", encoding="utf-8")
        row = {field: None for field in worker.SQL_ROW_FIELDS}
        row.update({"property_type": "APARTMENT", "offer_type": "SALE"})
        raw = (json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
        expected = {name: 0 for name in worker.EXPECTED_SEGMENT_ROWS}
        expected["apartment_sale"] = 1
        error = io.StringIO()
        fake_psycopg = types.SimpleNamespace(connect=lambda *a, **kw: None)
        patches = (
            mock.patch.object(worker, "runtime_canary"),
            mock.patch.object(worker, "_network_canary", return_value="net:[4026533001]"),
            mock.patch.object(worker, "_verify_reader_privileges"),
            mock.patch.object(worker, "_open_reader_connection", return_value=_Connection()),
            mock.patch.object(worker, "_schema_rows", return_value=[]),
            mock.patch.object(worker, "_select_records", return_value=iter([raw])),
            mock.patch.object(worker, "EXPECTED_SEGMENT_ROWS", expected),
            mock.patch.object(worker, "EXPECTED_ROW_COUNT", 1),
            mock.patch.object(worker, "MAX_SOURCE_ROWS", 1),
            mock.patch.object(worker.export, "build_research_export", side_effect=export_error),
            mock.patch.object(worker, "KEY_PATH", str(key)),
            mock.patch.object(worker, "DB_PASSWORD_PATH", str(password)),
            mock.patch.object(worker, "SCHEMA_SQL", str(schema)),
            mock.patch.object(worker, "PROJECTION_SQL", str(projection)),
            mock.patch.object(worker, "OUTPUT_DIR", str(output)),
            mock.patch.dict(os.environ, {
                "P02_R8_CONTRACT_SHA256": contract_sha,
                "P02_R8_INPUT_SHA256": input_sha,
            }),
            mock.patch.dict(sys.modules, {"psycopg": fake_psycopg}),
        )
        with contextlib.ExitStack() as stack:
            for patcher in patches:
                stack.enter_context(patcher)
            with contextlib.redirect_stderr(error):
                exit_code = worker.main(["--run"])
        return output, exit_code, error.getvalue(), raw

    def test_authorized_build_payload_worker_error_writes_closed_failure_artifact(self):
        output, exit_code, stderr = self._run_authorized_failure(
            worker.WorkerError("SOURCE_TOTAL_COUNT_MISMATCH"))
        self.assertEqual(2, exit_code)
        self.assertEqual({"code": "SOURCE_TOTAL_COUNT_MISMATCH", "status": "FAILED"}, json.loads(stderr))
        diagnostic = json.loads((output / "worker-failure.json").read_text(encoding="ascii"))
        self.assertEqual({"diagnostic_version": 2, "stage": "build_payload",
                          "substage": "NOT_APPLICABLE", "code": "SOURCE_TOTAL_COUNT_MISMATCH",
                          "rule_id": "NONE", "exception_class": "NONE", "sqlstate_class": None,
                          "source_rows": None, "source_bytes": None,
                          "source_counts_by_segment": {}, "candidate_pairs": None}, diagnostic)
        self.assertLess((output / "worker-failure.json").stat().st_size, worker.MAX_FAILURE_DIAGNOSTIC_BYTES)

    def test_actual_authorized_runtime_records_exact_rule_and_safe_aggregate_metrics(self):
        raw_error = "row id=987654 secret=do-not-persist"
        output, exit_code, stderr, raw = self._run_authorized_export_rule_failure(
            worker.export.ExportRuleError(raw_error))
        self.assertEqual(exit_code, 2)
        self.assertEqual({"code": "EXPORT_VALIDATION_FAILED", "status": "FAILED"}, json.loads(stderr))
        artifact = (output / "worker-failure.json").read_bytes()
        diagnostic = json.loads(artifact)
        self.assertEqual(diagnostic["stage"], "build_payload")
        self.assertEqual(diagnostic["substage"], "EXPORT_BUILD")
        self.assertEqual(diagnostic["code"], "EXPORT_VALIDATION_FAILED")
        self.assertEqual(diagnostic["rule_id"], "EXPORT_RULE_UNMAPPED")
        self.assertEqual(diagnostic["exception_class"], "EXPORT_RULE_ERROR")
        self.assertEqual(diagnostic["source_rows"], 1)
        self.assertEqual(diagnostic["source_bytes"], len(raw))
        self.assertEqual(diagnostic["source_counts_by_segment"]["apartment_sale"], 1)
        self.assertEqual(diagnostic["candidate_pairs"], None)
        self.assertNotIn(raw_error.encode("ascii"), artifact)
        self.assertLessEqual(len(artifact), worker.MAX_FAILURE_DIAGNOSTIC_BYTES)

    def test_actual_authorized_runtime_maps_known_export_rule_to_closed_rule_id(self):
        output, exit_code, _stderr, _raw = self._run_authorized_export_rule_failure(
            worker.export.ExportRuleError("export row closed schema mismatch"))
        self.assertEqual(exit_code, 2)
        diagnostic = json.loads((output / "worker-failure.json").read_bytes())
        self.assertEqual(diagnostic["code"], "EXPORT_VALIDATION_FAILED")
        self.assertEqual(diagnostic["rule_id"], "ROW_SCHEMA_MISMATCH")
        self.assertEqual(diagnostic["exception_class"], "EXPORT_RULE_ERROR")
        self.assertEqual(diagnostic["substage"], "CLOSED_VALIDATION")

    def test_authorized_build_payload_sqlstate_is_reduced_to_class_without_message(self):
        class DatabaseFailure(RuntimeError):
            sqlstate = "23505"

        output, exit_code, stderr = self._run_authorized_failure(
            DatabaseFailure("never-persist-this-error-message"))
        self.assertEqual(2, exit_code)
        self.assertEqual({"code": "POSTGRES_CONNECTION_CANARY_FAILED", "status": "FAILED"}, json.loads(stderr))
        artifact = (output / "worker-failure.json").read_bytes()
        diagnostic = json.loads(artifact)
        self.assertEqual(diagnostic["diagnostic_version"], 2)
        self.assertEqual(diagnostic["stage"], "build_payload")
        self.assertEqual(diagnostic["code"], "POSTGRES_CONNECTION_CANARY_FAILED")
        self.assertEqual(diagnostic["sqlstate_class"], "23")
        self.assertNotIn("never-persist-this-error-message", artifact.decode("ascii"))
        self.assertNotIn(b"never-persist-this-error-message", artifact)

    def test_failure_artifact_writer_enforces_closed_filename_and_size_bound(self):
        workspace = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory(dir=workspace) as temporary:
            root = Path(temporary)
            with self.assertRaisesRegex(worker.WorkerError, "OUTPUT_WRITE_BOUNDS_INVALID"):
                worker._atomic_write(root, "worker-failure.json", b"x" * (worker.MAX_FAILURE_DIAGNOSTIC_BYTES + 1))
            with self.assertRaisesRegex(worker.WorkerError, "OUTPUT_WRITE_BOUNDS_INVALID"):
                worker._atomic_write(root, "arbitrary.json", b"{}")


if __name__ == "__main__":
    unittest.main()
