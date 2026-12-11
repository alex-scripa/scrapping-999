"""R8 bounded R8 export worker; raw rows stay in process memory and never reach stdout."""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import re
import time
import sys
import sysconfig
from typing import Iterable, Iterator

try:
    from scripts import p02_r8_research_export_r6 as export
except ModuleNotFoundError:
    import p02_r8_research_export_r6 as export

EXPECTED_SEGMENT_ROWS = {"apartment_sale": 42541, "apartment_rent_daily": 3203,
                         "apartment_rent_monthly": 16463, "house_sale": 11009,
                         "house_rent_daily": 230, "house_rent_monthly": 1252}
EXPECTED_ROW_COUNT = sum(EXPECTED_SEGMENT_ROWS.values())
MAX_OUTPUT_BYTES = 64 * 1024 * 1024
SQL_ROW_FIELDS = frozenset({
    "listing_id_internal", "source_internal", "source_listing_id_internal", "property_type", "offer_type",
    "listing_source_amount", "listing_source_currency", "has_sale_row", "sale_amount", "sale_currency",
    "has_rental_row", "rental_amount", "rental_currency", "rental_period_type", "linked_object_id_internal",
    "country_internal", "region_internal", "city_internal", "locality_internal", "district_internal",
    "street_internal", "street_number_internal", "total_area_m2", "rooms", "floor", "floors_total",
    "land_area_m2", "construction_year", "latitude_internal", "longitude_internal", "location_precision",
})
SCHEMA_FORMATTED_TYPES = {
    ("property_listing", "id"): "bigint", ("property_listing", "source"): "character varying(30)",
    ("property_listing", "source_listing_id"): "character varying(100)", ("property_listing", "property_type"): "character varying(20)",
    ("property_listing", "offer_type"): "character varying(20)", ("property_listing", "source_price_amount"): "numeric(14,2)",
    ("property_listing", "source_currency"): "character varying(3)", ("property_listing", "country"): "character varying(100)",
    ("property_listing", "region"): "character varying(150)", ("property_listing", "city"): "character varying(150)",
    ("property_listing", "locality"): "character varying(150)", ("property_listing", "district"): "character varying(150)",
    ("property_listing", "street"): "character varying(200)", ("property_listing", "street_number"): "character varying(50)",
    ("property_listing", "total_area_m2"): "numeric(12,2)", ("property_listing", "rooms"): "integer",
    ("property_listing", "floor"): "integer", ("property_listing", "floors_total"): "integer",
    ("property_listing", "land_area_m2"): "numeric(14,2)", ("property_listing", "construction_year"): "integer",
    ("property_listing", "latitude"): "numeric(10,7)", ("property_listing", "longitude"): "numeric(10,7)",
    ("property_listing", "location_precision"): "character varying(20)", ("property_sale_listing", "listing_id"): "bigint",
    ("property_sale_listing", "sale_price"): "numeric(14,2)", ("property_sale_listing", "currency"): "character varying(3)",
    ("property_rental_listing", "listing_id"): "bigint", ("property_rental_listing", "rent_amount"): "numeric(14,2)",
    ("property_rental_listing", "currency"): "character varying(3)", ("property_rental_listing", "rental_period_type"): "character varying(20)",
    ("property_object_listing_link", "listing_id"): "bigint", ("property_object_listing_link", "object_id"): "bigint",
}


class WorkerError(RuntimeError):
    pass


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
FAILURE_DIAGNOSTIC_STAGES = frozenset({"build_payload", "persist_output"})
MAX_FAILURE_DIAGNOSTIC_BYTES = 512
CURRENT_STAGE = "runtime_canary"
CURRENT_SQLSTATE_CLASS: str | None = None
DIAGNOSTIC_SUBSTAGES = frozenset({"NOT_APPLICABLE", "SOURCE_PREFLIGHT", "EXPORT_BUILD",
                                  "CLOSED_VALIDATION", "CANONICAL_ENCODING", "PERSIST_OUTPUT"})
DIAGNOSTIC_EXCEPTION_CLASSES = frozenset({"NONE", "EXPORT_RULE_ERROR", "TYPE_ERROR", "VALUE_ERROR",
                                          "OVERFLOW_ERROR", "UNICODE_ERROR", "OTHER"})
EXPORT_RULE_IDS_BY_MESSAGE = {
    "synthetic/internal input requires unique non-empty listing IDs": "SYNTHETIC_INPUT_IDS_INVALID",
    "CANDIDATE_PAIR_LIMIT_EXCEEDED": "CANDIDATE_PAIR_LIMIT_EXCEEDED",
    "synthetic/export secret must be at least 16 bytes": "SYNTHETIC_EXPORT_SECRET_INVALID",
    "internal output does not match closed export schema": "INTERNAL_OUTPUT_SCHEMA_MISMATCH",
    "research export top-level schema mismatch": "TOP_LEVEL_SCHEMA_MISMATCH",
    "research mode must remain isolated from strict and final-holdout modes": "RESEARCH_MODE_FLAGS_INVALID",
    "unsupported segment count must be a non-negative integer": "UNSUPPORTED_SEGMENT_COUNT_INVALID",
    "aggregate report must contain exactly six supported segments": "AGGREGATE_SEGMENT_SET_INVALID",
    "aggregate report segment schema mismatch": "AGGREGATE_SEGMENT_SCHEMA_MISMATCH",
    "aggregate report counts must be non-negative integers": "AGGREGATE_COUNT_INVALID",
    "aggregate report share must be finite and between zero and one": "AGGREGATE_SHARE_INVALID",
    "aggregate report reason counters outside closed enum": "AGGREGATE_REASON_ENUM_INVALID",
    "aggregate report reason counters must be non-negative integers": "AGGREGATE_REASON_COUNT_INVALID",
    "aggregate report optional-feature counters schema mismatch": "OPTIONAL_FEATURE_COUNTER_SCHEMA_MISMATCH",
    "aggregate report optional-feature counters must be non-negative integers": "OPTIONAL_FEATURE_COUNTER_INVALID",
    "row collections must be arrays": "ROW_COLLECTION_TYPE_INVALID",
    "export row closed schema mismatch": "ROW_SCHEMA_MISMATCH",
    "export pseudonymous keys must be SHA-256 HMAC hex strings": "PSEUDONYMOUS_KEY_FORMAT_INVALID",
    "export row keys must be globally unique": "ROW_KEY_DUPLICATE",
    "export segment or split outside closed enum": "SEGMENT_OR_SPLIT_ENUM_INVALID",
    "export spatial split outside closed enum": "SPATIAL_SPLIT_ENUM_INVALID",
    "target does not match closed EUR/unit schema": "TARGET_SCHEMA_INVALID",
    "target amount must be a decimal string": "TARGET_AMOUNT_TYPE_INVALID",
    "target amount must be finite and positive": "TARGET_AMOUNT_VALUE_INVALID",
    "target unit conflicts with segment": "TARGET_UNIT_SEGMENT_MISMATCH",
    "label provenance schema mismatch": "LABEL_PROVENANCE_SCHEMA_MISMATCH",
    "label provenance outside reviewed enum": "LABEL_PROVENANCE_ENUM_INVALID",
    "features must contain exactly the reviewed feature allowlist": "FEATURE_ALLOWLIST_MISMATCH",
    "feature values must be finite numeric or null": "FEATURE_VALUE_INVALID",
    "spatial cell must be opaque HMAC hex or null": "SPATIAL_CELL_FORMAT_INVALID",
    "research mode must preserve UNKNOWN_LEGACY": "REVIEW_STATUS_INVALID",
    "a group cannot cross ordinary/spatial split or sensitivity tiers": "GROUP_ASSIGNMENT_CONFLICT",
    "row placed in wrong sensitivity collection": "SENSITIVITY_COLLECTION_MISMATCH",
    "sensitivity rows require provisional singleton evidence class": "SENSITIVITY_EVIDENCE_CLASS_INVALID",
    "primary rows require non-singleton candidate group class": "PRIMARY_EVIDENCE_CLASS_INVALID",
    "canonical serialization is not stable": "SELF_CHECK_CANONICAL_FORM_UNSTABLE",
    "closed export allowlist regression": "SELF_CHECK_ALLOWLIST_REGRESSION",
}
EXPORT_RULE_IDS = frozenset(EXPORT_RULE_IDS_BY_MESSAGE.values()) | {"NONE", "EXPORT_RULE_UNMAPPED"}
EXPORT_VALIDATION_RULE_IDS = frozenset({
    "TOP_LEVEL_SCHEMA_MISMATCH", "RESEARCH_MODE_FLAGS_INVALID", "UNSUPPORTED_SEGMENT_COUNT_INVALID",
    "AGGREGATE_SEGMENT_SET_INVALID", "AGGREGATE_SEGMENT_SCHEMA_MISMATCH", "AGGREGATE_COUNT_INVALID",
    "AGGREGATE_SHARE_INVALID", "AGGREGATE_REASON_ENUM_INVALID", "AGGREGATE_REASON_COUNT_INVALID",
    "OPTIONAL_FEATURE_COUNTER_SCHEMA_MISMATCH", "OPTIONAL_FEATURE_COUNTER_INVALID",
    "ROW_COLLECTION_TYPE_INVALID", "ROW_SCHEMA_MISMATCH", "PSEUDONYMOUS_KEY_FORMAT_INVALID",
    "ROW_KEY_DUPLICATE", "SEGMENT_OR_SPLIT_ENUM_INVALID", "SPATIAL_SPLIT_ENUM_INVALID",
    "TARGET_SCHEMA_INVALID", "TARGET_AMOUNT_TYPE_INVALID", "TARGET_AMOUNT_VALUE_INVALID",
    "TARGET_UNIT_SEGMENT_MISMATCH", "LABEL_PROVENANCE_SCHEMA_MISMATCH", "LABEL_PROVENANCE_ENUM_INVALID",
    "FEATURE_ALLOWLIST_MISMATCH", "FEATURE_VALUE_INVALID", "SPATIAL_CELL_FORMAT_INVALID",
    "REVIEW_STATUS_INVALID", "GROUP_ASSIGNMENT_CONFLICT", "SENSITIVITY_COLLECTION_MISMATCH",
    "SENSITIVITY_EVIDENCE_CLASS_INVALID", "PRIMARY_EVIDENCE_CLASS_INVALID",
})
EXPORT_ENCODING_RULE_IDS = frozenset({"SELF_CHECK_CANONICAL_FORM_UNSTABLE"})
CURRENT_EXPORT_SUBSTAGE = "NOT_APPLICABLE"
CURRENT_EXCEPTION_CLASS = "NONE"
CURRENT_EXPORT_RULE_ID = "NONE"
CURRENT_SAFE_METRICS = {"source_rows": None, "source_bytes": None,
                        "source_counts_by_segment": {}, "candidate_pairs": None}


def _safe_worker_code(value: object) -> str:
    return value if isinstance(value, str) and value in WORKER_FAILURE_CODES else "WORKER_RUNTIME_FAILED"


def _remember_sqlstate(exc: Exception) -> None:
    global CURRENT_SQLSTATE_CLASS
    state = getattr(exc, "sqlstate", None)
    CURRENT_SQLSTATE_CLASS = state[:2] if isinstance(state, str) and re.fullmatch(r"[0-9A-Z]{5}", state) else None


def failure_diagnostic(code: object) -> dict:
    stage = CURRENT_STAGE if CURRENT_STAGE in WORKER_FAILURE_STAGES else "runtime_canary"
    substage = CURRENT_EXPORT_SUBSTAGE if CURRENT_EXPORT_SUBSTAGE in DIAGNOSTIC_SUBSTAGES else "NOT_APPLICABLE"
    exception_class = CURRENT_EXCEPTION_CLASS if CURRENT_EXCEPTION_CLASS in DIAGNOSTIC_EXCEPTION_CLASSES else "OTHER"
    rule_id = CURRENT_EXPORT_RULE_ID if CURRENT_EXPORT_RULE_ID in EXPORT_RULE_IDS else "EXPORT_RULE_UNMAPPED"
    return {"diagnostic_version": 2, "stage": stage, "substage": substage,
            "code": _safe_worker_code(code), "rule_id": rule_id,
            "exception_class": exception_class, "sqlstate_class": CURRENT_SQLSTATE_CLASS,
            **CURRENT_SAFE_METRICS}


def _write_failure_diagnostic(code: object) -> None:
    if CURRENT_STAGE not in FAILURE_DIAGNOSTIC_STAGES:
        return
    payload = json.dumps(failure_diagnostic(code), sort_keys=True, separators=(",", ":")).encode("ascii")
    _atomic_write(Path(OUTPUT_DIR), "worker-failure.json", payload)


def _safe_exception_class(exc: Exception) -> str:
    if type(exc) is export.ExportRuleError:
        return "EXPORT_RULE_ERROR"
    if type(exc) is TypeError:
        return "TYPE_ERROR"
    if type(exc) is ValueError:
        return "VALUE_ERROR"
    if type(exc) is OverflowError:
        return "OVERFLOW_ERROR"
    if isinstance(exc, UnicodeError):
        return "UNICODE_ERROR"
    return "OTHER"


def _record_export_failure(exc: Exception, substage: str, metrics: dict[str, int]) -> None:
    global CURRENT_EXPORT_SUBSTAGE, CURRENT_EXCEPTION_CLASS, CURRENT_EXPORT_RULE_ID
    CURRENT_EXPORT_SUBSTAGE = substage if substage in DIAGNOSTIC_SUBSTAGES else "NOT_APPLICABLE"
    CURRENT_EXCEPTION_CLASS = _safe_exception_class(exc)
    CURRENT_EXPORT_RULE_ID = "NONE"
    if type(exc) is export.ExportRuleError:
        args = getattr(exc, "args", ())
        message = args[0] if len(args) == 1 and type(args[0]) is str else None
        CURRENT_EXPORT_RULE_ID = EXPORT_RULE_IDS_BY_MESSAGE.get(message, "EXPORT_RULE_UNMAPPED")
        if CURRENT_EXPORT_RULE_ID in EXPORT_VALIDATION_RULE_IDS:
            CURRENT_EXPORT_SUBSTAGE = "CLOSED_VALIDATION"
        elif CURRENT_EXPORT_RULE_ID in EXPORT_ENCODING_RULE_IDS:
            CURRENT_EXPORT_SUBSTAGE = "CANONICAL_ENCODING"
    candidate_pairs = metrics.get("unique_candidate_pairs")
    if type(candidate_pairs) is int:
        if 0 <= candidate_pairs <= export.MAX_CANDIDATE_PAIRS:
            CURRENT_SAFE_METRICS["candidate_pairs"] = candidate_pairs
        elif (CURRENT_EXPORT_RULE_ID == "CANDIDATE_PAIR_LIMIT_EXCEEDED"
              and candidate_pairs == export.MAX_CANDIDATE_PAIRS + 1):
            # On a pair-cap failure this is an exact observed lower bound, not
            # the unknown eventual total. The parent accepts only this cap+1
            # value for this specific rule ID.
            CURRENT_SAFE_METRICS["candidate_pairs"] = candidate_pairs


def _record_source_metric(name: str, value: int) -> None:
    if name in {"source_rows", "source_bytes"} and type(value) is int and value >= 0:
        CURRENT_SAFE_METRICS[name] = value


def _build_and_encode_export(rows: list[dict], secret: bytes, metrics: dict[str, int]) -> tuple[dict, bytes]:
    global CURRENT_EXPORT_SUBSTAGE
    try:
        CURRENT_EXPORT_SUBSTAGE = "EXPORT_BUILD"
        document = export.build_research_export(rows, secret, metrics=metrics)
        CURRENT_EXPORT_SUBSTAGE = "CLOSED_VALIDATION"
        export.validate_research_export(document)
        CURRENT_EXPORT_SUBSTAGE = "CANONICAL_ENCODING"
        payload = export.canonical_json(document)
        return document, payload
    except Exception as exc:
        _remember_sqlstate(exc)
        _record_export_failure(exc, CURRENT_EXPORT_SUBSTAGE, metrics)
        raise WorkerError("EXPORT_VALIDATION_FAILED") from None


def _json_lines(lines: Iterable[bytes], max_bytes: int) -> Iterator[dict]:
    total = 0
    for raw in lines:
        if not isinstance(raw, bytes):
            raise WorkerError("INVALID_SOURCE_STREAM")
        total += len(raw)
        if total > max_bytes:
            raise WorkerError("RAW_STREAM_LIMIT_EXCEEDED")
        if len(raw) > MAX_ROW_BYTES or not raw.endswith(b"\n"):
            raise WorkerError("RAW_ROW_LIMIT_OR_TRUNCATION")
        try:
            value = json.loads(raw)
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise WorkerError("INVALID_SOURCE_JSON") from None
        if not isinstance(value, dict) or set(value) != SQL_ROW_FIELDS:
            raise WorkerError("SOURCE_ROW_SCHEMA_MISMATCH")
        yield value


def _schema_records(lines: Iterable[bytes]) -> None:
    seen = {}
    for raw in lines:
        try:
            item = json.loads(raw)
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise WorkerError("SCHEMA_STREAM_INVALID") from None
        if not isinstance(item, dict) or set(item) != {"table_name", "column_name", "formatted_type"}:
            raise WorkerError("SCHEMA_RECORD_INVALID")
        key = (item["table_name"], item["column_name"])
        if key in seen or key not in SCHEMA_FORMATTED_TYPES:
            raise WorkerError("SCHEMA_RECORD_INVALID")
        seen[key] = item["formatted_type"]
    if seen != SCHEMA_FORMATTED_TYPES:
        raise WorkerError("SOURCE_SCHEMA_MISMATCH")


def _segment_counts(rows: list[dict]) -> dict[str, int]:
    segments = {("APARTMENT", "SALE"): "apartment_sale", ("APARTMENT", "RENT_DAILY"): "apartment_rent_daily",
                ("APARTMENT", "RENT_MONTHLY"): "apartment_rent_monthly", ("HOUSE", "SALE"): "house_sale",
                ("HOUSE", "RENT_DAILY"): "house_rent_daily", ("HOUSE", "RENT_MONTHLY"): "house_rent_monthly"}
    result = {name: 0 for name in EXPECTED_SEGMENT_ROWS}
    for row in rows:
        key = segments.get((row.get("property_type"), row.get("offer_type")))
        if key is None:
            raise WorkerError("SOURCE_SEGMENT_MISMATCH")
        result[key] += 1
    return result

EXPECTED_PYTHON = "3.12.14"
EXPECTED_PYTHON_SHA256 = "0e6475dfda68a9b2d93501449fc47593ca169010e8f4881577b97463fd0c1263"
EXPECTED_STDLIB_SHA256 = "9257b1ce70ad8005ffdcec272ff127b73e014918ed19c85d5c82dbcbb1ebe234"
EXPECTED_PSYCOPG = "3.3.6"
EXPECTED_LIBPQ = 180006
MAX_JSONL_BYTES = 256 * 1024 * 1024
MAX_ROW_BYTES = 64 * 1024
MAX_SOURCE_ROWS = EXPECTED_ROW_COUNT
MAX_OUTPUT = MAX_OUTPUT_BYTES
SCHEMA_SQL = "/runner/r8_schema_guard_select.sql"
PROJECTION_SQL = "/runner/r8_candidate_projection_select.sql"
KEY_PATH = "/run/secrets/r8-hmac-key"
DB_PASSWORD_PATH = "/run/secrets/reader-db-password"
OUTPUT_DIR = "/output"


def _network_canary() -> str:
    interfaces = sorted(os.listdir("/sys/class/net"))
    if interfaces != ["lo"]:
        raise WorkerError("NON_LOOPBACK_INTERFACE_PRESENT")
    for route_index, path in enumerate(("/proc/net/route", "/proc/net/ipv6_route")):
        try:
            lines = Path(path).read_text(encoding="ascii").splitlines()[1:]
        except OSError:
            raise WorkerError("ROUTE_TABLE_UNAVAILABLE") from None
        for line in lines:
            fields = line.split()
            route_interface = (fields[0] if route_index == 0 else fields[-1]) if fields else "lo"
            if route_interface != "lo":
                raise WorkerError("NON_LOOPBACK_ROUTE_PRESENT")
    try:
        return f"net:[{os.stat('/proc/1/ns/net').st_ino}]"
    except OSError:
        raise WorkerError("NETWORK_NAMESPACE_ID_UNAVAILABLE") from None


def _verify_reader_privileges(connection) -> None:
    with connection.transaction():
        with connection.cursor() as cursor:
            cursor.execute("SET TRANSACTION READ ONLY")
            cursor.execute("""SELECT current_user, r.rolsuper, r.rolcreatedb, r.rolcreaterole, r.rolreplication,
                                     r.rolbypassrls, r.rolcanlogin, r.rolinherit,
                                     pg_catalog.has_database_privilege(current_user, current_database(), 'CREATE'),
                                     pg_catalog.has_database_privilege(current_user, current_database(), 'TEMP'),
                                     pg_catalog.has_schema_privilege(current_user, 'public', 'CREATE'),
                                     pg_catalog.current_setting('default_transaction_read_only'),
                                     (SELECT count(*) FROM pg_catalog.pg_auth_members m
                                       JOIN pg_catalog.pg_roles r0 ON r0.oid=m.member WHERE r0.rolname=current_user)
                              FROM pg_catalog.pg_roles AS r WHERE r.rolname=current_user""")
            row = cursor.fetchone()
            if row != ("p02_reader", False, False, False, False, False, True, False, False, False, False, "on", 0):
                raise WorkerError("READER_ROLE_PRIVILEGE_CANARY_FAILED")
            cursor.execute("""SELECT pg_catalog.has_table_privilege(current_user, 'public.property_listing', 'SELECT'),
                                     pg_catalog.has_table_privilege(current_user, 'public.property_sale_listing', 'SELECT'),
                                     pg_catalog.has_table_privilege(current_user, 'public.property_rental_listing', 'SELECT'),
                                     pg_catalog.has_table_privilege(current_user, 'public.property_object_listing_link', 'SELECT')""")
            if cursor.fetchone() != (True, True, True, True):
                raise WorkerError("READER_TABLE_GRANTS_CANARY_FAILED")
    # A read-write transaction still cannot create objects: enforce ACLs, not only
    # SET TRANSACTION READ ONLY in the exporter queries.
    try:
        with connection.transaction():
            with connection.cursor() as cursor:
                cursor.execute("SET TRANSACTION READ WRITE")
                cursor.execute("CREATE TABLE public.__p02_privilege_canary_r5 (id integer)")
                raise WorkerError("READER_WRITE_PRIVILEGE_PRESENT")
    except Exception as exc:
        if isinstance(exc, WorkerError):
            raise
        if getattr(exc, "sqlstate", None) != "42501":
            raise WorkerError("READER_WRITE_DENIAL_CANARY_UNEXPECTED") from None
    else:
        raise WorkerError("READER_WRITE_PRIVILEGE_PRESENT")


def _open_reader_connection(connect_factory):
    try:
        return connect_factory()
    except Exception as exc:
        _remember_sqlstate(exc)
        raise WorkerError("POSTGRES_CONNECTION_CANARY_FAILED") from None


def _stdlib_digest() -> str:
    root = Path(sysconfig.get_path("stdlib"))
    digest = hashlib.sha256()
    skip = {"site-packages", "dist-packages", "__pycache__"}
    count = size = 0
    for base, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in skip)
        for name in sorted(files):
            path = Path(base) / name
            if path.is_symlink() or path.suffix in {".pyc", ".pyo"}:
                continue
            try:
                n = path.stat().st_size
                count += 1
                size += n
                relative = path.relative_to(root).as_posix().encode()
                digest.update(len(relative).to_bytes(4, "big"))
                digest.update(relative)
                with path.open("rb") as stream:
                    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                        digest.update(chunk)
            except OSError:
                raise WorkerError("STDLIB_INVENTORY_UNREADABLE") from None
    if count != 820 or size != 19_765_598:
        raise WorkerError("STDLIB_INVENTORY_COUNT_MISMATCH")
    return digest.hexdigest()


def runtime_canary(psycopg_module=None, pq_module=None) -> dict:
    if platform.python_version() != EXPECTED_PYTHON:
        raise WorkerError("PYTHON_VERSION_MISMATCH")
    try:
        binary_hash = hashlib.sha256(Path("/proc/self/exe").read_bytes()).hexdigest()
    except OSError:
        binary_hash = None
    if binary_hash != EXPECTED_PYTHON_SHA256:
        raise WorkerError("PYTHON_BINARY_HASH_MISMATCH")
    if _stdlib_digest() != EXPECTED_STDLIB_SHA256:
        raise WorkerError("PYTHON_STDLIB_HASH_MISMATCH")
    if platform.libc_ver()[0].lower() not in {"glibc", "gnu libc"}:
        raise WorkerError("WORKER_LIBC_MISMATCH")
    if psycopg_module is None:
        try:
            import psycopg as psycopg_module
            from psycopg import pq as pq_module
        except Exception:
            raise WorkerError("PSYCOPG_UNAVAILABLE") from None
    try:
        psycopg_version = importlib.metadata.version("psycopg")
        binary_version = importlib.metadata.version("psycopg-binary")
        pq_version = pq_module.version()
        pq_implementation = pq_module.__impl__
    except Exception:
        raise WorkerError("PSYCOPG_RUNTIME_METADATA_UNAVAILABLE") from None
    if (psycopg_version != EXPECTED_PSYCOPG or binary_version != EXPECTED_PSYCOPG
            or pq_version != EXPECTED_LIBPQ or pq_implementation != "binary"):
        raise WorkerError("PSYCOPG_RUNTIME_PIN_MISMATCH")
    return {"python": EXPECTED_PYTHON, "python_sha256": binary_hash,
            "stdlib_sha256": EXPECTED_STDLIB_SHA256, "psycopg": psycopg_version,
            "psycopg_binary": binary_version, "libpq": pq_version,
            "libc_family": "glibc"}


def _select_records(connection, sql: str, *, timeout_ms: int, cursor_name: str) -> Iterator[bytes]:
    """Execute a SELECT under an explicit read-only transaction; stream bounded rows."""
    with connection.transaction():
        with connection.cursor() as control:
            control.execute("SET TRANSACTION READ ONLY")
            control.execute("SELECT pg_catalog.set_config('statement_timeout', %s, true)", (f"{timeout_ms}ms",))
        with connection.cursor(name=cursor_name) as cursor:
            cursor.execute(sql)
            while True:
                batch = cursor.fetchmany(250)
                if not batch:
                    break
                for item in batch:
                    value = item[0] if isinstance(item, (tuple, list)) else item
                    if not isinstance(value, str):
                        raise WorkerError("DATABASE_ROW_SHAPE_INVALID")
                    yield value.encode("utf-8") + b"\n"


def _schema_rows(connection, sql: str) -> list[bytes]:
    records = list(_select_records(connection, sql, timeout_ms=30_000, cursor_name="p02_r8_schema_guard"))
    if len(records) != len(SCHEMA_FORMATTED_TYPES):
        raise WorkerError("SOURCE_SCHEMA_COUNT_MISMATCH")
    _schema_records(records)
    return records


def build_payload(connection, secret: bytes, schema_sql: str, projection_sql: str,
                  expected_counts: dict[str, int] | None = None) -> tuple[bytes, dict]:
    global CURRENT_EXPORT_SUBSTAGE
    CURRENT_EXPORT_SUBSTAGE = "SOURCE_PREFLIGHT"
    CURRENT_SAFE_METRICS.update({"source_rows": 0, "source_bytes": 0,
                                 "source_counts_by_segment": {}, "candidate_pairs": None})
    if len(secret) != 32:
        raise WorkerError("HMAC_KEY_LENGTH_INVALID")
    counts_expected = expected_counts or EXPECTED_SEGMENT_ROWS
    if set(counts_expected) != set(EXPECTED_SEGMENT_ROWS) or sum(counts_expected.values()) != EXPECTED_ROW_COUNT:
        raise WorkerError("PINNED_SEGMENT_COUNTS_INVALID")
    _schema_rows(connection, schema_sql)
    rows_seen = 0
    raw_bytes = 0
    source_counts: dict[str, int] = {}

    def source() -> Iterator[bytes]:
        nonlocal rows_seen, raw_bytes, source_counts
        for line in _select_records(connection, projection_sql, timeout_ms=2_700_000,
                                    cursor_name="p02_r8_candidate_projection"):
            rows_seen += 1
            raw_bytes += len(line)
            _record_source_metric("source_rows", rows_seen)
            _record_source_metric("source_bytes", raw_bytes)
            if rows_seen > MAX_SOURCE_ROWS:
                raise WorkerError("SOURCE_ROW_LIMIT_EXCEEDED")
            if len(line) > MAX_ROW_BYTES:
                raise WorkerError("RAW_ROW_LIMIT_EXCEEDED")
            if raw_bytes > MAX_JSONL_BYTES:
                raise WorkerError("RAW_STREAM_LIMIT_EXCEEDED")
            yield line

    # Source iteration fully reaches EOF and commits its read-only transaction before
    # _make_export evaluates exact counts and marks search_scope_complete.
    rows = list(_json_lines(source(), MAX_JSONL_BYTES))
    if len(rows) != EXPECTED_ROW_COUNT:
        raise WorkerError("SOURCE_TOTAL_COUNT_MISMATCH")
    counts = _segment_counts(rows)
    source_counts = dict(counts)
    CURRENT_SAFE_METRICS["source_counts_by_segment"] = dict(sorted(source_counts.items()))
    if source_counts != counts_expected:
        raise WorkerError("SOURCE_SEGMENT_COUNTS_MISMATCH")
    for row in rows:
        row["search_scope_complete"] = True
    metrics: dict[str, int] = {}
    document, payload = _build_and_encode_export(rows, secret, metrics)
    if len(payload) > MAX_OUTPUT:
        raise WorkerError("SANITIZED_OUTPUT_LIMIT_EXCEEDED")
    output_rows = len(document["primary_rows"]) + len(document["provisional_singleton_sensitivity_rows"])
    if output_rows > EXPECTED_ROW_COUNT:
        raise WorkerError("SANITIZED_ROW_LIMIT_EXCEEDED")
    metadata = {
        "source_rows": rows_seen,
        "source_bytes": raw_bytes,
        "source_counts_by_segment": dict(sorted(source_counts.items())),
        "candidate_pairs": metrics.get("unique_candidate_pairs", 0),
        "output_rows": output_rows,
        "output_bytes": len(payload),
        "output_sha256": hashlib.sha256(payload).hexdigest(),
        "key_fingerprint_sha256": hashlib.sha256(secret).hexdigest(),
        "search_scope_complete": True,
        "final_holdout_rows_exported": False,
    }
    return payload, metadata


def _atomic_write(directory: Path, name: str, content: bytes) -> None:
    allowed = {"research-export.json", "manifest.json", "canary.json", "worker-failure.json"}
    limit = MAX_FAILURE_DIAGNOSTIC_BYTES if name == "worker-failure.json" else MAX_OUTPUT
    if name not in allowed or len(content) > limit:
        raise WorkerError("OUTPUT_WRITE_BOUNDS_INVALID")
    directory.mkdir(parents=True, exist_ok=True)
    temporary = directory / ("." + name + ".tmp")
    final = directory / name
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        if final.exists():
            raise WorkerError("OUTPUT_ALREADY_EXISTS")
        os.replace(temporary, final)
    except Exception:
        try:
            temporary.unlink()
        except OSError:
            pass
        raise


def run_export(connect_factory, secret: bytes, schema_sql: str, projection_sql: str,
               output_dir: Path, expected_counts: dict[str, int] | None = None) -> dict:
    with connect_factory() as connection:
        payload, metadata = build_payload(connection, secret, schema_sql, projection_sql, expected_counts)
    _persist_output(payload, metadata, output_dir)
    return metadata


def _persist_output(payload: bytes, metadata: dict, output_dir: Path) -> None:
    manifest = json.dumps({"manifest_version": 1, **metadata}, sort_keys=True, separators=(",", ":")).encode()
    _atomic_write(output_dir, "research-export.json", payload)
    _atomic_write(output_dir, "manifest.json", manifest)


def _runtime_run() -> dict:
    global CURRENT_STAGE, CURRENT_SQLSTATE_CLASS, CURRENT_EXPORT_SUBSTAGE
    global CURRENT_EXCEPTION_CLASS, CURRENT_EXPORT_RULE_ID
    CURRENT_SQLSTATE_CLASS = None
    CURRENT_EXPORT_SUBSTAGE = "NOT_APPLICABLE"
    CURRENT_EXCEPTION_CLASS = "NONE"
    CURRENT_EXPORT_RULE_ID = "NONE"
    CURRENT_SAFE_METRICS.update({"source_rows": None, "source_bytes": None,
                                 "source_counts_by_segment": {}, "candidate_pairs": None})
    CURRENT_STAGE = "runtime_canary"
    runtime_canary()
    CURRENT_STAGE = "runtime_inputs"
    try:
        import psycopg
        secret = Path(KEY_PATH).read_bytes()
        schema_sql = Path(SCHEMA_SQL).read_text(encoding="utf-8")
        projection_sql = Path(PROJECTION_SQL).read_text(encoding="utf-8")
    except Exception:
        raise WorkerError("RUNTIME_INPUT_UNAVAILABLE") from None
    try:
        reader_password = Path(DB_PASSWORD_PATH).read_text(encoding="ascii").strip()
    except Exception:
        raise WorkerError("READER_CREDENTIAL_UNAVAILABLE") from None
    if len(reader_password) < 32 or any(ch in reader_password for ch in "\r\n\x00"):
        raise WorkerError("READER_CREDENTIAL_INVALID")
    dsn = "host=127.0.0.1 port=5432 dbname=p02_export user=p02_reader sslmode=disable connect_timeout=5 application_name=p02_r8_export"
    def connect():
        return psycopg.connect(dsn, password=reader_password, autocommit=False)
    contract_sha = os.environ.get("P02_R8_CONTRACT_SHA256", "")
    input_sha = os.environ.get("P02_R8_INPUT_SHA256", "")
    if not re.fullmatch(r"[a-f0-9]{64}", contract_sha) or input_sha != "77056b0a4e148ef9ba78ad3131ecfa7c9907924d9f9af56b7632abafb0c029dc":
        raise WorkerError("WORKER_CONTRACT_ENV_INVALID")
    CURRENT_STAGE = "connection_canary"
    try:
        namespace_id = _network_canary()
        with _open_reader_connection(connect) as canary_connection:
            _verify_reader_privileges(canary_connection)
            with canary_connection.transaction():
                with canary_connection.cursor() as cursor:
                    cursor.execute("SET TRANSACTION READ ONLY")
                    cursor.execute("SELECT current_setting('server_version_num')")
                    version_num = int(cursor.fetchone()[0])
            if version_num != 170011:
                raise WorkerError("POSTGRES_SERVER_VERSION_MISMATCH")
            canary = {"status": "CANARY_PASS", "contract_sha256": contract_sha,
                      "input_sha256": input_sha, "server_version_num": version_num,
                      "python_sha256": EXPECTED_PYTHON_SHA256, "psycopg": EXPECTED_PSYCOPG,
                      "network_namespace": namespace_id,
                      "read_only_role": "p02_reader", "network_claim": "loopback_shared_namespace_only"}
            _atomic_write(Path(OUTPUT_DIR), "canary.json", json.dumps(canary, sort_keys=True, separators=(",", ":")).encode())
            authorization_path = Path(OUTPUT_DIR) / "authorize-export.json"
            CURRENT_STAGE = "export_authorization"
            deadline = time.monotonic() + 2700
            while time.monotonic() < deadline and not authorization_path.exists():
                time.sleep(0.25)
            if not authorization_path.is_file():
                raise WorkerError("EXPORT_GATE_TIMEOUT")
            try:
                authorization = json.loads(authorization_path.read_text(encoding="utf-8"))
            except Exception:
                raise WorkerError("EXPORT_GATE_INVALID") from None
            if authorization != {"contract_sha256": contract_sha, "input_sha256": input_sha, "authorize": True}:
                raise WorkerError("EXPORT_GATE_INVALID")
            CURRENT_STAGE = "build_payload"
            payload, metadata = build_payload(canary_connection, secret, schema_sql, projection_sql)
            CURRENT_STAGE = "persist_output"
            CURRENT_EXPORT_SUBSTAGE = "PERSIST_OUTPUT"
            _persist_output(payload, metadata, Path(OUTPUT_DIR))
            return metadata
    except WorkerError:
        raise
    except Exception as exc:
        _remember_sqlstate(exc)
        raise WorkerError("POSTGRES_CONNECTION_CANARY_FAILED") from None
    return metadata


def main(argv: list[str] | None = None) -> int:
    global CURRENT_STAGE, CURRENT_SQLSTATE_CLASS
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--run", action="store_true")
    mode.add_argument("--canary-only", action="store_true")
    args = parser.parse_args(argv)
    CURRENT_STAGE = "runtime_canary"
    CURRENT_SQLSTATE_CLASS = None
    try:
        if args.canary_only:
            result = runtime_canary()
        else:
            result = _runtime_run()
        # Only bounded, closed operational metadata is emitted; no row or key bytes.
        print(json.dumps({"status": "EXPORT_WORKER_COMPLETE", **result}, sort_keys=True))
        return 0
    except WorkerError as exc:
        code = _safe_worker_code(str(exc))
        try:
            if args.run:
                _write_failure_diagnostic(code)
        except Exception:
            pass
        print(json.dumps({"status": "FAILED", "code": code}, sort_keys=True), file=sys.stderr)
        return 2
    except Exception:
        code = "WORKER_RUNTIME_FAILED"
        try:
            if args.run:
                _write_failure_diagnostic(code)
        except Exception:
            pass
        print(json.dumps({"status": "FAILED", "code": code}, sort_keys=True), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
