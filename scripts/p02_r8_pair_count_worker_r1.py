"""R1 read-only exact blocker-count worker; never groups, scores or exports rows."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time

try:
    from scripts import p02_r8_candidate_pair_counter_r1 as counter
    from scripts import p02_r8_export_worker_r8 as runtime_support
except ModuleNotFoundError:
    import p02_r8_candidate_pair_counter_r1 as counter
    import p02_r8_export_worker_r8 as runtime_support

EXPECTED_SEGMENT_ROWS = {
    "apartment_sale": 42541, "apartment_rent_daily": 3203, "apartment_rent_monthly": 16463,
    "house_sale": 11009, "house_rent_daily": 230, "house_rent_monthly": 1252,
}
EXPECTED_ROWS = sum(EXPECTED_SEGMENT_ROWS.values())
MAX_JSONL_BYTES = 256 * 1024 * 1024
MAX_ROW_BYTES = 65_536
MAX_RESULT_BYTES = 4_096
COUNT_RESULT_NAME = "candidate-pair-count.json"
FAILURE_NAME = "worker-failure.json"
COUNT_SQL_PATH = "/runner/r8_candidate_projection_select.sql"
SCHEMA_SQL_PATH = "/runner/r8_schema_guard_select.sql"
DB_PASSWORD_PATH = "/run/secrets/reader-db-password"
OUTPUT_DIR = Path("/output")
CONTROL_DIR = Path("/run/control")
COUNT_FAILURE_CODES = frozenset({
    "COUNT_BUDGET_EXCEEDED", "COUNT_INPUT_INVALID", "SOURCE_LIMIT_EXCEEDED",
    "SOURCE_COUNTS_MISMATCH", "RUNTIME_INPUT_UNAVAILABLE", "READER_CREDENTIAL_UNAVAILABLE",
    "READER_CREDENTIAL_INVALID", "WORKER_CONTRACT_ENV_INVALID", "POSTGRES_CONNECTION_CANARY_FAILED",
    "WORKER_RUNTIME_FAILED",
})
COUNT_SEMANTICS = "R6_ADDRESS_AND_COORDINATE_BLOCK_UNION_BEFORE_REASON_FILTER"
CURRENT_STAGE = "runtime_canary"
CURRENT_ROWS: int | None = None
CURRENT_BYTES: int | None = None
CURRENT_SEGMENTS: dict[str, int] = {}


class PairCountWorkerError(RuntimeError):
    pass


def _compact_block_row(value: dict) -> dict:
    """Drop all fields irrelevant to R6 blocking immediately after schema validation."""
    return {
        "listing_id_internal": value["listing_id_internal"],
        "property_type": value["property_type"],
        "offer_type": value["offer_type"],
        "country_internal": value["country_internal"],
        "region_internal": value["region_internal"],
        "street_internal": value["street_internal"],
        "street_number_internal": value["street_number_internal"],
        "city_internal": value["city_internal"],
        "locality_internal": value["locality_internal"],
        "district_internal": value["district_internal"],
        "latitude_internal": value["latitude_internal"],
        "longitude_internal": value["longitude_internal"],
    }


def _expected_total(contract: dict) -> int:
    value = contract["input"]["expected_total_rows"]
    if type(value) is not int or value != EXPECTED_ROWS:
        raise PairCountWorkerError("SOURCE_LIMIT_EXCEEDED")
    return value


def count_projection(connection, schema_sql: str, projection_sql: str, contract: dict,
                     *, budgets: counter.CountBudgets | None = None,
                     monotonic=time.monotonic, resident_probe=counter._default_resident_bytes) -> dict:
    """Read the exact pinned SELECT to EOF, verify segment counts, then count blockers."""
    global CURRENT_ROWS, CURRENT_BYTES, CURRENT_SEGMENTS, CURRENT_STAGE
    CURRENT_STAGE = "count_scan"
    input_started = monotonic()
    configured = budgets or counter.CountBudgets()
    count_deadline = input_started + configured.max_count_seconds
    resident_probe()
    expected_counts = contract["input"]["expected_segment_rows"]
    expected_total = _expected_total(contract)
    if expected_counts != EXPECTED_SEGMENT_ROWS:
        raise PairCountWorkerError("SOURCE_LIMIT_EXCEEDED")
    runtime_support._schema_rows(connection, schema_sql)
    compact_rows: list[dict] = []
    counts = Counter({name: 0 for name in EXPECTED_SEGMENT_ROWS})
    raw_bytes = 0
    next_guard_row = configured.poll_interval
    for raw in runtime_support._select_records(
            connection, projection_sql, timeout_ms=2_700_000, cursor_name="p02_r8_pair_count_r1"):
        if monotonic() >= count_deadline:
            raise counter.CountBudgetExceeded("COUNT_DEADLINE_EXCEEDED")
        if len(compact_rows) >= next_guard_row:
            if resident_probe() > configured.max_resident_bytes:
                raise counter.CountBudgetExceeded("COUNT_MEMORY_BUDGET_EXCEEDED")
            next_guard_row += configured.poll_interval
        if not isinstance(raw, bytes) or len(raw) > MAX_ROW_BYTES:
            raise PairCountWorkerError("SOURCE_LIMIT_EXCEEDED")
        raw_bytes += len(raw)
        if raw_bytes > MAX_JSONL_BYTES:
            raise PairCountWorkerError("SOURCE_LIMIT_EXCEEDED")
        try:
            value = json.loads(raw)
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise PairCountWorkerError("COUNT_INPUT_INVALID") from None
        if not isinstance(value, dict) or set(value) != runtime_support.SQL_ROW_FIELDS:
            raise PairCountWorkerError("COUNT_INPUT_INVALID")
        segment = counter.SEGMENTS.get((value.get("property_type"), value.get("offer_type")))
        if segment is None:
            raise PairCountWorkerError("COUNT_INPUT_INVALID")
        counts[segment] += 1
        compact_rows.append(_compact_block_row(value))
        if len(compact_rows) > expected_total:
            raise PairCountWorkerError("SOURCE_LIMIT_EXCEEDED")
        CURRENT_ROWS, CURRENT_BYTES = len(compact_rows), raw_bytes
    if len(compact_rows) != expected_total or dict(counts) != expected_counts:
        raise PairCountWorkerError("SOURCE_COUNTS_MISMATCH")
    if monotonic() >= count_deadline:
        raise counter.CountBudgetExceeded("COUNT_DEADLINE_EXCEEDED")
    if resident_probe() > configured.max_resident_bytes:
        raise counter.CountBudgetExceeded("COUNT_MEMORY_BUDGET_EXCEEDED")
    CURRENT_SEGMENTS = dict(sorted(counts.items()))
    spent = monotonic() - input_started
    remaining = configured.max_count_seconds - spent
    if remaining <= 0:
        raise counter.CountBudgetExceeded("COUNT_DEADLINE_EXCEEDED")
    configured = counter.CountBudgets(**{**configured.__dict__, "max_count_seconds": remaining})
    pair_count, work = counter.count_blocked_pairs(
        compact_rows, budgets=configured, monotonic=monotonic, resident_probe=resident_probe)
    count_seconds = monotonic() - input_started
    result = {
        "record_version": 1,
        "status": "COUNT_RESULT_STAGED",
        "count_semantics": COUNT_SEMANTICS,
        "input_sha256": contract["input"]["sha256"],
        "source_rows": expected_total,
        "source_bytes": raw_bytes,
        "source_counts_by_segment": dict(sorted(counts.items())),
        "candidate_pair_count": pair_count,
        "exact_total": True,
        "count_elapsed_seconds": round(count_seconds, 3),
        "resource_budgets_passed": True,
    }
    encoded = json.dumps(result, sort_keys=True, separators=(",", ":")).encode("ascii")
    if len(encoded) > MAX_RESULT_BYTES:
        raise counter.CountBudgetExceeded("COUNT_RESULT_SIZE_BUDGET_EXCEEDED")
    # Internal work counters exist only in memory for budget enforcement; never persist them.
    if not work["exact_total"]:
        raise counter.CountBudgetExceeded("COUNT_WORK_INCOMPLETE")
    return result


def _write_failure(code: str) -> None:
    if code not in COUNT_FAILURE_CODES:
        code = "WORKER_RUNTIME_FAILED"
    diagnostic = {
        "record_version": 1,
        "status": "COUNT_FAILED",
        "stage": CURRENT_STAGE if CURRENT_STAGE in {"runtime_canary", "runtime_inputs", "connection_canary", "count_authorization", "count_scan", "persist_result"} else "count_scan",
        "code": code,
        "exact_total_available": False,
    }
    payload = json.dumps(diagnostic, sort_keys=True, separators=(",", ":")).encode("ascii")
    if len(payload) <= 512:
        runtime_support._atomic_write(OUTPUT_DIR, FAILURE_NAME, payload)


def _write_count_result(payload: bytes, *, output_dir: Path = OUTPUT_DIR) -> None:
    """Write the bounded worker staging file exclusively; only the controller publishes success."""
    if len(payload) > MAX_RESULT_BYTES or output_dir.is_symlink() or not output_dir.is_dir():
        raise PairCountWorkerError("COUNT_RESULT_WRITE_BOUNDS_INVALID")
    target = output_dir / COUNT_RESULT_NAME
    if target.exists() or target.is_symlink():
        raise PairCountWorkerError("COUNT_RESULT_WRITE_BOUNDS_INVALID")
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
    except Exception:
        try:
            target.unlink(missing_ok=True)
        except OSError:
            pass
        raise PairCountWorkerError("COUNT_RESULT_WRITE_FAILED") from None


def _read_count_authorization(contract_sha: str, input_sha: str, *, path: Path = CONTROL_DIR / "authorize-count.json",
                              monotonic=time.monotonic, sleep=time.sleep, timeout: int = 2700) -> None:
    deadline = monotonic() + timeout
    while monotonic() < deadline and not path.exists():
        sleep(0.25)
    if not path.is_file() or path.is_symlink() or path.stat().st_size > 512:
        raise PairCountWorkerError("COUNT_BUDGET_EXCEEDED")
    try:
        raw = path.read_bytes()
        value = json.loads(raw)
    except Exception:
        raise PairCountWorkerError("WORKER_CONTRACT_ENV_INVALID") from None
    expected = {"contract_sha256": contract_sha, "input_sha256": input_sha, "authorize": True}
    canonical = json.dumps(expected, sort_keys=True, separators=(",", ":")).encode("ascii")
    if value != expected or raw != canonical:
        raise PairCountWorkerError("WORKER_CONTRACT_ENV_INVALID")


def _runtime_run() -> dict:
    global CURRENT_STAGE, CURRENT_ROWS, CURRENT_BYTES, CURRENT_SEGMENTS
    CURRENT_STAGE, CURRENT_ROWS, CURRENT_BYTES, CURRENT_SEGMENTS = "runtime_canary", None, None, {}
    runtime_support.runtime_canary()
    CURRENT_STAGE = "runtime_inputs"
    try:
        import psycopg
        schema_sql = Path(SCHEMA_SQL_PATH).read_text(encoding="utf-8")
        projection_sql = Path(COUNT_SQL_PATH).read_text(encoding="utf-8")
        reader_password = Path(DB_PASSWORD_PATH).read_text(encoding="ascii").strip()
    except Exception:
        raise PairCountWorkerError("RUNTIME_INPUT_UNAVAILABLE") from None
    if len(reader_password) < 32 or any(ch in reader_password for ch in "\r\n\x00"):
        raise PairCountWorkerError("READER_CREDENTIAL_INVALID")
    contract_sha = os.environ.get("P02_R8_CONTRACT_SHA256", "")
    input_sha = os.environ.get("P02_R8_INPUT_SHA256", "")
    if (not re.fullmatch(r"[a-f0-9]{64}", contract_sha)
            or input_sha != "77056b0a4e148ef9ba78ad3131ecfa7c9907924d9f9af56b7632abafb0c029dc"):
        raise PairCountWorkerError("WORKER_CONTRACT_ENV_INVALID")
    dsn = "host=127.0.0.1 port=5432 dbname=p02_export user=p02_reader sslmode=disable connect_timeout=5 application_name=p02_r8_pair_count_r1"

    def connect():
        return psycopg.connect(dsn, password=reader_password, autocommit=False)

    CURRENT_STAGE = "connection_canary"
    try:
        namespace = runtime_support._network_canary()
        with connect() as connection:
            runtime_support._verify_reader_privileges(connection)
            with connection.transaction():
                with connection.cursor() as cursor:
                    cursor.execute("SET TRANSACTION READ ONLY")
                    cursor.execute("SELECT current_setting('server_version_num')")
                    if int(cursor.fetchone()[0]) != 170011:
                        raise PairCountWorkerError("WORKER_CONTRACT_ENV_INVALID")
            canary = {"status": "CANARY_PASS", "contract_sha256": contract_sha,
                      "input_sha256": input_sha, "server_version_num": 170011,
                      "python_sha256": runtime_support.EXPECTED_PYTHON_SHA256,
                      "psycopg": runtime_support.EXPECTED_PSYCOPG,
                      "network_namespace": namespace,
                      "read_only_role": "p02_reader", "network_claim": "loopback_shared_namespace_only"}
            runtime_support._atomic_write(OUTPUT_DIR, "canary.json",
                json.dumps(canary, sort_keys=True, separators=(",", ":")).encode("ascii"))
            CURRENT_STAGE = "count_authorization"
            _read_count_authorization(contract_sha, input_sha)
            CURRENT_STAGE = "count_scan"
            contract = {"input": {"sha256": input_sha, "expected_total_rows": EXPECTED_ROWS,
                                  "expected_segment_rows": EXPECTED_SEGMENT_ROWS}}
            result = count_projection(connection, schema_sql, projection_sql, contract)
            CURRENT_STAGE = "persist_result"
            _write_count_result(json.dumps(result, sort_keys=True, separators=(",", ":")).encode("ascii"))
            return {"status": "COUNT_RESULT_STAGED"}
    except (PairCountWorkerError, counter.CountBudgetExceeded, counter.CountInputInvalid):
        raise
    except Exception:
        raise PairCountWorkerError("POSTGRES_CONNECTION_CANARY_FAILED") from None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--run", action="store_true")
    mode.add_argument("--canary-only", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.canary_only:
            result = runtime_support.runtime_canary()
        else:
            result = _runtime_run()
        print(json.dumps(result, sort_keys=True))
        return 0
    except Exception as exc:
        code = str(exc) if str(exc) in COUNT_FAILURE_CODES else "COUNT_INPUT_INVALID" if isinstance(exc, counter.CountInputInvalid) else "COUNT_BUDGET_EXCEEDED" if isinstance(exc, counter.CountBudgetExceeded) else "WORKER_RUNTIME_FAILED"
        try:
            if args.run:
                _write_failure(code)
        except Exception:
            pass
        print(json.dumps({"status": "COUNT_FAILED", "code": code, "exact_total_available": False}, sort_keys=True), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
