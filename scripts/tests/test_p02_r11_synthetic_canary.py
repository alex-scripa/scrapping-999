from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
import time
import unittest
from unittest import mock

from scripts import p02_r8_runtime_canary_r11 as canary


class R11SyntheticCanaryTests(unittest.TestCase):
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
        labels = {"org.openai.codex.p02.r8.canary.run": run_id,
                  "org.openai.codex.p02.r8.canary.role": role}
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
                "Name": f"/r11-r8-canary-{role}-{run_id}",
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

    def test_inspect_rejects_any_bind_or_unexpected_worker_volume(self):
        worker = self._view("worker")
        self.assertEqual(canary.check_inspect(worker, cid=worker["Id"], role="worker", run_id="a" * 24,
                                               expected_state="created", pg_id="b" * 64,
                                               contract=self.contract), [])
        bad = json.loads(json.dumps(worker)); bad["Mounts"] = [{"Type": "bind", "Destination": "/secret"}]
        issues = canary.check_inspect(bad, cid=bad["Id"], role="worker", run_id="a" * 24,
                                      expected_state="created", pg_id="b" * 64, contract=self.contract)
        self.assertIn("unexpected_bind_mount", issues)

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
