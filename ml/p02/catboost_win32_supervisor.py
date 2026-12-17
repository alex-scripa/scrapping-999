"""Synthetic-only Windows AppContainer/Job launcher for the P-02 CatBoost canary.

Import is inert. No process, ACL, network, profile, or Job API is invoked unless
an exact independently-reviewed, Coordinator-issued one-use authorization is
present. This module never accepts an export, key, database, or real-data path.
"""
from __future__ import annotations

import argparse
import ctypes
from ctypes import wintypes
import hashlib
import json
import math
import os
from pathlib import Path
import re
import socket
import stat
import subprocess
import sys
import time
from typing import Any

from ml.p02 import catboost_experiment as experiment
from ml.p02 import catboost_supervisor as staging

ROOT = Path(__file__).resolve().parents[2]
REVIEW_ROOT = ROOT / "docs/evidence/p02/catboost-experiment/reviews/r9"
PLAN_PATH = REVIEW_ROOT / "supervisor-plan.json"
REPORT_PATH = REVIEW_ROOT / "canary-evidence/synthetic-probe.json"
DENY_ROOT = REVIEW_ROOT / "canary-evidence/deny-fixtures"
RUN_RE = re.compile(r"[a-f0-9]{24}\Z")
MAX_OUTPUT = 1024 * 1024
MAX_REPORT = 1024 * 1024
WALL_SECONDS = 20
JOB_MEMORY = 128 * 1024 * 1024
MODES = ("inspect", "deny-read", "deny-write", "network", "child-process", "sleep", "memory")
CREATE_SUSPENDED = 0x4
CREATE_UNICODE_ENVIRONMENT = 0x400
EXTENDED_STARTUPINFO_PRESENT = 0x80000
STARTF_USESTDHANDLES = 0x100
PROC_THREAD_ATTRIBUTE_HANDLE_LIST = 0x00020002
PROC_THREAD_ATTRIBUTE_SECURITY_CAPABILITIES = 0x00020009
PROC_THREAD_ATTRIBUTE_JOB_LIST = 0x0002000D
JOB_OBJECT_EXTENDED_LIMIT_INFORMATION = 9
JOB_LIMIT_FLAGS = 0x8 | 0x10 | 0x100 | 0x200 | 0x2000
TOKEN_QUERY = 0x8
TOKEN_DUPLICATE = 0x2
TOKEN_IS_APPCONTAINER = 29
TOKEN_APPCONTAINER_SID = 31
TOKEN_CAPABILITIES = 30
TOKEN_IMPERSONATION = 2
SECURITY_IMPERSONATION = 2
FILE_READ_EXECUTE = 0x1200A9
FILE_WRITE_BITS = 0x000D0156
FILE_WRITE_ALL = FILE_WRITE_BITS | 0x00000040 | 0x00010000 | 0x00040000 | 0x00080000
MAXIMUM_ALLOWED = 0x02000000
CONTAINER_INHERIT_ACE = 2
OBJECT_INHERIT_ACE = 1
SE_FILE_OBJECT = 1
DACL_SECURITY_INFORMATION = 4
OWNER_SECURITY_INFORMATION = 1
GROUP_SECURITY_INFORMATION = 2
FILE_SHARE_ALL = 7
OPEN_EXISTING = 3
FILE_FLAG_BACKUP_SEMANTICS = 0x02000000
FILE_FLAG_OPEN_REPARSE_POINT = 0x00200000
FILE_ATTRIBUTE_REPARSE_POINT = 0x400
WAIT_OBJECT_0 = 0
WAIT_TIMEOUT = 258
JOB_OBJECT_LIMIT_BREAKAWAY_OK = 0x800
JOB_OBJECT_LIMIT_SILENT_BREAKAWAY_OK = 0x1000
DACL_PROTECTED_SECURITY_INFORMATION = 0x80000000
DACL_UNPROTECTED_SECURITY_INFORMATION = 0x20000000
ACL_AUDIT_MAX_SECONDS = 900
ACL_AUDIT_MAX_NODES = 120_000
CONTROLLED_LOOPBACK_HOST = "127.0.0.1"
SMOKE_METRICS = ("mae", "median_ape_pct", "wape_pct")
SMOKE_COVERAGE_FIELDS = (
    "ordinary_train_rows", "ordinary_train_groups", "ordinary_validation_rows",
    "ordinary_validation_groups", "ordinary_train_missing_geo_rows",
    "ordinary_validation_missing_geo_rows", "spatial_train_rows", "spatial_train_geo_rows",
    "spatial_holdout_rows", "spatial_holdout_geo_rows", "spatial_missing_or_unassigned_rows")
SMOKE_NUMERIC_FEATURES = ("area_sqm", "rooms", "floor", "total_floors", "land_area_sqm", "build_year")


class SupervisorError(RuntimeError):
    pass


class STARTUPINFOW(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("lpReserved", wintypes.LPWSTR), ("lpDesktop", wintypes.LPWSTR),
                ("lpTitle", wintypes.LPWSTR), ("dwX", wintypes.DWORD), ("dwY", wintypes.DWORD),
                ("dwXSize", wintypes.DWORD), ("dwYSize", wintypes.DWORD),
                ("dwXCountChars", wintypes.DWORD), ("dwYCountChars", wintypes.DWORD),
                ("dwFillAttribute", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
                ("wShowWindow", wintypes.WORD), ("cbReserved2", wintypes.WORD),
                ("lpReserved2", ctypes.POINTER(ctypes.c_byte)), ("hStdInput", wintypes.HANDLE),
                ("hStdOutput", wintypes.HANDLE), ("hStdError", wintypes.HANDLE)]


class STARTUPINFOEXW(ctypes.Structure):
    _fields_ = [("StartupInfo", STARTUPINFOW), ("lpAttributeList", ctypes.c_void_p)]


class PROCESS_INFORMATION(ctypes.Structure):
    _fields_ = [("hProcess", wintypes.HANDLE), ("hThread", wintypes.HANDLE),
                ("dwProcessId", wintypes.DWORD), ("dwThreadId", wintypes.DWORD)]


class SECURITY_ATTRIBUTES(ctypes.Structure):
    _fields_ = [("nLength", wintypes.DWORD), ("lpSecurityDescriptor", ctypes.c_void_p),
                ("bInheritHandle", wintypes.BOOL)]


class SECURITY_CAPABILITIES(ctypes.Structure):
    _fields_ = [("AppContainerSid", ctypes.c_void_p), ("Capabilities", ctypes.c_void_p),
                ("CapabilityCount", wintypes.DWORD), ("Reserved", wintypes.DWORD)]


class IO_COUNTERS(ctypes.Structure):
    _fields_ = [(n, ctypes.c_ulonglong) for n in ("ReadOperationCount", "WriteOperationCount",
                "OtherOperationCount", "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]


class BASIC_LIMIT(ctypes.Structure):
    _fields_ = [("PerProcessUserTimeLimit", ctypes.c_longlong), ("PerJobUserTimeLimit", ctypes.c_longlong),
                ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD),
                ("SchedulingClass", wintypes.DWORD)]


class EXTENDED_LIMIT(ctypes.Structure):
    _fields_ = [("BasicLimitInformation", BASIC_LIMIT), ("IoInfo", IO_COUNTERS),
                ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]


class APP_SID_INFO(ctypes.Structure):
    _fields_ = [("TokenAppContainer", ctypes.c_void_p)]


class FILE_ATTRIBUTE_TAG_INFO(ctypes.Structure):
    _fields_ = [("FileAttributes", wintypes.DWORD), ("ReparseTag", wintypes.DWORD)]


class ACL_SIZE_INFORMATION(ctypes.Structure):
    _fields_ = [("AceCount", wintypes.DWORD), ("AclBytesInUse", wintypes.DWORD),
                ("AclBytesFree", wintypes.DWORD)]


class GENERIC_MAPPING(ctypes.Structure):
    _fields_ = [("GenericRead", wintypes.DWORD), ("GenericWrite", wintypes.DWORD),
                ("GenericExecute", wintypes.DWORD), ("GenericAll", wintypes.DWORD)]


class TRUSTEE(ctypes.Structure):
    pass


TRUSTEE._fields_ = [("pMultipleTrustee", ctypes.POINTER(TRUSTEE)),
                    ("MultipleTrusteeOperation", wintypes.DWORD), ("TrusteeForm", wintypes.DWORD),
                    ("TrusteeType", wintypes.DWORD), ("ptstrName", ctypes.c_void_p)]


class EXPLICIT_ACCESS(ctypes.Structure):
    _fields_ = [("grfAccessPermissions", wintypes.DWORD), ("grfAccessMode", wintypes.DWORD),
                ("grfInheritance", wintypes.DWORD), ("Trustee", TRUSTEE)]


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def synthetic_child_argv(mode: str, *, loopback_port: int | None = None) -> list[str]:
    """Only construct child commands from fixed staged synthetic inputs."""
    if mode not in MODES:
        raise SupervisorError("SYNTHETIC_MODE_INVALID")
    child = staging.STAGING_ROOT / "ml/p02/supervisor_probe_child.py"
    stage_root = staging.STAGING_ROOT
    deny_read = DENY_ROOT / "deny-read.txt"
    deny_write = DENY_ROOT / "deny-write.txt"
    argv = [str(Path(sys.executable).resolve()), "-B", "-I", str(child), "--mode", mode,
            "--stage-root", str(stage_root), "--deny-read-path", str(deny_read),
            "--deny-write-path", str(deny_write)]
    if mode == "network":
        if type(loopback_port) is not int or not 1 <= loopback_port <= 65535:
            raise SupervisorError("CONTROLLED_LOOPBACK_PORT_REQUIRED")
        argv.extend(["--loopback-port", str(loopback_port)])
    elif loopback_port is not None:
        raise SupervisorError("CONTROLLED_LOOPBACK_PORT_UNEXPECTED")
    return argv


def _plan() -> dict[str, Any]:
    runtime_hash, runtime = experiment._runtime_snapshot()
    runner = Path(__file__).resolve()
    child = staging.STAGING_ROOT / "ml/p02/supervisor_probe_child.py"
    staged = staging.verify_staged_package()
    base_runtime_access_files = sorted(str(path.resolve(strict=True)) for path in
        Path(runtime["base_root"]).glob("python*.dll") if path.is_file() and not path.is_symlink())
    if not base_runtime_access_files:
        raise SupervisorError("PINNED_BASE_RUNTIME_DLL_MISSING")
    deny_root = DENY_ROOT
    deny_fixture_hashes = {}
    for name in ("read", "write"):
        fixture = deny_root / f"deny-{name}.txt"
        if fixture.is_file():
            deny_fixture_hashes[name] = file_sha256(fixture)
    plan = {"status": "SYNTHETIC_PLAN_ONLY_NOT_EXECUTED", "run_modes": list(MODES),
            "synthetic_fixture_sha256": file_sha256(ROOT / "ml/p02/supervisor_probe_fixture.json"),
            "child_sha256": file_sha256(child) if child.is_file() else None,
            "stage_manifest_sha256": staged["stage_manifest_sha256"],
            "stage_file_count": staged["source_count"],
            "stage_source_bytes": staged["source_bytes"],
            "deny_fixture_sha256": deny_fixture_hashes,
            "offline_tests_sha256": file_sha256(ROOT / "ml/p02/tests/test_catboost_win32_supervisor.py")
            if (ROOT / "ml/p02/tests/test_catboost_win32_supervisor.py").is_file() else None,
            "runner_sha256": file_sha256(runner), "python_launcher": str(Path(sys.executable).resolve()),
            "python_launcher_sha256": file_sha256(Path(sys.executable).resolve()),
            "runtime_sha256": runtime_hash, "runtime": runtime,
            "base_runtime_access_files": base_runtime_access_files,
            "stage_root": staging.STAGING_ROOT.relative_to(ROOT).as_posix(),
            "report_path": REPORT_PATH.relative_to(ROOT).as_posix(), "report_max_bytes": MAX_REPORT,
            "limits": {"job_memory_bytes": JOB_MEMORY, "process_memory_bytes": JOB_MEMORY,
                       "active_process_limit": 1, "affinity_processors": 2,
                       "wall_seconds": WALL_SECONDS, "kill_on_job_close": True, "breakaway": False},
            "acl_audit": {"maximum_nodes": ACL_AUDIT_MAX_NODES,
                          "maximum_seconds": ACL_AUDIT_MAX_SECONDS,
                          "restore_readback": "exact root DACL and full affected descendant-tree fingerprints"},
            "process_creation": {"api": "CreateProcessW STARTUPINFOEX", "flags": ["CREATE_SUSPENDED"],
                                 "attributes": ["SECURITY_CAPABILITIES_ZERO", "JOB_LIST", "HANDLE_LIST"],
                                 "resume_only_after_token_job_affinity_limits_verified": True},
            "access": {"stage_and_active_and_base_runtime": "exact AppContainer SID read/execute; all writes denied",
                       "deny_fixtures": "outside allowlisted roots; AppContainer SID not granted",
                       "report": "parent-owned; child receives no report path/handle",
                       "network_capabilities": [],
                       "effective_access_check": "duplicated child impersonation token checked against stage, active/base runtime, executable, imports, deny fixtures and write targets"},
            "network_test": {"target": "parent-owned TCP listener bound only to 127.0.0.1 ephemeral port",
                             "external_hosts": False},
            "authorization": {"scope": "CATBOOST_SYNTHETIC_WIN32_CANARY_ONLY",
                              "issuance": "EXTERNAL_COORDINATOR_SIGNATURE_REQUIRED_NOT_CONFIGURED",
                              "one_use_consumption": "EXTERNAL_ATOMIC_REPLAY_LEDGER_REQUIRED_NOT_CONFIGURED",
                              "workspace_json_authorization": False},
            "real_data_grant_export_key_database_train_accepted": False,
            "os_probe_executed": False}
    plan["plan_sha256"] = hashlib.sha256(json.dumps(plan, sort_keys=True).encode()).hexdigest()
    return plan


def _verify_plan_inputs(plan: dict[str, Any]) -> dict[str, Any]:
    try:
        staged = staging.verify_staged_package()
        # Rehash the real interpreter trees even at per-child checkpoints; a
        # plan's own recorded digest is not evidence that live bytes stayed put.
        runtime_hash, runtime = experiment._runtime_snapshot()
    except Exception as exc:
        raise SupervisorError("SYNTHETIC_PLAN_INPUTS_UNVERIFIED") from exc
    actual_runner = Path(__file__).resolve(strict=True)
    actual_launcher = Path(sys.executable).resolve(strict=True)
    base_runtime_access_files = sorted(str(path.resolve(strict=True)) for path in
        Path(runtime["base_root"]).glob("python*.dll") if path.is_file() and not path.is_symlink())
    checks = (staged["stage_manifest_sha256"] == plan.get("stage_manifest_sha256"),
              staged["source_count"] == plan.get("stage_file_count"),
              staged["source_bytes"] == plan.get("stage_source_bytes"),
              file_sha256(actual_runner) == plan.get("runner_sha256"),
              str(actual_launcher) == plan.get("python_launcher"),
              file_sha256(actual_launcher) == plan.get("python_launcher_sha256"),
              file_sha256(ROOT / "ml/p02/supervisor_probe_fixture.json") ==
                  plan.get("synthetic_fixture_sha256"),
              file_sha256(staging.STAGING_ROOT / "ml/p02/supervisor_probe_child.py") ==
                  plan.get("child_sha256"),
              base_runtime_access_files == plan.get("base_runtime_access_files"),
              runtime_hash == plan.get("runtime_sha256"), runtime == plan.get("runtime"))
    deny_hashes = {name: file_sha256(DENY_ROOT / f"deny-{name}.txt")
                   for name in ("read", "write")}
    if not all(checks) or deny_hashes != plan.get("deny_fixture_sha256"):
        raise SupervisorError("SYNTHETIC_PLAN_INPUT_BYTES_CHANGED")
    return {"stage_manifest_sha256": staged["stage_manifest_sha256"],
            "stage_file_count": staged["source_count"], "stage_source_bytes": staged["source_bytes"],
            "runtime_sha256": runtime_hash, "runtime": runtime}


def _check_approval(run_id: str, plan: dict[str, Any]) -> None:
    if not RUN_RE.fullmatch(run_id):
        raise SupervisorError("SYNTHETIC_RUN_ID_INVALID")
    if not plan.get("plan_sha256"):
        raise SupervisorError("SYNTHETIC_PLAN_INVALID")
    # No trusted issuer key or external atomic replay ledger has been provisioned.
    # A checkout JSON and workspace-owned O_EXCL marker are not an authority boundary.
    raise SupervisorError("TRUSTED_ISSUER_AND_REPLAY_LEDGER_UNCONFIGURED")


def _win_dlls() -> tuple[Any, Any, Any]:
    if sys.platform != "win32":
        raise SupervisorError("WINDOWS_REQUIRED")
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    a = ctypes.WinDLL("advapi32", use_last_error=True)
    u = ctypes.WinDLL("userenv", use_last_error=True)
    h, p, d, b, s = (wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD,
                     wintypes.BOOL, ctypes.c_size_t)
    # Declare every native boundary explicitly: default ctypes conversion uses
    # C int and is unsafe for handles, pointers, and wide strings on 64-bit Windows.
    k.CreateJobObjectW.argtypes, k.CreateJobObjectW.restype = [p, wintypes.LPCWSTR], h
    k.CreateFileW.argtypes, k.CreateFileW.restype = [wintypes.LPCWSTR, d, d, p, d, d, h], h
    k.SetInformationJobObject.argtypes, k.SetInformationJobObject.restype = [h, d, p, d], b
    k.QueryInformationJobObject.argtypes, k.QueryInformationJobObject.restype = [h, d, p, d, ctypes.POINTER(d)], b
    k.SetHandleInformation.argtypes, k.SetHandleInformation.restype = [h, d, d], b
    k.InitializeProcThreadAttributeList.argtypes = [p, d, d, ctypes.POINTER(s)]
    k.InitializeProcThreadAttributeList.restype = b
    k.UpdateProcThreadAttribute.argtypes, k.UpdateProcThreadAttribute.restype = [p, d, s, p, s, p, ctypes.POINTER(s)], b
    k.DeleteProcThreadAttributeList.argtypes, k.DeleteProcThreadAttributeList.restype = [p], None
    k.CreateProcessW.argtypes, k.CreateProcessW.restype = [wintypes.LPCWSTR, wintypes.LPWSTR,
        p, p, b, d, p, wintypes.LPCWSTR, p, p], b
    k.ResumeThread.argtypes, k.ResumeThread.restype = [h], d
    k.WaitForSingleObject.argtypes, k.WaitForSingleObject.restype = [h, d], d
    k.TerminateJobObject.argtypes, k.TerminateJobObject.restype = [h, d], b
    k.IsProcessInJob.argtypes, k.IsProcessInJob.restype = [h, h, ctypes.POINTER(b)], b
    k.GetProcessAffinityMask.argtypes, k.GetProcessAffinityMask.restype = [h, ctypes.POINTER(s), ctypes.POINTER(s)], b
    k.PeekNamedPipe.argtypes, k.PeekNamedPipe.restype = [h, p, d, p, ctypes.POINTER(d), p], b
    k.ReadFile.argtypes, k.ReadFile.restype = [h, p, d, ctypes.POINTER(d), p], b
    k.GetExitCodeProcess.argtypes, k.GetExitCodeProcess.restype = [h, ctypes.POINTER(d)], b
    k.CreatePipe.argtypes, k.CreatePipe.restype = [ctypes.POINTER(h), ctypes.POINTER(h), p, d], b
    k.CloseHandle.argtypes, k.CloseHandle.restype = [h], b
    k.GetFileAttributesW.argtypes, k.GetFileAttributesW.restype = [wintypes.LPCWSTR], d
    k.GetFileInformationByHandleEx.argtypes, k.GetFileInformationByHandleEx.restype = [h, d, p, d], b
    k.GetCurrentProcess.argtypes, k.GetCurrentProcess.restype = [], h
    k.LocalFree.argtypes, k.LocalFree.restype = [p], p
    a.OpenProcessToken.argtypes, a.OpenProcessToken.restype = [h, d, ctypes.POINTER(h)], b
    a.GetTokenInformation.argtypes, a.GetTokenInformation.restype = [h, d, p, d, ctypes.POINTER(d)], b
    a.EqualSid.argtypes, a.EqualSid.restype = [p, p], b
    a.GetSecurityDescriptorDacl.argtypes = [p, ctypes.POINTER(b), ctypes.POINTER(p), ctypes.POINTER(b)]
    a.GetSecurityDescriptorDacl.restype = b
    a.GetSecurityDescriptorControl.argtypes = [p, ctypes.POINTER(wintypes.WORD), ctypes.POINTER(d)]
    a.GetSecurityDescriptorControl.restype = b
    a.GetSecurityInfo.argtypes, a.GetSecurityInfo.restype = [h, d, d, ctypes.POINTER(p), ctypes.POINTER(p), ctypes.POINTER(p), p, ctypes.POINTER(p)], d
    a.GetAclInformation.argtypes, a.GetAclInformation.restype = [p, p, d, d], b
    a.SetEntriesInAclW.argtypes, a.SetEntriesInAclW.restype = [d, ctypes.POINTER(EXPLICIT_ACCESS), p, ctypes.POINTER(p)], d
    a.SetSecurityInfo.argtypes, a.SetSecurityInfo.restype = [h, d, d, p, p, p, p], d
    a.ConvertSidToStringSidW.argtypes, a.ConvertSidToStringSidW.restype = [p, ctypes.POINTER(wintypes.LPWSTR)], b
    a.DuplicateTokenEx.argtypes, a.DuplicateTokenEx.restype = [h, d, p, d, d, ctypes.POINTER(h)], b
    a.AccessCheck.argtypes, a.AccessCheck.restype = [p, h, d, p, p, ctypes.POINTER(d), ctypes.POINTER(d), ctypes.POINTER(b)], b
    a.FreeSid.argtypes, a.FreeSid.restype = [p], p
    u.CreateAppContainerProfile.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR,
                                             p, d, ctypes.POINTER(p)]
    u.CreateAppContainerProfile.restype = ctypes.c_long
    u.DeleteAppContainerProfile.argtypes, u.DeleteAppContainerProfile.restype = [wintypes.LPCWSTR], ctypes.c_long
    u.GetAppContainerFolderPath.argtypes, u.GetAppContainerFolderPath.restype = [p, ctypes.POINTER(p)], ctypes.c_long
    return k, a, u


def _ok(value: Any, operation: str) -> None:
    if not value:
        raise SupervisorError(f"WIN32_{operation}_{ctypes.get_last_error()}")


def _profile(userenv: Any, name: str) -> ctypes.c_void_p:
    sid = ctypes.c_void_p()
    hr = userenv.CreateAppContainerProfile(name, "P02 synthetic canary", "Synthetic-only reviewed probe",
                                            None, 0, ctypes.byref(sid))
    if hr & 0xFFFFFFFF == 0x800700B7:
        raise SupervisorError("APPCONTAINER_PROFILE_ALREADY_EXISTS")
    if hr & 0x80000000:
        raise SupervisorError(f"WIN32_CreateAppContainerProfile_{hr & 0xFFFF}")
    return sid


def _folder(kernel32: Any, advapi32: Any, userenv: Any, sid: ctypes.c_void_p) -> Path:
    sid_text = wintypes.LPWSTR()
    _ok(advapi32.ConvertSidToStringSidW(sid, ctypes.byref(sid_text)), "ConvertSidToStringSid")
    value = ctypes.c_void_p()
    try:
        hr = userenv.GetAppContainerFolderPath(sid_text, ctypes.byref(value))
        if hr & 0x80000000 or not value.value:
            raise SupervisorError(f"WIN32_GetAppContainerFolderPath_{hr & 0xFFFF}")
        return Path(ctypes.wstring_at(value.value))
    finally:
        kernel32.LocalFree(ctypes.cast(sid_text, ctypes.c_void_p))
        if value.value:
            _co_task_mem_free(value)


def _co_task_mem_free(value: ctypes.c_void_p) -> None:
    ole32 = ctypes.WinDLL("ole32", use_last_error=True)
    ole32.CoTaskMemFree.argtypes = [ctypes.c_void_p]
    ole32.CoTaskMemFree.restype = None
    ole32.CoTaskMemFree(value)


def _free_profile_sid(advapi32: Any, sid: ctypes.c_void_p) -> None:
    # CreateAppContainerProfile returns a FreeSid-owned PSID, unlike the
    # LocalFree-owned SID string returned by ConvertSidToStringSidW.
    result = advapi32.FreeSid(sid)
    if result:
        raise SupervisorError("WIN32_FreeSid_FAILED")


def _absolute_path_without_reparse(kernel32: Any, path: Path) -> Path:
    absolute = Path(os.path.abspath(path))
    current = Path(absolute.anchor)
    for part in absolute.parts[1:]:
        current = current / part
        try:
            info = current.lstat()
        except OSError:
            raise SupervisorError("ACL_COMPONENT_MISSING_OR_REPARSE") from None
        attrs = kernel32.GetFileAttributesW(str(current))
        if (attrs == 0xFFFFFFFF or attrs & FILE_ATTRIBUTE_REPARSE_POINT
                or stat.S_ISLNK(info.st_mode)
                or getattr(info, "st_file_attributes", 0) & FILE_ATTRIBUTE_REPARSE_POINT):
            raise SupervisorError("ACL_COMPONENT_MISSING_OR_REPARSE")
    resolved = absolute.resolve(strict=True)
    if os.path.normcase(str(resolved)) != os.path.normcase(str(absolute)):
        raise SupervisorError("ACL_COMPONENT_MISSING_OR_REPARSE")
    return absolute


def _open_acl_root(kernel32: Any, path: Path) -> wintypes.HANDLE:
    absolute = _absolute_path_without_reparse(kernel32, path)
    handle = kernel32.CreateFileW(str(absolute), 0x00040000 | 0x00020000, FILE_SHARE_ALL,
                                  None, OPEN_EXISTING, FILE_FLAG_BACKUP_SEMANTICS | FILE_FLAG_OPEN_REPARSE_POINT, None)
    if handle == wintypes.HANDLE(-1).value:
        raise SupervisorError(f"WIN32_OpenAclRoot_{ctypes.get_last_error()}")
    tag = FILE_ATTRIBUTE_TAG_INFO()
    try:
        _ok(kernel32.GetFileInformationByHandleEx(handle, 9, ctypes.byref(tag), ctypes.sizeof(tag)),
            "GetAclRootFileAttributeTagInfo")
        if tag.FileAttributes & FILE_ATTRIBUTE_REPARSE_POINT:
            raise SupervisorError("ACL_COMPONENT_MISSING_OR_REPARSE")
        after = _absolute_path_without_reparse(kernel32, absolute)
        if os.path.normcase(str(after)) != os.path.normcase(str(absolute)):
            raise SupervisorError("ACL_COMPONENT_CHANGED_DURING_OPEN")
    except Exception:
        kernel32.CloseHandle(handle)
        raise
    return handle


def _acl_state_from_descriptor(advapi32: Any, descriptor: Any) -> dict[str, Any]:
    dacl, present, defaulted = ctypes.c_void_p(), wintypes.BOOL(), wintypes.BOOL()
    _ok(advapi32.GetSecurityDescriptorDacl(descriptor, ctypes.byref(present), ctypes.byref(dacl),
                                           ctypes.byref(defaulted)), "GetSecurityDescriptorDacl")
    control, revision = wintypes.WORD(), wintypes.DWORD()
    _ok(advapi32.GetSecurityDescriptorControl(descriptor, ctypes.byref(control), ctypes.byref(revision)),
        "GetSecurityDescriptorControl")
    acl_bytes = b""
    if present.value and dacl.value:
        size_info = ACL_SIZE_INFORMATION()
        _ok(advapi32.GetAclInformation(dacl, ctypes.byref(size_info), ctypes.sizeof(size_info), 2),
            "GetAclInformation")
        acl_bytes = ctypes.string_at(dacl, size_info.AclBytesInUse)
    return {"present": bool(present.value), "defaulted": bool(defaulted.value),
            "protected": bool(control.value & 0x1000), "acl_bytes": acl_bytes}


def _acl_state_for_handle(kernel32: Any, advapi32: Any, handle: Any) -> dict[str, Any]:
    dacl, descriptor = ctypes.c_void_p(), ctypes.c_void_p()
    rc = advapi32.GetSecurityInfo(handle, SE_FILE_OBJECT, DACL_SECURITY_INFORMATION,
                                  None, None, ctypes.byref(dacl), None, ctypes.byref(descriptor))
    if rc:
        raise SupervisorError(f"WIN32_GetSecurityInfo_{rc}")
    try:
        return _acl_state_from_descriptor(advapi32, descriptor)
    finally:
        kernel32.LocalFree(descriptor)


def _change_acl(kernel32: Any, advapi32: Any, path: Path, sid: ctypes.c_void_p,
                *, deny_write: bool) -> tuple[Any, wintypes.HANDLE, dict[str, Any]]:
    """Add one package-SID ACE by handle and retain the exact original descriptor."""
    handle = _open_acl_root(kernel32, path)
    descriptor, dacl = ctypes.c_void_p(), ctypes.c_void_p()
    present, defaulted = wintypes.BOOL(), wintypes.BOOL()
    rc = advapi32.GetSecurityInfo(handle, SE_FILE_OBJECT, DACL_SECURITY_INFORMATION,
                                  None, None, ctypes.byref(dacl), None, ctypes.byref(descriptor))
    if rc:
        kernel32.CloseHandle(handle)
        raise SupervisorError(f"WIN32_GetSecurityInfo_{rc}")
    try:
        _ok(advapi32.GetSecurityDescriptorDacl(descriptor, ctypes.byref(present), ctypes.byref(dacl),
                                               ctypes.byref(defaulted)), "GetSecurityDescriptorDacl")
    except Exception:
        kernel32.LocalFree(descriptor)
        kernel32.CloseHandle(handle)
        raise
    original_acl = _acl_state_from_descriptor(advapi32, descriptor)
    trustee = TRUSTEE(None, 0, 0, 0, ctypes.cast(sid, ctypes.c_void_p))
    rights = FILE_WRITE_ALL if deny_write else FILE_READ_EXECUTE
    entry = EXPLICIT_ACCESS(rights, 3 if deny_write else 1,
                            CONTAINER_INHERIT_ACE | OBJECT_INHERIT_ACE, trustee)
    acl = ctypes.c_void_p()
    rc = advapi32.SetEntriesInAclW(1, ctypes.byref(entry), dacl, ctypes.byref(acl))
    if rc:
        kernel32.LocalFree(descriptor); kernel32.CloseHandle(handle)
        raise SupervisorError(f"WIN32_SetEntriesInAcl_{rc}")
    rc = advapi32.SetSecurityInfo(handle, SE_FILE_OBJECT, DACL_SECURITY_INFORMATION,
                                  None, None, acl, None)
    kernel32.LocalFree(acl)
    if rc:
        kernel32.LocalFree(descriptor); kernel32.CloseHandle(handle)
        raise SupervisorError(f"WIN32_SetSecurityInfo_{rc}")
    try:
        updated_acl = _acl_state_for_handle(kernel32, advapi32, handle)
    except Exception:
        try:
            _restore_acl(kernel32, advapi32, descriptor, handle, original_acl)
        except Exception as restore_exc:
            raise SupervisorError("APPCONTAINER_ACL_CHANGE_AND_RESTORE_UNVERIFIED") from restore_exc
        raise SupervisorError("APPCONTAINER_ACL_CHANGE_READBACK_FAILED") from None
    if updated_acl == original_acl:
        _restore_acl(kernel32, advapi32, descriptor, handle, original_acl)
        raise SupervisorError("APPCONTAINER_ACL_CHANGE_NOT_OBSERVED")
    return descriptor, handle, original_acl


def _restore_acl(kernel32: Any, advapi32: Any, descriptor: Any, handle: Any,
                 expected: dict[str, Any]) -> None:
    dacl, present, defaulted = ctypes.c_void_p(), wintypes.BOOL(), wintypes.BOOL()
    try:
        _ok(advapi32.GetSecurityDescriptorDacl(descriptor, ctypes.byref(present), ctypes.byref(dacl),
                                               ctypes.byref(defaulted)), "RestoreGetDacl")
        flags = DACL_SECURITY_INFORMATION | (DACL_PROTECTED_SECURITY_INFORMATION
            if expected["protected"] else DACL_UNPROTECTED_SECURITY_INFORMATION)
        rc = advapi32.SetSecurityInfo(handle, SE_FILE_OBJECT, flags,
                                      None, None, dacl if present.value else None, None)
        if rc:
            raise SupervisorError(f"WIN32_RestoreAcl_{rc}")
        if _acl_state_for_handle(kernel32, advapi32, handle) != expected:
            raise SupervisorError("APPCONTAINER_ACL_RESTORE_READBACK_MISMATCH")
    finally:
        kernel32.LocalFree(descriptor)
        kernel32.CloseHandle(handle)


def _acl_fingerprint(state: dict[str, Any]) -> str:
    payload = bytes((int(state["present"]), int(state["defaulted"]), int(state["protected"])))
    return hashlib.sha256(payload + state["acl_bytes"]).hexdigest()


def _snapshot_acl_tree(kernel32: Any, advapi32: Any, root: Path, *,
                       deadline: float, remaining_nodes: int) -> dict[str, str]:
    root = _absolute_path_without_reparse(kernel32, root)
    snapshot: dict[str, str] = {}
    stack = [(root, Path("."))]
    while stack:
        if time.monotonic() >= deadline:
            raise SupervisorError("ACL_TREE_AUDIT_TIME_LIMIT")
        directory, relative = stack.pop()
        for path, rel in ((directory, relative),):
            handle = _open_acl_root(kernel32, path)
            try:
                snapshot[str(rel)] = _acl_fingerprint(_acl_state_for_handle(kernel32, advapi32, handle))
            finally:
                kernel32.CloseHandle(handle)
            if len(snapshot) > remaining_nodes:
                raise SupervisorError("ACL_TREE_AUDIT_NODE_LIMIT")
        try:
            with os.scandir(directory) as entries:
                for entry in entries:
                    info = entry.stat(follow_symlinks=False)
                    if (entry.is_symlink()
                            or getattr(info, "st_file_attributes", 0) & FILE_ATTRIBUTE_REPARSE_POINT):
                        raise SupervisorError("ACL_TREE_REPARSE_COMPONENT")
                    if entry.is_dir(follow_symlinks=False):
                        stack.append((Path(entry.path), relative / entry.name))
                    elif entry.is_file(follow_symlinks=False):
                        path = Path(entry.path)
                        handle = _open_acl_root(kernel32, path)
                        try:
                            snapshot[str(relative / entry.name)] = _acl_fingerprint(
                                _acl_state_for_handle(kernel32, advapi32, handle))
                        finally:
                            kernel32.CloseHandle(handle)
                        if len(snapshot) > remaining_nodes:
                            raise SupervisorError("ACL_TREE_AUDIT_NODE_LIMIT")
                    else:
                        raise SupervisorError("ACL_TREE_ENTRY_TYPE_UNSUPPORTED")
        except OSError:
            raise SupervisorError("ACL_TREE_AUDIT_READ_FAILED") from None
    return snapshot


def _snapshot_acl_forest(kernel32: Any, advapi32: Any,
                         roots: list[tuple[str, Path]]) -> dict[str, str]:
    deadline = time.monotonic() + ACL_AUDIT_MAX_SECONDS
    result = {}
    for label, root in roots:
        remaining = ACL_AUDIT_MAX_NODES - len(result)
        if remaining <= 0:
            raise SupervisorError("ACL_TREE_AUDIT_NODE_LIMIT")
        tree = _snapshot_acl_tree(kernel32, advapi32, root, deadline=deadline,
                                  remaining_nodes=remaining)
        result.update({f"{label}/{relative}": digest for relative, digest in tree.items()})
    return result


def _verify_acl_tree_restored(before: dict[str, str], after: dict[str, str]) -> dict[str, Any]:
    if before != after:
        changed = sorted(set(before) ^ set(after) | {key for key in before.keys() & after.keys()
                                                       if before[key] != after[key]})
        raise SupervisorError("APPCONTAINER_DESCENDANT_ACL_RESTORE_UNVERIFIED_" + str(len(changed)))
    return {"node_count": len(before),
            "snapshot_sha256": hashlib.sha256(json.dumps(before, sort_keys=True,
                separators=(",", ":")).encode()).hexdigest()}


def _capability_group_count(buffer: bytes) -> int:
    if len(buffer) < ctypes.sizeof(wintypes.DWORD):
        raise SupervisorError("CHILD_TOKEN_CAPABILITIES_UNVERIFIED")
    return int.from_bytes(buffer[:ctypes.sizeof(wintypes.DWORD)], "little")


def _job_limits_verified(flags: int, active_process_limit: int, job_affinity: int,
                         process_memory: int, job_memory: int, affinity: int) -> bool:
    if any(type(value) is not int for value in
           (flags, active_process_limit, job_affinity, process_memory, job_memory, affinity)):
        return False
    return (flags & JOB_LIMIT_FLAGS == JOB_LIMIT_FLAGS
            and not flags & (JOB_OBJECT_LIMIT_BREAKAWAY_OK | JOB_OBJECT_LIMIT_SILENT_BREAKAWAY_OK)
            and active_process_limit == 1 and job_affinity == affinity
            and process_memory == JOB_MEMORY and job_memory == JOB_MEMORY)


def _validate_child_identity(identity: dict[str, Any]) -> None:
    required = {"appcontainer", "appcontainer_sid_match", "token_capabilities_count", "job_member",
                "job_breakaway", "affinity_mask", "job_limits_verified", "effective_rights_verified",
                "read_path_count", "write_denial_path_count"}
    if (type(identity) is not dict or set(identity) != required
            or identity.get("appcontainer") is not True
            or identity.get("appcontainer_sid_match") is not True
            or type(identity.get("token_capabilities_count")) is not int
            or identity.get("token_capabilities_count") != 0
            or identity.get("job_member") is not True
            or type(identity.get("job_breakaway")) is not bool or identity.get("job_breakaway") is not False
            or type(identity.get("affinity_mask")) is not int or identity.get("affinity_mask") <= 0
            or identity.get("job_limits_verified") is not True
            or identity.get("effective_rights_verified") is not True
            or type(identity.get("read_path_count")) is not int or identity["read_path_count"] <= 0
            or type(identity.get("write_denial_path_count")) is not int
            or identity["write_denial_path_count"] <= 0):
        raise SupervisorError("CHILD_IDENTITY_REPORT_INVALID")


def _verify_effective_rights(plan: dict[str, Any], app_root: Path, deny_paths: list[Path],
                             access_check) -> dict[str, Any]:
    stage_root = ROOT / plan["stage_root"]
    read_paths = [stage_root, Path(plan["runtime"]["root"]),
                  Path(plan["runtime"]["base_root"]), Path(plan["runtime"]["python_executable"]),
                  stage_root / "ml/p02/supervisor_probe_child.py",
                  stage_root / "ml/p02/catboost_experiment.py",
                  stage_root / "ml/p02/experiment_engine.py",
                  *[Path(value) for value in plan["base_runtime_access_files"]]]
    for path in read_paths:
        granted = access_check(path, MAXIMUM_ALLOWED)
        if type(granted) is not int or granted & FILE_READ_EXECUTE != FILE_READ_EXECUTE:
            raise SupervisorError("CHILD_EFFECTIVE_READ_EXECUTE_DENIED")
    for path in read_paths:
        granted = access_check(path, MAXIMUM_ALLOWED)
        if type(granted) is not int or granted & FILE_WRITE_ALL:
            raise SupervisorError("CHILD_EFFECTIVE_WRITE_ALLOWED")
    app_storage_granted = access_check(app_root, MAXIMUM_ALLOWED)
    if type(app_storage_granted) is not int or app_storage_granted & FILE_WRITE_ALL:
        raise SupervisorError("CHILD_APP_STORAGE_WRITE_ALLOWED")
    for path in deny_paths:
        granted = access_check(path, MAXIMUM_ALLOWED)
        if type(granted) is not int or granted & FILE_WRITE_ALL:
            raise SupervisorError("CHILD_DENY_FIXTURE_WRITE_ALLOWED")
    for path in deny_paths:
        granted = access_check(path, MAXIMUM_ALLOWED)
        if type(granted) is not int or granted & FILE_READ_EXECUTE:
            raise SupervisorError("CHILD_DENY_FIXTURE_READ_ALLOWED")
    return {"effective_rights_verified": True, "read_path_count": len(read_paths),
            "write_denial_path_count": len(read_paths) + 1 + len(deny_paths)}


def _access_check_handle(kernel32: Any, advapi32: Any, token: Any, handle: Any, desired: int) -> int:
    owner, group, dacl, descriptor = ctypes.c_void_p(), ctypes.c_void_p(), ctypes.c_void_p(), ctypes.c_void_p()
    security_info = OWNER_SECURITY_INFORMATION | GROUP_SECURITY_INFORMATION | DACL_SECURITY_INFORMATION
    rc = advapi32.GetSecurityInfo(handle, SE_FILE_OBJECT, security_info,
                                  ctypes.byref(owner), ctypes.byref(group), ctypes.byref(dacl),
                                  None, ctypes.byref(descriptor))
    if rc:
        raise SupervisorError(f"WIN32_AccessCheckGetSecurityInfo_{rc}")
    try:
        mapping = GENERIC_MAPPING(0x120089, 0x120116, 0x1200A0, 0x1F01FF)
        privileges = ctypes.create_string_buffer(4096)
        privilege_length = wintypes.DWORD(len(privileges))
        granted, allowed = wintypes.DWORD(), wintypes.BOOL()
        # MAXIMUM_ALLOWED returns the complete allowed mask; a single combined
        # write request would only tell us whether every bit was granted.
        ok = advapi32.AccessCheck(descriptor, token, MAXIMUM_ALLOWED, ctypes.byref(mapping), privileges,
                                  ctypes.byref(privilege_length), ctypes.byref(granted), ctypes.byref(allowed))
        _ok(ok, "AccessCheck")
        if not allowed.value and granted.value:
            raise SupervisorError("WIN32_AccessCheck_INCONSISTENT_RESULT")
        return int(granted.value)
    finally:
        kernel32.LocalFree(descriptor)


def _process_path_access_check(kernel32: Any, advapi32: Any, token: Any,
                               path: Path, desired: int) -> int:
    handle = _open_acl_root(kernel32, path)
    try:
        return _access_check_handle(kernel32, advapi32, token, handle, desired)
    finally:
        kernel32.CloseHandle(handle)


def _verify_identity(kernel32: Any, advapi32: Any, process: Any, job: Any,
                     sid: ctypes.c_void_p, affinity: int, plan: dict[str, Any],
                     app_root: Path, deny_paths: list[Path]) -> dict[str, Any]:
    token = wintypes.HANDLE()
    _ok(advapi32.OpenProcessToken(process, TOKEN_QUERY | TOKEN_DUPLICATE, ctypes.byref(token)), "OpenProcessToken")
    impersonation_token = wintypes.HANDLE()
    try:
        is_app = wintypes.DWORD(); returned = wintypes.DWORD()
        _ok(advapi32.GetTokenInformation(token, TOKEN_IS_APPCONTAINER, ctypes.byref(is_app),
                                          ctypes.sizeof(is_app), ctypes.byref(returned)), "TokenIsAppContainer")
        sid_buffer = ctypes.create_string_buffer(256)
        _ok(advapi32.GetTokenInformation(token, TOKEN_APPCONTAINER_SID, sid_buffer,
                                          len(sid_buffer), ctypes.byref(returned)), "TokenAppContainerSid")
        actual_sid = ctypes.cast(sid_buffer, ctypes.POINTER(APP_SID_INFO)).contents.TokenAppContainer
        if is_app.value != 1 or not advapi32.EqualSid(actual_sid, sid):
            raise SupervisorError("CHILD_APPCONTAINER_TOKEN_MISMATCH")
        capabilities = ctypes.create_string_buffer(4096)
        _ok(advapi32.GetTokenInformation(token, TOKEN_CAPABILITIES, capabilities,
                                          len(capabilities), ctypes.byref(returned)), "TokenCapabilities")
        capability_count = _capability_group_count(capabilities.raw[:returned.value])
        if capability_count != 0:
            raise SupervisorError("CHILD_TOKEN_CAPABILITIES_NOT_EMPTY")
        _ok(advapi32.DuplicateTokenEx(token, TOKEN_QUERY, None, SECURITY_IMPERSONATION,
                                      TOKEN_IMPERSONATION, ctypes.byref(impersonation_token)), "DuplicateTokenEx")
        rights = _verify_effective_rights(plan, app_root, deny_paths,
            lambda path, desired: _process_path_access_check(kernel32, advapi32,
                                                               impersonation_token, path, desired))
    finally:
        if impersonation_token:
            kernel32.CloseHandle(impersonation_token)
        kernel32.CloseHandle(token)
    in_job = wintypes.BOOL()
    _ok(kernel32.IsProcessInJob(process, job, ctypes.byref(in_job)), "IsProcessInJob")
    if not in_job.value:
        raise SupervisorError("CHILD_JOB_MEMBERSHIP_MISMATCH")
    process_mask, system_mask = ctypes.c_size_t(), ctypes.c_size_t()
    _ok(kernel32.GetProcessAffinityMask(process, ctypes.byref(process_mask), ctypes.byref(system_mask)),
        "GetProcessAffinityMask")
    if process_mask.value != affinity:
        raise SupervisorError("CHILD_AFFINITY_MISMATCH")
    job_info = EXTENDED_LIMIT(); returned = wintypes.DWORD()
    _ok(kernel32.QueryInformationJobObject(job, JOB_OBJECT_EXTENDED_LIMIT_INFORMATION,
        ctypes.byref(job_info), ctypes.sizeof(job_info), ctypes.byref(returned)), "QueryJobLimits")
    job_flags = job_info.BasicLimitInformation.LimitFlags
    if not _job_limits_verified(job_flags, job_info.BasicLimitInformation.ActiveProcessLimit,
            job_info.BasicLimitInformation.Affinity, job_info.ProcessMemoryLimit,
            job_info.JobMemoryLimit, affinity):
        raise SupervisorError("CHILD_JOB_LIMITS_MISMATCH")
    identity = {"appcontainer": True, "appcontainer_sid_match": True, "token_capabilities_count": 0,
            "job_member": True, "job_breakaway": False, "affinity_mask": process_mask.value,
            "job_limits_verified": True, **rights}
    _validate_child_identity(identity)
    return identity


def _run_native_fixed_plan(run_id: str, plan: dict[str, Any]) -> dict[str, Any]:
    """Launch fixed children suspended in AppContainer+Job; no caller paths enter this API."""
    _verify_plan_inputs(plan)
    kernel32, advapi32, userenv = _win_dlls()
    if not staging.STAGING_ROOT.is_dir() or REPORT_PATH.exists() or REPORT_PATH.is_symlink():
        raise SupervisorError("R9_STAGE_OR_REPORT_PATH_ALREADY_EXISTS")
    profile_name = f"p02-catboost-{run_id}"
    sid = _profile(userenv, profile_name)
    acl_records: list[tuple[Any, Any, dict[str, Any]]] = []
    report: dict[str, Any] = {"status": "RUNNING_SYNTHETIC_CANARY", "synthetic": True,
                              "run_id": run_id, "results": [], "docker_called": False,
                              "real_data": False, "export_read": False, "database_used": False,
                              "network_allowed": False, "os_probe_executed": False,
                              "acl_restore_verified": False, "acl_tree_restore_verified": False,
                              "profile_cleanup_verified": False}
    app_root: Path | None = None
    acl_roots: list[tuple[str, Path]] = []
    acl_baseline: dict[str, str] | None = None
    network_listener: socket.socket | None = None
    try:
        app_root = _folder(kernel32, advapi32, userenv, sid)
        runtime_root = Path(plan["runtime"]["root"])
        base_root = Path(plan["runtime"]["base_root"])
        acl_roots = [("app-storage", app_root), ("stage", staging.STAGING_ROOT),
                     ("active-runtime", runtime_root), ("base-runtime", base_root)]
        acl_baseline = _snapshot_acl_forest(kernel32, advapi32, acl_roots)
        # Deny write on every imported tree, then grant only the required read/execute.
        acl_records.append(_change_acl(kernel32, advapi32, app_root, sid, deny_write=True))
        for path in (staging.STAGING_ROOT, runtime_root, base_root):
            acl_records.append(_change_acl(kernel32, advapi32, path, sid, deny_write=True))
            acl_records.append(_change_acl(kernel32, advapi32, path, sid, deny_write=False))
        # Positive controls prove the host can read the two synthetic deny files.
        deny_files = {name: staging.CANARY_REPORT.parent / "deny-fixtures" / f"deny-{name}.txt"
                      for name in ("read", "write")}
        before = {name: file_sha256(path) for name, path in deny_files.items()}
        network_listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        network_listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 0)
        network_listener.bind((CONTROLLED_LOOPBACK_HOST, 0))
        network_listener.listen(1)
        network_listener.settimeout(WALL_SECONDS + 1)
        listener_host, loopback_port = network_listener.getsockname()
        if listener_host != CONTROLLED_LOOPBACK_HOST or type(loopback_port) is not int:
            raise SupervisorError("CONTROLLED_LOOPBACK_LISTENER_IDENTITY_MISMATCH")

        _verify_plan_inputs(plan)
        results = []
        for mode in MODES:
            _verify_plan_inputs(plan)
            report["os_probe_executed"] = True
            result = _launch_one(kernel32, advapi32, sid, mode, runtime_root, plan,
                                 app_root=app_root, deny_paths=list(deny_files.values()),
                                 loopback_port=loopback_port if mode == "network" else None)
            _validate_probe_result(mode, result["exit_code"], result["stdout"], result["timed_out"],
                                   expected_loopback_port=loopback_port if mode == "network" else None)
            results.append({"mode": mode, "identity": result["identity"],
                            "exit_code": result["exit_code"], "timed_out": result["timed_out"]})
        after = {name: file_sha256(path) for name, path in deny_files.items()}
        if before != after:
            raise SupervisorError("DENY_FIXTURE_CHANGED")
        report.update({"status": "SYNTHETIC_OS_CANARIES_PASS", "results": results,
                       "deny_fixture_sha256": before, "controlled_loopback_host": listener_host,
                       "controlled_loopback_port": loopback_port, "os_probe_executed": True})
        _verify_plan_inputs(plan)
        report["synthetic_smoke"] = _launch_synthetic_smoke(kernel32, advapi32, sid, runtime_root,
                                                              plan, app_root, list(deny_files.values()))
        _verify_plan_inputs(plan)
        report["status"] = "SYNTHETIC_WIN32_CANARY_PASS"
        return report
    except Exception as exc:
        report["status"] = "SYNTHETIC_WIN32_CANARY_FAILED"
        report["acl_restore_verified"] = False
        setattr(exc, "supervisor_report", report)
        raise
    finally:
        if network_listener is not None:
            network_listener.close()
        restore_error = None
        for descriptor, handle, expected_acl in reversed(acl_records):
            try:
                _restore_acl(kernel32, advapi32, descriptor, handle, expected_acl)
            except Exception as exc:
                restore_error = restore_error or exc
        if acl_baseline is not None and acl_roots:
            try:
                after = _snapshot_acl_forest(kernel32, advapi32, acl_roots)
                report["acl_tree_restore"] = _verify_acl_tree_restored(acl_baseline, after)
                report["acl_tree_restore_verified"] = True
            except Exception as exc:
                restore_error = restore_error or exc
        if not restore_error and acl_baseline is not None:
            report["acl_restore_verified"] = True
        delete_hr = userenv.DeleteAppContainerProfile(profile_name)
        try:
            _free_profile_sid(advapi32, sid)
        except Exception as exc:
            restore_error = restore_error or exc
        if restore_error:
            report["status"] = "SYNTHETIC_WIN32_CANARY_FAILED_CLEANUP_UNVERIFIED"
            error = SupervisorError("APPCONTAINER_ACL_RESTORE_UNVERIFIED")
            setattr(error, "supervisor_report", report)
            raise error from restore_error
        if delete_hr & 0x80000000 or (app_root is not None and app_root.exists()):
            report["profile_cleanup_verified"] = False
            report["status"] = "SYNTHETIC_WIN32_CANARY_FAILED_CLEANUP_UNVERIFIED"
            error = SupervisorError("APPCONTAINER_PROFILE_CLEANUP_UNVERIFIED")
            setattr(error, "supervisor_report", report)
            raise error
        report["profile_cleanup_verified"] = True


def _launch_one(kernel32: Any, advapi32: Any, sid: ctypes.c_void_p, mode: str,
                runtime_root: Path, plan: dict[str, Any], argv: list[str] | None = None, *,
                app_root: Path, deny_paths: list[Path], loopback_port: int | None = None) -> dict[str, Any]:
    if mode not in (*MODES, "synthetic-smoke"):
        raise SupervisorError("SYNTHETIC_MODE_INVALID")
    current_mask, system_mask = ctypes.c_size_t(), ctypes.c_size_t()
    _ok(kernel32.GetProcessAffinityMask(kernel32.GetCurrentProcess(), ctypes.byref(current_mask),
                                         ctypes.byref(system_mask)), "ParentAffinity")
    processors = [1 << bit for bit in range(current_mask.value.bit_length()) if current_mask.value & (1 << bit)]
    if len(processors) < 2:
        raise SupervisorError("TWO_CPU_AFFINITY_UNAVAILABLE")
    affinity = processors[0] | processors[1]
    job = kernel32.CreateJobObjectW(None, None)
    if not job:
        raise SupervisorError(f"WIN32_CreateJobObject_{ctypes.get_last_error()}")
    process_info = PROCESS_INFORMATION()
    attr_list = None
    handles: list[Any] = []
    read_fd: int | None = None
    output = bytearray()
    timed_out = False
    try:
        limit = EXTENDED_LIMIT()
        limit.BasicLimitInformation.LimitFlags = JOB_LIMIT_FLAGS
        limit.BasicLimitInformation.ActiveProcessLimit = 1
        limit.BasicLimitInformation.Affinity = affinity
        limit.ProcessMemoryLimit = JOB_MEMORY
        limit.JobMemoryLimit = JOB_MEMORY
        _ok(kernel32.SetInformationJobObject(job, JOB_OBJECT_EXTENDED_LIMIT_INFORMATION,
             ctypes.byref(limit), ctypes.sizeof(limit)), "SetJobLimits")

        sa = SECURITY_ATTRIBUTES(ctypes.sizeof(SECURITY_ATTRIBUTES), None, True)
        stdin_read, stdin_write = wintypes.HANDLE(), wintypes.HANDLE()
        stdout_read, stdout_write = wintypes.HANDLE(), wintypes.HANDLE()
        _ok(kernel32.CreatePipe(ctypes.byref(stdin_read), ctypes.byref(stdin_write), ctypes.byref(sa), 0), "CreateStdinPipe")
        _ok(kernel32.CreatePipe(ctypes.byref(stdout_read), ctypes.byref(stdout_write), ctypes.byref(sa), 0), "CreateStdoutPipe")
        handles.extend((stdin_read, stdin_write, stdout_read, stdout_write))
        _ok(kernel32.SetHandleInformation(stdin_write, 1, 0), "DisableParentInputInheritance")
        _ok(kernel32.SetHandleInformation(stdout_read, 1, 0), "DisableParentOutputInheritance")
        inherited = (wintypes.HANDLE * 2)(stdin_read.value, stdout_write.value)

        attr_bytes = ctypes.c_size_t()
        kernel32.InitializeProcThreadAttributeList(None, 3, 0, ctypes.byref(attr_bytes))
        attr_list = ctypes.create_string_buffer(attr_bytes.value)
        _ok(kernel32.InitializeProcThreadAttributeList(attr_list, 3, 0, ctypes.byref(attr_bytes)), "InitAttrs")
        capabilities = SECURITY_CAPABILITIES(sid, None, 0, 0)
        job_list = (wintypes.HANDLE * 1)(job)
        attrs = ((PROC_THREAD_ATTRIBUTE_HANDLE_LIST, inherited, ctypes.sizeof(inherited)),
                 (PROC_THREAD_ATTRIBUTE_SECURITY_CAPABILITIES, ctypes.byref(capabilities), ctypes.sizeof(capabilities)),
                 (PROC_THREAD_ATTRIBUTE_JOB_LIST, job_list, ctypes.sizeof(job_list)))
        for attr, value, size in attrs:
            _ok(kernel32.UpdateProcThreadAttribute(attr_list, 0, attr, value, size, None, None), "UpdateProcThreadAttribute")

        startup = STARTUPINFOEXW()
        startup.StartupInfo.cb = ctypes.sizeof(startup)
        startup.StartupInfo.dwFlags = STARTF_USESTDHANDLES
        startup.StartupInfo.hStdInput = stdin_read
        startup.StartupInfo.hStdOutput = stdout_write
        startup.StartupInfo.hStdError = stdout_write
        startup.lpAttributeList = ctypes.cast(attr_list, ctypes.c_void_p)
        child_argv = argv if argv is not None else synthetic_child_argv(mode, loopback_port=loopback_port)
        if child_argv[0] != str(Path(sys.executable).resolve()):
            raise SupervisorError("CHILD_LAUNCHER_PIN_MISMATCH")
        env = {"SystemRoot": os.environ.get("SystemRoot", r"C:\Windows"),
               "WINDIR": os.environ.get("WINDIR", r"C:\Windows"),
               "PATH": str(runtime_root / "DLLs") + ";" + str(runtime_root) + r"\Library\bin;" +
                       os.environ.get("SystemRoot", r"C:\Windows") + r"\System32",
               "P02_SUPERVISOR_STAGE": "SYNTHETIC_R9_OFFLINE_REVIEW_ONLY", "PYTHONNOUSERSITE": "1",
               "PYTHONDONTWRITEBYTECODE": "1", "TEMP": str(staging.STAGING_ROOT),
               "TMP": str(staging.STAGING_ROOT)}
        env_block = ctypes.create_unicode_buffer("\0".join(f"{k}={v}" for k, v in sorted(env.items())) + "\0\0")
        command_line = ctypes.create_unicode_buffer(subprocess.list2cmdline(child_argv))
        _ok(kernel32.CreateProcessW(child_argv[0], command_line, None, None, True,
            CREATE_SUSPENDED | CREATE_UNICODE_ENVIRONMENT | EXTENDED_STARTUPINFO_PRESENT,
            env_block, str(staging.STAGING_ROOT), ctypes.byref(startup), ctypes.byref(process_info)), "CreateProcessW")
        # Verify the actual suspended child before it executes any Python code.
        identity = _verify_identity(kernel32, advapi32, process_info.hProcess, job, sid, affinity,
                                    plan, app_root, deny_paths)
        if kernel32.ResumeThread(process_info.hThread) == 0xFFFFFFFF:
            raise SupervisorError(f"WIN32_ResumeThread_{ctypes.get_last_error()}")
        kernel32.CloseHandle(stdin_read); handles.remove(stdin_read)
        kernel32.CloseHandle(stdin_write); handles.remove(stdin_write)
        kernel32.CloseHandle(stdout_write); handles.remove(stdout_write)

        import msvcrt
        read_fd = msvcrt.open_osfhandle(int(stdout_read.value), os.O_RDONLY | os.O_BINARY)
        handles.remove(stdout_read)  # ownership transferred to the CRT descriptor
        read_handle = wintypes.HANDLE(msvcrt.get_osfhandle(read_fd))
        deadline = time.monotonic() + WALL_SECONDS
        while True:
            available = wintypes.DWORD()
            ok = kernel32.PeekNamedPipe(read_handle, None, 0, None, ctypes.byref(available), None)
            if not ok:
                err = ctypes.get_last_error()
                if err != 109:
                    raise SupervisorError(f"WIN32_PeekNamedPipe_{err}")
            elif available.value:
                remaining = MAX_OUTPUT - len(output)
                chunk = os.read(read_fd, min(available.value, remaining + 1, 65536))
                if len(chunk) > remaining:
                    raise SupervisorError("CHILD_OUTPUT_LIMIT")
                output.extend(chunk)
            state = kernel32.WaitForSingleObject(process_info.hProcess, 0)
            if state == WAIT_OBJECT_0:
                break
            if state != WAIT_TIMEOUT:
                raise SupervisorError(f"WIN32_WaitForChild_{ctypes.get_last_error()}")
            if time.monotonic() >= deadline:
                timed_out = True
                _ok(kernel32.TerminateJobObject(job, 124), "WatchdogTerminateJob")
                if kernel32.WaitForSingleObject(process_info.hProcess, 1000) != WAIT_OBJECT_0:
                    raise SupervisorError("CHILD_EXIT_AFTER_WATCHDOG_UNVERIFIED")
                break
            time.sleep(0.005)
        # Drain only bytes already present; never wait for pipe EOF.
        while True:
            available = wintypes.DWORD()
            if not kernel32.PeekNamedPipe(read_handle, None, 0, None, ctypes.byref(available), None):
                if ctypes.get_last_error() == 109:
                    break
                raise SupervisorError(f"WIN32_PeekNamedPipeDrain_{ctypes.get_last_error()}")
            if not available.value:
                break
            remaining = MAX_OUTPUT - len(output)
            chunk = os.read(read_fd, min(available.value, remaining + 1, 65536))
            if len(chunk) > remaining:
                raise SupervisorError("CHILD_OUTPUT_LIMIT")
            output.extend(chunk)
        exit_code = wintypes.DWORD()
        _ok(kernel32.GetExitCodeProcess(process_info.hProcess, ctypes.byref(exit_code)), "GetExitCodeProcess")
        return {"exit_code": exit_code.value, "stdout": bytes(output), "identity": identity,
                "timed_out": timed_out, "pid": process_info.dwProcessId}
    except Exception as exc:
        if process_info.hProcess and job:
            terminated = bool(kernel32.TerminateJobObject(job, 125))
            stopped = kernel32.WaitForSingleObject(process_info.hProcess, 1000) == WAIT_OBJECT_0
            if not terminated or not stopped:
                setattr(exc, "child_cleanup_unverified", True)
        raise
    finally:
        if attr_list is not None:
            kernel32.DeleteProcThreadAttributeList(attr_list)
        for handle in (process_info.hThread, process_info.hProcess, *handles, job):
            if handle:
                kernel32.CloseHandle(handle)
        if read_fd is not None:
            os.close(read_fd)


def _launch_synthetic_smoke(kernel32: Any, advapi32: Any, sid: ctypes.c_void_p,
                            runtime_root: Path, plan: dict[str, Any], app_root: Path,
                            deny_paths: list[Path]) -> dict[str, Any]:
    stage = staging.STAGING_ROOT
    bootstrap = ("import runpy,sys;sys.path.insert(0," + repr(str(stage)) + ");"
                 "sys.argv=['ml.p02.catboost_experiment','--synthetic-smoke'];"
                 "runpy.run_module('ml.p02.catboost_experiment',run_name='__main__')")
    argv = [str(Path(sys.executable).resolve()), "-B", "-I", "-c", bootstrap]
    launched = _launch_one(kernel32, advapi32, sid, "synthetic-smoke", runtime_root, plan,
                           argv=argv, app_root=app_root, deny_paths=deny_paths)
    if launched.get("timed_out") is not False or type(launched.get("exit_code")) is not int \
            or launched["exit_code"] != 0 or type(launched.get("stdout")) is not bytes:
        raise SupervisorError("SYNTHETIC_SMOKE_NOT_CONFIRMED")
    try:
        report = json.loads(launched["stdout"].decode("utf-8"), object_pairs_hook=_closed_pairs)
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError):
        raise SupervisorError("SYNTHETIC_SMOKE_REPORT_INVALID") from None
    _validate_synthetic_smoke_report(report, plan)
    return {"status": report["status"], "synthetic": True,
            "segment_count": len(report["segments"]), "exit_code": launched["exit_code"],
            "evidence_sha256": hashlib.sha256(launched["stdout"]).hexdigest()}


def _closed_pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("DUPLICATE_JSON_KEY")
        result[key] = value
    return result


def _finite_number(value: Any) -> bool:
    return type(value) in (int, float) and math.isfinite(value)


def _validate_smoke_metrics(value: Any, *, nonnegative: bool = True) -> bool:
    return (type(value) is dict and set(value) == set(SMOKE_METRICS)
            and all(_finite_number(value[name]) and (not nonnegative or value[name] >= 0)
                    for name in SMOKE_METRICS))


def _validate_smoke_bootstrap(value: Any, *, samples: int, evaluation_groups: int) -> bool:
    if (type(value) is not dict or set(value) != {"status", "groups", "resamples", "point_difference", "ci95", "direction"}
            or value.get("status") != "COMPUTED" or type(value.get("groups")) is not int
            or value["groups"] != evaluation_groups or type(value.get("resamples")) is not int
            or value["resamples"] != samples
            or value.get("direction") != "left_minus_right; lower candidate error yields a negative value"
            or not _validate_smoke_metrics(value.get("point_difference"), nonnegative=False)):
        return False
    ci95 = value.get("ci95")
    return (type(ci95) is dict and set(ci95) == set(SMOKE_METRICS)
            and all(type(ci95[key]) is list and len(ci95[key]) == 2
                    and all(_finite_number(point) for point in ci95[key])
                    and ci95[key][0] <= ci95[key][1] for key in SMOKE_METRICS))


def _validate_smoke_support(value: Any) -> bool:
    return (type(value) is dict and value.get("status") == "COMPUTED"
            and all(type(value.get(key)) is int and value[key] > 0
                    for key in ("train_rows", "train_groups", "evaluation_rows", "evaluation_groups"))
            and value["train_groups"] <= value["train_rows"]
            and value["evaluation_groups"] <= value["evaluation_rows"]
            and value["train_groups"] >= 2 and value["evaluation_groups"] >= 2
            and type(value.get("train_numeric_nulls")) is dict
            and set(value["train_numeric_nulls"]) == set(SMOKE_NUMERIC_FEATURES)
            and type(value.get("evaluation_numeric_nulls")) is dict
            and set(value["evaluation_numeric_nulls"]) == set(SMOKE_NUMERIC_FEATURES)
            and all(type(count) is int and count >= 0
                    for counts in (value["train_numeric_nulls"], value["evaluation_numeric_nulls"])
                    for count in counts.values()))


def _validate_synthetic_smoke_report(report: Any, plan: dict[str, Any]) -> None:
    expected_top = {"status", "research_only", "synthetic", "segments", "pooled_metrics",
                    "group_ids_or_row_ids_emitted", "predictions_emitted", "final_holdout_used",
                    "runtime", "bootstrap", "created_utc", "config_version",
                    "experiment_plan_sha256", "input_export_sha256", "execution_grant_reference",
                    "execution_review_sha256", "execution_decision_reference", "execution_decision_sha256",
                    "execution_snapshot_artifacts", "execution_receipt_sha256", "execution_grant_id", "environment"}
    expected_segments = tuple(experiment.engine.SEGMENTS)
    smoke_plan, _, smoke_plan_sha256 = experiment._load_plan_snapshot()
    samples = smoke_plan["synthetic_smoke"]["bootstrap_resamples"]
    if (type(report) is not dict or set(report) != expected_top
            or report.get("status") != "SYNTHETIC_SMOKE_PASS"
            or report.get("research_only") is not True or report.get("synthetic") is not True
            or report.get("pooled_metrics") is not False
            or report.get("group_ids_or_row_ids_emitted") is not False
            or report.get("predictions_emitted") is not False
            or report.get("final_holdout_used") is not False
            or report.get("input_export_sha256") is not None
            or any(report.get(key) is not None for key in
                   ("execution_grant_reference", "execution_review_sha256", "execution_decision_reference",
                    "execution_decision_sha256", "execution_snapshot_artifacts", "execution_receipt_sha256",
                    "execution_grant_id"))
            or report.get("config_version") != smoke_plan["config_version"]
            or report.get("experiment_plan_sha256") != smoke_plan_sha256
            or type(report.get("created_utc")) is not str or not report["created_utc"]
            or type(report.get("runtime")) is not dict
            or report["runtime"].get("scratch_files") is not None
            or report["runtime"].get("scratch_usage_enforced") is not False
            or report["runtime"].get("os_isolation") != "NOT_PROVEN_BY_IN_PROCESS_RUNNER"
            or type(report.get("environment")) is not dict
            or set(report["environment"]) != {"python", "platform", "packages"}
            or type(report["environment"].get("python")) is not str
            or type(report["environment"].get("platform")) is not str
            or type(report["environment"].get("packages")) is not dict
            or set(report["environment"]["packages"]) != {"catboost", "numpy"}
            or type(report["segments"]) is not dict or set(report["segments"]) != set(expected_segments)
            or len(report["segments"]) != len(expected_segments)
            or type(report.get("bootstrap")) is not dict
            or report["bootstrap"] != {"resamples": samples, "seed": smoke_plan["seed"],
                                       "unit": "whole evaluation groups"}):
        raise SupervisorError("SYNTHETIC_SMOKE_REQUIRED_EVIDENCE_MISSING")

    coverage_keys = set(SMOKE_COVERAGE_FIELDS)
    for segment in expected_segments:
        item = report["segments"][segment]
        expected_unit = "sale_total" if segment.endswith("sale") else ("per_day" if "daily" in segment else "per_month")
        if (type(item) is not dict or item.get("target_unit") != expected_unit
                or type(item.get("coverage")) is not dict or set(item["coverage"]) != coverage_keys
                or any(type(item["coverage"][key]) is not int or item["coverage"][key] < 0
                       for key in coverage_keys)
                or item["coverage"]["ordinary_train_groups"] < 2
                or item["coverage"]["ordinary_validation_groups"] < 2
                or item["coverage"]["spatial_train_geo_rows"] < 2
                or item["coverage"]["spatial_holdout_geo_rows"] < 2):
            raise SupervisorError("SYNTHETIC_SMOKE_SEGMENT_COVERAGE_INCOMPLETE_" + segment)
        full, ordinary, spatial = (item.get("ordinary_full_cohort_no_geo"),
                                   item.get("ordinary_matched_geo_pair"),
                                   item.get("spatial_stress_matched_pair"))
        if (not _validate_smoke_support(full) or not _validate_smoke_metrics(full.get("candidate_metrics"))
                or not _validate_smoke_metrics(full.get("baseline_metrics"))
                or not _validate_smoke_bootstrap(full.get("candidate_minus_baseline"), samples=samples,
                                                 evaluation_groups=full.get("evaluation_groups"))):
            raise SupervisorError("SYNTHETIC_SMOKE_FULL_COHORT_EVIDENCE_INCOMPLETE_" + segment)
        subgroups = full.get("geography_missingness_subgroups")
        if (type(subgroups) is not dict or set(subgroups) != {"geo_present", "geo_missing"}
                or any(type(subgroups[name]) is not dict
                       or set(subgroups[name]) != {"status", "evaluation_rows", "evaluation_groups",
                                                   "candidate_metrics", "baseline_metrics", "candidate_minus_baseline"}
                       or subgroups[name].get("status") != "COMPUTED"
                       or type(subgroups[name].get("evaluation_rows")) is not int
                       or subgroups[name]["evaluation_rows"] <= 0
                       or type(subgroups[name].get("evaluation_groups")) is not int
                       or subgroups[name]["evaluation_groups"] < 2
                       or subgroups[name]["evaluation_groups"] > full["evaluation_groups"]
                       or not _validate_smoke_metrics(subgroups[name].get("candidate_metrics"))
                       or not _validate_smoke_metrics(subgroups[name].get("baseline_metrics"))
                       or subgroups[name]["evaluation_groups"] > subgroups[name]["evaluation_rows"]
                       or not _validate_smoke_bootstrap(subgroups[name].get("candidate_minus_baseline"),
                                                        samples=samples,
                                                        evaluation_groups=subgroups[name].get("evaluation_groups"))
                       for name in ("geo_present", "geo_missing"))):
            raise SupervisorError("SYNTHETIC_SMOKE_MISSINGNESS_EVIDENCE_INCOMPLETE_" + segment)
        if sum(subgroups[name]["evaluation_rows"] for name in ("geo_present", "geo_missing")) != full["evaluation_rows"]:
            raise SupervisorError("SYNTHETIC_SMOKE_MISSINGNESS_EVIDENCE_INCOMPLETE_" + segment)
        for cohort in (ordinary, spatial):
            if (not _validate_smoke_support(cohort)
                    or cohort.get("paired_row_keys_equal") is not True
                    or cohort.get("paired_group_sets_equal") is not True
                    or any(not _validate_smoke_metrics(cohort.get(key))
                           for key in ("no_geo_metrics", "geo_metrics", "baseline_metrics"))
                    or any(not _validate_smoke_bootstrap(cohort.get(key), samples=samples,
                                                        evaluation_groups=cohort.get("evaluation_groups"))
                           for key in ("geo_minus_no_geo", "no_geo_minus_baseline", "geo_minus_baseline"))):
                raise SupervisorError("SYNTHETIC_SMOKE_PAIRED_COHORT_EVIDENCE_INCOMPLETE_" + segment)


def _validate_probe_result(mode: str, exit_code: int, output: bytes, timed_out: bool = False, *,
                           expected_loopback_port: int | None = None) -> None:
    if mode not in MODES:
        raise SupervisorError("SYNTHETIC_MODE_INVALID")
    if mode == "sleep":
        if (type(timed_out) is bool and timed_out and type(exit_code) is int
                and exit_code == 124 and type(output) is bytes and not output):
            return
        raise SupervisorError("WATCHDOG_NOT_CONFIRMED")
    if type(timed_out) is not bool or timed_out:
        raise SupervisorError(f"CHILD_TIMEOUT_NOT_ACCEPTED_{mode}")
    if type(exit_code) is not int or exit_code != 0:
        raise SupervisorError(f"CHILD_EXIT_{mode}_{exit_code}")
    if type(output) is not bytes:
        raise SupervisorError(f"CHILD_REPORT_INVALID_{mode}")
    if len(output) > MAX_OUTPUT:
        raise SupervisorError("CHILD_OUTPUT_LIMIT")
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("CHILD_REPORT_DUPLICATE_KEY")
            result[key] = value
        return result
    try:
        item = json.loads(output.decode("utf-8"), object_pairs_hook=pairs)
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError):
        raise SupervisorError(f"CHILD_REPORT_INVALID_{mode}") from None
    if (type(item) is not dict or type(item.get("mode")) is not str or item.get("mode") != mode
            or type(item.get("synthetic")) is not bool or item.get("synthetic") is not True):
        raise SupervisorError(f"CHILD_REPORT_SCHEMA_INVALID_{mode}")
    if mode == "inspect":
        if (set(item) != {"mode", "synthetic", "pid", "cwd_is_stage", "appcontainer", "job", "affinity", "limits"}
                or type(item["pid"]) is not int or item["pid"] <= 0
                or type(item["cwd_is_stage"]) is not bool or item["cwd_is_stage"] is not True
                or any(type(item[key]) is not str or item[key] != "parent_query_required"
                       for key in ("appcontainer", "job", "affinity", "limits"))):
            raise SupervisorError("CHILD_INSPECT_IDENTITY_INVALID")
    if mode in {"deny-read", "deny-write", "child-process"}:
        key = {"deny-read": "read", "deny-write": "write", "child-process": "child_process"}[mode]
        value = item.get(key)
        if (set(item) != {"mode", "synthetic", key} or type(value) is not dict
                or set(value) != {"result", "errno", "winerror"}
                or type(value.get("result")) is not str or value.get("result") != "OS_ERROR"
                or type(value.get("errno")) is not int or value["errno"] <= 0
                or type(value.get("winerror")) is not int or value.get("winerror") != 5):
            raise SupervisorError(f"OS_DENIAL_NOT_CONFIRMED_{mode}")
    elif mode == "memory":
        if (set(item) != {"mode", "synthetic", "memory", "winerror"}
                or type(item.get("memory")) is not str or item.get("memory") != "ALLOCATION_DENIED"
                or type(item.get("winerror")) is not int or item.get("winerror") not in {8, 1455}):
            raise SupervisorError("MEMORY_LIMIT_NOT_CONFIRMED")
    elif mode == "network":
        outcomes = item.get("network")
        if (set(item) != {"mode", "synthetic", "network"} or type(outcomes) is not list
                or len(outcomes) != 1 or type(outcomes[0]) is not dict
                or set(outcomes[0]) != {"host_class", "port", "result", "errno", "winerror"}
                or type(outcomes[0].get("host_class")) is not str
                or outcomes[0].get("host_class") != "CONTROLLED_LOOPBACK"
                or type(expected_loopback_port) is not int
                or type(outcomes[0].get("port")) is not int
                or outcomes[0].get("port") != expected_loopback_port
                or type(outcomes[0].get("result")) is not str
                or outcomes[0].get("result") != "OS_ERROR"
                or type(outcomes[0].get("errno")) is not int or outcomes[0]["errno"] <= 0
                or type(outcomes[0].get("winerror")) is not int
                or outcomes[0].get("winerror") != 10013):
            raise SupervisorError("NETWORK_DENIAL_NOT_CONFIRMED")


def run_synthetic_canary(run_id: str) -> dict[str, Any]:
    """Execute only fixed synthetic children after exact external authorization."""
    plan = _plan()
    _check_approval(run_id, plan)
    if sys.platform != "win32":
        raise SupervisorError("WINDOWS_REQUIRED")
    return _run_native_fixed_plan(run_id, plan)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--plan-only", action="store_true")
    mode.add_argument("--run-synthetic-canary", action="store_true")
    parser.add_argument("--run-id")
    args = parser.parse_args(argv)
    try:
        if args.plan_only:
            print(json.dumps(_plan(), sort_keys=True))
            return 0
        if not args.run_id:
            raise SupervisorError("SYNTHETIC_RUN_ID_INVALID")
        result = run_synthetic_canary(args.run_id)
        try:
            _safe_parent_report(result)
        except (SupervisorError, OSError, ValueError) as exc:
            setattr(exc, "supervisor_report", result)
            raise
        print(json.dumps({"status": result["status"], "report_path": REPORT_PATH.relative_to(ROOT).as_posix()}))
        return 0
    except (SupervisorError, OSError, ValueError) as exc:
        code = str(exc) if re.fullmatch(r"[A-Z0-9_]+", str(exc)) else "SUPERVISOR_REFUSED_OR_FAILED"
        report = getattr(exc, "supervisor_report", {})
        print(json.dumps({"status": "SUPERVISOR_REFUSED_OR_FAILED", "code": code,
                          "run_id": args.run_id, "os_probe_executed": bool(report.get("os_probe_executed", False)),
                          "runtime_status": report.get("status"),
                          "completed_probe_count": len(report.get("results", [])),
                          "acl_restore_verified": report.get("acl_restore_verified"),
                          "profile_cleanup_verified": report.get("profile_cleanup_verified"),
                          "child_cleanup_unverified": bool(getattr(exc, "child_cleanup_unverified", False))},
                         sort_keys=True), file=sys.stderr)
        return 2


def _safe_parent_report(report: dict[str, Any]) -> None:
    raw = json.dumps(report, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8") + b"\n"
    if len(raw) > MAX_REPORT:
        raise SupervisorError("SUPERVISOR_REPORT_LIMIT")
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(REPORT_PATH, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        raise SupervisorError("SUPERVISOR_REPORT_ALREADY_EXISTS") from None
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())


if __name__ == "__main__":
    raise SystemExit(main())
