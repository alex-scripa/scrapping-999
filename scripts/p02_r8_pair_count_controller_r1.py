"""Offline verifier and admission-gate CLI for the R24 count-only package.

This controller intentionally has no Docker, database, backup, key, or network
execution path. Runtime admission requires a separately reviewed controller.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "docs/evidence/p02/r8-export/runtime-package/r24-candidate-pair-count"
CONTRACT = PACKAGE / "count-contract-r1.json"
DEPENDENCY_MAP = PACKAGE / "runtime-dependency-map-r1.json"
SOURCE_PINS = PACKAGE / "source-pins-r24.json"
INPUT_SHA256 = "77056b0a4e148ef9ba78ad3131ecfa7c9907924d9f9af56b7632abafb0c029dc"
R23_PACKAGE = ROOT / "docs/evidence/p02/r8-export/runtime-package/r23-versioned-pair-bound"
SEGMENT_COUNTS = {
    "apartment_sale": 42541, "apartment_rent_daily": 3203, "apartment_rent_monthly": 16463,
    "house_sale": 11009, "house_rent_daily": 230, "house_rent_monthly": 1252,
}
COUNT_RUNTIME_CONTRACT = {
    "worker_entrypoint": ["python", "-u", "/runner/p02_r8_pair_count_worker_r1.py", "--run"],
    "worker_shm_bytes": 67_108_864,
    "reader_secret_mount": {"destination": "/run/secrets/reader-db-password", "mode": "ro"},
    "authorization_gate_mount": {"destination": "/run/control", "mode": "ro",
                                  "file": "/run/control/authorize-count.json",
                                  "publication": "exclusive atomic write after restore, reader grant, canary and identity checks"},
    "worker_result": {"name": "candidate-pair-count.json", "mode": "staged-only", "maximum_bytes": 4096,
                      "publication": "Hash worker COUNT_RESULT_STAGED bytes as staging_result_sha256 before cleanup. After exact container/control/output/staging cleanup, serialize the final COUNT_COMPLETE record and compute final_receipt_sha256 over those distinct bytes, fsync payload, then atomically create the final name; final-name creation is the commit point. No post-commit reporting or readback failure can reverse commit; directory durability is best-effort."},
    "signed_admission": {"algorithm": "Ed25519", "payload": "closed canonical JSON binds P02_R24_COUNT_ONLY scope, contract SHA-256, exact artifact pin map, independent review SHA-256 and APPROVE verdict, run token, issue time and expiry", "replay_consume": "atomic external consume_once(token, expiry, payload SHA-256) before runtime adapter construction", "production_provisioned": False, "trust_anchor": "externally provisioned machine-protected Ed25519 public key, not workspace configuration", "replay_boundary": "externally protected service/ledger identity and atomic token consumption, not a workspace-writable directory"},
    "host_prerequisites": ["fixed absolute Docker and PowerShell executables with protected ACL boundary checked by numeric effective Allow mutation rights on binaries and all parent paths", "fixed Docker Desktop Linux named pipe; ambient Docker context variables discarded", "engine MemTotal at least resource_caps.engine_minimum_bytes", "backup held open read-only without write/delete sharing through restore; hash inside restore container immediately before pg_restore and rehash locked host bytes after restore", "reviewed cryptography package with Ed25519 support for signed admission verification"],
}
PINNED_FILES = (
    "scripts/p02_r8_candidate_pair_counter_r1.py",
    "scripts/p02_r8_pair_count_worker_r1.py",
    "scripts/p02_r8_pair_count_controller_r1.py",
    "scripts/p02_r8_pair_count_runtime_controller_r1.py",
    "scripts/p02_r8_research_export_r6.py",
    "scripts/p02_r8_research_export_controller_r23.py",
    "scripts/p02_r8_export_worker_r8.py",
    "scripts/p02_legacy_audit.py",
    "scripts/tests/test_p02_r8_candidate_pair_counter_r1.py",
    "scripts/tests/test_p02_r8_pair_count_worker_r1.py",
    "scripts/tests/test_p02_r8_pair_count_controller_r1.py",
    "scripts/tests/test_p02_r8_pair_count_runtime_controller_r1.py",
    "scripts/tests/test_fixture_restore_to_count_r24.py",
    "scripts/tests/test_fixture_postgres_docker_adapter_r24.py",
    "docs/evidence/p02/r8-export/runtime-package/r24-candidate-pair-count/count-contract-r1.json",
    "docs/evidence/p02/r8-export/runtime-package/r24-candidate-pair-count/r8_schema_guard_select.sql",
    "docs/evidence/p02/r8-export/runtime-package/r24-candidate-pair-count/r8_candidate_projection_select.sql",
    "docs/evidence/p02/r8-export/runtime-package/r24-candidate-pair-count/pg_hba.conf",
    "docs/evidence/p02/r8-export/runtime-package/r24-candidate-pair-count/create_reader.sql",
    "docs/evidence/p02/r8-export/runtime-package/r24-candidate-pair-count/10-create-reader.sh",
    "docs/evidence/p02/r8-export/runtime-package/r24-candidate-pair-count/owner-policy-decisions.md",
    "docs/evidence/p02/r8-export/runtime-package/r24-candidate-pair-count/scope-guard-r24.md",
    "docs/evidence/p02/r8-export/runtime-package/r24-candidate-pair-count/handoff-r24.md",
    "docs/evidence/p02/r8-export/runtime-package/r24-candidate-pair-count/reviewer-corrections-r24.md",
    "docs/evidence/p02/r8-export/runtime-package/r24-candidate-pair-count/disposable-fixture-proof-plan-r24.md",
    "docs/evidence/p02/r8-export/runtime-package/r24-candidate-pair-count/fixture-only-r24/fixture-spec.json",
    "docs/evidence/p02/r8-export/runtime-package/r24-candidate-pair-count/fixture-only-r24/fixture-pins.json",
    "docs/evidence/p02/r8-export/runtime-package/r24-candidate-pair-count/fixture-only-r24/inventory-template.json",
    "docs/evidence/p02/r8-export/runtime-package/r24-candidate-pair-count/fixture-only-r24/expected-aggregate.json",
    "docs/evidence/p02/r8-export/runtime-package/r24-candidate-pair-count/fixture-only-r24/synthetic-source.sql",
    "docs/evidence/p02/r8-export/runtime-package/r24-candidate-pair-count/fixture-only-r24/fixture_restore_to_count_r24.py",
    "docs/evidence/p02/r8-export/runtime-package/r24-candidate-pair-count/fixture-only-r24/postgres-fixture.sql",
    "docs/evidence/p02/r8-export/runtime-package/r24-candidate-pair-count/fixture-only-r24/fixture_worker_r24.py",
    "docs/evidence/p02/r8-export/runtime-package/r24-candidate-pair-count/fixture-only-r24/fixture_postgres_docker_adapter_r24.py",
    "docs/evidence/p02/r8-export/runtime-package/r24-candidate-pair-count/pre-runtime-offline-snapshot/snapshot-manifest.json",
    "docs/evidence/p02/r8-export/runtime-package/r23-versioned-pair-bound/topology-contract.json",
    "docs/evidence/p02/r8-export/runtime-package/r23-versioned-pair-bound/r8_schema_guard_select.sql",
    "docs/evidence/p02/r8-export/runtime-package/r23-versioned-pair-bound/r8_candidate_projection_select.sql",
    "docs/decisions/2026-11-04-p02-execution.md",
    "docs/evidence/p02/r8-export/tooling-probe/runtime-result-r4.md",
    "docs/evidence/p02/r8-export/tooling-probe/run-state/8ab4f69032cafe35e3367f21-receipt.json",
    "docs/evidence/p02/r8-export/tooling-probe/execution-grant-r4.json",
    "docs/governance-reviews/p02-r8-tooling-probe-review-r4.md",
    "docs/governance-reviews/p02-r8-runtime-topology-review-r4-interim.md",
    "docs/evidence/p02/r8-export/runtime-package/r5-topology/owner-policy-decisions.md",
    "runtime/backups/scrapping999-p02-20261104T100405Z-fb37d0e4.dump.metadata.json",
    "runtime/backups/scrapping999-p02-20261104T100405Z-fb37d0e4.dump.toc.txt",
    "runtime/backups/scrapping999-p02-20261104T100405Z-fb37d0e4.dump.sha256",
    "docs/evidence/p02/legacy-audit/runs/f549842b1c58fadda07bde4b/profile.json",
)


class AdmissionError(RuntimeError):
    pass


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _load_contract() -> dict:
    try:
        contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
    except Exception:
        raise AdmissionError("COUNT_CONTRACT_INVALID") from None
    if (contract.get("status") != "OFFLINE_R24_COUNT_PACKAGE_PREPARED_NOT_APPROVED"
            or contract.get("authorization", {}).get("runtime_authorized") is not False
            or contract.get("input", {}).get("sha256") != INPUT_SHA256
            or contract.get("input", {}).get("expected_total_rows") != 74698
            or contract.get("input", {}).get("expected_segment_rows") != SEGMENT_COUNTS
            or contract.get("resource_caps", {}).get("maximum_candidate_pairs") != 2000000
            or contract.get("count_budgets", {}).get("maximum_source_rows") != 74698
            or contract.get("output_and_key", {}).get("key_policy") !=
            "NOT_USED: count-only worker does not require or mount an HMAC key."
            or contract.get("count_runtime") != COUNT_RUNTIME_CONTRACT):
        raise AdmissionError("COUNT_CONTRACT_MISMATCH")
    try:
        inherited = json.loads((R23_PACKAGE / "topology-contract.json").read_text(encoding="utf-8"))
    except Exception:
        raise AdmissionError("R23_CONTRACT_UNAVAILABLE") from None
    if (contract.get("resource_caps") != inherited.get("resource_caps")
            or contract.get("input") != inherited.get("input")
            or contract.get("images") != inherited.get("images")
            or contract.get("topology", {}).get("network") != inherited.get("topology", {}).get("network")
            or contract.get("topology", {}).get("postgres") != inherited.get("topology", {}).get("postgres")
            or contract.get("cleanup") != inherited.get("cleanup")):
        raise AdmissionError("R23_INHERITED_INVARIANT_MISMATCH")
    return contract


def _expected_mounts(contract: dict) -> list[dict]:
    control_source = "runtime-owned-control-directory"
    return [
        {"container": "postgres", "source": contract["input"]["path"], "destination": "/input/source.dump", "mode": "ro", "kind": "pinned-backup"},
        {"container": "postgres", "source": "runtime-package/pg_hba.conf", "destination": "/runner/pg_hba.conf", "mode": "ro", "kind": "pinned-file"},
        {"container": "postgres", "source": "runtime-package/create_reader.sql", "destination": "/runner/create_reader.sql", "mode": "ro", "kind": "pinned-file"},
        {"container": "postgres", "source": "runtime-package/10-create-reader.sh", "destination": "/docker-entrypoint-initdb.d/10-create-reader.sh", "mode": "ro", "kind": "pinned-file"},
        {"container": "postgres", "source": "runtime-generated:bootstrap-db-password", "destination": "/run/secrets/bootstrap-db-password", "mode": "ro", "kind": "secret"},
        {"container": "postgres", "source": "runtime-generated:reader-db-password", "destination": "/run/secrets/reader-db-password", "mode": "ro", "kind": "secret"},
        {"container": "worker", "source": "scripts/p02_r8_research_export_r6.py", "destination": "/runner/p02_r8_research_export_r6.py", "mode": "ro", "kind": "pinned-file"},
        {"container": "worker", "source": "scripts/p02_r8_candidate_pair_counter_r1.py", "destination": "/runner/p02_r8_candidate_pair_counter_r1.py", "mode": "ro", "kind": "pinned-file"},
        {"container": "worker", "source": "scripts/p02_r8_pair_count_worker_r1.py", "destination": "/runner/p02_r8_pair_count_worker_r1.py", "mode": "ro", "kind": "pinned-file"},
        {"container": "worker", "source": "scripts/p02_r8_export_worker_r8.py", "destination": "/runner/p02_r8_export_worker_r8.py", "mode": "ro", "kind": "pinned-runtime-support"},
        {"container": "worker", "source": "runtime-package/r8_schema_guard_select.sql", "destination": "/runner/r8_schema_guard_select.sql", "mode": "ro", "kind": "pinned-file"},
        {"container": "worker", "source": "runtime-package/r8_candidate_projection_select.sql", "destination": "/runner/r8_candidate_projection_select.sql", "mode": "ro", "kind": "pinned-file"},
        {"container": "worker", "source": "runtime-generated:reader-db-password", "destination": "/run/secrets/reader-db-password", "mode": "ro", "kind": "secret"},
        {"container": "worker", "source": control_source, "destination": "/run/control", "mode": "ro", "kind": "controller-only-gate"},
        {"container": "worker", "source": "runtime-owned-output-directory", "destination": "/output", "mode": "rw", "kind": "owned-output"},
    ]


def offline_preflight() -> dict:
    contract = _load_contract()
    missing = [path for path in PINNED_FILES if not (ROOT / path).is_file()]
    if missing:
        return {"status": "PACKAGE_INCOMPLETE", "missing_files": missing,
                "docker_called": False, "database_access": False, "real_rows": False}
    evidence_sets = [
        (contract.get("measured_evidence", {}),
         (("review_path", "review_sha256"), ("result_path", "result_sha256"),
          ("receipt_path", "receipt_sha256"), ("spent_grant_path", "spent_grant_sha256"),
          ("scope_path", "scope_sha256"))),
        (contract.get("correction_input_evidence", {}),
         (("interim_review_path", "interim_review_sha256"),)),
        (contract.get("authorization", {}),
         (("owner_execution_scope_path", "owner_execution_scope_sha256"),)),
    ]
    for records, keys in evidence_sets:
        for path_key, hash_key in keys:
            path = ROOT / records.get(path_key, "")
            if not path.is_file() or sha256_file(path) != records.get(hash_key):
                raise AdmissionError("INHERITED_EVIDENCE_PIN_MISMATCH")
    pins = {path: sha256_file(ROOT / path) for path in PINNED_FILES}
    try:
        dependency_map = json.loads(DEPENDENCY_MAP.read_text(encoding="utf-8"))
        source_pins = json.loads(SOURCE_PINS.read_text(encoding="utf-8"))
    except Exception:
        raise AdmissionError("PACKAGE_PIN_FILES_INVALID") from None
    if (dependency_map.get("source_artifact_sha256") != pins
            or dependency_map.get("contract_sha256") != sha256_file(CONTRACT)
            or dependency_map.get("container_images") != {
                name: item["id"] for name, item in contract["images"].items() if "id" in item}
            or dependency_map.get("mounts") != _expected_mounts(contract)
            or dependency_map.get("resource_caps") != contract["resource_caps"]
            or dependency_map.get("count_budgets") != contract["count_budgets"]
            or dependency_map.get("input") != {key: contract["input"][key] for key in
                ("path", "bytes", "sha256", "toc_path", "toc_sha256", "metadata_path",
                 "metadata_sha256", "sha_sidecar_path", "sha_sidecar_sha256", "profile_path", "profile_sha256")}
            or dependency_map.get("network_topology") != contract["topology"]["network"]
            or dependency_map.get("output_and_key") != contract["output_and_key"]
            or dependency_map.get("runtime_environment") != {
                "postgres_server": contract["images"]["postgres"]["server_version"],
                "python": contract["images"]["worker"]["python"],
                "psycopg": contract["images"]["worker"]["psycopg"]}
            or dependency_map.get("gates") != {
                "fresh_independent_review_required": True,
                "fresh_exact_one_use_coordinator_grant_required": True,
                "cleanup_reserve_seconds": contract["resource_caps"]["cleanup_reserve_seconds"]}
            or dependency_map.get("count_runtime") != contract["count_runtime"]
            or dependency_map.get("output_schema") != {
                "failure": "worker-failure.json; closed diagnostic code schema <=512 bytes; exact_total_available=false",
                "worker_staging": "candidate-pair-count.json; closed aggregate schema <=4096 bytes; status COUNT_RESULT_STAGED; exclusive O_EXCL write only after complete exact scan",
                "digest_order": "staging_result_sha256 hashes COUNT_RESULT_STAGED bytes before cleanup; final_receipt_sha256 hashes serialized COUNT_COMPLETE record after exact cleanup and before file fsync/atomic final-name commit; digests cover distinct byte sequences",
                "success": "one atomic COUNT_COMPLETE run-state receipt containing validated staged aggregate; final-name creation after file fsync is the commit point; directory durability is best-effort and cannot produce a post-commit failure report",
                "failure_publication": "no success-shaped aggregate before the atomic final-name commit; after the commit point no post-commit operation may turn the published receipt into failure; directory durability check is best-effort"}
            or dependency_map.get("worker_permissions") != {
                "reader_secret": "read-only file bind separate from writable output",
                "controller_gate": "read-only /run/control bind; controller atomically publishes authorize-count.json only after canaries",
                "output": "worker writes only bounded COUNT_RESULT_STAGED aggregate and closed failure/canary records; controller removes staging before final receipt"}
            or dependency_map.get("runtime_authorized") is not False
            or dependency_map.get("status") != "VERSIONED_OFFLINE_PACKAGE_NOT_ADMITTED"
            or source_pins.get("source_artifact_sha256") != pins
            or source_pins.get("dependency_map_sha256") != sha256_file(DEPENDENCY_MAP)):
        raise AdmissionError("PACKAGE_PIN_MISMATCH")
    return {
        "status": "READY_FOR_INDEPENDENT_REVIEW",
        "docker_called": False, "database_access": False, "real_rows": False,
        "runtime_authorized": False, "training": False, "working_database_access": False,
        "hmac_key_required": False, "row_level_output": False, "reason_evaluation": False,
        "count_only": True, "full_snapshot_rows": contract["input"]["expected_total_rows"],
        "runtime_artifact_count": len(pins),
        "runtime_dependency_map_sha256": sha256_file(DEPENDENCY_MAP),
        "contract_sha256": sha256_file(CONTRACT),
        "runtime_controller_present": True,
    }


def runtime_artifact_pins(contract: dict | None = None) -> dict[str, str]:
    """Return exactly the source pins frozen by the R24 dependency map and its own hash."""
    if offline_preflight().get("status") != "READY_FOR_INDEPENDENT_REVIEW":
        raise AdmissionError("R24_OFFLINE_PREFLIGHT_FAILED")
    try:
        source_pins = json.loads(SOURCE_PINS.read_text(encoding="utf-8"))
    except Exception:
        raise AdmissionError("PACKAGE_PIN_FILES_INVALID") from None
    result = dict(source_pins["source_artifact_sha256"])
    result[DEPENDENCY_MAP.relative_to(ROOT).as_posix()] = source_pins["dependency_map_sha256"]
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--preflight-only", action="store_true")
    mode.add_argument("--run", action="store_true")
    parser.add_argument("--grant", type=Path)
    parser.add_argument("--independent-review", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.preflight_only:
            result = offline_preflight()
            print(json.dumps(result, sort_keys=True))
            return 0 if result["status"] == "READY_FOR_INDEPENDENT_REVIEW" else 2
        if args.grant is None or args.independent_review is None:
            raise AdmissionError("FRESH_REVIEW_AND_COORDINATOR_GRANT_REQUIRED")
        # Validate paths are local package evidence and never print their contents.
        review = args.independent_review.resolve(strict=True)
        grant = args.grant.resolve(strict=True)
        if ROOT.resolve() not in review.parents or ROOT.resolve() not in grant.parents:
            raise AdmissionError("ADMISSION_EVIDENCE_OUTSIDE_WORKSPACE")
        if offline_preflight().get("status") != "READY_FOR_INDEPENDENT_REVIEW":
            raise AdmissionError("PACKAGE_PREFLIGHT_FAILED")
        # This artifact is an implementation package only. The separate runtime
        # controller is intentionally not present until an independent reviewer
        # approves the exact package snapshot and the Coordinator grants runtime.
        raise AdmissionError("RUNTIME_CONTROLLER_NOT_YET_INDEPENDENTLY_ADMITTED")
    except (AdmissionError, OSError, ValueError, json.JSONDecodeError) as exc:
        code = str(exc) if re.fullmatch(r"[A-Z0-9_]+", str(exc)) else "ADMISSION_CHECK_FAILED"
        print(json.dumps({"status": "REFUSED", "code": code,
                          "docker_called": False, "database_access": False}, sort_keys=True), file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
