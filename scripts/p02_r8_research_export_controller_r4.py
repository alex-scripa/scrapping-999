"""R4 exact two-container controller. Runtime is gated by policy, review, and grant."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import uuid

try:
    from scripts import p02_legacy_audit as audit
except ModuleNotFoundError:
    import p02_legacy_audit as audit

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "docs/evidence/p02/r8-export/runtime-package/r4-topology"
CONTRACT_PATH = PACKAGE / "topology-contract.json"
POSTGRES_ID = "sha256:b0f9560a2de083e2cc7382e75f808c7381a32852a7ec49117deedb300e552b24"
WORKER_ID = "sha256:184d2290ea0cec6fcd7bfc27a54643dd9b8010646dc04e13ea6137d9088f44a5"
AUDIT_HELPER_SHA256 = "2015e6ffd14b3dc1bbe8d120463b8a1ebaba9ea199b072c0baa1c49d7af8f532"
TOKEN_RE = re.compile(r"[a-f0-9]{24}\Z")
ID_RE = re.compile(r"[a-f0-9]{64}\Z")


class ControllerError(RuntimeError):
    pass


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_contract() -> dict:
    try:
        data = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))
    except Exception:
        raise ControllerError("CONTRACT_INVALID") from None
    if data.get("status") != "OFFLINE_PREPARED_NOT_APPROVED" or data.get("authorization", {}).get("runtime_authorized") is not False:
        raise ControllerError("CONTRACT_NOT_PREPARED")
    if data.get("images", {}).get("postgres", {}).get("id") != POSTGRES_ID or data.get("images", {}).get("worker", {}).get("id") != WORKER_ID:
        raise ControllerError("IMAGE_PIN_MISMATCH")
    if sha256_file(ROOT / "scripts/p02_legacy_audit.py") != AUDIT_HELPER_SHA256:
        raise ControllerError("PINNED_DOCKER_HELPER_MISMATCH")
    for path_key, hash_key in (("review_path", "review_sha256"), ("result_path", "result_sha256"),
                               ("receipt_path", "receipt_sha256"), ("spent_grant_path", "spent_grant_sha256"),
                               ("scope_path", "scope_sha256")):
        evidence = data.get("measured_evidence", {})
        path = ROOT / evidence.get(path_key, "")
        if not path.is_file() or sha256_file(path) != evidence.get(hash_key):
            raise ControllerError("MEASURED_TOOLING_EVIDENCE_PIN_MISMATCH")
    owner = data["authorization"]
    owner_path = ROOT / owner["owner_execution_scope_path"]
    if not owner_path.is_file() or sha256_file(owner_path) != owner["owner_execution_scope_sha256"]:
        raise ControllerError("OWNER_EXECUTION_SCOPE_PIN_MISMATCH")
    net = data.get("topology", {}).get("network", {})
    if net.get("driver") != "bridge" or net.get("internal") is not True or net.get("published_ports") is not False:
        raise ControllerError("NETWORK_CONTRACT_INVALID")
    return data


def offline_preflight() -> dict:
    contract = load_contract()
    required = [
        ROOT / "scripts/p02_r8_research_export_r4.py",
        ROOT / "scripts/p02_r8_export_worker_r4.py",
        ROOT / "scripts/p02_r8_research_export_controller_r4.py",
        PACKAGE / "r8_schema_guard_select.sql",
        PACKAGE / "r8_candidate_projection_select.sql",
        PACKAGE / "owner-policy-decisions.md",
    ]
    absent = [p.relative_to(ROOT).as_posix() for p in required if not p.is_file()]
    if absent:
        return {"status": "PACKAGE_INCOMPLETE", "missing_files": absent, "docker_called": False}
    policy_status = [row.get("owner_status") for row in contract.get("owner_policy_decisions", [])]
    return {
        "status": "READY_FOR_ISOLATION_REVIEW" if not absent else "PACKAGE_INCOMPLETE",
        "docker_called": False,
        "database_access": False,
        "real_rows": False,
        "export_written": False,
        "python_version_pin": contract["images"]["worker"]["python"],
        "psycopg_version_pin": contract["images"]["worker"]["psycopg"],
        "postgres_version_pin": contract["images"]["postgres"]["server_version"],
        "network_internal": contract["topology"]["network"]["internal"],
        "only_two_members": len(contract["topology"]["network"]["members_exactly"]) == 2,
        "owner_policy_open": any(value == "OPEN" or (isinstance(value, str) and value.startswith("OPEN_")) for value in policy_status),
        "runtime_authorized": False,
        "host_firewall_policy_status": contract["topology"]["network"]["host_firewall_policy_status"],
        "engine_headroom_gib": contract["resource_caps"]["engine_headroom_gib"],
        "candidate_pair_limit": contract["resource_caps"]["maximum_candidate_pairs"],
    }


def _check_grant(grant: dict, contract_hash: str, contract: dict, pins: dict[str, str]) -> str:
    token = grant.get("run_token", "")
    checks = {
        "status": "AUTHORIZED", "verdict": "APPROVE", "runtime_authorized": True,
        "network_mode": "internal-two-member", "contract_sha256": contract_hash,
        "input_sha256": contract["input"]["sha256"], "input_bytes": contract["input"]["bytes"],
        "postgres_image_id": POSTGRES_ID, "worker_image_id": WORKER_ID,
        "resource_caps": contract["resource_caps"], "artifact_sha256": pins,
        "owner_policy_packet_sha256": sha256_file(PACKAGE / "owner-policy-decisions.md"),
        "owner_scope_path": contract["authorization"]["owner_execution_scope_path"],
        "owner_scope_sha256": contract["authorization"]["owner_execution_scope_sha256"],
        "host_firewall_policy_sha256": contract["topology"]["network"]["host_firewall_policy_sha256"],
        "independent_review_verdict": "APPROVE",
    }
    if any(grant.get(key) != value for key, value in checks.items()) or not TOKEN_RE.fullmatch(token):
        raise ControllerError("FRESH_NETWORK_GRANT_REQUIRED")
    review_path = grant.get("independent_review_path")
    review_hash = grant.get("independent_review_sha256")
    if not review_path or not review_hash:
        raise ControllerError("PINNED_NETWORK_REVIEW_REQUIRED")
    review = (ROOT / review_path).resolve()
    if ROOT.resolve() not in review.parents or not review.is_file() or sha256_file(review) != review_hash:
        raise ControllerError("NETWORK_REVIEW_HASH_MISMATCH")
    if not grant.get("issued_by_coordinator") or grant.get("independent_reviewer_id") is None:
        raise ControllerError("COORDINATOR_GRANT_PROVENANCE_REQUIRED")
    try:
        issued = datetime.fromisoformat(grant["issued_at_utc"].replace("Z", "+00:00"))
        expires = datetime.fromisoformat(grant["expires_at_utc"].replace("Z", "+00:00"))
    except (KeyError, TypeError, ValueError):
        raise ControllerError("GRANT_TIMESTAMPS_INVALID") from None
    now = datetime.now(timezone.utc)
    if issued.tzinfo is None or expires.tzinfo is None or issued > now or expires <= now:
        raise ControllerError("GRANT_EXPIRED_OR_NOT_YET_VALID")
    return token


def _check_network_view(view: dict, network_id: str, name: str, labels: dict, expected_members: dict[str, str]) -> None:
    containers = view.get("Containers") or {}
    actual = set(containers)
    if (view.get("Id") != network_id or view.get("Name") != name or view.get("Driver") != "bridge"
            or view.get("Internal") is not True or view.get("Labels") != labels or actual != set(expected_members)):
        raise ControllerError("NETWORK_INSPECTION_MISMATCH")
    for cid, alias in expected_members.items():
        row = containers[cid]
        if not isinstance(row, dict) or alias not in (row.get("Aliases") or []):
            raise ControllerError("NETWORK_ALIAS_INSPECTION_MISMATCH")


def _check_container_view(view: dict, cid: str, role: str, image_id: str, labels: dict, network_name: str,
                          *, connected: bool, contract: dict, expected_sources: dict[str, Path],
                          expected_status: str = "created") -> None:
    config = view.get("Config") or {}
    host = view.get("HostConfig") or {}
    networks = ((view.get("NetworkSettings") or {}).get("Networks") or {})
    network_names = set(networks)
    if connected:
        network_ok = network_name in network_names and network_names.issubset({network_name, "none"})
    else:
        network_ok = network_names.issubset({"none"})
    if (view.get("Id") != cid or view.get("Image") != image_id or (view.get("State") or {}).get("Status") != expected_status
            or config.get("Labels") != labels
            or host.get("PortBindings") not in (None, {}) or not network_ok):
        raise ControllerError(f"{role.upper()}_CONTAINER_INSPECTION_MISMATCH")
    caps = contract["resource_caps"]
    expected_memory = caps["postgres_memory_bytes"] if role == "postgres" else caps["worker_memory_bytes"]
    expected_cpu = caps["postgres_cpus"] if role == "postgres" else caps["worker_cpus"]
    expected_pids = caps["postgres_pids"] if role == "postgres" else caps["worker_pids"]
    expected_user = "" if role == "postgres" else "65534:65534"
    expected_entrypoint = ["docker-entrypoint.sh"] if role == "postgres" else ["python"]
    expected_command = (["postgres", "-c", "listen_addresses=*", "-c", "max_connections=5"] if role == "postgres"
                        else ["-u", "/runner/p02_r8_export_worker_r4.py", "--run"])
    env = config.get("Env") or []
    env_map = dict(item.split("=", 1) for item in env if isinstance(item, str) and "=" in item)
    expected_env = ({"POSTGRES_USER": "p02_export", "POSTGRES_DB": "p02_export",
                     "POSTGRES_HOST_AUTH_METHOD": "trust"} if role == "postgres" else
                    {"P02_R8_CONTRACT_SHA256": labels["org.openai.codex.p02.export.contract"],
                     "P02_R8_INPUT_SHA256": labels["org.openai.codex.p02.export.input"]})
    if (host.get("NetworkMode") != "none" or host.get("ReadonlyRootfs") is not True or host.get("Memory") != expected_memory
            or host.get("MemorySwap") != expected_memory or host.get("NanoCpus") != int(expected_cpu * 1_000_000_000)
            or host.get("PidsLimit") != expected_pids or config.get("User") != expected_user
            or host.get("RestartPolicy", {}).get("Name") != "no"
            or host.get("LogConfig", {}).get("Type") != "none"
            or set(host.get("CapDrop") or []) != {"ALL"}
            or (host.get("SecurityOpt") or []) != ["no-new-privileges:true"]
            or config.get("Entrypoint") != expected_entrypoint or config.get("Cmd") != expected_command
            or any(env_map.get(key) != value for key, value in expected_env.items())
            or any(re.search(r"PASSWORD|SECRET|TOKEN|DATABASE_URL", key, re.I) for key in env_map if key not in expected_env)):
        raise ControllerError(f"{role.upper()}_RESOURCE_OR_SECURITY_MISMATCH")
    if config.get("Volumes") != ({"/var/lib/postgresql/data": {}} if role == "postgres" else None):
        raise ControllerError(f"{role.upper()}_DECLARED_VOLUME_MISMATCH")
    healthcheck = config.get("Healthcheck")
    if healthcheck is not None and not (isinstance(healthcheck, dict) and healthcheck.get("Test") == ["NONE"]):
        raise ControllerError(f"{role.upper()}_HEALTHCHECK_ENABLED")
    expected_mounts = {
        "postgres": {"/input/source.dump", "/var/lib/postgresql/data", "/var/run/postgresql", "/tmp"},
        "worker": {"/runner/p02_r8_research_export_r4.py", "/runner/p02_r8_export_worker_r4.py",
                   "/runner/r8_schema_guard_select.sql", "/runner/r8_candidate_projection_select.sql",
                   "/run/secrets/r8-hmac-key", "/output", "/tmp"},
    }[role]
    mounts = view.get("Mounts") or []
    destinations = [item.get("Destination") for item in mounts if isinstance(item, dict)]
    if len(destinations) != len(mounts) or len(destinations) != len(set(destinations)) or set(destinations) != expected_mounts:
        raise ControllerError(f"{role.upper()}_MOUNT_ALLOWLIST_MISMATCH")
    for item in mounts:
        destination = item["Destination"]
        if destination == "/tmp":
            if item.get("Type") != "tmpfs" or item.get("RW") is not True:
                raise ControllerError(f"{role.upper()}_TMPFS_MOUNT_MISMATCH")
        elif role == "postgres" and destination in {"/var/lib/postgresql/data", "/var/run/postgresql"}:
            if item.get("Type") != "tmpfs" or item.get("RW") is not True:
                raise ControllerError("POSTGRES_TMPFS_MOUNT_MISMATCH")
        elif destination == "/output":
            if item.get("Type") != "bind" or item.get("RW") is not True:
                raise ControllerError("OUTPUT_BIND_MISMATCH")
        elif item.get("Type") != "bind" or item.get("RW") is not False:
            raise ControllerError("READONLY_BIND_MISMATCH")
        if item.get("Type") == "bind":
            expected = expected_sources.get(destination)
            if expected is None or not _docker_source_matches(item.get("Source", ""), expected):
                raise ControllerError("BIND_SOURCE_MISMATCH")
    expected_tmpfs = ({"/var/lib/postgresql/data": "rw,noexec,nosuid,nodev,size=10737418240",
                       "/var/run/postgresql": "rw,noexec,nosuid,nodev,size=67108864",
                       "/tmp": "rw,noexec,nosuid,nodev,size=536870912"} if role == "postgres" else
                      {"/tmp": "rw,noexec,nosuid,nodev,size=536870912"})
    if host.get("Tmpfs") != expected_tmpfs:
        raise ControllerError(f"{role.upper()}_HOST_TMPFS_MISMATCH")


def _docker_source_matches(actual: str, expected: Path) -> bool:
    resolved = expected.resolve(strict=True).as_posix().rstrip("/").casefold()
    accepted = {resolved}
    match = re.match(r"^([A-Za-z]):/(.*)$", expected.resolve(strict=True).as_posix())
    if os.name == "nt" and match:
        accepted.add(f"/run/desktop/mnt/host/{match.group(1).lower()}/{match.group(2)}".rstrip("/").casefold())
    return actual.replace("\\", "/").rstrip("/").casefold() in accepted


def orchestrate(runtime, *, contract: dict, token: str, contract_hash: str,
                output_dir: Path, key_file: Path, approved_policy: bool) -> dict:
    """Injected runtime interface; production adapter calls Docker, tests use a fake."""
    if not approved_policy:
        raise ControllerError("OWNER_POLICY_APPROVAL_REQUIRED")
    if not TOKEN_RE.fullmatch(token):
        raise ControllerError("RUN_TOKEN_INVALID")
    labels = {"org.openai.codex.p02.export.token": token,
              "org.openai.codex.p02.export.contract": contract_hash,
              "org.openai.codex.p02.export.input": contract["input"]["sha256"],
              "org.openai.codex.p02.export.purpose": "p02-r8-export"}
    network_name = f"p02-r8-export-{token}"
    expected_sources = {
        "postgres": {"/input/source.dump": ROOT / contract["input"]["path"]},
        "worker": {
            "/runner/p02_r8_research_export_r4.py": ROOT / "scripts/p02_r8_research_export_r4.py",
            "/runner/p02_r8_export_worker_r4.py": ROOT / "scripts/p02_r8_export_worker_r4.py",
            "/runner/r8_schema_guard_select.sql": PACKAGE / "r8_schema_guard_select.sql",
            "/runner/r8_candidate_projection_select.sql": PACKAGE / "r8_candidate_projection_select.sql",
            "/run/secrets/r8-hmac-key": key_file, "/output": output_dir,
        },
    }
    network_id = pg_id = worker_id = None
    receipt = {"status": "RUNNING", "network_owned": False, "containers_owned": [],
               "schema_guard": "NOT_RUN", "projection": "NOT_RUN", "source_counts": None,
               "export_sha256": None, "cleanup": {}}
    try:
        runtime.verify_pinned_input(contract)
        runtime.prepare_protected_output(output_dir, key_file)
        runtime.verify_host_firewall()
        network_id = runtime.create_internal_network(network_name, labels)
        receipt["network_owned"] = True
        _check_network_view(runtime.inspect_network(network_id), network_id, network_name, labels, {})
        pg_id = runtime.create_postgres(contract, labels)
        receipt["containers_owned"].append({"role": "postgres", "id": pg_id})
        worker_id = runtime.create_worker(contract, labels, output_dir, key_file)
        receipt["containers_owned"].append({"role": "worker", "id": worker_id})
        _check_container_view(runtime.inspect_container(pg_id), pg_id, "postgres", POSTGRES_ID, labels, network_name, connected=False, contract=contract, expected_sources=expected_sources["postgres"])
        _check_container_view(runtime.inspect_container(worker_id), worker_id, "worker", WORKER_ID, labels, network_name, connected=False, contract=contract, expected_sources=expected_sources["worker"])
        runtime.connect_network(network_id, pg_id, "postgres")
        _check_network_view(runtime.inspect_network(network_id), network_id, network_name, labels, {pg_id: "postgres"})
        runtime.connect_network(network_id, worker_id, "worker")
        _check_network_view(runtime.inspect_network(network_id), network_id, network_name, labels,
                            {pg_id: "postgres", worker_id: "worker"})
        _check_container_view(runtime.inspect_container(pg_id), pg_id, "postgres", POSTGRES_ID, labels, network_name, connected=True, contract=contract, expected_sources=expected_sources["postgres"])
        _check_container_view(runtime.inspect_container(worker_id), worker_id, "worker", WORKER_ID, labels, network_name, connected=True, contract=contract, expected_sources=expected_sources["worker"])
        runtime.start_postgres(pg_id)
        runtime.wait_postgres(pg_id, 120)
        runtime.verify_postgres_route(pg_id)
        runtime.start_worker(worker_id)
        canary = runtime.wait_worker_canary(worker_id, output_dir, 30, contract_hash,
                                            contract["input"]["sha256"])
        if canary.get("status") != "CANARY_PASS" or canary.get("server_version_num") != 170011:
            raise ControllerError("WORKER_CONNECTION_CANARY_FAILED")
        _check_network_view(runtime.inspect_network(network_id), network_id, network_name, labels,
                            {pg_id: "postgres", worker_id: "worker"})
        _check_container_view(runtime.inspect_container(pg_id), pg_id, "postgres", POSTGRES_ID, labels,
                              network_name, connected=True, contract=contract,
                              expected_sources=expected_sources["postgres"], expected_status="running")
        _check_container_view(runtime.inspect_container(worker_id), worker_id, "worker", WORKER_ID, labels,
                              network_name, connected=True, contract=contract,
                              expected_sources=expected_sources["worker"], expected_status="running")
        runtime.restore_once(pg_id, contract["input"]["path"], 2700)
        receipt["schema_guard"] = "DEFERRED_TO_WORKER_READ_ONLY_TX"
        _check_network_view(runtime.inspect_network(network_id), network_id, network_name, labels,
                            {pg_id: "postgres", worker_id: "worker"})
        runtime.authorize_export(output_dir, contract_hash, contract["input"]["sha256"])
        worker_exit = runtime.wait_worker(worker_id, 2700)
        if worker_exit != 0:
            raise ControllerError("WORKER_EXPORT_FAILED")
        manifest = runtime.validate_output(output_dir, contract)
        receipt.update({"status": "EXPORT_STAGED_LOCAL_ONLY", "source_counts": manifest["source_counts_by_segment"],
                        "export_sha256": manifest["output_sha256"], "schema_guard": "PASS",
                        "projection": "PASS_READ_ONLY_AND_COMPLETE"})
        return receipt
    except Exception as exc:
        receipt["status"] = "FAILED"
        receipt["failure_code"] = str(exc) if re.fullmatch(r"[A-Z0-9_]+", str(exc)) else "RUNTIME_PHASE_FAILED"
        raise ControllerError(receipt["failure_code"]) from None
    finally:
        # Never remove by name-only or broad cleanup. Ownership and network membership
        # are re-inspected before each exact ID action.
        for role, cid in (("worker", worker_id), ("postgres", pg_id)):
            if cid is None:
                continue
            try:
                runtime.verify_owned_container(cid, role, labels)
                receipt["cleanup"][role] = runtime.remove_container(cid)
            except Exception:
                receipt["cleanup"][role] = "IDENTITY_OR_REMOVE_UNVERIFIED"
        if network_id is not None:
            try:
                _check_network_view(runtime.inspect_network(network_id), network_id, network_name, labels, {})
                receipt["cleanup"]["network"] = runtime.remove_network(network_id)
            except Exception:
                receipt["cleanup"]["network"] = "NOT_EMPTY_OR_IDENTITY_UNVERIFIED"
        remove_controls = getattr(runtime, "remove_control_files", None)
        if remove_controls is not None:
            try:
                remove_controls(output_dir)
            except Exception:
                receipt["cleanup"]["control_files"] = "REMOVE_FAILED"
        if receipt["status"] != "EXPORT_STAGED_LOCAL_ONLY":
            cleanup_partial = getattr(runtime, "cleanup_partial_output", None)
            if cleanup_partial is not None:
                try:
                    receipt["cleanup"]["partial_output"] = cleanup_partial(output_dir, token)
                except Exception:
                    receipt["cleanup"]["partial_output"] = "EXACT_PARTIAL_CLEANUP_FAILED"
        persist = getattr(runtime, "persist_receipt", None)
        if persist is not None:
            try:
                persist(token, receipt)
            except Exception:
                receipt["cleanup"]["receipt"] = "PERSIST_FAILED"


class DockerRuntime:
    """Fixed-endpoint Docker adapter; every command discards stderr and bounds output/time."""
    endpoint = "npipe:////./pipe/dockerDesktopLinuxEngine"

    def __init__(self, deadline: float):
        self.deadline = deadline

    def _run(self, args: list[str], seconds: int = 30, cap: int = 4096) -> str:
        remaining = self.deadline - time.monotonic()
        if remaining <= 0:
            raise ControllerError("TOTAL_RUNTIME_BUDGET_EXHAUSTED")
        try:
            result = audit.docker(args, timeout=min(seconds, remaining), stdout_limit_bytes=cap)
        except Exception:
            raise ControllerError("BOUNDED_DOCKER_OPERATION_FAILED") from None
        if result.returncode != 0:
            raise ControllerError("BOUNDED_DOCKER_OPERATION_FAILED")
        try:
            return result.stdout.decode("utf-8", "strict").strip()
        except UnicodeError:
            raise ControllerError("DOCKER_OUTPUT_ENCODING_INVALID") from None

    @staticmethod
    def _label_args(labels: dict) -> list[str]:
        return [item for k, v in labels.items() for item in ("--label", f"{k}={v}")]

    def create_internal_network(self, name: str, labels: dict) -> str:
        raw = self._run(["network", "create", "--driver", "bridge", "--internal", *self._label_args(labels), name], 20, 256)
        if not ID_RE.fullmatch(raw):
            raise ControllerError("NETWORK_CREATE_ID_INVALID")
        return raw

    def inspect_network(self, network_id: str) -> dict:
        raw = self._run(["network", "inspect", "--format", "{{json .}}", network_id], 10, 8192)
        return json.loads(raw)

    def create_postgres(self, contract: dict, labels: dict) -> str:
        caps = contract["resource_caps"]
        source = ROOT / contract["input"]["path"]
        args = ["create", "--pull=never", "--name", "p02-r8-pg-" + labels["org.openai.codex.p02.export.token"],
                *self._label_args(labels), "--network=none", "--no-healthcheck", "--restart=no", "--log-driver=none",
                "--memory", str(caps["postgres_memory_bytes"]), "--memory-swap", str(caps["postgres_memory_bytes"]),
                "--cpus", str(caps["postgres_cpus"]), "--pids-limit", str(caps["postgres_pids"]), "--read-only",
                "--cap-drop=ALL", "--security-opt=no-new-privileges:true", "--tmpfs", "/var/lib/postgresql/data:rw,noexec,nosuid,nodev,size=10737418240",
                "--tmpfs", "/var/run/postgresql:rw,noexec,nosuid,nodev,size=67108864", "--tmpfs", "/tmp:rw,noexec,nosuid,nodev,size=536870912",
                "--shm-size", str(caps["shm_bytes"]), "--mount", f"type=bind,src={source},dst=/input/source.dump,readonly",
                "--env", "POSTGRES_USER=p02_export", "--env", "POSTGRES_DB=p02_export", "--env", "POSTGRES_HOST_AUTH_METHOD=trust",
                "--entrypoint", "docker-entrypoint.sh", POSTGRES_ID, "postgres", "-c", "listen_addresses=*", "-c", "max_connections=5"]
        raw = self._run(args, 30, 256)
        if not ID_RE.fullmatch(raw):
            raise ControllerError("POSTGRES_CREATE_ID_INVALID")
        return raw

    def create_worker(self, contract: dict, labels: dict, output_dir: Path, key_file: Path) -> str:
        caps = contract["resource_caps"]
        mounts = [
            (ROOT / "scripts/p02_r8_research_export_r4.py", "/runner/p02_r8_research_export_r4.py", True),
            (ROOT / "scripts/p02_r8_export_worker_r4.py", "/runner/p02_r8_export_worker_r4.py", True),
            (PACKAGE / "r8_schema_guard_select.sql", "/runner/r8_schema_guard_select.sql", True),
            (PACKAGE / "r8_candidate_projection_select.sql", "/runner/r8_candidate_projection_select.sql", True),
            (key_file, "/run/secrets/r8-hmac-key", True),
            (output_dir, "/output", False),
        ]
        mount_args = [item for src, dst, ro in mounts for item in ("--mount", f"type=bind,src={src},dst={dst}" + (",readonly" if ro else ""))]
        args = ["create", "--pull=never", "--name", "p02-r8-worker-" + labels["org.openai.codex.p02.export.token"],
                *self._label_args(labels), "--network=none", "--no-healthcheck", "--restart=no", "--log-driver=none",
                "--memory", str(caps["worker_memory_bytes"]), "--memory-swap", str(caps["worker_memory_bytes"]),
                "--cpus", str(caps["worker_cpus"]), "--pids-limit", str(caps["worker_pids"]), "--read-only",
                "--cap-drop=ALL", "--security-opt=no-new-privileges:true", "--user", "65534:65534",
                "--tmpfs", "/tmp:rw,noexec,nosuid,nodev,size=536870912",
                "--env", "P02_R8_CONTRACT_SHA256=" + sha256_file(CONTRACT_PATH),
                "--env", "P02_R8_INPUT_SHA256=" + contract["input"]["sha256"], *mount_args,
                "--entrypoint", "python", WORKER_ID, "-u", "/runner/p02_r8_export_worker_r4.py", "--run"]
        raw = self._run(args, 30, 256)
        if not ID_RE.fullmatch(raw):
            raise ControllerError("WORKER_CREATE_ID_INVALID")
        return raw

    def inspect_container(self, cid: str) -> dict:
        return json.loads(self._run(["inspect", "--format", "{{json .}}", cid], 10, 8192))

    def connect_network(self, network_id: str, cid: str, alias: str) -> None:
        self._run(["network", "connect", "--alias", alias, network_id, cid], 10, 1024)

    def verify_host_firewall(self) -> None:
        script = "$p=Get-NetFirewallProfile; if($p.Count -ne 3 -or ($p | Where-Object {$_.Enabled -ne 'True'})){exit 1}; 'OK'"
        try:
            result = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
                                    stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                    timeout=5, check=False)
        except Exception:
            raise ControllerError("HOST_FIREWALL_PREFLIGHT_FAILED") from None
        if result.returncode != 0 or result.stdout.strip() != b"OK":
            raise ControllerError("HOST_FIREWALL_PREFLIGHT_FAILED")

    def verify_pinned_input(self, contract: dict) -> None:
        source = ROOT / contract["input"]["path"]
        toc = ROOT / contract["input"]["toc_path"]
        metadata = ROOT / contract["input"]["metadata_path"]
        sidecar = ROOT / contract["input"]["sha_sidecar_path"]
        profile = ROOT / contract["input"]["profile_path"]
        if (not source.is_file() or source.stat().st_size != contract["input"]["bytes"]
                or source.is_symlink() or sha256_file(source) != contract["input"]["sha256"]
                or not toc.is_file() or sha256_file(toc) != contract["input"]["toc_sha256"]
                or not metadata.is_file() or sha256_file(metadata) != contract["input"]["metadata_sha256"]
                or not sidecar.is_file() or sha256_file(sidecar) != contract["input"]["sha_sidecar_sha256"]
                or not profile.is_file() or sha256_file(profile) != contract["input"]["profile_sha256"]):
            raise ControllerError("PINNED_INPUT_HASH_OR_SIZE_MISMATCH")
        try:
            sidecar_text = sidecar.read_text(encoding="utf-8").strip()
            metadata_doc = json.loads(metadata.read_text(encoding="utf-8"))
        except Exception:
            raise ControllerError("PINNED_INPUT_PROVENANCE_INVALID") from None
        if (sidecar_text != f"{contract['input']['sha256']}  {source.name}"
                or metadata_doc.get("sha256") != contract["input"]["sha256"]
                or metadata_doc.get("bytes") != contract["input"]["bytes"]
                or metadata_doc.get("restored") is not False
                or metadata_doc.get("sanitized") is not False):
            raise ControllerError("PINNED_INPUT_PROVENANCE_MISMATCH")

    def verify_postgres_route(self, pg_id: str) -> None:
        raw = self._run(["exec", pg_id, "/bin/sh", "-c", "cat /proc/net/route"], 5, 4096)
        lines = raw.splitlines()[1:]
        if any(line.split()[1] == "00000000" for line in lines if len(line.split()) > 1):
            raise ControllerError("POSTGRES_DEFAULT_ROUTE_PRESENT")

    def start_postgres(self, cid: str) -> None:
        self._run(["start", cid], 10, 256)

    def wait_postgres(self, cid: str, seconds: int) -> None:
        script = "i=0; until pg_isready -q -h /var/run/postgresql -U p02_export -d p02_export; do i=$((i+1)); [ $i -lt 120 ] || exit 1; sleep 1; done"
        self._run(["exec", cid, "/bin/sh", "-c", script], seconds, 256)

    def restore_once(self, cid: str, _source_path: str, seconds: int) -> None:
        self._run(["exec", cid, "pg_restore", "--username=p02_export", "--no-owner", "--no-privileges", "--exit-on-error",
                   "--single-transaction", "-d", "p02_export", "/input/source.dump"], seconds, 1024)

    def start_worker(self, cid: str) -> None:
        self._run(["start", cid], 10, 256)

    def wait_worker_canary(self, cid: str, output_dir: Path, seconds: int,
                           contract_hash: str, input_hash: str) -> dict:
        deadline = time.monotonic() + seconds
        canary_path = output_dir / "canary.json"
        while time.monotonic() < deadline:
            if canary_path.is_file() and canary_path.stat().st_size <= 4096:
                try:
                    canary = json.loads(canary_path.read_text(encoding="utf-8"))
                except Exception:
                    raise ControllerError("WORKER_CANARY_INVALID") from None
                if canary.get("contract_sha256") != contract_hash or canary.get("input_sha256") != input_hash:
                    raise ControllerError("WORKER_CANARY_PIN_MISMATCH")
                return canary
            time.sleep(0.1)
        raise ControllerError("WORKER_CANARY_TIMEOUT")

    def authorize_export(self, output_dir: Path, contract_hash: str, input_hash: str) -> None:
        payload = json.dumps({"contract_sha256": contract_hash, "input_sha256": input_hash,
                              "authorize": True}, sort_keys=True, separators=(",", ":")).encode()
        fd = os.open(output_dir / "authorize-export.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())

    def wait_worker(self, cid: str, seconds: int) -> int:
        value = self._run(["wait", cid], seconds, 16)
        try:
            return int(value)
        except ValueError:
            raise ControllerError("WORKER_EXIT_CODE_INVALID") from None

    def prepare_protected_output(self, output_dir: Path, key_file: Path) -> None:
        if (os.name != "nt" or not key_file.is_file() or key_file.is_symlink() or key_file.stat().st_size != 32
                or ROOT.resolve() in key_file.resolve().parents):
            raise ControllerError("KEY_OR_WINDOWS_ACL_PRECONDITION_FAILED")
        expected_root = (ROOT / "runtime/exports/p02-r8").resolve()
        target = output_dir.resolve()
        if target.parent != expected_root or target.exists():
            raise ControllerError("OUTPUT_PATH_NOT_EXCLUSIVE")
        expected_root.mkdir(parents=True, exist_ok=True)
        target.mkdir(parents=True)
        try:
            self._run_acl(target, set_acl=True)
            self._run_acl(key_file, set_acl=False)
        except Exception:
            try:
                target.rmdir()
            except OSError:
                pass
            raise

    def _run_acl(self, path: Path, *, set_acl: bool) -> None:
        encoded = __import__("base64").b64encode(str(path.resolve()).encode("utf-16le")).decode("ascii")
        script = ("$p=[Text.Encoding]::Unicode.GetString([Convert]::FromBase64String('" + encoded + "')); "
                  "$sid=[Security.Principal.WindowsIdentity]::GetCurrent().User.Value; $sys='S-1-5-18'; "
                  "$a=Get-Acl -LiteralPath $p; ")
        if set_acl:
            script += ("$a.SetAccessRuleProtection($true,$false); foreach($r in @($a.Access)){$a.RemoveAccessRuleSpecific($r)|Out-Null}; "
                       "$inh=[Security.AccessControl.InheritanceFlags]'ContainerInherit, ObjectInherit'; "
                       "$pr=[Security.AccessControl.PropagationFlags]::None; $al=[Security.AccessControl.AccessControlType]::Allow; "
                       "$a.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new($sid,'FullControl',$inh,$pr,$al)); "
                       "$a.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new($sys,'FullControl',$inh,$pr,$al)); "
                       "Set-Acl -LiteralPath $p -AclObject $a; $a=Get-Acl -LiteralPath $p; ")
        script += ("$rules=@($a.Access); $ids=@($rules|ForEach-Object {$_.IdentityReference.Translate([Security.Principal.SecurityIdentifier]).Value}|Sort-Object); "
                   "$expected=@($sid,$sys|Sort-Object); $ok=$a.AreAccessRulesProtected -and $rules.Count -eq 2 -and ($ids -join ',') -eq ($expected -join ','); "
                   "foreach($r in $rules){if($r.AccessControlType -ne 'Allow' -or $r.IsInherited -or (($r.FileSystemRights -band [Security.AccessControl.FileSystemRights]::FullControl) -ne [Security.AccessControl.FileSystemRights]::FullControl)){$ok=$false}}; "
                   "if($ok){'OK'}else{exit 1}")
        try:
            result = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
                                    stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                    timeout=10, check=False)
        except Exception:
            raise ControllerError("ACL_PREFLIGHT_FAILED") from None
        if result.returncode != 0 or result.stdout.strip() != b"OK":
            raise ControllerError("OUTPUT_ACL_VERIFICATION_FAILED" if set_acl else "KEY_ACL_VERIFICATION_FAILED")

    def remove_control_files(self, output_dir: Path) -> None:
        for name in ("canary.json", "authorize-export.json"):
            path = output_dir / name
            if path.exists():
                path.unlink()

    def cleanup_partial_output(self, output_dir: Path, token: str) -> str:
        expected_root = (ROOT / "runtime/exports/p02-r8").resolve()
        target = output_dir.resolve()
        if target.parent != expected_root or target.name != token or not TOKEN_RE.fullmatch(token):
            raise ControllerError("PARTIAL_OUTPUT_PATH_MISMATCH")
        allowed = {"research-export.json", "manifest.json", "canary.json", "authorize-export.json",
                   ".research-export.json.tmp", ".manifest.json.tmp", ".canary.json.tmp"}
        for child in target.iterdir():
            if child.name not in allowed or not child.is_file():
                raise ControllerError("PARTIAL_OUTPUT_CONTENT_UNEXPECTED")
        for name in allowed:
            path = target / name
            if path.exists():
                path.unlink()
        target.rmdir()
        return "REMOVED_EXACT_RUN_TOKEN_OUTPUT"

    def validate_output(self, output_dir: Path, contract: dict) -> dict:
        export_path = output_dir / "research-export.json"
        manifest_path = output_dir / "manifest.json"
        if not export_path.is_file() or not manifest_path.is_file() or export_path.stat().st_size > contract["resource_caps"]["maximum_output_bytes"]:
            raise ControllerError("OUTPUT_MISSING_OR_OVERSIZED")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if (manifest.get("source_counts_by_segment") != contract["input"]["expected_segment_rows"]
                or manifest.get("source_rows") != contract["input"]["expected_total_rows"]
                or manifest.get("source_bytes", contract["resource_caps"]["maximum_raw_row_bytes_total"] + 1) > contract["resource_caps"]["maximum_raw_row_bytes_total"]
                or manifest.get("search_scope_complete") is not True
                or manifest.get("candidate_pairs", contract["resource_caps"]["maximum_candidate_pairs"] + 1) > contract["resource_caps"]["maximum_candidate_pairs"]
                or manifest.get("output_bytes", contract["resource_caps"]["maximum_output_bytes"] + 1) > contract["resource_caps"]["maximum_output_bytes"]
                or manifest.get("output_bytes") != export_path.stat().st_size
                or manifest.get("final_holdout_rows_exported") is not False
                or not re.fullmatch(r"[a-f0-9]{64}", str(manifest.get("key_fingerprint_sha256", "")))
                or sha256_file(export_path) != manifest.get("output_sha256")):
            raise ControllerError("OUTPUT_MANIFEST_OR_COMPLETENESS_MISMATCH")
        from scripts.p02_r8_research_export_r4 import validate_research_export
        from scripts.p02_r8_research_export_r4 import canonical_json
        document = json.loads(export_path.read_text(encoding="utf-8"))
        validate_research_export(document)
        if canonical_json(document) != export_path.read_bytes():
            raise ControllerError("OUTPUT_CANONICAL_FORM_MISMATCH")
        return manifest

    def verify_owned_container(self, cid: str, role: str, labels: dict) -> None:
        if not ID_RE.fullmatch(cid):
            raise ControllerError("OWNED_CONTAINER_ID_INVALID")
        view = self.inspect_container(cid)
        if view.get("Id") != cid or view.get("Image") != (POSTGRES_ID if role == "postgres" else WORKER_ID) or (view.get("Config") or {}).get("Labels") != labels:
            raise ControllerError("OWNED_CONTAINER_IDENTITY_MISMATCH")

    def remove_container(self, cid: str) -> str:
        self._run(["rm", "--force", "--volumes", cid], 30, 256)
        return "REMOVED"

    def remove_network(self, network_id: str) -> str:
        self._run(["network", "rm", network_id], 15, 256)
        return "REMOVED"

    def persist_receipt(self, token: str, receipt: dict) -> None:
        state = PACKAGE / "run-state-r4"
        state.mkdir(parents=True, exist_ok=True)
        path = state / f"{token}-receipt.json"
        payload = json.dumps(receipt, sort_keys=True, separators=(",", ":")).encode()
        if len(payload) > 512 * 1024:
            raise ControllerError("RUN_RECEIPT_SIZE_LIMIT")
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--preflight-only", action="store_true")
    mode.add_argument("--run", action="store_true")
    parser.add_argument("--grant", type=Path)
    parser.add_argument("--key-file", type=Path)
    parser.add_argument("--owner-policy-approved", action="store_true")
    args = parser.parse_args(argv)
    try:
        contract = load_contract()
        if args.preflight_only:
            print(json.dumps(offline_preflight(), sort_keys=True))
            return 0
        if not args.grant or not args.key_file or not args.owner_policy_approved:
            raise ControllerError("OWNER_POLICY_FRESH_GRANT_AND_KEY_PATH_REQUIRED")
        if not all(item.get("owner_status") == "ACCEPTED" for item in contract.get("owner_policy_decisions", []) if item.get("decision") != "retention"):
            raise ControllerError("OWNER_POLICY_DECISIONS_OPEN")
        if not contract["topology"]["network"].get("host_firewall_policy_sha256"):
            raise ControllerError("HOST_FIREWALL_POLICY_REVIEW_REQUIRED")
        contract_hash = sha256_file(CONTRACT_PATH)
        grant = json.loads(args.grant.read_text(encoding="utf-8"))
        pin_paths = [ROOT / "scripts/p02_r8_research_export_r4.py", ROOT / "scripts/p02_r8_export_worker_r4.py",
                     ROOT / "scripts/p02_r8_research_export_controller_r4.py", PACKAGE / "r8_schema_guard_select.sql",
                     PACKAGE / "r8_candidate_projection_select.sql", ROOT / "scripts/p02_legacy_audit.py",
                     ROOT / contract["input"]["profile_path"], ROOT / contract["input"]["toc_path"]]
        pins = {p.relative_to(ROOT).as_posix(): sha256_file(p) for p in pin_paths}
        token = _check_grant(grant, contract_hash, contract, pins)
        state = PACKAGE / "run-state-r4"
        state.mkdir(parents=True, exist_ok=True)
        marker = state / f"{token}-grant-consumed.json"
        marker_fd = os.open(marker, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(marker_fd, "w", encoding="utf-8") as stream:
            stream.write(json.dumps({"contract_sha256": contract_hash, "grant_sha256": sha256_file(args.grant),
                                     "consumed_utc": datetime.now(timezone.utc).isoformat()}, sort_keys=True))
            stream.flush()
            os.fsync(stream.fileno())
        deadline = time.monotonic() + contract["resource_caps"]["maximum_run_seconds"]
        output_dir = ROOT / "runtime/exports/p02-r8" / token
        result = orchestrate(DockerRuntime(deadline), contract=contract, token=token, contract_hash=contract_hash,
                             output_dir=output_dir, key_file=args.key_file.resolve(), approved_policy=True)
        print(json.dumps(result, sort_keys=True))
        return 0 if result["status"] == "EXPORT_STAGED_LOCAL_ONLY" else 2
    except (ControllerError, OSError, ValueError, json.JSONDecodeError) as exc:
        code = str(exc) if re.fullmatch(r"[A-Z0-9_]+", str(exc)) else "PREFLIGHT_OR_RUNTIME_FAILED"
        print(json.dumps({"status": "REFUSED_OR_FAILED", "code": code,
                          "docker_started": False if "DockerRuntime" not in locals() else "MAY_HAVE_STARTED"}, sort_keys=True), file=sys.stderr)
        return 2 if code.startswith("CONTRACT") else 3


if __name__ == "__main__":
    raise SystemExit(main())
