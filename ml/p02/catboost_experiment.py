"""P-02 offline preflight, synthetic smoke, and grant-gated research runner."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import os
import re
import stat
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from scripts import p02_r8_research_export_r5 as export_rules
from ml.p02 import experiment_engine as engine

ROOT = Path(__file__).resolve().parents[2]
PLAN_PATH = ROOT / "ml/p02/experiment-plan.json"
SEGMENTS = engine.SEGMENTS
FEATURES = engine.NUMERIC_FEATURES
HEX64 = re.compile(r"^[0-9a-f]{64}$")
TOKEN24 = re.compile(r"^[0-9a-f]{24}$")
MAX_INPUT_BYTES = 64 * 1024 * 1024
MAX_REPORT_BYTES = 1024 * 1024
MAX_PLAN_BYTES = 1024 * 1024
# Current pinned Python runtime measured 43,150 regular files across sys.prefix
# and sys.base_prefix; retain a finite margin while failing closed above 50,000.
MAX_RUNTIME_FILES = 60000
MAX_RUNTIME_BYTES = 3 * 1024**3
MAX_RUNTIME_HASH_SECONDS = 600
TRUSTED_ADMISSION_ROOT = Path(r"C:\ProgramData\Scrapping999\P02\CatBoostAdmission")
TRUSTED_ADMISSION_ANCHOR = Path(r"C:\ProgramData")
TRUSTED_GRANT_PATH = TRUSTED_ADMISSION_ROOT / "pending-grant.json"
TRUSTED_CONSUMED_PATH = TRUSTED_ADMISSION_ROOT / "consumed-grants"
EXPECTED_GRANT_LIMITS = {"cpu": 2, "ram_gib": 8, "scratch_gib": 2, "wall_hours": 2,
                         "workers": 1, "network": False, "database": False, "final_holdout": False}


class PreflightError(ValueError):
    pass


def _read_json(path: Path, max_bytes: int, *, deadline: float | None = None) -> tuple[Any, bytes]:
    chunks = []
    total = 0
    try:
        with path.open("rb") as stream:
            while total <= max_bytes:
                if deadline is not None and time.monotonic() >= deadline:
                    raise PreflightError("WALL_TIME_LIMIT")
                chunk = stream.read(min(1024 * 1024, max_bytes + 1 - total))
                if not chunk:
                    break
                chunks.append(chunk)
                total += len(chunk)
    except OSError:
        raise PreflightError("INPUT_FILE_READ_FAILED") from None
    if total > max_bytes:
        raise PreflightError("INPUT_SIZE_LIMIT")
    raw = b"".join(chunks)
    try:
        return json.loads(raw), raw
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise PreflightError(f"invalid JSON: {exc}") from None


def load_validated_export(export_path: Path, receipt_path: Path, expected_export_sha256: str,
                          expected_receipt_sha256: str, expected_key_fingerprint_sha256: str,
                          *, deadline: float | None = None
                          ) -> tuple[dict[str, Any], str, str]:
    for value, name in ((expected_export_sha256, "export SHA-256"),
                        (expected_receipt_sha256, "receipt SHA-256"),
                        (expected_key_fingerprint_sha256, "key fingerprint SHA-256")):
        if not HEX64.fullmatch(value):
            raise PreflightError(f"{name} must be lowercase 64-character hex")
    document, raw = _read_json(export_path, MAX_INPUT_BYTES, deadline=deadline)
    if deadline is not None and time.monotonic() >= deadline:
        raise PreflightError("WALL_TIME_LIMIT")
    receipt, receipt_raw = _read_json(receipt_path, 1024 * 1024, deadline=deadline)
    actual_hash = hashlib.sha256(raw).hexdigest()
    if hashlib.sha256(receipt_raw).hexdigest() != expected_receipt_sha256:
        raise PreflightError("receipt bytes do not match the independently supplied expected SHA-256")
    if actual_hash != expected_export_sha256:
        raise PreflightError("export bytes do not match the independently supplied expected SHA-256")
    if not isinstance(receipt, dict):
        raise PreflightError("receipt must be a JSON object")
    if receipt.get("output_sha256") != actual_hash:
        raise PreflightError("receipt output_sha256 does not match export bytes")
    fingerprint = receipt.get("key_fingerprint_sha256")
    if fingerprint != expected_key_fingerprint_sha256 or not isinstance(fingerprint, str) or not HEX64.fullmatch(fingerprint):
        raise PreflightError("receipt key fingerprint does not match the independently supplied fingerprint")
    if receipt.get("final_holdout_rows_exported") is not False:
        raise PreflightError("receipt must explicitly confirm no final holdout rows were exported")
    if deadline is not None and time.monotonic() >= deadline:
        raise PreflightError("WALL_TIME_LIMIT")
    try:
        export_rules.validate_research_export(document)
    except (export_rules.ExportRuleError, TypeError, ValueError) as exc:
        raise PreflightError(f"R7 closed-schema validation failed: {exc}") from None
    if deadline is not None and time.monotonic() >= deadline:
        raise PreflightError("WALL_TIME_LIMIT")
    return document, actual_hash, fingerprint


def preflight(export_path: Path, receipt_path: Path, expected_export_sha256: str,
              expected_receipt_sha256: str, expected_key_fingerprint_sha256: str) -> dict[str, Any]:
    deadline = time.monotonic() + 7200
    document, actual_hash, fingerprint = load_validated_export(
        export_path, receipt_path, expected_export_sha256, expected_receipt_sha256,
        expected_key_fingerprint_sha256, deadline=deadline)
    rows = document["primary_rows"]
    counts = {segment: {"rows": 0, "train": 0, "validation": 0,
                        "spatial_train": 0, "spatial_holdout": 0,
                        "groups": 0, "geo_rows": 0, "missing_geo_rows": 0}
              for segment in SEGMENTS}
    groups: dict[str, set[str]] = {segment: set() for segment in SEGMENTS}
    for row in rows:
        segment = row["segment"]
        item = counts[segment]
        item["rows"] += 1
        groups[segment].add(row["group_key"])
        if row["split"] in {"train", "validation"}:
            item[row["split"]] += 1
        if row["spatial_split"] in {"spatial_train", "spatial_holdout"}:
            item[row["spatial_split"]] += 1
        item["geo_rows" if row["spatial_cell"] is not None else "missing_geo_rows"] += 1
    for segment in SEGMENTS:
        counts[segment]["groups"] = len(groups[segment])
    return {
        "status": "PREFLIGHT_VALIDATED_NO_TRAINING",
        "research_mode": document["research_mode"],
        "review_status_policy": "UNKNOWN_LEGACY_RESEARCH_ONLY_PER_OWNER_DECISION_2026-11-05",
        "export_sha256": actual_hash,
        "key_fingerprint_sha256": fingerprint,
        "final_holdout_rows_exported": False,
        "sensitivity_rows_excluded_from_primary": len(document["provisional_singleton_sensitivity_rows"]),
        "counts_by_segment": counts,
        "numeric_predictors": list(FEATURES),
        "geographic_predictor": "spatial_cell (only in matched, non-null geography pair)",
        "metadata_never_predictors": ["row_key", "group_key", "split", "spatial_split", "target", "label_provenance", "review_status"],
        "training": False,
        "ids_or_predictions_emitted": False,
    }


def research_provenance(document: dict[str, Any]) -> dict[str, Any]:
    rows_by_class: dict[str, int] = {}
    groups_by_class: dict[str, set[str]] = {}
    for row in document["primary_rows"]:
        evidence = row["group_evidence_class"]
        rows_by_class[evidence] = rows_by_class.get(evidence, 0) + 1
        groups_by_class.setdefault(evidence, set()).add(row["group_key"])
    sensitivity_rows = document["provisional_singleton_sensitivity_rows"]
    return {
        "research_mode": document["research_mode"],
        "review_status_policy": "UNKNOWN_LEGACY_RESEARCH_ONLY_PER_OWNER_DECISION_2026-11-05",
        "candidate_group_provenance": {
            evidence: {"rows": rows_by_class[evidence], "groups": len(groups)}
            for evidence, groups in sorted(groups_by_class.items())
        },
        "sensitivity_rows_excluded_from_fit": len(sensitivity_rows),
        "sensitivity_groups_excluded_from_fit": len({row["group_key"] for row in sensitivity_rows}),
    }


def _load_plan_snapshot() -> tuple[dict[str, Any], bytes, str]:
    try:
        plan, raw = _read_json(PLAN_PATH, MAX_PLAN_BYTES)
    except PreflightError as exc:
        if str(exc) == "INPUT_SIZE_LIMIT":
            raise PreflightError("EXPERIMENT_PLAN_SIZE_LIMIT") from None
        raise PreflightError("EXPERIMENT_PLAN_INVALID") from None
    if plan.get("status") != "READY_FOR_EXPERIMENT_REVIEW":
        raise PreflightError("EXPERIMENT_PLAN_NOT_REVIEWABLE")
    return plan, raw, hashlib.sha256(raw).hexdigest()


def _load_plan() -> dict[str, Any]:
    return _load_plan_snapshot()[0]


ARTIFACT_PATHS = (
    "ml/p02/catboost_experiment.py", "ml/p02/experiment_engine.py",
    "ml/p02/catboost_supervisor.py", "ml/p02/supervisor_probe_child.py",
    "ml/p02/supervisor_probe_fixture.json",
    "scripts/p02_r8_research_export_r5.py",
    "docs/evidence/p02/catboost-experiment/requirements.lock",
    "docs/evidence/p02/catboost-experiment/wheelhouse-manifest.json",
    "docs/evidence/p02/catboost-experiment/supervisor-review-plan.md",
    "docs/evidence/p02/catboost-experiment/supervisor-review-plan.json",
    "docs/evidence/p02/catboost-experiment/reviews/r3/staging/synthetic-canary-001/stage-manifest.json",
    "docs/evidence/p02/catboost-experiment/reviews/r3/canary-evidence/synthetic-probe.json",
)


def _artifact_snapshot_sha256(plan_sha256: str) -> dict[str, str]:
    result = {relative: hashlib.sha256((ROOT / relative).read_bytes()).hexdigest()
              for relative in ARTIFACT_PATHS}
    result["ml/p02/experiment-plan.json"] = plan_sha256
    return dict(sorted(result.items()))


def _hash_file_bounded(path: Path, deadline: float, *, remaining_bytes: int) -> tuple[str, int]:
    digest = hashlib.sha256()
    total = 0
    try:
        with path.open("rb") as stream:
            before = os.fstat(stream.fileno())
            while True:
                if time.monotonic() >= deadline:
                    raise PreflightError("RUNTIME_SNAPSHOT_TIME_LIMIT")
                chunk = stream.read(min(1024 * 1024, remaining_bytes - total + 1))
                if not chunk:
                    break
                total += len(chunk)
                if total > remaining_bytes:
                    raise PreflightError("RUNTIME_SNAPSHOT_LIMIT")
                digest.update(chunk)
            after = os.fstat(stream.fileno())
    except OSError:
        raise PreflightError("RUNTIME_SNAPSHOT_READ_FAILED") from None
    if (before.st_size != after.st_size or before.st_mtime_ns != after.st_mtime_ns
            or total != before.st_size):
        raise PreflightError("RUNTIME_CHANGED_DURING_SNAPSHOT")
    return digest.hexdigest(), total


def _runtime_snapshot() -> tuple[str, dict[str, Any]]:
    """Hash active and base Python runtimes, with bounded traversal and reads."""
    deadline = time.monotonic() + MAX_RUNTIME_HASH_SECONDS
    root = Path(sys.prefix).resolve(strict=True)
    base_root = Path(sys.base_prefix).resolve(strict=True)
    executable = Path(sys.executable).resolve(strict=True)
    if root not in executable.parents:
        raise PreflightError("RUNTIME_EXECUTABLE_OUTSIDE_PINNED_ROOT")
    files: dict[str, Path] = {"<python-executable>": executable}
    roots = [("active", root), ("base", base_root)]
    visited: set[str] = set()
    for label, runtime_root in roots:
        if str(runtime_root).casefold() in visited:
            continue
        visited.add(str(runtime_root).casefold())
        stack = [runtime_root]
        while stack:
            if time.monotonic() >= deadline:
                raise PreflightError("RUNTIME_SNAPSHOT_TIME_LIMIT")
            directory = stack.pop()
            try:
                with os.scandir(directory) as entries:
                    for entry in entries:
                        if time.monotonic() >= deadline:
                            raise PreflightError("RUNTIME_SNAPSHOT_TIME_LIMIT")
                        if entry.is_symlink():
                            raise PreflightError("RUNTIME_REPARSE_PATH_FORBIDDEN")
                        attrs = getattr(entry.stat(follow_symlinks=False), "st_file_attributes", 0)
                        if attrs & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0):
                            raise PreflightError("RUNTIME_REPARSE_PATH_FORBIDDEN")
                        if entry.is_dir(follow_symlinks=False):
                            stack.append(Path(entry.path))
                        elif entry.is_file(follow_symlinks=False):
                            path = Path(entry.path)
                            resolved = path.resolve(strict=True)
                            if runtime_root not in resolved.parents:
                                raise PreflightError("RUNTIME_PATH_ESCAPES_PINNED_ROOT")
                            if path == executable:
                                continue
                            relative = f"{label}/{path.relative_to(runtime_root).as_posix()}"
                            if relative in files:
                                raise PreflightError("RUNTIME_SNAPSHOT_PATH_COLLISION")
                            if len(files) >= MAX_RUNTIME_FILES:
                                raise PreflightError("RUNTIME_SNAPSHOT_LIMIT")
                            files[relative] = path
            except OSError:
                raise PreflightError("RUNTIME_SNAPSHOT_READ_FAILED") from None
    if len(files) > MAX_RUNTIME_FILES:
        raise PreflightError("RUNTIME_SNAPSHOT_LIMIT")
    per_file: dict[str, str] = {}
    total = 0
    for name, path in sorted(files.items()):
        file_hash, file_bytes = _hash_file_bounded(path, deadline, remaining_bytes=MAX_RUNTIME_BYTES - total)
        total += file_bytes
        if total > MAX_RUNTIME_BYTES:
            raise PreflightError("RUNTIME_SNAPSHOT_LIMIT")
        per_file[name] = file_hash
    digest = hashlib.sha256()
    for name, file_hash in sorted(per_file.items()):
        digest.update(name.encode("utf-8") + b"\0" + file_hash.encode("ascii") + b"\n")
    return digest.hexdigest(), {"root": str(root), "base_root": str(base_root),
                                "python_executable": str(executable),
                                "file_count": len(files), "total_bytes": total}


def _verify_trusted_admission_acl() -> None:
    """Require the owner-provisioned Windows trust store and append-only reservation ACL."""
    if os.name != "nt":
        raise PreflightError("TRUSTED_ADMISSION_STORE_UNAVAILABLE")
    root = TRUSTED_ADMISSION_ROOT
    grant = TRUSTED_GRANT_PATH
    consumed = TRUSTED_CONSUMED_PATH
    anchor = TRUSTED_ADMISSION_ANCHOR
    if (grant != root / "pending-grant.json" or consumed != root / "consumed-grants"
            or anchor.resolve(strict=True) not in root.resolve(strict=True).parents):
        raise PreflightError("TRUSTED_ADMISSION_PATH_CONTRACT_MISMATCH")
    for path in (root, grant, consumed):
        current = path
        while True:
            try:
                info = current.lstat()
            except OSError:
                raise PreflightError("TRUSTED_ADMISSION_STORE_UNAVAILABLE") from None
            if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0):
                raise PreflightError("TRUSTED_ADMISSION_STORE_REPARSE_FORBIDDEN")
            if current == anchor:
                break
            if anchor not in current.parents:
                raise PreflightError("TRUSTED_ADMISSION_PATH_CONTRACT_MISMATCH")
            current = current.parent
    script = r"""
$ErrorActionPreference='Stop'
$sid=[Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$paths=@($args)
$out=@()
foreach($p in $paths){
  $a=Get-Acl -LiteralPath $p
  $rules=@($a.GetAccessRules($true,$true,[Security.Principal.SecurityIdentifier]) | ForEach-Object {
    [pscustomobject]@{ sid=$_.IdentityReference.Value; allow=($_.AccessControlType -eq [Security.AccessControl.AccessControlType]::Allow); rights=[int]$_.FileSystemRights; inherited=$_.IsInherited }
  })
  $out += [pscustomobject]@{ path=$p; owner=([Security.Principal.NTAccount]$a.Owner).Translate([Security.Principal.SecurityIdentifier]).Value; protected=$a.AreAccessRulesProtected; rules=$rules }
}
[pscustomobject]@{ caller=$sid; paths=$out } | ConvertTo-Json -Depth 8 -Compress
"""
    try:
        result = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script,
                                 str(root), str(grant), str(consumed)], capture_output=True,
                                timeout=10, check=False, text=True, encoding="utf-8")
        record = json.loads(result.stdout) if result.returncode == 0 else None
    except Exception:
        record = None
    if not isinstance(record, dict) or not isinstance(record.get("paths"), list) or len(record["paths"]) != 3:
        raise PreflightError("TRUSTED_ADMISSION_ACL_UNVERIFIED")
    caller = record.get("caller")
    system_sid, admins_sid = "S-1-5-18", "S-1-5-32-544"
    full_control = 0x1F01FF
    caller_rights = (0x200A9, 0x200A9, 0x200AB)  # traverse/read, read, traverse/read/create-file
    expected_paths = [str(root), str(grant), str(consumed)]
    for index, item in enumerate(record["paths"]):
        if (item.get("path") != expected_paths[index] or item.get("owner") not in {system_sid, admins_sid}
                or item.get("protected") is not True or not isinstance(item.get("rules"), list)):
            raise PreflightError("TRUSTED_ADMISSION_ACL_UNVERIFIED")
        allowed_sids = {system_sid, admins_sid, caller}
        if any(not rule.get("allow") or rule.get("sid") not in allowed_sids or rule.get("inherited")
               for rule in item["rules"]):
            raise PreflightError("TRUSTED_ADMISSION_ACL_UNVERIFIED")
        caller_rules = [rule for rule in item["rules"] if rule.get("sid") == caller]
        privileged_rules = [rule for rule in item["rules"] if rule.get("sid") in {system_sid, admins_sid}]
        if (len(caller_rules) != 1 or int(caller_rules[0].get("rights", -1)) != caller_rights[index]
                or not privileged_rules or any(int(rule.get("rights", -1)) != full_control
                                               for rule in privileged_rules)):
            raise PreflightError("TRUSTED_ADMISSION_ACL_UNVERIFIED")
        if index == 2 and caller_rights[index] & (0x10000 | 0x40):
            raise PreflightError("TRUSTED_RESERVATION_NOT_APPEND_ONLY")


def _environment_pins() -> dict[str, str]:
    versions = {name: importlib.metadata.version(name) for name in ("catboost", "numpy")}
    return {"python": sys.version.split()[0], **versions}


def _read_review_artifacts(reference: str, expected_hash: str, decision_reference: str,
                           decision_hash: str, expected_artifacts: dict[str, str]) -> None:
    review_root = (ROOT / "docs/governance-reviews").resolve()
    review_path = (ROOT / reference).resolve()
    decision_path = (ROOT / decision_reference).resolve()
    if (review_path.parent != review_root or review_path.suffix.lower() != ".md"
            or not review_path.is_file() or review_path.stat().st_size > 1024 * 1024):
        raise PreflightError("EXECUTION_REVIEW_REFERENCE_INVALID")
    review_bytes = review_path.read_bytes()
    if hashlib.sha256(review_bytes).hexdigest() != expected_hash:
        raise PreflightError("EXECUTION_REVIEW_HASH_MISMATCH")
    review_text = review_bytes.decode("utf-8", "strict")
    verdict_lines = [line.strip() for line in review_text.splitlines()
                     if re.match(r"^\s*(?:\*\*)?VERDICT\s*:", line, re.IGNORECASE)]
    if (len(verdict_lines) != 1
            or not re.fullmatch(r"(?:\*\*)?VERDICT: APPROVE(?:\*\*)?", verdict_lines[0])):
        raise PreflightError("EXECUTION_REVIEW_NOT_APPROVED")
    if (decision_path.parent != review_root or decision_path.suffix.lower() != ".json"
            or not decision_path.is_file() or decision_path.stat().st_size > 1024 * 1024):
        raise PreflightError("EXECUTION_DECISION_REFERENCE_INVALID")
    decision_bytes = decision_path.read_bytes()
    if hashlib.sha256(decision_bytes).hexdigest() != decision_hash:
        raise PreflightError("EXECUTION_DECISION_HASH_MISMATCH")
    try:
        decision = json.loads(decision_bytes)
    except json.JSONDecodeError:
        raise PreflightError("EXECUTION_DECISION_INVALID") from None
    expected_decision = {"verdict": "APPROVE", "scope": "P02_CATBOOST_R8_RESEARCH_ONLY",
                         "review_reference": reference, "review_sha256": expected_hash,
                         "artifact_sha256": expected_artifacts}
    if decision != expected_decision:
        raise PreflightError("EXECUTION_DECISION_SNAPSHOT_MISMATCH")


def _verify_real_export_location(export_path: Path, receipt_path: Path) -> None:
    expected_root = (ROOT / "runtime/exports/p02-r8").resolve(strict=True)
    try:
        export_resolved = export_path.resolve(strict=True)
        receipt_resolved = receipt_path.resolve(strict=True)
    except OSError:
        raise PreflightError("REAL_EXPORT_OR_RECEIPT_NOT_FOUND") from None
    if (export_resolved.name != "research-export.json" or receipt_resolved.name != "manifest.json"
            or export_resolved.parent != receipt_resolved.parent
            or export_resolved.parent.parent != expected_root
            or not TOKEN24.fullmatch(export_resolved.parent.name)):
        raise PreflightError("REAL_EXPORT_PATH_OUTSIDE_APPROVED_R8_RUN_DIRECTORY")


def _verify_execution_grant(*, expected_export_sha256: str,
                            expected_receipt_sha256: str, expected_key_fingerprint_sha256: str,
                            plan_sha256: str, expected_export_path: Path,
                            expected_receipt_path: Path, expected_report_path: Path) -> tuple[dict[str, Any], str]:
    _verify_trusted_admission_acl()
    grant, grant_bytes = _read_json(TRUSTED_GRANT_PATH, 256 * 1024)
    if not isinstance(grant, dict):
        raise PreflightError("EXECUTION_GRANT_INVALID")
    required = {"status", "decision", "scope", "experiment_plan_sha256", "export_sha256", "receipt_sha256",
                "key_fingerprint_sha256", "limits", "review_reference", "review_sha256",
                "review_decision_reference", "review_decision_sha256", "artifact_sha256",
                "environment", "issued_utc", "expires_utc", "grant_id", "run_id", "export_path",
                "receipt_path", "report_path", "launcher_path", "launcher_sha256",
                "runtime_root", "runtime_snapshot_sha256"}
    expected_artifacts = _artifact_snapshot_sha256(plan_sha256)
    runtime_hash, runtime = _runtime_snapshot()
    launcher_path = str(Path(sys.executable).resolve(strict=True))
    launcher_hash, _ = _hash_file_bounded(Path(launcher_path), time.monotonic() + 30,
                                          remaining_bytes=MAX_RUNTIME_BYTES)
    expected_paths = {
        "export_path": str(expected_export_path.resolve(strict=True)),
        "receipt_path": str(expected_receipt_path.resolve(strict=True)),
        "report_path": str(expected_report_path.resolve()),
    }
    _verify_real_export_location(expected_export_path, expected_receipt_path)
    allowed_report_root = (ROOT / "docs/evidence/p02/catboost-experiment/reports").resolve()
    if Path(expected_paths["report_path"]).parent != allowed_report_root:
        raise PreflightError("REPORT_PATH_OUTSIDE_EXPERIMENT_EVIDENCE")
    if set(grant) != required:
        raise PreflightError("EXECUTION_GRANT_SCHEMA_MISMATCH")
    if (grant["status"] != "AUTHORIZED" or grant["decision"] != "APPROVE"
            or grant["scope"] != "P02_CATBOOST_R8_RESEARCH_ONLY"
            or grant["experiment_plan_sha256"] != plan_sha256
            or grant["export_sha256"] != expected_export_sha256
            or grant["receipt_sha256"] != expected_receipt_sha256
            or grant["key_fingerprint_sha256"] != expected_key_fingerprint_sha256
            or grant["limits"] != EXPECTED_GRANT_LIMITS
            or not isinstance(grant["review_reference"], str) or not grant["review_reference"].startswith("docs/governance-reviews/")
            or not isinstance(grant["review_sha256"], str) or not HEX64.fullmatch(grant["review_sha256"])
            or not isinstance(grant["review_decision_reference"], str)
            or not grant["review_decision_reference"].startswith("docs/governance-reviews/")
            or not isinstance(grant["review_decision_sha256"], str)
            or not HEX64.fullmatch(grant["review_decision_sha256"])
            or grant["artifact_sha256"] != expected_artifacts
            or grant["environment"] != _environment_pins()
            or grant["run_id"] != grant["grant_id"]
            or not TOKEN24.fullmatch(grant["run_id"])
            or any(grant.get(key) != value for key, value in expected_paths.items())
            or Path(grant["export_path"]).parent != Path(grant["receipt_path"]).parent
            or Path(grant["export_path"]).parent.name != grant["run_id"]
            or Path(grant["report_path"]).name != f"catboost-{grant['run_id']}.json"
            or grant["launcher_path"] != launcher_path
            or grant["launcher_sha256"] != launcher_hash
            or grant["runtime_root"] != runtime["root"]
            or grant["runtime_snapshot_sha256"] != runtime_hash
            or not isinstance(grant["issued_utc"], str) or not isinstance(grant["expires_utc"], str)
            or not isinstance(grant["grant_id"], str) or not TOKEN24.fullmatch(grant["grant_id"])):
        raise PreflightError("EXECUTION_GRANT_SCOPE_OR_PIN_MISMATCH")
    _read_review_artifacts(grant["review_reference"], grant["review_sha256"],
                           grant["review_decision_reference"], grant["review_decision_sha256"],
                           expected_artifacts)
    try:
        issued = datetime.fromisoformat(grant["issued_utc"].replace("Z", "+00:00"))
        expires = datetime.fromisoformat(grant["expires_utc"].replace("Z", "+00:00"))
    except (TypeError, ValueError):
        raise PreflightError("EXECUTION_GRANT_TIMESTAMPS_INVALID") from None
    now = datetime.now(timezone.utc)
    if issued.tzinfo is None or expires.tzinfo is None or issued > now or expires <= now:
        raise PreflightError("EXECUTION_GRANT_EXPIRED_OR_NOT_YET_VALID")
    return grant, hashlib.sha256(grant_bytes).hexdigest()


def _reserve_one_use_grant(grant: dict[str, Any], grant_sha256: str) -> Path:
    _verify_trusted_admission_acl()
    current_grant, current_grant_bytes = _read_json(TRUSTED_GRANT_PATH, 256 * 1024)
    if (not isinstance(current_grant, dict) or current_grant != grant
            or grant.get("grant_id") != grant.get("run_id")
            or grant_sha256 != hashlib.sha256(current_grant_bytes).hexdigest()):
        raise PreflightError("TRUSTED_GRANT_CHANGED_BEFORE_RESERVATION")
    consumed = TRUSTED_CONSUMED_PATH
    marker = consumed / f"{grant['grant_id']}.json"
    try:
        # Existence is the one-use fact. The protected directory permits create-only
        # for the caller and denies delete-child, so a caller cannot reset the grant.
        fd = os.open(marker, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o400)
    except FileExistsError:
        raise PreflightError("EXECUTION_GRANT_ALREADY_CONSUMED") from None
    with os.fdopen(fd, "wb") as stream:
        stream.write(b"RESERVED\n")
        stream.flush(); os.fsync(stream.fileno())
    return marker


def _model_config(plan: dict[str, Any], *, smoke: bool) -> dict[str, Any]:
    model = dict(plan["model_proposal"]["configuration"])
    if smoke:
        model["iterations"] = plan["synthetic_smoke"]["iterations"]
    return model


def _stamp_result(report: dict[str, Any], *, plan: dict[str, Any], plan_sha256: str,
                  input_sha256: str | None, grant: dict[str, Any] | None,
                  provenance: dict[str, Any] | None = None) -> dict[str, Any]:
    packages = {}
    for name in ("catboost", "numpy"):
        try:
            packages[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            packages[name] = "NOT_INSTALLED"
    report.update({"created_utc": datetime.now(timezone.utc).isoformat(),
                   "config_version": plan["config_version"],
                   "experiment_plan_sha256": plan_sha256,
                   "input_export_sha256": input_sha256,
                   "execution_grant_reference": grant.get("review_reference") if grant else None,
                   "execution_review_sha256": grant.get("review_sha256") if grant else None,
                   "execution_decision_reference": grant.get("review_decision_reference") if grant else None,
                   "execution_decision_sha256": grant.get("review_decision_sha256") if grant else None,
                   "execution_snapshot_artifacts": grant.get("artifact_sha256") if grant else None,
                   "execution_receipt_sha256": grant.get("receipt_sha256") if grant else None,
                   "execution_grant_id": grant.get("grant_id") if grant else None,
                   "environment": {"python": sys.version.split()[0], "platform": sys.platform,
                                   "packages": packages}})
    if provenance:
        report.update(provenance)
    return report


def _write_report(path: Path | None, report: dict[str, Any]) -> None:
    encoded = json.dumps(report, ensure_ascii=False, sort_keys=True, allow_nan=False, indent=2).encode("utf-8") + b"\n"
    if len(encoded) > MAX_REPORT_BYTES:
        raise PreflightError("REPORT_SIZE_LIMIT")
    if path is None:
        print(encoded.decode("utf-8"))
        return
    try:
        resolved = path.resolve()
        evidence_root = (ROOT / "docs/evidence/p02/catboost-experiment/reports").resolve()
        if resolved.parent != evidence_root or resolved.suffix.lower() != ".json":
            raise PreflightError("REPORT_PATH_OUTSIDE_EXPERIMENT_EVIDENCE")
        evidence_root.mkdir(parents=True, exist_ok=True)
        fd = os.open(resolved, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
    except FileExistsError:
        raise PreflightError("REPORT_PATH_ALREADY_EXISTS") from None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--synthetic-smoke", action="store_true")
    mode.add_argument("--train", action="store_true", help="run real R8 rows only with a fresh exact execution grant")
    parser.add_argument("--export", type=Path)
    parser.add_argument("--receipt", type=Path)
    parser.add_argument("--expected-export-sha256")
    parser.add_argument("--expected-receipt-sha256")
    parser.add_argument("--expected-key-fingerprint-sha256")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    try:
        run_started = time.monotonic()
        plan, plan_raw, plan_sha256 = _load_plan_snapshot()
        if args.synthetic_smoke:
            smoke = plan["synthetic_smoke"]
            deadline = run_started + smoke["wall_seconds"]
            report = engine.run_experiment(
                engine.synthetic_rows(), model_config=_model_config(plan, smoke=True),
                bootstrap_samples=smoke["bootstrap_resamples"], seed=plan["seed"],
                max_ram_bytes=plan["resources"]["ram_gib"] * 1024**3,
                wall_seconds=max(1, int(deadline - time.monotonic())), synthetic=True)
            _stamp_result(report, plan=plan, plan_sha256=plan_sha256, input_sha256=None, grant=None)
            _write_report(args.output, report)
            return 0
        required = (args.export, args.receipt, args.expected_export_sha256, args.expected_receipt_sha256,
                    args.expected_key_fingerprint_sha256)
        if not all(required):
            parser.error("provide --export, --receipt, --expected-export-sha256 and --expected-key-fingerprint-sha256")
        if not args.output:
            parser.error("--train requires --output")
        # This host has not passed the separately reviewed OS supervisor/isolation
        # probe. Fail closed before reserving a grant or touching an export.
        raise PreflightError("SUPERVISOR_ISOLATION_REVIEW_REQUIRED")
    except (OSError, PreflightError, engine.ExperimentError) as exc:
        print(json.dumps({"status": "EXPERIMENT_REJECTED_OR_FAILED", "reason": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
