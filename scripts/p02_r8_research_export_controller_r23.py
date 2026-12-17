"""R23 versioned 2M candidate-pair Docker inspect projection preserving R15 phase diagnostics."""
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

try:
    from scripts import p02_legacy_audit as audit
except ModuleNotFoundError:
    import p02_legacy_audit as audit

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "docs/evidence/p02/r8-export/runtime-package/r23-versioned-pair-bound"
R23_EVIDENCE = ROOT / "docs/evidence/p02/r8-export/runtime-package/r23-versioned-pair-bound"
POSTGRES_BOOTSTRAP_CAP_ADD = ("CHOWN", "DAC_OVERRIDE", "FOWNER", "SETGID", "SETUID")
POSTGRES_BOOTSTRAP_CAP_ADD_INSPECT = ("CAP_CHOWN", "CAP_DAC_OVERRIDE", "CAP_FOWNER", "CAP_SETGID", "CAP_SETUID")
CONTRACT_PATH = PACKAGE / "topology-contract.json"
REVIEWED_CONTROLLER_PATH = ROOT / "scripts/p02_r8_research_export_controller_r23.py"
OUTPUT_ROOT_REL = Path("runtime/exports/p02-r8")
POSTGRES_ID = "sha256:b0f9560a2de083e2cc7382e75f808c7381a32852a7ec49117deedb300e552b24"
WORKER_ID = "sha256:184d2290ea0cec6fcd7bfc27a54643dd9b8010646dc04e13ea6137d9088f44a5"
AUDIT_HELPER_SHA256 = "2015e6ffd14b3dc1bbe8d120463b8a1ebaba9ea199b072c0baa1c49d7af8f532"
TOKEN_RE = re.compile(r"[a-f0-9]{24}\Z")
ID_RE = re.compile(r"[a-f0-9]{64}\Z")
INSPECT_JSON_FIELDS = (
    "Id", "Image", "Status", "Running", "Pid", "StartedAt", "FinishedAt",
    "Labels", "User", "Entrypoint", "Cmd", "HealthcheckTest",
    "NetworkMode", "PortBindings", "ReadonlyRootfs", "Memory", "MemorySwap", "NanoCpus",
    "PidsLimit", "RestartPolicyName", "LogConfigType", "CapAdd", "CapDrop", "SecurityOpt",
    "Tmpfs", "Ports",
)
INSPECT_ENV_REQUIRED = {
    "POSTGRES_USER": "p02_bootstrap",
    "POSTGRES_DB": "p02_export",
    "POSTGRES_PASSWORD_FILE": "/run/secrets/bootstrap-db-password",
    "P02_R8_CONTRACT_SHA256": None,
    "P02_R8_INPUT_SHA256": None,
}
INSPECT_IMAGE_ENV_NAMES = {
    "postgres": frozenset({"PATH", "GOSU_VERSION", "LANG", "PG_MAJOR", "PG_VERSION", "PG_SHA256",
                           "DOCKER_PG_LLVM_DEPS", "PGDATA"}),
    "worker": frozenset({"PATH", "LANG", "GPG_KEY", "PYTHON_VERSION", "PYTHON_SHA256"}),
}
INSPECT_FORMAT = r'''{{printf "Id\t%s\n" (json .Id)}}{{printf "Image\t%s\n" (json .Image)}}{{printf "Status\t%s\n" (json .State.Status)}}{{printf "Running\t%s\n" (json .State.Running)}}{{printf "Pid\t%s\n" (json .State.Pid)}}{{printf "StartedAt\t%s\n" (json .State.StartedAt)}}{{printf "FinishedAt\t%s\n" (json .State.FinishedAt)}}{{printf "Labels\t%s\n" (json .Config.Labels)}}{{printf "User\t%s\n" (json .Config.User)}}{{printf "Entrypoint\t%s\n" (json .Config.Entrypoint)}}{{printf "Cmd\t%s\n" (json .Config.Cmd)}}{{if .Config.Healthcheck}}{{printf "HealthcheckTest\t%s\n" (json .Config.Healthcheck.Test)}}{{else}}{{printf "HealthcheckTest\t%s\n" (json nil)}}{{end}}{{printf "NetworkMode\t%s\n" (json .HostConfig.NetworkMode)}}{{printf "PortBindings\t%s\n" (json .HostConfig.PortBindings)}}{{printf "ReadonlyRootfs\t%s\n" (json .HostConfig.ReadonlyRootfs)}}{{printf "Memory\t%s\n" (json .HostConfig.Memory)}}{{printf "MemorySwap\t%s\n" (json .HostConfig.MemorySwap)}}{{printf "NanoCpus\t%s\n" (json .HostConfig.NanoCpus)}}{{printf "PidsLimit\t%s\n" (json .HostConfig.PidsLimit)}}{{printf "RestartPolicyName\t%s\n" (json .HostConfig.RestartPolicy.Name)}}{{printf "LogConfigType\t%s\n" (json .HostConfig.LogConfig.Type)}}{{printf "CapAdd\t%s\n" (json .HostConfig.CapAdd)}}{{printf "CapDrop\t%s\n" (json .HostConfig.CapDrop)}}{{printf "SecurityOpt\t%s\n" (json .HostConfig.SecurityOpt)}}{{printf "Tmpfs\t%s\n" (json .HostConfig.Tmpfs)}}{{printf "Ports\t%s\n" (json .NetworkSettings.Ports)}}{{range .Mounts}}{{printf "Mount\t%s\t%s\t%s\t%s\n" (json .Type) (json .Source) (json .Destination) (json .RW)}}{{end}}{{range .Config.Env}}{{ $parts := split . "=" }}{{ $key := index $parts 0 }}{{if eq $key "POSTGRES_USER"}}{{printf "Env\t%s\t%s\n" (json $key) (json (index $parts 1))}}{{else if eq $key "POSTGRES_DB"}}{{printf "Env\t%s\t%s\n" (json $key) (json (index $parts 1))}}{{else if eq $key "POSTGRES_PASSWORD_FILE"}}{{printf "Env\t%s\t%s\n" (json $key) (json (index $parts 1))}}{{else if eq $key "P02_R8_CONTRACT_SHA256"}}{{printf "Env\t%s\t%s\n" (json $key) (json (index $parts 1))}}{{else if eq $key "P02_R8_INPUT_SHA256"}}{{printf "Env\t%s\t%s\n" (json $key) (json (index $parts 1))}}{{else}}{{printf "Env\t%s\n" (json $key)}}{{end}}{{end}}'''
INSPECT_FORMAT = INSPECT_FORMAT.split("{{range .Config.Env}}")[0] + r'''{{range .Config.Env}}{{ $parts := split . "=" }}{{ $key := index $parts 0 }}{{if eq (len $parts) 2}}{{if eq $key "POSTGRES_USER"}}{{printf "Env\t%s\t%s\n" (json $key) (json (index $parts 1))}}{{else if eq $key "POSTGRES_DB"}}{{printf "Env\t%s\t%s\n" (json $key) (json (index $parts 1))}}{{else if eq $key "POSTGRES_PASSWORD_FILE"}}{{printf "Env\t%s\t%s\n" (json $key) (json (index $parts 1))}}{{else if eq $key "P02_R8_CONTRACT_SHA256"}}{{printf "Env\t%s\t%s\n" (json $key) (json (index $parts 1))}}{{else if eq $key "P02_R8_INPUT_SHA256"}}{{printf "Env\t%s\t%s\n" (json $key) (json (index $parts 1))}}{{else}}{{printf "Env\t%s\n" (json $key)}}{{end}}{{else}}{{printf "EnvMalformed\t%s\n" (json $key)}}{{end}}{{end}}'''
DOCKER_FAILURE_CATEGORIES = frozenset({
    "TIMEOUT", "OUTPUT_LIMIT", "DOCKER_CLIENT_UNAVAILABLE", "OUTPUT_CAPTURE_FAILURE",
    "PIPE_CLEANUP_FAILURE", "NONZERO_UNCLASSIFIED", "OUTPUT_ENCODING_INVALID", "UNCLASSIFIED",
})
DOCKER_PHASES = frozenset({
    "input_preflight", "runtime_paths", "output_prepare", "credentials_prepare", "postgres_create",
    "postgres_inspect_prestart", "worker_create", "worker_inspect_prestart", "source_mounts_prestart",
    "postgres_start", "postgres_namespace_capture", "postgres_tmpfs_after_start", "postgres_readiness",
    "postgres_tmpfs_before_restore", "restore", "postgres_namespace_postrestore", "reader_grants",
    "source_mounts_postgrants", "postgres_inspect_postgrants", "worker_inspect_postgrants",
    "worker_start", "worker_tmpfs_after_start", "worker_canary",
    "worker_inspect_running", "postgres_inspect_running", "worker_namespace", "worker_access",
    "source_mounts_preexport", "postgres_tmpfs_preexport", "worker_tmpfs_preexport", "export_authorize",
    "worker_export_wait", "worker_failure_diagnostic", "output_validate", "output_acl", "cleanup_inspect_postgres",
    "cleanup_inspect_worker", "cleanup_namespace", "cleanup_remove_worker", "cleanup_remove_postgres",
    "cleanup_output", "cleanup_control", "cleanup_receipt", "unclassified",
})
WORKER_FAILURE_STAGES = frozenset({
    "runtime_canary", "runtime_inputs", "connection_canary", "export_authorization",
    "build_payload", "persist_output",
})
WORKER_FAILURE_CODES = frozenset({
    "INVALID_SOURCE_STREAM", "RAW_STREAM_LIMIT_EXCEEDED", "RAW_ROW_LIMIT_OR_TRUNCATION",
    "INVALID_SOURCE_JSON", "SOURCE_ROW_SCHEMA_MISMATCH", "SCHEMA_STREAM_INVALID", "SCHEMA_RECORD_INVALID",
    "SOURCE_SCHEMA_MISMATCH", "SOURCE_SEGMENT_MISMATCH", "NON_LOOPBACK_INTERFACE_PRESENT",
    "ROUTE_TABLE_UNAVAILABLE", "NON_LOOPBACK_ROUTE_PRESENT", "NETWORK_NAMESPACE_ID_UNAVAILABLE",
    "READER_ROLE_PRIVILEGE_CANARY_FAILED", "READER_TABLE_GRANTS_CANARY_FAILED",
    "READER_WRITE_PRIVILEGE_PRESENT", "READER_WRITE_DENIAL_CANARY_UNEXPECTED",
    "POSTGRES_CONNECTION_CANARY_FAILED", "STDLIB_INVENTORY_UNREADABLE", "STDLIB_INVENTORY_COUNT_MISMATCH",
    "PYTHON_VERSION_MISMATCH", "PYTHON_BINARY_HASH_MISMATCH", "PYTHON_STDLIB_HASH_MISMATCH",
    "WORKER_LIBC_MISMATCH", "PSYCOPG_UNAVAILABLE", "PSYCOPG_RUNTIME_METADATA_UNAVAILABLE",
    "PSYCOPG_RUNTIME_PIN_MISMATCH", "DATABASE_ROW_SHAPE_INVALID", "SOURCE_SCHEMA_COUNT_MISMATCH",
    "HMAC_KEY_LENGTH_INVALID", "PINNED_SEGMENT_COUNTS_INVALID", "SOURCE_ROW_LIMIT_EXCEEDED",
    "RAW_ROW_LIMIT_EXCEEDED", "SOURCE_TOTAL_COUNT_MISMATCH", "SOURCE_SEGMENT_COUNTS_MISMATCH",
    "EXPORT_VALIDATION_FAILED", "SANITIZED_OUTPUT_LIMIT_EXCEEDED", "SANITIZED_ROW_LIMIT_EXCEEDED",
    "OUTPUT_WRITE_BOUNDS_INVALID", "OUTPUT_ALREADY_EXISTS", "RUNTIME_INPUT_UNAVAILABLE",
    "READER_CREDENTIAL_UNAVAILABLE", "READER_CREDENTIAL_INVALID", "WORKER_CONTRACT_ENV_INVALID",
    "POSTGRES_SERVER_VERSION_MISMATCH", "EXPORT_GATE_TIMEOUT", "EXPORT_GATE_INVALID",
    "WORKER_RUNTIME_FAILED",
})
WORKER_FAILURE_SUBSTAGES = frozenset({"NOT_APPLICABLE", "SOURCE_PREFLIGHT", "EXPORT_BUILD",
                                      "CLOSED_VALIDATION", "CANONICAL_ENCODING", "PERSIST_OUTPUT"})
WORKER_FAILURE_EXCEPTION_CLASSES = frozenset({"NONE", "EXPORT_RULE_ERROR", "TYPE_ERROR", "VALUE_ERROR",
                                              "OVERFLOW_ERROR", "UNICODE_ERROR", "OTHER"})
WORKER_FAILURE_RULE_IDS = frozenset({
    "NONE", "EXPORT_RULE_UNMAPPED", "SYNTHETIC_INPUT_IDS_INVALID", "CANDIDATE_PAIR_LIMIT_EXCEEDED",
    "SYNTHETIC_EXPORT_SECRET_INVALID", "INTERNAL_OUTPUT_SCHEMA_MISMATCH", "TOP_LEVEL_SCHEMA_MISMATCH",
    "RESEARCH_MODE_FLAGS_INVALID", "UNSUPPORTED_SEGMENT_COUNT_INVALID", "AGGREGATE_SEGMENT_SET_INVALID",
    "AGGREGATE_SEGMENT_SCHEMA_MISMATCH", "AGGREGATE_COUNT_INVALID", "AGGREGATE_SHARE_INVALID",
    "AGGREGATE_REASON_ENUM_INVALID", "AGGREGATE_REASON_COUNT_INVALID", "OPTIONAL_FEATURE_COUNTER_SCHEMA_MISMATCH",
    "OPTIONAL_FEATURE_COUNTER_INVALID", "ROW_COLLECTION_TYPE_INVALID", "ROW_SCHEMA_MISMATCH",
    "PSEUDONYMOUS_KEY_FORMAT_INVALID", "ROW_KEY_DUPLICATE", "SEGMENT_OR_SPLIT_ENUM_INVALID",
    "SPATIAL_SPLIT_ENUM_INVALID", "TARGET_SCHEMA_INVALID", "TARGET_AMOUNT_TYPE_INVALID",
    "TARGET_AMOUNT_VALUE_INVALID", "TARGET_UNIT_SEGMENT_MISMATCH", "LABEL_PROVENANCE_SCHEMA_MISMATCH",
    "LABEL_PROVENANCE_ENUM_INVALID", "FEATURE_ALLOWLIST_MISMATCH", "FEATURE_VALUE_INVALID",
    "SPATIAL_CELL_FORMAT_INVALID", "REVIEW_STATUS_INVALID", "GROUP_ASSIGNMENT_CONFLICT",
    "SENSITIVITY_COLLECTION_MISMATCH", "SENSITIVITY_EVIDENCE_CLASS_INVALID", "PRIMARY_EVIDENCE_CLASS_INVALID",
    "SELF_CHECK_CANONICAL_FORM_UNSTABLE", "SELF_CHECK_ALLOWLIST_REGRESSION",
})
WORKER_FAILURE_SEGMENTS = frozenset({"apartment_sale", "apartment_rent_daily", "apartment_rent_monthly",
                                     "house_sale", "house_rent_daily", "house_rent_monthly"})
MAX_WORKER_FAILURE_SIDECAR_BYTES = 512
WORKER_FAILURE_PERSISTED_ENVELOPE_OVERHEAD_BYTES = len(b',"record_version":1,"status":"CAPTURED"')
MAX_WORKER_FAILURE_EVIDENCE_BYTES = (MAX_WORKER_FAILURE_SIDECAR_BYTES +
                                     WORKER_FAILURE_PERSISTED_ENVELOPE_OVERHEAD_BYTES)
MAX_WORKER_FAILURE_SOURCE_ROWS = 74_699
MAX_WORKER_FAILURE_SOURCE_BYTES = 256 * 1024 * 1024 + 65_536
MAX_WORKER_FAILURE_CANDIDATE_PAIRS = 2_000_000
ACCEPTED_KEY_POLICY = (
    "ACCEPTED: externally supplied owner-managed protected 32-byte key via --key-file; "
    "the host path and key value are not recorded in this map."
)
BOUNDED_DIAGNOSTIC_POLICY = (
    "canonical closed schema only; 64 MiB cap; raw input rows and key values are never persisted; "
    "bounded aggregate worker-failure diagnostics may be persisted under the exact diagnostic schema "
    "and byte caps."
)
DATABASE_SECRET_CREATION_POLICY = (
    "only bootstrap and reader database credentials are generated under a fresh exact runtime grant; "
    "the owner-managed HMAC key is supplied via --key-file and is not generated."
)


def _worker_failure_record_valid(value: dict) -> bool:
    fields = {"diagnostic_version", "stage", "substage", "code", "rule_id", "exception_class",
              "sqlstate_class", "source_rows", "source_bytes", "source_counts_by_segment", "candidate_pairs"}
    if (not isinstance(value, dict) or set(value) != fields
            or type(value.get("diagnostic_version")) is not int or value["diagnostic_version"] != 2
            or value.get("stage") not in WORKER_FAILURE_STAGES
            or value.get("substage") not in WORKER_FAILURE_SUBSTAGES
            or value.get("code") not in WORKER_FAILURE_CODES
            or value.get("rule_id") not in WORKER_FAILURE_RULE_IDS
            or value.get("exception_class") not in WORKER_FAILURE_EXCEPTION_CLASSES
            or (value.get("sqlstate_class") is not None
                and not (isinstance(value["sqlstate_class"], str)
                         and re.fullmatch(r"[0-9A-Z]{2}", value["sqlstate_class"])) )):
        return False
    for name, maximum in (("source_rows", MAX_WORKER_FAILURE_SOURCE_ROWS),
                          ("source_bytes", MAX_WORKER_FAILURE_SOURCE_BYTES)):
        metric = value.get(name)
        if metric is not None and (type(metric) is not int or metric < 0 or metric > maximum):
            return False
    candidate_pairs = value.get("candidate_pairs")
    pair_limit_failure = value.get("rule_id") == "CANDIDATE_PAIR_LIMIT_EXCEEDED"
    if candidate_pairs is not None and (
            type(candidate_pairs) is not int or candidate_pairs < 0
            or candidate_pairs > MAX_WORKER_FAILURE_CANDIDATE_PAIRS + 1
            or (pair_limit_failure and candidate_pairs != MAX_WORKER_FAILURE_CANDIDATE_PAIRS + 1)
            or (not pair_limit_failure and candidate_pairs > MAX_WORKER_FAILURE_CANDIDATE_PAIRS)):
        return False
    if pair_limit_failure and candidate_pairs != MAX_WORKER_FAILURE_CANDIDATE_PAIRS + 1:
        return False
    counts = value.get("source_counts_by_segment")
    if not isinstance(counts, dict) or set(counts) not in (set(), set(WORKER_FAILURE_SEGMENTS)):
        return False
    if any(type(count) is not int or count < 0 or count > MAX_WORKER_FAILURE_SOURCE_ROWS
           for count in counts.values()):
        return False
    if counts and (value["source_rows"] is None or sum(counts.values()) != value["source_rows"]):
        return False
    if counts and (value["source_bytes"] is None or value["source_rows"] is None):
        return False
    if value["candidate_pairs"] is not None and not counts:
        return False
    if value["rule_id"] != "NONE" and (
            value["code"] != "EXPORT_VALIDATION_FAILED" or value["exception_class"] != "EXPORT_RULE_ERROR"):
        return False
    if value["exception_class"] == "EXPORT_RULE_ERROR" and (
            value["code"] != "EXPORT_VALIDATION_FAILED" or value["rule_id"] == "NONE"):
        return False
    return True


def _docker_failure_category(exc: Exception) -> str:
    """Map known helper outcomes to an allowlist; never serialize exception text."""
    message = str(exc)
    known = {
        "Docker operation exceeded its wall-time limit": "TIMEOUT",
        "Docker stdout exceeded its capture limit": "OUTPUT_LIMIT",
        "Docker metadata or owned runtime operation failed": "DOCKER_CLIENT_UNAVAILABLE",
        "Docker stdout capture failed": "OUTPUT_CAPTURE_FAILURE",
        "Docker pipe handling did not stop within the cleanup bound": "PIPE_CLEANUP_FAILURE",
    }
    return known.get(message, "UNCLASSIFIED")


def _safe_phase(phase: object) -> str:
    return phase if isinstance(phase, str) and phase in DOCKER_PHASES else "unclassified"


def parse_inspect_projection(raw: str) -> dict:
    """Parse only allowlisted inspect fields; never retain the daemon's full inspect object."""
    values: dict[str, object] = {}
    mounts: list[dict] = []
    env: list[str] = []
    allowed = set(INSPECT_JSON_FIELDS)
    try:
        for line in raw.splitlines():
            parts = line.split("\t")
            field = parts[0]
            if field == "Mount":
                if len(parts) != 5:
                    raise ValueError("mount shape")
                mount_type, source, destination, rw = (json.loads(value) for value in parts[1:])
                if (not isinstance(mount_type, str) or not isinstance(source, str)
                        or not isinstance(destination, str) or type(rw) is not bool):
                    raise ValueError("mount types")
                mounts.append({"Type": mount_type, "Source": source,
                               "Destination": destination, "RW": rw})
            elif field == "Env":
                if len(parts) not in (2, 3):
                    raise ValueError("env shape")
                key = json.loads(parts[1])
                if not isinstance(key, str) or not key or "=" in key or "\n" in key:
                    raise ValueError("env key")
                if len(parts) == 3:
                    value = json.loads(parts[2])
                    if not isinstance(value, str):
                        raise ValueError("env value")
                    env.append(f"{key}={value}")
                else:
                    env.append(key)
            elif field == "EnvMalformed":
                raise ValueError("malformed environment projection")
            else:
                if field not in allowed or field in values or len(parts) != 2:
                    raise ValueError("field shape")
                values[field] = json.loads(parts[1])
    except (ValueError, TypeError, json.JSONDecodeError):
        raise ControllerError("DOCKER_INSPECT_PROJECTION_INVALID") from None
    if set(values) != allowed:
        raise ControllerError("DOCKER_INSPECT_PROJECTION_INCOMPLETE")
    return {
        "Id": values["Id"], "Image": values["Image"],
        "State": {key: values[key] for key in ("Status", "Running", "Pid", "StartedAt", "FinishedAt")},
        "Config": {"Labels": values["Labels"], "User": values["User"],
                   "Entrypoint": values["Entrypoint"], "Cmd": values["Cmd"],
                   "Healthcheck": (None if values["HealthcheckTest"] is None else
                                   {"Test": values["HealthcheckTest"]}), "Env": env},
        "HostConfig": {"NetworkMode": values["NetworkMode"], "PortBindings": values["PortBindings"],
                       "ReadonlyRootfs": values["ReadonlyRootfs"], "Memory": values["Memory"],
                       "MemorySwap": values["MemorySwap"], "NanoCpus": values["NanoCpus"],
                       "PidsLimit": values["PidsLimit"],
                       "RestartPolicy": {"Name": values["RestartPolicyName"]},
                       "LogConfig": {"Type": values["LogConfigType"]}, "CapAdd": values["CapAdd"],
                       "CapDrop": values["CapDrop"], "SecurityOpt": values["SecurityOpt"],
                       "Tmpfs": values["Tmpfs"]},
        "Mounts": mounts, "NetworkSettings": {"Ports": values["Ports"]},
    }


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
    if data.get("status") != "OFFLINE_R23_RESOURCE_REPLAN_PREPARED_NOT_APPROVED" or data.get("authorization", {}).get("runtime_authorized") is not False:
        raise ControllerError("CONTRACT_NOT_PREPARED")
    if data.get("resource_caps", {}).get("maximum_candidate_pairs") != MAX_WORKER_FAILURE_CANDIDATE_PAIRS:
        raise ControllerError("CANDIDATE_PAIR_LIMIT_CONTRACT_MISMATCH")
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
    correction = data.get("correction_input_evidence", {})
    interim = ROOT / correction.get("interim_review_path", "")
    if (not interim.is_file() or sha256_file(interim) != correction.get("interim_review_sha256")
            or correction.get("final_verdict_received") is not False
            or correction.get("execution_grant_issued") is not False):
        raise ControllerError("R4_INTERIM_FINDING_PROVENANCE_MISMATCH")
    owner = data["authorization"]
    owner_path = ROOT / owner["owner_execution_scope_path"]
    if not owner_path.is_file() or sha256_file(owner_path) != owner["owner_execution_scope_sha256"]:
        raise ControllerError("OWNER_EXECUTION_SCOPE_PIN_MISMATCH")
    net = data.get("topology", {}).get("network", {})
    if (net.get("mode") != "postgres-none-worker-shared-namespace" or net.get("host_firewall_dependency") is not False
            or net.get("postgres_listen_addresses") != ["127.0.0.1", "::1"]):
        raise ControllerError("NETWORK_CONTRACT_INVALID")
    return data


def offline_preflight() -> dict:
    contract = load_contract()
    required = [
        ROOT / "scripts/p02_r8_research_export_r6.py",
        ROOT / "scripts/p02_r8_export_worker_r8.py",
        REVIEWED_CONTROLLER_PATH,
        PACKAGE / "r8_schema_guard_select.sql",
        PACKAGE / "r8_candidate_projection_select.sql",
        PACKAGE / "pg_hba.conf",
        PACKAGE / "create_reader.sql",
        PACKAGE / "10-create-reader.sh",
        PACKAGE / "owner-policy-decisions.md",
        PACKAGE / "runtime-dependency-map-r23.json",
    ]
    absent = [p.relative_to(ROOT).as_posix() for p in required if not p.is_file()]
    if absent:
        return {"status": "PACKAGE_INCOMPLETE", "missing_files": absent, "docker_called": False}
    pins = runtime_artifact_pins(contract)
    policy_status = [row.get("owner_status") for row in contract.get("owner_policy_decisions", [])]
    return {
        "status": "READY_FOR_RE-REVIEW" if not absent else "PACKAGE_INCOMPLETE",
        "docker_called": False,
        "database_access": False,
        "real_rows": False,
        "export_written": False,
        "python_version_pin": contract["images"]["worker"]["python"],
        "psycopg_version_pin": contract["images"]["worker"]["psycopg"],
        "postgres_version_pin": contract["images"]["postgres"]["server_version"],
        "shared_loopback_namespace": contract["topology"]["network"]["mode"] == "postgres-none-worker-shared-namespace",
        "owner_policy_open": any(value == "OPEN" or (isinstance(value, str) and value.startswith("OPEN_")) for value in policy_status),
        "runtime_authorized": False,
        "host_firewall_dependency": False,
        "engine_headroom_gib": contract["resource_caps"]["engine_headroom_gib"],
        "candidate_pair_limit": contract["resource_caps"]["maximum_candidate_pairs"],
        "runtime_dependency_map_verified": True,
        "runtime_dependency_map_sha256": pins["docs/evidence/p02/r8-export/runtime-package/r23-versioned-pair-bound/runtime-dependency-map-r23.json"],
        "runtime_artifact_count": len(pins),
    }


def _check_grant(grant: dict, contract_hash: str, contract: dict, pins: dict[str, str]) -> str:
    token = grant.get("run_token", "")
    checks = {
        "status": "AUTHORIZED", "verdict": "APPROVE", "runtime_authorized": True,
        "network_mode": "postgres-none-worker-shared-namespace", "contract_sha256": contract_hash,
        "input_sha256": contract["input"]["sha256"], "input_bytes": contract["input"]["bytes"],
        "postgres_image_id": POSTGRES_ID, "worker_image_id": WORKER_ID,
        "resource_caps": contract["resource_caps"], "artifact_sha256": pins,
        "owner_policy_packet_sha256": sha256_file(PACKAGE / "owner-policy-decisions.md"),
        "owner_scope_path": contract["authorization"]["owner_execution_scope_path"],
        "owner_scope_sha256": contract["authorization"]["owner_execution_scope_sha256"],
        "host_firewall_policy_sha256": None,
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


def _runtime_source_paths(contract: dict) -> list[Path]:
    evidence = contract["measured_evidence"]
    correction = contract["correction_input_evidence"]
    owner = contract["authorization"]
    raw = [
        ROOT / "scripts/p02_r8_research_export_r6.py",
        ROOT / "scripts/p02_r8_export_worker_r8.py",
        Path(__file__).resolve(strict=True),
        CONTRACT_PATH,
        PACKAGE / "r8_schema_guard_select.sql",
        PACKAGE / "r8_candidate_projection_select.sql",
        PACKAGE / "pg_hba.conf",
        PACKAGE / "create_reader.sql",
        PACKAGE / "10-create-reader.sh",
        PACKAGE / "owner-policy-decisions.md",
        ROOT / "scripts/p02_legacy_audit.py",
        ROOT / contract["input"]["profile_path"],
        ROOT / contract["input"]["toc_path"],
        ROOT / owner["owner_execution_scope_path"],
        ROOT / owner["owner_policy_packet_path"],
    ]
    raw.extend(ROOT / evidence[key] for key in
               ("review_path", "result_path", "receipt_path", "spent_grant_path", "scope_path"))
    raw.append(ROOT / correction["interim_review_path"])
    unique: dict[str, Path] = {}
    for path in raw:
        unique[path.resolve(strict=True).as_posix()] = path
    return list(unique.values())


def _runtime_mount_map(contract: dict) -> list[dict]:
    return [
        {"container": "postgres", "source": contract["input"]["path"], "destination": "/input/source.dump", "mode": "ro", "kind": "pinned-backup"},
        {"container": "postgres", "source": "runtime-package/pg_hba.conf", "destination": "/runner/pg_hba.conf", "mode": "ro", "kind": "pinned-file"},
        {"container": "postgres", "source": "runtime-package/create_reader.sql", "destination": "/runner/create_reader.sql", "mode": "ro", "kind": "pinned-file"},
        {"container": "postgres", "source": "runtime-package/10-create-reader.sh", "destination": "/docker-entrypoint-initdb.d/10-create-reader.sh", "mode": "ro", "kind": "pinned-file"},
        {"container": "postgres", "source": "runtime-generated:bootstrap-db-password", "destination": "/run/secrets/bootstrap-db-password", "mode": "ro", "kind": "secret"},
        {"container": "postgres", "source": "runtime-generated:reader-db-password", "destination": "/run/secrets/reader-db-password", "mode": "ro", "kind": "secret"},
        {"container": "worker", "source": "scripts/p02_r8_research_export_r6.py", "destination": "/runner/p02_r8_research_export_r6.py", "mode": "ro", "kind": "pinned-file"},
        {"container": "worker", "source": "scripts/p02_r8_export_worker_r8.py", "destination": "/runner/p02_r8_export_worker_r8.py", "mode": "ro", "kind": "pinned-file"},
        {"container": "worker", "source": "runtime-package/r8_schema_guard_select.sql", "destination": "/runner/r8_schema_guard_select.sql", "mode": "ro", "kind": "pinned-file"},
        {"container": "worker", "source": "runtime-package/r8_candidate_projection_select.sql", "destination": "/runner/r8_candidate_projection_select.sql", "mode": "ro", "kind": "pinned-file"},
        {"container": "worker", "source": "owner-managed-protected-key-file-via---key-file", "destination": "/run/secrets/r8-hmac-key", "mode": "ro", "kind": "owner-managed-key"},
        {"container": "worker", "source": "runtime-generated:reader-db-password", "destination": "/run/secrets/reader-db-password", "mode": "ro", "kind": "secret"},
        {"container": "worker", "source": "runtime-owned-output-directory", "destination": "/output", "mode": "rw", "kind": "owned-output"},
    ]


def _validate_runtime_dependency_map(contract: dict, source_pins: dict[str, str]) -> Path:
    path = PACKAGE / "runtime-dependency-map-r23.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        raise ControllerError("RUNTIME_DEPENDENCY_MAP_INVALID") from None
    output_and_key = contract.get("output_and_key", {})
    if (output_and_key.get("key_policy") != ACCEPTED_KEY_POLICY
            or output_and_key.get("output") != BOUNDED_DIAGNOSTIC_POLICY
            or data.get("secrets") != {"creation": DATABASE_SECRET_CREATION_POLICY, "values_recorded": False}
            or data.get("record_version") != 1 or data.get("runtime_authorized") is not False
            or data.get("status") != "VERSIONED_OFFLINE_PACKAGE_NOT_ADMITTED"
            or data.get("contract_sha256") != sha256_file(CONTRACT_PATH)
            or data.get("source_artifact_sha256") != source_pins
            or data.get("container_images") != {name: item["id"] for name, item in contract["images"].items()
                                                 if isinstance(item, dict) and "id" in item}
            or data.get("resource_caps") != contract["resource_caps"]
            or data.get("input") != {key: contract["input"][key] for key in
                                      ("path", "bytes", "sha256", "toc_path", "toc_sha256", "metadata_path",
                                       "metadata_sha256", "sha_sidecar_path", "sha_sidecar_sha256", "profile_path",
                                       "profile_sha256")}
            or data.get("network_topology") != contract["topology"]["network"]
            or data.get("output_and_key") != contract["output_and_key"]
            or data.get("runtime_environment") != {
                "postgres_server": contract["images"]["postgres"]["server_version"],
                "python": contract["images"]["worker"]["python"],
                "psycopg": contract["images"]["worker"]["psycopg"],
            }
            or data.get("gates") != {"fresh_independent_review_required": True,
                                      "fresh_exact_one_use_coordinator_grant_required": True,
                                      "cleanup_reserve_seconds": contract["resource_caps"]["cleanup_reserve_seconds"]}
            or data.get("mounts") != _runtime_mount_map(contract)):
        raise ControllerError("RUNTIME_DEPENDENCY_MAP_MISMATCH")
    return path


def runtime_artifact_pins(contract: dict) -> dict[str, str]:
    """Pin the exact reviewed entrypoint, runtime dependencies and their map."""
    executing = Path(__file__).resolve(strict=True)
    try:
        reviewed = REVIEWED_CONTROLLER_PATH.resolve(strict=True)
    except OSError:
        raise ControllerError("EXECUTING_CONTROLLER_PATH_MISMATCH") from None
    if executing != reviewed:
        raise ControllerError("EXECUTING_CONTROLLER_PATH_MISMATCH")
    paths = _runtime_source_paths(contract)
    if len({p.resolve(strict=True) for p in paths}) != len(paths):
        raise ControllerError("RUNTIME_PIN_PATH_COLLISION")
    source_pins = {p.relative_to(ROOT).as_posix(): sha256_file(p) for p in paths}
    map_path = _validate_runtime_dependency_map(contract, source_pins)
    source_pins[map_path.relative_to(ROOT).as_posix()] = sha256_file(map_path)
    return source_pins


def runtime_output_root() -> Path:
    return ROOT / OUTPUT_ROOT_REL


def runtime_output_path(token: str) -> Path:
    return runtime_output_root() / token


def _check_namespace_view(postgres_namespace: str, worker_namespace: str, pg_id: str, worker_id: str,
                          pg_mode: str, worker_mode: str, pg_ports: dict | None,
                          worker_ports: dict | None) -> None:
    if (not re.fullmatch(r"net:\[[0-9]+\]", postgres_namespace or "")
            or postgres_namespace != worker_namespace or pg_mode != "none"
            or worker_mode != f"container:{pg_id}" or pg_ports not in (None, {})
            or worker_ports not in (None, {})):
        raise ControllerError("NETWORK_NAMESPACE_IDENTITY_MISMATCH")


def validate_loopback_routes(ipv4_routes: str, ipv6_routes: str, interfaces: list[str]) -> None:
    if sorted(interfaces) != ["lo"]:
        raise ControllerError("NON_LOOPBACK_INTERFACE_PRESENT")
    for route_index, table in enumerate((ipv4_routes.splitlines()[1:], ipv6_routes.splitlines())):
        for raw in table:
            fields = raw.split()
            if not fields:
                continue
            route_interface = fields[0] if route_index == 0 else fields[-1]
            if route_interface != "lo":
                raise ControllerError("NON_LOOPBACK_ROUTE_PRESENT")


def reject_reparse_path(path: Path) -> None:
    absolute = Path(os.path.abspath(path))
    probe = Path(absolute.anchor)
    for part in absolute.parts[1:]:
        probe = probe / part
        if not probe.exists() and not probe.is_symlink():
            continue
        stat = probe.lstat()
        attrs = getattr(stat, "st_file_attributes", 0)
        if probe.is_symlink() or attrs & getattr(__import__("stat"), "FILE_ATTRIBUTE_REPARSE_POINT", 0x400):
            raise ControllerError("REPARSE_PATH_COMPONENT_REJECTED")


def validate_acl_report(report: dict, *, directory: bool) -> None:
    owner = report.get("owner_sid")
    current = report.get("current_user_sid")
    rules = report.get("rules")
    expected_inheritance = 3 if directory else 0
    if (owner != current or report.get("dacl_protected") is not True or not isinstance(rules, list)
            or len(rules) != 2):
        raise ControllerError("ACL_EFFECTIVE_OWNER_OR_DACL_MISMATCH")
    sids = sorted(row.get("sid", "") for row in rules if isinstance(row, dict))
    if sids != sorted([current, "S-1-5-18"]):
        raise ControllerError("ACL_IDENTITY_ALLOWLIST_MISMATCH")
    for row in rules:
        if (row.get("type") != "Allow" or row.get("inherited") is not False
                or row.get("rights") != 2032127 or row.get("inheritance") != expected_inheritance
                or row.get("propagation") != 0):
            raise ControllerError("ACL_INHERITANCE_OR_PROPAGATION_MISMATCH")


def require_owner_receipt(output_dir: Path, token: str, contract_hash: str) -> dict:
    receipt_path = output_dir / ".ownership.json"
    reject_reparse_path(receipt_path)
    try:
        doc = json.loads(receipt_path.read_text(encoding="utf-8"))
    except Exception:
        raise ControllerError("OUTPUT_OWNERSHIP_RECEIPT_INVALID") from None
    if doc != {"token": token, "contract_sha256": contract_hash, "version": 1}:
        raise ControllerError("OUTPUT_OWNERSHIP_RECEIPT_MISMATCH")
    return doc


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
    expected_sources = {
        "postgres": {
            "/input/source.dump": ROOT / contract["input"]["path"],
            "/runner/pg_hba.conf": PACKAGE / "pg_hba.conf",
            "/runner/create_reader.sql": PACKAGE / "create_reader.sql",
            "/docker-entrypoint-initdb.d/10-create-reader.sh": PACKAGE / "10-create-reader.sh",
            "/run/secrets/bootstrap-db-password": output_dir.parent / f".control-{token}" / "bootstrap-db-password",
            "/run/secrets/reader-db-password": output_dir / "reader-db-password",
            "/var/lib/postgresql/data": Path("/var/lib/postgresql/data"),
            "/var/run/postgresql": Path("/var/run/postgresql"),
            "/tmp": Path("/tmp"),
        },
        "worker": {
            "/runner/p02_r8_research_export_r6.py": ROOT / "scripts/p02_r8_research_export_r6.py",
            "/runner/p02_r8_export_worker_r8.py": ROOT / "scripts/p02_r8_export_worker_r8.py",
            "/runner/r8_schema_guard_select.sql": PACKAGE / "r8_schema_guard_select.sql",
            "/runner/r8_candidate_projection_select.sql": PACKAGE / "r8_candidate_projection_select.sql",
            "/runner/pg_hba.conf": PACKAGE / "pg_hba.conf",
            "/runner/create_reader.sql": PACKAGE / "create_reader.sql",
            "/run/secrets/reader-db-password": output_dir / "reader-db-password",
            "/run/secrets/r8-hmac-key": key_file, "/output": output_dir,
            "/tmp": Path("/tmp"),
        },
    }
    pg_id = worker_id = None
    output_owned = False
    control_owned = False
    bootstrap_secret = None
    total_deadline = getattr(runtime, "deadline", time.monotonic() + contract["resource_caps"]["maximum_run_seconds"])
    receipt = {"status": "RUNNING", "network_owned": False, "containers_owned": [],
               "schema_guard": "NOT_RUN", "projection": "NOT_RUN", "source_counts": None,
               "export_sha256": None, "cleanup": {}, "ownership": "NOT_CREATED",
               "docker_failures": {"runtime": [], "cleanup": []},
               "runtime_error": None, "cleanup_error": None, "effective_tmpfs": {}}
    canary = {}
    pg_ns = None
    phase_error = None
    worker_diagnostic_persisted = True
    def mark_phase(name: str) -> None:
        setattr(runtime, "current_phase", _safe_phase(name))
    try:
        mark_phase("input_preflight")
        runtime.verify_pinned_input(contract)
        mark_phase("runtime_paths")
        runtime.verify_runtime_paths(output_dir, key_file)
        mark_phase("output_prepare")
        try:
            runtime.prepare_protected_output(output_dir, key_file, token, contract_hash)
        finally:
            stages = getattr(runtime, "output_creation_state", {})
            output_owned = stages.get("directory_created") is True
            receipt["output_creation_stages"] = dict(stages)
            if output_owned:
                receipt["ownership"] = ("EXCLUSIVE_OUTPUT_DIRECTORY_AND_RECEIPT_CREATED"
                                         if stages.get("receipt_written") is True
                                         else "PARTIAL_OUTPUT_DIRECTORY_CREATED_RECEIPT_UNAVAILABLE")
        try:
            mark_phase("credentials_prepare")
            bootstrap_secret = runtime.create_runtime_credentials(output_dir, token, contract_hash)
        finally:
            stages = getattr(runtime, "control_creation_state", {})
            control_owned = stages.get("directory_created") is True
            receipt["control_creation_stages"] = dict(stages)
        mark_phase("postgres_create")
        pg_id = runtime.create_postgres(contract, labels, output_dir, bootstrap_secret)
        receipt["containers_owned"].append({"role": "postgres", "id": pg_id})
        mark_phase("postgres_inspect_prestart")
        runtime.verify_owned_container(pg_id, "postgres", labels, "none")
        mark_phase("worker_create")
        worker_id = runtime.create_worker(contract, labels, pg_id, output_dir, key_file)
        receipt["containers_owned"].append({"role": "worker", "id": worker_id})
        mark_phase("postgres_inspect_prestart")
        _check_r5_container_view(runtime.inspect_container(pg_id), pg_id, "postgres", POSTGRES_ID, labels,
                                 "none", contract, expected_sources["postgres"])
        mark_phase("worker_inspect_prestart")
        _check_r5_container_view(runtime.inspect_container(worker_id), worker_id, "worker", WORKER_ID, labels,
                                 f"container:{pg_id}", contract, expected_sources["worker"])
        mark_phase("source_mounts_prestart")
        runtime.verify_container_source_mounts(pg_id, worker_id, labels, contract, expected_sources)
        mark_phase("postgres_start")
        runtime.start_postgres(pg_id)
        mark_phase("postgres_namespace_capture")
        pg_ns = runtime.verify_loopback_namespace(pg_id, None)
        mark_phase("postgres_tmpfs_after_start")
        receipt["effective_tmpfs"]["postgres_after_start"] = runtime.verify_effective_tmpfs(pg_id, "postgres", contract)
        mark_phase("postgres_readiness")
        runtime.wait_postgres(pg_id, 120)
        mark_phase("postgres_tmpfs_before_restore")
        receipt["effective_tmpfs"]["postgres_before_restore"] = runtime.verify_effective_tmpfs(pg_id, "postgres", contract)
        mark_phase("restore")
        runtime.restore_once(pg_id, contract["input"]["path"], 2700)
        mark_phase("postgres_namespace_postrestore")
        runtime.verify_loopback_namespace(pg_id, pg_ns)
        mark_phase("reader_grants")
        runtime.apply_reader_grants(pg_id)
        mark_phase("source_mounts_postgrants")
        runtime.verify_container_source_mounts(pg_id, worker_id, labels, contract, expected_sources)
        mark_phase("worker_start")
        runtime.start_worker(worker_id)
        mark_phase("worker_tmpfs_after_start")
        receipt["effective_tmpfs"]["worker_after_start"] = runtime.verify_effective_tmpfs(worker_id, "worker", contract)
        mark_phase("worker_canary")
        canary = runtime.wait_worker_canary(worker_id, output_dir, 30, contract_hash,
                                            contract["input"]["sha256"])
        if canary.get("status") != "CANARY_PASS" or canary.get("server_version_num") != 170011:
            raise ControllerError("WORKER_CONNECTION_CANARY_FAILED")
        if canary.get("network_namespace") != pg_ns:
            raise ControllerError("SHARED_NETWORK_NAMESPACE_CANARY_MISMATCH")
        mark_phase("postgres_inspect_running")
        _check_r5_container_view(runtime.inspect_container(pg_id), pg_id, "postgres", POSTGRES_ID, labels,
                                 "none", contract, expected_sources["postgres"], expected_status="running")
        mark_phase("worker_inspect_running")
        _check_r5_container_view(runtime.inspect_container(worker_id), worker_id, "worker", WORKER_ID, labels,
                                 f"container:{pg_id}", contract, expected_sources["worker"], expected_status="running")
        mark_phase("worker_namespace")
        runtime.verify_loopback_namespace(pg_id, canary.get("network_namespace"))
        mark_phase("worker_access")
        runtime.verify_worker_file_access(worker_id, output_dir, key_file)
        receipt["schema_guard"] = "DEFERRED_TO_WORKER_READ_ONLY_TX"
        mark_phase("source_mounts_preexport")
        runtime.verify_container_source_mounts(pg_id, worker_id, labels, contract, expected_sources)
        mark_phase("postgres_tmpfs_preexport")
        receipt["effective_tmpfs"]["postgres_before_export"] = runtime.verify_effective_tmpfs(pg_id, "postgres", contract)
        mark_phase("worker_tmpfs_preexport")
        receipt["effective_tmpfs"]["worker_before_export"] = runtime.verify_effective_tmpfs(worker_id, "worker", contract)
        mark_phase("export_authorize")
        runtime.authorize_export(output_dir, contract_hash, contract["input"]["sha256"])
        mark_phase("worker_export_wait")
        worker_exit = runtime.wait_worker(worker_id, 2700)
        if worker_exit != 0:
            mark_phase("worker_failure_diagnostic")
            diagnostic = runtime.read_worker_failure(output_dir)
            receipt["worker_failure_diagnostic"] = diagnostic
            worker_diagnostic_persisted = False
            try:
                runtime.persist_worker_failure(token, diagnostic)
                worker_diagnostic_persisted = True
                receipt["worker_failure_evidence"] = "PERSISTED_BEFORE_CLEANUP"
            except Exception:
                receipt["worker_failure_evidence"] = "PERSIST_FAILED_SIDECAR_RETAINED"
            raise ControllerError("WORKER_EXPORT_FAILED")
        mark_phase("output_validate")
        manifest = runtime.validate_output(output_dir, contract)
        mark_phase("output_acl")
        runtime.verify_final_output_acl(output_dir, key_file)
        receipt.update({"status": "EXPORT_STAGED_LOCAL_ONLY", "source_counts": manifest["source_counts_by_segment"],
                        "export_sha256": manifest["output_sha256"], "schema_guard": "PASS",
                        "projection": "PASS_READ_ONLY_AND_COMPLETE"})
    except Exception as exc:
        receipt["status"] = "FAILED"
        receipt["failure_code"] = str(exc) if re.fullmatch(r"[A-Z0-9_]+", str(exc)) else "RUNTIME_PHASE_FAILED"
        phase_error = receipt["failure_code"]
        receipt["runtime_error"] = phase_error
    finally:
        # Keep the reserved cleanup budget; only exact verified container IDs and an
        # output directory created by this run's exclusive ownership receipt qualify.
        setattr(runtime, "cleanup_mode", True)
        namespace_ok = True
        neverstarted_ids = set()
        try:
            for role, cid in (("postgres", pg_id), ("worker", worker_id)):
                if cid is None:
                    continue
                mark_phase("cleanup_inspect_postgres" if role == "postgres" else "cleanup_inspect_worker")
                view = runtime.inspect_container(cid)
                status = (view.get("State") or {}).get("Status")
                if status not in {"created", "running", "exited"}:
                    raise ControllerError("CLEANUP_CONTAINER_STATE_AMBIGUOUS")
                mode = "none" if role == "postgres" else f"container:{pg_id}"
                if status == "created":
                    _check_neverstarted_cleanup_view(view, cid, role,
                                                     POSTGRES_ID if role == "postgres" else WORKER_ID,
                                                     labels, mode)
                    neverstarted_ids.add(cid)
                else:
                    _check_r5_container_view(view, cid, role, POSTGRES_ID if role == "postgres" else WORKER_ID,
                                             labels, mode, contract, expected_sources[role], expected_status=status)
            extant_ids = {cid for cid in (pg_id, worker_id) if cid is not None}
            all_neverstarted = extant_ids.issubset(neverstarted_ids)
            if pg_id is not None and not all_neverstarted:
                reported_ns = canary.get("network_namespace")
                if reported_ns is not None and reported_ns != pg_ns:
                    raise ControllerError("CLEANUP_CANARY_NAMESPACE_MISMATCH")
                mark_phase("cleanup_namespace")
                runtime.verify_namespace_for_cleanup(pg_id, worker_id, pg_ns)
        except Exception:
            namespace_ok = False
            receipt["cleanup"]["namespace"] = "IDENTITY_OR_ROUTE_UNVERIFIED"
        for role, cid in (("worker", worker_id), ("postgres", pg_id)):
            if cid is None:
                continue
            if not namespace_ok:
                receipt["cleanup"][role] = "NOT_REMOVED_NAMESPACE_UNVERIFIED"
                continue
            if role == "postgres" and worker_id is not None and receipt["cleanup"].get("worker") != "REMOVED":
                receipt["cleanup"][role] = "NOT_REMOVED_WORKER_STILL_OWNED_OR_AMBIGUOUS"
                continue
            try:
                expected_ns_mode = f"container:{pg_id}" if role == "worker" else "none"
                if cid in neverstarted_ids:
                    mark_phase("cleanup_inspect_worker" if role == "worker" else "cleanup_inspect_postgres")
                    view = runtime.inspect_container(cid)
                    _check_neverstarted_cleanup_view(view, cid, role,
                                                     POSTGRES_ID if role == "postgres" else WORKER_ID,
                                                     labels, expected_ns_mode)
                    mark_phase("cleanup_remove_worker" if role == "worker" else "cleanup_remove_postgres")
                    receipt["cleanup"][role] = runtime.remove_neverstarted_container(cid)
                else:
                    mark_phase("cleanup_remove_worker" if role == "worker" else "cleanup_remove_postgres")
                    runtime.verify_owned_container(cid, role, labels, expected_ns_mode)
                    receipt["cleanup"][role] = runtime.remove_container(cid)
            except Exception:
                receipt["cleanup"][role] = "IDENTITY_OR_REMOVE_UNVERIFIED"
        containers_safe = all(cid is None or receipt["cleanup"].get(role) == "REMOVED"
                              for role, cid in (("worker", worker_id), ("postgres", pg_id)))
        if output_owned and containers_safe:
            if not worker_diagnostic_persisted:
                receipt["cleanup"]["output"] = "WORKER_DIAGNOSTIC_EVIDENCE_PERSIST_FAILED_OUTPUT_RETAINED"
            else:
                try:
                    mark_phase("cleanup_output")
                    require_owner_receipt(output_dir, token, contract_hash)
                    runtime.cleanup_output(output_dir, token, contract_hash,
                                           remove_export=receipt["status"] != "EXPORT_STAGED_LOCAL_ONLY")
                    receipt["cleanup"]["output"] = "EXACT_OWNED_OUTPUT_CLEANED" if receipt["status"] != "EXPORT_STAGED_LOCAL_ONLY" else "SUCCESS_OUTPUT_RETAINED"
                except ControllerError as exc:
                    receipt["cleanup"]["output"] = ("REFUSED_MISSING_OR_INVALID_OWNER_RECEIPT"
                                                     if str(exc).startswith("OUTPUT_OWNERSHIP_RECEIPT_")
                                                     else "OWNED_OUTPUT_CLEANUP_FAILED")
                except Exception:
                    receipt["cleanup"]["output"] = "OWNED_OUTPUT_CLEANUP_FAILED"
        elif output_owned:
            receipt["cleanup"]["output"] = "RETAINED_CONTAINERS_NOT_CONFIRMED_REMOVED"
        if control_owned and containers_safe:
            try:
                mark_phase("cleanup_control")
                runtime.cleanup_control(output_dir, token, contract_hash)
                receipt["cleanup"]["control"] = "EXACT_PROTECTED_CONTROL_CLEANED"
            except ControllerError as exc:
                receipt["cleanup"]["control"] = ("REFUSED_MISSING_OR_INVALID_CONTROL_RECEIPT"
                                                  if str(exc).startswith("OUTPUT_OWNERSHIP_RECEIPT_")
                                                  else "PROTECTED_CONTROL_CLEANUP_FAILED")
            except Exception:
                receipt["cleanup"]["control"] = "PROTECTED_CONTROL_CLEANUP_FAILED"
        elif control_owned:
            receipt["cleanup"]["control"] = "RETAINED_CONTAINERS_NOT_CONFIRMED_REMOVED"
        if time.monotonic() > total_deadline:
            receipt["cleanup"]["deadline"] = "CLEANUP_TOTAL_DEADLINE_EXCEEDED"
        cleanup_failures = [name for name, value in receipt["cleanup"].items()
                            if value not in {"REMOVED", "SUCCESS_OUTPUT_RETAINED", "EXACT_OWNED_OUTPUT_CLEANED",
                                             "EXACT_PROTECTED_CONTROL_CLEANED"}]
        _set_failure_fields(receipt, phase_error, cleanup_failures)
        receipt["docker_failures"] = {
            "runtime": list(getattr(runtime, "runtime_docker_failures", [])),
            "cleanup": list(getattr(runtime, "cleanup_docker_failures", [])),
        }
        mark_phase("cleanup_receipt")
        try:
            runtime.persist_receipt(token, receipt)
        except Exception:
            receipt["cleanup"]["receipt"] = "PERSIST_FAILED"
            receipt["status"] = "FAILED"
            if receipt.get("cleanup_error") is None:
                receipt["cleanup_error"] = "RECEIPT_PERSIST_FAILED"
            receipt["failure_code"] = (
                "WORKER_DIAGNOSTIC_PERSIST_FAILED_OUTPUT_RETAINED_RECEIPT_PERSIST_FAILED"
                if not worker_diagnostic_persisted else phase_error or "CLEANUP_OR_RECEIPT_FAILED")
    failures = [name for name, value in receipt["cleanup"].items()
                if value not in {"REMOVED", "SUCCESS_OUTPUT_RETAINED", "EXACT_OWNED_OUTPUT_CLEANED",
                                 "EXACT_PROTECTED_CONTROL_CLEANED"}]
    if failures or phase_error or "receipt" in failures:
        raise ControllerError(receipt["failure_code"]) from None
    return receipt


def _check_r5_container_view(view: dict, cid: str, role: str, image_id: str, labels: dict,
                             expected_network_mode: str, contract: dict,
                             expected_sources: dict[str, Path], expected_status: str = "created") -> None:
    config = view.get("Config") or {}
    host = view.get("HostConfig") or {}
    caps = contract["resource_caps"]
    memory = caps["postgres_memory_bytes"] if role == "postgres" else caps["worker_memory_bytes"]
    cpu = caps["postgres_cpus"] if role == "postgres" else caps["worker_cpus"]
    pids = caps["postgres_pids"] if role == "postgres" else caps["worker_pids"]
    command = (["postgres", "-c", "listen_addresses=127.0.0.1,::1", "-c", "hba_file=/runner/pg_hba.conf",
                "-c", "password_encryption=scram-sha-256"]
               if role == "postgres" else ["-u", "/runner/p02_r8_export_worker_r8.py", "--run"])
    entrypoint = ["docker-entrypoint.sh"] if role == "postgres" else ["python"]
    mounts = view.get("Mounts") or []
    destinations = [m.get("Destination") for m in mounts if isinstance(m, dict)]
    network_ports = (view.get("NetworkSettings") or {}).get("Ports") or {}
    no_ports = (host.get("PortBindings") in (None, {})
                and all(value in (None, []) for value in network_ports.values()))
    if (view.get("Id") != cid or view.get("Image") != image_id
            or (view.get("State") or {}).get("Status") != expected_status
            or not _labels_match(role, config.get("Labels"), labels) or host.get("NetworkMode") != expected_network_mode
            or not no_ports or host.get("ReadonlyRootfs") is not True or host.get("Memory") != memory
            or host.get("MemorySwap") != memory or host.get("NanoCpus") != int(cpu * 1_000_000_000)
            or host.get("PidsLimit") != pids or config.get("User") != ("" if role == "postgres" else "65534:65534")
            or host.get("RestartPolicy", {}).get("Name") != "no" or host.get("LogConfig", {}).get("Type") != "none"
            or not _capability_contract_matches(view, role)
            or (host.get("SecurityOpt") or []) != ["no-new-privileges:true"]
            or config.get("Entrypoint") != entrypoint or config.get("Cmd") != command
            or host.get("Tmpfs") != ({"/var/lib/postgresql/data": "rw,noexec,nosuid,nodev,size=10737418240",
                                       "/var/run/postgresql": "rw,noexec,nosuid,nodev,size=67108864",
                                       "/tmp": "rw,noexec,nosuid,nodev,size=536870912"} if role == "postgres" else
                                      {"/tmp": "rw,noexec,nosuid,nodev,size=536870912"})
            or (config.get("Healthcheck") or {}).get("Test") != ["NONE"]
            or len(destinations) != len(set(destinations))):
        raise ControllerError(f"{role.upper()}_R5_CONTAINER_CONTRACT_MISMATCH")
    expected_bind_mounts = ({"/input/source.dump", "/runner/pg_hba.conf", "/runner/create_reader.sql",
                        "/docker-entrypoint-initdb.d/10-create-reader.sh", "/run/secrets/bootstrap-db-password",
                        "/run/secrets/reader-db-password"}
                       if role == "postgres" else
                       {"/runner/p02_r8_research_export_r6.py", "/runner/p02_r8_export_worker_r8.py",
                        "/runner/r8_schema_guard_select.sql", "/runner/r8_candidate_projection_select.sql",
                        "/run/secrets/r8-hmac-key", "/run/secrets/reader-db-password", "/output"})
    expected_tmpfs = ({"/var/lib/postgresql/data": "rw,noexec,nosuid,nodev,size=10737418240",
                       "/var/run/postgresql": "rw,noexec,nosuid,nodev,size=67108864",
                       "/tmp": "rw,noexec,nosuid,nodev,size=536870912"} if role == "postgres" else
                      {"/tmp": "rw,noexec,nosuid,nodev,size=536870912"})
    if set(destinations) != expected_bind_mounts or host.get("Tmpfs") != expected_tmpfs:
        raise ControllerError(f"{role.upper()}_MOUNT_ALLOWLIST_MISMATCH")
    for mount in mounts:
        destination = mount["Destination"]
        expected_source = expected_sources.get(destination)
        expected_rw = role == "worker" and destination == "/output"
        if (mount.get("Type") != "bind" or mount.get("RW") is not expected_rw
                or expected_source is None or not _docker_source_matches(mount.get("Source", ""), expected_source)):
            raise ControllerError("R5_BIND_SOURCE_OR_MODE_MISMATCH")
    if role == "postgres" and not {"/input/source.dump", "/runner/pg_hba.conf", "/docker-entrypoint-initdb.d/10-create-reader.sh",
                                        "/run/secrets/bootstrap-db-password", "/run/secrets/reader-db-password"}.issubset(destinations):
        raise ControllerError("POSTGRES_BOOTSTRAP_MOUNT_MISMATCH")
    if role == "worker" and not {"/runner/p02_r8_research_export_r6.py", "/runner/p02_r8_export_worker_r8.py",
                                      "/runner/r8_schema_guard_select.sql", "/runner/r8_candidate_projection_select.sql",
                                      "/run/secrets/r8-hmac-key", "/run/secrets/reader-db-password", "/output"}.issubset(destinations):
        raise ControllerError("WORKER_MOUNT_MISMATCH")
    env = config.get("Env") or []
    env_map: dict[str, str] = {}
    env_names: list[str] = []
    for item in env:
        if not isinstance(item, str) or not item:
            raise ControllerError("R5_ENVIRONMENT_PROJECTION_INVALID")
        key, separator, value = item.partition("=")
        if not key or key in env_names or (separator and not value):
            raise ControllerError("R5_ENVIRONMENT_PROJECTION_INVALID")
        env_names.append(key)
        if separator:
            env_map[key] = value
    if role == "postgres":
        expected_env = {"POSTGRES_USER": "p02_bootstrap", "POSTGRES_DB": "p02_export",
                        "POSTGRES_PASSWORD_FILE": "/run/secrets/bootstrap-db-password"}
        allowed_env_names = INSPECT_IMAGE_ENV_NAMES["postgres"] | set(expected_env)
    else:
        expected_env = {"P02_R8_CONTRACT_SHA256": labels["org.openai.codex.p02.export.contract"],
                        "P02_R8_INPUT_SHA256": labels["org.openai.codex.p02.export.input"]}
        allowed_env_names = INSPECT_IMAGE_ENV_NAMES["worker"] | set(expected_env)
    if any(env_names.count(k) != 1 or env_map.get(k) != v for k, v in expected_env.items()):
        raise ControllerError("R5_ENVIRONMENT_CONTRACT_MISMATCH")
    if any(re.search(r"PASSWORD|SECRET|TOKEN|DATABASE_URL", key, re.I)
           and key not in {"POSTGRES_PASSWORD_FILE"} for key in env_names):
        raise ControllerError("R5_SECRET_ENVIRONMENT_FORBIDDEN")
    if set(env_names) - allowed_env_names:
        raise ControllerError("R5_ENVIRONMENT_EXTRA_NAME_FORBIDDEN")


COMPOSE_WORKER_LABELS = {
    "com.docker.compose.project": "scrapping-999",
    "com.docker.compose.service": "geo-importer",
    "com.docker.compose.version": "5.1.4",
}


def _labels_match(role: str, actual: object, ownership_labels: dict) -> bool:
    if not isinstance(actual, dict):
        return False
    expected = dict(ownership_labels)
    if role == "worker":
        expected.update(COMPOSE_WORKER_LABELS)
    return actual == expected


def _capability_contract_matches(view: dict, role: str) -> bool:
    host = view.get("HostConfig") or {}
    raw_cap_add = host.get("CapAdd")
    raw_cap_drop = host.get("CapDrop")
    expected_add = list(POSTGRES_BOOTSTRAP_CAP_ADD_INSPECT) if role == "postgres" else []
    cap_add_valid = (raw_cap_add is None and role == "worker") or (
        isinstance(raw_cap_add, list) and len(raw_cap_add) <= 64
        and all(isinstance(item, str) and len(item) <= 128
                and re.fullmatch(r"(?:CAP_)?[A-Z][A-Z0-9_]*", item) for item in raw_cap_add))
    cap_drop_valid = (isinstance(raw_cap_drop, list) and len(raw_cap_drop) <= 64
                      and all(isinstance(item, str) and len(item) <= 128
                              and re.fullmatch(r"(?:CAP_)?[A-Z][A-Z0-9_]*", item) for item in raw_cap_drop))
    observed_add = [] if raw_cap_add is None else raw_cap_add
    return (cap_add_valid and cap_drop_valid and raw_cap_drop == ["ALL"]
            and sorted(observed_add) == sorted(expected_add)
            and (host.get("SecurityOpt") or []) == ["no-new-privileges:true"])


def _never_started_state(state: dict) -> bool:
    zero = "0001-01-01T00:00:00Z"
    return (state.get("Status") == "created" and state.get("Running") is False and state.get("Pid") == 0
            and state.get("StartedAt") == zero and state.get("FinishedAt") == zero)


def _check_neverstarted_cleanup_view(view: dict, cid: str, role: str, image_id: str,
                                     labels: dict, expected_network_mode: str) -> None:
    config = view.get("Config") or {}
    host = view.get("HostConfig") or {}
    ports = (view.get("NetworkSettings") or {}).get("Ports") or {}
    no_ports = (host.get("PortBindings") in (None, {})
                and all(value in (None, []) for value in ports.values()))
    if (view.get("Id") != cid or view.get("Image") != image_id
            or not _labels_match(role, config.get("Labels"), labels)
            or not _capability_contract_matches(view, role)
            or not _never_started_state(view.get("State") or {})
            or host.get("NetworkMode") != expected_network_mode or not no_ports):
        raise ControllerError("NEVERSTARTED_CLEANUP_IDENTITY_STATE_MISMATCH")


def _effective_tmpfs_contract(role: str, contract: dict) -> dict[str, int]:
    caps = contract["resource_caps"]
    if role == "postgres":
        return {"/var/lib/postgresql/data": caps["pgdata_tmpfs_bytes"],
                "/var/run/postgresql": caps["socket_tmpfs_bytes"],
                "/tmp": caps["tmp_tmpfs_bytes"]}
    if role == "worker":
        return {"/tmp": caps["tmp_tmpfs_bytes"]}
    raise ControllerError("EFFECTIVE_TMPFS_ROLE_INVALID")


def validate_effective_tmpfs(mountinfo: str, expected: dict[str, int]) -> list[dict]:
    """Return sanitized mismatches for exact running tmpfs targets only."""
    targets: dict[str, list[dict]] = {}
    malformed = False
    for line in mountinfo.splitlines():
        fields = line.split()
        try:
            separator = fields.index("-")
            target = fields[4]
            mount_options = set(fields[5].split(","))
            fs_type = fields[separator + 1]
            source = fields[separator + 2]
            super_options = set(fields[separator + 3].split(","))
        except (IndexError, ValueError):
            malformed = True
            continue
        if target in expected:
            targets.setdefault(target, []).append({"mount_options": mount_options,
                                                    "fs_type": fs_type, "source": source,
                                                    "super_options": super_options})
    failures = []
    if malformed:
        failures.append({"field": "mountinfo_format", "expected": "valid mountinfo", "actual": "malformed"})
    for target, expected_size in expected.items():
        semantic = {"/var/lib/postgresql/data": "pgdata", "/var/run/postgresql": "socket",
                    "/tmp": "tmp"}.get(target, "unknown")
        mounts = targets.get(target, [])
        if len(mounts) != 1:
            failures.append({"field": f"{semantic}.count", "expected": 1, "actual": len(mounts)})
            continue
        mount = mounts[0]
        options = mount["mount_options"] | mount["super_options"]
        sizes = [value for value in options if value.startswith("size=")]
        actual_size = audit.tmpfs_size_bytes(sizes[0]) if len(sizes) == 1 else None
        checks = (
            ("type", mount["fs_type"] == "tmpfs", "tmpfs", mount["fs_type"]),
            ("source", mount["source"] == "tmpfs", "tmpfs", "tmpfs" if mount["source"] == "tmpfs" else "OTHER"),
            ("mount_rw", "rw" in mount["mount_options"] and "ro" not in mount["mount_options"], True,
             "rw" in mount["mount_options"] and "ro" not in mount["mount_options"]),
            ("super_rw", "rw" in mount["super_options"] and "ro" not in mount["super_options"], True,
             "rw" in mount["super_options"] and "ro" not in mount["super_options"]),
            ("mount_noexec", "noexec" in mount["mount_options"], True, "noexec" in mount["mount_options"]),
            ("mount_nosuid", "nosuid" in mount["mount_options"], True, "nosuid" in mount["mount_options"]),
            ("mount_nodev", "nodev" in mount["mount_options"], True, "nodev" in mount["mount_options"]),
            ("size_bytes", actual_size == expected_size, expected_size, actual_size),
        )
        for name, passed, want, got in checks:
            if not passed:
                failures.append({"field": f"{semantic}.{name}", "expected": want, "actual": got})
    return failures


def _postgres_socket_mount_target(mountinfo: str, resolved_target: str) -> str:
    """Resolve the one measured PostgreSQL socket tmpfs alias without weakening its contract."""
    aliases = audit.SOCKET_PATH_ALIASES
    if resolved_target not in aliases:
        raise ControllerError("POSTGRES_SOCKET_ALIAS_UNVERIFIED")
    observed = []
    malformed = False
    for line in mountinfo.splitlines():
        fields = line.split()
        try:
            target = fields[4]
            fields.index("-")
        except (IndexError, ValueError):
            malformed = True
            continue
        if target in aliases:
            observed.append(target)
    if malformed or len(observed) != 1 or observed[0] != resolved_target:
        raise ControllerError("POSTGRES_SOCKET_ALIAS_MISMATCH")
    return resolved_target


class DockerRuntime:
    """Fixed-endpoint Docker adapter; every command discards stderr and bounds output/time."""
    endpoint = "npipe:////./pipe/dockerDesktopLinuxEngine"

    def __init__(self, deadline: float):
        self.deadline = deadline
        self.cleanup_mode = False
        self.current_phase = "input_preflight"
        self.runtime_docker_failures: list[dict] = []
        self.cleanup_docker_failures: list[dict] = []

    def _record_docker_failure(self, phase: str, started: float, category: str,
                               returncode: int | None = None) -> None:
        safe_phase = _safe_phase(phase)
        safe_category = category if category in DOCKER_FAILURE_CATEGORIES else "UNCLASSIFIED"
        elapsed_ms = int(max(0, min(3_600_000, (time.monotonic() - started) * 1000)))
        item = {"phase": safe_phase, "elapsed_ms": elapsed_ms,
                "returncode": returncode if type(returncode) is int else None,
                "category": safe_category}
        target = self.cleanup_docker_failures if safe_phase.startswith("cleanup_") else self.runtime_docker_failures
        target.append(item)

    def _run(self, args: list[str], seconds: int = 30, cap: int = 4096) -> str:
        started = time.monotonic()
        phase = _safe_phase(self.current_phase)
        effective_deadline = self.deadline if self.cleanup_mode else self.deadline - 120
        remaining = effective_deadline - time.monotonic()
        if remaining <= 0:
            raise ControllerError("TOTAL_RUNTIME_BUDGET_EXHAUSTED")
        try:
            result = audit.docker(args, timeout=min(seconds, remaining), stdout_limit_bytes=cap)
        except Exception as exc:
            self._record_docker_failure(phase, started, _docker_failure_category(exc))
            raise ControllerError("BOUNDED_DOCKER_OPERATION_FAILED") from None
        if result.returncode != 0:
            self._record_docker_failure(phase, started, "NONZERO_UNCLASSIFIED", result.returncode)
            raise ControllerError("BOUNDED_DOCKER_OPERATION_FAILED")
        try:
            return result.stdout.decode("utf-8", "strict").strip()
        except UnicodeError:
            self._record_docker_failure(phase, started, "OUTPUT_ENCODING_INVALID", result.returncode)
            raise ControllerError("DOCKER_OUTPUT_ENCODING_INVALID") from None

    @staticmethod
    def _label_args(labels: dict) -> list[str]:
        return [item for k, v in labels.items() for item in ("--label", f"{k}={v}")]

    def create_runtime_credentials(self, output_dir: Path, token: str, contract_hash: str) -> Path:
        import secrets
        control_dir = output_dir.parent / f".control-{token}"
        self.control_creation_state = {"directory_created": False,
                                       "receipt_written": False, "credentials_created": 0}
        reject_reparse_path(control_dir)
        if control_dir.exists() or control_dir.is_symlink():
            raise ControllerError("CONTROL_PATH_NOT_EXCLUSIVE")
        os.mkdir(control_dir)
        self.control_creation_state["directory_created"] = True
        reject_reparse_path(control_dir)
        owner = json.dumps({"token": token, "contract_sha256": contract_hash, "version": 1},
                           sort_keys=True, separators=(",", ":")).encode()
        fd = os.open(control_dir / ".ownership.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(owner); stream.flush(); os.fsync(stream.fileno())
        self.control_creation_state["receipt_written"] = True
        self._run_acl(control_dir, set_acl=True, directory=True)
        self._run_acl(control_dir / ".ownership.json", set_acl=True, directory=False)
        for path in (control_dir / "bootstrap-db-password", output_dir / "reader-db-password"):
            value = secrets.token_urlsafe(48).encode("ascii")
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "wb") as stream:
                stream.write(value)
                stream.flush()
                os.fsync(stream.fileno())
            self.control_creation_state["credentials_created"] += 1
            self._run_acl(path, set_acl=True, directory=False)
        return control_dir / "bootstrap-db-password"

    def create_postgres(self, contract: dict, labels: dict, output_dir: Path, bootstrap_secret: Path) -> str:
        caps = contract["resource_caps"]
        source = ROOT / contract["input"]["path"]
        args = ["create", "--pull=never", "--name", "p02-r8-pg-" + labels["org.openai.codex.p02.export.token"],
                *self._label_args(labels), "--network=none", "--no-healthcheck", "--restart=no", "--log-driver=none",
                "--memory", str(caps["postgres_memory_bytes"]), "--memory-swap", str(caps["postgres_memory_bytes"]),
                "--cpus", str(caps["postgres_cpus"]), "--pids-limit", str(caps["postgres_pids"]), "--read-only",
                "--cap-drop=ALL", *[item for cap in POSTGRES_BOOTSTRAP_CAP_ADD for item in ("--cap-add", cap)],
                "--security-opt=no-new-privileges:true", "--tmpfs", "/var/lib/postgresql/data:rw,noexec,nosuid,nodev,size=10737418240",
                "--tmpfs", "/var/run/postgresql:rw,noexec,nosuid,nodev,size=67108864", "--tmpfs", "/tmp:rw,noexec,nosuid,nodev,size=536870912",
                "--shm-size", str(caps["shm_bytes"]), "--mount", f"type=bind,src={source},dst=/input/source.dump,readonly",
                "--mount", f"type=bind,src={PACKAGE / 'pg_hba.conf'},dst=/runner/pg_hba.conf,readonly",
                "--mount", f"type=bind,src={PACKAGE / 'create_reader.sql'},dst=/runner/create_reader.sql,readonly",
                "--mount", f"type=bind,src={PACKAGE / '10-create-reader.sh'},dst=/docker-entrypoint-initdb.d/10-create-reader.sh,readonly",
                "--mount", f"type=bind,src={bootstrap_secret},dst=/run/secrets/bootstrap-db-password,readonly",
                "--mount", f"type=bind,src={output_dir / 'reader-db-password'},dst=/run/secrets/reader-db-password,readonly",
                "--env", "POSTGRES_USER=p02_bootstrap", "--env", "POSTGRES_DB=p02_export",
                "--env", "POSTGRES_PASSWORD_FILE=/run/secrets/bootstrap-db-password",
                "--entrypoint", "docker-entrypoint.sh", POSTGRES_ID, "postgres", "-c", "listen_addresses=127.0.0.1,::1",
                "-c", "hba_file=/runner/pg_hba.conf", "-c", "password_encryption=scram-sha-256"]
        raw = self._run(args, 30, 256)
        if not ID_RE.fullmatch(raw):
            raise ControllerError("POSTGRES_CREATE_ID_INVALID")
        return raw

    def create_worker(self, contract: dict, labels: dict, pg_id: str, output_dir: Path, key_file: Path) -> str:
        caps = contract["resource_caps"]
        mounts = [
            (ROOT / "scripts/p02_r8_research_export_r6.py", "/runner/p02_r8_research_export_r6.py", True),
            (ROOT / "scripts/p02_r8_export_worker_r8.py", "/runner/p02_r8_export_worker_r8.py", True),
            (PACKAGE / "r8_schema_guard_select.sql", "/runner/r8_schema_guard_select.sql", True),
            (PACKAGE / "r8_candidate_projection_select.sql", "/runner/r8_candidate_projection_select.sql", True),
            (key_file, "/run/secrets/r8-hmac-key", True),
            (output_dir / "reader-db-password", "/run/secrets/reader-db-password", True),
            (output_dir, "/output", False),
        ]
        mount_args = [item for src, dst, ro in mounts for item in ("--mount", f"type=bind,src={src},dst={dst}" + (",readonly" if ro else ""))]
        args = ["create", "--pull=never", "--name", "p02-r8-worker-" + labels["org.openai.codex.p02.export.token"],
                *self._label_args(labels), "--network=container:" + pg_id, "--no-healthcheck", "--restart=no", "--log-driver=none",
                "--memory", str(caps["worker_memory_bytes"]), "--memory-swap", str(caps["worker_memory_bytes"]),
                "--cpus", str(caps["worker_cpus"]), "--pids-limit", str(caps["worker_pids"]), "--read-only",
                "--cap-drop=ALL", "--security-opt=no-new-privileges:true", "--user", "65534:65534",
                "--tmpfs", "/tmp:rw,noexec,nosuid,nodev,size=536870912",
                "--env", "P02_R8_CONTRACT_SHA256=" + sha256_file(CONTRACT_PATH),
                "--env", "P02_R8_INPUT_SHA256=" + contract["input"]["sha256"], *mount_args,
                "--entrypoint", "python", WORKER_ID, "-u", "/runner/p02_r8_export_worker_r8.py", "--run"]
        raw = self._run(args, 30, 256)
        if not ID_RE.fullmatch(raw):
            raise ControllerError("WORKER_CREATE_ID_INVALID")
        return raw

    def inspect_container(self, cid: str) -> dict:
        if not ID_RE.fullmatch(cid):
            raise ControllerError("INSPECT_CONTAINER_ID_INVALID")
        raw = self._run(["inspect", "--format", INSPECT_FORMAT, cid], 10, 8192)
        return parse_inspect_projection(raw)

    def verify_effective_tmpfs(self, cid: str, role: str, contract: dict) -> dict:
        if not ID_RE.fullmatch(cid):
            raise ControllerError("EFFECTIVE_TMPFS_CONTAINER_ID_INVALID")
        expected = _effective_tmpfs_contract(role, contract)
        try:
            socket_target = None
            if role == "postgres":
                socket_target = self._run(["exec", cid, "readlink", "-f", "/var/run/postgresql"], 5, 256).strip()
                if socket_target not in audit.SOCKET_PATH_ALIASES:
                    raise ControllerError("POSTGRES_SOCKET_ALIAS_UNVERIFIED")
            mountinfo = self._run(["exec", cid, "cat", "/proc/self/mountinfo"], 5, 65536)
            if role == "postgres":
                socket_target = _postgres_socket_mount_target(mountinfo, socket_target)
                expected.pop("/var/run/postgresql")
                expected[socket_target] = contract["resource_caps"]["socket_tmpfs_bytes"]
        except ControllerError:
            raise
        except Exception:
            raise ControllerError(f"EFFECTIVE_TMPFS_{role.upper()}_UNREADABLE") from None
        failures = validate_effective_tmpfs(mountinfo, expected)
        if failures:
            raise ControllerError(f"EFFECTIVE_TMPFS_{role.upper()}_MISMATCH")
        result = {"status": "PASS", "targets_verified": len(expected)}
        if role == "postgres":
            result["socket_target"] = socket_target
        return result

    def verify_runtime_paths(self, output_dir: Path, key_file: Path) -> None:
        reject_reparse_path(output_dir)
        reject_reparse_path(key_file)
        if not key_file.is_file() or key_file.stat().st_size != 32:
            raise ControllerError("KEY_FILE_INVALID")
        self._run_acl(key_file, set_acl=False, directory=False)

    def verify_container_source_mounts(self, pg_id: str, worker_id: str, labels: dict,
                                       contract: dict, expected_sources: dict[str, dict[str, Path]]) -> None:
        source_phase = _safe_phase(self.current_phase)
        if source_phase == "source_mounts_postgrants":
            self.current_phase = "postgres_inspect_postgrants"
        pg = self.inspect_container(pg_id)
        if source_phase == "source_mounts_postgrants":
            self.current_phase = "worker_inspect_postgrants"
        worker = self.inspect_container(worker_id)
        self.current_phase = source_phase
        for role, cid, view, image, mode in (("postgres", pg_id, pg, POSTGRES_ID, "none"),
                                             ("worker", worker_id, worker, WORKER_ID, f"container:{pg_id}")):
            status = (view.get("State") or {}).get("Status")
            if status not in {"created", "running", "exited"}:
                raise ControllerError("NAMESPACE_OR_SOURCE_MOUNT_REINSPECTION_FAILED")
            _check_r5_container_view(view, cid, role, image, labels, mode, contract,
                                     expected_sources[role], expected_status=status)

    def verify_loopback_namespace(self, pg_id: str, expected_worker_namespace: str | None) -> str:
        script = "set -eu; printf 'NS '; readlink /proc/self/ns/net; printf 'IF\\n'; ls -1 /sys/class/net; printf 'V4\\n'; cat /proc/net/route; printf 'V6\\n'; cat /proc/net/ipv6_route"
        raw = self._run(["exec", pg_id, "/bin/sh", "-c", script], 5, 8192)
        lines = raw.splitlines()
        try:
            namespace = lines[0].removeprefix("NS ").strip()
            if_marker = lines.index("IF")
            v4_marker = lines.index("V4")
            v6_marker = lines.index("V6")
            interfaces = lines[if_marker + 1:v4_marker]
            v4 = "\n".join(lines[v4_marker + 1:v6_marker])
            v6 = "\n".join(lines[v6_marker + 1:])
        except (ValueError, IndexError):
            raise ControllerError("LOOPBACK_NAMESPACE_PROBE_INVALID") from None
        if not re.fullmatch(r"net:\[[0-9]+\]", namespace):
            raise ControllerError("LOOPBACK_NAMESPACE_ID_INVALID")
        validate_loopback_routes(v4, v6, interfaces)
        if expected_worker_namespace and namespace != expected_worker_namespace:
            raise ControllerError("SHARED_NETWORK_NAMESPACE_IDENTITY_MISMATCH")
        return namespace

    def verify_namespace_for_cleanup(self, pg_id: str, worker_id: str | None, expected_namespace: str | None) -> None:
        pg_view = self.inspect_container(pg_id)
        worker_view = self.inspect_container(worker_id) if worker_id is not None else None
        pg_host = pg_view.get("HostConfig") or {}
        pg_ports = (pg_view.get("NetworkSettings") or {}).get("Ports") or {}
        if (pg_view.get("Id") != pg_id or pg_host.get("NetworkMode") != "none"
                or pg_host.get("PortBindings") not in (None, {})
                or any(value not in (None, []) for value in pg_ports.values())):
            raise ControllerError("CLEANUP_NAMESPACE_MODE_MISMATCH")
        if worker_view is not None:
            worker_host = worker_view.get("HostConfig") or {}
            worker_ports = (worker_view.get("NetworkSettings") or {}).get("Ports") or {}
            if (worker_view.get("Id") != worker_id or worker_host.get("NetworkMode") != f"container:{pg_id}"
                    or worker_host.get("PortBindings") not in (None, {})
                    or any(value not in (None, []) for value in worker_ports.values())):
                raise ControllerError("CLEANUP_NAMESPACE_MODE_MISMATCH")
        if (pg_view.get("State") or {}).get("Status") == "running":
            if not expected_namespace:
                raise ControllerError("CLEANUP_NAMESPACE_CANARY_MISSING")
            self.verify_loopback_namespace(pg_id, expected_namespace)
        elif expected_namespace is not None:
            raise ControllerError("CLEANUP_NAMESPACE_STOPPED_UNEXPECTEDLY")

    def verify_worker_file_access(self, worker_id: str, output_dir: Path, key_file: Path) -> None:
        command = ("test -r /run/secrets/r8-hmac-key && test \"$(wc -c < /run/secrets/r8-hmac-key)\" -eq 32 && "
                   "test -r /run/secrets/reader-db-password && test -w /output && "
                   "printf worker >/output/.worker-acl-canary && rm /output/.worker-acl-canary && echo OK")
        if self._run(["exec", worker_id, "/bin/sh", "-c", command], 10, 32) != "OK":
            raise ControllerError("WORKER_UID_BIND_ACCESS_FAILED")

    def verify_pinned_input(self, contract: dict) -> None:
        source = ROOT / contract["input"]["path"]
        toc = ROOT / contract["input"]["toc_path"]
        metadata = ROOT / contract["input"]["metadata_path"]
        sidecar = ROOT / contract["input"]["sha_sidecar_path"]
        profile = ROOT / contract["input"]["profile_path"]
        for path in (source, toc, metadata, sidecar, profile):
            reject_reparse_path(path)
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

    def start_postgres(self, cid: str) -> None:
        self._run(["start", cid], 10, 256)

    def wait_postgres(self, cid: str, seconds: int) -> None:
        if type(seconds) is not int:
            raise ControllerError("POSTGRES_READINESS_TIMEOUT_INVALID")
        attempts = seconds
        if attempts < 1 or attempts > 120:
            raise ControllerError("POSTGRES_READINESS_TIMEOUT_INVALID")
        script = ("i=0; until pg_isready -q -h 127.0.0.1 -p 5432 "
                  "-U p02_bootstrap -d p02_export; do "
                  f"i=$((i+1)); [ $i -lt {attempts} ] || exit 1; sleep 1; done")
        self._run(["exec", cid, "/bin/sh", "-c", script], attempts, 256)

    def restore_once(self, cid: str, _source_path: str, seconds: int) -> None:
        self._run(["exec", "--env", "PGOPTIONS=-c default_transaction_read_only=off", cid,
                   "pg_restore", "--username=p02_bootstrap", "--no-owner", "--no-privileges", "--exit-on-error",
                   "--single-transaction", "-d", "p02_export", "/input/source.dump"], seconds, 1024)

    def apply_reader_grants(self, cid: str) -> None:
        sql = ("REVOKE ALL ON ALL TABLES IN SCHEMA public FROM PUBLIC; "
               "GRANT SELECT ON TABLE public.property_listing, public.property_sale_listing, "
               "public.property_rental_listing, public.property_object_listing_link TO p02_reader; "
               "REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM PUBLIC, p02_reader")
        self._run(["exec", cid, "psql", "--username=p02_bootstrap", "--dbname=p02_export", "--set=ON_ERROR_STOP=1", "-c", sql], 30, 256)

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

    def read_worker_failure(self, output_dir: Path) -> dict:
        path = output_dir / "worker-failure.json"
        try:
            reject_reparse_path(path)
            if not path.exists():
                return {"status": "MISSING"}
            if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_WORKER_FAILURE_SIDECAR_BYTES:
                return {"status": "INVALID"}
            raw = path.read_bytes()
            if len(raw) > MAX_WORKER_FAILURE_SIDECAR_BYTES:
                return {"status": "INVALID"}
            value = json.loads(raw)
            if not _worker_failure_record_valid(value):
                return {"status": "INVALID"}
            canonical = json.dumps(value, sort_keys=True, separators=(",", ":")).encode("ascii")
            if canonical != raw:
                return {"status": "INVALID"}
            return {"status": "CAPTURED", **value}
        except Exception:
            return {"status": "INVALID"}

    def persist_worker_failure(self, token: str, diagnostic: dict) -> None:
        if not TOKEN_RE.fullmatch(token):
            raise ControllerError("WORKER_DIAGNOSTIC_TOKEN_INVALID")
        status = diagnostic.get("status")
        if status not in {"CAPTURED", "MISSING", "INVALID"}:
            raise ControllerError("WORKER_DIAGNOSTIC_RECORD_INVALID")
        if status == "CAPTURED":
            record = {key: value for key, value in diagnostic.items() if key != "status"}
            if not _worker_failure_record_valid(record):
                raise ControllerError("WORKER_DIAGNOSTIC_RECORD_INVALID")
        elif set(diagnostic) != {"status"}:
            raise ControllerError("WORKER_DIAGNOSTIC_RECORD_INVALID")
        payload = json.dumps({"record_version": 1, **diagnostic}, sort_keys=True, separators=(",", ":")).encode("ascii")
        if len(payload) > MAX_WORKER_FAILURE_EVIDENCE_BYTES:
            raise ControllerError("WORKER_DIAGNOSTIC_SIZE_LIMIT")
        state = R23_EVIDENCE / "run-state-r23"
        state.mkdir(parents=True, exist_ok=True)
        path = state / f"{token}-worker-diagnostic.json"
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())

    def prepare_protected_output(self, output_dir: Path, key_file: Path, token: str, contract_hash: str) -> None:
        self.output_creation_state = {"directory_created": False,
                                      "receipt_written": False, "directory_acl_verified": False,
                                      "receipt_acl_verified": False, "key_acl_verified": False,
                                      "owner_receipt_verified": False}
        if os.name != "nt":
            raise ControllerError("WINDOWS_ACL_VERIFIER_REQUIRED")
        reject_reparse_path(output_dir)
        reject_reparse_path(key_file)
        expected_root = Path(getattr(self, "output_root", runtime_output_root()))
        target = Path(os.path.abspath(output_dir))
        if (target.parent != Path(os.path.abspath(expected_root)) or target.name != token
                or target.exists() or target.is_symlink()):
            raise ControllerError("OUTPUT_PATH_NOT_EXCLUSIVE")
        expected_root.mkdir(parents=True, exist_ok=True)
        reject_reparse_path(expected_root)
        try:
            expected_root.resolve(strict=True)
        except OSError:
            raise ControllerError("OUTPUT_PARENT_UNAVAILABLE") from None
        os.mkdir(target)
        self.output_creation_state["directory_created"] = True
        receipt = json.dumps({"token": token, "contract_sha256": contract_hash, "version": 1},
                             sort_keys=True, separators=(",", ":")).encode()
        fd = os.open(target / ".ownership.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(receipt)
            stream.flush()
            os.fsync(stream.fileno())
        self.output_creation_state["receipt_written"] = True
        self._run_acl(target, set_acl=True, directory=True)
        self.output_creation_state["directory_acl_verified"] = True
        self._run_acl(target / ".ownership.json", set_acl=True, directory=False)
        self.output_creation_state["receipt_acl_verified"] = True
        self._run_acl(key_file, set_acl=False, directory=False)
        self.output_creation_state["key_acl_verified"] = True
        require_owner_receipt(target, token, contract_hash)
        self.output_creation_state["owner_receipt_verified"] = True

    def _run_acl(self, path: Path, *, set_acl: bool, directory: bool | None = None) -> None:
        reject_reparse_path(path)
        if directory is None:
            directory = path.is_dir()
        encoded = __import__("base64").b64encode(str(Path(os.path.abspath(path))).encode("utf-16le")).decode("ascii")
        inherit = "$true" if directory else "$false"
        script = f"""
$ErrorActionPreference = 'Stop'
$p = [Text.Encoding]::Unicode.GetString([Convert]::FromBase64String('{encoded}'))
$currentSid = [Security.Principal.WindowsIdentity]::GetCurrent().User
$systemSid = [Security.Principal.SecurityIdentifier]::new('S-1-5-18')
function Get-AclSummary($acl) {{
  $rows = @($acl.GetAccessRules($true, $true, [Security.Principal.SecurityIdentifier]) | ForEach-Object {{
    [pscustomobject]@{{sid=$_.IdentityReference.Value; type=$_.AccessControlType.ToString(); inherited=$_.IsInherited; rights=[int]$_.FileSystemRights; inheritance=[int]$_.InheritanceFlags; propagation=[int]$_.PropagationFlags}}
  }})
  return [pscustomobject]@{{owner_sid=$acl.GetOwner([Security.Principal.SecurityIdentifier]).Value; current_user_sid=$currentSid.Value; dacl_protected=$acl.AreAccessRulesProtected; rules=$rows}}
}}
function Assert-ExactAcl($acl) {{
  $report = Get-AclSummary $acl
  $rows = @($report.rules)
  $sids = @($rows | ForEach-Object {{$_.sid}} | Sort-Object)
  $expectedSids = @($currentSid.Value, $systemSid.Value) | Sort-Object
  if ($report.owner_sid -ne $currentSid.Value -or -not $report.dacl_protected -or $rows.Count -ne 2 -or
      (($sids -join ',') -ne ($expectedSids -join ','))) {{ throw 'ACL_ALLOWLIST_MISMATCH' }}
  foreach ($row in $rows) {{
    if ($row.type -ne 'Allow' -or $row.inherited -or $row.rights -ne 2032127 -or
        $row.inheritance -ne ({'3' if directory else '0'}) -or $row.propagation -ne 0) {{ throw 'ACL_RULE_MISMATCH' }}
  }}
  return $report
}}
$acl = Get-Acl -LiteralPath $p -ErrorAction Stop
"""
        if set_acl:
            script += f"""
$acl.SetAccessRuleProtection($true, $false)
foreach ($rule in @($acl.Access)) {{ $acl.RemoveAccessRuleSpecific($rule) | Out-Null }}
$inheritance = [Security.AccessControl.InheritanceFlags]::None
if ({inherit}) {{ $inheritance = [Security.AccessControl.InheritanceFlags]'ContainerInherit, ObjectInherit' }}
$propagation = [Security.AccessControl.PropagationFlags]::None
$allow = [Security.AccessControl.AccessControlType]::Allow
$acl.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new($currentSid, 'FullControl', $inheritance, $propagation, $allow))
$acl.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new($systemSid, 'FullControl', $inheritance, $propagation, $allow))
$null = Assert-ExactAcl $acl
Set-Acl -LiteralPath $p -AclObject $acl -ErrorAction Stop
$acl = Get-Acl -LiteralPath $p -ErrorAction Stop
"""
        script += """$report = Assert-ExactAcl $acl
$report | ConvertTo-Json -Compress -Depth 4
"""
        child_env = os.environ.copy()
        system_root = child_env.get("SystemRoot", r"C:\Windows")
        program_files = child_env.get("ProgramFiles", r"C:\Program Files")
        module_paths = [str(Path(system_root) / "System32/WindowsPowerShell/v1.0/Modules"),
                        str(Path(program_files) / "WindowsPowerShell/Modules")]
        child_env["PSModulePath"] = os.pathsep.join(module_paths)
        try:
            result = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
                                    stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                    timeout=10, check=False, env=child_env)
        except Exception:
            raise ControllerError("ACL_PREFLIGHT_FAILED") from None
        if result.returncode != 0:
            raise ControllerError("ACL_VERIFICATION_FAILED")
        try:
            validate_acl_report(json.loads(result.stdout.decode("utf-8")), directory=bool(directory))
        except (UnicodeError, json.JSONDecodeError):
            raise ControllerError("ACL_VERIFICATION_REPORT_INVALID") from None

    def verify_final_output_acl(self, output_dir: Path, key_file: Path) -> None:
        self._run_acl(output_dir, set_acl=False, directory=True)
        self._run_acl(key_file, set_acl=False, directory=False)
        for name in (".ownership.json", "research-export.json", "manifest.json"):
            path = output_dir / name
            reject_reparse_path(path)
            if not path.is_file() or path.is_symlink():
                raise ControllerError("FINAL_OUTPUT_FILE_INVALID")
            self._run_acl(path, set_acl=True, directory=False)

    def cleanup_output(self, output_dir: Path, token: str, contract_hash: str, *, remove_export: bool) -> None:
        reject_reparse_path(output_dir)
        require_owner_receipt(output_dir, token, contract_hash)
        allowed = {".ownership.json", "research-export.json", "manifest.json", "canary.json", "worker-failure.json",
                   "authorize-export.json", "bootstrap-db-password", "reader-db-password"}
        contents = list(output_dir.iterdir())
        if any(path.name not in allowed or not path.is_file() or path.is_symlink() for path in contents):
            raise ControllerError("OWNED_OUTPUT_CONTAINS_UNEXPECTED_FILES")
        removals = allowed - {".ownership.json"}
        if not remove_export:
            removals -= {"research-export.json", "manifest.json"}
        for name in sorted(removals):
            path = output_dir / name
            if path.exists():
                path.unlink()
        if remove_export:
            (output_dir / ".ownership.json").unlink()
            output_dir.rmdir()

    def cleanup_control(self, output_dir: Path, token: str, contract_hash: str) -> None:
        control_dir = output_dir.parent / f".control-{token}"
        reject_reparse_path(control_dir)
        require_owner_receipt(control_dir, token, contract_hash)
        entries = list(control_dir.iterdir())
        if any(p.name not in {".ownership.json", "bootstrap-db-password"} or not p.is_file() or p.is_symlink()
               for p in entries):
            raise ControllerError("CONTROL_DIRECTORY_UNEXPECTED_CONTENT")
        for name in ("bootstrap-db-password", ".ownership.json"):
            path = control_dir / name
            if path.exists():
                path.unlink()
        control_dir.rmdir()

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
        from scripts.p02_r8_research_export_r6 import validate_research_export
        from scripts.p02_r8_research_export_r6 import canonical_json
        document = json.loads(export_path.read_text(encoding="utf-8"))
        validate_research_export(document)
        if canonical_json(document) != export_path.read_bytes():
            raise ControllerError("OUTPUT_CANONICAL_FORM_MISMATCH")
        return manifest

    def verify_owned_container(self, cid: str, role: str, labels: dict, expected_network_mode: str | None) -> None:
        if not ID_RE.fullmatch(cid):
            raise ControllerError("OWNED_CONTAINER_ID_INVALID")
        view = self.inspect_container(cid)
        host = view.get("HostConfig") or {}
        if (view.get("Id") != cid or view.get("Image") != (POSTGRES_ID if role == "postgres" else WORKER_ID)
                or not _labels_match(role, (view.get("Config") or {}).get("Labels"), labels)
                or not _capability_contract_matches(view, role)
                or host.get("NetworkMode") != expected_network_mode
                or host.get("PortBindings") not in (None, {})):
            raise ControllerError("OWNED_CONTAINER_IDENTITY_MISMATCH")

    def remove_neverstarted_container(self, cid: str) -> str:
        if not ID_RE.fullmatch(cid):
            raise ControllerError("OWNED_CONTAINER_ID_INVALID")
        self._run(["rm", cid], 30, 256)
        remaining = self._run(["ps", "--all", "--no-trunc", "--quiet", "--filter", f"id={cid}"], 10, 256)
        if remaining:
            raise ControllerError("NEVERSTARTED_CONTAINER_ABSENCE_UNVERIFIED")
        return "REMOVED"

    def remove_container(self, cid: str) -> str:
        self._run(["rm", "--force", cid], 30, 256)
        return "REMOVED"

    def persist_receipt(self, token: str, receipt: dict) -> None:
        state = R23_EVIDENCE / "run-state-r23"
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


def _set_failure_fields(receipt: dict, phase_error: str | None, cleanup_failures: list[str]) -> None:
    if phase_error:
        receipt["runtime_error"] = phase_error
    if cleanup_failures:
        receipt["cleanup_error"] = "CLEANUP_OR_RECEIPT_FAILED"
    else:
        receipt["cleanup_error"] = None
    if phase_error or cleanup_failures:
        receipt["status"] = "FAILED"
        receipt["failure_code"] = phase_error or receipt.get("cleanup_error")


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
        contract_hash = sha256_file(CONTRACT_PATH)
        grant = json.loads(args.grant.read_text(encoding="utf-8"))
        pins = runtime_artifact_pins(contract)
        token = _check_grant(grant, contract_hash, contract, pins)
        state = R23_EVIDENCE / "run-state-r23"
        state.mkdir(parents=True, exist_ok=True)
        marker = state / f"{token}-grant-consumed.json"
        marker_fd = os.open(marker, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(marker_fd, "w", encoding="utf-8") as stream:
            stream.write(json.dumps({"contract_sha256": contract_hash, "grant_sha256": sha256_file(args.grant),
                                     "consumed_utc": datetime.now(timezone.utc).isoformat()}, sort_keys=True))
            stream.flush()
            os.fsync(stream.fileno())
        deadline = time.monotonic() + contract["resource_caps"]["maximum_run_seconds"]
        output_dir = runtime_output_path(token)
        result = orchestrate(DockerRuntime(deadline), contract=contract, token=token, contract_hash=contract_hash,
                             output_dir=output_dir, key_file=Path(os.path.abspath(args.key_file)), approved_policy=True)
        print(json.dumps(result, sort_keys=True))
        return 0 if result["status"] == "EXPORT_STAGED_LOCAL_ONLY" else 2
    except (ControllerError, OSError, ValueError, json.JSONDecodeError) as exc:
        code = str(exc) if re.fullmatch(r"[A-Z0-9_]+", str(exc)) else "PREFLIGHT_OR_RUNTIME_FAILED"
        print(json.dumps({"status": "REFUSED_OR_FAILED", "code": code,
                          "docker_started": False if "DockerRuntime" not in locals() else "MAY_HAVE_STARTED"}, sort_keys=True), file=sys.stderr)
        return 2 if code.startswith("CONTRACT") else 3


if __name__ == "__main__":
    raise SystemExit(main())

