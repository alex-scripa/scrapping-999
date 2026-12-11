"""Fail-closed legacy PostgreSQL restore/profile runner for P-02.

Default invocation performs only local hash/TOC checks. Runtime needs a fresh,
one-use Coordinator grant bound to the exact contract, runner, SQL, source and image.
The only host data mount is the pinned archive, read-only. PostgreSQL data lives in
a cgroup-limited tmpfs and disappears with the exactly-owned container.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
CONTRACT_PATH = ROOT / "docs/evidence/p02/legacy-audit/profile-contract.json"
RUNNER_PATH = Path(__file__).resolve()
SQL_PATH = ROOT / "scripts/p02_legacy_profile.sql"
SOURCE_CONTAINER_ID = "cb5e08bf74615e5069315a9d8d6116cb50d638014c2757805a2437a155d8e5d7"
DOCKER_ENDPOINT = "npipe:////./pipe/dockerDesktopLinuxEngine"
SOCKET_PATH_ALIASES = frozenset({"/var/run/postgresql", "/run/postgresql"})


class AuditError(RuntimeError):
    """Safe-to-display contract or execution failure (never carries raw DB output)."""


class IsolationMismatch(AuditError):
    """Fail-closed mismatch with allowlisted, normalized runtime diagnostics."""

    def __init__(self, message: str, diagnostics: list[dict]):
        super().__init__(message)
        self.diagnostics = diagnostics


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def repo_path(relative: str) -> Path:
    candidate = ROOT / relative
    unresolved = candidate
    while unresolved != ROOT and ROOT in unresolved.parents:
        if unresolved.is_symlink():
            raise AuditError("contract path may not traverse symlinks")
        unresolved = unresolved.parent
    path = candidate.resolve(strict=True)
    if path != ROOT and ROOT not in path.parents:
        raise AuditError("contract path escapes repository")
    return path


def checked_repo_file(path: Path) -> Path:
    candidate = path if path.is_absolute() else ROOT / path
    try:
        relative = candidate.relative_to(ROOT)
    except ValueError as exc:
        raise AuditError("grant must be inside the repository") from exc
    return repo_path(relative.as_posix())


def read_json(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise AuditError("invalid or unreadable JSON contract") from exc
    if not isinstance(value, dict):
        raise AuditError("JSON contract must be an object")
    return value


def load_contract() -> tuple[dict, str]:
    contract = read_json(CONTRACT_PATH)
    contract_hash = sha256_file(CONTRACT_PATH)
    if contract.get("contract_version") != 1 or contract.get("milestone") != "P-02":
        raise AuditError("unsupported profile contract")
    if contract.get("runtime", {}).get("docker_endpoint") != DOCKER_ENDPOINT:
        raise AuditError("Docker endpoint differs from the pinned local engine")
    profile_pins = contract.get("profile", {})
    expected_runner = profile_pins.get("runner_sha256")
    expected_sql = profile_pins.get("profile_sql_sha256")
    if expected_runner != sha256_file(RUNNER_PATH):
        raise AuditError("runner hash mismatch; request a fresh safety review")
    if expected_sql != sha256_file(SQL_PATH):
        raise AuditError("profile SQL hash mismatch; request a fresh safety review")
    return contract, contract_hash


def verify_input(contract: dict) -> dict:
    source_info = contract.get("input", {})
    source = repo_path(source_info.get("path", ""))
    toc = repo_path(source_info.get("toc_path", ""))
    metadata = repo_path(source_info.get("metadata_path", ""))
    sidecar = repo_path(source_info.get("sha_sidecar_path", ""))
    if not source.is_file() or not toc.is_file() or not metadata.is_file() or not sidecar.is_file():
        raise AuditError("pinned input archive or provenance sidecar is unavailable")
    if source.stat().st_size != source_info.get("bytes"):
        raise AuditError("pinned input byte count mismatch")
    if sha256_file(source) != source_info.get("sha256"):
        raise AuditError("pinned input hash mismatch")
    if sha256_file(toc) != source_info.get("toc_sha256"):
        raise AuditError("pinned TOC hash mismatch")
    if sha256_file(metadata) != source_info.get("metadata_sha256"):
        raise AuditError("pinned archive metadata hash mismatch")
    if sha256_file(sidecar) != source_info.get("sha_sidecar_sha256"):
        raise AuditError("pinned archive SHA sidecar hash mismatch")
    metadata_doc = read_json(metadata)
    if (metadata_doc.get("status") != "BACKUP_CREATED_NOT_SANITIZED_NOT_PROFILE_APPROVED"
            or metadata_doc.get("sanitized") is not False or metadata_doc.get("restored") is not False
            or metadata_doc.get("sha256") != source_info.get("sha256")
            or metadata_doc.get("bytes") != source_info.get("bytes")
            or metadata_doc.get("pg_dump_exit") != 0 or metadata_doc.get("archive_full_read_exit") != 0
            or metadata_doc.get("toc_exit") != 0):
        raise AuditError("archive provenance metadata does not match the reviewed input contract")
    for pin_key, path_key in (("owner_decision_sha256", "owner_decision_path"),
                              ("acquisition_result_sha256", "acquisition_result_path")):
        pinned = contract.get("authorization_basis", {})
        if sha256_file(repo_path(pinned.get(path_key, ""))) != pinned.get(pin_key):
            raise AuditError("owner authorization or acquisition provenance changed")
    sidecar_text = sidecar.read_text(encoding="utf-8").strip()
    if sidecar_text != f"{source_info['sha256']}  {source.name}":
        raise AuditError("archive SHA sidecar content mismatch")
    toc_text = toc.read_text(encoding="utf-8", errors="strict")
    required = set(source_info.get("required_legacy_tables", []))
    missing = sorted(name for name in required if not re.search(rf"\bTABLE public {re.escape(name)}\b", toc_text))
    if missing:
        raise AuditError("pinned archive TOC lacks required legacy tables")
    if "property_listing_version" in toc_text or "experimental_dataset" in toc_text:
        # Presence would change the declared legacy-only input contract and needs review.
        raise AuditError("archive schema differs from reviewed legacy-only contract")
    return {
        "path": source_info["path"],
        "bytes": source.stat().st_size,
        "sha256": source_info["sha256"],
        "toc_sha256": source_info["toc_sha256"],
        "required_tables_present_in_toc": sorted(required),
        "versioned_tables_present": False,
    }


def verify_grant(grant: dict, contract: dict, contract_hash: str, runner_hash: str, sql_hash: str,
                 *, allow_expired_cleanup: bool = False) -> str:
    token = grant.get("run_token", "")
    if not re.fullmatch(r"[a-f0-9]{24}", token):
        raise AuditError("grant run_token must be 24 lowercase hex characters")
    checks = {
        "status": "AUTHORIZED",
        "verdict": "APPROVE",
        "runtime_authorized": True,
        "action": "restore-and-aggregate-profile-once",
        "contract_sha256": contract_hash,
        "runner_sha256": runner_hash,
        "profile_sql_sha256": sql_hash,
        "input_sha256": contract["input"]["sha256"],
        "input_bytes": contract["input"]["bytes"],
        "image_id": contract["runtime"]["image_id"],
        "resource_caps": contract["runtime"]["resource_caps"],
    }
    if any(grant.get(key) != expected for key, expected in checks.items()):
        raise AuditError("grant is stale or does not exactly match the reviewed contract")
    if (not grant.get("issued_by_coordinator") or not grant.get("grant_id")
            or grant.get("independent_review_verdict") != "APPROVE"
            or not grant.get("independent_reviewer_id")
            or not grant.get("independent_review_path") or not grant.get("independent_review_sha256")):
        raise AuditError("grant lacks a pinned independent safety review")
    review = repo_path(grant["independent_review_path"])
    if sha256_file(review) != grant["independent_review_sha256"]:
        raise AuditError("independent review hash mismatch")
    owner_basis = contract["authorization_basis"]
    if (grant.get("owner_authorization_path") != owner_basis["owner_decision_path"]
            or grant.get("owner_authorization_sha256") != owner_basis["owner_decision_sha256"]):
        raise AuditError("grant owner authorization does not match the pinned P-02 decision")
    owner_file = repo_path(grant["owner_authorization_path"])
    if sha256_file(owner_file) != grant.get("owner_authorization_sha256"):
        raise AuditError("owner authorization hash mismatch")
    try:
        issued = datetime.fromisoformat(grant["issued_at_utc"].replace("Z", "+00:00"))
        expires = datetime.fromisoformat(grant["expires_at_utc"].replace("Z", "+00:00"))
    except (KeyError, TypeError, ValueError) as exc:
        raise AuditError("grant must include ISO-8601 issue and expiry timestamps") from exc
    now = datetime.now(timezone.utc)
    if (issued.tzinfo is None or expires.tzinfo is None or issued > now or expires <= issued
            or (not allow_expired_cleanup and expires <= now)):
        raise AuditError("grant is not currently valid")
    return token


def bounded_timeout(deadline: float | None, requested_seconds: int | float) -> float:
    if deadline is None:
        return max(0.001, float(requested_seconds))
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise AuditError("total runtime budget exhausted")
    return min(float(requested_seconds), remaining)


def docker(args: list[str], *, timeout: int = 30, input_bytes: bytes | None = None,
           stdout_limit_bytes: int = 1024 * 1024) -> subprocess.CompletedProcess:
    """Run Docker with a hard bound on captured stdout and a wall-time limit."""
    try:
        process = subprocess.Popen(
            ["docker", "--host", DOCKER_ENDPOINT, *args],
            stdin=subprocess.PIPE if input_bytes is not None else subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        )
    except OSError as exc:
        raise AuditError("Docker metadata or owned runtime operation failed") from exc
    output = bytearray()
    overflow = threading.Event()
    reader_error: list[BaseException] = []

    def drain_stdout() -> None:
        try:
            assert process.stdout is not None
            while True:
                remaining = stdout_limit_bytes - len(output)
                chunk = process.stdout.read(min(65536, max(1, remaining + 1)))
                if not chunk:
                    return
                if len(chunk) > remaining:
                    overflow.set()
                    process.kill()
                    return
                output.extend(chunk)
        except BaseException as exc:
            reader_error.append(exc)
            process.kill()

    reader = threading.Thread(target=drain_stdout, name="p02-docker-stdout", daemon=True)
    reader.start()
    writer: threading.Thread | None = None
    if input_bytes is not None:
        def send_stdin() -> None:
            try:
                assert process.stdin is not None
                process.stdin.write(input_bytes)
                process.stdin.close()
            except (BrokenPipeError, OSError):
                pass
        writer = threading.Thread(target=send_stdin, name="p02-docker-stdin", daemon=True)
        writer.start()
    deadline = time.monotonic() + timeout
    timed_out = False
    while process.poll() is None:
        if overflow.is_set():
            break
        if time.monotonic() >= deadline:
            timed_out = True
            process.kill()
            break
        time.sleep(0.01)
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()
    reader.join(timeout=5)
    if writer is not None:
        writer.join(timeout=5)
    if reader.is_alive() or (writer is not None and writer.is_alive()):
        process.kill()
        raise AuditError("Docker pipe handling did not stop within the cleanup bound")
    if timed_out:
        raise AuditError("Docker operation exceeded its wall-time limit")
    if overflow.is_set():
        raise AuditError("Docker stdout exceeded its capture limit")
    if reader_error:
        raise AuditError("Docker stdout capture failed") from reader_error[0]
    if process.stdout is not None:
        process.stdout.close()
    if process.stdin is not None and not process.stdin.closed:
        process.stdin.close()
    return subprocess.CompletedProcess(args=["docker", "--host", DOCKER_ENDPOINT, *args],
                                        returncode=process.returncode, stdout=bytes(output), stderr=b"")


def docker_metadata(contract: dict, *, deadline: float | None = None) -> tuple[dict, dict]:
    image_id = contract["runtime"]["image_id"]
    image_format = "{{.Id}}|{{.Created}}|{{.Os}}/{{.Architecture}}|{{join .RepoDigests \",\"}}|{{json .Config.Entrypoint}}|{{json .Config.Cmd}}"
    image_result = docker(["image", "inspect", image_id, "--format", image_format],
                         timeout=bounded_timeout(deadline, 30))
    if image_result.returncode:
        raise AuditError("pinned cached PostgreSQL image is unavailable")
    image_parts = image_result.stdout.decode("utf-8", errors="strict").strip().split("|", 5)
    if len(image_parts) != 6 or image_parts[0] != image_id:
        raise AuditError("cached image metadata did not match the pinned image ID")
    if image_parts[2] != contract["runtime"]["image_platform"]:
        raise AuditError("cached image platform mismatch")
    if not any(entry.endswith(image_id.removeprefix("sha256:")) for entry in image_parts[3].split(",")):
        raise AuditError("cached image RepoDigest did not match the pinned image ID")
    if (json.loads(image_parts[4]) != ["docker-entrypoint.sh"]
            or json.loads(image_parts[5]) != ["postgres"]):
        raise AuditError("cached image entrypoint metadata differs from the reviewed image")
    info_result = docker(["info", "--format", "{{.OSType}}|{{.Architecture}}|{{.MemTotal}}"],
                         timeout=bounded_timeout(deadline, 30))
    if info_result.returncode:
        raise AuditError("Docker engine metadata unavailable")
    info_parts = info_result.stdout.decode("utf-8", errors="strict").strip().split("|")
    if len(info_parts) != 3:
        raise AuditError("Docker engine metadata format mismatch")
    engine = {"os": info_parts[0], "architecture": info_parts[1], "memory_bytes": int(info_parts[2])}
    if (engine["os"] != "linux" or engine["architecture"].lower() not in {"amd64", "x86_64"}
            or engine["memory_bytes"] < contract["runtime"]["resource_caps"]["minimum_engine_memory_bytes"]):
        raise AuditError("Docker engine platform or RAM is below the reviewed minimum")
    if image_parts[1] != contract["runtime"]["image_created_utc"]:
        raise AuditError("cached image creation metadata changed")
    image = {
        "id": image_parts[0], "created": image_parts[1], "platform": image_parts[2],
        "repo_digests": image_parts[3].split(","),
        "entrypoint": json.loads(image_parts[4]), "command": json.loads(image_parts[5]),
    }
    return image, engine


def container_labels(token: str, contract_hash: str, input_sha256: str) -> dict[str, str]:
    return {
        "org.openai.codex.p02.role": "legacy-audit",
        "org.openai.codex.p02.run-token": token,
        "org.openai.codex.p02.contract-sha256": contract_hash,
        "org.openai.codex.p02.input-sha256": input_sha256,
    }


def tmpfs_size_bytes(options: str) -> int | None:
    match = re.search(r"(?:^|,)size=(\d+)([kmgt]?)b?(?:,|$)", options, re.IGNORECASE)
    if not match:
        return None
    power = {"": 0, "k": 1, "m": 2, "g": 3, "t": 4}[match.group(2).lower()]
    return int(match.group(1)) * (1024 ** power)


def expected_docker_source_paths(source: Path) -> set[str]:
    """Exact host path spellings accepted from a Windows Docker Desktop inspect."""
    resolved = source.resolve(strict=True)
    candidates = {resolved.as_posix()}
    if os.name == "nt":
        host = resolved.as_posix()
        match = re.match(r"^([A-Za-z]):/(.*)$", host)
        if match:
            candidates.add(f"/run/desktop/mnt/host/{match.group(1).lower()}/{match.group(2)}")
    return {path.rstrip("/").casefold() for path in candidates}


def docker_source_matches(actual: str, expected: set[str]) -> bool:
    return actual.replace("\\", "/").rstrip("/").casefold() in expected


def normalize_capability(value: object, allowlist: set[str]) -> str:
    """Normalize only a Docker CAP_ spelling whose suffix is explicitly allowed."""
    if not isinstance(value, str):
        return "OTHER"
    if value in allowlist:
        return value
    if value.startswith("CAP_") and value[4:] in allowlist:
        return value[4:]
    return "OTHER"


def resolve_socket_mount_target(container_id: str, *, deadline: float | None = None) -> str:
    """Resolve the socket directory in the exact container; accept only known aliases."""
    result = docker(["exec", container_id, "readlink", "-f", "/var/run/postgresql"],
                    timeout=bounded_timeout(deadline, 5), stdout_limit_bytes=4096)
    if result.returncode:
        raise IsolationMismatch("socket mount target could not be resolved; refusing restore", [
            {"field": "effective_mount.socket_target", "expected": sorted(SOCKET_PATH_ALIASES), "actual": "UNRESOLVED"}
        ])
    try:
        target = result.stdout.decode("ascii", errors="strict").strip()
    except UnicodeError:
        target = ""
    if target not in SOCKET_PATH_ALIASES:
        raise IsolationMismatch("socket mount target is outside the reviewed allowlist; refusing restore", [
            {"field": "effective_mount.socket_target", "expected": sorted(SOCKET_PATH_ALIASES), "actual": "OTHER"}
        ])
    return target


def validate_effective_mountinfo(mountinfo: str, contract: dict, socket_target: str) -> list[dict]:
    """Validate live critical mounts from /proc/self/mountinfo without exposing paths."""
    if socket_target not in SOCKET_PATH_ALIASES:
        return [{"field": "effective_mount.socket_target", "expected": sorted(SOCKET_PATH_ALIASES), "actual": "OTHER"}]
    caps = contract["runtime"]["resource_caps"]
    expected_tmpfs = {
        "/var/lib/postgresql/data": caps["pgdata_tmpfs_bytes"],
        socket_target: caps["socket_tmpfs_bytes"],
        "/tmp": caps["tmp_tmpfs_bytes"],
    }
    socket_alias_targets = {"/var/run/postgresql", "/run/postgresql"}
    targets: dict[str, list[dict]] = {}
    for line in mountinfo.splitlines():
        fields = line.split()
        try:
            separator = fields.index("-")
            target = fields[4]
            mount_options = set(fields[5].split(","))
            fs_type = fields[separator + 1]
            super_options = set(fields[separator + 3].split(","))
        except (IndexError, ValueError):
            raise AuditError("effective mount metadata is malformed") from None
        if target in expected_tmpfs or target in socket_alias_targets or target == "/input/source.dump":
            targets.setdefault(target, []).append({
                "mount_options": mount_options,
                "fs_type": fs_type,
                "super_options": super_options,
            })

    failures: list[dict] = []

    def check(field: str, passed: bool, expected: object, actual: object) -> None:
        if not passed:
            failures.append({"field": field, "expected": expected, "actual": actual})

    bind_mounts = targets.get("/input/source.dump", [])
    bind_ro = len(bind_mounts) == 1 and "ro" in bind_mounts[0]["mount_options"]
    check("effective_mount.source_readonly", bind_ro, True, bind_ro)
    socket_alias_count = sum(len(targets.get(alias, [])) for alias in socket_alias_targets)
    check("effective_mount.socket_alias_count", socket_alias_count == 1, 1, socket_alias_count)
    observed_socket_target = next((alias for alias in socket_alias_targets if targets.get(alias)), None)
    check("effective_mount.socket_target_matches_resolution", observed_socket_target == socket_target, True,
          observed_socket_target == socket_target)

    for target, size_expected in expected_tmpfs.items():
        semantic = "socket" if target in SOCKET_PATH_ALIASES else {
            "/var/lib/postgresql/data": "pgdata", "/tmp": "tmp"
        }[target]
        matches = targets.get(target, [])
        check("effective_mount." + semantic + ".count", len(matches) == 1, 1, len(matches))
        if len(matches) != 1:
            continue
        mount = matches[0]
        options = mount["mount_options"] | mount["super_options"]
        actual_size: int | str = "INVALID"
        size_options = [item for item in options if item.startswith("size=")]
        size_option = size_options[0] if len(size_options) == 1 else None
        if size_option is not None:
            parsed = re.fullmatch(r"size=(\d+)([kmgt]?)", size_option, re.IGNORECASE)
            if parsed:
                actual_size = int(parsed.group(1)) * (1024 ** {"": 0, "k": 1, "m": 2, "g": 3, "t": 4}[parsed.group(2).lower()])
        check("effective_mount." + semantic + ".type", mount["fs_type"] == "tmpfs", "tmpfs",
              mount["fs_type"] if mount["fs_type"] in {"tmpfs", "ext4", "overlay", "9p"} else "OTHER")
        check("effective_mount." + semantic + ".rw", "rw" in mount["mount_options"] and "ro" not in mount["mount_options"], True,
              "rw" in mount["mount_options"] and "ro" not in mount["mount_options"])
        check("effective_mount." + semantic + ".noexec", "noexec" in options, True, "noexec" in options)
        check("effective_mount." + semantic + ".nosuid", "nosuid" in options, True, "nosuid" in options)
        check("effective_mount." + semantic + ".size_bytes", actual_size == size_expected, size_expected, actual_size)
    return failures


def create_args(contract: dict, token: str, contract_hash: str) -> list[str]:
    source = repo_path(contract["input"]["path"]).resolve(strict=True)
    source_arg = str(source).replace("\\", "/")
    label_args: list[str] = []
    for key, value in container_labels(token, contract_hash, contract["input"]["sha256"]).items():
        label_args.extend(["--label", f"{key}={value}"])
    caps = contract["runtime"]["resource_caps"]
    memory_bytes = str(caps["memory_bytes"])
    return [
        "create", "--pull", "never", "--name", f"p02legacy-{token}", *label_args,
        "--network", "none", "--restart", "no", "--log-driver", "none",
        "--memory", memory_bytes, "--memory-swap", memory_bytes,
        "--cpus", str(caps["cpus"]), "--pids-limit", str(caps["pids"]),
        "--shm-size", caps["shm"], "--read-only", "--security-opt", "no-new-privileges=true",
        "--cap-drop", "ALL", "--cap-add", "CHOWN", "--cap-add", "DAC_OVERRIDE",
        "--cap-add", "FOWNER", "--cap-add", "SETGID", "--cap-add", "SETUID",
        "--tmpfs", f"/var/lib/postgresql/data:rw,noexec,nosuid,size={caps['pgdata_tmpfs_bytes']},mode=0700",
        "--tmpfs", f"/var/run/postgresql:rw,noexec,nosuid,size={caps['socket_tmpfs_bytes']},mode=0770",
        "--tmpfs", f"/tmp:rw,noexec,nosuid,size={caps['tmp_tmpfs_bytes']},mode=1777",
        "--mount", f"type=bind,src={source_arg},dst=/input/source.dump,readonly",
        "--env", "POSTGRES_DB=p02audit", "--env", "POSTGRES_HOST_AUTH_METHOD=trust",
        "--env", "PGDATA=/var/lib/postgresql/data",
        contract["runtime"]["image_id"],
        "postgres", "-c", "listen_addresses=", "-c", "unix_socket_directories=/var/run/postgresql",
        "-c", f"shared_buffers={caps['postgres_shared_buffers']}",
        "-c", f"work_mem={caps['postgres_work_mem']}",
        "-c", f"maintenance_work_mem={caps['postgres_maintenance_work_mem']}",
        "-c", "max_connections=5", "-c", "max_parallel_workers_per_gather=0",
        "-c", "max_wal_size=1GB", "-c", "min_wal_size=80MB", "-c", "wal_level=minimal",
        "-c", "max_wal_senders=0", "-c", "temp_file_limit=1GB", "-c", "checkpoint_timeout=5min",
        "-c", "statement_timeout=45min", "-c", "log_min_messages=panic",
    ]


def inspect_identity(container_id: str, token: str, contract: dict, contract_hash: str,
                     *, deadline: float | None = None) -> dict:
    if not re.fullmatch(r"[a-f0-9]{64}", container_id) or container_id == SOURCE_CONTAINER_ID:
        raise AuditError("refusing cleanup target that is not an exact P-02 container ID")
    result = docker(["inspect", "--format", "{{json .}}", container_id], timeout=bounded_timeout(deadline, 30))
    if result.returncode:
        raise AuditError("exact owned container could not be inspected")
    try:
        info = json.loads(result.stdout.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise AuditError("owned container metadata invalid") from exc
    labels = info.get("Config", {}).get("Labels") or {}
    expected = container_labels(token, contract_hash, contract["input"]["sha256"])
    if (info.get("Id") != container_id or info.get("Image") != contract["runtime"]["image_id"]
            or any(labels.get(key) != value for key, value in expected.items())):
        raise AuditError("ownership labels or immutable container identity mismatch; refusing cleanup")
    return info


def inspect_owned(container_id: str, token: str, contract: dict, contract_hash: str,
                  *, deadline: float | None = None) -> dict:
    info = inspect_identity(container_id, token, contract, contract_hash, deadline=deadline)
    config = info.get("Config", {})
    command = config.get("Cmd") or []
    env = set(config.get("Env") or [])
    args = create_args(contract, token, contract_hash)
    image_index = args.index(contract["runtime"]["image_id"])
    expected_command = args[image_index + 1:]
    required_env = {
        "POSTGRES_DB=p02audit", "POSTGRES_HOST_AUTH_METHOD=trust",
        "PGDATA=/var/lib/postgresql/data",
    }
    forbidden_env = any(item.split("=", 1)[0].upper() in {
        "POSTGRES_PASSWORD", "PGPASSWORD", "DATABASE_URL", "SPRING_DATASOURCE_URL",
        "SPRING_DATASOURCE_USERNAME", "SPRING_DATASOURCE_PASSWORD",
    } for item in env)
    host = info.get("HostConfig", {})
    caps = contract["runtime"]["resource_caps"]
    network = host.get("NetworkMode")
    expected_memory = int(caps["memory_bytes"])
    expected_caps = {"CHOWN", "DAC_OVERRIDE", "FOWNER", "SETGID", "SETUID"}
    tmpfs_options = host.get("Tmpfs") or {}
    expected_tmpfs = {
        "/var/lib/postgresql/data": caps["pgdata_tmpfs_bytes"],
        "/var/run/postgresql": caps["socket_tmpfs_bytes"],
        "/tmp": caps["tmp_tmpfs_bytes"],
    }
    expected_shm = tmpfs_size_bytes(f"size={caps['shm']}")
    checks: list[dict] = []

    def check(field: str, passed: bool, expected: object, actual: object) -> None:
        if not passed:
            checks.append({"field": field, "expected": expected, "actual": actual})

    def safe_integer(value: object) -> int | str:
        return value if isinstance(value, int) and not isinstance(value, bool) else "INVALID"

    check("command.matches_contract", command == expected_command, True, command == expected_command)
    check("command.is_postgres", bool(command) and command[0] == "postgres", True,
          bool(command) and command[0] == "postgres")
    check("command.has_listen_address", "listen_addresses=" in command, True,
          "listen_addresses=" in command)
    check("command.has_unix_socket_directory", "unix_socket_directories=/var/run/postgresql" in command,
          True, "unix_socket_directories=/var/run/postgresql" in command)
    for key in sorted(required_env):
        check("environment.required." + key.split("=", 1)[0], key in env, True, key in env)
    check("environment.contains_forbidden_credentials_or_endpoints", not forbidden_env, False, forbidden_env)

    check("host.network_mode", network == "none", "none", network if network in {"none", "bridge", "host", "default"} else "OTHER")
    check("host.port_bindings", host.get("PortBindings") in (None, {}), "none", bool(host.get("PortBindings")))
    for field, expected in (("Memory", expected_memory), ("MemorySwap", expected_memory),
                            ("NanoCpus", int(float(caps["cpus"]) * 1_000_000_000)),
                            ("PidsLimit", caps["pids"]), ("ShmSize", expected_shm)):
        actual_raw = host.get(field)
        check("host." + field, actual_raw == expected, expected, safe_integer(actual_raw))
    check("host.readonly_rootfs", host.get("ReadonlyRootfs") is True, True,
          host.get("ReadonlyRootfs") if isinstance(host.get("ReadonlyRootfs"), bool) else "INVALID")
    cap_drop = host.get("CapDrop") or []
    check("host.cap_drop_all", "ALL" in cap_drop, True, "ALL" in cap_drop)
    cap_add = host.get("CapAdd") or []
    normalized_caps = [normalize_capability(value, expected_caps) for value in cap_add]
    check("host.cap_add", len(cap_add) == len(expected_caps) and sorted(normalized_caps) == sorted(expected_caps),
          sorted(expected_caps), sorted(normalized_caps))
    check("host.tmpfs_destinations", set(tmpfs_options) == set(expected_tmpfs), 3,
          {"expected_classes_present": sum(path in tmpfs_options for path in expected_tmpfs),
           "unrecognized_entries": sum(path not in expected_tmpfs for path in tmpfs_options)})
    for path, size in expected_tmpfs.items():
        option = tmpfs_options.get(path)
        if isinstance(option, str):
            try:
                actual_size: int | str = tmpfs_size_bytes(option)
            except AuditError:
                actual_size = "INVALID"
            noexec, nosuid = "noexec" in option.lower(), "nosuid" in option.lower()
        else:
            actual_size, noexec, nosuid = "MISSING", False, False
        semantic = {"/var/lib/postgresql/data": "pgdata", "/var/run/postgresql": "socket", "/tmp": "tmp"}[path]
        check("host.tmpfs." + semantic + ".size_bytes", actual_size == size, size, actual_size)
        check("host.tmpfs." + semantic + ".noexec", noexec, True, noexec)
        check("host.tmpfs." + semantic + ".nosuid", nosuid, True, nosuid)
    check("host.log_type", host.get("LogConfig", {}).get("Type") == "none", "none",
          host.get("LogConfig", {}).get("Type") if host.get("LogConfig", {}).get("Type") in {"none", "json-file", "local", "journald"} else "OTHER")
    restart = host.get("RestartPolicy", {}).get("Name")
    check("host.restart_policy", restart in ("no", ""), "no", restart if restart in {"no", "always", "unless-stopped", "on-failure", ""} else "OTHER")
    no_new_privileges = any("no-new-privileges=true" in (item or "") for item in (host.get("SecurityOpt") or []))
    check("host.no_new_privileges", no_new_privileges, True, no_new_privileges)
    mounts = info.get("Mounts", [])
    mounts = mounts if isinstance(mounts, list) else []
    source_mounts = [m for m in mounts if isinstance(m, dict) and m.get("Destination") == "/input/source.dump"]
    bind_mounts = [m for m in mounts if isinstance(m, dict) and m.get("Type") == "bind"]
    actual_tmpfs_mounts = {m.get("Destination") for m in mounts if isinstance(m, dict) and m.get("Type") == "tmpfs"}
    allowed_destinations = set(expected_tmpfs) | {"/input/source.dump"}
    unique_destinations = {m.get("Destination") for m in mounts if isinstance(m, dict)}
    writable_tmpfs = {
        m.get("Destination") for m in mounts
        if isinstance(m, dict) and m.get("Type") == "tmpfs" and m.get("RW") is True
    }
    host_mounts = host.get("Mounts") or []
    host_bind_mounts = [m for m in host_mounts if isinstance(m, dict) and m.get("Type") == "bind"]
    declared_source = str(host_bind_mounts[0].get("Source", "")) if len(host_bind_mounts) == 1 else ""
    bind_options = host_bind_mounts[0].get("BindOptions") if len(host_bind_mounts) == 1 else None
    if bind_options is None:
        bind_options_ok = True
    elif isinstance(bind_options, dict):
        known_bind_options = {"Propagation", "NonRecursive", "CreateMountpoint", "ReadOnlyNonRecursive", "ReadOnlyForceRecursive"}
        bind_options_ok = (
            set(bind_options).issubset(known_bind_options)
            and bind_options.get("Propagation", "") in ("", "rprivate")
            and all(bind_options.get(key, False) is False for key in known_bind_options - {"Propagation"})
        )
    else:
        bind_options_ok = False
    bind_spec = host_bind_mounts[0] if len(host_bind_mounts) == 1 else {}
    bind_spec_fields_ok = (
        set(bind_spec).issubset({"Type", "Source", "Target", "ReadOnly", "Consistency", "BindOptions"})
        and bind_spec.get("Consistency", "") in ("", "default")
    )
    host_bind_valid = (
        len(host_mounts) == 1 and len(host_bind_mounts) == 1
        and host_bind_mounts[0].get("Target") == "/input/source.dump"
        and host_bind_mounts[0].get("ReadOnly") is True
        and docker_source_matches(declared_source, expected_docker_source_paths(repo_path(contract["input"]["path"])))
        and bind_options_ok and bind_spec_fields_ok
        and all(host_bind_mounts[0].get(key) in (None, "", False) for key in (
            "VolumeOptions", "TmpfsOptions", "ImageOptions", "ClusterOptions"))
    )
    host_binds = host.get("Binds") or []
    materialized_shape_ok = (
        len(unique_destinations) == len(mounts)
        and actual_tmpfs_mounts in (set(), set(expected_tmpfs))
        and len(mounts) == 1 + len(actual_tmpfs_mounts)
    )
    check("host.mount_spec_count", len(host_mounts) == 1, 1, len(host_mounts))
    check("host.mount_spec_fields", bind_spec_fields_ok, True, bind_spec_fields_ok)
    check("host.bind_mount_spec", host_bind_valid, True, host_bind_valid)
    check("host.bind_source_matches_pinned_input", bool(declared_source) and docker_source_matches(
        declared_source, expected_docker_source_paths(repo_path(contract["input"]["path"]))), True,
        bool(declared_source) and docker_source_matches(declared_source, expected_docker_source_paths(repo_path(contract["input"]["path"]))))
    check("host.bind_readonly", len(host_bind_mounts) == 1 and host_bind_mounts[0].get("ReadOnly") is True,
          True, len(host_bind_mounts) == 1 and host_bind_mounts[0].get("ReadOnly") is True)
    check("host.legacy_binds_absent", not host_binds, True, bool(host_binds))
    expected_sources = expected_docker_source_paths(repo_path(contract["input"]["path"]))
    source_path = str(source_mounts[0].get("Source", "")) if source_mounts else ""
    source_rw = source_mounts[0].get("RW") if source_mounts else None
    check("mount.source_count", len(source_mounts) == 1, 1, len(source_mounts))
    check("mount.bind_count", len(bind_mounts) == 1, 1, len(bind_mounts))
    check("mount.entries_are_objects", len(mounts) == sum(isinstance(m, dict) for m in mounts), True,
          len(mounts) == sum(isinstance(m, dict) for m in mounts))
    check("mount.source_readonly", source_rw is False, False, source_rw if isinstance(source_rw, bool) else "INVALID")
    check("mount.source_matches_pinned_input", bool(source_mounts) and docker_source_matches(source_path, expected_sources), True,
          bool(source_mounts) and docker_source_matches(source_path, expected_sources))
    check("mount.no_unapproved_destinations", unique_destinations.issubset(allowed_destinations), True,
          len(unique_destinations - allowed_destinations))
    check("mount.tmpfs_entries_are_expected", actual_tmpfs_mounts.issubset(set(expected_tmpfs)), True,
          len(actual_tmpfs_mounts - set(expected_tmpfs)))
    check("mount.materialization_shape", materialized_shape_ok, True, materialized_shape_ok)
    check("mount.tmpfs_entries_are_writable", writable_tmpfs == actual_tmpfs_mounts, True,
          writable_tmpfs == actual_tmpfs_mounts)
    if checks:
        raise IsolationMismatch("container isolation identity mismatch; refusing cleanup", checks)
    return info


def inspect_effective_mounts(container_id: str, contract: dict, *, deadline: float | None = None) -> None:
    """Read only effective critical mount metadata immediately before restore."""
    socket_target = resolve_socket_mount_target(container_id, deadline=deadline)
    result = docker(["exec", container_id, "cat", "/proc/self/mountinfo"],
                    timeout=bounded_timeout(deadline, 15), stdout_limit_bytes=64 * 1024)
    if result.returncode:
        raise AuditError("effective mount state could not be verified before restore")
    try:
        mountinfo = result.stdout.decode("utf-8", errors="strict")
    except UnicodeError as exc:
        raise AuditError("effective mount metadata encoding is invalid") from exc
    failures = validate_effective_mountinfo(mountinfo, contract, socket_target)
    if failures:
        raise IsolationMismatch("effective mount state mismatch; refusing restore", failures)


def cleanup_exact(container_id: str, token: str, contract: dict, contract_hash: str,
                  *, deadline: float | None = None) -> None:
    # Removal is limited to the exact recorded ID after immutable ownership checks.
    # Full isolation configuration is enforced by inspect_owned before any start.
    inspect_identity(container_id, token, contract, contract_hash, deadline=deadline)
    result = docker(["rm", "--force", container_id], timeout=bounded_timeout(deadline, 60))
    if result.returncode:
        raise AuditError("owned container cleanup failed; no other resource was targeted")


def assert_aggregate_only(profile: object) -> dict:
    if not isinstance(profile, dict) or profile.get("profile_version") != "p02-legacy-aggregate-v1":
        raise AuditError("profile output contract mismatch")
    expected_top = {
        "profile_version", "target_claim", "source_rows", "six_segment_rows",
        "versioned_observation_schema_present", "identity_review_schema_present",
        "legacy_current_rows_without_immutable_version_lineage",
        "legacy_current_rows_without_immutable_version_lineage_percent", "segments",
        "source_currency_and_price_ranges", "first_date_proxy_counts_by_month",
        "linked_duplicate_group_summary", "legacy_history_tables", "parse_status_counts",
        "exclusion_reason_counts", "identity_review_status", "privacy",
    }
    if set(profile) != expected_top:
        raise AuditError("profile output top-level allowlist mismatch")
    expected_segments = {
        ("APARTMENT", "SALE"), ("APARTMENT", "RENT_DAILY"), ("APARTMENT", "RENT_MONTHLY"),
        ("HOUSE", "SALE"), ("HOUSE", "RENT_DAILY"), ("HOUSE", "RENT_MONTHLY"),
    }
    segments = profile.get("segments")
    if (not isinstance(segments, list) or len(segments) != 6
            or {(item.get("property_type"), item.get("offer_type")) for item in segments if isinstance(item, dict)} != expected_segments):
        raise AuditError("profile output must contain the exact six aggregate segments")
    if not all(isinstance(item.get("listing_count"), int) and item["listing_count"] >= 0 for item in segments):
        raise AuditError("segment counts must be nonnegative aggregate integers")
    if not isinstance(profile.get("source_currency_and_price_ranges"), list):
        raise AuditError("currency summary must be an aggregate list")
    allowed_currency = {"MDL", "EUR", "USD", "OTHER", None}
    if any(not isinstance(item, dict) or item.get("currency") not in allowed_currency
           for item in profile["source_currency_and_price_ranges"]):
        raise AuditError("currency summary contains a value outside the safe enum")
    if not isinstance(profile.get("parse_status_counts"), list) or any(
        not isinstance(item, dict) or item.get("parse_status") not in {"PARSED", "PARTIAL", "INVALID", "REJECTED", "UNSUPPORTED", "OTHER_OR_UNKNOWN"}
        for item in profile["parse_status_counts"]
    ):
        raise AuditError("parse status summary contains an unsafe bucket")
    allowed_exclusions = {
        "UNSUPPORTED_SEGMENT", "MISSING_OR_NONPOSITIVE_PRICE",
        "MISSING_OR_NONPOSITIVE_AREA", "MISSING_OR_UNSUPPORTED_CURRENCY",
        "MISSING_EUR_TARGET", "MISSING_DATED_FX", "LEGACY_CURRENT_ROW_NOT_TRAIN_ADMITTED",
    }
    if not isinstance(profile.get("exclusion_reason_counts"), list) or any(
        not isinstance(item, dict) or item.get("exclusion_reason") not in allowed_exclusions
        for item in profile["exclusion_reason_counts"]
    ):
        raise AuditError("exclusion summary contains an unsafe reason")
    forbidden = {"id", "object_id", "address", "address_raw", "title", "description", "contact", "url", "source_listing_id", "listing_id", "source"}

    def contains_forbidden(value: object) -> bool:
        if isinstance(value, dict):
            return any(
                str(key).lower() in forbidden or str(key).lower().startswith("raw_")
                or "address" in str(key).lower() or "description" in str(key).lower()
                or contains_forbidden(child)
                for key, child in value.items()
            )
        if isinstance(value, list):
            return any(contains_forbidden(child) for child in value)
        return False

    if contains_forbidden(profile):
        raise AuditError("profile output contains a forbidden field")
    return profile


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def write_run_json(path: Path, data: dict, run_dir: Path, maximum_bytes: int) -> None:
    payload = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8") + b"\n"
    current = sum(item.stat().st_size for item in run_dir.rglob("*")
                  if item.is_file() and not item.is_symlink() and item != path)
    final_receipt_reserve = 0 if path.name == "execution-result.json" else 16 * 1024
    if current + len(payload) + final_receipt_reserve > maximum_bytes:
        raise AuditError("persistent run evidence would exceed its reviewed byte limit")
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_bytes(payload)
    os.replace(temporary, path)


def owned_resource_receipt(container_id: str, token: str, contract: dict,
                           contract_hash: str, input_result: dict) -> dict:
    return {
        "run_token": token, "container_id": container_id,
        "image_id": contract["runtime"]["image_id"], "contract_sha256": contract_hash,
        "input_sha256": input_result["sha256"],
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
    }


def discover_attempt_container(token: str, contract: dict, contract_hash: str,
                               attempt: dict, *, deadline: float | None = None) -> str | None:
    labels = container_labels(token, contract_hash, contract["input"]["sha256"])
    args = ["ps", "--all", "--quiet", "--no-trunc"]
    for key, value in labels.items():
        args.extend(["--filter", f"label={key}={value}"])
    result = docker(args, timeout=bounded_timeout(deadline, 30), stdout_limit_bytes=4096)
    if result.returncode:
        raise AuditError("could not query exact create-attempt ownership labels")
    ids = sorted(set(result.stdout.decode("ascii", errors="strict").split()))
    if not ids:
        return None
    if len(ids) != 1 or not re.fullmatch(r"[a-f0-9]{64}", ids[0]) or ids[0] == SOURCE_CONTAINER_ID:
        raise AuditError("create-attempt recovery found ambiguous or forbidden container identities")
    info = inspect_identity(ids[0], token, contract, contract_hash, deadline=deadline)
    expected_name = attempt.get("container_name")
    actual_name = str(info.get("Name", "")).lstrip("/")
    if actual_name != expected_name:
        raise AuditError("create-attempt recovery container name mismatch")
    return ids[0]


def run_audit(grant_path: Path) -> int:
    started = time.monotonic()
    contract, contract_hash = load_contract()
    input_result = verify_input(contract)
    grant_path = checked_repo_file(grant_path)
    grant = read_json(grant_path)
    token = verify_grant(grant, contract, contract_hash, sha256_file(RUNNER_PATH), sha256_file(SQL_PATH))
    audit_dir = repo_path("docs/evidence/p02/legacy-audit")
    runs_dir = audit_dir / "runs"
    if runs_dir.is_symlink():
        raise AuditError("run evidence directory may not be a symlink")
    runs_dir.mkdir(exist_ok=True)
    run_dir = runs_dir / token
    run_dir.mkdir(parents=True, exist_ok=False)
    used_path = run_dir / "grant-consumed.json"
    # Exclusive creation consumes the one-use grant before any Docker operation.
    used_path.open("x").close()
    write_run_json(used_path, {
        "run_token": token, "grant_sha256": sha256_file(grant_path),
        "consumed_at_utc": datetime.now(timezone.utc).isoformat(),
    }, run_dir, contract["runtime"]["resource_caps"]["persistent_profile_artifacts_max_bytes"])
    caps = contract["runtime"]["resource_caps"]
    total_deadline = started + caps["max_elapsed_seconds"]
    work_deadline = total_deadline - caps["cleanup_reserve_seconds"]
    phases: list[dict] = []
    image: dict | None = None
    engine: dict | None = None
    container_id: str | None = None
    cleanup_ok = False
    profile: dict | None = None
    state_path = run_dir / "owned-resource.json"
    attempt_path = run_dir / "create-attempt.json"
    error_code: str | None = None
    isolation_diagnostics: list[dict] | None = None
    create_attempt_written = False
    try:
        image, engine = docker_metadata(contract, deadline=work_deadline)
        name = f"p02legacy-{token}"
        attempt = {
            "status": "CREATE_OUTCOME_PENDING", "run_token": token,
            "grant_sha256": sha256_file(grant_path), "contract_sha256": contract_hash,
            "input_sha256": input_result["sha256"], "image_id": contract["runtime"]["image_id"],
            "container_name": name, "ownership_labels": container_labels(token, contract_hash, input_result["sha256"]),
            "started_at_utc": datetime.now(timezone.utc).isoformat(),
        }
        write_run_json(attempt_path, attempt, run_dir, caps["persistent_profile_artifacts_max_bytes"])
        create_attempt_written = True
        create_error: AuditError | None = None
        create = None
        try:
            create = docker(create_args(contract, token, contract_hash),
                            timeout=bounded_timeout(work_deadline, 60), stdout_limit_bytes=4096)
        except AuditError as exc:
            create_error = exc
        if create is not None and create.returncode == 0:
            returned_id = create.stdout.decode("ascii", errors="strict").strip()
            if re.fullmatch(r"[a-f0-9]{64}", returned_id) and returned_id != SOURCE_CONTAINER_ID:
                container_id = returned_id
        if container_id is None:
            # A CLI error/timeout can hide a successful daemon create. Search only
            # by this attempt's complete ownership-label set before giving up.
            for attempt_number in range(3):
                container_id = discover_attempt_container(token, contract, contract_hash, attempt, deadline=work_deadline)
                if container_id is not None:
                    break
                if attempt_number < 2:
                    time.sleep(min(1, max(0, work_deadline - time.monotonic())))
            if container_id is None:
                attempt["status"] = "AMBIGUOUS_CREATE_NO_MATCH_FOUND"
                attempt["outcome_checked_at_utc"] = datetime.now(timezone.utc).isoformat()
                write_run_json(attempt_path, attempt, run_dir, caps["persistent_profile_artifacts_max_bytes"])
                if create_error:
                    raise AuditError("create outcome is ambiguous; exact create-attempt receipt retained for recovery") from create_error
                if create is not None and create.returncode != 0:
                    raise AuditError("create outcome is ambiguous; exact create-attempt receipt retained for recovery")
                raise AuditError("create returned no valid exact ID; exact create-attempt receipt retained for recovery")
        write_run_json(state_path, owned_resource_receipt(container_id, token, contract, contract_hash, input_result),
                       run_dir, caps["persistent_profile_artifacts_max_bytes"])
        attempt["status"] = "EXACT_OWNED_CONTAINER_RECORDED"
        attempt["container_id"] = container_id
        write_run_json(attempt_path, attempt, run_dir, caps["persistent_profile_artifacts_max_bytes"])
        try:
            inspect_owned(container_id, token, contract, contract_hash, deadline=work_deadline)
        except IsolationMismatch as exc:
            isolation_diagnostics = exc.diagnostics
            raise
        phase_start = time.monotonic()
        result = docker(["start", container_id], timeout=bounded_timeout(work_deadline, 60))
        phases.append({"phase": "start_postgres", "exit_code": result.returncode, "duration_seconds": round(time.monotonic() - phase_start, 3)})
        if result.returncode:
            raise AuditError("isolated PostgreSQL start failed")
        ready = False
        startup_deadline = min(time.monotonic() + caps["startup_timeout_seconds"], work_deadline)
        startup_started = time.monotonic()
        while time.monotonic() < startup_deadline:
            probe = docker(["exec", container_id, "pg_isready", "-h", "/var/run/postgresql", "-U", "postgres", "-d", "p02audit"],
                           timeout=bounded_timeout(startup_deadline, 10))
            if probe.returncode == 0:
                ready = True
                break
            time.sleep(min(1, max(0, startup_deadline - time.monotonic())))
        phases.append({"phase": "postgres_ready", "exit_code": 0 if ready else 1,
                       "duration_seconds": round(time.monotonic() - startup_started, 3)})
        if not ready:
            raise AuditError("isolated PostgreSQL did not become ready within limit")
        phase_start = time.monotonic()
        try:
            # Recheck declared isolation and read-only bind after start, then verify
            # the effective kernel mount state before any archive bytes are restored.
            inspect_owned(container_id, token, contract, contract_hash, deadline=work_deadline)
            inspect_effective_mounts(container_id, contract, deadline=work_deadline)
        except IsolationMismatch as exc:
            isolation_diagnostics = exc.diagnostics
            phases.append({"phase": "verify_effective_mounts", "exit_code": 1,
                           "duration_seconds": round(time.monotonic() - phase_start, 3)})
            raise
        phases.append({"phase": "verify_effective_mounts", "exit_code": 0,
                       "duration_seconds": round(time.monotonic() - phase_start, 3)})
        phase_start = time.monotonic()
        restore = docker([
            "exec", "--user", "postgres", container_id, "pg_restore", "--no-owner", "--no-privileges",
            "--exit-on-error", "--single-transaction", "--dbname=p02audit", "/input/source.dump",
        ], timeout=bounded_timeout(work_deadline, caps["restore_timeout_seconds"]))
        phases.append({"phase": "restore", "exit_code": restore.returncode, "duration_seconds": round(time.monotonic() - phase_start, 3)})
        if restore.returncode:
            raise AuditError("archive restore failed; raw PostgreSQL output was discarded")
        phase_start = time.monotonic()
        sql = SQL_PATH.read_bytes()
        profiled = docker([
            "exec", "-i", "--user", "postgres", container_id, "psql", "-X", "-q", "-A", "-t",
            "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "p02audit",
        ], timeout=bounded_timeout(work_deadline, caps["profile_timeout_seconds"]), input_bytes=sql,
           stdout_limit_bytes=caps["aggregate_output_max_bytes"])
        phases.append({"phase": "aggregate_profile", "exit_code": profiled.returncode, "duration_seconds": round(time.monotonic() - phase_start, 3)})
        if profiled.returncode:
            raise AuditError("aggregate profile failed; raw PostgreSQL output was discarded")
        output = profiled.stdout.decode("utf-8", errors="strict").strip()
        try:
            profile = json.loads(output)
        except json.JSONDecodeError as exc:
            raise AuditError("profile output was not the expected aggregate JSON") from exc
        # Policy check prevents accidental row-level/source-text fields from leaving PG.
        profile = assert_aggregate_only(profile)
        write_run_json(run_dir / "profile.json", profile, run_dir, caps["persistent_profile_artifacts_max_bytes"])
    except AuditError as exc:
        error_code = str(exc)
        raise
    finally:
        if container_id is not None:
            try:
                cleanup_exact(container_id, token, contract, contract_hash, deadline=total_deadline)
                cleanup_ok = True
            except AuditError:
                cleanup_ok = False
        elapsed = time.monotonic() - started
        if elapsed > caps["max_elapsed_seconds"]:
            cleanup_ok = False
            error_code = "total runtime exceeded the reviewed wall-time limit"
        execution = {
            "status": (
                "PROFILED_AND_CLEANED" if profile is not None and cleanup_ok else
                "FAILED_RUN_CLEANED" if container_id is not None and cleanup_ok else
                "FAILED_OR_CLEANUP_REQUIRED" if container_id is not None else
                "AMBIGUOUS_CREATE_RECOVERY_AVAILABLE" if create_attempt_written else
                "FAILED_BEFORE_CREATE"
            ),
            "run_token": token,
            "contract_sha256": contract_hash,
            "runner_sha256": sha256_file(RUNNER_PATH),
            "profile_sql_sha256": sha256_file(SQL_PATH),
            "input": input_result,
            "image": image,
            "docker_engine": engine,
            "resource_caps": contract["runtime"]["resource_caps"],
            "phases": phases,
            "cleanup_completed": cleanup_ok,
            "container_id": container_id,
            "raw_stderr_or_rows_saved": False,
            "elapsed_seconds": round(elapsed, 3),
            "completed_at_utc": datetime.now(timezone.utc).isoformat(),
            "safe_error": error_code,
        "isolation_diagnostics": isolation_diagnostics,
        }
        write_run_json(run_dir / "execution-result.json", execution, run_dir,
                       caps["persistent_profile_artifacts_max_bytes"])
    if not cleanup_ok:
        raise AuditError("aggregate profile exists but exact owned container cleanup requires follow-up")
    if profile is None:
        raise AuditError("profile did not complete")
    print(json.dumps({"status": "PROFILED_AND_CLEANED", "run_token": token, "profile_sha256": sha256_file(run_dir / "profile.json")}, indent=2))
    return 0


def cleanup_from_receipt(grant_path: Path, run_token: str) -> int:
    contract, contract_hash = load_contract()
    verify_input(contract)
    grant_path = checked_repo_file(grant_path)
    grant = read_json(grant_path)
    token = verify_grant(grant, contract, contract_hash, sha256_file(RUNNER_PATH), sha256_file(SQL_PATH), allow_expired_cleanup=True)
    if token != run_token:
        raise AuditError("cleanup token does not match exact grant")
    run_dir = repo_path(f"docs/evidence/p02/legacy-audit/runs/{token}")
    used = read_json(run_dir / "grant-consumed.json")
    if used.get("run_token") != token or used.get("grant_sha256") != sha256_file(grant_path):
        raise AuditError("cleanup grant does not match the consumed one-use grant")
    state = read_json(run_dir / "owned-resource.json")
    if state.get("run_token") != token or state.get("contract_sha256") != contract_hash:
        raise AuditError("owned-resource receipt mismatch")
    cleanup_exact(state.get("container_id", ""), token, contract, contract_hash)
    write_json(run_dir / "cleanup-result.json", {"status": "EXACT_OWNED_CONTAINER_REMOVED", "run_token": token, "container_id": state["container_id"], "completed_at_utc": datetime.now(timezone.utc).isoformat()})
    print(json.dumps({"status": "EXACT_OWNED_CONTAINER_REMOVED", "run_token": token}, indent=2))
    return 0


def recover_create_attempt(grant_path: Path, run_token: str) -> int:
    contract, contract_hash = load_contract()
    verify_input(contract)
    grant_path = checked_repo_file(grant_path)
    grant = read_json(grant_path)
    token = verify_grant(grant, contract, contract_hash, sha256_file(RUNNER_PATH),
                         sha256_file(SQL_PATH), allow_expired_cleanup=True)
    if token != run_token:
        raise AuditError("recovery token does not match exact grant")
    run_dir = repo_path(f"docs/evidence/p02/legacy-audit/runs/{token}")
    used = read_json(run_dir / "grant-consumed.json")
    attempt = read_json(run_dir / "create-attempt.json")
    grant_hash = sha256_file(grant_path)
    if (used.get("run_token") != token or used.get("grant_sha256") != grant_hash
            or attempt.get("run_token") != token or attempt.get("grant_sha256") != grant_hash
            or attempt.get("contract_sha256") != contract_hash
            or attempt.get("input_sha256") != contract["input"]["sha256"]
            or attempt.get("ownership_labels") != container_labels(token, contract_hash, contract["input"]["sha256"])):
        raise AuditError("create-attempt recovery receipt does not match the consumed grant")
    container_id = discover_attempt_container(token, contract, contract_hash, attempt)
    limit = contract["runtime"]["resource_caps"]["persistent_profile_artifacts_max_bytes"]
    if container_id is None:
        write_run_json(run_dir / "recovery-result.json", {
            "status": "NO_EXACT_MATCH_FOUND_AT_RECOVERY_TIME", "run_token": token,
            "checked_at_utc": datetime.now(timezone.utc).isoformat(),
            "retry_allowed_with_same_consumed_grant": True,
        }, run_dir, limit)
        print(json.dumps({"status": "NO_EXACT_MATCH_FOUND_AT_RECOVERY_TIME", "run_token": token}, indent=2))
        return 2
    state = owned_resource_receipt(container_id, token, contract, contract_hash, {
        "sha256": contract["input"]["sha256"],
    })
    write_run_json(run_dir / "owned-resource.json", state, run_dir, limit)
    cleanup_exact(container_id, token, contract, contract_hash)
    attempt["status"] = "RECOVERED_AND_EXACT_OWNED_CONTAINER_REMOVED"
    attempt["container_id"] = container_id
    write_run_json(run_dir / "create-attempt.json", attempt, run_dir, limit)
    write_run_json(run_dir / "cleanup-result.json", {
        "status": "EXACT_OWNED_CONTAINER_REMOVED_AFTER_CREATE_RECOVERY", "run_token": token,
        "container_id": container_id, "completed_at_utc": datetime.now(timezone.utc).isoformat(),
    }, run_dir, limit)
    print(json.dumps({"status": "EXACT_OWNED_CONTAINER_REMOVED_AFTER_CREATE_RECOVERY", "run_token": token}, indent=2))
    return 0


def preflight() -> int:
    contract, contract_hash = load_contract()
    input_result = verify_input(contract)
    print(json.dumps({
        "status": "READY_FOR_ISOLATION_REVIEW_ONLY",
        "runtime_started": False,
        "container_created": False,
        "contract_sha256": contract_hash,
        "runner_sha256": sha256_file(RUNNER_PATH),
        "profile_sql_sha256": sha256_file(SQL_PATH),
        "input": input_result,
        "pinned_image_id": contract["runtime"]["image_id"],
    }, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--preflight-only", action="store_true", help="local hashes/TOC only; no Docker calls")
    action.add_argument("--run", action="store_true", help="requires exact fresh one-use Coordinator grant")
    action.add_argument("--cleanup-run-token", help="remove only the exact container in the owned receipt")
    action.add_argument("--recover-create-token", help="recover and remove only an ambiguous exact create attempt")
    parser.add_argument("--grant", type=Path, help="Coordinator execution-grant JSON inside repository")
    args = parser.parse_args(argv)
    try:
        if args.preflight_only:
            if args.grant:
                raise AuditError("preflight-only does not accept a runtime grant")
            return preflight()
        if not args.grant:
            raise AuditError("runtime or cleanup requires the exact Coordinator grant")
        if args.run:
            return run_audit(args.grant)
        if args.cleanup_run_token:
            return cleanup_from_receipt(args.grant, args.cleanup_run_token)
        return recover_create_attempt(args.grant, args.recover_create_token)
    except AuditError as exc:
        print(json.dumps({"status": "STOPPED", "reason": str(exc)}, indent=2), file=sys.stderr)
        return 2
    except Exception as exc:
        # Do not leak filesystem paths, Docker output, or unexpected data in a traceback.
        print(json.dumps({"status": "STOPPED", "reason": "unexpected_safe_failure", "error_type": type(exc).__name__}, indent=2), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
