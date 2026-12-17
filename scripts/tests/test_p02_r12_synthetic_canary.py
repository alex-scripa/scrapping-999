from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
import time
import unittest
from unittest import mock

from scripts import p02_r8_runtime_canary_r12 as canary


class R12SyntheticCanaryTests(unittest.TestCase):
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
            "CapAdd": [] if worker else list(canary.CAP_ADD),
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
                "Name": f"/r12-r8-canary-{role}-{run_id}",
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
        output = io.StringIO(); errors = io.StringIO()
        with mock.patch.object(canary.audit, "docker") as docker, \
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
        self.assertFalse(doc["docker_calls"])
        self.assertEqual(doc["docker_endpoint"], canary.DOCKER_ENDPOINT)
        self.assertEqual(doc["cleanup"]["order"], ["worker", "postgres"])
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


if __name__ == "__main__":
    unittest.main()




