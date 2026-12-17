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

from scripts import p02_r8_research_export_controller_r8 as controller


class R8AclCorrectionTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
