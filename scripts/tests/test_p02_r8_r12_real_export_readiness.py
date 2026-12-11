from __future__ import annotations

import contextlib
import inspect
import json
import os
from pathlib import Path
import shutil
import tempfile
import time
import unittest
from unittest import mock

from scripts import p02_r8_research_export_controller_r12 as controller


class R12RealExportReadinessTests(unittest.TestCase):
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
            expected_sources[destination] = fixture_source
            mount = dict(original)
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
            "Cmd": (["-u", "/runner/p02_r8_export_worker_r5.py", "--run"] if worker else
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

    def test_orchestrator_checks_effective_tmpfs_before_restore_and_export(self):
        source = inspect.getsource(controller.orchestrate)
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
        with mock.patch.object(controller, "R12_EVIDENCE", self.root / "r12-evidence"):
            controller.DockerRuntime(time.monotonic() + 10).persist_receipt(self.token, receipt)
            saved = json.loads((self.root / "r12-evidence/run-state-r12" / f"{self.token}-receipt.json").read_text())
        self.assertEqual(saved["runtime_error"], "POSTGRES_MOUNT_ALLOWLIST_MISMATCH")
        self.assertEqual(saved["cleanup_error"], "CLEANUP_OR_RECEIPT_FAILED")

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




    def test_wait_postgres_uses_bounded_tcp_probe_and_validates_timeout(self):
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
            for invalid in (0, -1, 121, "not-an-int"):
                with self.subTest(invalid=invalid), self.assertRaisesRegex(
                        controller.ControllerError, "POSTGRES_READINESS_TIMEOUT_INVALID"):
                    runtime.wait_postgres("c" * 64, invalid)
        self.assertEqual(len(observed), 1)
        self.assertEqual(observed[0][1:], (7, 256))

    def test_actual_wait_and_orchestration_gate_restore_on_tcp_readiness(self):
        contract = json.loads(controller.CONTRACT_PATH.read_text(encoding="utf-8"))
        class Runtime:
            deadline = time.monotonic() + 600
            output_creation_state = {}
            control_creation_state = {}
            cleanup_mode = False
            def __init__(self, mode):
                self.mode = mode
                self.calls = []
            def verify_pinned_input(self, unused): pass
            def verify_runtime_paths(self, *unused): pass
            def prepare_protected_output(self, *unused): pass
            def create_runtime_credentials(self, *unused): return self_root / "synthetic-bootstrap-secret"
            def create_postgres(self, *unused): return "a" * 64
            def verify_owned_container(self, *unused): pass
            def create_worker(self, *unused): return "b" * 64
            def inspect_container(self, cid): return {"State":{"Status":"created"}}
            def verify_container_source_mounts(self, *unused): pass
            def start_postgres(self, cid): self.calls.append(("start_postgres",cid))
            def verify_effective_tmpfs(self, *unused): return {"status":"PASS","targets_verified":3}
            def _run(self, args, seconds, cap):
                script=args[-1]
                self.calls.append(("readiness_probe",script,seconds,cap))
                if "pg_isready -q -h 127.0.0.1 -p 5432" not in script or "/var/run/postgresql" in script:
                    raise AssertionError("wait_postgres did not use the exact TCP endpoint")
                if self.mode == "socket_only_temporary_server":
                    # Simulate the Docker exec waiting through its bounded probes: the
                    # temporary init server has a Unix socket but no listening TCP endpoint.
                    raise controller.ControllerError("BOUNDED_DOCKER_OPERATION_FAILED")
                return ""
            def wait_postgres(self,cid,seconds):
                return controller.DockerRuntime.wait_postgres(self,cid,seconds)
            def verify_loopback_namespace(self,*unused): return "net:[12345]"
            def restore_once(self,*unused):
                self.calls.append(("restore_once",))
                raise controller.ControllerError("TEST_STOP_AFTER_RESTORE")
            def remove_neverstarted_container(self,cid): return "REMOVED"
            def persist_receipt(self,*unused): pass
        self_root = self.root
        with mock.patch.object(controller,"_check_r5_container_view",return_value=None), \
             mock.patch.object(controller,"_check_neverstarted_cleanup_view",return_value=None):
            socket_runtime=Runtime("socket_only_temporary_server")
            with self.assertRaisesRegex(controller.ControllerError,"BOUNDED_DOCKER_OPERATION_FAILED"):
                controller.orchestrate(socket_runtime,contract=contract,token=self.token,
                    contract_hash=self.contract_hash,output_dir=self.root/"output"/self.token,
                    key_file=self.root/"synthetic-key.fixture",approved_policy=True)
            self.assertFalse(any(call[0]=="restore_once" for call in socket_runtime.calls))
            tcp_runtime=Runtime("tcp_ready")
            with self.assertRaisesRegex(controller.ControllerError,"TEST_STOP_AFTER_RESTORE"):
                controller.orchestrate(tcp_runtime,contract=contract,token=self.token,
                    contract_hash=self.contract_hash,output_dir=self.root/"output"/self.token,
                    key_file=self.root/"synthetic-key.fixture",approved_policy=True)
            self.assertEqual(sum(call[0]=="restore_once" for call in tcp_runtime.calls),1)
            probe=next(call for call in tcp_runtime.calls if call[0]=="readiness_probe")
            self.assertIn("pg_isready -q -h 127.0.0.1 -p 5432",probe[1])
            self.assertEqual(probe[2:],(120,256))


if __name__ == "__main__":
    unittest.main()
