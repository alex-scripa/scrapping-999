"""Offline gate and synthetic entrypoint for the future R8 isolated exporter."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

try:
    from scripts.p02_r8_research_export_worker import WorkerError, self_check
except ModuleNotFoundError:
    from p02_r8_research_export_worker import WorkerError, self_check


ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "docs/evidence/p02/r8-export/runtime-package/runtime-contract.json"


def metadata_preflight() -> dict:
    try:
        contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return {"status": "CONTRACT_INVALID", "docker_started": False, "runtime_started": False}
    runtime = contract.get("runtime", {})
    missing = []
    if not runtime.get("combined_image_id"):
        missing.append("cached_combined_image_id_and_repo_digest")
    if not runtime.get("python_version"):
        missing.append("python3_version_and_stdlib_inventory")
    if not runtime.get("psql_version"):
        missing.append("psql_client_version_in_same_image")
    return {
        "status": "METADATA_REQUIRED" if missing else "READY_FOR_EXACT_REVIEW_ONLY",
        "missing_metadata": missing,
        "docker_started": False,
        "runtime_started": False,
        "real_data_read": False,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--preflight-only", action="store_true", help="report offline pin blockers; never calls Docker")
    mode.add_argument("--self-check", action="store_true", help="run full exporter worker entrypoint on synthetic rows")
    mode.add_argument("--run", action="store_true", help="reserved; unavailable until dependencies, review and grant exist")
    args = parser.parse_args(argv)
    if args.preflight_only:
        result = metadata_preflight()
        print(json.dumps(result, sort_keys=True))
        return 0 if result["status"] in {"METADATA_REQUIRED", "READY_FOR_EXACT_REVIEW_ONLY"} else 2
    if args.self_check:
        try:
            result = self_check()
        except WorkerError as exc:
            print(json.dumps({"status": "FAIL", "code": str(exc)}, sort_keys=True), file=sys.stderr)
            return 2
        print(json.dumps(result, sort_keys=True))
        return 0
    print(json.dumps({
        "status": "REFUSED_RUNTIME_NOT_PINNED_OR_AUTHORIZED",
        "docker_started": False,
        "database_started": False,
        "grant_consumed": False,
    }, sort_keys=True), file=sys.stderr)
    return 3


if __name__ == "__main__":
    raise SystemExit(main())
