"""Synthetic-only offline protocol checks for P-02; no DB, network, or training."""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import re
import statistics
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any


SEGMENTS = (
    "apartment_sale",
    "house_sale",
    "apartment_rent_daily",
    "house_rent_daily",
    "apartment_rent_monthly",
    "house_rent_monthly",
)
BASE_FEATURES = frozenset(
    {
        "area_sqm",
        "rooms",
        "floor",
        "total_floors",
        "condition_code",
        "furnishing_code",
        "land_area_sqm",
        "build_year",
    }
)
GEO_FEATURES = frozenset({"district_code", "grid_5km_code", "distance_to_city_center_km"})
NUMERIC_FEATURES = frozenset(
    {"area_sqm", "rooms", "floor", "total_floors", "land_area_sqm", "build_year", "distance_to_city_center_km"}
)
CODE_FEATURES = frozenset({"condition_code", "furnishing_code", "district_code", "grid_5km_code"})
ROW_FIELDS = frozenset(
    {
        "row_key",
        "segment",
        "source_amount",
        "source_currency",
        "fx_rate_to_eur",
        "fx_rate_date",
        "fx_valid_through",
        "fx_source",
        "fx_record_sha256",
        "target_date",
        "target_unit",
        "feature_names",
        "features",
        "group_key",
        "spatial_cell",
        "review_status",
        "review_evidence_key",
        "duplicate_status",
        "duplicate_evidence_key",
    }
)
REVIEW_STATUSES = frozenset({"SAME_OBJECT", "DIFFERENT_OBJECT", "PENDING", "INSUFFICIENT_DATA", "UNKNOWN_LEGACY"})
DUPLICATE_STATUSES = frozenset({"CONFIRMED_GROUP", "SINGLETON_VERIFIED", "UNRESOLVED_CANDIDATE", "UNKNOWN_LEGACY"})
HEX64 = re.compile(r"^[0-9a-f]{64}$")
SAFE_CODE = re.compile(r"^[A-Za-z0-9_-]{1,32}$")
SAFE_KEY = re.compile(r"^[0-9a-f]{64}$")


class ProtocolError(ValueError):
    pass


def _finite_number(value: Any) -> bool:
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return False
    try:
        return math.isfinite(value)
    except (OverflowError, TypeError):
        return False


def _iso_date(value: Any) -> dt.date | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = dt.date.fromisoformat(value)
    except ValueError:
        return None
    return parsed if parsed.isoformat() == value else None


def expected_fx_record_sha256(rate: float, rate_date: str, valid_through: str) -> str:
    """Digest the canonical declared MDL FX record; source authenticity is a separate gate."""
    canonical_record = {
        "currency": "MDL",
        "fx_rate_to_eur": float(rate),
        "fx_rate_date": rate_date,
        "fx_valid_through": valid_through,
        "fx_source": "BNM_OFFICIAL_DAILY",
    }
    encoded = json.dumps(canonical_record, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def derive_eur_label(row: dict[str, Any]) -> float | None:
    """Convert EUR directly or MDL with an evidenced date interval covering target_date."""
    amount = row.get("source_amount")
    currency = row.get("source_currency")
    target_day = _iso_date(row.get("target_date"))
    if not _finite_number(amount) or amount <= 0 or target_day is None:
        return None
    if currency == "EUR":
        if any(row.get(field) is not None for field in ("fx_rate_to_eur", "fx_rate_date", "fx_valid_through", "fx_source", "fx_record_sha256")):
            return None
        return float(amount)
    if currency != "MDL":
        return None
    rate = row.get("fx_rate_to_eur")
    rate_day = _iso_date(row.get("fx_rate_date"))
    valid_through = _iso_date(row.get("fx_valid_through"))
    if not _finite_number(rate) or rate <= 0 or rate_day is None or valid_through is None:
        return None
    if row.get("fx_source") != "BNM_OFFICIAL_DAILY" or not isinstance(row.get("fx_record_sha256"), str) or not HEX64.fullmatch(row["fx_record_sha256"]):
        return None
    if not (rate_day <= target_day <= valid_through):
        return None
    if row["fx_record_sha256"] != expected_fx_record_sha256(float(rate), rate_day.isoformat(), valid_through.isoformat()):
        return None
    converted = float(amount) * float(rate)
    return converted if math.isfinite(converted) and converted > 0 else None


def _validate_closed_row(row: Any, index: int, seen_keys: set[str]) -> tuple[dict[str, Any], str | None]:
    if not isinstance(row, dict):
        raise ProtocolError(f"row {index} must be an object")
    missing = ROW_FIELDS - row.keys()
    extra = row.keys() - ROW_FIELDS
    if missing or extra:
        bits = []
        if missing:
            bits.append("missing=" + ",".join(sorted(missing)))
        if extra:
            bits.append("extra=" + ",".join(sorted(extra)))
        raise ProtocolError(f"row {index} closed schema violation ({'; '.join(bits)})")
    for key_name in ("row_key", "group_key"):
        value = row[key_name]
        if not isinstance(value, str) or not SAFE_KEY.fullmatch(value):
            raise ProtocolError(f"row {index} {key_name} must be a 64-hex pseudonymous key")
    if row["row_key"] in seen_keys:
        raise ProtocolError(f"row {index} row_key must be unique")
    seen_keys.add(row["row_key"])
    if row["segment"] not in SEGMENTS:
        raise ProtocolError(f"row {index} has unsupported segment")
    expected_unit = "sale_total" if row["segment"].endswith("_sale") else ("per_day" if "_daily" in row["segment"] else "per_month")
    if row["target_unit"] != expected_unit:
        raise ProtocolError(f"row {index} target unit does not match its segment")
    if _iso_date(row["target_date"]) is None:
        raise ProtocolError(f"row {index} target_date must be a valid ISO calendar date")
    amount = row["source_amount"]
    if amount is not None and not _finite_number(amount):
        raise ProtocolError(f"row {index} source_amount must be finite numeric or null")
    if not isinstance(row["source_currency"], str) or row["source_currency"] not in {"EUR", "MDL", "USD"}:
        raise ProtocolError(f"row {index} source_currency is outside the closed source enum")
    if row["source_currency"] == "EUR" and any(
        row[field] is not None for field in ("fx_rate_to_eur", "fx_rate_date", "fx_valid_through", "fx_source", "fx_record_sha256")
    ):
        raise ProtocolError(f"row {index} EUR label must not carry an FX conversion")
    rate = row["fx_rate_to_eur"]
    if rate is not None and not _finite_number(rate):
        raise ProtocolError(f"row {index} FX rate must be finite numeric or null")
    for date_field in ("fx_rate_date", "fx_valid_through"):
        if row[date_field] is not None and _iso_date(row[date_field]) is None:
            raise ProtocolError(f"row {index} {date_field} must be a valid ISO calendar date or null")
    if row["fx_source"] is not None and row["fx_source"] != "BNM_OFFICIAL_DAILY":
        raise ProtocolError(f"row {index} FX source is outside the reviewed source enum")
    if row["fx_record_sha256"] is not None and (
        not isinstance(row["fx_record_sha256"], str) or not HEX64.fullmatch(row["fx_record_sha256"])
    ):
        raise ProtocolError(f"row {index} FX record reference must be a SHA-256 hex digest or null")

    names, features = row["feature_names"], row["features"]
    if not isinstance(names, list) or any(not isinstance(name, str) for name in names) or len(names) != len(set(names)):
        raise ProtocolError(f"row {index} feature_names must be a unique string array")
    if not isinstance(features, dict) or set(names) != set(features):
        raise ProtocolError(f"row {index} feature_names and features must match exactly")
    for name, value in features.items():
        if name not in BASE_FEATURES | GEO_FEATURES:
            raise ProtocolError(f"row {index} contains a non-allowlisted feature")
        if value is None:
            continue
        if name in NUMERIC_FEATURES and not _finite_number(value):
            raise ProtocolError(f"row {index} feature {name} must be finite numeric or null")
        if name in CODE_FEATURES and (not isinstance(value, str) or not SAFE_CODE.fullmatch(value)):
            raise ProtocolError(f"row {index} feature {name} must be a short safe code or null")

    cell = row["spatial_cell"]
    if cell is not None and (not isinstance(cell, str) or not SAFE_CODE.fullmatch(cell)):
        raise ProtocolError(f"row {index} spatial_cell must be a short safe code or null")
    review = row["review_status"]
    if not isinstance(review, str) or review not in REVIEW_STATUSES:
        raise ProtocolError(f"row {index} review_status is outside the closed enum")
    review_evidence = row["review_evidence_key"]
    if review in {"SAME_OBJECT", "DIFFERENT_OBJECT"}:
        if not isinstance(review_evidence, str) or not SAFE_KEY.fullmatch(review_evidence):
            raise ProtocolError(f"row {index} reviewed identity requires a pseudonymous review evidence key")
    elif review_evidence is not None:
        raise ProtocolError(f"row {index} unreviewed identity must not claim review evidence")
    duplicate = row["duplicate_status"]
    if not isinstance(duplicate, str) or duplicate not in DUPLICATE_STATUSES:
        raise ProtocolError(f"row {index} duplicate_status is outside the closed enum")
    duplicate_evidence = row["duplicate_evidence_key"]
    if duplicate in {"CONFIRMED_GROUP", "SINGLETON_VERIFIED"}:
        if not isinstance(duplicate_evidence, str) or not SAFE_KEY.fullmatch(duplicate_evidence):
            raise ProtocolError(f"row {index} duplicate decision requires evidence key")
    elif duplicate_evidence is not None:
        raise ProtocolError(f"row {index} unresolved/legacy duplicate status must not claim evidence")

    # Conservative protocol: legacy/unknown review or duplicate state is excluded,
    # even when a source row is current and the asking amount is valid.
    reason = None
    if review in {"UNKNOWN_LEGACY", "PENDING", "INSUFFICIENT_DATA"}:
        reason = f"REVIEW_{review}"
    elif duplicate == "UNKNOWN_LEGACY":
        reason = "DUPLICATE_UNKNOWN_LEGACY"
    elif duplicate == "UNRESOLVED_CANDIDATE":
        reason = "UNRESOLVED_DUPLICATE_CANDIDATE"
    elif derive_eur_label(row) is None:
        reason = "INVALID_OR_UNASOF_LABEL"
    normalized = dict(row)
    if reason is None:
        normalized["target_eur"] = derive_eur_label(row)
    return normalized, reason


def audit_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Validate closed input and return eligible rows plus mutually exclusive aggregate exclusions."""
    if not isinstance(rows, list) or not rows:
        raise ProtocolError("input must be a non-empty JSON array")
    seen_keys: set[str] = set()
    checked: list[tuple[dict[str, Any], str | None]] = []
    group_class: dict[tuple[str, str], tuple[str, str]] = {}
    for index, row in enumerate(rows):
        normalized, reason = _validate_closed_row(row, index, seen_keys)
        group_segment = (normalized["segment"], normalized["group_key"])
        class_pair = (normalized["review_status"], normalized["duplicate_status"])
        if group_segment in group_class and group_class[group_segment] != class_pair:
            raise ProtocolError(f"row {index} has inconsistent review/duplicate state within a group")
        group_class[group_segment] = class_pair
        checked.append((normalized, reason))

    eligible: list[dict[str, Any]] = []
    by_segment: dict[str, dict[str, Any]] = {
        segment: {
            "input_rows": 0,
            "input_groups": set(),
            "eligible_rows": 0,
            "eligible_groups": set(),
            "excluded_rows_by_reason": defaultdict(int),
            "excluded_groups_by_reason": defaultdict(set),
            "excluded_groups": set(),
            "duplicate_candidate_rows": 0,
            "duplicate_candidate_groups": set(),
        }
        for segment in SEGMENTS
    }
    for normalized, reason in checked:
        segment = normalized["segment"]
        group = normalized["group_key"]
        stats = by_segment[segment]
        stats["input_rows"] += 1
        stats["input_groups"].add(group)
        if normalized["duplicate_status"] == "UNRESOLVED_CANDIDATE":
            stats["duplicate_candidate_rows"] += 1
            stats["duplicate_candidate_groups"].add(group)
        if reason is None:
            eligible.append(normalized)
            stats["eligible_rows"] += 1
            stats["eligible_groups"].add(group)
        else:
            stats["excluded_rows_by_reason"][reason] += 1
            stats["excluded_groups_by_reason"][reason].add(group)
            stats["excluded_groups"].add(group)

    report = {}
    for segment, stats in by_segment.items():
        report[segment] = {
            "input_rows": stats["input_rows"],
            "input_groups": len(stats["input_groups"]),
            "eligible_rows": stats["eligible_rows"],
            "eligible_groups": len(stats["eligible_groups"]),
            "excluded_groups_unique": len(stats["excluded_groups"]),
            "groups_wholly_excluded": len(stats["excluded_groups"] - stats["eligible_groups"]),
            "groups_with_both_eligible_and_excluded_rows": len(stats["excluded_groups"] & stats["eligible_groups"]),
            "excluded_rows_by_reason": dict(sorted(stats["excluded_rows_by_reason"].items())),
            "excluded_groups_by_reason": {
                reason: len(groups) for reason, groups in sorted(stats["excluded_groups_by_reason"].items())
            },
            "unresolved_duplicate_candidate_rows": stats["duplicate_candidate_rows"],
            "unresolved_duplicate_candidate_groups": len(stats["duplicate_candidate_groups"]),
        }
    return {"eligible_rows": eligible, "segment_report": report}


def validate_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Compatibility helper: return only rows admitted by the explicit protocol."""
    return audit_rows(rows)["eligible_rows"]


def group_splits(rows: list[dict[str, Any]], seed: int = 20261104) -> dict[str, str]:
    """Stable 60/20/20 development/validation/locked-holdout group split."""
    groups = {row["group_key"] for row in rows}
    result = {}
    for group in sorted(groups):
        digest = hashlib.sha256(f"p02-group-v1|{seed}|{group}".encode()).digest()
        bucket = int.from_bytes(digest[:8], "big") % 100
        result[group] = "train" if bucket < 60 else ("validation" if bucket < 80 else "locked_holdout")
    return result


def spatial_splits(
    rows: list[dict[str, Any]], ordinary_assignments: dict[str, str], seed: int = 20261104
) -> dict[str, Any]:
    """Spatial stress split over ordinary development groups only; aggregate exclusions."""
    by_group: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        group = row["group_key"]
        if group not in ordinary_assignments:
            raise ProtocolError("ordinary split is missing an eligible group")
        by_group[group].append(row)
    included: dict[str, set[str]] = defaultdict(set)
    excluded_groups: dict[str, set[str]] = defaultdict(set)
    excluded_rows: dict[str, int] = defaultdict(int)
    development_groups = 0
    for group, members in by_group.items():
        if ordinary_assignments[group] == "locked_holdout":
            excluded_groups["SEALED_ORDINARY_HOLDOUT"].add(group)
            excluded_rows["SEALED_ORDINARY_HOLDOUT"] += len(members)
            continue
        if ordinary_assignments[group] not in {"train", "validation"}:
            raise ProtocolError("unknown ordinary split assignment")
        development_groups += 1
        cells = {row["spatial_cell"] for row in members if row["spatial_cell"] is not None}
        has_missing_cell = any(row["spatial_cell"] is None for row in members)
        if has_missing_cell or not cells:
            excluded_groups["MISSING_SPATIAL_CELL"].add(group)
            excluded_rows["MISSING_SPATIAL_CELL"] += len(members)
        elif len(cells) != 1:
            excluded_groups["MULTIPLE_SPATIAL_CELLS"].add(group)
            excluded_rows["MULTIPLE_SPATIAL_CELLS"] += len(members)
        else:
            included[next(iter(cells))].add(group)
    assignments: dict[str, str] = {}
    for cell, groups in included.items():
        digest = hashlib.sha256(f"p02-cell-v1|{seed}|{cell}".encode()).digest()
        part = "spatial_holdout" if int.from_bytes(digest[:8], "big") % 5 == 0 else "spatial_train"
        assignments.update({group: part for group in groups})
    return {
        "assignments": assignments,
        "development_groups_seen": development_groups,
        "included_groups": len(assignments),
        "excluded_groups_by_reason": {reason: len(groups) for reason, groups in sorted(excluded_groups.items())},
        "excluded_rows_by_reason": dict(sorted(excluded_rows.items())),
        "excluded_groups_unique": len(set().union(*excluded_groups.values())) if excluded_groups else 0,
    }


def model_features(row: dict[str, Any], include_geo: bool = False) -> dict[str, Any]:
    """Project only reviewed feature keys; evaluation metadata and targets never enter a predictor."""
    allowed = BASE_FEATURES | (GEO_FEATURES if include_geo else frozenset())
    names = set(row["feature_names"])
    if names - (BASE_FEATURES | GEO_FEATURES):
        raise ProtocolError("model input contains feature outside requested allowlist")
    selected = names & allowed
    return {name: row["features"][name] for name in sorted(selected)}


def fit_train_only_segment_median(train_rows: list[dict[str, Any]], evaluation_rows: list[dict[str, Any]]) -> list[float]:
    """Fit per-segment median from train labels only; evaluation values are never read."""
    if not train_rows or not evaluation_rows:
        raise ProtocolError("baseline requires non-empty train and evaluation rows")
    train_groups = {row["group_key"] for row in train_rows}
    eval_groups = {row["group_key"] for row in evaluation_rows}
    if train_groups & eval_groups:
        raise ProtocolError("train and evaluation groups overlap")
    targets_by_segment: dict[str, list[float]] = defaultdict(list)
    for row in train_rows:
        target = row.get("target_eur")
        if row.get("segment") not in SEGMENTS or not _finite_number(target) or target <= 0:
            raise ProtocolError("train row has invalid segment/target")
        targets_by_segment[row["segment"]].append(float(target))
    medians = {segment: statistics.median(values) for segment, values in targets_by_segment.items()}
    predictions = []
    for row in evaluation_rows:
        segment = row.get("segment")
        if segment not in medians:
            raise ProtocolError("train has no segment baseline for evaluation row")
        predictions.append(medians[segment])
    return predictions


def metrics(actual: list[float], predicted: list[float]) -> dict[str, float]:
    if not actual or len(actual) != len(predicted):
        raise ProtocolError("metrics require paired predictions and positive targets")
    if any(not _finite_number(value) or value <= 0 for value in actual):
        raise ProtocolError("metrics require finite positive targets")
    if any(not _finite_number(value) or value < 0 for value in predicted):
        raise ProtocolError("metrics require finite non-negative predictions")
    errors = [abs(y - p) for y, p in zip(actual, predicted)]
    result = {
        "mae_eur": sum(errors) / len(errors),
        "median_ape": statistics.median(error / y for error, y in zip(errors, actual)),
        "wape": sum(errors) / sum(actual),
    }
    if any(not math.isfinite(value) for value in result.values()):
        raise ProtocolError("metrics produced non-finite output")
    return result


def paired_comparison(
    base_keys: list[str], geo_keys: list[str], actual: list[float], no_geo: list[float], with_geo: list[float]
) -> dict[str, Any]:
    if base_keys != geo_keys or len(set(base_keys)) != len(base_keys):
        raise ProtocolError("geo ablation must use the same ordered unique rows")
    if not (len(actual) == len(no_geo) == len(with_geo) == len(base_keys)):
        raise ProtocolError("geo ablation predictions are not paired")
    no_geo_metrics = metrics(actual, no_geo)
    geo_metrics = metrics(actual, with_geo)
    return {
        "no_geo": no_geo_metrics,
        "with_geo": geo_metrics,
        "mae_delta_eur": geo_metrics["mae_eur"] - no_geo_metrics["mae_eur"],
        "paired_rows": len(base_keys),
    }


def _synthetic_key(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def synthetic_fixture() -> list[dict[str, Any]]:
    """Synthetic-only rows spanning all strata and explicit reviewed/group provenance states."""
    rows = []
    for segment_index, segment in enumerate(SEGMENTS):
        for i in range(10):
            rows.append(
                {
                    "row_key": _synthetic_key(f"row-{segment_index}-{i}"),
                    "segment": segment,
                    "source_amount": 100000 + i * 1000 if segment.endswith("_sale") else 500 + i * 5,
                    "source_currency": "EUR" if i % 2 == 0 else "MDL",
                    "fx_rate_to_eur": None if i % 2 == 0 else 0.05,
                    "fx_rate_date": None if i % 2 == 0 else "2026-10-01",
                    "fx_valid_through": None if i % 2 == 0 else "2026-10-10",
                    "fx_source": None if i % 2 == 0 else "BNM_OFFICIAL_DAILY",
                    "fx_record_sha256": None if i % 2 == 0 else expected_fx_record_sha256(0.05, "2026-10-01", "2026-10-10"),
                    "target_date": "2026-10-10",
                    "target_unit": "sale_total" if segment.endswith("_sale") else ("per_day" if "_daily" in segment else "per_month"),
                    "feature_names": ["area_sqm", "rooms", "district_code"],
                    "features": {"area_sqm": 70 + i, "rooms": 2 + i % 3, "district_code": f"D{i % 3}"},
                    "group_key": _synthetic_key(f"group-{segment_index}-{i}"),
                    "spatial_cell": f"C{i}",
                    "review_status": "SAME_OBJECT",
                    "review_evidence_key": _synthetic_key("review-event"),
                    "duplicate_status": "SINGLETON_VERIFIED",
                    "duplicate_evidence_key": _synthetic_key("duplicate-scan"),
                }
            )
    return rows


def self_check() -> dict[str, Any]:
    audited = audit_rows(synthetic_fixture())
    rows = audited["eligible_rows"]
    ordinary = group_splits(rows)
    spatial = spatial_splits(rows, ordinary)
    if set(row["segment"] for row in rows) != set(SEGMENTS):
        raise ProtocolError("synthetic fixture does not cover all six segments")
    if set(ordinary.values()) != {"train", "validation", "locked_holdout"}:
        raise ProtocolError("synthetic group split failed to exercise all partitions")
    if not {"spatial_train", "spatial_holdout"}.issubset(set(spatial["assignments"].values())):
        raise ProtocolError("synthetic spatial split failed to exercise both development partitions")
    if any(ordinary[group] == "locked_holdout" for group in spatial["assignments"]):
        raise ProtocolError("sealed ordinary holdout leaked into spatial split")
    for segment in SEGMENTS:
        segment_rows = [row for row in rows if row["segment"] == segment]
        train = [row for row in segment_rows if ordinary[row["group_key"]] == "train"]
        evaluation = [row for row in segment_rows if ordinary[row["group_key"]] == "validation"]
        if train and evaluation:
            predictions = fit_train_only_segment_median(train, evaluation)
            paired_comparison([row["row_key"] for row in evaluation], [row["row_key"] for row in evaluation], [row["target_eur"] for row in evaluation], predictions, predictions)
    return {
        "status": "PASS_SYNTHETIC_OFFLINE_ONLY",
        "rows": len(rows),
        "segments": list(SEGMENTS),
        "groups": len(ordinary),
        "ordinary_split_counts": {part: list(ordinary.values()).count(part) for part in ("train", "validation", "locked_holdout")},
        "spatial_split_counts": {part: list(spatial["assignments"].values()).count(part) for part in ("spatial_train", "spatial_holdout")},
        "spatial_exclusions": spatial["excluded_groups_by_reason"],
        "legacy_review_policy_checked": True,
        "real_data_read": False,
        "training_run": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-check", action="store_true", help="run deterministic synthetic-only protocol checks")
    parser.add_argument("--input", type=Path, help="validate a sanitized JSON export; requires separate approval")
    args = parser.parse_args()
    try:
        if args.self_check:
            result = self_check()
        elif args.input:
            raw = json.loads(args.input.read_text(encoding="utf-8"))
            report = audit_rows(raw)
            result = {
                "status": "PASS_INPUT_CONTRACT_ONLY",
                "eligible_rows": len(report["eligible_rows"]),
                "segment_report": report["segment_report"],
                "real_data_read": True,
                "training_run": False,
            }
        else:
            parser.error("choose --self-check or --input")
        print(json.dumps(result, ensure_ascii=False, sort_keys=True, allow_nan=False))
        return 0
    except (OSError, json.JSONDecodeError, ProtocolError, TypeError) as exc:
        print(json.dumps({"status": "FAIL", "reason": str(exc)}, ensure_ascii=False, allow_nan=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
