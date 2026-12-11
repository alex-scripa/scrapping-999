from __future__ import annotations

import contextlib
import inspect
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import unittest
from unittest import mock

from scripts import p02_r8_research_export_controller_r23 as controller
from scripts import p02_r8_export_worker_r8 as worker


class R23VersionedPairBoundControllerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=controller.ROOT)
        self.root = Path(self.temp.name)
        self.runtime = controller.DockerRuntime(time.monotonic() + 30)
        self.runtime.output_root = self.root / "outputs"
        self.runtime.output_root.mkdir()
        self.token = "a" * 24
        self.contract_hash = "b" * 64

    def tearDown(self):
        # All test paths are disposable children of this fixture.
        self.temp.cleanup()

    def _observed_inspect_view(self, role):
        """Expand the preserved sanitized inspect summary using the pinned create contract."""
        saved = (controller.ROOT / "docs/evidence/p02/r8-export/runtime-package/r10-runtime-corrections/"
                 "archive/r9-runtime-corrections/archive/r8-snapshot/docs/evidence/p02/r8-export/"
                 "runtime-package/r8-acl-corrections/run-state-r8/"
                 "2eeb9a3913888c1e183bd19d-container-metadata.json")
        records = json.loads(saved.read_text(encoding="utf-8"))
        record = next(item for item in records if bool(item["Id"].startswith("3305")) == (role == "worker"))
        contract = json.loads(controller.CONTRACT_PATH.read_text(encoding="utf-8"))
        expected_sources = {}
        mounts = []
        for index, original in enumerate(record["Mounts"]):
            fixture_source = self.root / f"{role}-source-{index}.fixture"
            fixture_source.write_bytes(b"synthetic source")
            destination = original["Destination"]
            if role == "worker":
                destination = {
                    "/runner/p02_r8_research_export_r5.py": "/runner/p02_r8_research_export_r6.py",
                    "/runner/p02_r8_export_worker_r5.py": "/runner/p02_r8_export_worker_r8.py",
                    "/runner/p02_r8_export_worker_r7.py": "/runner/p02_r8_export_worker_r8.py",
                }.get(destination, destination)
            expected_sources[destination] = fixture_source
            mount = dict(original)
            mount["Destination"] = destination
            mount["Source"] = str(fixture_source)
            mounts.append(mount)
        labels = dict(record["Labels"])
        worker = role == "worker"
        pg_memory = contract["resource_caps"]["postgres_memory_bytes"]
        worker_memory = contract["resource_caps"]["worker_memory_bytes"]
        cpu = contract["resource_caps"]["worker_cpus" if worker else "postgres_cpus"]
        config = {
            "Labels": labels,
            "Entrypoint": ["python"] if worker else ["docker-entrypoint.sh"],
            "Cmd": (["-u", "/runner/p02_r8_export_worker_r8.py", "--run"] if worker else
                    ["postgres", "-c", "listen_addresses=127.0.0.1,::1", "-c",
                     "hba_file=/runner/pg_hba.conf", "-c", "password_encryption=scram-sha-256"]),
            "User": "65534:65534" if worker else "",
            "Healthcheck": {"Test": ["NONE"]},
            "Env": ([f"P02_R8_CONTRACT_SHA256={labels['org.openai.codex.p02.export.contract']}",
                     f"P02_R8_INPUT_SHA256={labels['org.openai.codex.p02.export.input']}"] if worker else
                    ["POSTGRES_USER=p02_bootstrap", "POSTGRES_DB=p02_export",
                     "POSTGRES_PASSWORD_FILE=/run/secrets/bootstrap-db-password"]),
        }
        host = {
            "NetworkMode": record["NetworkMode"],
            "PortBindings": record["PortBindings"],
            "Memory": record["Memory"],
            "MemorySwap": record["Memory"],
            "NanoCpus": record["NanoCpus"],
            "PidsLimit": contract["resource_caps"]["worker_pids" if worker else "postgres_pids"],
            "ReadonlyRootfs": True,
            "RestartPolicy": {"Name": "no"},
            "LogConfig": {"Type": "none"},
            "CapDrop": ["ALL"],
            "CapAdd": list(controller.POSTGRES_BOOTSTRAP_CAP_ADD_INSPECT) if not worker else [],
            "SecurityOpt": ["no-new-privileges:true"],
            "Tmpfs": dict(record["Tmpfs"]),
        }
        full = {"Id": record["Id"], "Image": record["Image"], "State": dict(record["State"]),
                "Config": config, "HostConfig": host, "Mounts": mounts,
                "NetworkSettings": {"Ports": {}}}
        return full, labels, expected_sources, contract

    @staticmethod
    def _serialize_projection_fixture(view):
        """Offline stand-in for Docker's Go-template field/JSON serialization."""
        config = view["Config"]
        host = view["HostConfig"]
        fields = {
            "Id": view["Id"], "Image": view["Image"], "Status": view["State"]["Status"],
            "Running": view["State"]["Running"], "Pid": view["State"]["Pid"],
            "StartedAt": view["State"]["StartedAt"], "FinishedAt": view["State"]["FinishedAt"],
            "Labels": config["Labels"], "User": config["User"], "Entrypoint": config["Entrypoint"],
            "Cmd": config["Cmd"], "HealthcheckTest": (None if config["Healthcheck"] is None else config["Healthcheck"]["Test"]),
            "NetworkMode": host["NetworkMode"], "PortBindings": host["PortBindings"],
            "ReadonlyRootfs": host["ReadonlyRootfs"], "Memory": host["Memory"],
            "MemorySwap": host["MemorySwap"], "NanoCpus": host["NanoCpus"],
            "PidsLimit": host["PidsLimit"], "RestartPolicyName": host["RestartPolicy"]["Name"],
            "LogConfigType": host["LogConfig"]["Type"], "CapAdd": host["CapAdd"],
            "CapDrop": host["CapDrop"], "SecurityOpt": host["SecurityOpt"],
            "Tmpfs": host["Tmpfs"], "Ports": view["NetworkSettings"]["Ports"],
        }
        lines = [f"{key}\t{json.dumps(value, separators=(',', ':'))}" for key, value in fields.items()]
        for mount in view["Mounts"]:
            row = [mount[k] for k in ("Type", "Source", "Destination", "RW")]
            lines.append("Mount\t" + "\t".join(json.dumps(x, separators=(",", ":")) for x in row))
        required_names = {"POSTGRES_USER", "POSTGRES_DB", "POSTGRES_PASSWORD_FILE",
                          "P02_R8_CONTRACT_SHA256", "P02_R8_INPUT_SHA256"}
        for item in config["Env"]:
            # Docker CLI registers split as strings.Split, and the template
            # indexes element 1 only when the split has exactly two parts.
            parts = item.split("=")
            key = parts[0]
            if len(parts) != 2:
                lines.append("EnvMalformed\t" + json.dumps(key))
                continue
            line = "Env\t" + json.dumps(key)
            if key in required_names:
                line += "\t" + json.dumps(parts[1])
            lines.append(line)
        return "\n".join(lines)

    def test_postgres_capability_allowlist_is_exact_across_all_guards(self):
        view, labels, sources, contract = self._observed_inspect_view("postgres")
        mode = view["HostConfig"]["NetworkMode"]
        controller._check_r5_container_view(view, view["Id"], "postgres", controller.POSTGRES_ID,
                                            labels, mode, contract, sources, expected_status="created")
        runtime = controller.DockerRuntime(time.monotonic() + 10)
        with mock.patch.object(runtime, "inspect_container", return_value=view):
            runtime.verify_owned_container(view["Id"], "postgres", labels, mode)
        controller._check_neverstarted_cleanup_view(view, view["Id"], "postgres",
                                                    controller.POSTGRES_ID, labels, mode)
        for cap_add in ([], list(controller.POSTGRES_BOOTSTRAP_CAP_ADD_INSPECT[:-1]),
                        [*controller.POSTGRES_BOOTSTRAP_CAP_ADD_INSPECT, "CAP_NET_ADMIN"],
                        ["CAP_CHOWN", "DAC_OVERRIDE", "CAP_FOWNER", "CAP_SETGID", "CAP_SETUID"],
                        {name: False for name in controller.POSTGRES_BOOTSTRAP_CAP_ADD_INSPECT}, 7):
            bad = json.loads(json.dumps(view)); bad["HostConfig"]["CapAdd"] = cap_add
            with self.subTest(cap_add=cap_add), self.assertRaises(controller.ControllerError):
                controller._check_r5_container_view(bad, bad["Id"], "postgres", controller.POSTGRES_ID,
                                                     labels, mode, contract, sources, expected_status="created")
            with mock.patch.object(runtime, "inspect_container", return_value=bad):
                with self.assertRaises(controller.ControllerError):
                    runtime.verify_owned_container(bad["Id"], "postgres", labels, mode)

    def test_worker_must_have_no_added_capabilities(self):
        view, labels, sources, contract = self._observed_inspect_view("worker")
        mode = view["HostConfig"]["NetworkMode"]
        for cap_add in (["CAP_CHOWN"], list(controller.POSTGRES_BOOTSTRAP_CAP_ADD_INSPECT)):
            bad = json.loads(json.dumps(view)); bad["HostConfig"]["CapAdd"] = cap_add
            with self.subTest(cap_add=cap_add), self.assertRaises(controller.ControllerError):
                controller._check_r5_container_view(bad, bad["Id"], "worker", controller.WORKER_ID,
                                                     labels, mode, contract, sources, expected_status="created")
        bad = json.loads(json.dumps(view)); bad["HostConfig"]["SecurityOpt"] = []
        with self.assertRaises(controller.ControllerError):
            controller._check_neverstarted_cleanup_view(bad, bad["Id"], "worker",
                                                        controller.WORKER_ID, labels, mode)

    def test_real_export_inspect_uses_measured_r13_capabilities_exactly(self):
        report_path = (controller.ROOT / "docs/evidence/p02/r8-export/runtime-package/r13-runtime-corrections/"
                       "run-state-r13/5809e4fda4b436ec4e66041c-canary.json")
        report = json.loads(report_path.read_text(encoding="utf-8"))
        observed = report["inspect_checks"][0]["capability_observation"]
        self.assertEqual(observed, {
            "CapAdd": ["CAP_CHOWN", "CAP_DAC_OVERRIDE", "CAP_FOWNER", "CAP_SETGID", "CAP_SETUID"],
            "CapDrop": ["ALL"]})
        view, labels, sources, contract = self._observed_inspect_view("postgres")
        view["HostConfig"]["CapAdd"] = observed["CapAdd"]
        view["HostConfig"]["CapDrop"] = observed["CapDrop"]
        controller._check_r5_container_view(view, view["Id"], "postgres", controller.POSTGRES_ID,
                                            labels, view["HostConfig"]["NetworkMode"], contract, sources,
                                            expected_status="created")

    def test_r13_canary_tmpfs_summary_matches_r11_target_counts(self):
        report_path = (controller.ROOT / "docs/evidence/p02/r8-export/runtime-package/r13-runtime-corrections/"
                       "run-state-r13/63100c44df9c4d89bd09bb4c-canary.json")
        report = json.loads(report_path.read_text(encoding="utf-8"))
        self.assertEqual(report["status"], "SYNTHETIC_CANARY_PASS_CLEANED")
        self.assertTrue(report["cleanup_complete"])
        contract = json.loads(controller.CONTRACT_PATH.read_text(encoding="utf-8"))
        for role in ("postgres", "worker"):
            summary = next(item for item in report["effective_tmpfs"] if item["role"] == role)
            self.assertTrue(summary["passed"])
            self.assertEqual(summary["issues"], [])
            self.assertEqual(summary["targets_verified"], len(controller._effective_tmpfs_contract(role, contract)))
        self.assertEqual(report["postgres_socket_target"], "/run/postgresql")

    def test_worker_null_capadd_only_means_empty_additions_and_capdrop_stays_required(self):
        view, labels, sources, contract = self._observed_inspect_view("worker")
        view["HostConfig"]["CapAdd"] = None
        controller._check_r5_container_view(view, view["Id"], "worker", controller.WORKER_ID,
                                            labels, view["HostConfig"]["NetworkMode"], contract, sources,
                                            expected_status="created")
        for cap_drop in (None, 7, ["ALL", 7]):
            bad = json.loads(json.dumps(view)); bad["HostConfig"]["CapDrop"] = cap_drop
            with self.subTest(cap_drop=cap_drop), self.assertRaises(controller.ControllerError):
                controller._check_r5_container_view(bad, bad["Id"], "worker", controller.WORKER_ID,
                                                    labels, bad["HostConfig"]["NetworkMode"], contract, sources,
                                                    expected_status="created")

    def test_postgres_create_arguments_use_only_audited_bootstrap_caps(self):
        runtime = controller.DockerRuntime(time.monotonic() + 300)
        contract = json.loads(controller.CONTRACT_PATH.read_text(encoding="utf-8"))
        labels = {"org.openai.codex.p02.export.token": self.token}
        captured = []
        with mock.patch.object(runtime, "_run", side_effect=lambda args, *a: captured.extend([args]) or "a" * 64):
            runtime.create_postgres(contract, labels, self.root / "out", self.root / "synthetic-secret")
        args = captured[0]
        self.assertEqual([args[i + 1] for i, value in enumerate(args[:-1]) if value == "--cap-add"],
                         list(controller.POSTGRES_BOOTSTRAP_CAP_ADD))
        self.assertFalse(any(value.startswith("CAP_") for i, value in enumerate(args[:-1])
                             if args[i] == "--cap-add"))
        self.assertEqual(args.count("--cap-drop=ALL"), 1)
        self.assertNotIn("--privileged", args)

    def test_effective_tmpfs_positive_contracts_and_tamper_cases(self):
        contract = json.loads(controller.CONTRACT_PATH.read_text(encoding="utf-8"))
        pg = controller._effective_tmpfs_contract("postgres", contract)
        worker = controller._effective_tmpfs_contract("worker", contract)
        def line(target, size, options="rw,nosuid,nodev,noexec,relatime", fs="tmpfs", source="tmpfs",
                 super_options=None):
            super_options = super_options or f"rw,size={size}"
            return f"30 20 0:42 / {target} {options} - {fs} {source} {super_options}\n"
        pg_info = "".join(line(target, size) for target, size in pg.items())
        worker_info = line("/tmp", worker["/tmp"])
        self.assertEqual(controller.validate_effective_tmpfs(pg_info, pg), [])
        self.assertEqual(controller.validate_effective_tmpfs(worker_info, worker), [])
        bad_fixtures = [
            line("/tmp", worker["/tmp"], fs="overlay"),
            line("/tmp", worker["/tmp"], source="/dev/sda"),
            line("/tmp", worker["/tmp"], options="ro,nosuid,nodev,noexec"),
            line("/tmp", worker["/tmp"], super_options=f"ro,size={worker['/tmp']}"),
            line("/tmp", worker["/tmp"], super_options=f"size={worker['/tmp']}"),
            line("/tmp", worker["/tmp"], options="rw,relatime",
                 super_options=f"rw,noexec,nosuid,nodev,size={worker['/tmp']}"),
            line("/tmp", worker["/tmp"], options="rw,nodev,noexec"),
            line("/tmp", worker["/tmp"] - 1),
            line("/tmp", worker["/tmp"]) + line("/tmp", worker["/tmp"]),
            "30 20 0:42 / /var/other rw,nosuid,nodev,noexec - tmpfs tmpfs rw,size=536870912\n",
        ]
        for fixture in bad_fixtures:
            with self.subTest(fixture=fixture):
                self.assertTrue(controller.validate_effective_tmpfs(fixture, worker))

    def test_effective_tmpfs_runtime_reads_mountinfo_and_fails_closed(self):
        runtime = controller.DockerRuntime(time.monotonic() + 300)
        contract = json.loads(controller.CONTRACT_PATH.read_text(encoding="utf-8"))
        good = "30 20 0:42 / /tmp rw,nosuid,nodev,noexec - tmpfs tmpfs rw,size=536870912"
        with mock.patch.object(runtime, "_run", return_value=good) as run:
            self.assertEqual(runtime.verify_effective_tmpfs("a" * 64, "worker", contract),
                             {"status": "PASS", "targets_verified": 1})
        run.assert_called_once_with(["exec", "a" * 64, "cat", "/proc/self/mountinfo"], 5, 65536)
        with mock.patch.object(runtime, "_run", return_value=good.replace("tmpfs tmpfs", "overlay tmpfs")):
            with self.assertRaisesRegex(controller.ControllerError, "EFFECTIVE_TMPFS_WORKER_MISMATCH"):
                runtime.verify_effective_tmpfs("a" * 64, "worker", contract)

    def test_inspect_projection_uses_closed_template_and_omits_large_irrelevant_fields(self):
        self.assertNotIn("json .}}", controller.INSPECT_FORMAT)
        self.assertIn("range .Mounts", controller.INSPECT_FORMAT)
        self.assertIn("json .Config.Labels", controller.INSPECT_FORMAT)
        self.assertIn("json .HostConfig.CapAdd", controller.INSPECT_FORMAT)
        self.assertIn('split . "="', controller.INSPECT_FORMAT)
        self.assertIn("eq (len $parts) 2", controller.INSPECT_FORMAT)
        self.assertIn("if .Config.Healthcheck", controller.INSPECT_FORMAT)
        self.assertIn("json nil", controller.INSPECT_FORMAT)
        self.assertIn("EnvMalformed", controller.INSPECT_FORMAT)
        self.assertIn("P02_R8_CONTRACT_SHA256", controller.INSPECT_FORMAT)
        self.assertIn("POSTGRES_PASSWORD_FILE", controller.INSPECT_FORMAT)

        view, labels, sources, contract = self._observed_inspect_view("postgres")
        view["RawLargeSecret"] = "UNRELATED_SECRET_SHOULD_NOT_BE_PROJECTED" * 1000
        view["Config"]["Env"].append("PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin")
        view["Config"]["Env"].append("UNEXPECTED_SECRET_TOKEN=DO_NOT_CAPTURE_VALUE")
        raw = self._serialize_projection_fixture(view)
        self.assertLess(len(raw.encode()), 8192)
        projected = controller.parse_inspect_projection(raw)
        self.assertEqual("UNEXPECTED_SECRET_TOKEN", projected["Config"]["Env"][-1])
        self.assertNotIn("DO_NOT_CAPTURE_VALUE", raw)
        self.assertNotIn("UNRELATED_SECRET_SHOULD_NOT_BE_PROJECTED", raw)
        with self.assertRaisesRegex(controller.ControllerError, "R5_SECRET_ENVIRONMENT_FORBIDDEN"):
            controller._check_r5_container_view(projected, view["Id"], "postgres", controller.POSTGRES_ID,
                                                labels, "none", contract, sources, expected_status="created")
        safe_extra, safe_labels, safe_sources, safe_contract = self._observed_inspect_view("postgres")
        safe_extra["Config"]["Env"].append("PATH=/image/default/path")
        safe_extra["Config"]["Env"].append("DOCKER_PG_LLVM_DEPS=synthetic-fixture-only")
        projected_safe_extra = controller.parse_inspect_projection(self._serialize_projection_fixture(safe_extra))
        controller._check_r5_container_view(projected_safe_extra, safe_extra["Id"], "postgres", controller.POSTGRES_ID,
                                            safe_labels, "none", safe_contract, safe_sources,
                                            expected_status="created")
        worker_with_postgres_only_name, w_labels, w_sources, w_contract = self._observed_inspect_view("worker")
        worker_with_postgres_only_name["Config"]["Env"].append("DOCKER_PG_LLVM_DEPS=synthetic-fixture-only")
        projected_worker = controller.parse_inspect_projection(
            self._serialize_projection_fixture(worker_with_postgres_only_name))
        with self.assertRaisesRegex(controller.ControllerError, "R5_ENVIRONMENT_EXTRA_NAME_FORBIDDEN"):
            controller._check_r5_container_view(projected_worker, worker_with_postgres_only_name["Id"], "worker",
                                                controller.WORKER_ID, w_labels,
                                                worker_with_postgres_only_name["HostConfig"]["NetworkMode"],
                                                w_contract, w_sources,
                                                expected_status="created")
        safe_extra["Config"]["Env"].append("EXTRA_FLAG=enabled")
        projected_unknown = controller.parse_inspect_projection(self._serialize_projection_fixture(safe_extra))
        with self.assertRaisesRegex(controller.ControllerError, "R5_ENVIRONMENT_EXTRA_NAME_FORBIDDEN"):
            controller._check_r5_container_view(projected_unknown, safe_extra["Id"], "postgres", controller.POSTGRES_ID,
                                                safe_labels, "none", safe_contract, safe_sources,
                                                expected_status="created")
        clean_view, clean_labels, clean_sources, clean_contract = self._observed_inspect_view("postgres")
        clean_projected = controller.parse_inspect_projection(self._serialize_projection_fixture(clean_view))
        controller._check_r5_container_view(clean_projected, clean_view["Id"], "postgres", controller.POSTGRES_ID,
                                            clean_labels, "none", clean_contract, clean_sources,
                                            expected_status="created")

    def test_inspect_projection_rejects_missing_duplicate_and_malformed_fields(self):
        view, _, _, _ = self._observed_inspect_view("worker")
        raw = self._serialize_projection_fixture(view)
        with self.assertRaisesRegex(controller.ControllerError, "PROJECTION_INCOMPLETE"):
            controller.parse_inspect_projection("\n".join(line for line in raw.splitlines()
                                                             if not line.startswith("Ports\t")))
        with self.assertRaisesRegex(controller.ControllerError, "PROJECTION_INVALID"):
            controller.parse_inspect_projection(raw + "\nImage\t\\\"extra\\\"")
        with self.assertRaisesRegex(controller.ControllerError, "PROJECTION_INVALID"):
            controller.parse_inspect_projection(raw + "\nMount\tbad")
        with self.assertRaisesRegex(controller.ControllerError, "PROJECTION_INVALID"):
            controller.parse_inspect_projection(raw + "\nEnvMalformed\t\\\"PATH\\\"")

    def test_inspect_projection_split_semantics_and_nullable_healthcheck_fail_closed(self):
        view, labels, sources, contract = self._observed_inspect_view("postgres")
        view["Config"]["Env"].append("POSTGRES_USER=expected=extra")
        raw = self._serialize_projection_fixture(view)
        # The exact split/index-1 behavior is modeled: malformed split emits a
        # marker and the production parser rejects the projection.
        self.assertIn('EnvMalformed\t"POSTGRES_USER"', raw)
        with self.assertRaisesRegex(controller.ControllerError, "PROJECTION_INVALID"):
            controller.parse_inspect_projection(raw)

        healthcheck_nil, nil_labels, nil_sources, nil_contract = self._observed_inspect_view("postgres")
        healthcheck_nil["Config"]["Healthcheck"] = None
        nil_projection = controller.parse_inspect_projection(self._serialize_projection_fixture(healthcheck_nil))
        self.assertIsNone(nil_projection["Config"]["Healthcheck"])
        with self.assertRaisesRegex(controller.ControllerError, "POSTGRES_R5_CONTAINER_CONTRACT_MISMATCH"):
            controller._check_r5_container_view(nil_projection, healthcheck_nil["Id"], "postgres",
                                                controller.POSTGRES_ID, nil_labels, "none", nil_contract,
                                                nil_sources, expected_status="created")

    def test_inspect_container_uses_projection_and_retains_8192_cap(self):
        runtime = controller.DockerRuntime(time.monotonic() + 300)
        view, _, _, _ = self._observed_inspect_view("postgres")
        raw = self._serialize_projection_fixture(view)
        with mock.patch.object(runtime, "_run", return_value=raw) as run:
            parsed = runtime.inspect_container(view["Id"])
        self.assertEqual(view["Id"], parsed["Id"])
        args, timeout, cap = run.call_args.args
        self.assertEqual(["inspect", "--format", controller.INSPECT_FORMAT, view["Id"]], args)
        self.assertEqual(8192, cap)
        self.assertEqual(10, timeout)

    def test_measured_postgres_socket_alias_is_resolved_and_exactly_guarded(self):
        runtime = controller.DockerRuntime(time.monotonic() + 300)
        contract = json.loads(controller.CONTRACT_PATH.read_text(encoding="utf-8"))
        diagnostic = json.loads((controller.ROOT / "docs/evidence/p02/r8-export/runtime-package/"
                                 "r13-real-export-admission-corrections/run-state-r13/"
                                 "df7cf907c107ddd47eb42bf6-tmpfs-diagnostic.json").read_text(encoding="utf-8"))
        mountinfo = "\n".join(diagnostic["selected_mountinfo"])
        with mock.patch.object(runtime, "_run", side_effect=["/run/postgresql\n", mountinfo]) as run:
            result = runtime.verify_effective_tmpfs("a" * 64, "postgres", contract)
        self.assertEqual({"status": "PASS", "targets_verified": 3, "socket_target": "/run/postgresql"}, result)
        self.assertEqual(2, run.call_count)
        self.assertEqual(["exec", "a" * 64, "readlink", "-f", "/var/run/postgresql"], run.call_args_list[0].args[0])
        self.assertEqual(["exec", "a" * 64, "cat", "/proc/self/mountinfo"], run.call_args_list[1].args[0])

        duplicate = mountinfo + "\n" + mountinfo.splitlines()[1].replace("/run/postgresql", "/var/run/postgresql")
        bad_cases = (
            ("/unexpected/socket\n", mountinfo, "POSTGRES_SOCKET_ALIAS_UNVERIFIED"),
            ("/run/postgresql\n", duplicate, "POSTGRES_SOCKET_ALIAS_MISMATCH"),
            ("/run/postgresql\n", mountinfo.replace("/run/postgresql rw,", "/run/postgresql ro,"),
             "EFFECTIVE_TMPFS_POSTGRES_MISMATCH"),
            ("/var/run/postgresql\n", mountinfo, "POSTGRES_SOCKET_ALIAS_MISMATCH"),
        )
        for resolved, fixture, expected_error in bad_cases:
            with self.subTest(expected_error=expected_error), mock.patch.object(runtime, "_run", side_effect=[resolved, fixture]):
                with self.assertRaisesRegex(controller.ControllerError, expected_error):
                    runtime.verify_effective_tmpfs("a" * 64, "postgres", contract)

    def test_loopback_probe_uses_strict_self_namespace_and_surfaces_read_errors(self):
        runtime = controller.DockerRuntime(time.monotonic() + 300)
        raw = ("NS net:[4026532769]\nIF\nlo\nV4\nIface\tDestination\tGateway\tFlags\tRefCnt\tUse\tMetric\n"
               "V6\n00000000000000000000000000000000 00 00000000000000000000000000000000 00 "
               "00000000000000000000000000000000 ffffffff 00000001 00000000 00200200 lo\n")
        with mock.patch.object(runtime, "_run", return_value=raw) as run:
            self.assertEqual("net:[4026532769]", runtime.verify_loopback_namespace("a" * 64, None))
        command = run.call_args.args[0][-1]
        self.assertIn("set -eu", command)
        self.assertIn("/proc/self/ns/net", command)
        self.assertNotIn("/proc/1/ns/net", command)
        with mock.patch.object(runtime, "_run", side_effect=controller.ControllerError("BOUNDED_DOCKER_OPERATION_FAILED")):
            with self.assertRaisesRegex(controller.ControllerError, "BOUNDED_DOCKER_OPERATION_FAILED"):
                runtime.verify_loopback_namespace("a" * 64, None)

    def test_docker_failure_receipt_uses_only_phase_duration_code_and_allowlisted_category(self):
        runtime = controller.DockerRuntime(time.monotonic() + 300)
        runtime.current_phase = "source_mounts_postgrants"
        with mock.patch.object(controller.audit, "docker", side_effect=controller.audit.AuditError(
                "Docker stdout exceeded its capture limit")):
            with self.assertRaisesRegex(controller.ControllerError, "BOUNDED_DOCKER_OPERATION_FAILED"):
                runtime._run(["inspect", "synthetic-sensitive-argument"], 10, 8192)
        self.assertEqual([], runtime.cleanup_docker_failures)
        self.assertEqual(1, len(runtime.runtime_docker_failures))
        entry = runtime.runtime_docker_failures[0]
        self.assertEqual({"phase", "elapsed_ms", "returncode", "category"}, set(entry))
        self.assertEqual("source_mounts_postgrants", entry["phase"])
        self.assertEqual("OUTPUT_LIMIT", entry["category"])
        self.assertIsNone(entry["returncode"])
        self.assertGreaterEqual(entry["elapsed_ms"], 0)
        self.assertNotIn("synthetic-sensitive-argument", json.dumps(entry))

        category_cases = (
            ("Docker operation exceeded its wall-time limit", "TIMEOUT"),
            ("Docker metadata or owned runtime operation failed", "DOCKER_CLIENT_UNAVAILABLE"),
            ("Docker stdout capture failed", "OUTPUT_CAPTURE_FAILURE"),
            ("Docker pipe handling did not stop within the cleanup bound", "PIPE_CLEANUP_FAILURE"),
            ("private stderr marker", "UNCLASSIFIED"),
        )
        for helper_message, category in category_cases:
            case_runtime = controller.DockerRuntime(time.monotonic() + 300)
            case_runtime.current_phase = "source_mounts_postgrants"
            with self.subTest(category=category), mock.patch.object(
                    controller.audit, "docker", side_effect=controller.audit.AuditError(helper_message)):
                with self.assertRaises(controller.ControllerError):
                    case_runtime._run(["inspect", "never-persist-args"], 10, 8192)
            self.assertEqual(category, case_runtime.runtime_docker_failures[0]["category"])
            self.assertNotIn("private stderr marker", json.dumps(case_runtime.runtime_docker_failures))
            self.assertNotIn("never-persist-args", json.dumps(case_runtime.runtime_docker_failures))

    def test_nonzero_docker_result_is_recorded_as_cleanup_phase_separately(self):
        runtime = controller.DockerRuntime(time.monotonic() + 300)
        runtime.cleanup_mode = True
        runtime.current_phase = "cleanup_remove_worker"
        result = subprocess.CompletedProcess(args=["unpersisted"], returncode=37,
                                             stdout=b"", stderr=b"do not persist secret")
        with mock.patch.object(controller.audit, "docker", return_value=result):
            with self.assertRaisesRegex(controller.ControllerError, "BOUNDED_DOCKER_OPERATION_FAILED"):
                runtime._run(["rm", "sensitive-id"], 10, 256)
        self.assertEqual([], runtime.runtime_docker_failures)
        self.assertEqual([{"phase": "cleanup_remove_worker", "elapsed_ms": mock.ANY,
                           "returncode": 37, "category": "NONZERO_UNCLASSIFIED"}],
                         runtime.cleanup_docker_failures)
        self.assertNotIn("sensitive-id", json.dumps(runtime.cleanup_docker_failures))
        self.assertNotIn("secret", json.dumps(runtime.cleanup_docker_failures))

    def test_actual_orchestration_and_inspect_wrapper_report_postgrant_failure_phase(self):
        contract = json.loads(controller.CONTRACT_PATH.read_text(encoding="utf-8"))
        pg_id, worker_id = "a" * 64, "b" * 64
        adapter = controller.DockerRuntime(time.monotonic() + 600)

        class Runtime:
            def __init__(self):
                self.adapter = adapter
                self.deadline = adapter.deadline
                self.output_creation_state = {}
                self.control_creation_state = {}
                self.pg_status = "created"
                self.worker_status = "created"
                self.source_mount_calls = 0
                self.saved_receipt = None

            @property
            def current_phase(self): return self.adapter.current_phase
            @current_phase.setter
            def current_phase(self, value): self.adapter.current_phase = value
            @property
            def cleanup_mode(self): return self.adapter.cleanup_mode
            @cleanup_mode.setter
            def cleanup_mode(self, value): self.adapter.cleanup_mode = value
            @property
            def runtime_docker_failures(self): return self.adapter.runtime_docker_failures
            @property
            def cleanup_docker_failures(self): return self.adapter.cleanup_docker_failures
            def verify_pinned_input(self, *unused): pass
            def verify_runtime_paths(self, *unused): pass
            def prepare_protected_output(self, *unused):
                self.output_creation_state = {"directory_created": True, "receipt_written": True}
            def create_runtime_credentials(self, *unused):
                self.control_creation_state = {"directory_created": True, "receipt_written": True,
                                               "credentials_created": 2}
                return self_root / "synthetic-bootstrap-secret"
            def create_postgres(self, *unused): return pg_id
            def create_worker(self, *unused): return worker_id
            def verify_owned_container(self, *unused): pass
            def inspect_container(self, cid):
                self.adapter.current_phase = self.current_phase
                return self.adapter.inspect_container(cid)
            def verify_container_source_mounts(self, *args):
                self.source_mount_calls += 1
                self.adapter.current_phase = self.current_phase
                return self.adapter.verify_container_source_mounts(*args)
            def start_postgres(self, *unused): self.pg_status = "running"
            def verify_loopback_namespace(self, *unused): return "net:[4026532769]"
            def verify_effective_tmpfs(self, *unused): return {"status": "PASS", "targets_verified": 3}
            def wait_postgres(self, *unused): pass
            def restore_once(self, *unused): pass
            def apply_reader_grants(self, *unused): pass
            def verify_namespace_for_cleanup(self, *unused): pass
            def remove_neverstarted_container(self, *unused):
                self.adapter.current_phase = self.current_phase
                return self.adapter.remove_neverstarted_container(worker_id)
            def remove_container(self, *unused):
                self.adapter.current_phase = self.current_phase
                return self.adapter.remove_container(pg_id)
            def cleanup_output(self, *unused, **kwargs): pass
            def cleanup_control(self, *unused): pass
            def persist_receipt(self, token, receipt): self.saved_receipt = json.loads(json.dumps(receipt))

        self_root = self.root
        runtime = Runtime()
        output = self.root / "synthetic-output" / self.token
        key_file = self.root / "synthetic-key.fixture"
        test_case = self
        docker_calls = 0

        def fake_docker(args, **kwargs):
            nonlocal docker_calls
            docker_calls += 1
            if docker_calls == 5:
                raise controller.audit.AuditError("Docker stdout exceeded its capture limit")
            if docker_calls == 9:
                return subprocess.CompletedProcess(args=["docker"], returncode=37, stdout=b"",
                                                   stderr=b"synthetic cleanup detail must not persist")
            role = "postgres" if args[-1] == pg_id else "worker"
            view, _, _, _ = test_case._observed_inspect_view(role)
            view["Id"] = args[-1]
            view["State"]["Status"] = "running" if role == "postgres" else "created"
            payload = test_case._serialize_projection_fixture(view).encode()
            return subprocess.CompletedProcess(args=["docker"], returncode=0, stdout=payload, stderr=b"")

        with mock.patch.object(controller.audit, "docker", side_effect=fake_docker), \
             mock.patch.object(controller, "_check_r5_container_view"), \
             mock.patch.object(controller, "_check_neverstarted_cleanup_view"), \
             mock.patch.object(controller, "require_owner_receipt"), \
             mock.patch.object(adapter, "remove_container", side_effect=lambda cid: "REMOVED"):
            with self.assertRaisesRegex(controller.ControllerError, "BOUNDED_DOCKER_OPERATION_FAILED"):
                controller.orchestrate(runtime, contract=contract, token=self.token,
                    contract_hash=self.contract_hash, output_dir=output, key_file=key_file,
                    approved_policy=True)

        self.assertIsNotNone(runtime.saved_receipt)
        failures = runtime.saved_receipt["docker_failures"]
        self.assertEqual([{"phase": "postgres_inspect_postgrants", "elapsed_ms": mock.ANY,
                           "returncode": None, "category": "OUTPUT_LIMIT"}], failures["runtime"])
        self.assertEqual([{"phase": "cleanup_remove_worker", "elapsed_ms": mock.ANY,
                           "returncode": 37, "category": "NONZERO_UNCLASSIFIED"}], failures["cleanup"])
        self.assertEqual("NOT_RUN", runtime.saved_receipt["projection"])
        self.assertEqual("NOT_RUN", runtime.saved_receipt["schema_guard"])
        self.assertNotIn("synthetic cleanup detail", json.dumps(failures))

    def test_orchestrator_checks_effective_tmpfs_before_restore_and_export(self):
        source = inspect.getsource(controller.orchestrate)
        self.assertLess(source.index("verify_loopback_namespace(pg_id, None)"), source.index("postgres_after_start"))
        self.assertLess(source.index("postgres_after_start"), source.index("restore_once"))
        self.assertLess(source.index("postgres_before_restore"), source.index("restore_once"))
        self.assertLess(source.index("start_worker"), source.index("worker_after_start"))
        self.assertLess(source.index("worker_after_start"), source.index("wait_worker_canary"))
        self.assertLess(source.index("postgres_before_export"), source.index("authorize_export"))
        self.assertLess(source.index("worker_before_export"), source.index("authorize_export"))

    def test_observed_created_inspect_uses_exact_bind_mounts_and_separate_host_tmpfs(self):
        for role in ("postgres", "worker"):
            with self.subTest(role=role):
                view, labels, sources, contract = self._observed_inspect_view(role)
                mode = view["HostConfig"]["NetworkMode"]
                image = controller.POSTGRES_ID if role == "postgres" else controller.WORKER_ID
                controller._check_r5_container_view(view, view["Id"], role, image, labels, mode,
                                                    contract, sources, expected_status="created")
                self.assertNotIn("/tmp", {item["Destination"] for item in view["Mounts"]})
                self.assertIn("/tmp", view["HostConfig"]["Tmpfs"])
                changed = json.loads(json.dumps(view))
                changed["HostConfig"]["Tmpfs"]["/tmp"] = "rw"
                with self.assertRaisesRegex(controller.ControllerError, "MOUNT_ALLOWLIST|R5_CONTAINER_CONTRACT_MISMATCH"):
                    controller._check_r5_container_view(changed, changed["Id"], role, image, labels, mode,
                                                        contract, sources, expected_status="created")

    def test_measured_compose_labels_are_exactly_allowed_in_worker_guards(self):
        view, labels, _, _ = self._observed_inspect_view("worker")
        runtime = controller.DockerRuntime(time.monotonic() + 10)
        with mock.patch.object(runtime, "inspect_container", return_value=view):
            runtime.verify_owned_container(view["Id"], "worker", labels, view["HostConfig"]["NetworkMode"])
        for key, value in (("com.docker.compose.service", "other"),
                           ("org.openai.codex.p02.export.token", "wrong")):
            tampered = json.loads(json.dumps(view))
            tampered["Config"]["Labels"][key] = value
            with self.subTest(key=key), mock.patch.object(runtime, "inspect_container", return_value=tampered):
                with self.assertRaisesRegex(controller.ControllerError, "OWNED_CONTAINER_IDENTITY_MISMATCH"):
                    runtime.verify_owned_container(view["Id"], "worker", labels,
                                                   view["HostConfig"]["NetworkMode"])
        tampered = json.loads(json.dumps(view))
        tampered["Config"]["Labels"]["com.docker.compose.container-number"] = "1"
        with self.assertRaisesRegex(controller.ControllerError, "WORKER_R5_CONTAINER_CONTRACT_MISMATCH"):
            controller._check_r5_container_view(tampered, tampered["Id"], "worker", controller.WORKER_ID,
                                                labels, view["HostConfig"]["NetworkMode"],
                                                json.loads(controller.CONTRACT_PATH.read_text()), {})

    def test_neverstarted_cleanup_requires_exact_identity_state_network_and_no_ports(self):
        view, labels, _, _ = self._observed_inspect_view("worker")
        mode = view["HostConfig"]["NetworkMode"]
        controller._check_neverstarted_cleanup_view(view, view["Id"], "worker", controller.WORKER_ID, labels, mode)
        mutations = [
            ("Id", "f" * 64),
            ("Image", "sha256:" + "0" * 64),
        ]
        for key, value in mutations:
            bad = json.loads(json.dumps(view)); bad[key] = value
            with self.subTest(key=key), self.assertRaises(controller.ControllerError):
                controller._check_neverstarted_cleanup_view(bad, view["Id"], "worker",
                                                            controller.WORKER_ID, labels, mode)
        for key, value in (("Running", True), ("Pid", 4), ("StartedAt", "2026-11-05T00:00:00Z")):
            bad = json.loads(json.dumps(view)); bad["State"][key] = value
            with self.subTest(state=key), self.assertRaises(controller.ControllerError):
                controller._check_neverstarted_cleanup_view(bad, view["Id"], "worker",
                                                            controller.WORKER_ID, labels, mode)
        bad = json.loads(json.dumps(view)); bad["HostConfig"]["NetworkMode"] = "bridge"
        with self.assertRaises(controller.ControllerError):
            controller._check_neverstarted_cleanup_view(bad, view["Id"], "worker", controller.WORKER_ID, labels, mode)
        bad = json.loads(json.dumps(view)); bad["HostConfig"]["PortBindings"] = {"5432/tcp": [{"HostPort": "5432"}]}
        with self.assertRaises(controller.ControllerError):
            controller._check_neverstarted_cleanup_view(bad, view["Id"], "worker", controller.WORKER_ID, labels, mode)

    def test_neverstarted_removal_uses_plain_rm_and_confirms_exact_id_absent(self):
        runtime = controller.DockerRuntime(time.monotonic() + 10)
        calls = []
        def fake_run(args, *unused):
            calls.append(args)
            return "" if args[0] == "ps" else ""
        with mock.patch.object(runtime, "_run", side_effect=fake_run):
            self.assertEqual(runtime.remove_neverstarted_container("a" * 64), "REMOVED")
        self.assertEqual(calls[0], ["rm", "a" * 64])
        self.assertNotIn("--force", calls[0])
        self.assertEqual(calls[1][-2:], ["--filter", f"id={'a' * 64}"])

    def test_primary_and_cleanup_errors_remain_separate_in_persisted_receipt(self):
        receipt = {"status": "RUNNING", "cleanup": {"worker": "NOT_REMOVED_NAMESPACE_UNVERIFIED"},
                   "runtime_error": None, "cleanup_error": None}
        controller._set_failure_fields(receipt, "POSTGRES_MOUNT_ALLOWLIST_MISMATCH", ["worker"])
        self.assertEqual(receipt["runtime_error"], "POSTGRES_MOUNT_ALLOWLIST_MISMATCH")
        self.assertEqual(receipt["cleanup_error"], "CLEANUP_OR_RECEIPT_FAILED")
        self.assertEqual(receipt["failure_code"], "POSTGRES_MOUNT_ALLOWLIST_MISMATCH")
        with mock.patch.object(controller, "R23_EVIDENCE", self.root / "r23-evidence"):
            controller.DockerRuntime(time.monotonic() + 10).persist_receipt(self.token, receipt)
            saved = json.loads((self.root / "r23-evidence/run-state-r23" / f"{self.token}-receipt.json").read_text())
        self.assertEqual(saved["runtime_error"], "POSTGRES_MOUNT_ALLOWLIST_MISMATCH")
        self.assertEqual(saved["cleanup_error"], "CLEANUP_OR_RECEIPT_FAILED")

    def test_successful_cleanup_clears_stale_cleanup_error(self):
        receipt = {"status": "FAILED", "runtime_error": "R5_ENVIRONMENT_EXTRA_NAME_FORBIDDEN",
                   "cleanup_error": "CLEANUP_OR_RECEIPT_FAILED"}
        controller._set_failure_fields(receipt, "R5_ENVIRONMENT_EXTRA_NAME_FORBIDDEN", [])
        self.assertEqual(receipt["runtime_error"], "R5_ENVIRONMENT_EXTRA_NAME_FORBIDDEN")
        self.assertIsNone(receipt["cleanup_error"])

    def test_worker_failure_diagnostic_is_closed_validated_and_persisted(self):
        self.assertEqual(worker.WORKER_FAILURE_CODES, controller.WORKER_FAILURE_CODES)
        self.assertEqual(worker.WORKER_FAILURE_STAGES, controller.WORKER_FAILURE_STAGES)
        self.assertEqual(worker.DIAGNOSTIC_SUBSTAGES, controller.WORKER_FAILURE_SUBSTAGES)
        self.assertEqual(worker.DIAGNOSTIC_EXCEPTION_CLASSES, controller.WORKER_FAILURE_EXCEPTION_CLASSES)
        self.assertEqual(worker.EXPORT_RULE_IDS, controller.WORKER_FAILURE_RULE_IDS)
        output = self.root / "worker-output"
        output.mkdir()
        source_counts = {name: 0 for name in worker.EXPECTED_SEGMENT_ROWS}
        source_counts["apartment_sale"] = 10
        failure = {"diagnostic_version": 2, "stage": "build_payload", "substage": "EXPORT_BUILD",
                   "code": "EXPORT_VALIDATION_FAILED", "rule_id": "ROW_SCHEMA_MISMATCH",
                   "exception_class": "EXPORT_RULE_ERROR", "sqlstate_class": "23",
                   "source_rows": 10, "source_bytes": 1234, "source_counts_by_segment": source_counts,
                   "candidate_pairs": 12}
        path = output / "worker-failure.json"
        path.write_bytes(json.dumps(failure, sort_keys=True, separators=(",", ":")).encode("ascii"))
        runtime = controller.DockerRuntime(time.monotonic() + 10)
        captured = runtime.read_worker_failure(output)
        self.assertEqual({"status": "CAPTURED", **failure}, captured)
        with mock.patch.object(controller, "R23_EVIDENCE", self.root / "r23-evidence"):
            runtime.persist_worker_failure(self.token, captured)
            evidence = self.root / "r23-evidence/run-state-r23" / f"{self.token}-worker-diagnostic.json"
            saved = json.loads(evidence.read_text(encoding="ascii"))
        self.assertEqual({"record_version": 1, "status": "CAPTURED", **failure}, saved)
        self.assertNotIn("message", json.dumps(saved))

        invalid_records = (
            {**failure, "rule_id": "row id=987654 secret"},
            {**failure, "source_bytes": controller.MAX_WORKER_FAILURE_SOURCE_BYTES + 1},
            {**failure, "source_rows": controller.MAX_WORKER_FAILURE_SOURCE_ROWS + 1},
            {**failure, "source_counts_by_segment": {**source_counts, "apartment_sale": 9}},
            {**failure, "raw_message": "listing id 987654"},
            {**failure, "rule_id": "CANDIDATE_PAIR_LIMIT_EXCEEDED",
             "candidate_pairs": controller.MAX_WORKER_FAILURE_CANDIDATE_PAIRS},
            {**failure, "rule_id": "CANDIDATE_PAIR_LIMIT_EXCEEDED",
             "candidate_pairs": controller.MAX_WORKER_FAILURE_CANDIDATE_PAIRS + 2},
            {**failure, "candidate_pairs": controller.MAX_WORKER_FAILURE_CANDIDATE_PAIRS + 1},
        )
        for malformed in invalid_records:
            path.write_bytes(json.dumps(malformed, sort_keys=True, separators=(",", ":")).encode("ascii"))
            self.assertEqual({"status": "INVALID"}, runtime.read_worker_failure(output))
        path.write_bytes(b" " * (controller.MAX_WORKER_FAILURE_SIDECAR_BYTES + 1))
        self.assertEqual({"status": "INVALID"}, runtime.read_worker_failure(output))
        path.unlink()
        self.assertEqual({"status": "MISSING"}, runtime.read_worker_failure(output))

    def test_every_rule_id_with_maximum_valid_metrics_roundtrips_read_and_persist(self):
        output = self.root / "max-worker-output"
        output.mkdir()
        runtime = controller.DockerRuntime(time.monotonic() + 10)
        max_counts = dict(zip(sorted(worker.EXPECTED_SEGMENT_ROWS), (12450, 12450, 12450,
                                                                     12450, 12450, 12449)))
        self.assertEqual(sum(max_counts.values()), controller.MAX_WORKER_FAILURE_SOURCE_ROWS)
        rule_ids = sorted(worker.EXPORT_RULE_IDS_BY_MESSAGE.values())
        maximum_sidecar_bytes = 0
        maximum_persisted_bytes = 0
        for index, rule_id in enumerate(rule_ids):
            token = f"{index + 1:024x}"
            diagnostic = {
                "diagnostic_version": 2,
                "stage": "build_payload",
                "substage": ("EXPORT_BUILD" if rule_id == "CANDIDATE_PAIR_LIMIT_EXCEEDED"
                             else "CLOSED_VALIDATION"),
                "code": "EXPORT_VALIDATION_FAILED",
                "rule_id": rule_id,
                "exception_class": "EXPORT_RULE_ERROR",
                "sqlstate_class": "ZZ",
                "source_rows": controller.MAX_WORKER_FAILURE_SOURCE_ROWS,
                "source_bytes": controller.MAX_WORKER_FAILURE_SOURCE_BYTES,
                "source_counts_by_segment": max_counts,
                "candidate_pairs": (controller.MAX_WORKER_FAILURE_CANDIDATE_PAIRS + 1
                                    if rule_id == "CANDIDATE_PAIR_LIMIT_EXCEEDED"
                                    else controller.MAX_WORKER_FAILURE_CANDIDATE_PAIRS),
            }
            path = output / "worker-failure.json"
            raw_sidecar = json.dumps(diagnostic, sort_keys=True, separators=(",", ":")).encode("ascii")
            self.assertLessEqual(len(raw_sidecar), worker.MAX_FAILURE_DIAGNOSTIC_BYTES)
            maximum_sidecar_bytes = max(maximum_sidecar_bytes, len(raw_sidecar))
            path.write_bytes(raw_sidecar)
            captured = runtime.read_worker_failure(output)
            self.assertEqual(captured, {"status": "CAPTURED", **diagnostic})
            with mock.patch.object(controller, "R23_EVIDENCE", self.root / "r23-evidence"):
                runtime.persist_worker_failure(token, captured)
            persisted_path = (self.root / "r23-evidence/run-state-r23" /
                             f"{token}-worker-diagnostic.json")
            persisted = persisted_path.read_bytes()
            maximum_persisted_bytes = max(maximum_persisted_bytes, len(persisted))
            self.assertEqual(len(persisted), len(raw_sidecar) +
                             controller.WORKER_FAILURE_PERSISTED_ENVELOPE_OVERHEAD_BYTES)
            self.assertLessEqual(len(persisted), controller.MAX_WORKER_FAILURE_EVIDENCE_BYTES)

        # Reproduce the reviewer-provided valid 475-byte shape exactly.
        token = "f" * 24
        exact_counts = dict(worker.EXPECTED_SEGMENT_ROWS)
        diagnostic = {
            "diagnostic_version": 2,
            "stage": "build_payload",
            "substage": "CLOSED_VALIDATION",
            "code": "EXPORT_VALIDATION_FAILED",
            "rule_id": "OPTIONAL_FEATURE_COUNTER_SCHEMA_MISMATCH",
            "exception_class": "EXPORT_RULE_ERROR",
            "sqlstate_class": None,
            "source_rows": sum(exact_counts.values()),
            "source_bytes": 256 * 1024 * 1024,
            "source_counts_by_segment": exact_counts,
            "candidate_pairs": 250000,
        }
        path = output / "worker-failure.json"
        raw_sidecar = json.dumps(diagnostic, sort_keys=True, separators=(",", ":")).encode("ascii")
        self.assertEqual(len(raw_sidecar), 475)
        path.write_bytes(raw_sidecar)
        captured = runtime.read_worker_failure(output)
        with mock.patch.object(controller, "R23_EVIDENCE", self.root / "r23-evidence"):
            runtime.persist_worker_failure(token, captured)
        persisted = (self.root / "r23-evidence/run-state-r23" /
                     f"{token}-worker-diagnostic.json").read_bytes()
        self.assertEqual(len(persisted), 514)
        maximum_sidecar_bytes = max(maximum_sidecar_bytes, len(raw_sidecar))
        maximum_persisted_bytes = max(maximum_persisted_bytes, len(persisted))
        self.assertLessEqual(len(persisted), controller.MAX_WORKER_FAILURE_EVIDENCE_BYTES)
        self.assertEqual(maximum_sidecar_bytes, 480)
        self.assertEqual(maximum_persisted_bytes, 519)
        self.assertLessEqual(maximum_sidecar_bytes, worker.MAX_FAILURE_DIAGNOSTIC_BYTES)
        self.assertLessEqual(maximum_persisted_bytes, controller.MAX_WORKER_FAILURE_EVIDENCE_BYTES)
        self.assertEqual(controller.MAX_WORKER_FAILURE_EVIDENCE_BYTES,
                         worker.MAX_FAILURE_DIAGNOSTIC_BYTES +
                         controller.WORKER_FAILURE_PERSISTED_ENVELOPE_OVERHEAD_BYTES)

    @unittest.skipUnless(os.name == "nt" and shutil.which("powershell.exe"),
                         "requires Windows PowerShell for real ACL lifecycle")
    def test_real_temporary_directory_and_file_acl_lifecycle(self):
        target = self.root / "acl-target"
        target.mkdir()
        file_path = target / "fixture.txt"
        file_path.write_text("synthetic fixture", encoding="utf-8")
        parent_env = os.environ.copy()
        self.runtime._run_acl(target, set_acl=True, directory=True)
        self.runtime._run_acl(target, set_acl=False, directory=True)
        self.runtime._run_acl(file_path, set_acl=True, directory=False)
        self.runtime._run_acl(file_path, set_acl=False, directory=False)
        self.assertEqual(os.environ, parent_env)

    def test_acl_addition_is_terminating_and_prevalidated_before_write(self):
        source = inspect.getsource(controller.DockerRuntime._run_acl)
        self.assertIn("$ErrorActionPreference = 'Stop'", source)
        self.assertIn("[Security.Principal.SecurityIdentifier]::new('S-1-5-18')", source)
        self.assertIn("FileSystemAccessRule]::new($currentSid", source)
        self.assertIn("FileSystemAccessRule]::new($systemSid", source)
        self.assertLess(source.index("$null = Assert-ExactAcl $acl"), source.index("Set-Acl -LiteralPath"))
        self.assertIn("-ErrorAction Stop", source)

    @unittest.skipUnless(os.name == "nt" and shutil.which("powershell.exe"),
                         "requires Windows PowerShell for ACL mutation lifecycle")
    def test_output_prepare_records_each_successful_stage(self):
        output = self.runtime.output_root / self.token
        key = self.root / "synthetic-key.fixture"
        key.write_bytes(b"synthetic-only-test-material")
        self.runtime._run_acl(key, set_acl=True, directory=False)
        self.runtime.prepare_protected_output(output, key, self.token, self.contract_hash)
        self.assertEqual(self.runtime.output_creation_state, {
            "directory_created": True, "receipt_written": True,
            "directory_acl_verified": True, "receipt_acl_verified": True,
            "key_acl_verified": True, "owner_receipt_verified": True,
        })
        self.assertTrue((output / ".ownership.json").is_file())

    def test_output_root_matches_exact_contract_and_prepare_default(self):
        contract = json.loads(controller.CONTRACT_PATH.read_text(encoding="utf-8"))
        token = "e" * 24
        contract_template = contract["output_and_key"]["path"].split("<run-token>", 1)[0].rstrip("/")
        self.assertEqual(controller.OUTPUT_ROOT_REL.as_posix(), contract_template)
        self.assertEqual(controller.runtime_output_root(), controller.ROOT / "runtime/exports/p02-r8")
        self.assertEqual(controller.runtime_output_path(token), controller.runtime_output_root() / token)
        prepare_source = inspect.getsource(controller.DockerRuntime.prepare_protected_output)
        self.assertIn("runtime_output_root()", prepare_source)

    def test_output_prepare_refuses_existing_token_directory(self):
        output = self.runtime.output_root / self.token
        output.mkdir()
        marker = output / "preexisting.fixture"
        marker.write_bytes(b"must remain untouched")
        with self.assertRaisesRegex(controller.ControllerError, "OUTPUT_PATH_NOT_EXCLUSIVE"):
            self.runtime.prepare_protected_output(output, self.root / "no-key", self.token, self.contract_hash)
        self.assertEqual(marker.read_bytes(), b"must remain untouched")

    def test_missing_receipt_partial_output_is_never_cleaned(self):
        output = self.runtime.output_root / self.token
        # Inject a failure after the exclusive mkdir and before receipt creation.
        original_open = os.open

        def fail_before_receipt(path, *args, **kwargs):
            if Path(path) == output / ".ownership.json":
                raise OSError("SYNTHETIC_FAILURE_BEFORE_RECEIPT")
            return original_open(path, *args, **kwargs)

        with mock.patch.object(controller.os, "open", side_effect=fail_before_receipt):
            with self.assertRaisesRegex(OSError, "SYNTHETIC_FAILURE_BEFORE_RECEIPT"):
                self.runtime.prepare_protected_output(output, self.root / "no-key", self.token, self.contract_hash)
        self.assertTrue(self.runtime.output_creation_state["directory_created"])
        self.assertFalse(self.runtime.output_creation_state["receipt_written"])
        with self.assertRaisesRegex(controller.ControllerError, "OUTPUT_OWNERSHIP_RECEIPT_INVALID"):
            self.runtime.cleanup_output(output, self.token, self.contract_hash, remove_export=True)
        self.assertTrue(output.is_dir())

    def test_failures_after_receipt_directory_acl_receipt_acl_and_key_check(self):
        stages = [
            (1, "receipt_written", True, "directory_acl_verified", False),
            (2, "directory_acl_verified", True, "receipt_acl_verified", False),
            (3, "receipt_acl_verified", True, "key_acl_verified", False),
        ]
        for call_number, passed_name, passed_value, pending_name, pending_value in stages:
            with self.subTest(call_number=call_number):
                token = "d" * 23 + str(call_number)
                output = self.runtime.output_root / token
                key = self.root / f"synthetic-key-{call_number}.fixture"
                key.write_bytes(b"synthetic-only-test-material")
                counter = {"calls": 0}

                def fail_selected_acl(*args, **kwargs):
                    counter["calls"] += 1
                    if counter["calls"] == call_number:
                        raise OSError("SYNTHETIC_ACL_STAGE_FAILURE")

                with mock.patch.object(self.runtime, "_run_acl", side_effect=fail_selected_acl):
                    with self.assertRaisesRegex(OSError, "SYNTHETIC_ACL_STAGE_FAILURE"):
                        self.runtime.prepare_protected_output(output, key, token, self.contract_hash)
                self.assertTrue(self.runtime.output_creation_state["directory_created"])
                self.assertEqual(self.runtime.output_creation_state[passed_name], passed_value)
                self.assertEqual(self.runtime.output_creation_state[pending_name], pending_value)
                self.assertTrue(output.is_dir())

    def test_control_failures_after_mkdir_receipt_acls_and_credential_acl(self):
        for call_number in (1, 2, 3):
            with self.subTest(call_number=call_number):
                token = "c" * 23 + str(call_number)
                output = self.root / f"control-output-{call_number}"
                output.mkdir()
                counter = {"calls": 0}

                def fail_selected_acl(*args, **kwargs):
                    counter["calls"] += 1
                    if counter["calls"] == call_number:
                        raise OSError("SYNTHETIC_CONTROL_ACL_FAILURE")

                with mock.patch.object(self.runtime, "_run_acl", side_effect=fail_selected_acl):
                    with self.assertRaisesRegex(OSError, "SYNTHETIC_CONTROL_ACL_FAILURE"):
                        self.runtime.create_runtime_credentials(output, token, self.contract_hash)
                state = self.runtime.control_creation_state
                self.assertTrue(state["directory_created"])
                self.assertTrue(state["receipt_written"])
                self.assertEqual(state["credentials_created"], 1 if call_number == 3 else 0)

    @unittest.skipUnless(os.name == "nt", "reparse point fixture uses Windows symlinks")
    def test_cleanup_refuses_reparse_content_and_leaves_it_untouched(self):
        output = self.runtime.output_root / self.token
        output.mkdir()
        receipt = {"token": self.token, "contract_sha256": self.contract_hash, "version": 1}
        (output / ".ownership.json").write_text(json.dumps(receipt), encoding="utf-8")
        target = self.root / "target.fixture"
        target.write_text("keep", encoding="utf-8")
        link = output / "link.fixture"
        try:
            link.symlink_to(target)
        except OSError:
            self.skipTest("Windows symlink creation privilege unavailable")
        with self.assertRaisesRegex(controller.ControllerError, "OWNED_OUTPUT_CONTAINS_UNEXPECTED_FILES"):
            self.runtime.cleanup_output(output, self.token, self.contract_hash, remove_export=True)
        self.assertTrue(link.is_symlink())
        self.assertTrue(target.exists())

    def test_control_creation_partial_state_and_missing_receipt_refusal(self):
        output = self.root / "output-placeholder"
        output.mkdir()
        control = output.parent / f".control-{self.token}"
        original_reject = controller.reject_reparse_path

        def fail_after_control_mkdir(path):
            if Path(path) == control and control.exists():
                raise controller.ControllerError("SYNTHETIC_CONTROL_FAILURE_AFTER_MKDIR")
            return original_reject(path)

        with mock.patch.object(controller, "reject_reparse_path", side_effect=fail_after_control_mkdir):
            with self.assertRaisesRegex(controller.ControllerError, "SYNTHETIC_CONTROL_FAILURE_AFTER_MKDIR"):
                self.runtime.create_runtime_credentials(output, self.token, self.contract_hash)
        self.assertTrue(self.runtime.control_creation_state["directory_created"])
        self.assertFalse(self.runtime.control_creation_state["receipt_written"])
        with self.assertRaisesRegex(controller.ControllerError, "OUTPUT_OWNERSHIP_RECEIPT_INVALID"):
            self.runtime.cleanup_control(output, self.token, self.contract_hash)
        self.assertTrue(control.is_dir())

    def test_cleanup_refuses_substituted_receipt_and_unexpected_file(self):
        output = self.runtime.output_root / self.token
        output.mkdir()
        receipt = {"token": self.token, "contract_sha256": self.contract_hash, "version": 1}
        (output / ".ownership.json").write_text(json.dumps(receipt), encoding="utf-8")
        (output / "unexpected.bin").write_bytes(b"keep")
        with self.assertRaisesRegex(controller.ControllerError, "OUTPUT_OWNERSHIP_RECEIPT_MISMATCH"):
            self.runtime.cleanup_output(output, "c" * 24, self.contract_hash, remove_export=True)
        with self.assertRaisesRegex(controller.ControllerError, "OWNED_OUTPUT_CONTAINS_UNEXPECTED_FILES"):
            self.runtime.cleanup_output(output, self.token, self.contract_hash, remove_export=True)
        self.assertTrue((output / "unexpected.bin").exists())

    def test_main_preflight_state_is_confined_to_fresh_package_fixture(self):
        package = self.root / "package-fixture"
        package.mkdir()
        shutil.copy2(controller.CONTRACT_PATH, package / "topology-contract.json")
        package_before = sorted(p.relative_to(package).as_posix() for p in package.rglob("*"))
        stderr = __import__("io").StringIO()
        with mock.patch.object(controller, "PACKAGE", package), \
             mock.patch.object(controller, "CONTRACT_PATH", package / "topology-contract.json"), \
             contextlib.redirect_stderr(stderr):
            code = controller.main(["--run", "--owner-policy-approved"])
        self.assertEqual(code, 3)
        self.assertIn("OWNER_POLICY_FRESH_GRANT_AND_KEY_PATH_REQUIRED", stderr.getvalue())
        package_after = sorted(p.relative_to(package).as_posix() for p in package.rglob("*"))
        self.assertEqual(package_after, package_before)
        self.assertFalse((package / "run-state-r8").exists())




    def test_wait_postgres_requires_strict_integer_and_uses_bounded_tcp_probe(self):
        runtime = controller.DockerRuntime(time.monotonic() + 300)
        observed = []
        def fake_run(args, seconds, cap):
            observed.append((args, seconds, cap))
            self.assertIn("pg_isready -q -h 127.0.0.1 -p 5432", args[-1])
            self.assertNotIn("/var/run/postgresql", args[-1])
            self.assertIn("[ $i -lt 7 ]", args[-1])
            return ""
        with mock.patch.object(runtime, "_run", side_effect=fake_run):
            runtime.wait_postgres("c" * 64, 7)
            for invalid in (0, -1, 121, True, False, 1.5, "7", None):
                with self.subTest(invalid=invalid), self.assertRaisesRegex(
                        controller.ControllerError, "POSTGRES_READINESS_TIMEOUT_INVALID"):
                    runtime.wait_postgres("c" * 64, invalid)
        self.assertEqual(len(observed), 1)
        self.assertEqual(observed[0][1:], (7, 256))

    def test_loopback_namespace_fails_closed_on_readlink_error_or_empty_value(self):
        runtime = controller.DockerRuntime(time.monotonic() + 60)
        malformed = (
            "NS \\nIF\\nlo\\nV4\\nIface\\tDestination\\tGateway\\tFlags\\tRefCnt\\tUse\\tMetric\\n"
            "lo\\t0000007F\\t00000000\\t0001\\t0\\t0\\t0\\nV6\\n"
        )
        for raw in ("NS IF\\n", malformed):
            with self.subTest(raw=raw), mock.patch.object(runtime, "_run", return_value=raw):
                with self.assertRaisesRegex(controller.ControllerError,
                                             "LOOPBACK_NAMESPACE_(PROBE_INVALID|ID_INVALID)"):
                    runtime.verify_loopback_namespace("a" * 64, None)

    def test_readiness_failure_runs_exact_cleanup_guards_for_running_pg_and_created_worker(self):
        contract = json.loads(controller.CONTRACT_PATH.read_text(encoding="utf-8"))
        pg_id, worker_id = "a" * 64, "b" * 64
        pg_template = self._observed_inspect_view("postgres")[0]
        worker_template = self._observed_inspect_view("worker")[0]
        class Runtime:
            deadline = time.monotonic() + 600
            cleanup_mode = False
            output_creation_state = {}
            control_creation_state = {}
            def __init__(self, fail_namespace=False, worker_export_fail=False, persist_evidence=False,
                         fail_diagnostic_persist=False, fail_receipt_persist=False):
                self.fail_namespace = fail_namespace
                self.worker_export_fail = worker_export_fail
                self.persist_evidence = persist_evidence
                self.fail_diagnostic_persist = fail_diagnostic_persist
                self.fail_receipt_persist = fail_receipt_persist
                self.pg_template = pg_template
                self.worker_template = worker_template
                self.calls = []
                self.output_creation_state = {}
                self.control_creation_state = {}
                self.labels = None
                self.output_dir = None
                self.key_file = None
                self.pg_view = None
                self.worker_view = None
                self.receipt = None
            def _sources(self, contract, output_dir, key_file):
                return {
                    "postgres": {
                        "/input/source.dump": controller.ROOT / contract["input"]["path"],
                        "/runner/pg_hba.conf": controller.PACKAGE / "pg_hba.conf",
                        "/runner/create_reader.sql": controller.PACKAGE / "create_reader.sql",
                        "/docker-entrypoint-initdb.d/10-create-reader.sh": controller.PACKAGE / "10-create-reader.sh",
                        "/run/secrets/bootstrap-db-password": output_dir.parent / f".control-{self.token}/bootstrap-db-password",
                        "/run/secrets/reader-db-password": output_dir / "reader-db-password",
                    },
                    "worker": {
                        "/runner/p02_r8_research_export_r6.py": controller.ROOT / "scripts/p02_r8_research_export_r6.py",
                        "/runner/p02_r8_export_worker_r8.py": controller.ROOT / "scripts/p02_r8_export_worker_r8.py",
                        "/runner/r8_schema_guard_select.sql": controller.PACKAGE / "r8_schema_guard_select.sql",
                        "/runner/r8_candidate_projection_select.sql": controller.PACKAGE / "r8_candidate_projection_select.sql",
                        "/runner/pg_hba.conf": controller.PACKAGE / "pg_hba.conf",
                        "/runner/create_reader.sql": controller.PACKAGE / "create_reader.sql",
                        "/run/secrets/reader-db-password": output_dir / "reader-db-password",
                        "/run/secrets/r8-hmac-key": key_file, "/output": output_dir,
                    },
                }
            def bind_view(self, view, cid, role, labels, contract, sources):
                view["Id"] = cid
                view["Image"] = controller.POSTGRES_ID if role == "postgres" else controller.WORKER_ID
                view["Config"]["Labels"] = dict(labels)
                if role == "worker": view["Config"]["Labels"].update(controller.COMPOSE_WORKER_LABELS)
                view["Config"]["Env"] = (["POSTGRES_USER=p02_bootstrap","POSTGRES_DB=p02_export",
                    "POSTGRES_PASSWORD_FILE=/run/secrets/bootstrap-db-password"] if role=="postgres" else
                    [f"P02_R8_CONTRACT_SHA256={labels['org.openai.codex.p02.export.contract']}",
                     f"P02_R8_INPUT_SHA256={labels['org.openai.codex.p02.export.input']}"])
                view["HostConfig"]["NetworkMode"] = "none" if role == "postgres" else f"container:{pg_id}"
                for mount in view["Mounts"]:
                    mount["Source"] = str(sources[mount["Destination"]])
                return view
            def verify_pinned_input(self, unused): pass
            def verify_runtime_paths(self, *unused): pass
            def prepare_protected_output(self, output_dir, *unused):
                output_dir.mkdir(parents=True, exist_ok=True)
                (output_dir/".ownership.json").write_text("synthetic receipt", encoding="ascii")
                self.output_creation_state = {"directory_created": True, "receipt_written": True}
            def create_runtime_credentials(self, output_dir, token, contract_hash):
                self.output_dir=output_dir; self.token=token
                output_dir.mkdir(parents=True,exist_ok=True)
                (output_dir/"reader-db-password").write_bytes(b"synthetic only")
                control=output_dir.parent/f".control-{token}"
                control.mkdir(parents=True,exist_ok=True)
                secret=control/"bootstrap-db-password"; secret.write_bytes(b"synthetic only")
                (control/".ownership.json").write_text("synthetic receipt", encoding="ascii")
                self.control_creation_state = {"directory_created": True, "receipt_written": True,
                                               "credentials_created": 2}
                return secret
            def create_postgres(self, contract, labels, output_dir, secret):
                self.labels=dict(labels)
                src=self._sources(contract,output_dir,self.key_file)["postgres"]
                self.pg_view=json.loads(json.dumps(self.pg_template))
                self.bind_view(self.pg_view,pg_id,"postgres",labels,contract,src)
                return pg_id
            def verify_owned_container(self,*unused): self.calls.append(("owned_verify",))
            def create_worker(self,contract,labels,pg,output_dir,key_file):
                self.calls.append(("create_worker",))
                self.output_dir=output_dir; self.key_file=key_file
                src=self._sources(contract,output_dir,key_file)["worker"]
                self.worker_view=json.loads(json.dumps(self.worker_template))
                try:
                    self.bind_view(self.worker_view,worker_id,"worker",labels,contract,src)
                except Exception as exc:
                    self.calls.append(("create_worker_error",type(exc).__name__,str(exc)))
                    raise
                return worker_id
            def inspect_container(self,cid):
                view=self.pg_view if cid==pg_id else self.worker_view
                copied=json.loads(json.dumps(view))
                self.calls.append(("inspect",cid,(copied.get("State") or {}).get("Status")))
                return copied
            def verify_container_source_mounts(self,*unused): pass
            def start_postgres(self,cid):
                self.calls.append(("start_postgres",cid))
                self.pg_view["State"]["Status"]="running"
            def verify_effective_tmpfs(self,*unused):
                self.calls.append(("effective_tmpfs", unused[0], unused[1]))
                return {"status":"PASS","targets_verified":3}
            def verify_loopback_namespace(self,cid,expected):
                self.calls.append(("namespace",cid,expected))
                if self.fail_namespace:
                    raise controller.ControllerError("LOOPBACK_NAMESPACE_ID_INVALID")
                if expected not in (None,"net:[4026533001]"):
                    raise controller.ControllerError("SHARED_NETWORK_NAMESPACE_IDENTITY_MISMATCH")
                return "net:[4026533001]"
            def wait_postgres(self,cid,seconds):
                self.calls.append(("readiness_timeout",cid,seconds))
                if not self.worker_export_fail:
                    raise controller.ControllerError("BOUNDED_DOCKER_OPERATION_FAILED")
            def restore_once(self,*unused): self.calls.append(("restore_once",))
            def apply_reader_grants(self,*unused): self.calls.append(("reader_grants",))
            def start_worker(self,cid):
                self.calls.append(("start_worker",cid))
                self.worker_view["State"]["Status"]="running"
            def wait_worker_canary(self,*unused):
                self.calls.append(("worker_canary",))
                return {"status":"CANARY_PASS", "server_version_num":170011,
                        "network_namespace":"net:[4026533001]"}
            def verify_worker_file_access(self,*unused): self.calls.append(("worker_access",))
            def authorize_export(self,*unused): self.calls.append(("authorize_export",))
            def wait_worker(self,cid,seconds):
                self.calls.append(("worker_export_wait",cid,seconds))
                if not self.worker_export_fail: raise AssertionError("unexpected worker wait")
                counts=dict(contract["input"]["expected_segment_rows"])
                diagnostic={"diagnostic_version":2, "stage":"build_payload", "substage":"EXPORT_BUILD",
                            "code":"EXPORT_VALIDATION_FAILED", "rule_id":"CANDIDATE_PAIR_LIMIT_EXCEEDED",
                            "exception_class":"EXPORT_RULE_ERROR", "sqlstate_class":None,
                            "source_rows":contract["input"]["expected_total_rows"], "source_bytes":123456,
                            "source_counts_by_segment":counts,
                            "candidate_pairs":controller.MAX_WORKER_FAILURE_CANDIDATE_PAIRS + 1}
                (self.output_dir/"worker-failure.json").write_bytes(
                    json.dumps(diagnostic,sort_keys=True,separators=(",",":")).encode("ascii"))
                return 2
            def read_worker_failure(self,output_dir):
                self.calls.append(("read_worker_failure",))
                return controller.DockerRuntime.read_worker_failure(self,output_dir)
            def persist_worker_failure(self,token,diagnostic):
                self.calls.append(("persist_worker_failure",token))
                self.saved_worker_failure=dict(diagnostic)
                if self.fail_diagnostic_persist:
                    raise controller.ControllerError("WORKER_DIAGNOSTIC_EVIDENCE_PERSIST_FAILED")
                return controller.DockerRuntime.persist_worker_failure(self,token,diagnostic)
            def verify_namespace_for_cleanup(self,pg,worker,expected):
                self.calls.append(("cleanup_namespace",pg,worker,expected))
                return controller.DockerRuntime.verify_namespace_for_cleanup(self,pg,worker,expected)
            def remove_neverstarted_container(self,cid): self.calls.append(("remove_neverstarted",cid)); return "REMOVED"
            def remove_container(self,cid): self.calls.append(("remove_running",cid)); return "REMOVED"
            def cleanup_output(self,output_dir,*unused,**kwargs):
                self.calls.append(("cleanup_output",))
                for item in output_dir.iterdir(): item.unlink()
                output_dir.rmdir()
            def cleanup_control(self,output_dir,token,*unused):
                self.calls.append(("cleanup_control",))
                control=output_dir.parent/f".control-{token}"
                for item in control.iterdir(): item.unlink()
                control.rmdir()
            def persist_receipt(self,token,receipt):
                self.calls.append(("persist_receipt",token))
                self.receipt=receipt
                if self.fail_receipt_persist:
                    raise controller.ControllerError("RUN_RECEIPT_PERSIST_FAILED")
                if self.persist_evidence:
                    controller.DockerRuntime.persist_receipt(self,token,receipt)
        test_case=self
        source_root=self.root/"synthetic-root"
        package=source_root/"docs/evidence/p02/r8-export/runtime-package/r23-versioned-pair-bound"
        for rel in ("pg_hba.conf","create_reader.sql","10-create-reader.sh","r8_schema_guard_select.sql","r8_candidate_projection_select.sql"):
            path=package/rel; path.parent.mkdir(parents=True,exist_ok=True); path.write_bytes(b"synthetic pinned source")
        for rel in ("scripts/p02_r8_research_export_r6.py","scripts/p02_r8_export_worker_r8.py",contract["input"]["path"]):
            path=source_root/rel; path.parent.mkdir(parents=True,exist_ok=True); path.write_bytes(b"synthetic mount source")
        synthetic_package=package
        synthetic_output=self.root/"output"/self.token
        synthetic_output.mkdir(parents=True,exist_ok=True)
        synthetic_key=self.root/"synthetic-key.fixture"
        synthetic_key.write_bytes(b"synthetic only")
        with mock.patch.object(controller,"ROOT",source_root), mock.patch.object(controller,"PACKAGE",synthetic_package), \
             mock.patch.object(controller,"R23_EVIDENCE",self.root/"r23-evidence"), \
             mock.patch.object(controller,"require_owner_receipt"), \
             mock.patch.object(controller,"_check_r5_container_view",wraps=controller._check_r5_container_view) as running_guard, \
             mock.patch.object(controller,"_check_neverstarted_cleanup_view",wraps=controller._check_neverstarted_cleanup_view) as created_guard:
            # Case 1: TCP timeout after a valid namespace snapshot. The real cleanup
            # guards inspect the running PG and created worker, then remove only them.
            good=Runtime()
            with self.assertRaises(controller.ControllerError) as good_error:
                controller.orchestrate(good,contract=contract,token=self.token,contract_hash=self.contract_hash,
                    output_dir=synthetic_output,key_file=synthetic_key,approved_policy=True)
            self.assertEqual(str(good_error.exception),"BOUNDED_DOCKER_OPERATION_FAILED",
                             json.dumps({"receipt":good.receipt,"calls":good.calls,
                                         "phase":getattr(good,"current_phase",None)},sort_keys=True))
            self.assertLess(next(i for i,c in enumerate(good.calls) if c[0]=="namespace"),
                            next(i for i,c in enumerate(good.calls) if c[0]=="readiness_timeout"))
            self.assertLess(next(i for i,c in enumerate(good.calls) if c[0]=="namespace"),
                            next(i for i,c in enumerate(good.calls) if c[0]=="effective_tmpfs"))
            self.assertIn(("remove_neverstarted",worker_id),good.calls)
            self.assertIn(("remove_running",pg_id),good.calls)
            self.assertEqual(good.receipt["cleanup"]["postgres"],"REMOVED")
            self.assertEqual(good.receipt["cleanup"]["worker"],"REMOVED")
            self.assertIsNone(good.receipt["cleanup_error"],
                              json.dumps({"receipt":good.receipt,"calls":good.calls},sort_keys=True))
            self.assertTrue(any(call.args[0]["State"]["Status"]=="running" and call.args[2]=="postgres"
                                for call in running_guard.call_args_list))
            self.assertTrue(any(call.args[0]["State"]["Status"]=="created" and call.args[2]=="worker"
                                for call in created_guard.call_args_list))
            # Case 2: namespace readlink is invalid. Cleanup still performs identity
            # checks, refuses removal without a verified namespace, and records uncertainty.
            failed=Runtime(fail_namespace=True)
            failed_output=self.root/"output"/("c"*24)
            with self.assertRaisesRegex(controller.ControllerError,"LOOPBACK_NAMESPACE_ID_INVALID"):
                controller.orchestrate(failed,contract=contract,token="c"*24,contract_hash=self.contract_hash,
                    output_dir=failed_output,key_file=synthetic_key,approved_policy=True)
            self.assertTrue(any(c[0]=="cleanup_namespace" and c[3] is None for c in failed.calls))
            self.assertFalse(any(c[0] in {"remove_neverstarted","remove_running"} for c in failed.calls))
            self.assertEqual(failed.receipt["cleanup"]["postgres"],"NOT_REMOVED_NAMESPACE_UNVERIFIED")
            self.assertEqual(failed.receipt["cleanup"]["worker"],"NOT_REMOVED_NAMESPACE_UNVERIFIED")
            self.assertEqual(failed.receipt["cleanup_error"],"CLEANUP_OR_RECEIPT_FAILED")
            self.assertGreaterEqual(running_guard.call_count,6)
            self.assertGreaterEqual(created_guard.call_count,2)

            # Case 3: the worker fails after authorization/build_payload, its closed
            # diagnostic is durably copied before cleanup, and the final receipt
            # records successful cleanup separately from the runtime failure.
            worker_failed=Runtime(worker_export_fail=True,persist_evidence=True)
            failed_worker_token="d"*24
            failed_worker_output=self.root/"output"/failed_worker_token
            with self.assertRaises(controller.ControllerError) as worker_error:
                controller.orchestrate(worker_failed,contract=contract,token=failed_worker_token,
                    contract_hash=self.contract_hash,output_dir=failed_worker_output,key_file=synthetic_key,
                    approved_policy=True)
            self.assertEqual(str(worker_error.exception),"WORKER_EXPORT_FAILED",
                             json.dumps({"receipt":worker_failed.receipt,"calls":worker_failed.calls},sort_keys=True))
            call_names=[call[0] for call in worker_failed.calls]
            self.assertLess(call_names.index("persist_worker_failure"),call_names.index("remove_running"))
            self.assertLess(call_names.index("persist_worker_failure"),call_names.index("cleanup_output"))
            self.assertNotIn("validate_output",call_names)
            self.assertEqual(worker_failed.receipt["runtime_error"],"WORKER_EXPORT_FAILED")
            self.assertIsNone(worker_failed.receipt["cleanup_error"])
            self.assertEqual(worker_failed.receipt["worker_failure_diagnostic"],
                {"status":"CAPTURED", "diagnostic_version":2, "stage":"build_payload",
                 "substage":"EXPORT_BUILD", "code":"EXPORT_VALIDATION_FAILED",
                 "rule_id":"CANDIDATE_PAIR_LIMIT_EXCEEDED", "exception_class":"EXPORT_RULE_ERROR",
                 "sqlstate_class":None, "source_rows":contract["input"]["expected_total_rows"],
                 "source_bytes":123456, "source_counts_by_segment":contract["input"]["expected_segment_rows"],
                 "candidate_pairs":controller.MAX_WORKER_FAILURE_CANDIDATE_PAIRS + 1})
            self.assertEqual(worker_failed.receipt["cleanup"]["worker"],"REMOVED")
            self.assertEqual(worker_failed.receipt["cleanup"]["postgres"],"REMOVED")
            self.assertEqual(worker_failed.receipt["cleanup"]["output"],"EXACT_OWNED_OUTPUT_CLEANED")
            self.assertEqual(worker_failed.receipt["cleanup"]["control"],"EXACT_PROTECTED_CONTROL_CLEANED")
            saved_worker_failure=self.root/"r23-evidence/run-state-r23"/f"{failed_worker_token}-worker-diagnostic.json"
            final_receipt=self.root/"r23-evidence/run-state-r23"/f"{failed_worker_token}-receipt.json"
            self.assertTrue(saved_worker_failure.is_file())
            self.assertTrue(final_receipt.is_file())
            persisted=json.loads(final_receipt.read_text(encoding="ascii"))
            self.assertIsNone(persisted["cleanup_error"])
            self.assertEqual(persisted["worker_failure_diagnostic"],worker_failed.receipt["worker_failure_diagnostic"])
            self.assertFalse(failed_worker_output.exists())

            # Case 4: failed durable diagnostic capture retains the protected output
            # (including the original sidecar) while exact containers/control are removed.
            diagnostic_persist_failed=Runtime(worker_export_fail=True, persist_evidence=True,
                                               fail_diagnostic_persist=True)
            persist_fail_token="e"*24
            persist_fail_output=self.root/"output"/persist_fail_token
            with self.assertRaises(controller.ControllerError) as persist_error:
                controller.orchestrate(diagnostic_persist_failed,contract=contract,token=persist_fail_token,
                    contract_hash=self.contract_hash,output_dir=persist_fail_output,key_file=synthetic_key,
                    approved_policy=True)
            self.assertEqual(str(persist_error.exception),"WORKER_EXPORT_FAILED")
            self.assertTrue(persist_fail_output.is_dir())
            self.assertTrue((persist_fail_output/"worker-failure.json").is_file())
            self.assertNotIn(("cleanup_output",),diagnostic_persist_failed.calls)
            self.assertIn(("remove_running",pg_id),diagnostic_persist_failed.calls)
            self.assertIn(("remove_running",worker_id),diagnostic_persist_failed.calls)
            self.assertIn(("cleanup_control",),diagnostic_persist_failed.calls)
            self.assertEqual(diagnostic_persist_failed.receipt["worker_failure_evidence"],
                             "PERSIST_FAILED_SIDECAR_RETAINED")
            self.assertEqual(diagnostic_persist_failed.receipt["cleanup"]["output"],
                             "WORKER_DIAGNOSTIC_EVIDENCE_PERSIST_FAILED_OUTPUT_RETAINED")
            self.assertEqual(diagnostic_persist_failed.receipt["cleanup"]["control"],
                             "EXACT_PROTECTED_CONTROL_CLEANED")
            retained_receipt=self.root/"r23-evidence/run-state-r23"/f"{persist_fail_token}-receipt.json"
            self.assertTrue(retained_receipt.is_file())
            self.assertEqual(json.loads(retained_receipt.read_text(encoding="ascii"))["cleanup"]["output"],
                             "WORKER_DIAGNOSTIC_EVIDENCE_PERSIST_FAILED_OUTPUT_RETAINED")

            # Case 5: when both durable diagnostic and final receipt writes fail,
            # the in-memory result and surfaced failure still state why output remains.
            both_persist_failed=Runtime(worker_export_fail=True, fail_diagnostic_persist=True,
                                        fail_receipt_persist=True)
            both_fail_token="f"*24
            both_fail_output=self.root/"output"/both_fail_token
            with self.assertRaises(controller.ControllerError) as both_error:
                controller.orchestrate(both_persist_failed,contract=contract,token=both_fail_token,
                    contract_hash=self.contract_hash,output_dir=both_fail_output,key_file=synthetic_key,
                    approved_policy=True)
            self.assertEqual(str(both_error.exception),
                             "WORKER_DIAGNOSTIC_PERSIST_FAILED_OUTPUT_RETAINED_RECEIPT_PERSIST_FAILED")
            self.assertTrue((both_fail_output/"worker-failure.json").is_file())
            self.assertTrue(both_fail_output.is_dir())
            self.assertNotIn(("cleanup_output",),both_persist_failed.calls)
            self.assertIn(("cleanup_control",),both_persist_failed.calls)
            self.assertEqual(both_persist_failed.receipt["cleanup"]["output"],
                             "WORKER_DIAGNOSTIC_EVIDENCE_PERSIST_FAILED_OUTPUT_RETAINED")
            self.assertEqual(both_persist_failed.receipt["cleanup"]["receipt"],"PERSIST_FAILED")
            self.assertFalse((self.root/"r23-evidence/run-state-r23"/
                              f"{both_fail_token}-receipt.json").exists())


if __name__ == "__main__":
    unittest.main()
