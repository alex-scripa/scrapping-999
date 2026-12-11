"""Synthetic-only R13 Docker canary for pinned R8 images; never reads real inputs."""
from __future__ import annotations

import argparse
import ctypes
from ctypes import wintypes
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import select
import subprocess
import sys
import time
from typing import Any

try:
    from scripts import p02_legacy_audit as audit
except ModuleNotFoundError:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts import p02_legacy_audit as audit

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "docs/evidence/p02/r8-export/runtime-package/r13-runtime-corrections"
POST_REVIEW_EVIDENCE = EVIDENCE / "post-review-corrections"
CONTRACT_PATH = ROOT / "docs/evidence/p02/r8-export/runtime-package/r8-acl-corrections/topology-contract.json"
MEASURED_METADATA_PATH = ROOT / "docs/evidence/p02/r8-export/coordinator-cache-metadata.json"
DOCKER_ENDPOINT = "npipe:////./pipe/dockerDesktopLinuxEngine"
POSTGRES_ID = "sha256:b0f9560a2de083e2cc7382e75f808c7381a32852a7ec49117deedb300e552b24"
WORKER_ID = "sha256:184d2290ea0cec6fcd7bfc27a54643dd9b8010646dc04e13ea6137d9088f44a5"
CAP_ADD = ("CHOWN", "DAC_OVERRIDE", "FOWNER", "SETGID", "SETUID")
CAP_ADD_INSPECT = ("CAP_CHOWN", "CAP_DAC_OVERRIDE", "CAP_FOWNER", "CAP_SETGID", "CAP_SETUID")
POSTGRES_CMD = ["postgres", "-c", "listen_addresses=127.0.0.1,::1"]
WORKER_CODE = "import time;print('R13_CANARY_WORKER_STARTED',flush=True);time.sleep(240)"
WORKER_CMD = ["-u", "-c", WORKER_CODE]
RUN_RE = re.compile(r"[a-f0-9]{24}\Z")
CID_RE = re.compile(r"[a-f0-9]{64}\Z")
PHASE_SECONDS = {"engine": 5, "images": 10, "create": 10, "inspect": 8, "start": 8,
                 "mount_probe": 5, "readiness": 3, "worker_handshake": 5, "stop": 8, "remove": 8,
                 "socket_resolve": 5}
TOTAL_SECONDS = 300
CLEANUP_RESERVE_SECONDS = 132
MAX_REPORT_BYTES = 65536
AUTHORIZATION_PATH = EVIDENCE / "r13-authorizations/synthetic-canary-approved.json"
RESERVATION_ROOT = EVIDENCE / "r13-authorizations/consumed-runs"
MEASURED_IMAGE_LABELS = {
    "postgres": {},
    "worker": {"com.docker.compose.project": "scrapping-999",
                "com.docker.compose.service": "geo-importer",
                "com.docker.compose.version": "5.1.4"},
}
TMPFS_POSTGRES = {
    "/var/lib/postgresql/data": ("rw", "noexec", "nosuid", "nodev", 10 * 1024**3),
    "/var/run/postgresql": ("rw", "noexec", "nosuid", "nodev", 64 * 1024**2),
    "/tmp": ("rw", "noexec", "nosuid", "nodev", 512 * 1024**2),
}
TMPFS_WORKER = {"/tmp": ("rw", "noexec", "nosuid", "nodev", 512 * 1024**2)}


class CanaryError(RuntimeError):
    pass


def sha256_file(path: Path, *, deadline: float | None = None) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while True:
            if deadline is not None and time.monotonic() >= deadline:
                raise CanaryError("PIN_HASH_DEADLINE_EXCEEDED")
            chunk = stream.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def docker_executable_pin() -> tuple[str | None, str | None]:
    candidate = shutil.which("docker.exe") or shutil.which("docker")
    if not candidate:
        return None, None
    path = Path(candidate).resolve(strict=True)
    return str(path), sha256_file(path)


def run_pinned_docker(args: list[str], *, executable: str, endpoint: str, timeout: float,
                      deadline: float, stdout_limit_bytes: int) -> subprocess.CompletedProcess:
    """Run pinned Docker with a hard deadline and nonblocking, bounded stdout drain.

    No reader thread is used: after the direct child exits, an unrelated
    descendant may still hold the inherited pipe open. The parent drains only
    bytes already available and never waits for pipe EOF.
    """
    cutoff = min(time.monotonic() + max(0.001, timeout), deadline)
    if cutoff <= time.monotonic():
        raise CanaryError("DOCKER_COMMAND_DEADLINE_EXCEEDED")
    argv = [executable, "--host", endpoint, *args]
    try:
        process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                   stderr=subprocess.DEVNULL)
    except OSError:
        raise CanaryError("DOCKER_COMMAND_EXECUTION_FAILED") from None
    output = bytearray()
    if process.stdout is None:
        process.kill()
        raise CanaryError("DOCKER_STDOUT_PIPE_MISSING")

    def drain_available() -> bool:
        remaining = stdout_limit_bytes - len(output)
        try:
            if os.name == "nt":
                import msvcrt
                available = wintypes.DWORD()
                try:
                    descriptor = process.stdout.fileno()
                except (AttributeError, OSError, ValueError):
                    # Small deterministic test doubles do not expose OS handles.
                    chunk = process.stdout.read(min(remaining + 1, 65536))
                    if not chunk:
                        return False
                    if len(chunk) > remaining:
                        raise CanaryError("DOCKER_OUTPUT_LIMIT_EXCEEDED")
                    output.extend(chunk)
                    return True
                handle = msvcrt.get_osfhandle(descriptor)
                ok = ctypes.WinDLL("kernel32", use_last_error=True).PeekNamedPipe(
                    wintypes.HANDLE(handle), None, 0, None, ctypes.byref(available), None)
                if not ok:
                    if ctypes.get_last_error() == 109:  # ERROR_BROKEN_PIPE
                        return False
                    raise CanaryError("DOCKER_STDOUT_PEEK_FAILED")
                count = available.value
            else:
                ready, _, _ = select.select([process.stdout], [], [], 0)
                count = os.fstat(process.stdout.fileno()).st_size if ready else 0
                if ready and count == 0:
                    # Anonymous pipes report size zero; read at most the cap+1.
                    count = remaining + 1
            if count <= 0:
                return False
            chunk = os.read(process.stdout.fileno(), min(count, remaining + 1, 65536))
        except (OSError, ValueError):
            if process.poll() is not None:
                return False
            raise CanaryError("DOCKER_STDOUT_READ_FAILED") from None
        if not chunk:
            return False
        if len(chunk) > remaining:
            raise CanaryError("DOCKER_OUTPUT_LIMIT_EXCEEDED")
        output.extend(chunk)
        return True

    def close_stdout_pipe() -> None:
        if process.stdout is None or process.stdout.closed:
            return
        try:
            process.stdout.close()
        except (OSError, ValueError):
            pass

    def terminate_and_verify_child() -> None:
        """Kill and prove the Docker CLI is gone before returning to cleanup."""
        try:
            try:
                active = process.poll() is None
            except Exception:
                active = True
            if active:
                try:
                    process.kill()
                except OSError:
                    # The process can exit between poll and kill; wait/poll below
                    # is the authority for its final state.
                    pass
            remaining = cutoff - time.monotonic()
            if remaining <= 0:
                try:
                    if process.poll() is None:
                        raise CanaryError("DOCKER_COMMAND_CLEANUP_UNVERIFIED") from None
                except CanaryError:
                    raise
                except Exception:
                    raise CanaryError("DOCKER_COMMAND_CLEANUP_UNVERIFIED") from None
                return
            try:
                process.wait(timeout=remaining)
            except (subprocess.TimeoutExpired, OSError):
                pass
            try:
                stopped = process.poll() is not None
            except Exception:
                stopped = False
            if not stopped or time.monotonic() > cutoff:
                raise CanaryError("DOCKER_COMMAND_CLEANUP_UNVERIFIED") from None
        finally:
            close_stdout_pipe()

    timed_out = False
    overflow = False
    stdout_error: CanaryError | None = None
    while True:
        if time.monotonic() >= cutoff:
            timed_out = True
            break
        try:
            while drain_available():
                if time.monotonic() >= cutoff:
                    timed_out = True
                    break
        except CanaryError as exc:
            if str(exc) == "DOCKER_OUTPUT_LIMIT_EXCEEDED":
                overflow = True
            else:
                stdout_error = exc
                break
        if timed_out or overflow or process.poll() is not None:
            break
        time.sleep(min(0.005, max(0.0, cutoff - time.monotonic())))

    if timed_out or overflow or stdout_error is not None:
        terminate_and_verify_child()
    if stdout_error is not None:
        raise stdout_error
    # Drain only bytes already buffered at the kernel. A descendant can keep
    # the pipe open; pipe EOF is not part of completion or cleanup evidence.
    try:
        while drain_available():
            pass
    except CanaryError as exc:
        if str(exc) == "DOCKER_OUTPUT_LIMIT_EXCEEDED":
            overflow = True
        else:
            stdout_error = exc
    if stdout_error is not None and process.poll() is None:
        terminate_and_verify_child()
    if stdout_error is not None:
        raise stdout_error
    if process.poll() is None:
        raise CanaryError("DOCKER_COMMAND_CLEANUP_UNVERIFIED")
    if time.monotonic() > cutoff:
        raise CanaryError("DOCKER_COMMAND_DEADLINE_EXCEEDED")
    close_stdout_pipe()  # no reader thread is holding the pipe lock
    if time.monotonic() > cutoff:
        raise CanaryError("DOCKER_COMMAND_DEADLINE_EXCEEDED")
    if timed_out:
        raise CanaryError("DOCKER_COMMAND_DEADLINE_EXCEEDED")
    if overflow:
        raise CanaryError("DOCKER_OUTPUT_LIMIT_EXCEEDED")
    return subprocess.CompletedProcess(args=argv, returncode=process.returncode,
                                       stdout=bytes(output), stderr=b"")


def load_contract() -> dict:
    try:
        contract = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        raise CanaryError("R8_TOPOLOGY_CONTRACT_INVALID") from None
    if (contract.get("images", {}).get("postgres", {}).get("id") != POSTGRES_ID
            or contract.get("images", {}).get("worker", {}).get("id") != WORKER_ID
            or contract.get("authorization", {}).get("runtime_authorized") is not False):
        raise CanaryError("R8_PIN_OR_AUTHORIZATION_MISMATCH")
    return contract


def _mountinfo_failures(mountinfo: str, expected: dict[str, tuple[str, str, str, str, int]]) -> list[dict]:
    found: dict[str, list[dict]] = {}
    malformed = False
    for line in mountinfo.splitlines():
        fields = line.split()
        try:
            sep = fields.index("-")
            target, mount_options = fields[4], set(fields[5].split(","))
            fs_type, source = fields[sep + 1], fields[sep + 2]
            super_options = set(fields[sep + 3].split(","))
        except (IndexError, ValueError):
            malformed = True
            continue
        if target in expected:
            found.setdefault(target, []).append({"mount": mount_options, "super": super_options,
                                                 "type": fs_type, "source": source})
    failures = []
    if malformed:
        failures.append({"target": "<mountinfo>", "check": "format"})
    for target, (rw, noexec, nosuid, nodev, size_bytes) in expected.items():
        mounts = found.get(target, [])
        if len(mounts) != 1:
            failures.append({"target": target, "check": "exact_count"})
            continue
        item = mounts[0]
        # Docker's tmpfs mount must be writable both at the VFS mount and superblock layers.
        options = item["mount"]
        super_options = item["super"]
        sizes = [part for part in options | super_options if part.startswith("size=")]
        actual_size = audit.tmpfs_size_bytes(sizes[0]) if len(sizes) == 1 else None
        checks = {
            "type": item["type"] == "tmpfs",
            "source": item["source"] == "tmpfs",
            "mount_rw": rw in options and "ro" not in options,
            "super_rw": rw in super_options and "ro" not in super_options,
            "mount_noexec": noexec in options,
            "mount_nosuid": nosuid in options,
            "mount_nodev": nodev in options,
            "size": actual_size == size_bytes,
        }
        failures.extend({"target": target, "check": key} for key, ok in checks.items() if not ok)
    return failures


def _exact_mount_map(view: dict, role: str) -> list[str]:
    host = view.get("HostConfig") or {}
    declared = host.get("Tmpfs") or {}
    expected = TMPFS_POSTGRES if role == "postgres" else TMPFS_WORKER
    exact = {
        "/var/lib/postgresql/data": "rw,noexec,nosuid,nodev,size=10737418240",
        "/var/run/postgresql": "rw,noexec,nosuid,nodev,size=67108864",
        "/tmp": "rw,noexec,nosuid,nodev,size=536870912",
    } if role == "postgres" else {"/tmp": "rw,noexec,nosuid,nodev,size=536870912"}
    failures = []
    if declared != exact:
        failures.append("hostconfig_tmpfs")
    destinations = set()
    for mount in view.get("Mounts") or []:
        target = mount.get("Destination")
        destinations.add(target)
        if mount.get("Type") == "volume":
            failures.append("actual_volume_mount")
        elif mount.get("Type") == "bind":
            failures.append("unexpected_bind_mount")
        elif mount.get("Type") == "tmpfs":
            if target not in expected:
                failures.append("unexpected_tmpfs_mount")
        else:
            failures.append("unexpected_mount_type")
    if host.get("Binds") not in (None, []) or host.get("VolumesFrom") not in (None, []):
        failures.append("hostconfig_bind_or_volumes_from")
    if host.get("Mounts") not in (None, []):
        failures.append("hostconfig_mounts")
    return failures


def _capability_observation(host: dict) -> dict:
    """Expose only bounded capability tokens; never copy arbitrary inspect strings."""
    observed = {}
    for field in ("CapAdd", "CapDrop"):
        value = host.get(field)
        if value is None:
            observed[field] = value
        elif (isinstance(value, list) and len(value) <= 64
              and all(isinstance(item, str) and len(item) <= 128
                      and re.fullmatch(r"(?:CAP_)?[A-Z][A-Z0-9_]*", item) for item in value)):
            observed[field] = value
        elif isinstance(value, list):
            observed[field] = {"captured": False, "shape": "list", "count": len(value)}
        else:
            observed[field] = {"captured": False, "shape": type(value).__name__}
    return observed


def _capability_list_valid(value, *, allow_absent: bool = False) -> bool:
    if value is None:
        return allow_absent
    return (isinstance(value, list) and len(value) <= 64
            and all(isinstance(item, str) and len(item) <= 128
                    and re.fullmatch(r"(?:CAP_)?[A-Z][A-Z0-9_]*", item) for item in value))


def check_inspect(view: dict, *, cid: str, role: str, run_id: str, expected_state: str,
                  pg_id: str | None, contract: dict) -> list[str]:
    image = POSTGRES_ID if role == "postgres" else WORKER_ID
    name = f"/r13-r8-canary-{role}-{run_id}"
    network = "none" if role == "postgres" else f"container:{pg_id}"
    host = view.get("HostConfig") or {}
    config = view.get("Config") or {}
    cap_add = list(CAP_ADD_INSPECT) if role == "postgres" else []
    expected_tmpfs = TMPFS_POSTGRES if role == "postgres" else TMPFS_WORKER
    limits = contract["resource_caps"]
    memory = limits["postgres_memory_bytes" if role == "postgres" else "worker_memory_bytes"]
    cpu = limits["postgres_cpus" if role == "postgres" else "worker_cpus"]
    pids = limits["postgres_pids" if role == "postgres" else "worker_pids"]
    issues = check_container_ownership(view, cid=cid, role=role, run_id=run_id)
    if (view.get("State") or {}).get("Status") != expected_state:
        issues.append("container_state")
    if host.get("NetworkMode") != network:
        issues.append("network_mode")
    if host.get("PortBindings") not in (None, {}) or any(value not in (None, []) for value in
            ((view.get("NetworkSettings") or {}).get("Ports") or {}).values()):
        issues.append("host_ports")
    raw_cap_add = host.get("CapAdd")
    raw_cap_drop = host.get("CapDrop")
    cap_add_valid = _capability_list_valid(raw_cap_add, allow_absent=(role == "worker"))
    cap_drop_valid = _capability_list_valid(raw_cap_drop)
    observed_cap_add = [] if raw_cap_add is None else raw_cap_add
    if (not cap_add_valid or not cap_drop_valid or raw_cap_drop != ["ALL"]
            or sorted(observed_cap_add) != sorted(cap_add)):
        issues.append("capability_allowlist")
    if host.get("SecurityOpt") != ["no-new-privileges:true"]:
        issues.append("no_new_privileges")
    if (host.get("Memory") != memory or host.get("MemorySwap") != memory
            or host.get("NanoCpus") != int(float(cpu) * 1_000_000_000) or host.get("PidsLimit") != pids):
        issues.append("resource_limits")
    if (host.get("ReadonlyRootfs") is not True or host.get("RestartPolicy", {}).get("Name") != "no"
            or host.get("LogConfig", {}).get("Type") != "none"):
        issues.append("read_only_restart_logging")
    if config.get("User", "") != ("" if role == "postgres" else "65534:65534"):
        issues.append("container_user")
    if (config.get("Entrypoint") != (["docker-entrypoint.sh"] if role == "postgres" else ["python"])
            or (config.get("Cmd") or []) != (POSTGRES_CMD if role == "postgres" else WORKER_CMD)):
        issues.append("entrypoint_or_command")
    if host.get("Tmpfs") != ({
            "/var/lib/postgresql/data": "rw,noexec,nosuid,nodev,size=10737418240",
            "/var/run/postgresql": "rw,noexec,nosuid,nodev,size=67108864",
            "/tmp": "rw,noexec,nosuid,nodev,size=536870912"} if role == "postgres" else
            {"/tmp": "rw,noexec,nosuid,nodev,size=536870912"}):
        issues.append("tmpfs_declaration")
    issues.extend(_exact_mount_map(view, role))
    if role == "postgres":
        image_volumes = contract.get("images", {}).get("postgres", {}).get("declared_volumes", [])
        if image_volumes != ["/var/lib/postgresql/data"]:
            issues.append("pinned_image_volume_metadata_unexpected")
        actual_volume_targets = [item.get("Destination") for item in view.get("Mounts") or []
                                 if item.get("Type") == "volume"]
        if actual_volume_targets:
            issues.append("declared_pgdata_volume_not_shadowed_by_tmpfs")
    else:
        image_volumes = contract.get("images", {}).get("worker", {}).get("declared_volumes", [])
        if image_volumes:
            issues.append("worker_image_declares_volume")
    return issues


def expected_labels(role: str, run_id: str) -> dict[str, str]:
    return {**MEASURED_IMAGE_LABELS[role],
            "org.openai.codex.p02.r8.canary.run": run_id,
            "org.openai.codex.p02.r8.canary.role": role}


def check_container_ownership(view: dict, *, cid: str, role: str, run_id: str) -> list[str]:
    """Prove exact runner ownership without requiring runtime topology to be healthy."""
    image = POSTGRES_ID if role == "postgres" else WORKER_ID
    name = f"/r13-r8-canary-{role}-{run_id}"
    config = view.get("Config") or {}
    issues = []
    if view.get("Id") != cid or view.get("Image") != image or view.get("Name") != name:
        issues.append("exact_container_identity")
    if (config.get("Labels") or {}) != expected_labels(role, run_id):
        issues.append("image_and_canary_labels")
    return issues


def unexpected_volume_identities(view: dict, *, cid: str, role: str, phase: str) -> list[dict[str, Any]]:
    """Return exact observed Docker volume identities; missing fields stay explicit nulls."""
    identities = []
    for mount in view.get("Mounts") or []:
        if mount.get("Type") != "volume":
            continue
        identities.append({
            "container_id": cid,
            "role": role,
            "phase": phase,
            "volume": {key: mount.get(key) for key in
                       ("Name", "Driver", "Destination", "Source", "RW", "Propagation")},
        })
    return identities


class DockerSyntheticCanary:
    def __init__(self, *, run_id: str, contract: dict, total_seconds: int = TOTAL_SECONDS,
                 cleanup_reserve: int = CLEANUP_RESERVE_SECONDS,
                 pinned_plan: dict[str, Any] | None = None):
        if not RUN_RE.fullmatch(run_id):
            raise CanaryError("CANARY_RUN_ID_INVALID")
        if audit.DOCKER_ENDPOINT != DOCKER_ENDPOINT:
            raise CanaryError("DOCKER_ENDPOINT_PIN_MISMATCH")
        self.run_id = run_id
        self.contract = contract
        self.started = time.monotonic()
        self.total_deadline = self.started + total_seconds
        self.work_deadline = self.total_deadline - cleanup_reserve
        self.cleanup_mode = False
        self.created: dict[str, str] = {}
        self.pending_creates: dict[str, str] = {}
        self.cleanup_unverified: dict[str, str] = {}
        self.command_cleanup_unverified = False
        self.unexpected_volume_roles: set[str] = set()
        self.helper_path = Path(audit.__file__).resolve()
        self.runner_path = Path(__file__).resolve()
        self.launcher_path = Path(sys.executable).resolve()
        self.helper_sha256 = (pinned_plan or {}).get("helper_sha256", sha256_file(self.helper_path))
        self.runner_sha256 = (pinned_plan or {}).get("script_sha256", sha256_file(self.runner_path))
        self.launcher_sha256 = (pinned_plan or {}).get("python_launcher_sha256", sha256_file(self.launcher_path))
        if pinned_plan is None:
            self.docker_executable, self.docker_executable_sha256 = docker_executable_pin()
        else:
            self.docker_executable = pinned_plan.get("docker_executable")
            self.docker_executable_sha256 = pinned_plan.get("docker_executable_sha256")
        self.report: dict[str, Any] = {
            "status": "RUNNING_SYNTHETIC_CANARY", "run_id": run_id,
            "endpoint": DOCKER_ENDPOINT, "images": {"postgres": POSTGRES_ID, "worker": WORKER_ID},
            "containers": {}, "checks": {}, "cleanup": {}, "docker_called": False,
            "unexpected_volumes": [],
            "source_backup_or_export_read": False, "key_accessed": False,
            "database_query": False, "real_rows": False, "docker_volume_created_by_runner": False,
            "raw_mountinfo_persisted": False, "cleanup_complete": False,
        }

    def _deadline(self) -> float:
        return self.total_deadline if self.cleanup_mode else self.work_deadline

    def _docker(self, args: list[str], *, phase: str, cap: int = 8192,
                allow_nonzero: bool = False, operation_deadline: float | None = None) -> tuple[int, str]:
        if self.command_cleanup_unverified:
            self.report["cleanup"]["docker_cli"] = "UNVERIFIED_CHILD_ACTIVE"
            self.report["cleanup_complete"] = False
            raise CanaryError("DOCKER_COMMAND_CLEANUP_UNVERIFIED")
        deadline = min(self._deadline(), operation_deadline) if operation_deadline is not None else self._deadline()
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise CanaryError("CLEANUP_DEADLINE_EXHAUSTED" if self.cleanup_mode else "TOTAL_WORK_DEADLINE_EXHAUSTED")
        seconds = min(PHASE_SECONDS[phase], remaining)
        operation_cutoff = min(deadline, time.monotonic() + seconds)
        try:
            if (sha256_file(self.helper_path, deadline=deadline) != self.helper_sha256
                    or sha256_file(self.runner_path, deadline=deadline) != self.runner_sha256
                    or sha256_file(self.launcher_path, deadline=deadline) != self.launcher_sha256
                    or self.docker_executable is None
                    or sha256_file(Path(self.docker_executable), deadline=deadline) != self.docker_executable_sha256):
                raise CanaryError("PINNED_DOCKER_HELPER_OR_EXECUTABLE_CHANGED")
            if time.monotonic() >= operation_cutoff:
                raise CanaryError("CLEANUP_DEADLINE_EXHAUSTED" if self.cleanup_mode else "TOTAL_WORK_DEADLINE_EXHAUSTED")
            self.report["docker_called"] = True
            result = run_pinned_docker(args, executable=self.docker_executable,
                                       endpoint=DOCKER_ENDPOINT, timeout=seconds,
                                       deadline=operation_cutoff, stdout_limit_bytes=cap)
        except CanaryError as exc:
            if str(exc) == "DOCKER_COMMAND_CLEANUP_UNVERIFIED":
                self.command_cleanup_unverified = True
                self.report["cleanup"]["docker_cli"] = "UNVERIFIED_CHILD_ACTIVE"
                self.report["cleanup_complete"] = False
            raise
        except Exception:
            raise CanaryError("DOCKER_COMMAND_EXECUTION_FAILED") from None
        try:
            output = result.stdout.decode("utf-8", "strict").strip()
        except UnicodeError:
            raise CanaryError("DOCKER_OUTPUT_ENCODING_INVALID") from None
        if result.returncode != 0 and not allow_nonzero:
            raise CanaryError("DOCKER_COMMAND_RETURNED_NONZERO")
        return result.returncode, output

    def _require_daemon(self) -> None:
        code, _ = self._docker(["info", "--format", "{{.OSType}}|{{.Architecture}}"], phase="engine", cap=512,
                               allow_nonzero=True)
        if code != 0:
            raise CanaryError("DOCKER_ENGINE_UNAVAILABLE")
        code, output = self._docker(["image", "ls", "--no-trunc", "--quiet"], phase="images", cap=65536,
                                    allow_nonzero=True)
        if code != 0:
            raise CanaryError("DOCKER_IMAGE_LIST_FAILED")
        ids = set(output.splitlines())
        missing = [image for image in (POSTGRES_ID, WORKER_ID) if image not in ids]
        if missing:
            self.report["image_availability"] = {"status": "EXACT_PIN_NOT_PRESENT", "missing": missing,
                                                  "docker_error": False, "pull_attempted": False}
            raise CanaryError("PINNED_IMAGE_NOT_PRESENT_LOCALLY")
        self.report["image_availability"] = {"status": "EXACT_PINS_PRESENT", "docker_error": False,
                                              "pull_attempted": False}
        for role, image in (("postgres", POSTGRES_ID), ("worker", WORKER_ID)):
            _, raw = self._docker(["image", "inspect", "--format", "{{json .}}", image], phase="images", cap=16384)
            try:
                image_view = json.loads(raw)
            except json.JSONDecodeError:
                raise CanaryError("PINNED_IMAGE_INSPECT_INVALID") from None
            if image_view.get("Id") != image:
                raise CanaryError("PINNED_IMAGE_ID_MISMATCH")
            image_labels = (image_view.get("Config") or {}).get("Labels") or {}
            if image_labels != MEASURED_IMAGE_LABELS[role]:
                raise CanaryError("PINNED_IMAGE_LABEL_METADATA_MISMATCH")
            volumes = sorted((image_view.get("Config") or {}).get("Volumes") or {})
            expected = ["/var/lib/postgresql/data"] if role == "postgres" else []
            if volumes != expected:
                raise CanaryError("PINNED_IMAGE_VOLUME_METADATA_MISMATCH")
            self.report.setdefault("image_metadata", {})[role] = {
                "id_matches": True, "declared_volumes": volumes,
                "measured_inherited_labels": image_labels,
                "pgdata_declared_volume_expected_to_be_shadowed": role == "postgres"}
            # Make the locally observed image metadata contract part of later inspect checks.
            self.contract.setdefault("images", {}).setdefault(role, {})["declared_volumes"] = volumes

    def _labels(self, role: str) -> list[str]:
        return ["--label", f"org.openai.codex.p02.r8.canary.run={self.run_id}",
                "--label", f"org.openai.codex.p02.r8.canary.role={role}"]

    def _assert_container_name_absent(self, name: str) -> None:
        code, output = self._docker(["ps", "--all", "--no-trunc", "--quiet", "--filter", f"name=^/{name}$"],
                                    phase="inspect", cap=1024, allow_nonzero=True)
        if code != 0:
            raise CanaryError("DOCKER_NAME_PRESENCE_QUERY_FAILED")
        if output:
            raise CanaryError("CANARY_CONTAINER_NAME_ALREADY_EXISTS")

    def _create_postgres(self) -> str:
        caps = self.contract["resource_caps"]
        name = f"r13-r8-canary-postgres-{self.run_id}"
        self._assert_container_name_absent(name)
        password = secrets.token_urlsafe(36)
        args = ["create", "--pull=never", "--name", name, *self._labels("postgres"),
                "--network=none", "--no-healthcheck", "--restart=no", "--log-driver=none",
                "--memory", str(caps["postgres_memory_bytes"]), "--memory-swap", str(caps["postgres_memory_bytes"]),
                "--cpus", str(caps["postgres_cpus"]), "--pids-limit", str(caps["postgres_pids"]), "--read-only",
                "--cap-drop=ALL", *[x for cap in CAP_ADD for x in ("--cap-add", cap)],
                "--security-opt=no-new-privileges:true", "--tmpfs", "/var/lib/postgresql/data:rw,noexec,nosuid,nodev,size=10737418240",
                "--tmpfs", "/var/run/postgresql:rw,noexec,nosuid,nodev,size=67108864",
                "--tmpfs", "/tmp:rw,noexec,nosuid,nodev,size=536870912",
                "--shm-size", str(caps["shm_bytes"]),
                "--env", "POSTGRES_USER=r13_canary", "--env", "POSTGRES_DB=r13_canary",
                "--env", "POSTGRES_PASSWORD=" + password,
                "--entrypoint", "docker-entrypoint.sh", POSTGRES_ID, *POSTGRES_CMD]
        self.pending_creates["postgres"] = name
        code, cid = self._docker(args, phase="create", cap=256, allow_nonzero=True)
        if code != 0:
            raise CanaryError("POSTGRES_CREATE_FAILED")
        if not CID_RE.fullmatch(cid):
            raise CanaryError("POSTGRES_CREATE_ID_INVALID")
        self.created["postgres"] = cid
        self.pending_creates.pop("postgres", None)
        self.report["containers"]["postgres"] = {"id": cid, "name": name, "created": True}
        return cid

    def _create_worker(self, pg_id: str) -> str:
        caps = self.contract["resource_caps"]
        name = f"r13-r8-canary-worker-{self.run_id}"
        self._assert_container_name_absent(name)
        args = ["create", "--pull=never", "--name", name, *self._labels("worker"),
                "--network=container:" + pg_id, "--no-healthcheck", "--restart=no", "--log-driver=none",
                "--memory", str(caps["worker_memory_bytes"]), "--memory-swap", str(caps["worker_memory_bytes"]),
                "--cpus", str(caps["worker_cpus"]), "--pids-limit", str(caps["worker_pids"]), "--read-only",
                "--cap-drop=ALL", "--security-opt=no-new-privileges:true", "--user", "65534:65534",
                "--tmpfs", "/tmp:rw,noexec,nosuid,nodev,size=536870912",
                "--entrypoint", "python", WORKER_ID, *WORKER_CMD]
        self.pending_creates["worker"] = name
        code, cid = self._docker(args, phase="create", cap=256, allow_nonzero=True)
        if code != 0:
            raise CanaryError("WORKER_CREATE_FAILED")
        if not CID_RE.fullmatch(cid):
            raise CanaryError("WORKER_CREATE_ID_INVALID")
        self.created["worker"] = cid
        self.pending_creates.pop("worker", None)
        self.report["containers"]["worker"] = {"id": cid, "name": name, "created": True}
        return cid

    def _inspect(self, cid: str, role: str, *, pg_id: str | None, state: str) -> dict:
        _, raw = self._docker(["inspect", "--format", "{{json .}}", cid], phase="inspect", cap=32768)
        try:
            view = json.loads(raw)
        except json.JSONDecodeError:
            raise CanaryError("CONTAINER_INSPECT_INVALID") from None
        self._record_unexpected_volumes(view, cid=cid, role=role, phase=state)
        issues = check_inspect(view, cid=cid, role=role, run_id=self.run_id,
                               expected_state=state, pg_id=pg_id, contract=self.contract)
        check = {"role": role, "phase": state, "passed": not issues, "issues": issues}
        if "capability_allowlist" in issues:
            check["capability_observation"] = _capability_observation(view.get("HostConfig") or {})
        self.report.setdefault("inspect_checks", []).append(check)
        mounts = view.get("Mounts") or []
        volume_targets = sorted(item.get("Destination", "") for item in mounts if item.get("Type") == "volume")
        bind_targets = sorted(item.get("Destination", "") for item in mounts if item.get("Type") == "bind")
        tmpfs_targets = sorted(item.get("Destination", "") for item in mounts if item.get("Type") == "tmpfs")
        self.report.setdefault("mount_summaries", []).append({
            "role": role, "phase": state, "bind_mount_count": len(bind_targets),
            "bind_targets": bind_targets, "volume_mount_count": len(volume_targets),
            "volume_targets": volume_targets, "runtime_tmpfs_targets": tmpfs_targets,
            "declared_pgdata_volume_shadowed": (role != "postgres" or
                ("/var/lib/postgresql/data" in ((view.get("HostConfig") or {}).get("Tmpfs") or {})
                 and "/var/lib/postgresql/data" not in volume_targets))})
        if issues:
            raise CanaryError(f"{role.upper()}_INSPECT_CONTRACT_MISMATCH")
        return view

    def _record_unexpected_volumes(self, view: dict, *, cid: str, role: str, phase: str) -> None:
        identities = unexpected_volume_identities(view, cid=cid, role=role, phase=phase)
        if not identities:
            return
        self.unexpected_volume_roles.add(role)
        self.report["docker_volume_created_by_runner"] = "UNVERIFIED_UNEXPECTED_VOLUME"
        known = self.report["unexpected_volumes"]
        for identity in identities:
            if identity not in known:
                known.append(identity)

    def _tmpfs(self, cid: str, role: str) -> None:
        expected = dict(TMPFS_POSTGRES if role == "postgres" else TMPFS_WORKER)
        socket_target = None
        if role == "postgres":
            _, resolved = self._docker(["exec", cid, "readlink", "-f", "/var/run/postgresql"],
                                       phase="socket_resolve", cap=256)
            socket_target = resolved.strip()
            if socket_target not in audit.SOCKET_PATH_ALIASES:
                raise CanaryError("POSTGRES_SOCKET_ALIAS_UNVERIFIED")
            expected.pop("/var/run/postgresql")
            expected[socket_target] = TMPFS_POSTGRES["/var/run/postgresql"]
            self.report["postgres_socket_target"] = socket_target
        _, mountinfo = self._docker(["exec", cid, "cat", "/proc/self/mountinfo"], phase="mount_probe", cap=65536)
        issues = _mountinfo_failures(mountinfo, expected)
        if role == "postgres":
            alias_count = sum(line.split()[4] in audit.SOCKET_PATH_ALIASES
                              for line in mountinfo.splitlines() if len(line.split()) > 5)
            if alias_count != 1:
                issues.append({"target": "<postgres_socket_alias>", "check": "canonical_alias_count"})
        self.report.setdefault("effective_tmpfs", []).append({"role": role, "passed": not issues,
                                                                "targets_verified": len(expected),
                                                                "socket_target": socket_target,
                                                                "issues": issues})
        if issues:
            raise CanaryError(f"{role.upper()}_EFFECTIVE_TMPFS_MISMATCH")

    def _wait_postgres_tcp(self, cid: str) -> None:
        deadline = min(self.work_deadline, time.monotonic() + 25)
        attempts = 0
        while time.monotonic() < deadline:
            attempts += 1
            code, _ = self._docker(["exec", cid, "pg_isready", "-q", "-h", "127.0.0.1", "-p", "5432",
                                    "-U", "r13_canary", "-d", "r13_canary"], phase="readiness", cap=256,
                                   allow_nonzero=True, operation_deadline=deadline)
            if code == 0:
                self.report["postgres_tcp_readiness"] = {"status": "READY", "host": "127.0.0.1",
                                                         "port": 5432, "attempts": attempts}
                return
            time.sleep(min(0.5, max(0.0, deadline - time.monotonic())))
        self.report["postgres_tcp_readiness"] = {"status": "TIMEOUT", "host": "127.0.0.1",
                                                 "port": 5432, "attempts": attempts}
        raise CanaryError("POSTGRES_TCP_READINESS_TIMEOUT")

    def _worker_handshake(self, cid: str) -> None:
        code = "import sys;print('R13_WORKER_HANDSHAKE_OK');sys.exit(0)"
        _, output = self._docker(["exec", cid, "python", "-I", "-c", code], phase="worker_handshake", cap=256)
        if output != "R13_WORKER_HANDSHAKE_OK":
            raise CanaryError("WORKER_HANDSHAKE_MISMATCH")
        self.report["worker_handshake"] = {"status": "PASS", "main_process_kept_alive": True}

    def run(self) -> dict:
        pg_id = worker_id = None
        primary_error = None
        try:
            self._require_daemon()
            pg_id = self._create_postgres()
            self._inspect(pg_id, "postgres", pg_id=None, state="created")
            self._docker(["start", pg_id], phase="start", cap=256)
            self._tmpfs(pg_id, "postgres")
            self._wait_postgres_tcp(pg_id)
            self._inspect(pg_id, "postgres", pg_id=None, state="running")
            worker_id = self._create_worker(pg_id)
            self._inspect(worker_id, "worker", pg_id=pg_id, state="created")
            self._docker(["start", worker_id], phase="start", cap=256)
            self._tmpfs(worker_id, "worker")
            self._worker_handshake(worker_id)
            self._inspect(worker_id, "worker", pg_id=pg_id, state="running")
            # Ensure PostgreSQL remained running after the shared-namespace worker probe.
            self._inspect(pg_id, "postgres", pg_id=None, state="running")
            self.report["status"] = "SYNTHETIC_CANARY_CHECKS_PASS_CLEANUP_PENDING"
        except Exception as exc:
            primary_error = str(exc) if re.fullmatch(r"[A-Z0-9_]+", str(exc)) else "CANARY_PHASE_FAILED"
            self.report["status"] = "SYNTHETIC_CANARY_FAILED"
            self.report["failure_code"] = primary_error
        self.cleanup_mode = True
        cleanup_failed = False
        if self.command_cleanup_unverified:
            cleanup_failed = True
            for role in ("worker", "postgres"):
                if role in self.created or role in self.pending_creates:
                    self.report["cleanup"][role] = "UNVERIFIED_DOCKER_CLI_CHILD_ACTIVE"
        else:
            self._recover_pending_creates(pg_id)
            for role in ("worker", "postgres"):
                cid = self.created.get(role)
                if cid is None:
                    continue
                status = self._remove_owned_exact(role, cid, pg_id)
                if self.command_cleanup_unverified:
                    status = "UNVERIFIED_DOCKER_CLI_CHILD_ACTIVE"
                self.report["cleanup"][role] = status
                cleanup_failed = cleanup_failed or status != "ABSENT"
                if self.command_cleanup_unverified:
                    for remaining_role in ("worker", "postgres"):
                        if remaining_role in self.created and remaining_role not in self.report["cleanup"]:
                            self.report["cleanup"][remaining_role] = "UNVERIFIED_DOCKER_CLI_CHILD_ACTIVE"
                    cleanup_failed = True
                    break
        for role, status in self.cleanup_unverified.items():
            self.report["cleanup"][role] = status
            cleanup_failed = True
        self.report["cleanup_complete"] = not cleanup_failed
        if cleanup_failed:
            self.report["status"] = "SYNTHETIC_CANARY_FAILED_CLEANUP_UNVERIFIED"
        elif primary_error is None:
            self.report["status"] = "SYNTHETIC_CANARY_PASS_CLEANED"
        self.report["elapsed_seconds"] = round(time.monotonic() - self.started, 3)
        return self.report

    def _presence(self, cid: str) -> str:
        if not CID_RE.fullmatch(cid):
            return "ERROR"
        try:
            code, output = self._docker(["ps", "--all", "--no-trunc", "--quiet", "--filter", f"id={cid}"],
                                        phase="inspect", cap=1024, allow_nonzero=True)
        except CanaryError:
            return "ERROR"
        if code != 0:
            return "ERROR"
        return "PRESENT" if cid in output.splitlines() else "ABSENT"

    def _recover_created_id(self, name: str, role: str) -> tuple[str, str | None]:
        try:
            code, output = self._docker(["ps", "--all", "--no-trunc", "--quiet", "--filter", f"name=^/{name}$",
                                         "--filter", f"label=org.openai.codex.p02.r8.canary.run={self.run_id}",
                                         "--filter", f"label=org.openai.codex.p02.r8.canary.role={role}"],
                                        phase="inspect", cap=1024, allow_nonzero=True)
        except CanaryError:
            return "QUERY_ERROR", None
        if code != 0:
            return "QUERY_ERROR", None
        ids = output.splitlines()
        if len(ids) == 0:
            return "NO_EXACT_ID", None
        if len(ids) != 1 or not CID_RE.fullmatch(ids[0]):
            return "AMBIGUOUS_ID_SET", None
        cid = ids[0]
        try:
            _, raw = self._docker(["inspect", "--format", "{{json .}}", cid], phase="inspect", cap=32768)
            view = json.loads(raw)
        except Exception:
            return "IDENTITY_UNVERIFIED", None
        if check_container_ownership(view, cid=cid, role=role, run_id=self.run_id):
            return "IDENTITY_MISMATCH", None
        self._record_unexpected_volumes(view, cid=cid, role=role, phase="ambiguous_create_recovery")
        return "RECOVERED_EXACT_ID", cid

    def _recover_pending_creates(self, pg_id: str | None) -> None:
        for role, name in list(self.pending_creates.items()):
            state, cid = self._recover_created_id(name, role)
            if state == "RECOVERED_EXACT_ID" and cid is not None:
                self.created[role] = cid
                self.report["containers"][role] = {"id": cid, "name": name,
                                                   "created": True, "create_response_lost": True}
            else:
                self.cleanup_unverified[role] = "UNVERIFIED_" + state
            self.pending_creates.pop(role, None)

    def _remove_owned_exact(self, role: str, cid: str, pg_id: str | None) -> str:
        # An observed volume has independent persistence and identity. Do not
        # stop/remove its container automatically; retain exact identity and
        # force cleanup UNVERIFIED for explicit recovery.
        if role in self.unexpected_volume_roles:
            return "UNVERIFIED_UNEXPECTED_VOLUME"
        try:
            _, raw = self._docker(["inspect", "--format", "{{json .}}", cid], phase="inspect", cap=32768)
            view = json.loads(raw)
            self._record_unexpected_volumes(view, cid=cid, role=role, phase="cleanup_precheck")
            if role in self.unexpected_volume_roles:
                return "UNVERIFIED_UNEXPECTED_VOLUME"
            state_name = (view.get("State") or {}).get("Status")
            if state_name not in {"created", "running", "exited"}:
                return "OWNERSHIP_OR_STATE_UNVERIFIED"
            # Cleanup authority depends only on the exact owned identity. A topology
            # mismatch must not prevent removal of our own exact container.
            issues = check_container_ownership(view, cid=cid, role=role, run_id=self.run_id)
            if issues:
                return "OWNERSHIP_CONTRACT_MISMATCH"
        except CanaryError:
            presence = self._presence(cid)
            return "ABSENT" if presence == "ABSENT" else "DOCKER_ERROR_OR_OWNERSHIP_UNVERIFIED"
        except (ValueError, TypeError):
            return "OWNERSHIP_OR_INSPECT_UNVERIFIED"
        state = view.get("State") or {}
        if state.get("Running") is True:
            try:
                self._docker(["stop", "--time", "2", cid], phase="stop", cap=256, allow_nonzero=True)
            except CanaryError:
                return "DOCKER_STOP_ERROR"
            try:
                _, raw = self._docker(["inspect", "--format", "{{json .}}", cid], phase="inspect", cap=32768)
                stopped = json.loads(raw)
                mounts = stopped.get("Mounts")
                if not isinstance(mounts, list):
                    return "UNVERIFIED_POST_STOP_MOUNTS"
                self._record_unexpected_volumes(stopped, cid=cid, role=role, phase="post_stop")
                if role in self.unexpected_volume_roles:
                    return "UNVERIFIED_UNEXPECTED_VOLUME"
                if (stopped.get("Id") != cid or (stopped.get("State") or {}).get("Running") is not False
                        or check_container_ownership(stopped, cid=cid, role=role, run_id=self.run_id)):
                    return "OWNERSHIP_AFTER_STOP_UNVERIFIED"
            except Exception:
                return "DOCKER_INSPECT_AFTER_STOP_ERROR"
        presence = self._presence(cid)
        if presence == "ABSENT":
            return "ABSENT"
        if presence != "PRESENT":
            return "DOCKER_ERROR_PRESENCE_UNVERIFIED"
        try:
            self._docker(["rm", cid], phase="remove", cap=256, allow_nonzero=True)
        except CanaryError:
            return "DOCKER_REMOVE_ERROR"
        absence = self._presence(cid)
        return "ABSENT" if absence == "ABSENT" else ("DOCKER_ERROR_PRESENCE_UNVERIFIED" if absence == "ERROR" else "STILL_PRESENT")


def plan(contract: dict) -> dict:
    docker_executable, docker_executable_sha256 = docker_executable_pin()
    document = {
        "status": "PLAN_ONLY_NOT_EXECUTED",
        "launcher": str(Path(sys.executable).resolve()),
        "launcher_sha256": sha256_file(Path(sys.executable).resolve()),
        "script_sha256": sha256_file(Path(__file__).resolve()),
        "helper_path": str(Path(audit.__file__).resolve()),
        "helper_sha256": sha256_file(Path(audit.__file__).resolve()),
        "python_launcher": str(Path(sys.executable).resolve()),
        "python_launcher_sha256": sha256_file(Path(sys.executable).resolve()),
        "docker_executable": docker_executable,
        "docker_executable_sha256": docker_executable_sha256,
        "measured_metadata_source": str(MEASURED_METADATA_PATH.resolve()),
        "measured_metadata_source_sha256": sha256_file(MEASURED_METADATA_PATH),
        "contract_sha256": sha256_file(CONTRACT_PATH),
        "docker_endpoint": DOCKER_ENDPOINT,
        "authorization": {"path": str(AUTHORIZATION_PATH.resolve()),
                         "scope": "R13_SYNTHETIC_ONLY_DOCKER_CANARY",
                         "reservation": "O_EXCL run-id record before the first Docker subprocess",
                         "reservation_root": str(RESERVATION_ROOT.resolve())},
        "docker_calls": False,
        "real_input_key_database_or_export": False,
        "pinned_images": {"postgres": POSTGRES_ID, "worker": WORKER_ID},
        "measured_inherited_image_labels": MEASURED_IMAGE_LABELS,
        "ownership_contract": "exact id/image/name plus measured image labels and exact run/role labels; cleanup does not require topology pass",
        "worker_keepalive": {"command": ["python", *WORKER_CMD], "sleep_seconds": 240,
                             "bounded_beyond_total_run": True,
                             "readiness_handshake": "docker exec prints exact fixed marker while main process remains running"},
        "postgres_readiness": {"command": ["pg_isready", "-q", "-h", "127.0.0.1", "-p", "5432"],
                               "after_effective_tmpfs": True, "deadline_seconds": 25},
        "deadlines": {"total_seconds": TOTAL_SECONDS, "cleanup_reserve_seconds": CLEANUP_RESERVE_SECONDS,
                      "per_command_seconds": PHASE_SECONDS},
        "cleanup": {"order": ["worker", "postgres"], "identity_before_remove": True,
                    "force": False, "verify_exact_id_absent": True,
                    "absence_distinct_from_docker_error": True,
                    "per_container_worst_case_seconds": 48,
                    "two_container_chains_seconds": 96,
                    "ambiguous_create_recovery_seconds": 16,
                    "cleanup_reserve_seconds": CLEANUP_RESERVE_SECONDS,
                    "headroom_seconds": CLEANUP_RESERVE_SECONDS - 112,
                    "helper_wait_and_pipe_drain_share_hard_deadline": True,
                    "unexpected_volume": "record_exact_identity; do_not_stop_or_remove_container; cleanup_UNVERIFIED"},
        "stdout_deadline": {"reader_thread": False,
                            "windows_strategy": "PeekNamedPipe then bounded os.read; never wait for EOF",
                            "descendant_inheriting_stdout": "does_not_block_parent_after_direct_child_exit",
                            "blocking_close_after_reader_join": False},
        "report_write_failure": {"stderr_preserves": ["docker_called", "run_id", "cleanup",
                                                       "cleanup_complete", "unexpected_volumes"]},
        "volume_contract": {"postgres_image_declared_volume": "/var/lib/postgresql/data",
                            "actual_volume_mounts_allowed": False,
                            "tmpfs_shadow_and_mountinfo_rw_required": True,
                            "unexpected_volume_identity_fields": ["Name", "Driver", "Destination",
                                                                  "Source", "RW", "Propagation"],
                            "docker_volume_created_by_runner_on_observation": "UNVERIFIED_UNEXPECTED_VOLUME"},
    }
    document["approval_plan_sha256"] = hashlib.sha256(json.dumps(document, sort_keys=True).encode()).hexdigest()
    return document


def _write_report(report: dict) -> Path:
    raw = json.dumps(report, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8") + b"\n"
    if len(raw) > MAX_REPORT_BYTES:
        raise CanaryError("CANARY_REPORT_SIZE_LIMIT")
    target_root = EVIDENCE / "run-state-r13"
    target_root.mkdir(parents=True, exist_ok=True)
    target = target_root / f"{report['run_id']}-canary.json"
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    return target


def _check_approval(script_hash: str, plan_hash: str, run_id: str) -> None:
    approval_root = EVIDENCE / "r13-authorizations"
    try:
        resolved = AUTHORIZATION_PATH.resolve(strict=True)
        doc = json.loads(resolved.read_text(encoding="utf-8"))
    except Exception:
        raise CanaryError("INDEPENDENT_CANARY_AUTHORIZATION_REQUIRED") from None
    if resolved.parent != approval_root.resolve() or doc != {
            "verdict": "APPROVE", "scope": "R13_SYNTHETIC_ONLY_DOCKER_CANARY",
            "script_sha256": script_hash, "plan_sha256": plan_hash,
            "run_id": run_id,
            "issued_by_coordinator": True, "docker_canary_authorized": True}:
        raise CanaryError("INDEPENDENT_CANARY_AUTHORIZATION_MISMATCH")


def _reserve_run_once(run_id: str, plan_hash: str) -> Path:
    if not RUN_RE.fullmatch(run_id):
        raise CanaryError("CANARY_RUN_ID_INVALID")
    RESERVATION_ROOT.mkdir(parents=True, exist_ok=True)
    target = RESERVATION_ROOT / f"{run_id}.json"
    payload = json.dumps({"scope": "R13_SYNTHETIC_ONLY_DOCKER_CANARY",
                          "run_id": run_id, "approval_plan_sha256": plan_hash,
                          "reserved_before_docker": True}, sort_keys=True).encode("utf-8") + b"\n"
    try:
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        raise CanaryError("CANARY_RUN_ALREADY_RESERVED") from None
    with os.fdopen(fd, "wb") as stream:
        stream.write(payload)
        stream.flush()
        os.fsync(stream.fileno())
    return target


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--plan-only", action="store_true")
    mode.add_argument("--run", action="store_true")
    parser.add_argument("--run-id")
    args = parser.parse_args(argv)
    canary_run: DockerSyntheticCanary | None = None
    run_id = args.run_id
    runtime_started = False
    try:
        contract = load_contract()
        plan_doc = plan(contract)
        if args.plan_only:
            print(json.dumps(plan_doc, sort_keys=True))
            return 0
        if not args.run_id:
            raise CanaryError("INDEPENDENT_CANARY_AUTHORIZATION_REQUIRED")
        if not plan_doc.get("docker_executable") or not plan_doc.get("docker_executable_sha256"):
            raise CanaryError("PINNED_DOCKER_EXECUTABLE_UNAVAILABLE")
        _check_approval(plan_doc["script_sha256"], plan_doc["approval_plan_sha256"], args.run_id)
        _reserve_run_once(args.run_id, plan_doc["approval_plan_sha256"])
        canary_run = DockerSyntheticCanary(run_id=args.run_id, contract=contract, pinned_plan=plan_doc)
        runtime_started = True
        result = canary_run.run()
        report_path = _write_report(result)
        print(json.dumps({"status": result["status"], "report_path": report_path.relative_to(ROOT).as_posix(),
                          "docker_called": result["docker_called"], "cleanup": result["cleanup"]}, sort_keys=True))
        return 0 if result["status"] == "SYNTHETIC_CANARY_PASS_CLEANED" else 2
    except (CanaryError, OSError, ValueError) as exc:
        code = str(exc) if re.fullmatch(r"[A-Z0-9_]+", str(exc)) else "R13_CANARY_REFUSED_OR_FAILED"
        # Preserve run provenance after runtime even when the success report
        # cannot be written. This stderr record is the last-resort evidence.
        state = canary_run.report if canary_run is not None else {}
        failure = {"status": "R13_CANARY_REFUSED_OR_FAILED", "code": code,
                   "docker_called": bool(state.get("docker_called", False)),
                   "run_id": run_id if runtime_started else None,
                   "cleanup": state.get("cleanup", {}),
                   "cleanup_complete": state.get("cleanup_complete", False),
                   "unexpected_volumes": state.get("unexpected_volumes", [])}
        print(json.dumps(failure, sort_keys=True), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
