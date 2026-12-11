from __future__ import annotations

from copy import deepcopy
import base64
import json
import os
import hashlib
import io
import inspect
import subprocess
import tempfile
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
import unittest
from unittest import mock

from scripts import p02_r8_pair_count_runtime_controller_r1 as runtime
from scripts import p02_r8_pair_count_controller_r1 as package


def _contract() -> dict:
    value = json.loads(package.CONTRACT.read_text(encoding="utf-8"))
    return value


class FakeExecutor:
    def __init__(self, contract: dict, output_dir: Path, *, worker_exit: int = 0,
                 fail_remove: str | None = None, result_size: int = 0):
        self.contract = contract
        self.output_dir = output_dir
        self.deadline = time.monotonic() + contract["resource_caps"]["maximum_run_seconds"]
        self.worker_exit = worker_exit
        self.fail_remove = fail_remove
        self.result_size = result_size
        self.events: list[str] = []
        self.current_phase = "input_preflight"
        self.cleanup_mode = False
        self.runtime_docker_failures = []
        self.cleanup_docker_failures = []
        self.states = {"a" * 64: "running", "b" * 64: "running"}
        self.output_creation_state = {}
        self.control_creation_state = {"directory_created": False}
        self.published_result = None
        self.receipt = None
        self.retained_count = False
        self.fail_success_persist = False
        self.ambiguous_create = False
        self.ambiguous_create_role = None
        self.create_recovery = {}

    def _event(self, name: str): self.events.append(name)
    def verify_pinned_input(self, contract):
        self._event("input_preflight")
        self.source_identity_status = "FAKE_FIXTURE_ONLY"
    def verify_runtime_paths(self, path):
        self._event("runtime_paths")
        self.host_execution_boundary = "FAKE_FIXTURE_ONLY"
        self.docker_engine_memory_bytes = self.contract["resource_caps"]["engine_minimum_bytes"]
    def prepare_protected_output(self, path, token, contract_hash):
        self._event("output_prepare")
        path.mkdir(parents=True)
        (path / ".ownership.json").write_text(json.dumps({"token": token, "contract_sha256": contract_hash, "version": 1}))
        self.output_creation_state = {"directory_created": True, "receipt_written": True}
    def create_runtime_credentials(self, path, token, contract_hash):
        self._event("credentials_prepare")
        self.control_creation_state = {"directory_created": True, "ownership_receipt_written": True}
        return path.parent / ".control-test" / "bootstrap-db-password"
    def create_postgres(self, contract, labels, path, bootstrap):
        self._event("postgres_create")
        if self.ambiguous_create_role == "postgres":
            self.ambiguous_create = True
            self.create_recovery["postgres"] = {"status": "CREATE_OUTCOME_UNKNOWN_RETAINED"}
            raise runtime.RuntimeControllerError("COUNT_CREATE_OUTCOME_STILL_AMBIGUOUS")
        return "a" * 64
    def create_worker(self, contract, labels, pg_id, path):
        self._event("worker_create")
        if self.ambiguous_create:
            self.create_recovery["worker"] = {"status": "CREATE_OUTCOME_UNKNOWN_RETAINED"}
            raise runtime.RuntimeControllerError("COUNT_WORKER_CREATE_ID_INVALID")
        return "b" * 64
    def verify_owned_container(self, cid, role, labels, mode): self._event("verify_owned_" + role)
    def inspect_container(self, cid): return {"State": {"Status": self.states[cid]}}
    def verify_container_source_mounts(self, *args): self._event("source_mounts")
    def start_postgres(self, cid): self._event("start_postgres")
    def verify_loopback_namespace(self, cid, expected): self._event("namespace"); return expected or "net:[1234]"
    def verify_effective_tmpfs(self, cid, role, contract): self._event("tmpfs_" + role); return {"status": "PASS"}
    def wait_postgres(self, cid, seconds): self._event("postgres_readiness")
    def restore_once(self, cid, path, seconds):
        self._event("restore")
        self.source_restore_status = "RESTORE_SIDE_AND_HOST_BYTES_MATCHED_BEFORE_AFTER_RESTORE"
        self.restore_side_source_status = "RESTORE_CONTAINER_BYTES_HASH_MATCHED_BEFORE_RESTORE"
    def apply_reader_grants(self, cid): self._event("reader_grants")
    def start_worker(self, cid): self._event("start_worker")
    def wait_worker_canary(self, cid, path, seconds, contract_hash, input_hash):
        self._event("worker_canary")
        (path / "canary.json").write_text("{}")
        return {"status": "CANARY_PASS", "server_version_num": 170011, "network_namespace": "net:[1234]"}
    def verify_worker_file_access(self, cid, path): self._event("worker_access")
    def authorize_count(self, path, contract_hash, input_hash): self._event("authorize_count")
    def wait_worker(self, cid, seconds):
        self._event("wait_worker")
        if self.worker_exit == 0:
            result = {"record_version": 1, "status": "COUNT_RESULT_STAGED",
                      "count_semantics": runtime.COUNT_SEMANTICS,
                      "input_sha256": self.contract["input"]["sha256"],
                      "source_rows": self.contract["input"]["expected_total_rows"],
                      "source_bytes": 1000,
                      "source_counts_by_segment": self.contract["input"]["expected_segment_rows"],
                      "candidate_pair_count": 0, "exact_total": True,
                      "count_elapsed_seconds": 1.0, "resource_budgets_passed": True}
            raw = json.dumps(result, sort_keys=True, separators=(",", ":")).encode("ascii")
            raw += b" " * self.result_size
            (self.output_dir / runtime.COUNT_RESULT_NAME).write_bytes(raw)
            self.states[cid] = "exited"
        else:
            failure = {"record_version": 1, "status": "COUNT_FAILED", "stage": "count_scan",
                       "code": "COUNT_BUDGET_EXCEEDED", "exact_total_available": False}
            (self.output_dir / runtime.FAILURE_NAME).write_text(
                json.dumps(failure, sort_keys=True, separators=(",", ":")))
            self.states[cid] = "exited"
        return self.worker_exit
    def read_count_failure(self, path):
        self._event("read_count_failure")
        return json.loads((path / runtime.FAILURE_NAME).read_text())
    def persist_worker_failure(self, token, diagnostic): self._event("persist_worker_failure")
    def verify_final_output_acl(self, path): self._event("verify_output_acl")
    def persist_success_record(self, token, receipt, result, digest):
        self._event("persist_success_record")
        if self.fail_success_persist:
            raise OSError("simulated durable publication failure")
        self.published_result = result
        self.receipt = receipt
    def verify_namespace_for_cleanup(self, pg_id, worker_id, expected): self._event("cleanup_namespace")
    def remove_neverstarted_container(self, cid): self._event("remove_neverstarted"); return "REMOVED"
    def remove_container(self, cid):
        self._event("remove_" + ("worker" if cid == "b" * 64 else "postgres"))
        if self.fail_remove == cid: raise RuntimeError("simulated cleanup failure")
        self.states[cid] = "removed"
        return "REMOVED"
    def cleanup_output(self, path, token, contract_hash, *, retain_count):
        self._event("cleanup_output")
        self.retained_count = retain_count
        for item in path.iterdir():
            if item.name == ".ownership.json" or (retain_count and item.name == runtime.COUNT_RESULT_NAME):
                continue
            item.unlink()
        if not retain_count:
            (path / ".ownership.json").unlink()
            path.rmdir()
    def cleanup_control(self, path, token, contract_hash): self._event("cleanup_control")
    def persist_receipt(self, token, receipt): self._event("persist_receipt"); self.receipt = receipt


class PairCountRuntimeControllerTests(unittest.TestCase):
    def setUp(self):
        self.contract = _contract()
        self.contract_hash = package.sha256_file(package.CONTRACT)
        self.token = "1" * 24

    def _run_fake(self, executor: FakeExecutor):
        with (mock.patch.object(runtime, "_check_container_view"),
              mock.patch.object(runtime.r23, "_check_neverstarted_cleanup_view")):
            return runtime.orchestrate(executor, contract=self.contract, token=self.token,
                                       contract_hash=self.contract_hash, output_dir=executor.output_dir)

    def test_restore_reader_gate_and_count_order_success_publishes_only_aggregate(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as temp:
            output = Path(temp) / self.token
            fake = FakeExecutor(self.contract, output)
            original_sha256 = runtime.package.sha256_file
            def track_staging_digest(path):
                if Path(path).name == runtime.COUNT_RESULT_NAME:
                    fake._event("staging_digest")
                return original_sha256(path)
            with mock.patch.object(runtime.package, "sha256_file", side_effect=track_staging_digest):
                receipt = self._run_fake(fake)
            self.assertEqual(receipt["status"], "COUNT_COMPLETE")
            self.assertEqual(receipt["count_result"]["status"], "COUNT_RESULT_STAGED")
            self.assertEqual(receipt["publication_commit"],
                "ATOMIC_FINAL_NAME_CREATE_AFTER_FILE_FSYNC_IS_COMMIT; DIRECTORY_DURABILITY_BEST_EFFORT; NO_POSTCOMMIT_FAILURE_REPORT")
            self.assertEqual(fake.published_result["candidate_pair_count"], 0)
            self.assertFalse(fake.retained_count)
            self.assertLess(fake.events.index("restore"), fake.events.index("reader_grants"))
            self.assertLess(fake.events.index("reader_grants"), fake.events.index("start_worker"))
            self.assertLess(fake.events.index("worker_canary"), fake.events.index("authorize_count"))
            self.assertLess(fake.events.index("authorize_count"), fake.events.index("wait_worker"))
            self.assertEqual(fake.events.count("persist_success_record"), 1)
            self.assertTrue(fake.receipt["cleanup_error"] is None)
            self.assertFalse(output.exists())
            self.assertLess(fake.events.index("cleanup_output"), fake.events.index("persist_success_record"))
            self.assertLess(fake.events.index("staging_digest"), fake.events.index("cleanup_output"))
            self.assertLess(fake.events.index("cleanup_control"), fake.events.index("persist_success_record"))

    def test_success_receipt_failure_never_publishes_aggregate(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as temp:
            output = Path(temp) / self.token
            fake = FakeExecutor(self.contract, output)
            fake.fail_success_persist = True
            with self.assertRaisesRegex(runtime.RuntimeControllerError, "SUCCESS_RECEIPT_PERSIST_FAILED"):
                self._run_fake(fake)
            self.assertIsNone(fake.published_result)
            self.assertFalse(output.exists())
            self.assertEqual(fake.receipt["status"], "FAILED")
            self.assertEqual(fake.receipt["failure_code"], "SUCCESS_RECEIPT_PERSIST_FAILED")

    def test_production_success_receipt_atomically_contains_the_only_exact_aggregate(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as temp:
            adapter = object.__new__(runtime.CountDockerRuntime)
            result = {"status": "COUNT_COMPLETE", "candidate_pair_count": 7}
            receipt = {"status": "COUNT_COMPLETE", "cleanup_error": None}
            digest = hashlib.sha256(json.dumps(result, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
            with mock.patch.object(runtime, "R24_EVIDENCE", Path(temp)):
                with mock.patch.object(package, "sha256_file", side_effect=OSError("post-commit read forbidden")) as readback:
                    final_receipt_digest = adapter.persist_success_record(self.token, receipt, result, digest)
                readback.assert_not_called()
                published = Path(temp) / "run-state-r24" / f"{self.token}-receipt.json"
                record = json.loads(published.read_text())
                self.assertEqual(record["result"], result)
                self.assertEqual(record["receipt"], receipt)
                self.assertEqual(record["staging_result_sha256"], digest)
                self.assertEqual(final_receipt_digest, hashlib.sha256(published.read_bytes()).hexdigest())
                with self.assertRaises(FileExistsError):
                    adapter.persist_success_record(self.token, receipt, {**result, "candidate_pair_count": 8}, digest)
                self.assertFalse(any(path.name.endswith(".tmp") for path in published.parent.iterdir()))

    def test_postcommit_directory_durability_error_keeps_single_committed_outcome(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as temp:
            root = Path(temp)
            final = root / "receipt.json"
            real_open = os.open
            real_rename = os.rename
            real_unlink = Path.unlink
            def fixture_open(target, flags, *args):
                # Simulate an opened directory handle while keeping the fixture portable to Windows.
                if Path(target) == root:
                    return real_open(final, os.O_RDONLY)
                return real_open(target, flags, *args)
            def fixture_link(source, target):
                # Portable atomic no-replace stand-in for the POSIX link commit.
                real_rename(source, target)
            def fixture_unlink(path, *args, **kwargs):
                if path.parent == root and path.name.startswith(".receipt.json.") and path.name.endswith(".tmp"):
                    return None
                return real_unlink(path, *args, **kwargs)
            with mock.patch.object(runtime.os, "name", "posix"), \
                 mock.patch.object(runtime.os, "open", side_effect=fixture_open), \
                 mock.patch.object(runtime.os, "link", side_effect=fixture_link), \
                 mock.patch.object(Path, "unlink", new=fixture_unlink), \
                 mock.patch.object(runtime.os, "fsync", side_effect=[None, OSError("directory flush failed")]):
                digest = runtime._write_exclusive_json(final, {"status": "COUNT_COMPLETE"}, cap=1024)
            payload = final.read_bytes()
            self.assertEqual(digest, hashlib.sha256(payload).hexdigest())
            self.assertEqual(json.loads(payload), {"status": "COUNT_COMPLETE"})
            self.assertFalse(any(p.name.endswith(".tmp") for p in root.iterdir()))

    def test_worker_budget_failure_has_no_partial_total_and_cleans_owned_outputs(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as temp:
            fake = FakeExecutor(self.contract, Path(temp) / self.token, worker_exit=2)
            with self.assertRaisesRegex(runtime.RuntimeControllerError, "COUNT_BUDGET_EXCEEDED"):
                self._run_fake(fake)
            self.assertIsNone(fake.published_result)
            self.assertFalse(fake.retained_count)
            self.assertEqual(fake.receipt["worker_failure_diagnostic"], {
                "record_version": 1, "status": "COUNT_FAILED", "stage": "count_scan",
                "code": "COUNT_BUDGET_EXCEEDED", "exact_total_available": False})
            self.assertIn("cleanup_output", fake.events)

    def test_oversized_or_invalid_aggregate_fails_closed(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as temp:
            path = Path(temp) / runtime.COUNT_RESULT_NAME
            path.write_bytes(b"{" + b" " * runtime.MAX_RESULT_BYTES)
            with self.assertRaisesRegex(runtime.RuntimeControllerError, "COUNT_RESULT_MISSING_OR_OVERSIZED"):
                runtime.validate_count_result(path, self.contract)
            path.write_text("{}")
            with self.assertRaisesRegex(runtime.RuntimeControllerError, "COUNT_RESULT_SCHEMA_OR_COMPLETENESS_MISMATCH"):
                runtime.validate_count_result(path, self.contract)

    def test_orchestration_output_size_breach_never_publishes_result(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as temp:
            fake = FakeExecutor(self.contract, Path(temp) / self.token,
                                result_size=runtime.MAX_RESULT_BYTES + 1)
            with self.assertRaisesRegex(runtime.RuntimeControllerError, "COUNT_RESULT_MISSING_OR_OVERSIZED"):
                self._run_fake(fake)
            self.assertIsNone(fake.published_result)
            self.assertFalse(fake.retained_count)
            self.assertNotEqual(fake.receipt["status"], "COUNT_RESULT_STAGED_LOCAL_ONLY")

    def test_wrong_container_identity_and_wrong_mounts_are_rejected(self):
        with self.assertRaisesRegex(runtime.RuntimeControllerError, "COUNT_CONTAINER_CONTRACT_MISMATCH"):
            runtime._check_container_view({}, "a" * 64, "worker", {}, "container:" + "a" * 64,
                                          self.contract, {})
        with mock.patch.object(runtime.r23, "_labels_match", return_value=True), \
             mock.patch.object(runtime.r23, "_capability_contract_matches", return_value=True), \
             mock.patch.object(runtime.r23, "_docker_source_matches", return_value=True):
            bad = self._valid_worker_view()
            bad["Mounts"][-1]["Destination"] = "/unexpected"
            with self.assertRaisesRegex(runtime.RuntimeControllerError, "COUNT_CONTAINER_CONTRACT_MISMATCH"):
                runtime._check_container_view(bad, "b" * 64, "worker", {}, "container:" + "a" * 64,
                                              self.contract, {})

    def _valid_worker_view(self, labels=None, sources=None, cid="b" * 64):
        caps = self.contract["resource_caps"]
        return {
            "Id": cid, "Image": runtime.WORKER_ID, "State": {"Status": "created"},
            "Config": {"Labels": labels or {}, "User": "65534:65534", "Entrypoint": ["python"],
                       "Cmd": ["-u", "/runner/p02_r8_pair_count_worker_r1.py", "--run"],
                       "Healthcheck": {"Test": ["NONE"]},
                       "Env": ["PATH=/usr/local/bin", "P02_R8_CONTRACT_SHA256=" + package.sha256_file(package.CONTRACT),
                               "P02_R8_INPUT_SHA256=" + self.contract["input"]["sha256"]]},
            "HostConfig": {"NetworkMode": "container:" + "a" * 64, "PortBindings": {},
                           "ReadonlyRootfs": True, "Memory": caps["worker_memory_bytes"],
                           "MemorySwap": caps["worker_memory_bytes"], "NanoCpus": int(caps["worker_cpus"] * 1e9),
                           "PidsLimit": caps["worker_pids"], "RestartPolicy": {"Name": "no"},
                           "ShmSize": runtime.WORKER_SHM_BYTES,
                           "LogConfig": {"Type": "none"}, "CapAdd": [], "CapDrop": ["ALL"],
                           "SecurityOpt": ["no-new-privileges:true"],
                           "Tmpfs": {"/tmp": "rw,noexec,nosuid,nodev,size=536870912"}},
            "Mounts": ([{"Type": "bind", "Source": str(src), "Destination": dst,
                         "RW": dst == "/output"} for dst, src in (sources or {}).items()]
                       if sources else [{"Destination": dst} for dst in runtime._expected_mount_destinations("worker")]),
            "NetworkSettings": {"Ports": {}},
        }

    def test_actual_worker_create_arguments_have_count_only_mounts_and_no_key_or_export(self):
        captured = []
        adapter = object.__new__(runtime.CountDockerRuntime)
        adapter._run = lambda args, seconds=30, cap=256: captured.extend(args) or ("c" * 64)
        output = Path("D:/tmp/r24-count-test-output")
        labels = {"org.openai.codex.p02.count.token": self.token}
        worker_id = adapter.create_worker(self.contract, labels, "a" * 64, output)
        self.assertEqual(worker_id, "c" * 64)
        joined = " ".join(captured)
        self.assertIn("/runner/p02_r8_pair_count_worker_r1.py", joined)
        self.assertIn("--run", captured)
        self.assertIn("--shm-size", captured)
        self.assertIn("/run/control", joined)
        self.assertNotIn("--key-file", captured)
        self.assertNotIn("/run/secrets/r8-hmac-key", joined)
        self.assertNotIn("/output/reader-db-password", joined)
        self.assertNotIn("research-export", joined)
        self.assertNotIn("candidate_pairs", joined)

    def test_lost_worker_create_response_recovers_exact_owned_container(self):
        labels = {"org.openai.codex.p02.count.token": self.token,
                  "org.openai.codex.p02.count.contract": self.contract_hash,
                  "org.openai.codex.p02.count.input": self.contract["input"]["sha256"],
                  "org.openai.codex.p02.count.purpose": "p02-r8-pair-count-r1"}
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as temp:
            root = Path(temp)
            output = root / self.token
            output.mkdir()
            control = root / f".control-{self.token}"
            control.mkdir()
            (control / "reader-db-password").write_text("safe-secret-fixture")
            (control / "worker-control").mkdir()
            sources = runtime._expected_sources(self.contract, self.token, output)["worker"]
            worker_id = "c" * 64
            name = "p02-r8-count-worker-" + self.token
            calls = []
            def fake_run(args, seconds=30, cap=256):
                calls.append(args)
                if args[0] == "create":
                    raise runtime.RuntimeControllerError("simulated lost create response")
                if args[0:4] == ["ps", "--all", "--no-trunc", "--quiet"]:
                    return worker_id
                if args[:2] == ["inspect", "--format"]:
                    return "/" + name
                raise AssertionError(args)
            adapter = object.__new__(runtime.CountDockerRuntime)
            adapter._run = fake_run
            adapter.inspect_container = lambda cid: self._valid_worker_view(
                labels={**labels, **runtime.r23.COMPOSE_WORKER_LABELS}, sources=sources, cid=cid)
            recovered = adapter.create_worker(self.contract, labels, "a" * 64, output)
            self.assertEqual(recovered, worker_id)
            self.assertEqual(adapter.create_recovery["worker"], {"status": "RECOVERED_BY_EXACT_NAME", "id": worker_id})
            self.assertFalse(adapter.ambiguous_create)
            self.assertTrue(any("name=^" + name + "$" == value for call in calls for value in call))

    def test_create_recovery_never_inspects_working_database_identity(self):
        adapter = object.__new__(runtime.CountDockerRuntime)
        adapter.create_recovery = {"postgres": {"id": "a" * 64}}
        adapter.ambiguous_create = False
        adapter._run = lambda args, seconds=30, cap=256: runtime.WORKING_DATABASE_ID
        with self.assertRaisesRegex(runtime.RuntimeControllerError, "COUNT_CREATE_RECOVERY_ID_AMBIGUOUS"):
            adapter._recover_named_create("p02-r8-count-worker-" + self.token, "worker", {},
                                           self.contract, {})
        self.assertTrue(adapter.ambiguous_create)

    def test_empty_late_create_query_remains_ambiguous_for_both_container_roles(self):
        for role, suffix in (("postgres", "pg"), ("worker", "worker")):
            with self.subTest(role=role):
                adapter = object.__new__(runtime.CountDockerRuntime)
                adapter.create_recovery = {"postgres": {"id": "a" * 64}}
                adapter.ambiguous_create = False
                adapter._run = lambda args, seconds=30, cap=256: ""
                name = f"p02-r8-count-{suffix}-" + self.token
                with self.assertRaisesRegex(runtime.RuntimeControllerError,
                                            "COUNT_CREATE_OUTCOME_STILL_AMBIGUOUS"):
                    adapter._recover_named_create(name, role, {}, self.contract, {})
                self.assertTrue(adapter.ambiguous_create)
                self.assertEqual(adapter.create_recovery[role]["status"],
                                 "CREATE_OUTCOME_UNKNOWN_RETAINED")

    def test_docker_launch_uses_fixed_absolute_cli_and_drops_ambient_context(self):
        argv, env = runtime._docker_invocation(["info", "--format", "{{.MemTotal}}"], {
            "SystemRoot": "C:\\Windows", "USERPROFILE": "C:\\Users\\fixture",
            "PATH": "C:\\attacker", "DOCKER_HOST": "tcp://attacker:2375",
            "DOCKER_CONTEXT": "hostile", "DOCKER_CLI_PLUGIN_EXTRA_DIRS": "bad"})
        self.assertTrue(Path(argv[0]).is_absolute())
        self.assertEqual(argv[1:3], ["--host", "npipe:////./pipe/dockerDesktopLinuxEngine"])
        self.assertNotIn("DOCKER_HOST", env)
        self.assertNotIn("DOCKER_CONTEXT", env)
        self.assertNotIn("DOCKER_CLI_PLUGIN_EXTRA_DIRS", env)
        self.assertNotIn("C:\\attacker", env["PATH"])
        with self.assertRaisesRegex(runtime.RuntimeControllerError, "DOCKER_ARGUMENT_OR_WORKING_DATABASE_DENIED"):
            runtime._docker_invocation(["inspect", "container:" + runtime.WORKING_DATABASE_ID])

    def test_engine_minimum_and_shm_limits_fail_closed(self):
        required = self.contract["resource_caps"]["engine_minimum_bytes"]
        self.assertEqual(runtime.validate_engine_mem_total(str(required), required), required)
        with self.assertRaisesRegex(runtime.RuntimeControllerError, "DOCKER_ENGINE_MEMORY_BELOW_REVIEWED_MINIMUM"):
            runtime.validate_engine_mem_total(str(required - 1), required)
        with mock.patch.object(runtime.r23, "_labels_match", return_value=True), \
             mock.patch.object(runtime.r23, "_capability_contract_matches", return_value=True), \
             mock.patch.object(runtime.r23, "_docker_source_matches", return_value=True):
            view = self._valid_worker_view()
            del view["HostConfig"]["ShmSize"]
            with self.assertRaisesRegex(runtime.RuntimeControllerError, "COUNT_CONTAINER_CONTRACT_MISMATCH"):
                runtime._check_container_view(view, "b" * 64, "worker", {}, "container:" + "a" * 64,
                                              self.contract, {}, "created")

    def test_production_bounded_docker_launcher_uses_fixed_process_command_with_fake_process(self):
        adapter = object.__new__(runtime.CountDockerRuntime)
        adapter.host_execution_boundary = "PASS_CURRENT_INVOCATION_ONLY"
        adapter.deadline = time.monotonic() + 300
        adapter.cleanup_mode = False
        adapter.current_phase = "test"
        adapter.runtime_docker_failures = []
        adapter.cleanup_docker_failures = []
        class FakeProcess:
            def __init__(self):
                self.stdout = io.BytesIO(b"17179869184\n")
                self.returncode = 0
            def poll(self): return 0
            def wait(self, timeout=None): return 0
            def kill(self): pass
        with mock.patch.object(runtime.subprocess, "Popen", return_value=FakeProcess()) as popen:
            result = adapter._run(["info", "--format", "{{.MemTotal}}"], 10, 32)
        self.assertEqual(result, "17179869184")
        args, kwargs = popen.call_args
        self.assertEqual(args[0][0], str(runtime.DOCKER_EXE))
        self.assertEqual(args[0][1:3], ["--host", "npipe:////./pipe/dockerDesktopLinuxEngine"])
        self.assertIsNot(kwargs["env"], os.environ)
        self.assertNotIn("DOCKER_HOST", kwargs["env"])

    def test_acl_verifier_uses_absolute_powershell_and_does_not_change_acl(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as temp:
            target = Path(temp)
            adapter = object.__new__(runtime.CountDockerRuntime)
            completed = subprocess.CompletedProcess(args=[], returncode=0, stdout=b"{}", stderr=b"")
            with mock.patch.object(runtime.subprocess, "run", return_value=completed) as run, \
                 mock.patch.object(runtime.r23, "validate_acl_report") as validate:
                adapter._run_acl(target, set_acl=False, directory=True)
            argv, kwargs = run.call_args.args[0], run.call_args.kwargs
            self.assertEqual(argv[0], str(runtime.POWERSHELL_EXE))
            self.assertTrue(Path(argv[0]).is_absolute())
            self.assertEqual(kwargs["env"]["PATH"], r"C:\Windows\System32")
            self.assertIn("Get-Acl", argv[-1])
            self.assertNotIn("Set-Acl", argv[-1])
            validate.assert_called_once()

    def test_host_launcher_acl_numeric_mask_rejects_delete_acl_and_ownership_rights(self):
        protected = {"SYSTEM", "Administrators", "TrustedInstaller"}
        mutation_flags = [0x00010000, 0x00000040, 0x00040000, 0x00080000]
        for rights in mutation_flags:
            with self.subTest(rights=rights):
                rules = [{"sid": "BUILTIN\\Users", "type": "Allow", "rights": rights}]
                self.assertTrue(runtime.host_acl_has_untrusted_mutation("SYSTEM", rules, protected))
        self.assertFalse(runtime.host_acl_has_untrusted_mutation(
            "SYSTEM", [{"sid": "SYSTEM", "type": "Allow", "rights": runtime.HOST_MUTATION_RIGHTS_MASK}], protected))
        self.assertTrue(runtime.host_acl_has_untrusted_mutation(
            "BUILTIN\\Users", [], protected))
        source = inspect.getsource(runtime.CountDockerRuntime.verify_host_execution_boundary)
        self.assertIn("[int64]$rule.FileSystemRights", source)
        self.assertIn("$rights -band $mutationMask", source)
        self.assertIn("cursor = executable.parent", source)
        self.assertIn("if parent == cursor", source)
        self.assertNotIn("FileSystemRights.ToString", source)

    def test_run_stays_blocked_without_trusted_coordinator_issuer(self):
        with self.assertRaisesRegex(runtime.RuntimeControllerError,
                                    "TRUSTED_COORDINATOR_ISSUANCE_BOUNDARY_UNCONFIGURED"):
            runtime._require_trusted_issuance_boundary()

    def test_signed_one_use_admission_binds_scope_pins_review_token_expiry_and_atomic_replay(self):
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
        private = Ed25519PrivateKey.generate()
        public = private.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        pins = {"runtime/controller.py": "a" * 64, "runtime/worker.py": "b" * 64}
        now = datetime.now(timezone.utc)
        payload = {"record_version": 1, "scope": "P02_R24_COUNT_ONLY",
                   "contract_sha256": self.contract_hash, "artifact_sha256": pins,
                   "independent_review_sha256": "c" * 64,
                   "independent_review_verdict": "APPROVE", "run_token": self.token,
                   "issued_at_utc": now.isoformat(),
                   "expires_at_utc": (now + timedelta(minutes=10)).isoformat()}
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"),
                               ensure_ascii=False).encode()
        signature = base64.urlsafe_b64encode(private.sign(canonical)).decode().rstrip("=")
        envelope = json.dumps({"payload": payload, "signature": signature}, sort_keys=True,
                              separators=(",", ":")).encode()
        consumed = set()
        lock = threading.Lock()
        def fixture_ledger(token, expires, payload_digest):
            with lock:
                if token in consumed:
                    return False
                consumed.add(token)
                return True
        verified = runtime.verify_signed_one_use_admission(
            envelope, issuer_public_key=public, contract_sha256=self.contract_hash,
            artifact_sha256=pins, independent_review_sha256="c" * 64,
            run_token=self.token, consume_once=fixture_ledger, now=now)
        self.assertEqual(verified, payload)
        with self.assertRaisesRegex(runtime.RuntimeControllerError,
                                    "SIGNED_ADMISSION_REPLAY_OR_TOKEN_CONFLICT"):
            runtime.verify_signed_one_use_admission(
                envelope, issuer_public_key=public, contract_sha256=self.contract_hash,
                artifact_sha256=pins, independent_review_sha256="c" * 64,
                run_token=self.token, consume_once=fixture_ledger, now=now)

    def test_signed_one_use_admission_rejects_modified_pins_and_expiry(self):
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
        private = Ed25519PrivateKey.generate()
        public = private.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        pins = {"runtime/controller.py": "a" * 64}
        now = datetime.now(timezone.utc)
        payload = {"record_version": 1, "scope": "P02_R24_COUNT_ONLY",
                   "contract_sha256": self.contract_hash, "artifact_sha256": pins,
                   "independent_review_sha256": "c" * 64,
                   "independent_review_verdict": "APPROVE", "run_token": self.token,
                   "issued_at_utc": now.isoformat(),
                   "expires_at_utc": (now - timedelta(seconds=1)).isoformat()}
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
        sig = base64.urlsafe_b64encode(private.sign(canonical)).decode().rstrip("=")
        envelope = json.dumps({"payload": payload, "signature": sig}, sort_keys=True,
                              separators=(",", ":")).encode()
        with self.assertRaisesRegex(runtime.RuntimeControllerError,
                                    "SIGNED_ADMISSION_SCOPE_OR_PROVENANCE_MISMATCH"):
            runtime.verify_signed_one_use_admission(
                envelope, issuer_public_key=public, contract_sha256=self.contract_hash,
                artifact_sha256={"runtime/controller.py": "d" * 64},
                independent_review_sha256="c" * 64, run_token=self.token,
                consume_once=lambda *_: self.fail("ledger must not run"), now=now)
        with self.assertRaisesRegex(runtime.RuntimeControllerError,
                                    "SIGNED_ADMISSION_EXPIRED_OR_NOT_YET_VALID"):
            runtime.verify_signed_one_use_admission(
                envelope, issuer_public_key=public, contract_sha256=self.contract_hash,
                artifact_sha256=pins, independent_review_sha256="c" * 64,
                run_token=self.token, consume_once=lambda *_: self.fail("ledger must not run"), now=now)

    def test_locked_source_identity_is_checked_before_restore(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as temp:
            path = Path(temp) / "fixture.dump"
            path.write_bytes(b"offline-source-fixture")
            adapter = object.__new__(runtime.CountDockerRuntime)
            adapter.source_lock = path.open("rb")
            adapter.source_lock_stat = os.fstat(adapter.source_lock.fileno())
            adapter.source_lock_expected = {"path": path, "size": path.stat().st_size,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
            expected = adapter.source_lock_expected["sha256"]
            commands = []
            adapter._run = lambda args, seconds=30, cap=256: (
                commands.append(args) or f"{expected}  /input/source.dump")
            with mock.patch.object(runtime.r23.DockerRuntime, "restore_once", return_value=None) as restore:
                adapter.restore_once("a" * 64, "fixture.dump", 1)
            restore.assert_called_once()
            self.assertEqual(commands[0], ["exec", "a" * 64, "sha256sum", "--", "/input/source.dump"])
            self.assertEqual(adapter.restore_side_source_status,
                             "RESTORE_CONTAINER_BYTES_HASH_MATCHED_BEFORE_RESTORE")
            self.assertEqual(adapter.source_restore_status,
                             "RESTORE_SIDE_AND_HOST_BYTES_MATCHED_BEFORE_AFTER_RESTORE")
            self.assertIsNone(adapter.source_lock)
            adapter.source_lock = path.open("r+b")
            adapter.source_lock_stat = os.fstat(adapter.source_lock.fileno())
            adapter.source_lock_expected = {"path": path, "size": path.stat().st_size,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
            adapter._run = lambda args, seconds=30, cap=256: "0" * 64 + "  /input/source.dump"
            with mock.patch.object(runtime.r23.DockerRuntime, "restore_once") as restore:
                with self.assertRaisesRegex(runtime.RuntimeControllerError, "RESTORE_SIDE_SOURCE_BYTES_MISMATCH"):
                    adapter.restore_once("a" * 64, "fixture.dump", 1)
            restore.assert_not_called()
            adapter.source_lock = path.open("r+b")
            adapter.source_lock_stat = os.fstat(adapter.source_lock.fileno())
            adapter.source_lock_expected = {"path": path, "size": path.stat().st_size,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
            def mutate_during_restore(*args):
                adapter.source_lock.seek(0)
                adapter.source_lock.write(b"X" * path.stat().st_size)
                adapter.source_lock.flush()
            adapter._run = lambda args, seconds=30, cap=256: f"{adapter.source_lock_expected['sha256']}  /input/source.dump"
            with mock.patch.object(runtime.r23.DockerRuntime, "restore_once", side_effect=mutate_during_restore):
                with self.assertRaisesRegex(runtime.RuntimeControllerError, "PINNED_INPUT_LOCKED_BYTES_MISMATCH"):
                    adapter.restore_once("a" * 64, "fixture.dump", 1)
            self.assertIsNone(adapter.source_lock)
            adapter.source_lock = path.open("rb")
            adapter.source_lock_stat = os.fstat(adapter.source_lock.fileno())
            adapter.source_lock_expected = {"path": path, "size": path.stat().st_size, "sha256": "0" * 64}
            with mock.patch.object(runtime.r23.DockerRuntime, "restore_once", return_value=None):
                with self.assertRaisesRegex(runtime.RuntimeControllerError, "PINNED_INPUT_LOCKED_BYTES_MISMATCH"):
                    adapter.restore_once("a" * 64, "fixture.dump", 1)
            self.assertIsNone(adapter.source_lock)

    def test_atomic_grant_reservation_rejects_replay(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as temp:
            root = Path(temp)
            grant = root / "grant.json"
            review = root / "review.json"
            grant.write_text("{}")
            review.write_text("{}")
            state = root / "run-state"
            marker = runtime.reserve_grant_once(self.token, contract_hash=self.contract_hash,
                grant_path=grant, review_path=review, state_dir=state)
            self.assertTrue(marker.is_file())
            with self.assertRaises(FileExistsError):
                runtime.reserve_grant_once(self.token, contract_hash=self.contract_hash,
                    grant_path=grant, review_path=review, state_dir=state)

    def test_controller_gate_is_atomically_published_in_readonly_control_mount(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as temp:
            root = Path(temp)
            output = root / self.token
            output.mkdir()
            control = root / f".control-{self.token}" / "worker-control"
            control.mkdir(parents=True)
            adapter = object.__new__(runtime.CountDockerRuntime)
            acl_events = []
            adapter._run_acl = lambda path, *, set_acl, directory=None: acl_events.append((path.name, set_acl))
            adapter.authorize_count(output, self.contract_hash, self.contract["input"]["sha256"])
            gate = control / "authorize-count.json"
            self.assertEqual(json.loads(gate.read_text()), {
                "authorize": True, "contract_sha256": self.contract_hash,
                "input_sha256": self.contract["input"]["sha256"]})
            self.assertFalse(gate.with_name(f".authorize-count.{os.getpid()}.tmp").exists())
            self.assertEqual(acl_events, [(f".authorize-count.{os.getpid()}.tmp", True),
                                          ("authorize-count.json", False)])
            mounts = runtime._expected_sources(self.contract, self.token, output)
            self.assertEqual(mounts["worker"]["/run/control"], control)
            self.assertNotEqual(mounts["worker"]["/run/secrets/reader-db-password"], output / "reader-db-password")

    def test_exact_scope_grant_binds_review_source_resources_and_denies_key_or_rows(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as temp:
            root = Path(temp)
            review_path = root / "independent-review.json"
            grant_path = root / "count-grant.json"
            now = datetime.now(timezone.utc)
            pins = {"source.py": "b" * 64}
            review = {"record_version": 1, "verdict": "APPROVE",
                      "contract_sha256": self.contract_hash, "artifact_sha256": pins,
                      "reviewer_id": "independent-reviewer",
                      "reviewed_at_utc": (now - timedelta(seconds=2)).isoformat()}
            review_path.write_text(json.dumps(review, sort_keys=True))
            review["path"] = review_path.relative_to(Path.cwd()).as_posix()
            grant = {
                "status": "AUTHORIZED", "verdict": "APPROVE", "scope": "P02_R24_COUNT_ONLY",
                "runtime_authorized": True, "run_token": self.token,
                "contract_sha256": self.contract_hash, "input_sha256": self.contract["input"]["sha256"],
                "input_bytes": self.contract["input"]["bytes"],
                "expected_source_rows": self.contract["input"]["expected_total_rows"],
                "expected_segment_rows": self.contract["input"]["expected_segment_rows"],
                "resource_caps": self.contract["resource_caps"], "count_budgets": self.contract["count_budgets"],
                "artifact_sha256": pins,
                "owner_policy_packet_sha256": package.sha256_file(Path.cwd() / self.contract["authorization"]["owner_policy_packet_path"]),
                "owner_scope_path": self.contract["authorization"]["owner_execution_scope_path"],
                "owner_scope_sha256": self.contract["authorization"]["owner_execution_scope_sha256"],
                "independent_review_path": review["path"],
                "independent_review_sha256": package.sha256_file(review_path),
                "independent_review_verdict": "APPROVE", "independent_reviewer_id": "independent-reviewer",
                "issued_by_coordinator": True, "issued_at_utc": now.isoformat(),
                "expires_at_utc": (now + timedelta(hours=1)).isoformat(),
                "hmac_key_authorized": False, "row_level_output_authorized": False,
            }
            grant_path.write_text(json.dumps(grant, sort_keys=True))
            self.assertEqual(runtime.validate_grant(grant, review, contract=self.contract,
                contract_hash=self.contract_hash, pins=pins, grant_path=grant_path), self.token)
            grant["row_level_output_authorized"] = True
            with self.assertRaisesRegex(runtime.RuntimeControllerError, "FRESH_EXACT_COUNT_GRANT_REQUIRED"):
                runtime.validate_grant(grant, review, contract=self.contract,
                    contract_hash=self.contract_hash, pins=pins, grant_path=grant_path)

    def test_run_without_exact_grant_refuses_before_runtime_adapter(self):
        with mock.patch.object(runtime.package, "offline_preflight",
                               return_value={"status": "READY_FOR_INDEPENDENT_REVIEW"}), \
             mock.patch.object(runtime, "CountDockerRuntime", side_effect=AssertionError("runtime must not start")), \
             mock.patch("builtins.print") as output:
            status = runtime.main(["--run"])
        self.assertEqual(status, 3)
        refusal = json.loads(output.call_args.args[0])
        self.assertEqual(refusal["code"], "FRESH_REVIEW_AND_COORDINATOR_GRANT_REQUIRED")
        self.assertIs(refusal["docker_started"], False)

    def test_main_keeps_committed_success_exit_zero_when_stdout_pipe_breaks(self):
        class BrokenOutput:
            def write(self, _value):
                raise BrokenPipeError("closed downstream pipe")
            def flush(self):
                raise BrokenPipeError("closed downstream pipe")
            def close(self):
                raise BrokenPipeError("already closed")

        with tempfile.TemporaryDirectory(dir=Path.cwd()) as temp:
            root = Path(temp)
            contract_path = root / "contract.json"
            contract_path.write_text(json.dumps(self.contract), encoding="utf-8")
            review_path = root / "review.json"
            review_path.write_text(json.dumps({"verdict": "APPROVE"}), encoding="utf-8")
            grant_path = root / "grant.json"
            grant_path.write_text(json.dumps({
                "independent_review_path": "review.json",
                "independent_review_sha256": hashlib.sha256(review_path.read_bytes()).hexdigest(),
            }), encoding="utf-8")
            calls = []
            broken_output = BrokenOutput()
            with mock.patch.object(runtime, "ROOT", root), \
                 mock.patch.object(runtime, "CONTRACT_PATH", contract_path), \
                 mock.patch.object(runtime.package, "offline_preflight",
                                   return_value={"status": "READY_FOR_INDEPENDENT_REVIEW"}), \
                 mock.patch.object(runtime.package, "_load_contract", return_value=self.contract), \
                 mock.patch.object(runtime.package, "runtime_artifact_pins", return_value={"fixture": "a" * 64}), \
                 mock.patch.object(runtime, "validate_grant", return_value=self.token), \
                 mock.patch.object(runtime, "_require_trusted_issuance_boundary"), \
                 mock.patch.object(runtime, "reserve_grant_once"), \
                 mock.patch.object(runtime, "CountDockerRuntime", return_value=object()), \
                 mock.patch.object(runtime, "runtime_output_path", return_value=root / "output"), \
                 mock.patch.object(runtime, "orchestrate", side_effect=lambda *a, **k: calls.append("committed") or {"status": "COUNT_COMPLETE"}), \
                 mock.patch.object(runtime.sys, "stdout", broken_output), \
                 mock.patch.object(runtime.sys, "stderr", io.StringIO()) as stderr:
                status = runtime.main(["--run", "--grant", str(grant_path),
                                       "--independent-review", str(review_path)])
                redirected_stdout = runtime.sys.stdout
                if redirected_stdout is not None and redirected_stdout is not broken_output:
                    redirected_stdout.close()
            self.assertEqual(status, 0)
            self.assertEqual(calls, ["committed"])
            self.assertEqual(stderr.getvalue(), "")

    def test_cleanup_failure_forces_failed_and_retains_ambiguous_output(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as temp:
            fake = FakeExecutor(self.contract, Path(temp) / self.token, fail_remove="b" * 64)
            with self.assertRaises(runtime.RuntimeControllerError):
                self._run_fake(fake)
            self.assertEqual(fake.receipt["status"], "FAILED")
            self.assertEqual(fake.receipt["cleanup"]["worker"], "IDENTITY_OR_REMOVE_UNVERIFIED")
            self.assertNotIn("cleanup_output", fake.events)
            self.assertIsNone(fake.published_result)

    def test_unresolved_create_outcome_retains_dependent_container_and_owned_paths(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as temp:
            output = Path(temp) / self.token
            fake = FakeExecutor(self.contract, output)
            fake.ambiguous_create = True
            with self.assertRaisesRegex(runtime.RuntimeControllerError, "COUNT_WORKER_CREATE_ID_INVALID"):
                self._run_fake(fake)
            self.assertEqual(fake.states["a" * 64], "running")
            self.assertTrue(output.is_dir())
            self.assertEqual(fake.receipt["cleanup"]["postgres"], "NOT_REMOVED_NAMESPACE_UNVERIFIED")
            self.assertEqual(fake.receipt["create_recovery"]["worker"]["status"], "CREATE_OUTCOME_UNKNOWN_RETAINED")
            self.assertEqual(fake.receipt["cleanup"]["output"], "RETAINED_CREATE_OUTCOME_UNKNOWN")
            self.assertEqual(fake.receipt["cleanup"]["control"], "RETAINED_CREATE_OUTCOME_UNKNOWN")

    def test_ambiguous_postgres_create_retains_output_and_control_paths(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as temp:
            output = Path(temp) / self.token
            fake = FakeExecutor(self.contract, output)
            fake.ambiguous_create_role = "postgres"
            with self.assertRaisesRegex(runtime.RuntimeControllerError,
                                        "COUNT_CREATE_OUTCOME_STILL_AMBIGUOUS"):
                self._run_fake(fake)
            self.assertTrue(output.is_dir())
            self.assertEqual(fake.receipt["cleanup"]["postgres"], "CREATE_OUTCOME_UNKNOWN_RETAINED")
            self.assertEqual(fake.receipt["cleanup"]["output"], "RETAINED_CREATE_OUTCOME_UNKNOWN")
            self.assertEqual(fake.receipt["cleanup"]["control"], "RETAINED_CREATE_OUTCOME_UNKNOWN")


if __name__ == "__main__":
    unittest.main()
