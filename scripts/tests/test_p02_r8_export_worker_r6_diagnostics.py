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

from scripts import p02_r8_export_worker_r6 as worker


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


class P02R8ExportWorkerR6DiagnosticsTest(unittest.TestCase):
    def test_failure_code_allowlist_covers_worker_errors_and_unknown_codes_collapse(self):
        source = Path(worker.__file__).read_text(encoding="utf-8")
        literal_codes = set(re.findall(r'WorkerError\("([A-Z0-9_]+)"\)', source))
        self.assertTrue(literal_codes)
        self.assertLessEqual(literal_codes, worker.WORKER_FAILURE_CODES)
        self.assertEqual("WORKER_RUNTIME_FAILED", worker._safe_worker_code("never-log-this-message"))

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

    def test_authorized_build_payload_worker_error_writes_closed_failure_artifact(self):
        output, exit_code, stderr = self._run_authorized_failure(
            worker.WorkerError("SOURCE_TOTAL_COUNT_MISMATCH"))
        self.assertEqual(2, exit_code)
        self.assertEqual({"code": "SOURCE_TOTAL_COUNT_MISMATCH", "status": "FAILED"}, json.loads(stderr))
        diagnostic = json.loads((output / "worker-failure.json").read_text(encoding="ascii"))
        self.assertEqual({"diagnostic_version": 1, "stage": "build_payload",
                          "code": "SOURCE_TOTAL_COUNT_MISMATCH", "sqlstate_class": None}, diagnostic)
        self.assertLess((output / "worker-failure.json").stat().st_size, worker.MAX_FAILURE_DIAGNOSTIC_BYTES)

    def test_authorized_build_payload_sqlstate_is_reduced_to_class_without_message(self):
        class DatabaseFailure(RuntimeError):
            sqlstate = "23505"

        output, exit_code, stderr = self._run_authorized_failure(
            DatabaseFailure("never-persist-this-error-message"))
        self.assertEqual(2, exit_code)
        self.assertEqual({"code": "POSTGRES_CONNECTION_CANARY_FAILED", "status": "FAILED"}, json.loads(stderr))
        artifact = (output / "worker-failure.json").read_bytes()
        self.assertEqual({"diagnostic_version": 1, "stage": "build_payload",
                          "code": "POSTGRES_CONNECTION_CANARY_FAILED", "sqlstate_class": "23"},
                         json.loads(artifact))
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
