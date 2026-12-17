"""Offline staging and pin manifest for the synthetic Windows supervisor review.

This command only prepares synthetic fixtures and hashes. It does not create an
AppContainer, Job Object, listener, network connection, or child process.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
from pathlib import PurePosixPath
import re
import stat
import sys
import time
from typing import Any

from ml.p02 import catboost_experiment as experiment

ROOT = Path(__file__).resolve().parents[2]
REVIEW_ROOT = ROOT / "docs/evidence/p02/catboost-experiment/reviews/r9"
STAGING_ROOT = REVIEW_ROOT / "staging/synthetic-canary-001"
CANARY_REPORT = REVIEW_ROOT / "canary-evidence/synthetic-probe.json"
SOURCES = (
    "ml/p02/__init__.py",
    "ml/p02/catboost_experiment.py",
    "ml/p02/experiment_engine.py",
    "ml/p02/catboost_supervisor.py",
    "ml/p02/catboost_win32_supervisor.py",
    "ml/p02/supervisor_probe_child.py",
    "ml/p02/supervisor_probe_fixture.json",
    "scripts/p02_r8_research_export_r5.py",
    "ml/p02/experiment-plan.json",
    "docs/evidence/p02/catboost-experiment/requirements.lock",
    "docs/evidence/p02/catboost-experiment/wheelhouse-manifest.json",
)
MAX_MANIFEST_BYTES = 1024 * 1024
MAX_STAGE_BYTES = 2 * 1024**3
MAX_STAGE_SECONDS = 900
HASH_CHUNK_BYTES = 1024 * 1024
SHA256_RE = re.compile(r"[a-f0-9]{64}\Z")
FILE_ATTRIBUTE_REPARSE_POINT = 0x400


class SupervisorPreparationError(RuntimeError):
    pass


def _sha256(path: Path, *, deadline: float, remaining_bytes: int) -> tuple[str, int]:
    digest = hashlib.sha256()
    total = 0
    try:
        with path.open("rb") as stream:
            before = os.fstat(stream.fileno())
            while True:
                if time.monotonic() >= deadline:
                    raise SupervisorPreparationError("SUPERVISOR_STAGE_TIME_LIMIT")
                chunk = stream.read(min(HASH_CHUNK_BYTES, remaining_bytes - total + 1))
                if not chunk:
                    break
                total += len(chunk)
                if total > remaining_bytes:
                    raise SupervisorPreparationError("SUPERVISOR_STAGE_BYTE_LIMIT")
                digest.update(chunk)
            after = os.fstat(stream.fileno())
    except OSError:
        raise SupervisorPreparationError("SUPERVISOR_SOURCE_READ_FAILED") from None
    if before.st_size != after.st_size or before.st_mtime_ns != after.st_mtime_ns or before.st_size != total:
        raise SupervisorPreparationError("SUPERVISOR_SOURCE_CHANGED_DURING_HASH")
    return digest.hexdigest(), total


def _copy_and_hash(source: Path, target: Path, *, deadline: float,
                   remaining_bytes: int) -> tuple[str, int]:
    digest = hashlib.sha256()
    total = 0
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        with source.open("rb") as reader, target.open("xb") as writer:
            before = os.fstat(reader.fileno())
            while True:
                if time.monotonic() >= deadline:
                    raise SupervisorPreparationError("SUPERVISOR_STAGE_TIME_LIMIT")
                chunk = reader.read(min(HASH_CHUNK_BYTES, remaining_bytes - total + 1))
                if not chunk:
                    break
                total += len(chunk)
                if total > remaining_bytes:
                    raise SupervisorPreparationError("SUPERVISOR_STAGE_BYTE_LIMIT")
                writer.write(chunk)
                digest.update(chunk)
            writer.flush()
            os.fsync(writer.fileno())
            after = os.fstat(reader.fileno())
    except FileExistsError:
        raise SupervisorPreparationError("SUPERVISOR_STAGE_ALREADY_EXISTS") from None
    except OSError:
        raise SupervisorPreparationError("SUPERVISOR_STAGE_COPY_FAILED") from None
    if before.st_size != after.st_size or before.st_mtime_ns != after.st_mtime_ns or before.st_size != total:
        raise SupervisorPreparationError("SUPERVISOR_SOURCE_CHANGED_DURING_COPY")
    return digest.hexdigest(), total


def _safe_write_exclusive(path: Path, raw: bytes) -> None:
    if len(raw) > MAX_MANIFEST_BYTES:
        raise SupervisorPreparationError("SUPERVISOR_MANIFEST_SIZE_LIMIT")
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        raise SupervisorPreparationError("SUPERVISOR_STAGE_ALREADY_EXISTS") from None
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())


def _reject_reparse_components(path: Path) -> Path:
    absolute = Path(os.path.abspath(path))
    current = Path(absolute.anchor)
    for part in absolute.parts[1:]:
        current = current / part
        try:
            info = current.lstat()
        except OSError:
            raise SupervisorPreparationError("SUPERVISOR_PATH_COMPONENT_MISSING") from None
        if (stat.S_ISLNK(info.st_mode)
                or getattr(info, "st_file_attributes", 0) & FILE_ATTRIBUTE_REPARSE_POINT):
            raise SupervisorPreparationError("SUPERVISOR_REPARSE_PATH_FORBIDDEN")
    resolved = absolute.resolve(strict=True)
    if os.path.normcase(str(absolute)) != os.path.normcase(str(resolved)):
        raise SupervisorPreparationError("SUPERVISOR_PATH_RESOLUTION_CHANGED")
    return absolute


def _load_closed_manifest(path: Path) -> dict[str, Any]:
    if path.stat().st_size > MAX_MANIFEST_BYTES:
        raise SupervisorPreparationError("SUPERVISOR_MANIFEST_SIZE_LIMIT")
    def pairs(items):
        value = {}
        for key, item in items:
            if key in value:
                raise ValueError("SUPERVISOR_MANIFEST_DUPLICATE_KEY")
            value[key] = item
        return value
    try:
        value = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=pairs)
    except Exception as exc:
        raise SupervisorPreparationError(str(exc) if str(exc).startswith("SUPERVISOR_")
                                         else "SUPERVISOR_MANIFEST_INVALID") from None
    if type(value) is not dict:
        raise SupervisorPreparationError("SUPERVISOR_MANIFEST_INVALID")
    return value


def verify_staged_package(stage_root: Path | None = None) -> dict[str, Any]:
    """Verify the exact files the canary imports, both in stage and at source."""
    stage_root = _reject_reparse_components(stage_root or STAGING_ROOT)
    expected_files = set(SOURCES)
    manifest_path = stage_root / "stage-manifest.json"
    _reject_reparse_components(manifest_path)
    manifest = _load_closed_manifest(manifest_path)
    records = manifest.get("source_records")
    if (manifest.get("status") != "STAGED_SYNTHETIC_ONLY_NOT_EXECUTED"
            or manifest.get("os_probe_executed") is not False
            or manifest.get("real_data_allowed") is not False
            or manifest.get("stage_root") != stage_root.relative_to(ROOT).as_posix()
            or type(records) is not list or len(records) != len(SOURCES)):
        raise SupervisorPreparationError("SUPERVISOR_STAGE_MANIFEST_SCOPE_MISMATCH")
    by_path = {}
    for record in records:
        if (type(record) is not dict or set(record) != {"path", "sha256", "bytes"}
                or type(record.get("path")) is not str
                or type(record.get("sha256")) is not str
                or not SHA256_RE.fullmatch(record["sha256"])
                or type(record.get("bytes")) is not int or record["bytes"] < 0):
            raise SupervisorPreparationError("SUPERVISOR_STAGE_RECORD_INVALID")
        rel = PurePosixPath(record["path"])
        if (str(rel) != record["path"] or rel.is_absolute()
                or any(part in {"", ".", ".."} for part in rel.parts)
                or record["path"] not in expected_files or record["path"] in by_path):
            raise SupervisorPreparationError("SUPERVISOR_STAGE_RECORD_PATH_INVALID")
        by_path[record["path"]] = record
    if set(by_path) != expected_files:
        raise SupervisorPreparationError("SUPERVISOR_STAGE_SOURCE_SET_MISMATCH")

    expected_dirs = {"."}
    for rel in SOURCES:
        parent = PurePosixPath(rel).parent
        while str(parent) not in {".", ""}:
            expected_dirs.add(str(parent))
            parent = parent.parent
    observed_files, observed_dirs = set(), {"."}
    stack = [(stage_root, PurePosixPath("."))]
    while stack:
        directory, rel_dir = stack.pop()
        try:
            with os.scandir(directory) as entries:
                for entry in entries:
                    rel = (rel_dir / entry.name)
                    path = Path(entry.path)
                    info = entry.stat(follow_symlinks=False)
                    if (entry.is_symlink()
                            or getattr(info, "st_file_attributes", 0) & FILE_ATTRIBUTE_REPARSE_POINT):
                        raise SupervisorPreparationError("SUPERVISOR_REPARSE_PATH_FORBIDDEN")
                    if entry.is_dir(follow_symlinks=False):
                        observed_dirs.add(str(rel))
                        stack.append((path, rel))
                    elif entry.is_file(follow_symlinks=False):
                        observed_files.add(str(rel))
                    else:
                        raise SupervisorPreparationError("SUPERVISOR_STAGE_ENTRY_TYPE_INVALID")
        except OSError:
            raise SupervisorPreparationError("SUPERVISOR_STAGE_READ_FAILED") from None
    if observed_files != expected_files | {"stage-manifest.json"} or observed_dirs != expected_dirs:
        raise SupervisorPreparationError("SUPERVISOR_STAGE_CONTENT_SET_MISMATCH")

    deadline = time.monotonic() + MAX_STAGE_SECONDS
    total = 0
    for relative in SOURCES:
        if time.monotonic() >= deadline:
            raise SupervisorPreparationError("SUPERVISOR_STAGE_TIME_LIMIT")
        record = by_path[relative]
        source = _reject_reparse_components(ROOT / relative)
        staged = _reject_reparse_components(stage_root / relative)
        source_hash, source_bytes = _sha256(source, deadline=deadline,
                                            remaining_bytes=MAX_STAGE_BYTES - total)
        staged_hash, staged_bytes = _sha256(staged, deadline=deadline,
                                            remaining_bytes=MAX_STAGE_BYTES - total)
        if (source_hash != record["sha256"] or staged_hash != record["sha256"]
                or source_bytes != record["bytes"] or staged_bytes != record["bytes"]):
            raise SupervisorPreparationError("SUPERVISOR_STAGE_LIVE_OR_STAGED_BYTES_MISMATCH")
        total += staged_bytes
        if total > MAX_STAGE_BYTES:
            raise SupervisorPreparationError("SUPERVISOR_STAGE_BYTE_LIMIT")
    return {"stage_manifest_sha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
            "source_count": len(SOURCES), "source_bytes": total}


def prepare_synthetic_stage() -> dict[str, Any]:
    stage_started = time.monotonic()
    deadline = stage_started + MAX_STAGE_SECONDS
    deny_root = CANARY_REPORT.parent / "deny-fixtures"
    if (STAGING_ROOT.exists() or STAGING_ROOT.is_symlink() or CANARY_REPORT.exists() or
            CANARY_REPORT.is_symlink() or deny_root.exists() or deny_root.is_symlink()):
        raise SupervisorPreparationError("SUPERVISOR_STAGE_ALREADY_EXISTS")
    source_records = []
    stage_bytes = 0
    for relative in SOURCES:
        if time.monotonic() >= deadline:
            raise SupervisorPreparationError("SUPERVISOR_STAGE_TIME_LIMIT")
        source = ROOT / relative
        if not source.is_file() or source.is_symlink():
            raise SupervisorPreparationError("SUPERVISOR_SOURCE_PIN_MISSING_OR_REPARSE")
        raw_hash, source_bytes = _sha256(source, deadline=deadline,
                                         remaining_bytes=MAX_STAGE_BYTES - stage_bytes)
        target = STAGING_ROOT / relative
        copied_hash, copied_bytes = _copy_and_hash(source, target, deadline=deadline,
                                                   remaining_bytes=MAX_STAGE_BYTES - stage_bytes)
        if copied_hash != raw_hash or copied_bytes != source_bytes:
            raise SupervisorPreparationError("SUPERVISOR_STAGE_COPY_HASH_MISMATCH")
        stage_bytes += source_bytes
        source_records.append({"path": relative, "sha256": raw_hash, "bytes": source_bytes})
    deny_read = deny_root / "deny-read.txt"
    deny_write = deny_root / "deny-write.txt"
    deny_root.mkdir(parents=True, exist_ok=True)
    deny_read.write_text("synthetic read-denial canary only\n", encoding="utf-8")
    deny_write.write_text("synthetic write-denial canary only\n", encoding="utf-8")
    fixture = ROOT / "ml/p02/supervisor_probe_fixture.json"
    fixture_data = json.loads(fixture.read_text(encoding="utf-8"))
    if fixture_data.get("synthetic_only") is not True:
        raise SupervisorPreparationError("SUPERVISOR_FIXTURE_PROVENANCE_INVALID")
    runtime_hash, runtime = experiment._runtime_snapshot()
    report_relative = CANARY_REPORT.relative_to(ROOT).as_posix()
    child = STAGING_ROOT / "ml/p02/supervisor_probe_child.py"
    commands = []
    for mode in ("inspect", "network", "deny-read", "deny-write", "child-process", "sleep", "memory"):
        args = [str(Path(sys.executable).resolve()), "-B", "-I", str(child), "--mode", mode,
                "--stage-root", str(STAGING_ROOT),
                "--deny-read-path", str(deny_read), "--deny-write-path", str(deny_write)]
        if mode == "network":
            args.extend(["--loopback-port", "<parent-created-controlled-loopback-port>"])
        commands.append({"argv": args, "must_run_only_inside_reviewed_appcontainer_job": True})
    smoke_bootstrap = ("import runpy,sys;sys.path.insert(0," + repr(str(STAGING_ROOT)) + ");"
                       "sys.argv=['ml.p02.catboost_experiment','--synthetic-smoke'];"
                       "runpy.run_module('ml.p02.catboost_experiment',run_name='__main__')")
    manifest = {
        "status": "STAGED_SYNTHETIC_ONLY_NOT_EXECUTED",
        "probe_implementation_status": "NATIVE_WIN32_SYNTHETIC_ONLY_RUNNER_IMPLEMENTED_PROBE_NOT_EXECUTED",
        "os_probe_executed": False,
        "real_data_allowed": False,
        "stage_root": STAGING_ROOT.relative_to(ROOT).as_posix(),
        "source_records": source_records,
        "runtime": {**runtime, "snapshot_sha256": runtime_hash},
        "stage_bounds": {"max_bytes": MAX_STAGE_BYTES, "source_bytes": stage_bytes,
                         "max_seconds": MAX_STAGE_SECONDS,
                         "elapsed_seconds": round(time.monotonic() - stage_started, 3)},
        "python_launcher": str(Path(sys.executable).resolve()),
        "python_launcher_sha256": _sha256(Path(sys.executable).resolve(), deadline=deadline,
                                           remaining_bytes=MAX_STAGE_BYTES)[0],
        "fixture_sha256": _sha256(fixture, deadline=deadline,
                                   remaining_bytes=MAX_STAGE_BYTES)[0],
        "deny_canaries": {"read_path": deny_read.relative_to(ROOT).as_posix(),
                           "write_path": deny_write.relative_to(ROOT).as_posix(),
                           "outside_appcontainer_read_allowlist": True,
                           "host_positive_control": "parent must read both unchanged synthetic files before child launch"},
        "report_channel": {"path": report_relative, "max_bytes": 1048576,
                           "parent_created_after_validation": True, "parent_only_write": True,
                           "child_write_allowance": False,
                           "no_other_child_write_paths": True},
        "commands": commands,
        "synthetic_smoke_command": [str(Path(sys.executable).resolve()), "-B", "-I", "-c", smoke_bootstrap],
        "process_creation": {"api": "CreateProcessW with STARTUPINFOEX",
                             "attributes": ["PROC_THREAD_ATTRIBUTE_HANDLE_LIST", "PROC_THREAD_ATTRIBUTE_SECURITY_CAPABILITIES",
                                            "PROC_THREAD_ATTRIBUTE_JOB_LIST"],
                             "appcontainer_capabilities": [], "job_assigned_at_creation": True,
                             "handle_inheritance": "explicit allowlist: stdin, stdout, stderr only",
                             "creation_state": "suspended until token, Job, affinity and limits are queried"},
        "staging_acl": {
            "runtime_and_fixture": "read/execute for exact AppContainer SID; no write ACE",
            "deny_canaries": "host readable; no ACE for child AppContainer SID",
            "report_channel": "parent creates report only after validation; child cannot write report or directory",
            "environment": "clean environment allowlist only; P02_SUPERVISOR_STAGE=SYNTHETIC_R9_OFFLINE_REVIEW_ONLY; PYTHONNOUSERSITE=1; PYTHONDONTWRITEBYTECODE=1",
            "handles": "only bounded stdout/stderr and explicit job handles; no inherited unrelated handles"
        },
        "limits": {"job_memory_bytes": 134217728, "process_memory_bytes": 134217728,
                   "active_process_limit": 1, "affinity_processors": 2,
                   "wall_seconds": 20, "kill_on_job_close": True, "breakaway": False},
        "next_gate": "independent review of exact hashes and explicit Coordinator authorization before any OS probe"
    }
    raw = json.dumps(manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8") + b"\n"
    _safe_write_exclusive(STAGING_ROOT / "stage-manifest.json", raw)
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare-only", action="store_true", required=True)
    args = parser.parse_args(argv)
    try:
        result = prepare_synthetic_stage()
    except (OSError, ValueError, SupervisorPreparationError) as exc:
        print(json.dumps({"status": "SUPERVISOR_PREPARATION_FAILED", "reason": str(exc)}, sort_keys=True),
              file=sys.stderr)
        return 2
    print(json.dumps({"status": result["status"], "os_probe_executed": False,
                      "stage_root": result["stage_root"], "source_count": len(result["source_records"]),
                      "report_channel": result["report_channel"]}, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
