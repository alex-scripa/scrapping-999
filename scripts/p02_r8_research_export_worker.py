"""Synthetic-only entrypoint for the closed R8 worker; runtime mode remains disabled pending pin/review/grant."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from typing import Iterable, Iterator

try:
    from scripts.p02_r8_research_export import (
        build_research_export,
        canonical_json,
        synthetic_fixture,
        validate_research_export,
    )
except ModuleNotFoundError:
    # In the future isolated image, the four pinned Python files are mounted flat at /runner.
    from p02_r8_research_export import (
        build_research_export,
        canonical_json,
        synthetic_fixture,
        validate_research_export,
    )


EXPECTED_SEGMENT_ROWS = {
    "apartment_sale": 42541,
    "apartment_rent_daily": 3203,
    "apartment_rent_monthly": 16463,
    "house_sale": 11009,
    "house_rent_daily": 230,
    "house_rent_monthly": 1252,
}
EXPECTED_ROW_COUNT = sum(EXPECTED_SEGMENT_ROWS.values())
MAX_RAW_JSONL_BYTES = 1024**3
MAX_ROW_JSON_BYTES = 256 * 1024
MAX_OUTPUT_BYTES = 64 * 1024**2
MAX_OUTPUT_ROWS = EXPECTED_ROW_COUNT

SQL_ROW_FIELDS = frozenset({
    "listing_id_internal", "source_internal", "source_listing_id_internal", "property_type", "offer_type",
    "listing_source_amount", "listing_source_currency", "has_sale_row", "sale_amount", "sale_currency",
    "has_rental_row", "rental_amount", "rental_currency", "rental_period_type", "linked_object_id_internal",
    "country_internal", "region_internal", "city_internal", "locality_internal", "district_internal",
    "street_internal", "street_number_internal", "total_area_m2", "rooms", "floor", "floors_total",
    "land_area_m2", "construction_year", "latitude_internal", "longitude_internal", "location_precision",
})

SCHEMA_FORMATTED_TYPES = {
    ("property_listing", "id"): "bigint",
    ("property_listing", "source"): "character varying(30)",
    ("property_listing", "source_listing_id"): "character varying(100)",
    ("property_listing", "property_type"): "character varying(20)",
    ("property_listing", "offer_type"): "character varying(20)",
    ("property_listing", "source_price_amount"): "numeric(14,2)",
    ("property_listing", "source_currency"): "character varying(3)",
    ("property_listing", "country"): "character varying(100)",
    ("property_listing", "region"): "character varying(150)",
    ("property_listing", "city"): "character varying(150)",
    ("property_listing", "locality"): "character varying(150)",
    ("property_listing", "district"): "character varying(150)",
    ("property_listing", "street"): "character varying(200)",
    ("property_listing", "street_number"): "character varying(50)",
    ("property_listing", "total_area_m2"): "numeric(12,2)",
    ("property_listing", "rooms"): "integer",
    ("property_listing", "floor"): "integer",
    ("property_listing", "floors_total"): "integer",
    ("property_listing", "land_area_m2"): "numeric(14,2)",
    ("property_listing", "construction_year"): "integer",
    ("property_listing", "latitude"): "numeric(10,7)",
    ("property_listing", "longitude"): "numeric(10,7)",
    ("property_listing", "location_precision"): "character varying(20)",
    ("property_sale_listing", "listing_id"): "bigint",
    ("property_sale_listing", "sale_price"): "numeric(14,2)",
    ("property_sale_listing", "currency"): "character varying(3)",
    ("property_rental_listing", "listing_id"): "bigint",
    ("property_rental_listing", "rent_amount"): "numeric(14,2)",
    ("property_rental_listing", "currency"): "character varying(3)",
    ("property_rental_listing", "rental_period_type"): "character varying(20)",
    ("property_object_listing_link", "listing_id"): "bigint",
    ("property_object_listing_link", "object_id"): "bigint",
}


class WorkerError(RuntimeError):
    """Safe worker error; never contains a row, SQL fragment, or raw DB message."""


def _json_lines(lines: Iterable[bytes], max_bytes: int) -> Iterator[dict]:
    total_bytes = 0
    for raw_line in lines:
        if not isinstance(raw_line, bytes):
            raise WorkerError("INVALID_SOURCE_STREAM")
        total_bytes += len(raw_line)
        if total_bytes > max_bytes:
            raise WorkerError("RAW_STREAM_LIMIT_EXCEEDED")
        if len(raw_line) > MAX_ROW_JSON_BYTES:
            raise WorkerError("RAW_ROW_LIMIT_EXCEEDED")
        if not raw_line.endswith(b"\n"):
            raise WorkerError("TRUNCATED_SOURCE_STREAM")
        try:
            item = json.loads(raw_line)
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise WorkerError("INVALID_SOURCE_JSON") from None
        if not isinstance(item, dict) or set(item) != SQL_ROW_FIELDS:
            raise WorkerError("SOURCE_ROW_SCHEMA_MISMATCH")
        yield item


def _schema_records(lines: Iterable[bytes]) -> None:
    seen: dict[tuple[str, str], str | None] = {}
    for raw_line in lines:
        if not isinstance(raw_line, bytes) or len(raw_line) > 4096 or not raw_line.endswith(b"\n"):
            raise WorkerError("SCHEMA_STREAM_INVALID")
        try:
            row = json.loads(raw_line)
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise WorkerError("SCHEMA_STREAM_INVALID") from None
        if not isinstance(row, dict) or set(row) != {"table_name", "column_name", "formatted_type"}:
            raise WorkerError("SCHEMA_RECORD_INVALID")
        if not isinstance(row["table_name"], str) or not isinstance(row["column_name"], str):
            raise WorkerError("SCHEMA_RECORD_INVALID")
        key = (row["table_name"], row["column_name"])
        if key in seen or key not in SCHEMA_FORMATTED_TYPES:
            raise WorkerError("SCHEMA_RECORD_INVALID")
        value = row["formatted_type"]
        if value is not None and not isinstance(value, str):
            raise WorkerError("SCHEMA_RECORD_INVALID")
        seen[key] = value
    if seen != SCHEMA_FORMATTED_TYPES:
        raise WorkerError("SOURCE_SCHEMA_MISMATCH")


def _segment_counts(rows: list[dict]) -> Counter:
    names = {
        ("APARTMENT", "SALE"): "apartment_sale",
        ("APARTMENT", "RENT_DAILY"): "apartment_rent_daily",
        ("APARTMENT", "RENT_MONTHLY"): "apartment_rent_monthly",
        ("HOUSE", "SALE"): "house_sale",
        ("HOUSE", "RENT_DAILY"): "house_rent_daily",
        ("HOUSE", "RENT_MONTHLY"): "house_rent_monthly",
    }
    counts = Counter()
    for row in rows:
        segment = names.get((row.get("property_type"), row.get("offer_type")))
        if segment is None:
            raise WorkerError("SOURCE_SEGMENT_MISMATCH")
        counts[segment] += 1
    return counts


def _make_export(source_lines: Iterable[bytes], secret: bytes, expected_counts: dict[str, int]) -> bytes:
    # search_scope_complete is an adapter assertion made only after psql fully exits 0
    # and the exact six-segment counts match the pinned R8 profile.
    rows = list(_json_lines(source_lines, MAX_RAW_JSONL_BYTES))
    if len(rows) > MAX_OUTPUT_ROWS or _segment_counts(rows) != expected_counts:
        raise WorkerError("SOURCE_SNAPSHOT_COUNTS_MISMATCH")
    for row in rows:
        row["search_scope_complete"] = True
    try:
        document = build_research_export(rows, secret)
        validate_research_export(document)
        payload = canonical_json(document)
    except Exception:
        raise WorkerError("EXPORT_VALIDATION_FAILED") from None
    if len(payload) > MAX_OUTPUT_BYTES:
        raise WorkerError("SANITIZED_OUTPUT_LIMIT_EXCEEDED")
    materialized = document["primary_rows"] + document["provisional_singleton_sensitivity_rows"]
    if len(materialized) > MAX_OUTPUT_ROWS:
        raise WorkerError("SANITIZED_ROW_LIMIT_EXCEEDED")
    return payload


def _fixture_jsonl() -> list[bytes]:
    result = []
    for fixture_row in synthetic_fixture():
        row = {field: fixture_row.get(field) for field in SQL_ROW_FIELDS}
        result.append(json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8") + b"\n")
    return result


def self_check() -> dict:
    schema_lines = [
        json.dumps({"table_name": table, "column_name": column, "formatted_type": value}, sort_keys=True).encode() + b"\n"
        for (table, column), value in sorted(SCHEMA_FORMATTED_TYPES.items())
    ]
    _schema_records(schema_lines)
    test_rows = list(_json_lines(_fixture_jsonl(), MAX_RAW_JSONL_BYTES))
    counts = dict(_segment_counts(test_rows))
    payload = _make_export(
        _fixture_jsonl(), b"synthetic-only-secret-key", counts,
    )
    document = json.loads(payload)
    validate_research_export(document)
    if b"Stefan cel Mare" in payload or b"listing_id_internal" in payload:
        raise WorkerError("SYNTHETIC_PRIVACY_ASSERTION_FAILED")
    return {
        "status": "PASS_SYNTHETIC_OFFLINE_ONLY",
        "synthetic_source_rows": len(test_rows),
        "schema_columns_checked": len(schema_lines),
        "primary_rows": len(document["primary_rows"]),
        "sensitivity_rows": len(document["provisional_singleton_sensitivity_rows"]),
        "output_sha256": hashlib.sha256(payload).hexdigest(),
        "database_or_docker": False,
        "real_data": False,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-check", action="store_true", help="exercise the full worker entrypoint on synthetic rows only")
    args = parser.parse_args(argv)
    try:
        if not args.self_check:
            parser.error("runtime mode is disabled until the combined image is pinned, independently reviewed, and granted")
        print(json.dumps(self_check(), sort_keys=True))
        return 0
    except WorkerError as exc:
        print(json.dumps({"status": "FAIL", "code": str(exc)}, sort_keys=True), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
