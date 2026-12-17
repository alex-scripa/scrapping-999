from __future__ import annotations

import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import unittest
from unittest import mock

from scripts import p02_r8_runtime_canary_r13 as canary


class R13SyntheticCanaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.contract = canary.load_contract()
        cls.contract["images"]["postgres"]["declared_volumes"] = ["/var/lib/postgresql/data"]
        cls.contract["images"]["worker"]["declared_volumes"] = []

    def _view(self, role: str, *, state="created"):
        run_id = "a" * 24
        cid = "b" * 64 if role == "postgres" else "c" * 64
        pg_id = "b" * 64
        worker = role == "worker"
        caps = self.contract["resource_caps"]
        labels = canary.expected_labels(role, run_id)
        host = {
            "NetworkMode": f"container:{pg_id}" if worker else "none",
            "PortBindings": {}, "CapDrop": ["ALL"],
            "CapAdd": [] if worker else list(canary.CAP_ADD_INSPECT),
            "SecurityOpt": ["no-new-privileges:true"],
            "Memory": caps["worker_memory_bytes" if worker else "postgres_memory_bytes"],
            "MemorySwap": caps["worker_memory_bytes" if worker else "postgres_memory_bytes"],
            "NanoCpus": int(float(caps["worker_cpus" if worker else "postgres_cpus"]) * 1_000_000_000),
            "PidsLimit": caps["worker_pids" if worker else "postgres_pids"],
            "ReadonlyRootfs": True, "RestartPolicy": {"Name": "no"},
            "LogConfig": {"Type": "none"},
            "Tmpfs": ({"/tmp": "rw,noexec,nosuid,nodev,size=536870912"} if worker else {
                "/var/lib/postgresql/data": "rw,noexec,nosuid,nodev,size=10737418240",
                "/var/run/postgresql": "rw,noexec,nosuid,nodev,size=67108864",
                "/tmp": "rw,noexec,nosuid,nodev,size=536870912"}),
            "Binds": [], "Mounts": [], "VolumesFrom": [],
            "User": "65534:65534" if worker else "",
        }
        config = {"Labels": labels, "User": "65534:65534" if worker else "",
                  "Entrypoint": ["python"] if worker else ["docker-entrypoint.sh"],
                  "Cmd": canary.WORKER_CMD if worker else canary.POSTGRES_CMD}
        return {"Id": cid, "Image": canary.WORKER_ID if worker else canary.POSTGRES_ID,
                "Name": f"/r13-r8-canary-{role}-{run_id}",
                "State": {"Status": state, "Running": state == "running"},
                "Config": config, "HostConfig": host,
                "NetworkSettings": {"Ports": {}}, "Mounts": []}

    def test_effective_tmpfs_requires_rw_in_both_option_groups(self):
        expected = {"/tmp": canary.TMPFS_WORKER["/tmp"]}
        good = "11 1 0:50 / /tmp rw,nosuid,nodev,noexec - tmpfs tmpfs rw,size=524288k\n"
        self.assertEqual(canary._mountinfo_failures(good, expected), [])
        vfs_read_only = "11 1 0:50 / /tmp rw,nosuid,nodev,noexec - tmpfs tmpfs ro,size=524288k\n"
        self.assertIn({"target": "/tmp", "check": "super_rw"},
                      canary._mountinfo_failures(vfs_read_only, expected))
        mount_read_only = "11 1 0:50 / /tmp ro,nosuid,nodev,noexec - tmpfs tmpfs rw,size=524288k\n"
        self.assertIn({"target": "/tmp", "check": "mount_rw"},
                      canary._mountinfo_failures(mount_read_only, expected))
        flags_only_in_super = "11 1 0:50 / /tmp rw,relatime - tmpfs tmpfs rw,noexec,nosuid,nodev,size=524288k\n"
        self.assertIn({"target": "/tmp", "check": "mount_noexec"},
                      canary._mountinfo_failures(flags_only_in_super, expected))

    def test_inspect_accepts_declared_pgdata_volume_only_when_tmpfs_shadows_it(self):
        view = self._view("postgres")
        issues = canary.check_inspect(view, cid=view["Id"], role="postgres", run_id="a" * 24,
                                      expected_state="created", pg_id=None, contract=self.contract)
        self.assertEqual(issues, [])
        bad = json.loads(json.dumps(view))
        bad["Mounts"] = [{"Type": "volume", "Name": "anonymous", "Destination": "/var/lib/postgresql/data"}]
        issues = canary.check_inspect(bad, cid=bad["Id"], role="postgres", run_id="a" * 24,
                                      expected_state="created", pg_id=None, contract=self.contract)
        self.assertIn("actual_volume_mount", issues)
        self.assertIn("declared_pgdata_volume_not_shadowed_by_tmpfs", issues)

    def test_actual_inspect_rejects_malformed_capadd_shapes_and_sanitizes_values(self):
        malformed_values = [
            7,
            ["CHOWN", 7],
            {"CHOWN": False, "DAC_OVERRIDE": False, "FOWNER": False, "SETGID": False, "SETUID": False},
            ["synthetic-non-capability\ntext"],
            ["CHOWN"] * 65,
            ["A" * 129],
        ]
        for value in malformed_values:
            with self.subTest(value_type=type(value).__name__, value_count=(len(value) if isinstance(value, (list, dict)) else None)):
                runner = canary.DockerSyntheticCanary(run_id="a" * 24, contract=self.contract)
                view = self._view("postgres")
                view["HostConfig"]["CapAdd"] = value
                with mock.patch.object(runner, "_docker", return_value=(0, json.dumps(view))):
                    with self.assertRaisesRegex(canary.CanaryError, "POSTGRES_INSPECT_CONTRACT_MISMATCH"):
                        runner._inspect(view["Id"], "postgres", pg_id=None, state="created")
                check = runner.report["inspect_checks"][0]
                self.assertEqual(check["issues"], ["capability_allowlist"])
                observed = check["capability_observation"]["CapAdd"]
                self.assertNotIsInstance(observed, list)
                self.assertNotIn("synthetic-non-capability", json.dumps(observed))
                self.assertEqual(set(check["capability_observation"]), {"CapAdd", "CapDrop"})

    def test_actual_inspect_records_exact_valid_capability_tokens_only(self):
        runner = canary.DockerSyntheticCanary(run_id="a" * 24, contract=self.contract)
        view = self._view("postgres")
        view["HostConfig"]["CapAdd"] = ["CAP_CHOWN"]
        view["HostConfig"]["CapDrop"] = ["ALL"]
        with mock.patch.object(runner, "_docker", return_value=(0, json.dumps(view))):
            with self.assertRaisesRegex(canary.CanaryError, "POSTGRES_INSPECT_CONTRACT_MISMATCH"):
                runner._inspect(view["Id"], "postgres", pg_id=None, state="created")
        check = runner.report["inspect_checks"][0]
        self.assertEqual(check["issues"], ["capability_allowlist"])
        self.assertEqual(check["capability_observation"], {
            "CapAdd": ["CAP_CHOWN"], "CapDrop": ["ALL"]})
        self.assertEqual(set(check["capability_observation"]), {"CapAdd", "CapDrop"})

    def test_null_capadd_is_allowed_only_when_worker_has_no_added_capabilities(self):
        worker = self._view("worker")
        worker["HostConfig"]["CapAdd"] = None
        self.assertEqual(canary.check_inspect(worker, cid=worker["Id"], role="worker", run_id="a" * 24,
                                               expected_state="created", pg_id="b" * 64,
                                               contract=self.contract), [])
        postgres = self._view("postgres")
        postgres["HostConfig"]["CapAdd"] = None
        self.assertIn("capability_allowlist", canary.check_inspect(
            postgres, cid=postgres["Id"], role="postgres", run_id="a" * 24,
            expected_state="created", pg_id=None, contract=self.contract))
        worker["HostConfig"]["CapDrop"] = None
        self.assertIn("capability_allowlist", canary.check_inspect(
            worker, cid=worker["Id"], role="worker", run_id="a" * 24,
            expected_state="created", pg_id="b" * 64, contract=self.contract))

    def test_actual_inspect_accepts_exact_measured_postgres_capability_array(self):
        runner = canary.DockerSyntheticCanary(run_id="a" * 24, contract=self.contract)
        view = self._view("postgres")
        self.assertEqual(view["HostConfig"]["CapAdd"], [
            "CAP_CHOWN", "CAP_DAC_OVERRIDE", "CAP_FOWNER", "CAP_SETGID", "CAP_SETUID"])
        with mock.patch.object(runner, "_docker", return_value=(0, json.dumps(view))):
            result = runner._inspect(view["Id"], "postgres", pg_id=None, state="created")
        self.assertEqual(result["HostConfig"]["CapAdd"], list(canary.CAP_ADD_INSPECT))
        self.assertEqual(runner.report["inspect_checks"][0]["issues"], [])
        self.assertTrue(runner.report["inspect_checks"][0]["passed"])

    def test_actual_inspect_rejects_extra_and_mixed_postgres_capabilities(self):
        extra = [*canary.CAP_ADD_INSPECT, "CAP_NET_ADMIN"]
        mixed = ["CAP_CHOWN", "DAC_OVERRIDE", "CAP_FOWNER", "CAP_SETGID", "CAP_SETUID"]
        for cap_add in (extra, mixed):
            with self.subTest(cap_add=cap_add):
                runner = canary.DockerSyntheticCanary(run_id="a" * 24, contract=self.contract)
                view = self._view("postgres")
                view["HostConfig"]["CapAdd"] = cap_add
                with mock.patch.object(runner, "_docker", return_value=(0, json.dumps(view))):
                    with self.assertRaisesRegex(canary.CanaryError, "POSTGRES_INSPECT_CONTRACT_MISMATCH"):
                        runner._inspect(view["Id"], "postgres", pg_id=None, state="created")
                self.assertEqual(runner.report["inspect_checks"][0]["issues"], ["capability_allowlist"])

    def test_measured_labels_match_archived_r8_metadata_source(self):
        metadata = json.loads(canary.MEASURED_METADATA_PATH.read_text(encoding="utf-8"))
        worker = next(item for item in metadata["images"] if item["id"] == canary.WORKER_ID)
        postgres = next(item for item in metadata["images"] if item["id"] == canary.POSTGRES_ID)
        self.assertEqual(worker["labels"], canary.MEASURED_IMAGE_LABELS["worker"])
        self.assertEqual(postgres["labels"] or {}, canary.MEASURED_IMAGE_LABELS["postgres"])

    def test_measured_compose_labels_are_exact_and_unexpected_labels_fail(self):
        worker = self._view("worker")
        self.assertEqual(worker["Config"]["Labels"]["com.docker.compose.project"], "scrapping-999")
        self.assertEqual(worker["Config"]["Labels"]["com.docker.compose.service"], "geo-importer")
        self.assertEqual(worker["Config"]["Labels"]["com.docker.compose.version"], "5.1.4")
        self.assertEqual(canary.check_container_ownership(worker, cid=worker["Id"],
                         role="worker", run_id="a" * 24), [])
        worker["Config"]["Labels"]["unexpected"] = "other"
        self.assertIn("image_and_canary_labels", canary.check_container_ownership(
            worker, cid=worker["Id"], role="worker", run_id="a" * 24))

    def test_cleanup_ownership_is_separate_from_runtime_topology(self):
        worker = self._view("worker")
        worker["HostConfig"]["NetworkMode"] = "bridge"
        issues = canary.check_inspect(worker, cid=worker["Id"], role="worker", run_id="a" * 24,
                                      expected_state="created", pg_id="b" * 64, contract=self.contract)
        self.assertIn("network_mode", issues)
        self.assertEqual(canary.check_container_ownership(worker, cid=worker["Id"],
                         role="worker", run_id="a" * 24), [])

    def test_postgres_socket_mount_accepts_only_measured_canonical_alias(self):
        runner = canary.DockerSyntheticCanary(run_id="a" * 24, contract=self.contract)
        lines = [
            "11 1 0:50 / /var/lib/postgresql/data rw,noexec,nosuid,nodev - tmpfs tmpfs rw,size=10737418240",
            "12 1 0:51 / /run/postgresql rw,noexec,nosuid,nodev - tmpfs tmpfs rw,size=67108864",
            "13 1 0:52 / /tmp rw,noexec,nosuid,nodev - tmpfs tmpfs rw,size=536870912",
        ]
        def fake(args, **kwargs):
            if "readlink" in args:
                return 0, "/run/postgresql"
            return 0, "\n".join(lines)
        with mock.patch.object(runner, "_docker", side_effect=fake):
            runner._tmpfs("b" * 64, "postgres")
        self.assertEqual(runner.report["postgres_socket_target"], "/run/postgresql")
        self.assertTrue(runner.report["effective_tmpfs"][0]["passed"])

    def test_ambiguous_create_recovery_stays_unverified_and_never_claims_cleanup(self):
        runner = canary.DockerSyntheticCanary(run_id="a" * 24, contract=self.contract)
        def create_failure(args, **kwargs):
            if args[0] == "ps":
                return 0, ""
            raise canary.CanaryError("DOCKER_COMMAND_EXECUTION_FAILED")
        with mock.patch.object(runner, "_docker", side_effect=create_failure):
            with self.assertRaises(canary.CanaryError):
                runner._create_postgres()
        self.assertIn("postgres", runner.pending_creates)
        def ambiguous_recovery(args, **kwargs):
            return 0, ("b" * 64) + "\n" + ("c" * 64)
        with mock.patch.object(runner, "_docker", side_effect=ambiguous_recovery):
            runner._recover_pending_creates(None)
        self.assertEqual(runner.cleanup_unverified["postgres"], "UNVERIFIED_AMBIGUOUS_ID_SET")
        self.assertFalse(runner.report["cleanup_complete"])

    def test_cleanup_removes_exact_owned_id_even_when_topology_fails(self):
        runner = canary.DockerSyntheticCanary(run_id="a" * 24, contract=self.contract)
        view = self._view("worker", state="created")
        view["HostConfig"]["NetworkMode"] = "bridge"
        calls = []
        def fake(args, **kwargs):
            calls.append(args)
            if args[0] == "inspect": return 0, json.dumps(view)
            if args[0] == "ps" and len([x for x in calls if x[0] == "ps"]) == 1: return 0, "c" * 64
            if args[0] == "ps": return 0, ""
            return 0, ""
        with mock.patch.object(runner, "_docker", side_effect=fake):
            status = runner._remove_owned_exact("worker", "c" * 64, "b" * 64)
        self.assertEqual(status, "ABSENT")
        self.assertTrue(any(args[0] == "rm" and args[-1] == "c" * 64 for args in calls))

    def test_run_reservation_is_atomic_one_use(self):
        import tempfile
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[2]) as tmp:
            root = Path(tmp) / "consumed"
            with mock.patch.object(canary, "RESERVATION_ROOT", root):
                reserved = canary._reserve_run_once("a" * 24, "d" * 64)
                self.assertTrue(reserved.is_file())
                with self.assertRaisesRegex(canary.CanaryError, "CANARY_RUN_ALREADY_RESERVED"):
                    canary._reserve_run_once("a" * 24, "d" * 64)

    def test_missing_coordinator_approval_refuses_run_before_docker(self):
        import tempfile
        output = io.StringIO(); errors = io.StringIO()
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[2]) as tmp:
            missing_approval = Path(tmp) / "missing-approval.json"
            with mock.patch.object(canary, "AUTHORIZATION_PATH", missing_approval), \
                 mock.patch.object(canary.audit, "docker") as docker, \
                 contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
                self.assertEqual(canary.main(["--run", "--run-id", "a" * 24]), 2)
        docker.assert_not_called()
        self.assertIn("INDEPENDENT_CANARY_AUTHORIZATION_REQUIRED", errors.getvalue())

    def test_existing_reservation_refuses_before_any_docker_call(self):
        import tempfile
        output = io.StringIO(); errors = io.StringIO()
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[2]) as tmp:
            root = Path(tmp) / "consumed"
            with mock.patch.object(canary, "RESERVATION_ROOT", root):
                canary._reserve_run_once("a" * 24, "d" * 64)
                with mock.patch.object(canary, "_check_approval"), \
                     mock.patch.object(canary.audit, "docker") as docker, \
                     contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
                    self.assertEqual(canary.main(["--run", "--run-id", "a" * 24]), 2)
                docker.assert_not_called()
                self.assertIn("CANARY_RUN_ALREADY_RESERVED", errors.getvalue())

    def test_inspect_rejects_any_bind_or_unexpected_worker_volume(self):
        worker = self._view("worker")
        self.assertEqual(canary.check_inspect(worker, cid=worker["Id"], role="worker", run_id="a" * 24,
                                               expected_state="created", pg_id="b" * 64,
                                               contract=self.contract), [])
        bad = json.loads(json.dumps(worker)); bad["Mounts"] = [{"Type": "bind", "Destination": "/secret"}]
        issues = canary.check_inspect(bad, cid=bad["Id"], role="worker", run_id="a" * 24,
                                      expected_state="created", pg_id="b" * 64, contract=self.contract)
        self.assertIn("unexpected_bind_mount", issues)

    def test_helper_timeout_kills_process_without_unbounded_wait(self):
        class FakeProcess:
            def __init__(self):
                self.stdout = io.BytesIO(b"")
                self.returncode = None
                self.killed = False
            def poll(self): return self.returncode
            def wait(self, timeout=None):
                if self.returncode is None: raise canary.subprocess.TimeoutExpired("docker", timeout)
                return self.returncode
            def kill(self):
                self.killed = True
                self.returncode = -9
        process = FakeProcess()
        ticks = iter([0.0, 0.0, 0.0, 6.0, 6.0, 6.0])
        with mock.patch.object(canary.subprocess, "Popen", return_value=process), \
             mock.patch.object(canary.time, "monotonic", side_effect=lambda: next(ticks, 6.0)):
            with self.assertRaisesRegex(canary.CanaryError, "DOCKER_COMMAND_DEADLINE_EXCEEDED"):
                canary.run_pinned_docker(["create"], executable="C:/docker.exe",
                    endpoint=canary.DOCKER_ENDPOINT, timeout=5,
                    deadline=5.0, stdout_limit_bytes=128)
        self.assertTrue(process.killed)

    def test_expired_helper_deadline_refuses_before_process_creation(self):
        with mock.patch.object(canary.subprocess, "Popen") as popen:
            with self.assertRaisesRegex(canary.CanaryError, "DOCKER_COMMAND_DEADLINE_EXCEEDED"):
                canary.run_pinned_docker(["info"], executable="C:/docker.exe",
                    endpoint=canary.DOCKER_ENDPOINT, timeout=1,
                    deadline=time.monotonic() - 1, stdout_limit_bytes=128)
        popen.assert_not_called()

    def test_plan_only_is_exact_and_never_calls_docker(self):
        output = io.StringIO()
        with mock.patch.object(canary.audit, "docker", side_effect=AssertionError("Docker must not be called")), \
             contextlib.redirect_stdout(output):
            self.assertEqual(canary.main(["--plan-only"]), 0)
        doc = json.loads(output.getvalue())
        frozen = json.loads((canary.EVIDENCE / "capability-inspect-correction-r1" / "canary-plan.json").read_text(encoding="utf-8"))
        self.assertEqual(doc, frozen)
        self.assertFalse(doc["docker_calls"])
        self.assertEqual(doc["docker_endpoint"], canary.DOCKER_ENDPOINT)
        self.assertEqual(doc["cleanup"]["order"], ["worker", "postgres"])
        self.assertFalse(doc["stdout_deadline"]["reader_thread"])
        self.assertFalse(doc["stdout_deadline"]["blocking_close_after_reader_join"])
        self.assertIn("do_not_stop_or_remove_container", doc["cleanup"]["unexpected_volume"])
        self.assertEqual(doc["report_write_failure"]["stderr_preserves"],
                         ["docker_called", "run_id", "cleanup", "cleanup_complete", "unexpected_volumes"])
        self.assertTrue(doc["volume_contract"]["actual_volume_mounts_allowed"] is False)
        self.assertEqual(doc["deadlines"]["cleanup_reserve_seconds"], 132)
        self.assertEqual(doc["helper_sha256"], canary.sha256_file(Path(canary.audit.__file__).resolve()))
        self.assertTrue(Path(doc["docker_executable"]).is_absolute())
        self.assertEqual(doc["docker_executable_sha256"], canary.sha256_file(Path(doc["docker_executable"])))

    def test_pinned_docker_launcher_executes_absolute_path_with_fixed_endpoint(self):
        class FakeProcess:
            def __init__(self):
                self.stdout = io.BytesIO(b"OK\n")
                self.returncode = 0
            def poll(self): return 0
            def wait(self, timeout=None): return 0
            def kill(self): self.returncode = -9
        executable = r"C:\Program Files\Docker\Docker\resources\bin\docker.exe"
        with mock.patch.object(canary.subprocess, "Popen", return_value=FakeProcess()) as popen:
            result = canary.run_pinned_docker(["info"], executable=executable,
                endpoint=canary.DOCKER_ENDPOINT, timeout=2,
                deadline=time.monotonic() + 2, stdout_limit_bytes=128)
        self.assertEqual(result.stdout, b"OK\n")
        self.assertEqual(popen.call_args.args[0][0], executable)
        self.assertEqual(popen.call_args.args[0][1:3], ["--host", canary.DOCKER_ENDPOINT])

    def test_exact_container_presence_distinguishes_absent_and_docker_error(self):
        runner = canary.DockerSyntheticCanary(run_id="a" * 24, contract=self.contract)
        with mock.patch.object(runner, "_docker", return_value=(0, "")):
            self.assertEqual(runner._presence("b" * 64), "ABSENT")
        with mock.patch.object(runner, "_docker", side_effect=canary.CanaryError("DOCKER_COMMAND_EXECUTION_FAILED")):
            self.assertEqual(runner._presence("b" * 64), "ERROR")

    def test_create_arguments_are_synthetic_only_and_use_no_bind_or_volume_flags(self):
        runner = canary.DockerSyntheticCanary(run_id="a" * 24, contract=self.contract)
        commands = []
        def fake(args, **kwargs):
            commands.append(args)
            if args[0] == "ps":
                return (0, "")
            return (0, "b" * 64 if args[0] == "create" and "postgres" in args[3] else "c" * 64)
        with mock.patch.object(runner, "_docker", side_effect=fake):
            pg = runner._create_postgres()
            worker = runner._create_worker(pg)
        self.assertEqual(pg, "b" * 64)
        self.assertEqual(worker, "c" * 64)
        create_commands = [args for args in commands if args[0] == "create"]
        self.assertEqual(len(create_commands), 2)
        pg_args, worker_args = create_commands
        self.assertIn("--pull=never", pg_args)
        self.assertIn("--network=none", pg_args)
        self.assertIn("--network=container:" + pg, worker_args)
        for args in (pg_args, worker_args):
            self.assertNotIn("--mount", args)
            self.assertNotIn("--volume", args)
            self.assertNotIn("--publish", args)
        self.assertEqual([pg_args[i + 1] for i, value in enumerate(pg_args[:-1]) if value == "--cap-add"],
                         list(canary.CAP_ADD))
        self.assertFalse(any(value.startswith("CAP_") for i, value in enumerate(pg_args[:-1])
                             if pg_args[i] == "--cap-add"))
        self.assertIn("/var/lib/postgresql/data:rw,noexec,nosuid,nodev,size=10737418240",
                      pg_args)
        password = next(value.split("=", 1)[1] for value in pg_args if value.startswith("POSTGRES_PASSWORD="))
        self.assertNotIn(password, json.dumps(runner.report))

    def test_readiness_command_targets_loopback_tcp_after_mount_stage(self):
        runner = canary.DockerSyntheticCanary(run_id="a" * 24, contract=self.contract)
        calls = []
        def fake(args, **kwargs):
            calls.append(args)
            return (0, "")
        with mock.patch.object(runner, "_docker", side_effect=fake), mock.patch.object(canary.time, "sleep"):
            runner._wait_postgres_tcp("b" * 64)
        self.assertEqual(calls[0][2:8], ["pg_isready", "-q", "-h", "127.0.0.1", "-p", "5432"])
        self.assertEqual(runner.report["postgres_tcp_readiness"]["status"], "READY")

    def test_unexpected_volume_identity_is_exact_and_cleanup_does_not_remove_it(self):
        view = self._view("postgres")
        view["Mounts"] = [{"Type": "volume", "Name": "unexpected-123", "Driver": "local",
                           "Destination": "/var/lib/postgresql/data", "Source": r"C:\\docker\\volumes\\unexpected-123",
                           "RW": True, "Propagation": "rprivate"}]
        runner = canary.DockerSyntheticCanary(run_id="a" * 24, contract=self.contract)
        with mock.patch.object(runner, "_docker", return_value=(0, json.dumps(view))):
            with self.assertRaisesRegex(canary.CanaryError, "POSTGRES_INSPECT_CONTRACT_MISMATCH"):
                runner._inspect(view["Id"], "postgres", pg_id=None, state="created")
        self.assertEqual(runner.report["unexpected_volumes"], [{
            "container_id": view["Id"], "role": "postgres", "phase": "created",
            "volume": {"Name": "unexpected-123", "Driver": "local",
                       "Destination": "/var/lib/postgresql/data",
                       "Source": r"C:\\docker\\volumes\\unexpected-123",
                       "RW": True, "Propagation": "rprivate"}}])
        with mock.patch.object(runner, "_docker", side_effect=AssertionError("must not delete unexpected-volume owner")) as docker:
            self.assertEqual(runner._remove_owned_exact("postgres", view["Id"], None),
                             "UNVERIFIED_UNEXPECTED_VOLUME")
        docker.assert_not_called()

    def test_post_stop_inspect_checks_mounts_before_remove(self):
        runner = canary.DockerSyntheticCanary(run_id="a" * 24, contract=self.contract)
        before = self._view("postgres", state="running")
        after = json.loads(json.dumps(before))
        after["State"] = {"Status": "exited", "Running": False}
        after["Mounts"] = [{"Type": "volume", "Name": "synthetic-post-stop", "Driver": "local",
                             "Destination": "/var/lib/postgresql/data", "Source": r"C:\\docker\\volumes\\synthetic-post-stop",
                             "RW": True, "Propagation": "rprivate"}]
        calls = []
        def fake(args, **kwargs):
            calls.append(list(args))
            if args[0] == "inspect":
                payload = before if len([item for item in calls if item[0] == "inspect"]) == 1 else after
                return 0, json.dumps(payload)
            if args[0] == "stop":
                return 0, ""
            raise AssertionError(f"unexpected cleanup command: {args[0]}")
        with mock.patch.object(runner, "_docker", side_effect=fake):
            result = runner._remove_owned_exact("postgres", before["Id"], None)
        self.assertEqual(result, "UNVERIFIED_UNEXPECTED_VOLUME")
        self.assertEqual([item[0] for item in calls], ["inspect", "stop", "inspect"])
        self.assertEqual(len(runner.report["unexpected_volumes"]), 1)
        observed = runner.report["unexpected_volumes"][0]
        self.assertEqual(observed["phase"], "post_stop")
        self.assertEqual(observed["volume"]["Name"], "synthetic-post-stop")
        self.assertEqual(runner.report["docker_volume_created_by_runner"], "UNVERIFIED_UNEXPECTED_VOLUME")

    def test_unverified_docker_child_stops_all_later_runtime_cleanup_calls(self):
        runner = canary.DockerSyntheticCanary(run_id="a" * 24, contract=self.contract,
            pinned_plan={"docker_executable": str(Path(sys.executable).resolve()),
                         "docker_executable_sha256": canary.sha256_file(Path(sys.executable).resolve()),
                         "script_sha256": canary.sha256_file(Path(canary.__file__).resolve()),
                         "helper_sha256": canary.sha256_file(Path(canary.audit.__file__).resolve()),
                         "python_launcher_sha256": canary.sha256_file(Path(sys.executable).resolve())})
        runner.command_cleanup_unverified = True
        runner.created["postgres"] = "b" * 64
        runner.report["docker_called"] = True
        with mock.patch.object(canary.subprocess, "Popen", side_effect=AssertionError("must not launch Docker")):
            report = runner.run()
        self.assertEqual(report["cleanup"]["postgres"], "UNVERIFIED_DOCKER_CLI_CHILD_ACTIVE")
        self.assertEqual(report["cleanup"]["docker_cli"], "UNVERIFIED_CHILD_ACTIVE")
        self.assertFalse(report["cleanup_complete"])

    def test_failure_after_runtime_report_write_error_preserves_run_and_cleanup(self):
        class FakeCanary:
            def __init__(self, *, run_id, **_kwargs):
                self.report = {"run_id": run_id, "docker_called": True,
                               "cleanup": {"postgres": "STILL_PRESENT"},
                               "cleanup_complete": False, "unexpected_volumes": []}
            def run(self):
                return self.report
        error_output = io.StringIO()
        with mock.patch.object(canary, "load_contract", return_value=self.contract), \
             mock.patch.object(canary, "plan", return_value={"docker_executable": "C:/docker.exe",
                 "docker_executable_sha256": "a" * 64, "script_sha256": "b" * 64,
                 "approval_plan_sha256": "c" * 64}), \
             mock.patch.object(canary, "_check_approval"), \
             mock.patch.object(canary, "_reserve_run_once"), \
             mock.patch.object(canary, "DockerSyntheticCanary", FakeCanary), \
             mock.patch.object(canary, "_write_report", side_effect=OSError("disk full")), \
             contextlib.redirect_stderr(error_output):
            self.assertEqual(canary.main(["--run", "--run-id", "a" * 24]), 2)
        failure = json.loads(error_output.getvalue())
        self.assertTrue(failure["docker_called"])
        self.assertEqual(failure["run_id"], "a" * 24)
        self.assertEqual(failure["cleanup"], {"postgres": "STILL_PRESENT"})
        self.assertFalse(failure["cleanup_complete"])

    @unittest.skipUnless(os.name == "nt", "Windows anonymous-pipe inheritance regression")
    def test_hard_deadline_does_not_wait_for_descendant_holding_stdout(self):
        real_popen = subprocess.Popen
        child_code = (
            "import subprocess,sys; "
            "p=subprocess.Popen([sys.executable,'-I','-c','import time;time.sleep(1.2)'], "
            "stdout=sys.stdout,stderr=sys.stderr); "
            "print('descendant='+str(p.pid),flush=True)"
        )
        def launch_fixture(_argv, **kwargs):
            return real_popen([sys.executable, "-I", "-c", child_code], **kwargs)
        started = time.monotonic()
        with mock.patch.object(canary.subprocess, "Popen", side_effect=launch_fixture):
            result = canary.run_pinned_docker(["synthetic"], executable=sys.executable,
                endpoint=canary.DOCKER_ENDPOINT, timeout=0.8,
                deadline=time.monotonic() + 0.8, stdout_limit_bytes=2048)
        elapsed = time.monotonic() - started
        text = result.stdout.decode("utf-8")
        self.assertIn("descendant=", text)
        self.assertLess(elapsed, 0.8)
        # Stop the short-lived fixture child so the test leaves no process behind.
        pid = int(text.split("descendant=", 1)[1].splitlines()[0])
        import ctypes
        from ctypes import wintypes
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel32.OpenProcess.restype = wintypes.HANDLE
        kernel32.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        handle = kernel32.OpenProcess(0x0001, False, pid)
        if handle:
            kernel32.TerminateProcess(handle, 0)
            kernel32.CloseHandle(handle)

    @unittest.skipUnless(os.name == "nt", "Windows child termination regression")
    def test_stdout_peek_or_read_failure_kills_and_verifies_direct_child(self):
        for failure in ("peek", "read"):
            with self.subTest(failure=failure):
                launched = []
                real_popen = subprocess.Popen

                def launch_fixture(_argv, **kwargs):
                    child = real_popen([sys.executable, "-I", "-c", "import time;time.sleep(30)"], **kwargs)
                    launched.append(child)
                    return child

                class FakeKernel32:
                    def PeekNamedPipe(self, *_args):
                        if failure == "peek":
                            return 0
                        _args[4]._obj.value = 1
                        return 1

                started = time.monotonic()
                with mock.patch.object(canary.subprocess, "Popen", side_effect=launch_fixture), \
                        mock.patch.object(canary.ctypes, "WinDLL", return_value=FakeKernel32()), \
                        mock.patch.object(canary.ctypes, "get_last_error", return_value=5), \
                        mock.patch.object(canary.os, "read", side_effect=OSError("synthetic read failure")
                                          if failure == "read" else os.read):
                    with self.assertRaises(canary.CanaryError) as caught:
                        canary.run_pinned_docker(["synthetic"], executable=sys.executable,
                            endpoint=canary.DOCKER_ENDPOINT, timeout=1.0,
                            deadline=time.monotonic() + 1.0, stdout_limit_bytes=2048)
                self.assertEqual(str(caught.exception),
                                 "DOCKER_STDOUT_PEEK_FAILED" if failure == "peek" else "DOCKER_STDOUT_READ_FAILED")
                self.assertLess(time.monotonic() - started, 1.0)
                self.assertEqual(len(launched), 1)
                self.assertIsNotNone(launched[0].poll(), "direct child must be reaped before returning the error")

    @unittest.skipUnless(os.name == "nt", "Windows bounded unverified-child regression")
    def test_stdout_failure_reports_cleanup_unverified_if_child_cannot_be_reaped_by_deadline(self):
        launched = []
        popen_class = subprocess.Popen
        def launch_fixture(_argv, **kwargs):
            child = popen_class([sys.executable, "-I", "-c", "import time;time.sleep(30)"], **kwargs)
            launched.append(child)
            return child
        class FakeKernel32:
            def PeekNamedPipe(self, *_args):
                return 0
        try:
            with mock.patch.object(canary.subprocess, "Popen", side_effect=launch_fixture), \
                    mock.patch.object(popen_class, "kill", return_value=None), \
                    mock.patch.object(canary.ctypes, "WinDLL", return_value=FakeKernel32()), \
                    mock.patch.object(canary.ctypes, "get_last_error", return_value=5):
                with self.assertRaisesRegex(canary.CanaryError, "DOCKER_COMMAND_CLEANUP_UNVERIFIED"):
                    canary.run_pinned_docker(["synthetic"], executable=sys.executable,
                        endpoint=canary.DOCKER_ENDPOINT, timeout=0.2,
                        deadline=time.monotonic() + 0.2, stdout_limit_bytes=2048)
            self.assertEqual(len(launched), 1)
            self.assertIsNone(launched[0].poll(), "fixture demonstrates an unverified live direct child")
        finally:
            for process in launched:
                if process.poll() is None:
                    process.kill()
                    process.wait(timeout=2)


if __name__ == "__main__":
    unittest.main()




