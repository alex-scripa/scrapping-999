from __future__ import annotations

import base64
import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
import struct
import subprocess
import threading
import time
import sys
import tempfile
import types
import unittest
import stat
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from io import StringIO

FIXTURE_DIR = Path(__file__).resolve().parents[2] / "docs/evidence/p02/r8-export/runtime-package/r24-candidate-pair-count/fixture-only-r24"
sys.path.insert(0, str(FIXTURE_DIR))
import fixture_postgres_docker_adapter_r24 as adapter


def _key_pair_for_fixture_test():
    key_type = b"ssh-ed25519"
    blob = struct.pack(">I", len(key_type)) + key_type + struct.pack(">I", 32) + bytes(range(32))
    encoded = base64.b64encode(blob).decode("ascii")
    fingerprint = adapter._public_key_fingerprint("ssh-ed25519", encoded)
    return encoded, fingerprint


def _inventory_and_authorization(temp: Path):
    public_key, fingerprint = _key_pair_for_fixture_test()
    known_hosts = temp / "known_hosts.fixture-test"
    known_hosts.write_text(f"r24-fixture.example.invalid ssh-ed25519 {public_key}\n", encoding="ascii")
    ssh_client = temp / "ssh.fixture-test.exe"
    ssh_client.write_bytes(b"fake-ssh-client-pinned-for-offline-test")
    root = "/opt/p02-r24/fixture"
    inventory = {
        "record_version": 1, "status": "VERIFIED_BY_INDEPENDENT_REVIEWER",
        "inventory_id": "offline-fixture-inventory", "immutable_vm_id": "vm-fixture-test-only",
        "fqdn": "r24-fixture.example.invalid", "ssh_port": 22, "ssh_user": "fixture_runner",
        "ssh_host_key_type": "ssh-ed25519", "ssh_host_public_key": public_key,
        "ssh_host_key_sha256": fingerprint, "known_hosts_path": str(known_hosts.resolve()),
        "known_hosts_sha256": hashlib.sha256(known_hosts.read_bytes()).hexdigest(),
        "ssh_client_path": str(ssh_client.resolve()),
        "ssh_client_sha256": hashlib.sha256(ssh_client.read_bytes()).hexdigest(),
        "remote_runner_path": root + "/fixture-only-r24/fixture_postgres_docker_adapter_r24.py",
        "remote_runner_sha256": adapter.REMOTE_ARTIFACTS["fixture-only-r24/fixture_postgres_docker_adapter_r24.py"],
        "remote_runner_uid": 0, "remote_runner_mode": 0o444,
        "remote_python_path": "/usr/bin/python3", "remote_python_sha256": "c" * 64,
        "remote_python_uid": 0, "remote_python_mode": 0o755,
        "remote_fixture_root": "/var/lib/p02-r24-fixture", "remote_artifact_root": root,
        "remote_artifact_root_uid": 0, "remote_artifact_root_mode": 0o555,
        "remote_artifacts_sha256": adapter.REMOTE_ARTIFACTS,
        "engine_id": "engine-fixture-test-only", "operating_system": "Linux fixture test",
        "architecture": "x86_64", "server_version": "fixture-test-version",
        "memory_bytes": 3 * 1024 * 1024 * 1024,
        "docker_executable": "/usr/bin/docker", "docker_executable_sha256": "d" * 64,
        "docker_executable_uid": 0,
        "postgres_image_id": "sha256:" + "a" * 64,
        "worker_image_id": "sha256:" + "b" * 64,
        "pre_run_containers": [], "pre_run_networks": [], "pre_run_volumes": [],
        "cleanup_owner_identity": "fixture-runner-service-test-only", "cleanup_owner_uid": 2101,
        "remote_fixture_root_uid": 2101, "remote_fixture_root_mode": 0o700,
        "trust_verifier_identity": "injected-fake-verifier-test-only",
        "ledger_interface_identity": "injected-fake-ledger-test-only",
        "read_only_inventory_sha256": "c" * 64,
    }
    raw = json.dumps(inventory, sort_keys=True, separators=(",", ":")).encode("utf-8")
    now = datetime(2026, 11, 7, 9, 30, tzinfo=timezone.utc)
    authorization = {
        "record_version": 1, "scope": adapter.SCOPE,
        "inventory_sha256": hashlib.sha256(raw).hexdigest(),
        "fixture_spec_sha256": adapter.SPEC_SHA256,
        "fixture_package_sha256": adapter.PACKAGE_SHA256,
        "runtime_source_pins_sha256": hashlib.sha256(
            (adapter.R24_PACKAGE_DIR / "source-pins-r24.json").read_bytes()).hexdigest(),
        "source_sha256": adapter.SOURCE_SHA256, "run_token": "f" * 24,
        "cleanup_owner_identity": inventory["cleanup_owner_identity"],
        "issued_at_utc": now.isoformat(), "expires_at_utc": (now + timedelta(minutes=5)).isoformat(),
        "signature": "offline-test-only-fake-signature-material-0000000000000000",
    }
    auth_raw = json.dumps(authorization, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return inventory, raw, auth_raw, now


class FakeGate:
    def __init__(self, events, *, allowed=True):
        self.events = events
        self.allowed = allowed

    def verify(self, authorization, inventory, raw):
        self.events.append("gate")
        return (self.allowed and inventory.get("engine_id") == "engine-fixture-test-only"
                and authorization.get("inventory_sha256") == hashlib.sha256(raw).hexdigest())


class FakeRemoteGate:
    def __init__(self):
        self.events = []

    def verify_remote(self, authorization, inventory, inventory_raw, operation, payload):
        self.events.append((operation, payload.copy()))
        return (authorization.get("inventory_sha256") == hashlib.sha256(inventory_raw).hexdigest()
                and authorization.get("run_token") == "f" * 24
                and inventory.get("engine_id") == "engine-fixture-test-only")


def _stateful_remote_agent(temp: Path, *, containers=None, docker=None, stage_verified=False):
    inventory, inventory_raw, authorization_raw, now = _inventory_and_authorization(temp)
    authorization = json.loads(authorization_raw)
    fixture_root = temp / "remote-run-root"
    artifact_root = temp / "remote-artifact-root"
    fixture_root.mkdir(mode=0o700)
    artifact_root.mkdir(mode=0o700)
    run_root = fixture_root / authorization["run_token"]
    run_root.mkdir(mode=0o700)
    state_path = run_root / ".owner.json"
    state = {"record_version": 1, "token": authorization["run_token"],
        "authorization_sha256": hashlib.sha256(json.dumps(authorization, sort_keys=True,
            separators=(",", ":")).encode()).hexdigest(),
        "inventory_sha256": hashlib.sha256(inventory_raw).hexdigest(),
        "cleanup_owner_identity": inventory["cleanup_owner_identity"],
        "cleanup_owner_uid": inventory["cleanup_owner_uid"],
        "work_deadline_monotonic": 190.0, "whole_deadline_monotonic": 280.0,
        "containers": containers or {"postgres": {"status": "PREPARED", "id": None},
                                      "worker": {"status": "PREPARED", "id": None}},
        "verified_stage": None,
        "status": "PREPARED"}
    if stage_verified:
        state["verified_stage"] = {"authorization_sha256": state["authorization_sha256"],
            "inventory_sha256": state["inventory_sha256"],
            "artifact_map_sha256": hashlib.sha256(json.dumps(adapter.REMOTE_ARTIFACTS, sort_keys=True,
                separators=(",", ":")).encode()).hexdigest(),
            "engine_id": inventory["engine_id"], "container_ids": [], "network_ids": [],
            "volume_names": [], "image_ids": [inventory["postgres_image_id"], inventory["worker_image_id"]]}
    state_path.write_text(json.dumps(state, sort_keys=True, separators=(",", ":")), encoding="ascii")
    fake_docker = docker or (lambda command, **kwargs:
        subprocess.CompletedProcess(command, 0, stdout=b"", stderr=b""))
    agent = adapter.RemoteDockerFixtureAgent(inventory, gate_verifier=FakeRemoteGate(),
        run_process=fake_docker, clock=lambda: 100.0)
    agent._roots = lambda: (fixture_root, artifact_root)
    agent._identity = lambda role, cid, name, token, postgres_id=None: {
        "container_id": cid, "name": name, "token": token,
        "image_id": inventory[role + "_image_id"]}
    original_stat = Path.stat
    def remote_stat(path, *args, **kwargs):
        result = original_stat(path, *args, **kwargs)
        candidate = Path(path)
        try:
            under_root = candidate.resolve().is_relative_to(fixture_root.resolve())
        except Exception:
            under_root = False
        if candidate.resolve() == fixture_root.resolve():
            return types.SimpleNamespace(st_uid=inventory["cleanup_owner_uid"],
                st_mode=stat.S_IFDIR | 0o700)
        if under_root:
            mode = 0o700 if stat.S_ISDIR(result.st_mode) else 0o600
            return types.SimpleNamespace(st_uid=inventory["cleanup_owner_uid"],
                st_mode=stat.S_IFMT(result.st_mode) | mode)
        return result
    Path.stat = remote_stat
    def dispatch(operation, payload):
        return agent.dispatch({"operation": operation, "inventory": inventory,
            "inventory_raw_b64": base64.b64encode(inventory_raw).decode(),
            "authorization": authorization, "payload": payload})
    return inventory, authorization, state_path, agent, dispatch, original_stat


class FakeProcessExecutor:
    PG_ID = "a" * 64
    WORKER_ID = "b" * 64

    def __init__(self, inventory, *, cleanup_failure=None, lost_create=None, lost_count=False,
                 ambiguous_recovery=False, restore_mismatch=False, postflight_failure=False):
        self.inventory = inventory
        self.events = []
        self.cleanup_failure = cleanup_failure
        self.lost_create = lost_create
        self.lost_count = lost_count
        self.ambiguous_recovery = ambiguous_recovery
        self.restore_mismatch = restore_mismatch
        self.postflight_failure = postflight_failure

    def _event(self, name): self.events.append(name)
    def verify_remote_runner(self, inventory): self._event("verify_runner")
    def preflight(self, payload):
        self._event("preflight")
        return {"engine_id": self.inventory["engine_id"], "container_ids": [],
                "network_ids": [], "volume_names": [],
                "image_ids": [self.inventory["postgres_image_id"], self.inventory["worker_image_id"]]}
    def postflight(self, payload):
        self._event("postflight")
        if self.postflight_failure:
            raise adapter.FixtureAdapterError("simulated postflight failure")
        return self.preflight(payload)
    def finalize_paths(self, payload): self._event("finalize_paths"); return {"status":"SERVER_RUN_STATE_FINALIZED"}
    def prepare(self, payload): self._event("prepare")
    def create(self, role, payload):
        self._event("create_" + role)
        if self.lost_create == role:
            raise adapter.ProcessOutcomeUnknown("lost test response")
        return {"container_id": self.PG_ID if role == "postgres" else self.WORKER_ID}
    def recover_exact(self, role, payload):
        self._event("recover_" + role)
        if self.ambiguous_recovery:
            return {"recovery": "CREATE_OUTCOME_UNKNOWN_RETAINED"}
        return {"recovery": "EXACT_IDENTITY_RECOVERED",
                "container_id": self.PG_ID if role == "postgres" else self.WORKER_ID}
    def inspect(self, role, payload):
        self._event("inspect_" + role)
        return {"container_id": payload["container_id"], "name": payload["name"],
                "token": payload["token"], "image_id": payload["expected_image_id"]}
    def start_postgres(self, payload): self._event("start_postgres")
    def restore(self, payload):
        self._event("restore")
        return {"host_sha256_before": adapter.SOURCE_SHA256,
                "container_sha256_before": ("0" * 64 if self.restore_mismatch else adapter.SOURCE_SHA256),
                "host_sha256_after": adapter.SOURCE_SHA256,
                "container_sha256_after": adapter.SOURCE_SHA256, "mount_readonly": True}
    def run_count(self, payload):
        self._event("count")
        if self.lost_count:
            raise adapter.ProcessOutcomeUnknown("REMOTE_COUNT_OUTCOME_UNKNOWN_RETAINED")
        return {"status": "COUNT_RESULT_STAGED", **adapter.EXPECTED, "elapsed_seconds": 0.01}
    def cleanup(self, role, payload):
        self._event("cleanup_" + role)
        if self.cleanup_failure == role:
            raise adapter.FixtureAdapterError("simulated cleanup failure")
        return {"status": "REMOVED_EXACT_IDENTITY"}
    def cleanup_paths(self, payload):
        self._event("cleanup_paths")
        return {"status": "OWNED_PATHS_REMOVED"}


class PostgresDockerFixtureAdapterTests(unittest.TestCase):
    def test_remote_agent_ignores_ssh_hangup_for_bounded_cleanup(self):
        calls = []
        signal_stub = type("SignalStub", (), {
            "SIGHUP": 1, "SIG_IGN": object(),
            "signal": staticmethod(lambda signum, handler: calls.append((signum, handler)))})
        original_signal = adapter.signal
        adapter.signal = signal_stub
        try:
            adapter._ignore_ssh_session_hangup()
        finally:
            adapter.signal = original_signal
        self.assertEqual(calls, [(1, signal_stub.SIG_IGN)])

    def _adapter(self, temp, *, gate_allowed=True, **executor_options):
        inventory, inv_raw, auth_raw, now = _inventory_and_authorization(temp)
        executor = FakeProcessExecutor(inventory, **executor_options)
        events = executor.events
        adapter_under_test = adapter.FixtureAdapter(
            gate=FakeGate(events, allowed=gate_allowed), executor=executor,
            receipt_writer=lambda token, receipt: events.append("receipt") or "e" * 64,
            clock=lambda: now)
        return inventory, inv_raw, auth_raw, executor, events, adapter_under_test

    def test_unknown_inventory_or_identity_fails_before_process_dispatch(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as name:
            temp = Path(name)
            _inventory, inv_raw, auth_raw, executor, events, subject = self._adapter(temp)
            bad_inventory = json.loads(inv_raw)
            bad_inventory["unexpected_endpoint_fallback"] = "ambient"
            with self.assertRaisesRegex(adapter.FixtureAdapterError, "FIXTURE_INVENTORY_SCHEMA_MISMATCH"):
                subject.run(json.dumps(bad_inventory).encode(), auth_raw)
            self.assertEqual(events, [])
            wrong_id = json.loads(inv_raw)
            wrong_id["engine_id"] = "unknown-engine"
            wrong_raw = json.dumps(wrong_id, sort_keys=True, separators=(",", ":")).encode()
            wrong_auth = json.loads(auth_raw)
            wrong_auth["inventory_sha256"] = hashlib.sha256(wrong_raw).hexdigest()
            with self.assertRaisesRegex(adapter.FixtureAdapterError, "FRESH_FIXTURE_TRUST_GATE_DENIED"):
                subject.run(wrong_raw, json.dumps(wrong_auth).encode())
            self.assertEqual(events, ["gate"])
            self.assertEqual(executor.events, ["gate"])

    def test_inventory_operator_paths_are_accepted_by_posix_remote_validation(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as name:
            _inventory, raw, _authorization, _now = _inventory_and_authorization(Path(name))
            original_path = adapter.Path
            class NonOpeningPosixPath(PurePosixPath):
                def is_file(self):
                    raise AssertionError("remote validation must not open an operator-local path")
                def is_symlink(self):
                    raise AssertionError("remote validation must not inspect an operator-local path")
            adapter.Path = NonOpeningPosixPath
            try:
                checked = adapter.validate_inventory(raw, check_local_files=False)
            finally:
                adapter.Path = original_path
            self.assertEqual(checked["known_hosts_path"], _inventory["known_hosts_path"])

    def test_vm_cleanup_postgres_refuses_live_or_unresolved_worker_dependency(self):
        for worker_status in ("OWNED", "AMBIGUOUS"):
            with tempfile.TemporaryDirectory(dir=Path.cwd()) as name:
                temp = Path(name)
                _inventory, authorization, _state_path, _agent, dispatch, original_stat = _stateful_remote_agent(
                    temp, containers={"postgres": {"status": "OWNED", "id": "a" * 64},
                                      "worker": {"status": worker_status, "id": "b" * 64}}, stage_verified=True)
                try:
                    with self.subTest(worker_status=worker_status), self.assertRaisesRegex(
                            adapter.FixtureAdapterError, "FIXTURE_RESOURCE_DEPENDENCY_ACTIVE"):
                        dispatch("cleanup_postgres", {"container_id": "a" * 64,
                            "name": "p02-r24-fixture-pg-" + authorization["run_token"],
                            "token": authorization["run_token"]})
                finally:
                    Path.stat = original_stat

    def test_finalize_uses_whole_cleanup_deadline_after_work_deadline(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as name:
            _inventory, raw, auth_raw, _now = _inventory_and_authorization(Path(name))
            inventory = adapter.validate_inventory(raw)
            authorization = json.loads(auth_raw)
            calls = []
            executor = adapter.SSHRemoteProcessExecutor(inventory,
                run_process=lambda command, **kwargs: calls.append((command, kwargs)) or
                    subprocess.CompletedProcess(command, 0, stdout=b'{"status":"PASS","status_paths":"SERVER_RUN_STATE_FINALIZED"}', stderr=b""))
            executor.set_authorization(authorization, raw)
            executor.set_deadlines(95.0, 180.0)
            original_monotonic = adapter.time.monotonic
            adapter.time.monotonic = lambda: 95.0
            try:
                result = executor.finalize_paths({"token": authorization["run_token"],
                    "cleanup_owner_identity": inventory["cleanup_owner_identity"]})
            finally:
                adapter.time.monotonic = original_monotonic
            self.assertEqual(result["status"], "SERVER_RUN_STATE_FINALIZED")
            self.assertEqual(calls[0][1]["timeout"], 15)

    def test_vm_run_count_timeout_cancels_exact_worker_and_retains_outcome_state(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as name:
            temp = Path(name)
            events = []
            running = [True]
            def docker(command, **kwargs):
                args = command[3:]
                events.append(tuple(args))
                if args[0] == "wait":
                    raise subprocess.TimeoutExpired(command, kwargs["timeout"])
                if args[0] == "inspect":
                    return subprocess.CompletedProcess(command, 0,
                        stdout=json.dumps({"Running": running[0]}).encode(), stderr=b"")
                if args[0] == "kill":
                    running[0] = False
                return subprocess.CompletedProcess(command, 0, stdout=b"", stderr=b"")
            state = {"postgres": {"status": "OWNED", "id": "a" * 64},
                     "worker": {"status": "OWNED", "id": "b" * 64}}
            _inventory, authorization, state_path, _agent, dispatch, original_stat = _stateful_remote_agent(
                temp, containers=state, docker=docker, stage_verified=True)
            self.addCleanup(setattr, Path, "stat", original_stat)
            try:
                with self.assertRaisesRegex(adapter.FixtureAdapterError, "FIXTURE_COUNT_FAILED_OR_TIMED_OUT"):
                    dispatch("run_count", {"worker_id": "b" * 64, "postgres_id": "a" * 64,
                        "timeout_seconds": 15})
                self.assertIn(("kill", "--signal=KILL", "b" * 64), events)
                saved = json.loads(state_path.read_text(encoding="ascii"))
                self.assertIn(saved["containers"]["worker"]["status"], {"CANCELLED", "CANCEL_PENDING"})
            finally:
                Path.stat = original_stat

    def test_lost_ssh_response_after_vm_cancellation_leaves_exact_recovery_state(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as name:
            temp = Path(name)
            running = [True]
            docker_events = []
            def docker(command, **kwargs):
                args = command[3:]
                docker_events.append(tuple(args))
                if args[0] == "wait":
                    raise subprocess.TimeoutExpired(command, kwargs["timeout"])
                if args[0] == "inspect":
                    return subprocess.CompletedProcess(command, 0,
                        stdout=json.dumps({"Running": running[0]}).encode(), stderr=b"")
                if args[0] == "kill":
                    running[0] = False
                return subprocess.CompletedProcess(command, 0, stdout=b"", stderr=b"")
            containers = {"postgres": {"status": "OWNED", "id": "a" * 64},
                          "worker": {"status": "OWNED", "id": "b" * 64}}
            inventory, authorization, state_path, _agent, dispatch, original_stat = _stateful_remote_agent(
                temp, containers=containers, docker=docker, stage_verified=True)
            original_monotonic = adapter.time.monotonic
            try:
                # Use the exact inventory bytes that were bound into the run state.
                _, inventory_raw, _, _ = _inventory_and_authorization(temp)
                def lose_response(command, **kwargs):
                    try:
                        request = json.loads(kwargs["input"])
                        dispatch(request["operation"], request["payload"])
                    except adapter.FixtureAdapterError:
                        raise subprocess.TimeoutExpired(command, kwargs["timeout"])
                    self.fail("the injected Docker timeout should make the VM agent fail closed")
                executor = adapter.SSHRemoteProcessExecutor(inventory, run_process=lose_response)
                executor.set_authorization(authorization, inventory_raw)
                executor.set_deadlines(95.0, 180.0)
                adapter.time.monotonic = lambda: 95.0
                with self.assertRaisesRegex(adapter.ProcessOutcomeUnknown, "REMOTE_COUNT_OUTCOME_UNKNOWN_RETAINED"):
                    executor.run_count({"worker_id": "b" * 64, "postgres_id": "a" * 64,
                        "timeout_seconds": 15})
                state_after_loss = json.loads(state_path.read_text(encoding="ascii"))
                self.assertEqual(state_after_loss["containers"]["worker"],
                    {"status": "CANCEL_PENDING", "id": "b" * 64})
                self.assertIn(("kill", "--signal=KILL", "b" * 64), docker_events)
                before_recovery = len(docker_events)
                recovered = dispatch("recover_worker", {"name": "p02-r24-fixture-worker-" + authorization["run_token"],
                    "token": authorization["run_token"], "expected_image_id": inventory["worker_image_id"]})
                self.assertEqual(recovered["container_id"], "b" * 64)
                self.assertEqual(recovered["worker_terminal_proof"],
                    {"worker_id": "b" * 64, "worker_stopped": True})
                self.assertEqual(docker_events[before_recovery],
                    ("inspect", "--format", "{{json .State}}", "b" * 64))
                removed = dispatch("cleanup_worker", {"container_id": "b" * 64,
                    "name": "p02-r24-fixture-worker-" + authorization["run_token"],
                    "token": authorization["run_token"]})
                self.assertEqual(removed["status_cleanup"], "REMOVED_EXACT_IDENTITY")
            finally:
                adapter.time.monotonic = original_monotonic
                Path.stat = original_stat

    def test_recovery_cancels_persisted_count_running_worker_before_returning_exact_id(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as name:
            temp = Path(name)
            running = [True]
            docker_events = []
            def docker(command, **kwargs):
                args = command[3:]
                docker_events.append(tuple(args))
                if args[0] == "inspect":
                    return subprocess.CompletedProcess(command, 0,
                        stdout=json.dumps({"Running": running[0]}).encode(), stderr=b"")
                if args[0] == "kill":
                    running[0] = False
                return subprocess.CompletedProcess(command, 0, stdout=b"", stderr=b"")
            containers = {"postgres": {"status": "OWNED", "id": "a" * 64},
                          "worker": {"status": "COUNT_RUNNING", "id": "b" * 64}}
            inventory, authorization, state_path, _agent, dispatch, original_stat = _stateful_remote_agent(
                temp, containers=containers, docker=docker, stage_verified=True)
            try:
                token = authorization["run_token"]
                name = "p02-r24-fixture-worker-" + token
                with self.assertRaisesRegex(adapter.FixtureAdapterError, "FIXTURE_OPERATION_STATE_MISMATCH"):
                    dispatch("cleanup_worker", {"container_id": "b" * 64, "name": name, "token": token})
                recovered = dispatch("recover_worker", {"name": name, "token": token,
                    "expected_image_id": inventory["worker_image_id"]})
                self.assertEqual(recovered["container_id"], "b" * 64)
                self.assertEqual(recovered["worker_terminal_proof"],
                    {"worker_id": "b" * 64, "worker_stopped": True})
                self.assertIn(("kill", "--signal=KILL", "b" * 64), docker_events)
                self.assertEqual(json.loads(state_path.read_text(encoding="ascii"))[
                    "containers"]["worker"]["status"], "CANCEL_PENDING")
            finally:
                Path.stat = original_stat

    def test_timeout_and_kill_failure_keep_cancel_pending_unresolved_on_recovery(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as name:
            temp = Path(name)
            calls = []
            def docker(command, **kwargs):
                args = command[3:]
                calls.append(tuple(args))
                if args[0] in {"wait", "inspect", "kill"}:
                    raise subprocess.TimeoutExpired(command, kwargs["timeout"])
                return subprocess.CompletedProcess(command, 0, stdout=b"", stderr=b"")
            containers = {"postgres": {"status": "OWNED", "id": "a" * 64},
                          "worker": {"status": "OWNED", "id": "b" * 64}}
            inventory, authorization, state_path, _agent, dispatch, original_stat = _stateful_remote_agent(
                temp, containers=containers, docker=docker, stage_verified=True)
            try:
                token = authorization["run_token"]
                name = "p02-r24-fixture-worker-" + token
                with self.assertRaisesRegex(adapter.ProcessOutcomeUnknown,
                                             "REMOTE_COUNT_OUTCOME_UNKNOWN_RETAINED"):
                    dispatch("run_count", {"worker_id": "b" * 64, "postgres_id": "a" * 64,
                        "timeout_seconds": 15})
                self.assertEqual(json.loads(state_path.read_text(encoding="ascii"))[
                    "containers"]["worker"]["status"], "CANCEL_PENDING")
                before_recovery = len(calls)
                with self.assertRaisesRegex(adapter.FixtureAdapterError,
                                             "FIXTURE_WORKER_CANCELLATION_UNCONFIRMED_RETAINED"):
                    dispatch("recover_worker", {"name": name, "token": token,
                        "expected_image_id": inventory["worker_image_id"]})
                self.assertEqual(calls[before_recovery], ("inspect", "--format", "{{json .State}}", "b" * 64))
                self.assertEqual(json.loads(state_path.read_text(encoding="ascii"))[
                    "containers"]["worker"], {"status": "CANCEL_PENDING", "id": "b" * 64})
            finally:
                Path.stat = original_stat

    def test_abrupt_count_agent_exit_releases_token_fence_for_exact_recovery(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as name:
            temp = Path(name)
            def crash_docker(command, **kwargs):
                if command[3] == "wait":
                    raise SystemExit("simulated bounded VM agent crash")
                return subprocess.CompletedProcess(command, 0, stdout=b"", stderr=b"")
            containers = {"postgres": {"status": "OWNED", "id": "a" * 64},
                          "worker": {"status": "OWNED", "id": "b" * 64}}
            inventory, authorization, state_path, agent, dispatch, original_stat = _stateful_remote_agent(
                temp, containers=containers, docker=crash_docker, stage_verified=True)
            try:
                with self.assertRaisesRegex(SystemExit, "simulated bounded VM agent crash"):
                    dispatch("run_count", {"worker_id": "b" * 64, "postgres_id": "a" * 64,
                        "timeout_seconds": 15})
                self.assertEqual(json.loads(state_path.read_text(encoding="ascii"))[
                    "containers"]["worker"], {"status": "COUNT_RUNNING", "id": "b" * 64})
                events = []
                running = [True]
                def recovery_docker(command, **kwargs):
                    args = command[3:]
                    events.append(tuple(args))
                    if args[0] == "inspect":
                        return subprocess.CompletedProcess(command, 0,
                            stdout=json.dumps({"Running": running[0]}).encode(), stderr=b"")
                    if args[0] == "kill":
                        running[0] = False
                    return subprocess.CompletedProcess(command, 0, stdout=b"", stderr=b"")
                second_agent = adapter.RemoteDockerFixtureAgent(inventory,
                    gate_verifier=FakeRemoteGate(), run_process=recovery_docker, clock=lambda: 100.0)
                second_agent._roots = agent._roots
                second_agent._identity = agent._identity
                request = {"operation": "recover_worker", "inventory": inventory,
                    "inventory_raw_b64": base64.b64encode(_inventory_and_authorization(temp)[1]).decode(),
                    "authorization": authorization,
                    "payload": {"name": "p02-r24-fixture-worker-" + authorization["run_token"],
                        "token": authorization["run_token"],
                        "expected_image_id": inventory["worker_image_id"]}}
                recovered = second_agent.dispatch(request)
                self.assertEqual(recovered["container_id"], "b" * 64)
                self.assertEqual(recovered["worker_terminal_proof"],
                    {"worker_id": "b" * 64, "worker_stopped": True})
                self.assertIn(("kill", "--signal=KILL", "b" * 64), events)
            finally:
                Path.stat = original_stat

    def test_two_vm_agents_serialize_count_recovery_and_cleanup_of_shared_token(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as name:
            temp = Path(name)
            wait_entered, release_wait = threading.Event(), threading.Event()
            running = [True]
            present = {"b" * 64}
            events = []
            def docker(command, **kwargs):
                args = command[3:]
                events.append(tuple(args))
                if args[0] == "wait":
                    wait_entered.set()
                    if not release_wait.wait(timeout=3):
                        raise subprocess.TimeoutExpired(command, kwargs["timeout"])
                    return subprocess.CompletedProcess(command, 0, stdout=b"0", stderr=b"")
                if args[0] == "inspect":
                    return subprocess.CompletedProcess(command, 0,
                        stdout=json.dumps({"Running": running[0]}).encode(), stderr=b"")
                if args[0] == "logs":
                    return subprocess.CompletedProcess(command, 0,
                        stdout=json.dumps({"status": "COUNT_RESULT_STAGED", **adapter.EXPECTED}).encode(), stderr=b"")
                if args[0] == "kill":
                    running[0] = False
                if args[0] == "rm":
                    present.discard(args[-1])
                if args[0] == "ps" and "id=" in args:
                    target = args[args.index("--filter") + 1].removeprefix("id=")
                    return subprocess.CompletedProcess(command, 0,
                        stdout=(target.encode() if target in present else b""), stderr=b"")
                return subprocess.CompletedProcess(command, 0, stdout=b"", stderr=b"")
            containers = {"postgres": {"status": "OWNED", "id": "a" * 64},
                          "worker": {"status": "OWNED", "id": "b" * 64}}
            inventory, authorization, state_path, first_agent, _dispatch, original_stat = _stateful_remote_agent(
                temp, containers=containers, docker=docker, stage_verified=True)
            try:
                second_agent = adapter.RemoteDockerFixtureAgent(inventory,
                    gate_verifier=FakeRemoteGate(), run_process=docker, clock=lambda: 100.0)
                second_agent._roots = first_agent._roots
                second_agent._identity = first_agent._identity
                _, inventory_raw, _, _ = _inventory_and_authorization(temp)
                def invoke(agent, operation, payload):
                    request = {"operation": operation, "inventory": inventory,
                        "inventory_raw_b64": base64.b64encode(inventory_raw).decode(),
                        "authorization": authorization, "payload": payload}
                    return agent.dispatch(request)
                token = authorization["run_token"]
                recover_payload = {"name": "p02-r24-fixture-worker-" + token, "token": token,
                    "expected_image_id": inventory["worker_image_id"]}
                cleanup_payload = {"container_id": "b" * 64,
                    "name": "p02-r24-fixture-worker-" + token, "token": token}
                results, failures = {}, []
                def count_call():
                    try:
                        results["count"] = invoke(first_agent, "run_count", {
                            "worker_id": "b" * 64, "postgres_id": "a" * 64, "timeout_seconds": 15})
                    except BaseException as exc:
                        failures.append(exc)
                def recovery_cleanup_call():
                    try:
                        results["recover"] = invoke(second_agent, "recover_worker", recover_payload)
                        results["cleanup"] = invoke(second_agent, "cleanup_worker", cleanup_payload)
                    except BaseException as exc:
                        failures.append(exc)
                count_thread = threading.Thread(target=count_call)
                count_thread.start()
                self.assertTrue(wait_entered.wait(timeout=2), "count worker did not enter wait")
                recovery_thread = threading.Thread(target=recovery_cleanup_call)
                recovery_thread.start()
                time.sleep(0.05)
                self.assertTrue(recovery_thread.is_alive(), "second agent must wait for the token fence")
                self.assertFalse(any(event[0] in {"kill", "rm"} for event in events))
                release_wait.set()
                count_thread.join(timeout=3); recovery_thread.join(timeout=3)
                self.assertFalse(count_thread.is_alive())
                self.assertFalse(recovery_thread.is_alive())
                self.assertEqual(failures, [])
                self.assertEqual(results["count"]["status_result"], "COUNT_RESULT_STAGED")
                self.assertEqual(results["cleanup"]["status_cleanup"], "REMOVED_EXACT_IDENTITY")
                self.assertLess(next(i for i,e in enumerate(events) if e[0] == "wait"),
                                next(i for i,e in enumerate(events) if e[0] == "rm"))
                self.assertEqual(json.loads(state_path.read_text(encoding="ascii"))[
                    "containers"]["worker"], {"status": "REMOVED", "id": None})
            finally:
                release_wait.set()
                Path.stat = original_stat

    def test_adapter_retains_all_remote_resources_when_count_outcome_is_unknown(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as name:
            inventory, inv_raw, auth_raw, now = _inventory_and_authorization(Path(name))
            executor = FakeProcessExecutor(inventory, lost_count=True)
            subject = adapter.FixtureAdapter(gate=FakeGate(executor.events), executor=executor,
                receipt_writer=lambda *_: self.fail("unknown count must not write a receipt"), clock=lambda: now)
            with self.assertRaisesRegex(adapter.FixtureAdapterError, "FIXTURE_COUNT_OUTCOME_UNKNOWN_RETAINED"):
                subject.run(inv_raw, auth_raw)
            self.assertIn("count", executor.events)
            self.assertNotIn("cleanup_worker", executor.events)
            self.assertNotIn("cleanup_postgres", executor.events)
            self.assertNotIn("cleanup_paths", executor.events)
            self.assertNotIn("postflight", executor.events)

    def test_vm_create_refuses_unverified_or_failed_preflight_stage(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as name:
            temp = Path(name)
            docker_calls = []
            def docker(command, **kwargs):
                docker_calls.append(command[3:])
                return subprocess.CompletedProcess(command, 0, stdout=("a" * 64).encode(), stderr=b"")
            inventory, authorization, state_path, agent, dispatch, original_stat = _stateful_remote_agent(
                temp, docker=docker)
            self.addCleanup(setattr, Path, "stat", original_stat)
            token = authorization["run_token"]
            payload = {"image_id": inventory["postgres_image_id"],
                "source_path": inventory["remote_artifact_root"] + "/fixture-only-r24/postgres-fixture.sql",
                "source_sha256": adapter.SOURCE_SHA256,
                "resource_caps": {"memory_bytes": 1_073_741_824, "cpus": 1, "pids": 64,
                                  "restore_timeout_seconds": 60},
                "token": token, "name": "p02-r24-fixture-pg-" + token}
            try:
                with self.assertRaisesRegex(adapter.FixtureAdapterError, "FIXTURE_STAGE_NOT_VERIFIED"):
                    dispatch("create_postgres", payload)
                def failed_preflight(_payload):
                    raise adapter.FixtureAdapterError("FIXTURE_REMOTE_ARTIFACT_HASH_MISMATCH")
                agent._preflight = failed_preflight
                preflight_payload = {"token": token, "expected_engine_id": inventory["engine_id"],
                    "postgres_image_id": inventory["postgres_image_id"],
                    "worker_image_id": inventory["worker_image_id"],
                    "remote_artifacts_sha256": inventory["remote_artifacts_sha256"],
                    "pre_run_containers": inventory["pre_run_containers"],
                    "pre_run_networks": inventory["pre_run_networks"],
                    "pre_run_volumes": inventory["pre_run_volumes"]}
                with self.assertRaisesRegex(adapter.FixtureAdapterError, "FIXTURE_REMOTE_ARTIFACT_HASH_MISMATCH"):
                    dispatch("preflight", preflight_payload)
                with self.assertRaisesRegex(adapter.FixtureAdapterError, "FIXTURE_STAGE_NOT_VERIFIED"):
                    dispatch("create_postgres", payload)
                self.assertIsNone(json.loads(state_path.read_text(encoding="ascii"))["verified_stage"])
                self.assertEqual(docker_calls, [])
            finally:
                Path.stat = original_stat

    def test_restore_side_identity_mismatch_stops_count_and_cleans_owned_exact_ids(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as name:
            inventory, inv_raw, auth_raw, executor, events, subject = self._adapter(
                Path(name), restore_mismatch=True)
            with self.assertRaisesRegex(adapter.FixtureAdapterError, "FIXTURE_RESTORE_SOURCE_IDENTITY_MISMATCH"):
                subject.run(inv_raw, auth_raw)
            self.assertNotIn("count", events)
            self.assertIn("cleanup_postgres", events)
            self.assertIn("cleanup_paths", events)
            self.assertNotIn("receipt", events)

    def test_restore_count_exact_aggregate_and_teardown_precede_receipt(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as name:
            _inventory, inv_raw, auth_raw, _executor, events, subject = self._adapter(Path(name))
            result = subject.run(inv_raw, auth_raw)
            self.assertEqual(result["receipt"]["result"]["candidate_pair_count"], 3)
            self.assertLess(events.index("gate"), events.index("verify_runner"))
            self.assertLess(events.index("verify_runner"), events.index("preflight"))
            self.assertLess(events.index("restore"), events.index("count"))
            self.assertLess(events.index("count"), events.index("cleanup_worker"))
            self.assertLess(events.index("cleanup_worker"), events.index("cleanup_postgres"))
            self.assertLess(events.index("cleanup_paths"), events.index("postflight"))
            self.assertLess(events.index("postflight"), events.index("receipt"))

    def test_cleanup_failure_retains_dependent_postgres_and_never_commits_receipt(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as name:
            _inventory, inv_raw, auth_raw, _executor, events, subject = self._adapter(
                Path(name), cleanup_failure="worker")
            with self.assertRaisesRegex(adapter.FixtureAdapterError, "FIXTURE_CLEANUP_FAILED_RETAINED"):
                subject.run(inv_raw, auth_raw)
            self.assertIn("cleanup_worker", events)
            self.assertNotIn("cleanup_postgres", events)
            self.assertNotIn("cleanup_paths", events)
            self.assertNotIn("receipt", events)

    def test_postflight_inventory_failure_never_commits_success_receipt(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as name:
            _inventory, inv_raw, auth_raw, _executor, events, subject = self._adapter(
                Path(name), postflight_failure=True)
            with self.assertRaisesRegex(adapter.FixtureAdapterError, "FIXTURE_POST_RUN_INVENTORY_FAILED"):
                subject.run(inv_raw, auth_raw)
            self.assertIn("cleanup_paths", events)
            self.assertIn("postflight", events)
            self.assertNotIn("receipt", events)

    def test_lost_create_response_with_ambiguous_lookup_retains_all_owned_resources(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as name:
            _inventory, inv_raw, auth_raw, _executor, events, subject = self._adapter(
                Path(name), lost_create="worker", ambiguous_recovery=True)
            with self.assertRaisesRegex(adapter.FixtureAdapterError, "FIXTURE_CREATE_OUTCOME_AMBIGUOUS_RETAINED"):
                subject.run(inv_raw, auth_raw)
            self.assertIn("recover_worker", events)
            self.assertNotIn("cleanup_worker", events)
            self.assertNotIn("cleanup_postgres", events)
            self.assertNotIn("cleanup_paths", events)
            self.assertNotIn("receipt", events)

    def test_lost_create_response_recovers_only_exact_identity_then_completes(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as name:
            _inventory, inv_raw, auth_raw, _executor, events, subject = self._adapter(
                Path(name), lost_create="worker")
            result = subject.run(inv_raw, auth_raw)
            self.assertEqual(result["receipt"]["status"], "COUNT_COMPLETE")
            self.assertIn("recover_worker", events)
            self.assertLess(events.index("recover_worker"), events.index("inspect_worker"))
            self.assertLess(events.index("cleanup_paths"), events.index("receipt"))

    def test_ssh_executor_uses_strict_pinned_host_key_and_no_shell_or_default_docker(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as name:
            inventory, _inv_raw, auth_raw, _now = _inventory_and_authorization(Path(name))
            inv = adapter.validate_inventory(_inv_raw)
            authorization = json.loads(auth_raw)
            calls = []
            def fake_process(command, **kwargs):
                calls.append((command, kwargs))
                result = {"status": "PASS", "engine_id": inv["engine_id"],
                          "container_ids": [], "network_ids": [], "volume_names": [],
                          "image_ids": [inv["postgres_image_id"], inv["worker_image_id"]]}
                return subprocess.CompletedProcess(command, 0,
                    stdout=json.dumps(result).encode(), stderr=b"")
            executor = adapter.SSHRemoteProcessExecutor(inv, run_process=fake_process)
            executor.set_authorization(authorization, _inv_raw)
            def fake_hashes(command, **kwargs):
                calls.append((command, kwargs))
                if command[-1] == "--agent-mode":
                    result = {"status": "PASS", "engine_id": inv["engine_id"],
                              "container_ids": [], "network_ids": [], "volume_names": [],
                              "image_ids": [inv["postgres_image_id"], inv["worker_image_id"]]}
                    return subprocess.CompletedProcess(command, 0,
                        stdout=json.dumps(result).encode(), stderr=b"")
                output = (inv["remote_python_sha256"] + "  " + inv["remote_python_path"] + "\n" +
                          inv["remote_runner_sha256"] + "  " + inv["remote_runner_path"] + "\n").encode()
                return subprocess.CompletedProcess(command, 0, stdout=output, stderr=b"")
            executor.run_process = fake_hashes
            executor.verify_remote_runner(inv)
            executor.preflight({"test": True})
            command, kwargs = calls[1]
            self.assertIn("StrictHostKeyChecking=yes", command)
            self.assertIn("-F", command)
            self.assertIn("none", command)
            self.assertIn("HostKeyAlgorithms=ssh-ed25519", command)
            self.assertIn("UserKnownHostsFile=" + inv["known_hosts_path"], command)
            self.assertIn(inv["remote_runner_path"], command)
            self.assertIn(inv["remote_python_path"], command)
            self.assertIs(kwargs["shell"], False)
            self.assertNotIn("--host", command)

    def test_every_unproven_create_ssh_response_is_ambiguous(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as name:
            _inventory, inv_raw, auth_raw, _now = _inventory_and_authorization(Path(name))
            inv = adapter.validate_inventory(inv_raw)
            authorization = json.loads(auth_raw)
            outcomes = ((255, b"", False), (0, b"not-json", False), (0, b"{", False),
                        (0, b"x" * 20_000, False), (None, b"", True))
            for returncode, stdout, timed_out in outcomes:
                def fake_process(command, **kwargs):
                    if timed_out:
                        raise subprocess.TimeoutExpired(command, kwargs["timeout"])
                    return subprocess.CompletedProcess(command, returncode, stdout=stdout, stderr=b"")
                executor = adapter.SSHRemoteProcessExecutor(inv, run_process=fake_process)
                executor.set_authorization(authorization, inv_raw)
                with self.subTest(returncode=returncode, stdout_len=len(stdout), timed_out=timed_out):
                    with self.assertRaisesRegex(adapter.ProcessOutcomeUnknown, "REMOTE_CREATE_RESPONSE_LOST"):
                        executor.create("postgres", {"token": authorization["run_token"]})

    def test_actual_ssh_parser_and_orchestrator_retain_on_unproven_count_envelopes(self):
        valid = {"status": "PASS", "status_result": "COUNT_RESULT_STAGED",
                 **adapter.EXPECTED, "elapsed_seconds": 0.01}
        malformed_passes = []
        for field, bad_value in (("candidate_pair_count", 3.0), ("source_rows", 4.0),
                                 ("elapsed_seconds", True)):
            malformed = dict(valid)
            malformed[field] = bad_value
            malformed_passes.append(json.dumps(malformed).encode())
        for value in (4.0, True):
            malformed = json.loads(json.dumps(valid))
            malformed["source_counts_by_segment"]["apartment_sale"] = value
            malformed_passes.append(json.dumps(malformed).encode())
        replies = [(0, b"[]"), (0, b'{"status":"UNRECOGNIZED"}'),
                   (0, b'{"status":"PASS"}'), *[(0, item) for item in malformed_passes],
                   (2, b'{"status":"DENIED","code":"FIXTURE_COUNT_FAILED_OR_TIMED_OUT"}')]
        for stopped_value, worker_id in ((True, "c" * 64), (1, "b" * 64)):
            replies.append((2, json.dumps({"status": "DENIED",
                "code": "FIXTURE_COUNT_FAILED_OR_TIMED_OUT",
                "terminal_proof": {"operation": "run_count", "worker_id": worker_id,
                                    "worker_stopped": stopped_value}}).encode()))
        for returncode, reply in replies:
            with self.subTest(reply=reply[:80]), tempfile.TemporaryDirectory(dir=Path.cwd()) as name:
                inventory, inv_raw, auth_raw, now = _inventory_and_authorization(Path(name))
                checked = adapter.validate_inventory(inv_raw)
                authorization = json.loads(auth_raw)
                ssh = adapter.SSHRemoteProcessExecutor(checked,
                    run_process=lambda command, **kwargs: subprocess.CompletedProcess(
                        command, returncode, stdout=reply, stderr=b""))
                ssh.set_authorization(authorization, inv_raw)
                executor = FakeProcessExecutor(inventory)
                executor.run_count = ssh.run_count
                subject = adapter.FixtureAdapter(gate=FakeGate(executor.events), executor=executor,
                    receipt_writer=lambda *_: self.fail("unknown count must not write a receipt"), clock=lambda: now)
                with self.assertRaisesRegex(adapter.FixtureAdapterError,
                                             "FIXTURE_COUNT_OUTCOME_UNKNOWN_RETAINED"):
                    subject.run(inv_raw, auth_raw)
                self.assertNotIn("cleanup_worker", executor.events)
                self.assertNotIn("cleanup_postgres", executor.events)
                self.assertNotIn("cleanup_paths", executor.events)
                self.assertNotIn("postflight", executor.events)

    def test_actual_ssh_parser_and_orchestrator_accept_typed_count_control(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as name:
            inventory, inv_raw, auth_raw, now = _inventory_and_authorization(Path(name))
            checked = adapter.validate_inventory(inv_raw)
            response = {"status": "PASS", "status_result": "COUNT_RESULT_STAGED",
                        **adapter.EXPECTED, "elapsed_seconds": 0.01}
            ssh = adapter.SSHRemoteProcessExecutor(checked,
                run_process=lambda command, **kwargs: subprocess.CompletedProcess(
                    command, 0, stdout=json.dumps(response).encode(), stderr=b""))
            ssh.set_authorization(json.loads(auth_raw), inv_raw)
            executor = FakeProcessExecutor(inventory)
            executor.run_count = ssh.run_count
            receipts = []
            subject = adapter.FixtureAdapter(gate=FakeGate(executor.events), executor=executor,
                receipt_writer=lambda _token, receipt: (receipts.append(receipt),
                    executor.events.append("receipt"), "e" * 64)[-1],
                clock=lambda: now)
            result = subject.run(inv_raw, auth_raw)
            self.assertEqual(result["receipt"]["status"], "COUNT_COMPLETE")
            self.assertEqual(len(receipts), 1)
            self.assertIn("cleanup_worker", executor.events)
            self.assertIn("cleanup_postgres", executor.events)
            self.assertLess(executor.events.index("cleanup_paths"), executor.events.index("receipt"))

    def test_only_exact_terminal_count_failure_envelope_allows_cleanup(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as name:
            inventory, inv_raw, auth_raw, now = _inventory_and_authorization(Path(name))
            ssh = adapter.SSHRemoteProcessExecutor(adapter.validate_inventory(inv_raw),
                run_process=lambda command, **kwargs: subprocess.CompletedProcess(command, 2,
                    stdout=json.dumps({"status": "DENIED",
                        "code": "FIXTURE_COUNT_FAILED_OR_TIMED_OUT",
                        "terminal_proof": {"operation": "run_count", "worker_id": "b" * 64,
                                            "worker_stopped": True}}).encode(), stderr=b""))
            ssh.set_authorization(json.loads(auth_raw), inv_raw)
            executor = FakeProcessExecutor(inventory)
            executor.run_count = ssh.run_count
            subject = adapter.FixtureAdapter(gate=FakeGate(executor.events), executor=executor,
                receipt_writer=lambda *_: self.fail("failed count must not write a receipt"), clock=lambda: now)
            with self.assertRaisesRegex(adapter.FixtureAdapterError, "FIXTURE_COUNT_FAILED_OR_TIMED_OUT"):
                subject.run(inv_raw, auth_raw)
            self.assertIn("cleanup_worker", executor.events)
            self.assertIn("cleanup_postgres", executor.events)
            self.assertIn("cleanup_paths", executor.events)
            self.assertNotIn("receipt", executor.events)

    def test_token_state_lock_has_bounded_contention_and_releases_after_exception(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as name:
            temp = Path(name)
            _inventory, authorization, _state_path, agent, _dispatch, original_stat = _stateful_remote_agent(temp)
            try:
                token = authorization["run_token"]
                with agent._token_operation_lock(token, 1.0):
                    with self.assertRaisesRegex(adapter.FixtureAdapterError,
                                                 "FIXTURE_VM_STATE_LOCK_CONTENTION_RETAINED"):
                        with agent._token_operation_lock(token, 0.01):
                            self.fail("contending operation acquired the token state fence")
                with self.assertRaisesRegex(RuntimeError, "simulated agent failure"):
                    with agent._token_operation_lock(token, 1.0):
                        raise RuntimeError("simulated agent failure")
                with agent._token_operation_lock(token, 1.0):
                    pass
            finally:
                Path.stat = original_stat

    def test_known_hosts_requires_exactly_one_pinned_host_key_record(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as name:
            temp = Path(name)
            _inventory, inv_raw, _auth_raw, _now = _inventory_and_authorization(temp)
            inventory = json.loads(inv_raw)
            known_hosts = Path(inventory["known_hosts_path"])
            original = known_hosts.read_text(encoding="ascii")
            known_hosts.write_text(original + original, encoding="ascii")
            inventory["known_hosts_sha256"] = hashlib.sha256(known_hosts.read_bytes()).hexdigest()
            modified = json.dumps(inventory, sort_keys=True, separators=(",", ":")).encode()
            with self.assertRaisesRegex(adapter.FixtureAdapterError, "FIXTURE_KNOWN_HOSTS_ENTRY_MISSING_OR_MISMATCHED"):
                adapter.validate_inventory(modified)

    def test_actual_ssh_serialization_agent_dispatch_and_worker_entrypoint_with_fake_processes(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as name:
            temp = Path(name)
            inventory, inv_raw, auth_raw, now = _inventory_and_authorization(temp)
            checked = adapter.validate_inventory(inv_raw)
            auth = json.loads(auth_raw)
            fixture_root, artifact_root = temp / "remote-fixture-root", temp / "remote-artifact-root"
            fixture_root.mkdir(mode=0o700)
            artifact_root.mkdir(mode=0o700)
            remote_source = inventory["remote_artifact_root"] + "/fixture-only-r24/postgres-fixture.sql"
            source_sha = adapter.SOURCE_SHA256
            containers = {}
            logs = {}
            docker_events = []
            current_operation = [None]
            readiness_calls = [0]
            worker_checked_readonly = []
            lost_pg_create_response = [True]
            pg_id, worker_id = "a" * 64, "b" * 64

            cols = ["listing_id_internal", "property_type", "offer_type", "country_internal",
                    "region_internal", "street_internal", "street_number_internal", "city_internal",
                    "locality_internal", "district_internal", "latitude_internal", "longitude_internal"]
            fixture_rows = [
                ("fixture-001", "APARTMENT", "SALE", "moldova", "chisinau", "test street", "1", "fixture city", None, None, None, None),
                ("fixture-002", "APARTMENT", "SALE", "moldova", "chisinau", "test street", "1", "fixture city", None, None, None, None),
                ("fixture-003", "APARTMENT", "SALE", "moldova", "chisinau", "test street", "1", "fixture city", None, None, None, None),
                ("fixture-004", "APARTMENT", "SALE", "moldova", "chisinau", "other street", "9", "other city", None, None, None, None),
            ]

            class Cursor:
                description = []
                def execute(self, sql):
                    if sql == "SET TRANSACTION READ ONLY":
                        worker_checked_readonly.append(True)
                    elif sql.startswith("SELECT listing_id_internal"):
                        self.description = [types.SimpleNamespace(name=n) for n in cols]
                    else:
                        raise AssertionError("unexpected worker SQL")
                def fetchall(self): return fixture_rows
                def fetchone(self): return None
                def __enter__(self): return self
                def __exit__(self, *_): return False

            class Connection:
                def transaction(self): return __import__("contextlib").nullcontext()
                def cursor(self): return Cursor()
                def close(self): pass

            class FakePsycopg(types.ModuleType):
                def __init__(self): super().__init__("psycopg")
                def connect(self, **kwargs):
                    if kwargs.get("host") != "127.0.0.1" or kwargs.get("port") != 5432:
                        raise AssertionError("worker must connect over loopback TCP")
                    return Connection()

            class HarnessAgent(adapter.RemoteDockerFixtureAgent):
                def _roots(self): return fixture_root, artifact_root
                def _preflight(self, payload):
                    docker_events.append("remote-preflight")
                    return {"status": "PASS", "engine_id": checked["engine_id"],
                            "container_ids": [], "network_ids": [], "volume_names": [],
                            "image_ids": [checked["postgres_image_id"], checked["worker_image_id"]]}

            def fake_docker(command, **kwargs):
                docker_events.append(tuple(command[3:]))
                args = command[3:]
                op = args[0]
                if op == "create":
                    name_idx = args.index("--name")
                    name_value = args[name_idx + 1]
                    role = "postgres" if "fixture-pg-" in name_value else "worker"
                    cid = pg_id if role == "postgres" else worker_id
                    label_values = [args[i + 1] for i, v in enumerate(args[:-1]) if v == "--label"]
                    mounts = []
                    for i, v in enumerate(args[:-1]):
                        if v == "--mount":
                            fields = dict(part.split("=", 1) for part in args[i + 1].split(",") if "=" in part)
                            mounts.append({"Source": fields["src"], "Destination": fields["dst"], "RW": False})
                    label_map = dict(item.split("=", 1) for item in label_values)
                    image = checked["postgres_image_id"] if role == "postgres" else checked["worker_image_id"]
                    user_value = next((value.split("=", 1)[1] for value in args if value.startswith("--user=")), "")
                    container = {"Id": cid, "Name": "/" + name_value,
                        "Config": {"Image": image, "User": user_value,
                                   "Labels": label_map},
                        "HostConfig": {"ReadonlyRootfs": True,
                            "Memory": 1_073_741_824 if role == "postgres" else 536_870_912,
                            "MemorySwap": 1_073_741_824 if role == "postgres" else 536_870_912,
                            "NanoCpus": 1_000_000_000, "PidsLimit": 64 if role == "postgres" else 32,
                            "ShmSize": 67_108_864, "CapDrop": ["ALL"],
                            "CapAdd": ["DAC_OVERRIDE", "FOWNER", "SETGID", "SETUID"] if role == "postgres" else [],
                            "SecurityOpt": ["no-new-privileges:true"], "PortBindings": {},
                            "RestartPolicy": {"Name": "no"},
                            "NetworkMode": "none" if role == "postgres" else "container:" + pg_id},
                        "Mounts": mounts}
                    containers[cid] = container
                    return subprocess.CompletedProcess(command, 0, stdout=(cid + "\n").encode(), stderr=b"")
                if op == "inspect":
                    if current_operation[0] != "restore" and args[1] == pg_id:
                        for mount in containers[pg_id]["Mounts"]:
                            if mount["Destination"] == "/input/fixture.sql":
                                mount["Source"] = str(artifact_root / "fixture-only-r24/postgres-fixture.sql")
                    elif args[1] == pg_id:
                        for mount in containers[pg_id]["Mounts"]:
                            if mount["Destination"] == "/input/fixture.sql":
                                mount["Source"] = remote_source
                    return subprocess.CompletedProcess(command, 0,
                        stdout=json.dumps([containers[args[1]]]).encode(), stderr=b"")
                if op == "exec":
                    inner = args[2]
                    if inner == "sha256sum":
                        output = f"{source_sha}  /input/fixture.sql".encode()
                        return subprocess.CompletedProcess(command, 0, stdout=output, stderr=b"")
                    if inner == "pg_isready":
                        readiness_calls[0] += 1
                        if readiness_calls[0] == 1:
                            return subprocess.CompletedProcess(command, 2, stdout=b"127.0.0.1:5432 - no response", stderr=b"")
                        return subprocess.CompletedProcess(command, 0, stdout=b"127.0.0.1:5432 - accepting connections", stderr=b"")
                    if inner == "psql":
                        return subprocess.CompletedProcess(command, 0, stdout=b"", stderr=b"")
                if op == "start":
                    cid = args[1]
                    if cid == worker_id:
                        saved_password = adapter.FIXTURE_DIR / "reader-not-used"
                        _ = saved_password
                        worker_mod_path = adapter.FIXTURE_DIR
                        sys.path.insert(0, str(worker_mod_path))
                        import fixture_worker_r24 as worker_mod
                        pw = temp / "reader-password"
                        pw.write_text("x" * 48, encoding="ascii")
                        original_password_file = worker_mod.PASSWORD_FILE
                        worker_mod.PASSWORD_FILE = pw
                        original_module = sys.modules.get("psycopg")
                        sys.modules["psycopg"] = FakePsycopg()
                        stdout = StringIO()
                        try:
                            with redirect_stdout(stdout):
                                self.assertEqual(worker_mod.main(), 0)
                        finally:
                            worker_mod.PASSWORD_FILE = original_password_file
                            if original_module is None: sys.modules.pop("psycopg", None)
                            else: sys.modules["psycopg"] = original_module
                        logs[worker_id] = stdout.getvalue()
                    return subprocess.CompletedProcess(command, 0, stdout=b"", stderr=b"")
                if op == "wait": return subprocess.CompletedProcess(command, 0, stdout=b"0\n", stderr=b"")
                if op == "logs": return subprocess.CompletedProcess(command, 0, stdout=logs[args[1]].encode(), stderr=b"")
                if op == "rm":
                    containers.pop(args[-1], None)
                    return subprocess.CompletedProcess(command, 0, stdout=b"", stderr=b"")
                if op == "ps": return subprocess.CompletedProcess(command, 0, stdout=b"", stderr=b"")
                raise AssertionError("unexpected docker command " + repr(args))

            remote_gate = FakeRemoteGate()
            remote_errors = []
            def ssh_process_impl(command, **kwargs):
                if "sha256sum" in command:
                    output = (checked["remote_python_sha256"] + "  " + checked["remote_python_path"] + "\n" +
                              checked["remote_runner_sha256"] + "  " + checked["remote_runner_path"] + "\n").encode()
                    return subprocess.CompletedProcess(command, 0, stdout=output, stderr=b"")
                request = json.loads(kwargs["input"])
                current_operation[0] = request["operation"]
                agent = HarnessAgent(checked, gate_verifier=remote_gate, run_process=fake_docker)
                invalid_requests = []
                if request["operation"] == "start_postgres":
                    invalid_requests.append(({**request, "payload":
                        {"container_id": "f" * 64, "timeout_seconds": 60}},
                        "ID_OR_LIMIT_MISMATCH"))
                elif request["operation"] == "restore":
                    restore_payload = request["payload"]
                    invalid_requests.append(({**request, "payload": {
                        "container_id": restore_payload["container_id"],
                        "source_path": "/tmp/wrong.sql", "source_sha256": adapter.SOURCE_SHA256,
                        "timeout_seconds": 60, "expected_readonly_mount": True}},
                        "ID_PATH_OR_LIMIT_MISMATCH"))
                for changed_request, expected_error in invalid_requests:
                    before = len(docker_events)
                    with self.assertRaisesRegex(adapter.FixtureAdapterError, expected_error):
                        agent.dispatch(changed_request)
                    self.assertEqual(len(docker_events), before)
                if request["operation"] == "start_postgres":
                    before = len(docker_events)
                    wrong_token = json.loads(json.dumps(request))
                    wrong_token["operation"] = "cleanup_postgres"
                    wrong_token["payload"] = {"container_id": pg_id,
                        "name": "p02-r24-fixture-pg-" + auth["run_token"],
                        "token": "e" * 24}
                    with self.assertRaisesRegex(adapter.FixtureAdapterError, "TOKEN_MISMATCH"):
                        agent.dispatch(wrong_token)
                    self.assertEqual(len(docker_events), before)
                try:
                    response = agent.dispatch(request)
                    if request["operation"] == "create_postgres" and lost_pg_create_response[0]:
                        lost_pg_create_response[0] = False
                        return subprocess.CompletedProcess(command, 255, stdout=b"", stderr=b"lost response")
                    result = subprocess.CompletedProcess(command, 0,
                        stdout=(json.dumps(response, sort_keys=True, separators=(",", ":")) + "\n").encode(), stderr=b"")
                except adapter.ProcessOutcomeUnknown:
                    result = subprocess.CompletedProcess(command, 2,
                        stdout=b'{"status":"AMBIGUOUS"}\n', stderr=b"")
                except Exception as exc:
                    remote_errors.append((request["operation"], str(exc)))
                    result = subprocess.CompletedProcess(command, 0,
                        stdout=json.dumps({"status":"DENIED","code":str(exc)}).encode(), stderr=b"")
                return result

            def ssh_process(command, **kwargs):
                try:
                    return ssh_process_impl(command, **kwargs)
                except Exception as exc:
                    remote_errors.append(("ssh_process", repr(exc)))
                    raise

            original_stat, original_geteuid = Path.stat, getattr(adapter.os, "geteuid", None)
            def fixture_stat(path, *args, **kwargs):
                st = original_stat(path, *args, **kwargs)
                candidate = Path(path)
                try:
                    under_temp = candidate.resolve().is_relative_to(temp.resolve())
                    under_fixture = candidate.resolve().is_relative_to(fixture_root.resolve())
                except Exception:
                    under_temp = under_fixture = False
                if not under_temp:
                    return types.SimpleNamespace(st_uid=0,
                        st_mode=stat.S_IFMT(st.st_mode) | (0o755 if stat.S_ISDIR(st.st_mode) else 0o444))
                if under_fixture:
                    if candidate == fixture_root:
                        mode = 0o700
                    elif candidate.name == ".owner.json" or candidate.name.startswith(".owner."):
                        mode = 0o600
                    elif candidate.name == "reader-db-password":
                        mode = 0o444
                    elif stat.S_ISDIR(st.st_mode):
                        mode = 0o700
                    else:
                        mode = 0o600
                    return types.SimpleNamespace(st_uid=inventory["cleanup_owner_uid"],
                        st_mode=stat.S_IFMT(st.st_mode) | mode)
                mode = 0o755 if stat.S_ISDIR(st.st_mode) else 0o444
                return types.SimpleNamespace(st_uid=0, st_mode=stat.S_IFMT(st.st_mode) | mode)
            Path.stat = fixture_stat
            adapter.os.geteuid = lambda: inventory["cleanup_owner_uid"]
            original_sha = adapter._sha
            adapter._sha = lambda path: source_sha if str(path).replace("\\", "/") == remote_source else original_sha(path)
            try:
                executor = adapter.SSHRemoteProcessExecutor(checked, run_process=ssh_process)
                receipt = []
                subject = adapter.FixtureAdapter(gate=FakeGate([]), executor=executor,
                    receipt_writer=lambda token, value: receipt.append(value) or "e" * 64, clock=lambda: now)
                try:
                    result = subject.run(inv_raw, auth_raw)
                except Exception as exc:
                    raise AssertionError("end-to-end adapter failed: " + repr(exc.__cause__)
                        + " remote=" + repr(remote_errors) + " ops=" + repr([x[0] for x in remote_gate.events])) from exc
            finally:
                adapter._sha = original_sha
                Path.stat = original_stat
                if original_geteuid is None: delattr(adapter.os, "geteuid")
                else: adapter.os.geteuid = original_geteuid
            self.assertEqual(result["receipt"]["result"]["candidate_pair_count"], 3)
            self.assertEqual(len(worker_checked_readonly), 1)
            self.assertGreaterEqual(readiness_calls[0], 2)
            operations = [op for op, _payload in remote_gate.events]
            self.assertLess(operations.index("prepare"), operations.index("create_postgres"))
            self.assertLess(operations.index("restore"), operations.index("create_worker"))
            self.assertLess(operations.index("cleanup_paths"), operations.index("postflight"))
            self.assertLess(operations.index("postflight"), operations.index("finalize_paths"))
            self.assertIn("recover_postgres", operations)
            self.assertEqual(len(receipt), 1)
            self.assertEqual(result["receipt"]["server_run_state"], "FINALIZED_AFTER_POSTFLIGHT")

    def test_denied_fresh_gate_never_calls_the_real_ssh_process_executor(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as name:
            inventory, inv_raw, auth_raw, now = _inventory_and_authorization(Path(name))
            inv = adapter.validate_inventory(inv_raw)
            calls = []
            executor = adapter.SSHRemoteProcessExecutor(inv,
                run_process=lambda *args, **kwargs: calls.append((args, kwargs)))
            subject = adapter.FixtureAdapter(gate=FakeGate([], allowed=False), executor=executor,
                receipt_writer=lambda *_: self.fail("gate denial cannot write a receipt"), clock=lambda: now)
            with self.assertRaisesRegex(adapter.FixtureAdapterError, "FRESH_FIXTURE_TRUST_GATE_DENIED"):
                subject.run(inv_raw, auth_raw)
            self.assertEqual(calls, [])

    def test_remote_agent_denies_missing_signature_verifier_before_docker_process(self):
        calls = []
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as name:
            inventory, _raw, _auth, _now = _inventory_and_authorization(Path(name))
            raw = json.dumps(inventory, sort_keys=True, separators=(",", ":")).encode()
            authorization = {"inventory_sha256": hashlib.sha256(raw).hexdigest(), "run_token": "f" * 24}
            req = {"operation": "preflight", "inventory": inventory,
                   "inventory_raw_b64": __import__("base64").b64encode(raw).decode(),
                   "authorization": authorization, "payload": {}}
            agent = adapter.RemoteDockerFixtureAgent(inventory, run_process=lambda *a, **k: calls.append(a))
            with self.assertRaisesRegex(adapter.FixtureAdapterError, "FIXTURE_REMOTE_FRESH_GATE_DENIED"):
                agent.dispatch(req)
        self.assertEqual(calls, [])

    def test_remote_docker_agent_always_uses_fixed_local_unix_socket(self):
        calls = []
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as name:
            inventory, _raw, _auth, _now = _inventory_and_authorization(Path(name))
            def fake_process(command, **kwargs):
                calls.append(command)
                return subprocess.CompletedProcess(command, 0, stdout=b"fixture", stderr=b"")
            agent = adapter.RemoteDockerFixtureAgent(inventory, run_process=fake_process)
            self.assertEqual(agent._docker(["info"], timeout=1), "fixture")
        self.assertEqual(calls[0][:3], ["/usr/bin/docker", "--host", "unix:///var/run/docker.sock"])

    def test_remote_preflight_checks_every_staged_artifact_and_rejects_mutable_parent(self):
        fixture_dir = adapter.FIXTURE_DIR
        package_dir = adapter.R24_PACKAGE_DIR
        repo_root = package_dir.parents[5]
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as name:
            temp = Path(name)
            artifact_root = temp / "artifacts"
            artifact_root.mkdir()
            for relative in adapter.REMOTE_ARTIFACTS:
                if relative == "source-pins-r24.json":
                    source = package_dir / relative
                elif relative.startswith("fixture-only-r24/"):
                    source = package_dir / relative
                elif relative.startswith("runtime-package/"):
                    source = package_dir / relative.removeprefix("runtime-package/")
                else:
                    source = repo_root / relative
                target = artifact_root / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target)
            runner = artifact_root / "fixture-only-r24/fixture_postgres_docker_adapter_r24.py"
            python = temp / "python3"
            docker = temp / "docker"
            python.write_bytes(b"pinned-python")
            docker.write_bytes(b"pinned-docker")
            hashes = {relative: hashlib.sha256((artifact_root / relative).read_bytes()).hexdigest()
                      for relative in adapter.REMOTE_ARTIFACTS}
            inventory = {"remote_artifact_root": str(artifact_root),
                "remote_runner_path": str(runner), "remote_python_path": str(python),
                "docker_executable": str(docker), "remote_artifact_root_mode": 0o555,
                "remote_runner_mode": 0o444, "remote_python_mode": 0o755,
                "remote_python_uid": 0, "remote_python_sha256": hashlib.sha256(python.read_bytes()).hexdigest(),
                "docker_executable_uid": 0, "docker_executable_sha256": hashlib.sha256(docker.read_bytes()).hexdigest(),
                "remote_artifacts_sha256": hashes, "engine_id": "test-engine",
                "operating_system": "Linux test", "architecture": "x86_64",
                "server_version": "test-version", "memory_bytes": 3 * 1024**3,
                "postgres_image_id": "sha256:" + "a" * 64, "worker_image_id": "sha256:" + "b" * 64}
            docker_events = []
            def fake_docker(command, **kwargs):
                args = command[3:]
                docker_events.append(args[0])
                if args[0] == "info":
                    output = {"ID": inventory["engine_id"], "OperatingSystem": inventory["operating_system"],
                        "Architecture": inventory["architecture"], "ServerVersion": inventory["server_version"],
                        "MemTotal": inventory["memory_bytes"]}
                    return subprocess.CompletedProcess(command, 0, stdout=json.dumps(output).encode(), stderr=b"")
                if args[0] == "image":
                    return subprocess.CompletedProcess(command, 0, stdout=args[2].encode(), stderr=b"")
                return subprocess.CompletedProcess(command, 0, stdout=b"", stderr=b"")
            agent = adapter.RemoteDockerFixtureAgent(inventory, run_process=fake_docker)
            original_stat = Path.stat
            mutable_parent = [None]
            def remote_stat(path, *args, **kwargs):
                result = original_stat(path, *args, **kwargs)
                candidate = Path(path)
                mode = 0o755 if stat.S_ISDIR(result.st_mode) else 0o444
                if candidate == Path(inventory["remote_artifact_root"]): mode = 0o555
                if candidate == Path(inventory["remote_runner_path"]): mode = 0o444
                if candidate == Path(inventory["remote_python_path"]): mode = 0o755
                if candidate == Path(inventory["docker_executable"]): mode = 0o755
                if mutable_parent[0] is not None and candidate == mutable_parent[0]: mode = 0o777
                return types.SimpleNamespace(st_uid=0, st_mode=stat.S_IFMT(result.st_mode) | mode)
            Path.stat = remote_stat
            payload = {"remote_artifacts_sha256": hashes, "expected_engine_id": inventory["engine_id"],
                "postgres_image_id": inventory["postgres_image_id"], "worker_image_id": inventory["worker_image_id"],
                "pre_run_containers": [], "pre_run_networks": [], "pre_run_volumes": []}
            try:
                result = agent._preflight(payload)
                self.assertEqual(result["status"], "PASS")
                self.assertEqual(len(docker_events), 6)
                docker_events.clear()
                mutable_parent[0] = artifact_root / "scripts"
                with self.assertRaisesRegex(adapter.FixtureAdapterError, "FIXTURE_REMOTE_ARTIFACT_PARENT_MUTABLE"):
                    agent._preflight(payload)
                self.assertEqual(docker_events, [])
            finally:
                Path.stat = original_stat

    def test_remote_restore_hashes_source_at_restore_boundary_and_shares_one_deadline(self):
        source_sha = "9" * 64
        events = []
        clock_state = [100.0]
        captured = {}
        source_path = "/opt/p02-r24/fixture/fixture-only-r24/postgres-fixture.sql"
        def fake_process(command, **kwargs):
            op = command[3]
            if op == "inspect":
                events.append("inspect")
                output = [{"Mounts": [{"Destination": "/input/fixture.sql", "RW": False,
                                        "Source": source_path}]}]
            elif op == "exec":
                inner = command[5]
                if inner == "sha256sum":
                    events.append("hash")
                    output = f"{source_sha}  /input/fixture.sql".encode()
                elif inner == "pg_isready":
                    events.append("readiness")
                    clock_state[0] += 1
                    output = b"accepting connections"
                elif inner == "psql":
                    events.append("restore")
                    captured["psql_timeout"] = kwargs["timeout"]
                    output = b""
                else:
                    self.fail("unexpected fake docker exec")
            else:
                self.fail("unexpected fake docker operation")
            return subprocess.CompletedProcess(command, 0,
                stdout=json.dumps(output).encode() if isinstance(output, list) else output, stderr=b"")
        agent = adapter.RemoteDockerFixtureAgent({"docker_executable": "/usr/bin/docker",
            "remote_artifact_root": "/opt/p02-r24/fixture"}, run_process=fake_process,
            clock=lambda: clock_state[0])
        agent.active_deadline = 160.0
        original_sha = adapter._sha
        adapter._sha = lambda _path: source_sha
        try:
            proof = agent._restore({"container_id": "a" * 64, "source_path": source_path,
                "source_sha256": source_sha, "timeout_seconds": 60})
        finally:
            adapter._sha = original_sha
        self.assertEqual(events, ["inspect", "hash", "readiness", "hash", "restore", "hash",
                                  "readiness"])
        self.assertLessEqual(captured["psql_timeout"], 59)
        self.assertEqual(proof["host_sha256_before"], source_sha)
        self.assertEqual(proof["container_sha256_before"], source_sha)
        self.assertEqual(proof["host_sha256_after"], source_sha)
        self.assertEqual(proof["container_sha256_after"], source_sha)

    def test_remote_restore_rejects_source_identity_change_after_restore(self):
        source_sha = "9" * 64
        source_path = "/opt/p02-r24/fixture/fixture-only-r24/postgres-fixture.sql"
        hash_calls = [0]
        def fake_process(command, **kwargs):
            if command[3] == "inspect":
                output = [{"Mounts": [{"Destination": "/input/fixture.sql", "RW": False,
                                        "Source": source_path}]}]
            elif command[3] == "exec" and command[5] == "sha256sum":
                hash_calls[0] += 1
                value = "e" * 64 if hash_calls[0] == 3 else source_sha
                output = f"{value}  /input/fixture.sql".encode()
            elif command[3] == "exec" and command[5] == "pg_isready":
                output = b"accepting connections"
            elif command[3] == "exec" and command[5] == "psql":
                output = b""
            else:
                self.fail("unexpected fake docker operation")
            return subprocess.CompletedProcess(command, 0,
                stdout=json.dumps(output).encode() if isinstance(output, list) else output, stderr=b"")
        agent = adapter.RemoteDockerFixtureAgent({"docker_executable": "/usr/bin/docker",
            "remote_artifact_root": "/opt/p02-r24/fixture"}, run_process=fake_process,
            clock=lambda: 100.0)
        agent.active_deadline = 160.0
        original_sha = adapter._sha
        adapter._sha = lambda _path: source_sha
        try:
            with self.assertRaisesRegex(adapter.FixtureAdapterError,
                    "FIXTURE_RESTORE_SOURCE_IDENTITY_MISMATCH"):
                agent._restore({"container_id": "a" * 64, "source_path": source_path,
                    "source_sha256": source_sha, "timeout_seconds": 60})
        finally:
            adapter._sha = original_sha

    def test_remote_restore_rejects_success_after_shared_deadline_expires(self):
        source_sha = "9" * 64
        source_path = "/opt/p02-r24/fixture/fixture-only-r24/postgres-fixture.sql"
        clock_state = [100.0]
        events = []
        def fake_process(command, **kwargs):
            if command[3] == "inspect":
                output = [{"Mounts": [{"Destination": "/input/fixture.sql", "RW": False,
                                        "Source": source_path}]}]
            elif command[3] == "exec" and command[5] == "sha256sum":
                output = f"{source_sha}  /input/fixture.sql".encode()
            elif command[3] == "exec" and command[5] == "pg_isready":
                output = b"127.0.0.1:5432 - accepting connections"
            elif command[3] == "exec" and command[5] == "psql":
                events.append("restore")
                output = b""
            else:
                self.fail("unexpected fake docker operation")
            return subprocess.CompletedProcess(command, 0,
                stdout=json.dumps(output).encode() if isinstance(output, list) else output, stderr=b"")
        agent = adapter.RemoteDockerFixtureAgent({"docker_executable": "/usr/bin/docker",
            "remote_artifact_root": "/opt/p02-r24/fixture"}, run_process=fake_process,
            clock=lambda: clock_state[0])
        agent.active_deadline = 160.0
        hash_calls = [0]
        original_sha = adapter._sha
        def slow_host_hash(_path):
            hash_calls[0] += 1
            if hash_calls[0] == 3:
                clock_state[0] = 160.0
            return source_sha
        adapter._sha = slow_host_hash
        try:
            with self.assertRaisesRegex(adapter.FixtureAdapterError, "FIXTURE_POSTGRES_RESTORE_TIMEOUT"):
                agent._restore({"container_id": "a" * 64, "source_path": source_path,
                    "source_sha256": source_sha, "timeout_seconds": 60})
        finally:
            adapter._sha = original_sha
        self.assertEqual(events, ["restore"])
        self.assertEqual(hash_calls[0], 3)


if __name__ == "__main__":
    unittest.main()

