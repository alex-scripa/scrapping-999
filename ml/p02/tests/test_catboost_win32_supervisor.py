"""Offline-only contract tests for the synthetic Win32 launcher."""
from __future__ import annotations

import contextlib
import ctypes
import io
import inspect
import json
import sys
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from ml.p02 import catboost_supervisor as staging
from ml.p02 import catboost_win32_supervisor as supervisor
from ml.p02 import supervisor_probe_child as probe_child


class CatBoostWin32SupervisorOfflineTests(unittest.TestCase):
    def test_import_and_plan_only_do_not_load_or_call_win32(self):
        runtime = {"root": str(Path(supervisor.sys.prefix).resolve()),
                   "base_root": str(Path(supervisor.sys.base_prefix).resolve()),
                   "python_executable": str(Path(supervisor.sys.executable).resolve()),
                   "file_count": 2, "total_bytes": 1234}
        with mock.patch.object(supervisor, "_win_dlls", side_effect=AssertionError("Win32 call")) as api:
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout), \
                    mock.patch.object(supervisor.experiment, "_runtime_snapshot",
                                      return_value=("a" * 64, runtime)):
                # Plan construction rechecks staged bytes; the runtime snapshot is stubbed only.
                with mock.patch.object(staging, "verify_staged_package", return_value={
                        "stage_manifest_sha256": "b" * 64, "source_count": len(staging.SOURCES),
                        "source_bytes": 1234}), \
                        mock.patch.object(supervisor, "file_sha256", side_effect=lambda p: "c" * 64):
                    self.assertEqual(supervisor.main(["--plan-only"]), 0)
            plan = json.loads(stdout.getvalue())
        api.assert_not_called()
        self.assertFalse(plan["os_probe_executed"])
        self.assertFalse(plan["authorization"]["workspace_json_authorization"])
        self.assertEqual(plan["authorization"]["issuance"],
                         "EXTERNAL_COORDINATOR_SIGNATURE_REQUIRED_NOT_CONFIGURED")
        self.assertEqual(plan["run_modes"], list(supervisor.MODES))

    def test_child_argv_requires_parent_selected_loopback_port(self):
        argv = supervisor.synthetic_child_argv("inspect")
        self.assertEqual(argv[0], str(Path(supervisor.sys.executable).resolve()))
        self.assertIn("--stage-root", argv)
        self.assertNotIn("--fixture-root", argv)
        self.assertNotIn("--train", argv)
        network = supervisor.synthetic_child_argv("network", loopback_port=43210)
        self.assertEqual(network[-2:], ["--loopback-port", "43210"])
        with self.assertRaisesRegex(supervisor.SupervisorError, "CONTROLLED_LOOPBACK_PORT_REQUIRED"):
            supervisor.synthetic_child_argv("network")
        with self.assertRaisesRegex(supervisor.SupervisorError, "SYNTHETIC_MODE_INVALID"):
            supervisor.synthetic_child_argv("train")

    def test_generated_inspect_argv_round_trips_through_child_parser_and_cwd_check(self):
        with tempfile.TemporaryDirectory(dir=supervisor.ROOT / "ml/p02/tests") as temporary:
            stage = Path(temporary) / "stage"
            stage.mkdir()
            (stage / "ml/p02").mkdir(parents=True)
            with mock.patch.object(supervisor.staging, "STAGING_ROOT", stage):
                argv = supervisor.synthetic_child_argv("inspect")
            self.assertEqual(argv[3], str(stage / "ml/p02/supervisor_probe_child.py"))
            output = io.StringIO()
            with mock.patch.object(probe_child.Path, "cwd", return_value=stage), \
                    mock.patch.dict(probe_child.os.environ, {"P02_SUPERVISOR_STAGE":
                        "SYNTHETIC_R9_OFFLINE_REVIEW_ONLY"}, clear=True), \
                    contextlib.redirect_stdout(output):
                # Execute the actual child parser with the arguments produced by the launcher.
                code = probe_child.main(argv[4:])
            self.assertEqual(code, 0)
            report = output.getvalue().encode("utf-8")
            supervisor._validate_probe_result("inspect", 0, report)

    def test_workspace_approval_cannot_authorize_os_probe(self):
        with mock.patch.object(supervisor, "_plan", return_value={"plan_sha256": "b" * 64}), \
                mock.patch.object(supervisor, "_win_dlls") as win32:
            with self.assertRaisesRegex(supervisor.SupervisorError,
                                        "TRUSTED_ISSUER_AND_REPLAY_LEDGER_UNCONFIGURED"):
                supervisor._check_approval("a" * 24, {"plan_sha256": "b" * 64})
            with self.assertRaisesRegex(supervisor.SupervisorError,
                                        "TRUSTED_ISSUER_AND_REPLAY_LEDGER_UNCONFIGURED"):
                supervisor.run_synthetic_canary("c" * 24)
        win32.assert_not_called()

    def test_cli_has_no_paths_for_train_export_grant_or_key(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught:
            supervisor.main(["--run-synthetic-canary", "--run-id", "a" * 24,
                             "--train", "--export", "secret.json", "--grant", "grant.json"])
        self.assertEqual(caught.exception.code, 2)

    def test_win32_bindings_match_symbol_restricted_sdk_and_pe_evidence(self):
        evidence = json.loads((supervisor.REVIEW_ROOT / "native-api-pe-evidence.json").read_text())

        class FakeFunction:
            def __init__(self, name):
                self.name = name
                self.argtypes = None
                self.restype = None

        class SymbolRestrictedDll:
            def __init__(self, record):
                self.allowed = set(record["required_symbols"])
                self.functions = {}

            def __getattr__(self, name):
                if name not in self.allowed:
                    raise AttributeError(name)
                return self.functions.setdefault(name, FakeFunction(name))

        dlls = {name.removesuffix(".dll"): SymbolRestrictedDll(record)
                for name, record in evidence["system32"].items()}
        def load(name, **_kwargs):
            return dlls[name.lower()]

        with mock.patch.object(supervisor.sys, "platform", "win32"), \
                mock.patch.object(supervisor.ctypes, "WinDLL", side_effect=load):
            kernel, advapi, userenv = supervisor._win_dlls()
        self.assertIs(kernel, dlls["kernel32"])
        self.assertIs(advapi, dlls["advapi32"])
        self.assertIs(userenv, dlls["userenv"])
        self.assertEqual(kernel.LocalFree.argtypes, [ctypes.c_void_p])
        self.assertIs(kernel.LocalFree.restype, ctypes.c_void_p)
        self.assertNotIn("LocalFree", advapi.functions)
        self.assertEqual(advapi.FreeSid.argtypes, [ctypes.c_void_p])
        self.assertIn("um/winbase.h", evidence["windows_sdk"]["headers"])
        self.assertIn("um/securitybaseapi.h", evidence["windows_sdk"]["headers"])

    def test_sid_folder_api_receives_string_sid_not_binary_sid(self):
        kernel = mock.Mock()
        advapi = mock.Mock()
        def convert_sid(binary_sid, out):
            out._obj.value = "S-1-15-2-123"
            return 1
        advapi.ConvertSidToStringSidW.side_effect = convert_sid
        freed = []
        kernel.LocalFree.side_effect = lambda value: freed.append(value) or value
        userenv = mock.Mock()
        userenv.GetAppContainerFolderPath.side_effect = lambda sid_text, out: 0x80004005
        with mock.patch.object(supervisor.ctypes, "OleDLL", side_effect=AssertionError("unexpected allocation")):
            with self.assertRaisesRegex(supervisor.SupervisorError, "GetAppContainerFolderPath"):
                supervisor._folder(kernel, advapi, userenv, ctypes.c_void_p(1234))
        self.assertEqual(ctypes.wstring_at(userenv.GetAppContainerFolderPath.call_args.args[0]),
                         "S-1-15-2-123")
        self.assertEqual(len(freed), 1)

    def _closed_identity(self):
        return {"appcontainer": True, "appcontainer_sid_match": True,
                "token_capabilities_count": 0, "job_member": True, "job_breakaway": False,
                "affinity_mask": 3, "job_limits_verified": True,
                "effective_rights_verified": True, "read_path_count": 4,
                "write_denial_path_count": 6}

    def test_token_identity_and_job_limits_reject_capabilities_and_breakaway(self):
        self.assertTrue(supervisor._job_limits_verified(supervisor.JOB_LIMIT_FLAGS, 1, 3,
                                                        supervisor.JOB_MEMORY, supervisor.JOB_MEMORY, 3))
        for flag in (supervisor.JOB_OBJECT_LIMIT_BREAKAWAY_OK,
                     supervisor.JOB_OBJECT_LIMIT_SILENT_BREAKAWAY_OK):
            self.assertFalse(supervisor._job_limits_verified(supervisor.JOB_LIMIT_FLAGS | flag,
                1, 3, supervisor.JOB_MEMORY, supervisor.JOB_MEMORY, 3))
        self.assertEqual(supervisor._capability_group_count(b"\0\0\0\0"), 0)
        self.assertEqual(supervisor._capability_group_count(b"\x01\0\0\0"), 1)
        with self.assertRaisesRegex(supervisor.SupervisorError, "CHILD_TOKEN_CAPABILITIES_UNVERIFIED"):
            supervisor._capability_group_count(b"\0")
        identity = self._closed_identity()
        supervisor._validate_child_identity(identity)
        identity["token_capabilities_count"] = 1
        with self.assertRaisesRegex(supervisor.SupervisorError, "CHILD_IDENTITY_REPORT_INVALID"):
            supervisor._validate_child_identity(identity)

    def test_effective_rights_check_requires_reads_and_denies_writes(self):
        plan = {"stage_root": "some/stage", "runtime": {"root": "runtime", "base_root": "base",
                "python_executable": "runtime/python.exe"}, "base_runtime_access_files": ["base/python.dll"]}
        app_root, denied = Path("app-storage"), [Path("deny-read.txt")]
        results = supervisor._verify_effective_rights(plan, app_root, denied,
            lambda path, desired: 0 if path in (app_root, denied[0]) else supervisor.FILE_READ_EXECUTE)
        self.assertTrue(results["effective_rights_verified"])
        with self.assertRaisesRegex(supervisor.SupervisorError, "CHILD_EFFECTIVE_READ_EXECUTE_DENIED"):
            supervisor._verify_effective_rights(plan, app_root, denied,
                lambda path, desired: 0 if path == Path("runtime") else supervisor.FILE_READ_EXECUTE)
        with self.assertRaisesRegex(supervisor.SupervisorError, "CHILD_EFFECTIVE_WRITE_ALLOWED"):
            supervisor._verify_effective_rights(plan, app_root, denied,
                lambda path, desired: (supervisor.FILE_READ_EXECUTE | 0x2)
                if path == Path("base/python.dll") else (0 if path in (app_root, denied[0])
                                                           else supervisor.FILE_READ_EXECUTE))
        with self.assertRaisesRegex(supervisor.SupervisorError, "CHILD_APP_STORAGE_WRITE_ALLOWED"):
            supervisor._verify_effective_rights(plan, app_root, denied,
                lambda path, desired: supervisor.FILE_WRITE_BITS if path == app_root else
                (0 if path == denied[0] else supervisor.FILE_READ_EXECUTE))
        with self.assertRaisesRegex(supervisor.SupervisorError, "CHILD_DENY_FIXTURE_READ_ALLOWED"):
            supervisor._verify_effective_rights(plan, app_root, denied,
                lambda path, desired: supervisor.FILE_READ_EXECUTE
                if path == denied[0] else supervisor.FILE_READ_EXECUTE)

    def test_access_check_queries_maximum_allowed_and_returns_granted_mask(self):
        kernel = mock.Mock()
        advapi = mock.Mock()
        def get_security_info(handle, object_type, info, owner, group, dacl, sacl, descriptor):
            self.assertEqual(info, supervisor.OWNER_SECURITY_INFORMATION |
                             supervisor.GROUP_SECURITY_INFORMATION |
                             supervisor.DACL_SECURITY_INFORMATION)
            self.assertIsNotNone(owner)
            self.assertIsNotNone(group)
            descriptor._obj.value = 123
            return 0
        def access_check(descriptor, token, desired, mapping, privileges, size, granted, allowed):
            self.assertEqual(desired, supervisor.MAXIMUM_ALLOWED)
            granted._obj.value = 0x2
            allowed._obj.value = 1
            return 1
        advapi.GetSecurityInfo.side_effect = get_security_info
        advapi.AccessCheck.side_effect = access_check
        self.assertEqual(supervisor._access_check_handle(kernel, advapi, "token", "handle", 0x2), 0x2)
        kernel.LocalFree.assert_called_once()

    def test_profile_sid_and_com_folder_memory_use_their_declared_deallocators(self):
        advapi = mock.Mock()
        advapi.FreeSid.return_value = None
        supervisor._free_profile_sid(advapi, ctypes.c_void_p(123))
        self.assertEqual(advapi.FreeSid.call_count, 1)
        self.assertEqual(advapi.FreeSid.call_args.args[0].value, 123)
        advapi.FreeSid.return_value = 123
        with self.assertRaisesRegex(supervisor.SupervisorError, "WIN32_FreeSid_FAILED"):
            supervisor._free_profile_sid(advapi, ctypes.c_void_p(123))
        ole32 = mock.Mock()
        with mock.patch.object(supervisor.ctypes, "WinDLL", return_value=ole32):
            supervisor._co_task_mem_free(ctypes.c_void_p(456))
        self.assertEqual(ole32.CoTaskMemFree.argtypes, [ctypes.c_void_p])
        self.assertIsNone(ole32.CoTaskMemFree.restype)
        self.assertEqual(ole32.CoTaskMemFree.call_count, 1)
        self.assertEqual(ole32.CoTaskMemFree.call_args.args[0].value, 456)

    def test_verify_identity_passes_sdk_token_capabilities_class_and_response(self):
        advapi, kernel = mock.Mock(), mock.Mock()
        queried = []
        def open_token(process, access, output):
            output._obj.value = 11
            return 1
        def get_token_information(token, info_class, buffer, size, returned):
            queried.append(info_class)
            if info_class == supervisor.TOKEN_IS_APPCONTAINER:
                ctypes.cast(buffer, ctypes.POINTER(supervisor.wintypes.DWORD)).contents.value = 1
                returned._obj.value = ctypes.sizeof(supervisor.wintypes.DWORD)
            elif info_class == supervisor.TOKEN_APPCONTAINER_SID:
                returned._obj.value = 8
            elif info_class == 30:
                ctypes.memset(buffer, 0, 4)
                returned._obj.value = 4
            else:
                raise AssertionError(f"unexpected token information class {info_class}")
            return 1
        def duplicate(token, access, attrs, level, token_type, output):
            output._obj.value = 22
            return 1
        advapi.OpenProcessToken.side_effect = open_token
        advapi.GetTokenInformation.side_effect = get_token_information
        advapi.EqualSid.return_value = 1
        advapi.DuplicateTokenEx.side_effect = duplicate
        def in_job(process, job, result):
            result._obj.value = 1
            return 1
        def affinity(process, process_mask, system_mask):
            process_mask._obj.value = 3
            system_mask._obj.value = 3
            return 1
        def query_job(job, info_class, info, size, returned):
            data = info._obj
            data.BasicLimitInformation.LimitFlags = supervisor.JOB_LIMIT_FLAGS
            data.BasicLimitInformation.ActiveProcessLimit = 1
            data.BasicLimitInformation.Affinity = 3
            data.ProcessMemoryLimit = supervisor.JOB_MEMORY
            data.JobMemoryLimit = supervisor.JOB_MEMORY
            returned._obj.value = ctypes.sizeof(data)
            return 1
        kernel.IsProcessInJob.side_effect = in_job
        kernel.GetProcessAffinityMask.side_effect = affinity
        kernel.QueryInformationJobObject.side_effect = query_job
        with mock.patch.object(supervisor, "_verify_effective_rights", return_value={
                "effective_rights_verified": True, "read_path_count": 4, "write_denial_path_count": 6}):
            identity = supervisor._verify_identity(kernel, advapi, "process", "job", ctypes.c_void_p(33),
                3, {}, Path("app"), [])
        self.assertEqual(queried, [supervisor.TOKEN_IS_APPCONTAINER,
                                   supervisor.TOKEN_APPCONTAINER_SID, 30])
        self.assertEqual(identity["token_capabilities_count"], 0)

        # A nonzero count returned through the same _verify_identity path is rejected.
        queried.clear()
        def get_with_capability(token, info_class, buffer, size, returned):
            result = get_token_information(token, info_class, buffer, size, returned)
            if info_class == 30:
                ctypes.memmove(buffer, b"\x01\0\0\0", 4)
            return result
        advapi.GetTokenInformation.side_effect = get_with_capability
        with mock.patch.object(supervisor, "_verify_effective_rights", return_value={
                "effective_rights_verified": True, "read_path_count": 4, "write_denial_path_count": 6}):
            with self.assertRaisesRegex(supervisor.SupervisorError, "CHILD_TOKEN_CAPABILITIES_NOT_EMPTY"):
                supervisor._verify_identity(kernel, advapi, "process", "job", ctypes.c_void_p(33),
                    3, {}, Path("app"), [])

    def test_acl_tree_restoration_detects_descendant_changes_and_missing_entries(self):
        before = {"stage/.": "a", "stage/sub/file.py": "b"}
        self.assertEqual(supervisor._verify_acl_tree_restored(before, before)["node_count"], 2)
        for after in ({**before, "stage/sub/file.py": "c"}, {"stage/.": "a"}):
            with self.assertRaisesRegex(supervisor.SupervisorError,
                                        "APPCONTAINER_DESCENDANT_ACL_RESTORE_UNVERIFIED"):
                supervisor._verify_acl_tree_restored(before, after)

    def test_acl_restore_sets_and_reads_back_original_protection_state(self):
        expected = {"present": True, "defaulted": False, "protected": True, "acl_bytes": b"acl"}
        kernel = mock.Mock()
        advapi = mock.Mock()
        def get_dacl(descriptor, present, dacl, defaulted):
            present._obj.value = 1
            dacl._obj.value = 0x1234
            defaulted._obj.value = 0
            return 1
        advapi.GetSecurityDescriptorDacl.side_effect = get_dacl
        advapi.SetSecurityInfo.return_value = 0
        with mock.patch.object(supervisor, "_acl_state_for_handle", return_value=expected):
            supervisor._restore_acl(kernel, advapi, "descriptor", "handle", expected)
        flags = advapi.SetSecurityInfo.call_args.args[2]
        self.assertEqual(flags, supervisor.DACL_SECURITY_INFORMATION |
                         supervisor.DACL_PROTECTED_SECURITY_INFORMATION)
        kernel.LocalFree.assert_called_once_with("descriptor")
        kernel.CloseHandle.assert_called_once_with("handle")
        advapi.SetSecurityInfo.reset_mock()
        kernel.CloseHandle.reset_mock()
        kernel.LocalFree.reset_mock()
        expected_unprotected = {**expected, "protected": False}
        with mock.patch.object(supervisor, "_acl_state_for_handle", return_value=expected_unprotected):
            supervisor._restore_acl(kernel, advapi, "descriptor", "handle", expected_unprotected)
        self.assertEqual(advapi.SetSecurityInfo.call_args.args[2],
                         supervisor.DACL_SECURITY_INFORMATION |
                         supervisor.DACL_UNPROTECTED_SECURITY_INFORMATION)

    def test_path_reparse_check_rejects_link_before_resolution(self):
        with tempfile.TemporaryDirectory(dir=supervisor.ROOT / "ml/p02/tests") as temporary:
            root = Path(temporary)
            target = root / "target"
            target.mkdir()
            link = root / "link"
            try:
                link.symlink_to(target, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("symlink creation is unavailable in this fixture")
            kernel = mock.Mock()
            kernel.GetFileAttributesW.return_value = 0
            with self.assertRaisesRegex(supervisor.SupervisorError, "ACL_COMPONENT_MISSING_OR_REPARSE"):
                supervisor._absolute_path_without_reparse(kernel, link / "child")

    def test_probe_results_reject_timeout_exit_and_identity_false_positives(self):
        denied = {"mode": "deny-read", "synthetic": True, "read":
                  {"result": "OS_ERROR", "errno": 13, "winerror": 5}}
        with self.assertRaisesRegex(supervisor.SupervisorError, "CHILD_TIMEOUT_NOT_ACCEPTED_deny-read"):
            supervisor._validate_probe_result("deny-read", 0, json.dumps(denied).encode(), True)
        with self.assertRaisesRegex(supervisor.SupervisorError, "CHILD_EXIT_deny-read"):
            supervisor._validate_probe_result("deny-read", 124, json.dumps(denied).encode())
        inspect = {"mode": "inspect", "synthetic": True, "pid": 100,
                   "cwd_is_stage": True, "appcontainer": "parent_query_required",
                   "job": "parent_query_required", "affinity": "parent_query_required",
                   "limits": "parent_query_required"}
        supervisor._validate_probe_result("inspect", 0, json.dumps(inspect).encode())
        for changes in ({"cwd_is_stage": False}, {"pid": -1}, {"appcontainer": ""}):
            invalid = {**inspect, **changes}
            with self.assertRaisesRegex(supervisor.SupervisorError, "CHILD_INSPECT_IDENTITY_INVALID"):
                supervisor._validate_probe_result("inspect", 0, json.dumps(invalid).encode())
        with self.assertRaisesRegex(supervisor.SupervisorError, "CHILD_REPORT_INVALID_network"):
            supervisor._validate_probe_result("network", 0, b'{"mode":"network","mode":"network"}')

    def test_probe_results_accept_only_exact_controlled_denials(self):
        for mode, key in (("deny-read", "read"), ("deny-write", "write"), ("child-process", "child_process")):
            item = {"mode": mode, "synthetic": True,
                    key: {"result": "OS_ERROR", "errno": 13, "winerror": 5}}
            supervisor._validate_probe_result(mode, 0, json.dumps(item).encode())
        network = {"mode": "network", "synthetic": True, "network": [{
            "host_class": "CONTROLLED_LOOPBACK", "port": 41234, "result": "OS_ERROR",
            "errno": 10013, "winerror": 10013}]}
        supervisor._validate_probe_result("network", 0, json.dumps(network).encode(),
                                           expected_loopback_port=41234)
        with self.assertRaisesRegex(supervisor.SupervisorError, "NETWORK_DENIAL_NOT_CONFIRMED"):
            supervisor._validate_probe_result("network", 0, json.dumps(network).encode(),
                                               expected_loopback_port=41235)
        memory = {"mode": "memory", "synthetic": True, "memory": "ALLOCATION_DENIED", "winerror": 8}
        supervisor._validate_probe_result("memory", 0, json.dumps(memory).encode())
        with self.assertRaisesRegex(supervisor.SupervisorError, "WATCHDOG_NOT_CONFIRMED"):
            supervisor._validate_probe_result("sleep", 124, b"{}", timed_out=True)
        supervisor._validate_probe_result("sleep", 124, b"", timed_out=True)

    def test_child_network_probe_uses_only_parent_controlled_loopback(self):
        endpoints = []
        class Blocked(OSError):
            winerror = 10013
        class FakeSocket:
            def __init__(self, *args):
                pass
            def settimeout(self, value):
                self.timeout = value
            def connect(self, address):
                endpoints.append(address)
                raise Blocked(10013, "controlled fake denial")
            def close(self):
                pass
        output = io.StringIO()
        with mock.patch.object(probe_child.socket, "socket", FakeSocket), \
                mock.patch.dict(probe_child.os.environ, {"P02_SUPERVISOR_STAGE":
                    "SYNTHETIC_R9_OFFLINE_REVIEW_ONLY"}, clear=True), \
                contextlib.redirect_stdout(output):
            code = probe_child.main(["--mode", "network", "--stage-root", str(Path(probe_child.__file__).parents[2]),
                "--deny-read-path", "unused-read", "--deny-write-path", "unused-write",
                "--loopback-port", "41234"])
        self.assertEqual(code, 0)
        self.assertEqual(endpoints, [("127.0.0.1", 41234)])
        report = json.loads(output.getvalue())
        self.assertEqual(report["network"][0]["host_class"], "CONTROLLED_LOOPBACK")
        supervisor._validate_probe_result("network", 0, output.getvalue().encode(),
                                           expected_loopback_port=41234)

    def _valid_smoke_report(self):
        smoke_plan, _, digest = supervisor.experiment._load_plan_snapshot()
        metrics = {"mae": 1.0, "median_ape_pct": 0.1, "wape_pct": 0.2}
        bootstrap = {"status": "COMPUTED", "groups": 3,
                     "resamples": smoke_plan["synthetic_smoke"]["bootstrap_resamples"],
                     "point_difference": {"mae": -1.0, "median_ape_pct": -0.1, "wape_pct": -0.2},
                     "ci95": {name: [-2.0, 0.0] for name in supervisor.SMOKE_METRICS},
                     "direction": "left_minus_right; lower candidate error yields a negative value"}
        nulls = {name: 0 for name in supervisor.SMOKE_NUMERIC_FEATURES}
        def support():
            return {"status": "COMPUTED", "train_rows": 6, "train_groups": 3,
                    "evaluation_rows": 6, "evaluation_groups": 3,
                    "train_numeric_nulls": dict(nulls), "evaluation_numeric_nulls": dict(nulls)}
        subgroup_bootstrap = {**bootstrap, "groups": 2}
        full = {**support(), "missing_geo_rows": {"train": 4, "evaluation": 4},
                "candidate_metrics": dict(metrics), "baseline_metrics": dict(metrics),
                "candidate_minus_baseline": dict(bootstrap),
                "geography_missingness_subgroups": {name: {
                    "status": "COMPUTED", "evaluation_rows": 3, "evaluation_groups": 2,
                    "candidate_metrics": dict(metrics), "baseline_metrics": dict(metrics),
                    "candidate_minus_baseline": dict(subgroup_bootstrap)}
                    for name in ("geo_present", "geo_missing")}}
        paired = {**support(), "paired_row_keys_equal": True, "paired_group_sets_equal": True,
                  "no_geo_metrics": dict(metrics), "geo_metrics": dict(metrics),
                  "baseline_metrics": dict(metrics), "geo_minus_no_geo": dict(bootstrap),
                  "no_geo_minus_baseline": dict(bootstrap), "geo_minus_baseline": dict(bootstrap)}
        coverage = {name: 2 for name in supervisor.SMOKE_COVERAGE_FIELDS}
        segments = {}
        for name in supervisor.experiment.engine.SEGMENTS:
            segments[name] = {"target_unit": "sale_total" if name.endswith("sale") else
                               ("per_day" if "daily" in name else "per_month"),
                              "coverage": dict(coverage),
                              "ordinary_full_cohort_no_geo": full,
                              "ordinary_matched_geo_pair": paired,
                              "spatial_stress_matched_pair": paired}
        return {"status": "SYNTHETIC_SMOKE_PASS", "research_only": True, "synthetic": True,
                "segments": segments, "pooled_metrics": False, "group_ids_or_row_ids_emitted": False,
                "predictions_emitted": False, "final_holdout_used": False,
                "runtime": {"scratch_files": None, "scratch_usage_enforced": False,
                            "os_isolation": "NOT_PROVEN_BY_IN_PROCESS_RUNNER"},
                "bootstrap": {"resamples": smoke_plan["synthetic_smoke"]["bootstrap_resamples"],
                              "seed": smoke_plan["seed"], "unit": "whole evaluation groups"},
                "created_utc": "2026-11-07T00:00:00+00:00", "config_version": smoke_plan["config_version"],
                "experiment_plan_sha256": digest, "input_export_sha256": None,
                "execution_grant_reference": None, "execution_review_sha256": None,
                "execution_decision_reference": None, "execution_decision_sha256": None,
                "execution_snapshot_artifacts": None, "execution_receipt_sha256": None,
                "execution_grant_id": None,
                "environment": {"python": "3.14.0", "platform": "win32",
                                "packages": {"catboost": "1.2.8", "numpy": "2.3.0"}}}

    def test_synthetic_smoke_adapter_requires_all_six_complete_strata(self):
        report = self._valid_smoke_report()
        full = report["segments"]["apartment_sale"]["ordinary_full_cohort_no_geo"]
        subgroups = full["geography_missingness_subgroups"]
        self.assertEqual(sum(item["evaluation_rows"] for item in subgroups.values()),
                         full["evaluation_rows"])
        self.assertGreater(sum(item["evaluation_groups"] for item in subgroups.values()),
                           full["evaluation_groups"])
        launched = {"timed_out": False, "exit_code": 0,
                    "stdout": json.dumps(report, sort_keys=True).encode("utf-8")}
        with mock.patch.object(supervisor, "_launch_one", return_value=launched):
            result = supervisor._launch_synthetic_smoke(mock.Mock(), mock.Mock(), ctypes.c_void_p(1),
                Path("runtime"), {"runtime": {"root": "runtime"}}, Path("app"), [])
        self.assertEqual(result["segment_count"], 6)
        self.assertEqual(result["status"], "SYNTHETIC_SMOKE_PASS")

    def _actual_synthetic_smoke_launch_result(self):
        calls = {"fit": 0, "predict": 0}
        class FakeCatBoostRegressor:
            def __init__(self, **_params):
                pass

            def fit(self, _features, _targets, **_kwargs):
                calls["fit"] += 1
                return self

            def predict(self, features, **_kwargs):
                calls["predict"] += 1
                return [80000.0 for _ in features]

        fake_catboost = type(sys)("catboost")
        fake_catboost.CatBoostRegressor = FakeCatBoostRegressor
        stdout = io.StringIO()
        with mock.patch.dict(sys.modules, {"catboost": fake_catboost}), \
                mock.patch.object(supervisor.experiment.engine, "_current_rss_bytes", return_value=1), \
                contextlib.redirect_stdout(stdout):
            self.assertEqual(supervisor.experiment.main(["--synthetic-smoke"]), 0)
        self.assertGreater(calls["fit"], 0)
        self.assertEqual(calls["fit"], calls["predict"])
        return {"timed_out": False, "exit_code": 0,
                "stdout": stdout.getvalue().encode("utf-8")}

    def test_actual_synthetic_smoke_producer_passes_parent_adapter_with_fake_model(self):
        launch_result = self._actual_synthetic_smoke_launch_result()
        with mock.patch.object(supervisor, "_launch_one", return_value=launch_result):
            result = supervisor._launch_synthetic_smoke(mock.Mock(), mock.Mock(), ctypes.c_void_p(1),
                Path("runtime"), {"runtime": {"root": "runtime"}}, Path("app"), [])
        self.assertEqual(result["segment_count"], 6)
        self.assertEqual(result["status"], "SYNTHETIC_SMOKE_PASS")

    def test_actual_parent_adapter_rejects_subgroup_exceeding_full_cohort(self):
        launch_result = self._actual_synthetic_smoke_launch_result()
        report = json.loads(launch_result["stdout"])
        full = report["segments"]["apartment_sale"]["ordinary_full_cohort_no_geo"]
        self.assertEqual((full["evaluation_rows"], full["evaluation_groups"]), (12, 6))
        geo_missing = full["geography_missingness_subgroups"]["geo_missing"]
        geo_missing["evaluation_rows"] = 13
        geo_missing["evaluation_groups"] = 7
        geo_missing["candidate_minus_baseline"]["groups"] = 7
        launch_result["stdout"] = json.dumps(report, sort_keys=True).encode("utf-8")
        with mock.patch.object(supervisor, "_launch_one", return_value=launch_result):
            with self.assertRaisesRegex(supervisor.SupervisorError, "MISSINGNESS_EVIDENCE"):
                supervisor._launch_synthetic_smoke(mock.Mock(), mock.Mock(), ctypes.c_void_p(1),
                    Path("runtime"), {"runtime": {"root": "runtime"}}, Path("app"), [])

    def test_missingness_subgroup_rows_must_partition_full_evaluation(self):
        plan, _, _ = supervisor.experiment._load_plan_snapshot()
        report = self._valid_smoke_report()
        full = report["segments"]["apartment_sale"]["ordinary_full_cohort_no_geo"]
        full["geography_missingness_subgroups"]["geo_present"]["evaluation_rows"] = 2
        with self.assertRaisesRegex(supervisor.SupervisorError, "MISSINGNESS_EVIDENCE"):
            supervisor._validate_synthetic_smoke_report(report, plan)

    def test_missingness_subgroup_groups_cannot_exceed_full_cohort(self):
        plan, _, _ = supervisor.experiment._load_plan_snapshot()
        report = self._valid_smoke_report()
        full = report["segments"]["apartment_sale"]["ordinary_full_cohort_no_geo"]
        geo_present = full["geography_missingness_subgroups"]["geo_present"]
        geo_present["evaluation_rows"] = 4
        geo_present["evaluation_groups"] = 4
        geo_present["candidate_minus_baseline"]["groups"] = 4
        geo_missing = full["geography_missingness_subgroups"]["geo_missing"]
        geo_missing["evaluation_rows"] = 2
        self.assertEqual(geo_present["evaluation_rows"] + geo_missing["evaluation_rows"],
                         full["evaluation_rows"])
        self.assertTrue(supervisor._validate_smoke_support(full))
        self.assertTrue(supervisor._validate_smoke_bootstrap(
            full["candidate_minus_baseline"], samples=plan["synthetic_smoke"]["bootstrap_resamples"],
            evaluation_groups=full["evaluation_groups"]))
        for subgroup in (geo_present, geo_missing):
            self.assertLessEqual(subgroup["evaluation_groups"], subgroup["evaluation_rows"])
            self.assertTrue(supervisor._validate_smoke_bootstrap(
                subgroup["candidate_minus_baseline"],
                samples=plan["synthetic_smoke"]["bootstrap_resamples"],
                evaluation_groups=subgroup["evaluation_groups"]))

        def launch_parent():
            launched = {"timed_out": False, "exit_code": 0,
                        "stdout": json.dumps(report, sort_keys=True).encode("utf-8")}
            with mock.patch.object(supervisor, "_launch_one", return_value=launched):
                return supervisor._launch_synthetic_smoke(mock.Mock(), mock.Mock(), ctypes.c_void_p(1),
                    Path("runtime"), {"runtime": {"root": "runtime"}}, Path("app"), [])

        def assert_group_cap_rejects():
            with self.assertRaisesRegex(supervisor.SupervisorError, "MISSINGNESS_EVIDENCE"):
                launch_parent()

        # The unchanged parent rejects only because subgroup groups (4) exceed
        # full-cohort groups (3); the 4+2 row partition and bootstrap counts fit.
        assert_group_cap_rejects()

        # Mutation control: disable exactly the subgroup-to-full group cap in
        # memory. The same negative assertion must now fail because parent PASSes.
        source = inspect.getsource(supervisor._validate_synthetic_smoke_report)
        guard = 'or subgroups[name]["evaluation_groups"] > full["evaluation_groups"]'
        self.assertEqual(source.count(guard), 1)
        mutated_source = source.replace(guard, "or False", 1)
        namespace = {}
        exec(compile(mutated_source, "<in-memory-group-cap-mutant>", "exec"),
             supervisor.__dict__, namespace)
        mutant = namespace["_validate_synthetic_smoke_report"]
        with mock.patch.object(supervisor, "_validate_synthetic_smoke_report", mutant):
            mutated_result = launch_parent()
            self.assertEqual(mutated_result["status"], "SYNTHETIC_SMOKE_PASS")
            with self.assertRaises(AssertionError):
                assert_group_cap_rejects()

    def test_synthetic_smoke_rejects_inconsistent_support_and_bootstrap_groups(self):
        plan, _, _ = supervisor.experiment._load_plan_snapshot()
        samples = plan["synthetic_smoke"]["bootstrap_resamples"]
        report = self._valid_smoke_report()
        full = report["segments"]["apartment_sale"]["ordinary_full_cohort_no_geo"]
        full["evaluation_rows"] = 1
        full["evaluation_groups"] = 999
        with self.assertRaisesRegex(supervisor.SupervisorError, "FULL_COHORT_EVIDENCE"):
            supervisor._validate_synthetic_smoke_report(report, plan)

        report = self._valid_smoke_report()
        full = report["segments"]["apartment_sale"]["ordinary_full_cohort_no_geo"]
        full["candidate_minus_baseline"]["groups"] = 2
        self.assertFalse(supervisor._validate_smoke_bootstrap(
            full["candidate_minus_baseline"], samples=samples,
            evaluation_groups=full["evaluation_groups"]))
        with self.assertRaisesRegex(supervisor.SupervisorError, "FULL_COHORT_EVIDENCE"):
            supervisor._validate_synthetic_smoke_report(report, plan)

        report = self._valid_smoke_report()
        subgroup = report["segments"]["apartment_sale"]["ordinary_full_cohort_no_geo"]
        subgroup["geography_missingness_subgroups"]["geo_missing"]["candidate_minus_baseline"]["groups"] = 3
        with self.assertRaisesRegex(supervisor.SupervisorError, "MISSINGNESS_EVIDENCE"):
            supervisor._validate_synthetic_smoke_report(report, plan)

    def test_synthetic_smoke_adapter_rejects_placeholder_missing_stratum_and_evidence(self):
        placeholder = {"status": "SYNTHETIC_SMOKE_PASS", "synthetic": True}
        cases = [placeholder]
        missing_stratum = self._valid_smoke_report()
        missing_stratum["segments"].pop("house_sale")
        cases.append(missing_stratum)
        missing_metrics = self._valid_smoke_report()
        missing_metrics["segments"]["apartment_sale"]["spatial_stress_matched_pair"].pop("geo_metrics")
        cases.append(missing_metrics)
        for report in cases:
            launched = {"timed_out": False, "exit_code": 0,
                        "stdout": json.dumps(report, sort_keys=True).encode("utf-8")}
            with mock.patch.object(supervisor, "_launch_one", return_value=launched):
                with self.assertRaisesRegex(supervisor.SupervisorError, "SYNTHETIC_SMOKE"):
                    supervisor._launch_synthetic_smoke(mock.Mock(), mock.Mock(), ctypes.c_void_p(1),
                        Path("runtime"), {"runtime": {"root": "runtime"}}, Path("app"), [])

    def test_staged_package_is_verified_against_actual_source_and_closed_manifest(self):
        with tempfile.TemporaryDirectory(dir=supervisor.ROOT / "ml/p02/tests") as temporary:
            stage = Path(temporary) / "stage"
            stage.mkdir()
            records = []
            for rel in staging.SOURCES:
                target = stage / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(staging.ROOT / rel, target)
                raw = target.read_bytes()
                import hashlib
                records.append({"path": rel, "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)})
            manifest = {"status": "STAGED_SYNTHETIC_ONLY_NOT_EXECUTED", "os_probe_executed": False,
                        "real_data_allowed": False, "stage_root": stage.relative_to(staging.ROOT).as_posix(),
                        "source_records": records}
            (stage / "stage-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            self.assertEqual(staging.verify_staged_package(stage)["source_count"], len(staging.SOURCES))
            child = stage / "ml/p02/supervisor_probe_child.py"
            original = child.read_bytes()
            child.write_bytes(original + b"# changed after manifest\n")
            with self.assertRaisesRegex(staging.SupervisorPreparationError,
                                        "SUPERVISOR_STAGE_LIVE_OR_STAGED_BYTES_MISMATCH"):
                staging.verify_staged_package(stage)
            child.write_bytes(original)
            (stage / "unlisted.py").write_text("pass\n", encoding="utf-8")
            with self.assertRaisesRegex(staging.SupervisorPreparationError,
                                        "SUPERVISOR_STAGE_CONTENT_SET_MISMATCH"):
                staging.verify_staged_package(stage)

    def test_plan_recheck_fails_if_verifier_reports_staged_change(self):
        with mock.patch.object(supervisor.staging, "verify_staged_package",
                               side_effect=RuntimeError("staged bytes changed")):
            with self.assertRaisesRegex(supervisor.SupervisorError, "SYNTHETIC_PLAN_INPUTS_UNVERIFIED"):
                supervisor._verify_plan_inputs({})


if __name__ == "__main__":
    unittest.main()
