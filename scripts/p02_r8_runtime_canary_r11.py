"""Synthetic-only R11 Docker canary for pinned R8 images; never reads real inputs."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import sys
import time
from typing import Any

try:
    from scripts import p02_legacy_audit as audit
except ModuleNotFoundError:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts import p02_legacy_audit as audit

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "docs/evidence/p02/r8-export/runtime-package/r11-runtime-corrections"
APPROVAL_PATH = EVIDENCE / "r11-authorizations/synthetic-canary-approved.json"
CONTRACT_PATH = ROOT / "docs/evidence/p02/r8-export/runtime-package/r8-acl-corrections/topology-contract.json"
DOCKER_ENDPOINT = "npipe:////./pipe/dockerDesktopLinuxEngine"
POSTGRES_ID = "sha256:b0f9560a2de083e2cc7382e75f808c7381a32852a7ec49117deedb300e552b24"
WORKER_ID = "sha256:184d2290ea0cec6fcd7bfc27a54643dd9b8010646dc04e13ea6137d9088f44a5"
CAP_ADD = ("CHOWN", "DAC_OVERRIDE", "FOWNER", "SETGID", "SETUID")
POSTGRES_CMD = ["postgres", "-c", "listen_addresses=127.0.0.1,::1"]
WORKER_CODE = "import time;print('R11_CANARY_WORKER_STARTED',flush=True);time.sleep(240)"
WORKER_CMD = ["-u", "-c", WORKER_CODE]
RUN_RE = re.compile(r"[a-f0-9]{24}\Z")
CID_RE = re.compile(r"[a-f0-9]{64}\Z")
PHASE_SECONDS = {"engine": 5, "images": 10, "create": 10, "inspect": 8, "start": 8,
                 "mount_probe": 5, "readiness": 3, "worker_handshake": 5, "stop": 8, "remove": 8}
TOTAL_SECONDS = 180
CLEANUP_RESERVE_SECONDS = 45
MAX_REPORT_BYTES = 65536
TMPFS_POSTGRES = {
    "/var/lib/postgresql/data": ("rw", "noexec", "nosuid", "nodev", 10 * 1024**3),
    "/var/run/postgresql": ("rw", "noexec", "nosuid", "nodev", 64 * 1024**2),
    "/tmp": ("rw", "noexec", "nosuid", "nodev", 512 * 1024**2),
}
TMPFS_WORKER = {"/tmp": ("rw", "noexec", "nosuid", "nodev", 512 * 1024**2)}


class CanaryError(RuntimeError):
    pass


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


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


def check_inspect(view: dict, *, cid: str, role: str, run_id: str, expected_state: str,
                  pg_id: str | None, contract: dict) -> list[str]:
    image = POSTGRES_ID if role == "postgres" else WORKER_ID
    name = f"/r11-r8-canary-{role}-{run_id}"
    network = "none" if role == "postgres" else f"container:{pg_id}"
    host = view.get("HostConfig") or {}
    config = view.get("Config") or {}
    labels = config.get("Labels") or {}
    cap_add = list(CAP_ADD) if role == "postgres" else []
    expected_tmpfs = TMPFS_POSTGRES if role == "postgres" else TMPFS_WORKER
    limits = contract["resource_caps"]
    memory = limits["postgres_memory_bytes" if role == "postgres" else "worker_memory_bytes"]
    cpu = limits["postgres_cpus" if role == "postgres" else "worker_cpus"]
    pids = limits["postgres_pids" if role == "postgres" else "worker_pids"]
    expected_labels = {"org.openai.codex.p02.r8.canary.run": run_id,
                       "org.openai.codex.p02.r8.canary.role": role}
    issues = []
    if view.get("Id") != cid or view.get("Image") != image or view.get("Name") != name:
        issues.append("exact_container_identity")
    if (view.get("State") or {}).get("Status") != expected_state:
        issues.append("container_state")
    if labels != expected_labels:
        issues.append("synthetic_labels")
    if host.get("NetworkMode") != network:
        issues.append("network_mode")
    if host.get("PortBindings") not in (None, {}) or any(value not in (None, []) for value in
            ((view.get("NetworkSettings") or {}).get("Ports") or {}).values()):
        issues.append("host_ports")
    if (host.get("CapDrop") or []) != ["ALL"] or sorted(host.get("CapAdd") or []) != sorted(cap_add):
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


class DockerSyntheticCanary:
    def __init__(self, *, run_id: str, contract: dict, total_seconds: int = TOTAL_SECONDS,
                 cleanup_reserve: int = CLEANUP_RESERVE_SECONDS):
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
        self.report: dict[str, Any] = {
            "status": "RUNNING_SYNTHETIC_CANARY", "run_id": run_id,
            "endpoint": DOCKER_ENDPOINT, "images": {"postgres": POSTGRES_ID, "worker": WORKER_ID},
            "containers": {}, "checks": {}, "cleanup": {}, "docker_called": False,
            "source_backup_or_export_read": False, "key_accessed": False,
            "database_query": False, "real_rows": False, "docker_volume_created_by_runner": False,
            "raw_mountinfo_persisted": False,
        }

    def _deadline(self) -> float:
        return self.total_deadline if self.cleanup_mode else self.work_deadline

    def _docker(self, args: list[str], *, phase: str, cap: int = 8192,
                allow_nonzero: bool = False, operation_deadline: float | None = None) -> tuple[int, str]:
        deadline = min(self._deadline(), operation_deadline) if operation_deadline is not None else self._deadline()
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise CanaryError("CLEANUP_DEADLINE_EXHAUSTED" if self.cleanup_mode else "TOTAL_WORK_DEADLINE_EXHAUSTED")
        seconds = min(PHASE_SECONDS[phase], remaining)
        self.report["docker_called"] = True
        try:
            result = audit.docker(args, timeout=seconds, stdout_limit_bytes=cap)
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
            volumes = sorted((image_view.get("Config") or {}).get("Volumes") or {})
            expected = ["/var/lib/postgresql/data"] if role == "postgres" else []
            if volumes != expected:
                raise CanaryError("PINNED_IMAGE_VOLUME_METADATA_MISMATCH")
            self.report.setdefault("image_metadata", {})[role] = {
                "id_matches": True, "declared_volumes": volumes,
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
        name = f"r11-r8-canary-postgres-{self.run_id}"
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
                "--env", "POSTGRES_USER=r11_canary", "--env", "POSTGRES_DB=r11_canary",
                "--env", "POSTGRES_PASSWORD=" + password,
                "--entrypoint", "docker-entrypoint.sh", POSTGRES_ID, *POSTGRES_CMD]
        code, cid = self._docker(args, phase="create", cap=256, allow_nonzero=True)
        if code != 0:
            recovered = self._recover_created_id(name, "postgres")
            if recovered:
                self.created["postgres"] = recovered
                self.report["containers"]["postgres"] = {"id": recovered, "name": name,
                                                            "created": True, "create_response_lost": True}
            raise CanaryError("POSTGRES_CREATE_FAILED")
        if not CID_RE.fullmatch(cid):
            recovered = self._recover_created_id(name, "postgres")
            if recovered:
                self.created["postgres"] = recovered
                self.report["containers"]["postgres"] = {"id": recovered, "name": name,
                                                            "created": True, "create_response_invalid": True}
            raise CanaryError("POSTGRES_CREATE_ID_INVALID")
        self.created["postgres"] = cid
        self.report["containers"]["postgres"] = {"id": cid, "name": name, "created": True}
        return cid

    def _create_worker(self, pg_id: str) -> str:
        caps = self.contract["resource_caps"]
        name = f"r11-r8-canary-worker-{self.run_id}"
        self._assert_container_name_absent(name)
        args = ["create", "--pull=never", "--name", name, *self._labels("worker"),
                "--network=container:" + pg_id, "--no-healthcheck", "--restart=no", "--log-driver=none",
                "--memory", str(caps["worker_memory_bytes"]), "--memory-swap", str(caps["worker_memory_bytes"]),
                "--cpus", str(caps["worker_cpus"]), "--pids-limit", str(caps["worker_pids"]), "--read-only",
                "--cap-drop=ALL", "--security-opt=no-new-privileges:true", "--user", "65534:65534",
                "--tmpfs", "/tmp:rw,noexec,nosuid,nodev,size=536870912",
                "--entrypoint", "python", WORKER_ID, *WORKER_CMD]
        code, cid = self._docker(args, phase="create", cap=256, allow_nonzero=True)
        if code != 0:
            recovered = self._recover_created_id(name, "worker")
            if recovered:
                self.created["worker"] = recovered
                self.report["containers"]["worker"] = {"id": recovered, "name": name,
                                                          "created": True, "create_response_lost": True}
            raise CanaryError("WORKER_CREATE_FAILED")
        if not CID_RE.fullmatch(cid):
            recovered = self._recover_created_id(name, "worker")
            if recovered:
                self.created["worker"] = recovered
                self.report["containers"]["worker"] = {"id": recovered, "name": name,
                                                          "created": True, "create_response_invalid": True}
            raise CanaryError("WORKER_CREATE_ID_INVALID")
        self.created["worker"] = cid
        self.report["containers"]["worker"] = {"id": cid, "name": name, "created": True}
        return cid

    def _inspect(self, cid: str, role: str, *, pg_id: str | None, state: str) -> dict:
        _, raw = self._docker(["inspect", "--format", "{{json .}}", cid], phase="inspect", cap=32768)
        try:
            view = json.loads(raw)
        except json.JSONDecodeError:
            raise CanaryError("CONTAINER_INSPECT_INVALID") from None
        issues = check_inspect(view, cid=cid, role=role, run_id=self.run_id,
                               expected_state=state, pg_id=pg_id, contract=self.contract)
        self.report.setdefault("inspect_checks", []).append({"role": role, "phase": state,
                                                               "passed": not issues, "issues": issues})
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

    def _tmpfs(self, cid: str, role: str) -> None:
        _, mountinfo = self._docker(["exec", cid, "cat", "/proc/self/mountinfo"], phase="mount_probe", cap=65536)
        expected = TMPFS_POSTGRES if role == "postgres" else TMPFS_WORKER
        issues = _mountinfo_failures(mountinfo, expected)
        self.report.setdefault("effective_tmpfs", []).append({"role": role, "passed": not issues,
                                                                "targets_verified": len(expected),
                                                                "issues": issues})
        if issues:
            raise CanaryError(f"{role.upper()}_EFFECTIVE_TMPFS_MISMATCH")

    def _wait_postgres_tcp(self, cid: str) -> None:
        deadline = min(self.work_deadline, time.monotonic() + 25)
        attempts = 0
        while time.monotonic() < deadline:
            attempts += 1
            code, _ = self._docker(["exec", cid, "pg_isready", "-q", "-h", "127.0.0.1", "-p", "5432",
                                    "-U", "r11_canary", "-d", "r11_canary"], phase="readiness", cap=256,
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
        code = "import sys;print('R11_WORKER_HANDSHAKE_OK');sys.exit(0)"
        _, output = self._docker(["exec", cid, "python", "-I", "-c", code], phase="worker_handshake", cap=256)
        if output != "R11_WORKER_HANDSHAKE_OK":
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
        for role in ("worker", "postgres"):
            cid = self.created.get(role)
            if cid is None:
                continue
            status = self._remove_owned_exact(role, cid, pg_id)
            self.report["cleanup"][role] = status
            cleanup_failed = cleanup_failed or status != "ABSENT"
        if cleanup_failed:
            self.report["status"] = "SYNTHETIC_CANARY_FAILED_CLEANUP_UNVERIFIED"
        elif primary_error is None:
            self.report["status"] = "SYNTHETIC_CANARY_PASS_CLEANED"
        else:
            self.report["cleanup_complete"] = True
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

    def _recover_created_id(self, name: str, role: str) -> str | None:
        try:
            code, output = self._docker(["ps", "--all", "--no-trunc", "--quiet", "--filter", f"name=^/{name}$",
                                         "--filter", f"label=org.openai.codex.p02.r8.canary.run={self.run_id}",
                                         "--filter", f"label=org.openai.codex.p02.r8.canary.role={role}"],
                                        phase="inspect", cap=1024, allow_nonzero=True)
        except CanaryError:
            return None
        ids = output.splitlines() if code == 0 else []
        return ids[0] if len(ids) == 1 and CID_RE.fullmatch(ids[0]) else None

    def _remove_owned_exact(self, role: str, cid: str, pg_id: str | None) -> str:
        try:
            _, raw = self._docker(["inspect", "--format", "{{json .}}", cid], phase="inspect", cap=32768)
            view = json.loads(raw)
            state_name = (view.get("State") or {}).get("Status")
            if state_name not in {"created", "running", "exited"}:
                return "OWNERSHIP_OR_STATE_UNVERIFIED"
            issues = check_inspect(view, cid=cid, role=role, run_id=self.run_id, expected_state=state_name,
                                   pg_id=pg_id if role == "worker" else None, contract=self.contract)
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
                if (stopped.get("Id") != cid or (stopped.get("State") or {}).get("Running") is not False
                        or check_inspect(stopped, cid=cid, role=role, run_id=self.run_id,
                                         expected_state=(stopped.get("State") or {}).get("Status"),
                                         pg_id=pg_id if role == "worker" else None,
                                         contract=self.contract)):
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
    document = {
        "status": "PLAN_ONLY_NOT_EXECUTED",
        "launcher": str(Path(sys.executable).resolve()),
        "launcher_sha256": sha256_file(Path(sys.executable).resolve()),
        "script_sha256": sha256_file(Path(__file__).resolve()),
        "contract_sha256": sha256_file(CONTRACT_PATH),
        "docker_endpoint": DOCKER_ENDPOINT,
        "docker_calls": False,
        "real_input_key_database_or_export": False,
        "pinned_images": {"postgres": POSTGRES_ID, "worker": WORKER_ID},
        "worker_keepalive": {"command": ["python", *WORKER_CMD], "sleep_seconds": 240,
                             "bounded_beyond_total_run": True,
                             "readiness_handshake": "docker exec prints exact fixed marker while main process remains running"},
        "postgres_readiness": {"command": ["pg_isready", "-q", "-h", "127.0.0.1", "-p", "5432"],
                               "after_effective_tmpfs": True, "deadline_seconds": 25},
        "deadlines": {"total_seconds": TOTAL_SECONDS, "cleanup_reserve_seconds": CLEANUP_RESERVE_SECONDS,
                      "per_command_seconds": PHASE_SECONDS},
        "cleanup": {"order": ["worker", "postgres"], "identity_before_remove": True,
                    "force": False, "verify_exact_id_absent": True,
                    "absence_distinct_from_docker_error": True},
        "volume_contract": {"postgres_image_declared_volume": "/var/lib/postgresql/data",
                            "actual_volume_mounts_allowed": False,
                            "tmpfs_shadow_and_mountinfo_rw_required": True},
    }
    document["approval_plan_sha256"] = hashlib.sha256(json.dumps(document, sort_keys=True).encode()).hexdigest()
    return document


def _write_report(report: dict) -> Path:
    raw = json.dumps(report, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8") + b"\n"
    if len(raw) > MAX_REPORT_BYTES:
        raise CanaryError("CANARY_REPORT_SIZE_LIMIT")
    target_root = EVIDENCE / "run-state-r11"
    target_root.mkdir(parents=True, exist_ok=True)
    target = target_root / f"{report['run_id']}-canary.json"
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    return target


def _check_approval(script_hash: str, plan_hash: str, run_id: str) -> None:
    approval_root = EVIDENCE / "r11-authorizations"
    try:
        resolved = APPROVAL_PATH.resolve(strict=True)
        doc = json.loads(resolved.read_text(encoding="utf-8"))
    except Exception:
        raise CanaryError("INDEPENDENT_CANARY_AUTHORIZATION_REQUIRED") from None
    if resolved.parent != approval_root.resolve() or doc != {
            "verdict": "APPROVE", "scope": "R11_SYNTHETIC_ONLY_DOCKER_CANARY",
            "script_sha256": script_hash, "plan_sha256": plan_hash,
            "run_id": run_id,
            "issued_by_coordinator": True, "docker_canary_authorized": True}:
        raise CanaryError("INDEPENDENT_CANARY_AUTHORIZATION_MISMATCH")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--plan-only", action="store_true")
    mode.add_argument("--run", action="store_true")
    parser.add_argument("--run-id")
    args = parser.parse_args(argv)
    try:
        contract = load_contract()
        plan_doc = plan(contract)
        if args.plan_only:
            print(json.dumps(plan_doc, sort_keys=True))
            return 0
        if not args.run_id:
            raise CanaryError("INDEPENDENT_CANARY_AUTHORIZATION_REQUIRED")
        _check_approval(plan_doc["script_sha256"], plan_doc["approval_plan_sha256"], args.run_id)
        result = DockerSyntheticCanary(run_id=args.run_id, contract=contract).run()
        report_path = _write_report(result)
        print(json.dumps({"status": result["status"], "report_path": report_path.relative_to(ROOT).as_posix(),
                          "docker_called": result["docker_called"], "cleanup": result["cleanup"]}, sort_keys=True))
        return 0 if result["status"] == "SYNTHETIC_CANARY_PASS_CLEANED" else 2
    except (CanaryError, OSError, ValueError) as exc:
        code = str(exc) if re.fullmatch(r"[A-Z0-9_]+", str(exc)) else "R11_CANARY_REFUSED_OR_FAILED"
        print(json.dumps({"status": "R11_CANARY_REFUSED_OR_FAILED", "code": code,
                          "docker_called": False}, sort_keys=True), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
