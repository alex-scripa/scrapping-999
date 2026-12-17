"""Pure offline/synthetic R8 research export rules. No database or file input is supported."""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import math
import re
import sys
import unicodedata
from itertools import combinations, product
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from typing import Any


SEGMENT_MAP = {
    ("APARTMENT", "SALE"): ("apartment_sale", "sale_total"),
    ("HOUSE", "SALE"): ("house_sale", "sale_total"),
    ("APARTMENT", "RENT_DAILY"): ("apartment_rent_daily", "per_day"),
    ("HOUSE", "RENT_DAILY"): ("house_rent_daily", "per_day"),
    ("APARTMENT", "RENT_MONTHLY"): ("apartment_rent_monthly", "per_month"),
    ("HOUSE", "RENT_MONTHLY"): ("house_rent_monthly", "per_month"),
}
FEATURES = frozenset({"area_sqm", "rooms", "floor", "total_floors", "land_area_sqm", "build_year"})
OPTIONAL_FEATURE_FIELDS = {
    "rooms": "rooms",
    "floor": "floor",
    "total_floors": "floors_total",
    "land_area_sqm": "land_area_m2",
    "build_year": "construction_year",
}
GEO_FEATURES = frozenset({"research_grid5km_v1"})
EXPORT_FIELDS = frozenset(
    {"row_key", "group_key", "segment", "split", "spatial_split", "target", "label_provenance", "features", "spatial_cell", "review_status", "group_evidence_class", "sensitivity_tier"}
)
AREA_TOLERANCE_FRACTION = 0.05
AREA_TOLERANCE_FLOOR_SQM = 5.0
COORDINATE_MATCH_METRES = 50.0
MAX_CANDIDATE_PAIRS = 2_000_000
GRID_METRES = 5000
GRID_REFERENCE_LATITUDE_DEGREES = 47.0
EARTH_RADIUS_METRES = 6_371_008.8
MIN_DEVELOPMENT_GROUPS_PER_CELL = 10  # proposed suppression default; owner/privacy review required before real export
SAFE_CELL = re.compile(r"^[0-9a-f]{64}$")


class ExportRuleError(ValueError):
    pass


def normalize_text(value: Any) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return None
    folded = unicodedata.normalize("NFKD", value).casefold()
    asciiish = "".join(c for c in folded if not unicodedata.combining(c))
    normalized = " ".join(re.findall(r"[a-z0-9]+", asciiish))
    return normalized or None


def finite_decimal(value: Any) -> Decimal | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return None
    return result if result.is_finite() else None


def area_compatible(left: Any, right: Any) -> bool:
    a, b = finite_decimal(left), finite_decimal(right)
    if a is None or b is None or a <= 0 or b <= 0:
        return False
    tolerance = max(Decimal(str(AREA_TOLERANCE_FLOOR_SQM)), max(a, b) * Decimal(str(AREA_TOLERANCE_FRACTION)) )
    return abs(a - b) <= tolerance


def haversine_metres(lat1: Any, lon1: Any, lat2: Any, lon2: Any) -> float | None:
    values = [finite_decimal(v) for v in (lat1, lon1, lat2, lon2)]
    if any(v is None for v in values):
        return None
    a, b, c, d = (float(v) for v in values)
    if not (-90 <= a <= 90 and -90 <= c <= 90 and -180 <= b <= 180 and -180 <= d <= 180):
        return None
    p1, p2 = math.radians(a), math.radians(c)
    dp, dl = p2 - p1, math.radians(d - b)
    q = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_METRES * math.asin(min(1.0, math.sqrt(q)))


def research_grid5km_v1(latitude: Any, longitude: Any) -> str | None:
    """Deterministic local equirectangular 5km cell; this is a research feature, not grid_5km_code."""
    values = [finite_decimal(latitude), finite_decimal(longitude)]
    if any(v is None for v in values):
        return None
    lat, lon = (float(v) for v in values)
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    x = EARTH_RADIUS_METRES * math.cos(math.radians(GRID_REFERENCE_LATITUDE_DEGREES)) * math.radians(lon)
    y = EARTH_RADIUS_METRES * math.radians(lat)
    return f"{math.floor(x / GRID_METRES)}:{math.floor(y / GRID_METRES)}"


def _address_candidate(a: dict[str, Any], b: dict[str, Any]) -> bool:
    required = ("country_internal", "region_internal", "street_internal", "street_number_internal")
    if any(not normalize_text(a.get(field)) or not normalize_text(b.get(field)) for field in required):
        return False
    if any(normalize_text(a.get(field)) != normalize_text(b.get(field)) for field in required):
        return False
    admin_matches = 0
    for field in ("city_internal", "locality_internal", "district_internal"):
        left, right = normalize_text(a.get(field)), normalize_text(b.get(field))
        if left and right and left != right:
            return False
        if left and right and left == right:
            admin_matches += 1
    return admin_matches > 0 and all(_optional_equal_when_both_present(a.get(field), b.get(field)) for field in ("rooms", "floor"))


def _location_hierarchy_conflicts(a: dict[str, Any], b: dict[str, Any]) -> bool:
    fields = ("country_internal", "region_internal", "city_internal", "locality_internal", "district_internal", "street_internal", "street_number_internal")
    for field in fields:
        left, right = normalize_text(a.get(field)), normalize_text(b.get(field))
        if left and right and left != right:
            return True
    return False


def _optional_equal_when_both_present(a: Any, b: Any) -> bool:
    if a is None or b is None:
        return True
    return str(a).strip().casefold() == str(b).strip().casefold()


def _candidate_reason(a: dict[str, Any], b: dict[str, Any]) -> str | None:
    if a.get("property_type") != b.get("property_type") or _location_hierarchy_conflicts(a, b):
        return None
    if not area_compatible(a.get("total_area_m2"), b.get("total_area_m2")):
        return None
    if _address_candidate(a, b):
        return "EXACT_NORMALIZED_ADDRESS_AND_COMPATIBLE_AREA"
    distance = haversine_metres(a.get("latitude_internal"), a.get("longitude_internal"), b.get("latitude_internal"), b.get("longitude_internal"))
    if distance is not None and distance <= COORDINATE_MATCH_METRES:
        if _optional_equal_when_both_present(a.get("rooms"), b.get("rooms")) and _optional_equal_when_both_present(a.get("floor"), b.get("floor")):
            return "COORDINATE_50M_AND_COMPATIBLE_AREA_ROOMS_FLOOR"
    return None


class _DisjointSet:
    def __init__(self, keys: list[str]):
        self.parent = {key: key for key in keys}

    def find(self, value: str) -> str:
        parent = self.parent[value]
        if parent != value:
            self.parent[value] = self.find(parent)
        return self.parent[value]

    def union(self, left: str, right: str) -> None:
        a, b = self.find(left), self.find(right)
        if a != b:
            low, high = sorted((a, b))
            self.parent[high] = low


def group_candidates(rows: list[dict[str, Any]], metrics: dict[str, int] | None = None) -> dict[str, Any]:
    """Build graph before EUR/feature filters. Raw candidate reasons never leave memory."""
    # Canonical source order makes pair enumeration and every tie break stable.
    rows.sort(key=lambda row: str(row.get("listing_id_internal", "")))
    ids = [str(row.get("listing_id_internal", "")) for row in rows]
    if any(not item for item in ids) or len(set(ids)) != len(ids):
        raise ExportRuleError("synthetic/internal input requires unique non-empty listing IDs")
    dsu = _DisjointSet(ids)
    linked_by_object: dict[str, list[str]] = defaultdict(list)
    edge_reasons: dict[tuple[str, str], set[str]] = defaultdict(set)
    for row, key in zip(rows, ids):
        obj = row.get("linked_object_id_internal")
        linked_values = obj if isinstance(obj, list) else ([] if obj is None else [obj])
        for linked_value in linked_values:
            if linked_value is not None:
                linked_by_object[str(linked_value)].append(key)
    for object_id, members in linked_by_object.items():
        del object_id  # internal bridge key only; never exported
        for member in members[1:]:
            dsu.union(members[0], member)
            edge_reasons[tuple(sorted((members[0], member)))].add("EXISTING_OBJECT_LINK_CANDIDATE")
    # Deterministic blocking avoids a full all-pairs scan. The address blocks require
    # country/region/street/number and at least one matching admin unit. Coordinate
    # blocks are 50m equirectangular bins at 47N; +/-2 neighbours are checked before
    # haversine verification, covering bin-boundary candidates.
    candidate_pairs: set[tuple[int, int]] = set()
    if metrics is not None:
        metrics["unique_candidate_pairs"] = 0
    def add_pair(left: int, right: int) -> None:
        if left == right:
            return
        pair = (left, right) if left < right else (right, left)
        candidate_pairs.add(pair)
        if metrics is not None:
            # Keep the exact observed lower bound available even when the first
            # pair over the reviewed cap raises below. No pair is skipped.
            metrics["unique_candidate_pairs"] = len(candidate_pairs)
        if len(candidate_pairs) > MAX_CANDIDATE_PAIRS:
            raise ExportRuleError("CANDIDATE_PAIR_LIMIT_EXCEEDED")
    address_blocks: dict[tuple[str, ...], list[int]] = defaultdict(list)
    coordinate_blocks: dict[tuple[int, int], list[int]] = defaultdict(list)
    dlat = math.degrees(COORDINATE_MATCH_METRES / EARTH_RADIUS_METRES)
    dlon = math.degrees(COORDINATE_MATCH_METRES / (EARTH_RADIUS_METRES * math.cos(math.radians(GRID_REFERENCE_LATITUDE_DEGREES))))
    for index, row in enumerate(rows):
        required = tuple(normalize_text(row.get(field)) for field in ("country_internal", "region_internal", "street_internal", "street_number_internal"))
        if all(required):
            for admin_field in ("city_internal", "locality_internal", "district_internal"):
                admin = normalize_text(row.get(admin_field))
                if admin:
                    address_blocks[(*required, admin_field, admin)].append(index)
        lat, lon = finite_decimal(row.get("latitude_internal")), finite_decimal(row.get("longitude_internal"))
        if lat is not None and lon is not None and -90 <= lat <= 90 and -180 <= lon <= 180:
            cell = (math.floor(float(lat) / dlat), math.floor(float(lon) / dlon))
            coordinate_blocks[cell].append(index)
    for members in address_blocks.values():
        for left, right in combinations(members, 2):
            add_pair(left, right)
    for (lat_bin, lon_bin), members in coordinate_blocks.items():
        for lat_offset, lon_offset in product(range(-2, 3), repeat=2):
            neighbours = coordinate_blocks.get((lat_bin + lat_offset, lon_bin + lon_offset), ())
            for left in members:
                for right in neighbours:
                    if left < right:
                        add_pair(left, right)
    if metrics is not None:
        metrics["source_rows"] = len(rows)
        metrics["unique_candidate_pairs"] = len(candidate_pairs)
    for i, j in sorted(candidate_pairs):
        reason = _candidate_reason(rows[i], rows[j])
        if reason:
            pair = tuple(sorted((ids[i], ids[j])))
            dsu.union(*pair)
            edge_reasons[pair].add(reason)
    members_by_root: dict[str, list[int]] = defaultdict(list)
    for index, key in enumerate(ids):
        members_by_root[dsu.find(key)].append(index)
    edge_reasons_by_root: dict[str, set[str]] = defaultdict(set)
    for (left, right), reasons in edge_reasons.items():
        edge_reasons_by_root[dsu.find(left)].update(reasons)
    groups = []
    assignment: dict[str, int] = {}
    for group_index, member_indices in enumerate(sorted(members_by_root.values(), key=lambda ix: min(ids[i] for i in ix))):
        members = [rows[i] for i in member_indices]
        internal_ids = [ids[i] for i in member_indices]
        object_ids = {str(value) for row in members
                      for value in (row.get("linked_object_id_internal") if isinstance(row.get("linked_object_id_internal"), list)
                                    else [row.get("linked_object_id_internal")]) if value is not None}
        types = {row.get("property_type") for row in members}
        ambiguous_reasons = set()
        if len(object_ids) > 1:
            ambiguous_reasons.add("CONFLICTING_LINKED_OBJECT_IDS")
        if len(types) != 1:
            ambiguous_reasons.add("CONFLICTING_PROPERTY_TYPES")
        for field in ("country_internal", "region_internal", "city_internal", "locality_internal", "district_internal", "street_internal", "street_number_internal"):
            normalized_values = {normalize_text(row.get(field)) for row in members}
            normalized_values.discard("")
            if len(normalized_values) > 1:
                ambiguous_reasons.add("CONFLICTING_NORMALIZED_LOCATION_HIERARCHY")
                break
        positive_areas = [finite_decimal(row.get("total_area_m2")) for row in members]
        positive_areas = [value for value in positive_areas if value is not None and value > 0]
        if len(positive_areas) > 1 and not area_compatible(min(positive_areas), max(positive_areas)):
            ambiguous_reasons.add("INCOMPATIBLE_AREA_WITHIN_LINKED_COMPONENT")
        reasons = edge_reasons_by_root.get(dsu.find(internal_ids[0]), set())
        if ambiguous_reasons:
            evidence_class = "AMBIGUOUS_EXCLUDED"
        elif len(members) == 1 and object_ids:
            evidence_class = "LINKED_OBJECT_CANDIDATE_GROUP"
        elif len(members) == 1:
            evidence_class = "UNLINKED_SINGLETON_CANDIDATE"
        elif "EXISTING_OBJECT_LINK_CANDIDATE" in reasons:
            evidence_class = "LINKED_OBJECT_CANDIDATE_GROUP"
        else:
            evidence_class = "DETERMINISTIC_DUPLICATE_CANDIDATE_GROUP"
        for key in internal_ids:
            assignment[key] = group_index
        groups.append(
            {
                "internal_ids": internal_ids,
                "member_indices": member_indices,
                "evidence_class": evidence_class,
                "ambiguous_reasons": sorted(ambiguous_reasons),
                "candidate_edge_reasons": sorted(reasons),
                "linked_object_ids_count": len(object_ids),
                "property_types_count": len(types),
            }
        )
    return {"groups": groups, "group_assignment": assignment}


def _target(row: dict[str, Any]) -> tuple[Decimal, str, str] | None:
    segment = (row.get("property_type"), row.get("offer_type"))
    mapping = SEGMENT_MAP.get(segment)
    if mapping is None:
        return None
    normalized_segment, unit = mapping
    amount = finite_decimal(row.get("sale_amount" if unit == "sale_total" else "rental_amount"))
    source_amount = finite_decimal(row.get("listing_source_amount"))
    source_currency = row.get("listing_source_currency")
    detail_amount = finite_decimal(row.get("sale_amount" if unit == "sale_total" else "rental_amount"))
    detail_currency = row.get("sale_currency" if unit == "sale_total" else "rental_currency")
    if not row.get("has_sale_row" if unit == "sale_total" else "has_rental_row"):
        return None
    if row.get("has_rental_row" if unit == "sale_total" else "has_sale_row"):
        return None
    if amount is None or amount <= 0 or source_amount is None or source_amount <= 0:
        return None
    if source_currency != "EUR" or detail_currency != "EUR" or amount != source_amount or detail_amount != source_amount:
        return None
    if unit == "per_day" and row.get("rental_period_type") != "PER_DAY":
        return None
    if unit == "per_month" and row.get("rental_period_type") != "PER_MONTH":
        return None
    return amount, normalized_segment, unit


def _target_exclusion_reason(row: dict[str, Any]) -> str:
    mapping = SEGMENT_MAP.get((row.get("property_type"), row.get("offer_type")))
    if mapping is None:
        return "UNSUPPORTED_SEGMENT"
    unit = mapping[1]
    source_currency = row.get("listing_source_currency")
    detail_currency = row.get("sale_currency" if unit == "sale_total" else "rental_currency")
    if source_currency in {"MDL", "USD"} or detail_currency in {"MDL", "USD"}:
        currency = source_currency if source_currency in {"MDL", "USD"} else detail_currency
        return f"NON_EUR_SOURCE_CURRENCY_{currency}"
    if source_currency != "EUR" or detail_currency != "EUR":
        return "MISSING_OR_UNSUPPORTED_SOURCE_CURRENCY"
    if unit == "per_day" and row.get("rental_period_type") != "PER_DAY":
        return "RENTAL_UNIT_CONFLICT"
    if unit == "per_month" and row.get("rental_period_type") != "PER_MONTH":
        return "RENTAL_UNIT_CONFLICT"
    if row.get("has_sale_row" if unit == "sale_total" else "has_rental_row") is not True:
        return "MISSING_DETAIL_PRICE_ROW"
    if row.get("has_rental_row" if unit == "sale_total" else "has_sale_row") is True:
        return "CONFLICTING_SALE_RENTAL_ROWS"
    amount = finite_decimal(row.get("sale_amount" if unit == "sale_total" else "rental_amount"))
    source_amount = finite_decimal(row.get("listing_source_amount"))
    if amount is None or source_amount is None or amount <= 0 or source_amount <= 0:
        return "MISSING_OR_NONPOSITIVE_PRICE"
    if amount != source_amount:
        return "SOURCE_DETAIL_PRICE_DISAGREEMENT"
    return "NOT_ELIGIBLE"


def _hmac_key(secret: bytes, domain: str, value: str) -> str:
    return hmac.new(secret, f"p02-r8-research-v1|{domain}|{value}".encode(), hashlib.sha256).hexdigest()


def _numeric(row: dict[str, Any], key: str, positive: bool = False) -> int | float | None:
    value = finite_decimal(row.get(key))
    if value is None or (positive and value <= 0):
        return None
    converted = float(value)
    return converted if math.isfinite(converted) else None


def _features(row: dict[str, Any]) -> dict[str, Any]:
    features = {
        "area_sqm": _numeric(row, "total_area_m2", positive=True),
        "rooms": _numeric(row, "rooms"),
        "floor": _numeric(row, "floor"),
        "total_floors": _numeric(row, "floors_total"),
        "land_area_sqm": _numeric(row, "land_area_m2", positive=True),
        "build_year": _numeric(row, "construction_year"),
    }
    if features["area_sqm"] is None:
        return features
    for key in ("rooms", "floor", "total_floors", "build_year"):
        if features[key] is not None and not float(features[key]).is_integer():
            features[key] = None
    return features


def _optional_feature_presence(row: dict[str, Any]) -> tuple[dict[str, int], dict[str, int]]:
    """Return safe aggregate missing/invalid counts for optional source fields."""
    missing = {feature: 0 for feature in OPTIONAL_FEATURE_FIELDS}
    invalid = {feature: 0 for feature in OPTIONAL_FEATURE_FIELDS}
    for feature, source_field in OPTIONAL_FEATURE_FIELDS.items():
        raw = row.get(source_field)
        if raw is None:
            missing[feature] = 1
            continue
        value = finite_decimal(raw)
        if value is None or not math.isfinite(float(value)) or (feature != "land_area_sqm" and not value.to_integral_value() == value):
            invalid[feature] = 1
        elif feature == "land_area_sqm" and value <= 0:
            invalid[feature] = 1
    return missing, invalid


def _provisional_singleton(row: dict[str, Any]) -> bool:
    lat = finite_decimal(row.get("latitude_internal"))
    lon = finite_decimal(row.get("longitude_internal"))
    area = finite_decimal(row.get("total_area_m2"))
    return (
        row.get("location_precision") == "EXACT"
        and row.get("search_scope_complete") is True
        and lat is not None and lon is not None
        and -90 <= lat <= 90 and -180 <= lon <= 180
        and area is not None and area > 0
    )


def _ordinary_split(internal_ids: list[str]) -> str:
    material = "|".join(sorted(internal_ids))
    bucket = int.from_bytes(hashlib.sha256(f"p02-r8-split-v1|20261104|{material}".encode()).digest()[:8], "big") % 100
    return "train" if bucket < 60 else ("validation" if bucket < 80 else "sealed_holdout")


def build_research_export(rows: list[dict[str, Any]], secret: bytes, *, metrics: dict[str, int] | None = None) -> dict[str, Any]:
    """Return closed research rows and aggregate counters; callable only with supplied in-memory records."""
    if not secret or len(secret) < 16:
        raise ExportRuleError("synthetic/export secret must be at least 16 bytes")
    graph = group_candidates(rows, metrics)
    unsupported_segment_rows = sum(1 for row in rows if (row.get("property_type"), row.get("offer_type")) not in SEGMENT_MAP)
    totals: dict[str, dict[str, Any]] = {
        segment: {
            "source_rows": 0, "original_eur_rows": 0, "group_count": 0,
            "ambiguous_groups": 0, "unresolved_singleton_groups": 0,
            "ambiguous_groups_by_reason": defaultdict(int),
            "linked_object_candidate_groups": 0, "deterministic_candidate_groups": 0,
            "provisional_singleton_groups": 0, "primary_research_rows": 0,
            "sensitivity_rows": 0, "missing_geo_rows": 0, "excluded_rows_by_reason": defaultdict(int),
            "original_eur_missing_geo_rows": 0, "original_eur_share": 0.0,
            "sealed_holdout_rows": 0, "sealed_holdout_groups": 0,
            "spatial_eligible_groups": 0, "spatial_missing_or_multicell_groups": 0,
            "spatial_holdout_groups": 0, "small_cell_suppressed_rows": 0, "small_cell_suppressed_groups": 0,
            "optional_feature_missing_counts": {feature: 0 for feature in OPTIONAL_FEATURE_FIELDS},
            "optional_feature_invalid_counts": {feature: 0 for feature in OPTIONAL_FEATURE_FIELDS},
        } for segment in sorted(set(v[0] for v in SEGMENT_MAP.values()))
    }
    exported_primary = []
    exported_sensitivity = []
    pending_export = []
    cell_groups_by_development: dict[str, set[str]] = defaultdict(set)
    accepted_groups = []
    for group in graph["groups"]:
        members = [rows[i] for i in group["member_indices"]]
        group_key = _hmac_key(secret, "group", "|".join(sorted(group["internal_ids"])))
        evidence = group["evidence_class"]
        group_targets: list[tuple[dict[str, Any], Decimal, str, str]] = []
        for row in members:
            target = _target(row)
            if target:
                amount, segment, unit = target
                totals[segment]["original_eur_rows"] += 1
                if research_grid5km_v1(row.get("latitude_internal"), row.get("longitude_internal")) is None:
                    totals[segment]["original_eur_missing_geo_rows"] += 1
                area = finite_decimal(row.get("total_area_m2"))
                if area is None or area <= 0:
                    totals[segment]["excluded_rows_by_reason"]["MISSING_OR_NONPOSITIVE_AREA"] += 1
                else:
                    group_targets.append((row, amount, segment, unit))
                    missing_counts, invalid_counts = _optional_feature_presence(row)
                    for feature in OPTIONAL_FEATURE_FIELDS:
                        totals[segment]["optional_feature_missing_counts"][feature] += missing_counts[feature]
                        totals[segment]["optional_feature_invalid_counts"][feature] += invalid_counts[feature]
            else:
                seg = SEGMENT_MAP.get((row.get("property_type"), row.get("offer_type")))
                if seg:
                    totals[seg[0]]["excluded_rows_by_reason"][_target_exclusion_reason(row)] += 1
        affected_segments = {SEGMENT_MAP.get((row.get("property_type"), row.get("offer_type")), (None, None))[0] for row in members}
        for segment in affected_segments - {None}:
            totals[segment]["group_count"] += 1
            totals[segment]["source_rows"] += sum(
                1 for row in members if SEGMENT_MAP.get((row.get("property_type"), row.get("offer_type")), (None,))[0] == segment
            )
            if evidence == "AMBIGUOUS_EXCLUDED":
                totals[segment]["ambiguous_groups"] += 1
                for reason in group["ambiguous_reasons"]:
                    totals[segment]["ambiguous_groups_by_reason"][reason] += 1
                totals[segment]["excluded_rows_by_reason"]["AMBIGUOUS_IDENTITY_COMPONENT"] += sum(
                    1 for row in members if SEGMENT_MAP.get((row.get("property_type"), row.get("offer_type")), (None,))[0] == segment
                )
            elif evidence == "LINKED_OBJECT_CANDIDATE_GROUP":
                totals[segment]["linked_object_candidate_groups"] += 1
            elif evidence == "DETERMINISTIC_DUPLICATE_CANDIDATE_GROUP":
                totals[segment]["deterministic_candidate_groups"] += 1
        if evidence == "AMBIGUOUS_EXCLUDED":
            continue
        # Groups with no rows that passed target and required-area eligibility cannot
        # affect spatial K support or become empty sensitivity/primary groups.
        if not group_targets:
            continue
        if evidence == "UNLINKED_SINGLETON_CANDIDATE":
            row = members[0]
            segment_meta = SEGMENT_MAP.get((row.get("property_type"), row.get("offer_type")))
            if segment_meta:
                segment = segment_meta[0]
                if _provisional_singleton(row):
                    totals[segment]["provisional_singleton_groups"] += 1
                else:
                    totals[segment]["unresolved_singleton_groups"] += 1
                    totals[segment]["excluded_rows_by_reason"]["INSUFFICIENT_DUPLICATE_SEARCH_EVIDENCE"] += 1
            if not _provisional_singleton(row):
                continue
            evidence = "PROVISIONAL_SINGLETON_SENSITIVITY_ONLY"
            sensitivity_only = True
        else:
            sensitivity_only = False
        split = _ordinary_split(group["internal_ids"])
        raw_cells = [research_grid5km_v1(row.get("latitude_internal"), row.get("longitude_internal")) for row in members]
        distinct_cells = {cell for cell in raw_cells if cell is not None}
        has_missing_cell = any(cell is None for cell in raw_cells)
        usable_cell = next(iter(distinct_cells)) if len(distinct_cells) == 1 and not has_missing_cell else None
        spatial_split = None
        if split == "sealed_holdout":
            for row, amount, segment, _unit in group_targets:
                totals[segment]["sealed_holdout_rows"] += 1
            for segment in affected_segments - {None}:
                if any(SEGMENT_MAP.get((row.get("property_type"), row.get("offer_type")), (None,))[0] == segment for row, *_ in group_targets):
                    totals[segment]["sealed_holdout_groups"] += 1
            continue
        if usable_cell is None:
            for segment in affected_segments - {None}:
                if any(SEGMENT_MAP.get((row.get("property_type"), row.get("offer_type")), (None,))[0] == segment for row, *_ in group_targets):
                    totals[segment]["spatial_missing_or_multicell_groups"] += 1
        else:
            cell_groups_by_development[usable_cell].add(group_key)
            cell_bucket = int.from_bytes(hashlib.sha256(f"p02-r8-spatial-v1|20261104|{usable_cell}".encode()).digest()[:8], "big") % 5
            spatial_split = "spatial_holdout" if cell_bucket == 0 else "spatial_train"
            for segment in affected_segments - {None}:
                if any(SEGMENT_MAP.get((row.get("property_type"), row.get("offer_type")), (None,))[0] == segment for row, *_ in group_targets):
                    totals[segment]["spatial_eligible_groups"] += 1
                    if spatial_split == "spatial_holdout":
                        totals[segment]["spatial_holdout_groups"] += 1
        accepted_groups.append((group, group_targets, evidence, sensitivity_only, group_key, split, usable_cell, spatial_split))
        for row, amount, segment, unit in group_targets:
            stats = totals[segment]
            grid = research_grid5km_v1(row.get("latitude_internal"), row.get("longitude_internal"))
            features = _features(row)
            if grid is None:
                stats["missing_geo_rows"] += 1
            record = {
                "row_key": _hmac_key(secret, "row", str(row["listing_id_internal"])),
                "group_key": group_key,
                "segment": segment,
                "split": split,
                "spatial_split": spatial_split,
                "target": {"amount": format(amount, "f"), "currency": "EUR", "unit": unit},
                "label_provenance": {
                    "source_currency": "EUR",
                    "source_field": "sale_price" if unit == "sale_total" else "rent_amount",
                    "crosscheck": "DETAIL_AND_LISTING_SOURCE_AMOUNT_EQUAL",
                },
                "features": features,
                "spatial_cell": None,
                "review_status": "UNKNOWN_LEGACY",
                "group_evidence_class": evidence,
                "sensitivity_tier": "PROVISIONAL_SINGLETON_ONLY" if sensitivity_only else "LINKED_OR_CANDIDATE_GROUP",
            }
            if set(record) != EXPORT_FIELDS:
                raise ExportRuleError("internal output does not match closed export schema")
            pending_export.append((record, usable_cell, sensitivity_only, group_key))
    # Suppression is computed from development groups only, never sealed labels/rows.
    for record, usable_cell, sensitivity_only, group_key in pending_export:
        stats = totals[record["segment"]]
        if usable_cell is not None and len(cell_groups_by_development[usable_cell]) >= MIN_DEVELOPMENT_GROUPS_PER_CELL:
            record["spatial_cell"] = _hmac_key(secret, "spatial-cell", usable_cell)
        elif usable_cell is not None:
            stats["small_cell_suppressed_rows"] += 1
        if sensitivity_only:
            exported_sensitivity.append(record)
            stats["sensitivity_rows"] += 1
        else:
            exported_primary.append(record)
            stats["primary_research_rows"] += 1
    suppressed_cells = {
        cell for cell, groups in cell_groups_by_development.items() if len(groups) < MIN_DEVELOPMENT_GROUPS_PER_CELL
    }
    for group, group_targets, evidence, sensitivity_only, group_key, split, usable_cell, spatial_split in accepted_groups:
        if usable_cell in suppressed_cells:
            for segment in {segment for _row, _amount, segment, _unit in group_targets}:
                totals[segment]["small_cell_suppressed_groups"] += 1
    # Stable order means byte-identical canonical JSON for same snapshot/key.
    ordering = lambda record: (record["segment"], record["group_key"], record["row_key"])
    exported_primary.sort(key=ordering)
    exported_sensitivity.sort(key=ordering)
    report = {}
    for segment, stats in totals.items():
        stats["original_eur_share"] = stats["original_eur_rows"] / stats["source_rows"] if stats["source_rows"] else 0.0
        report[segment] = {
            **{k: v for k, v in stats.items() if k not in {"excluded_rows_by_reason", "ambiguous_groups_by_reason"}},
            "excluded_rows_by_reason": dict(sorted(stats["excluded_rows_by_reason"].items())),
            "ambiguous_groups_by_reason": dict(sorted(stats["ambiguous_groups_by_reason"].items())),
        }
    document = {
        "research_mode": "R8_CROSS_SECTION_RESEARCH",
        "strict_unknown_legacy_admission": False,
        "final_holdout_rows_exported": False,
        "unsupported_segment_rows": unsupported_segment_rows,
        "primary_rows": exported_primary,
        "provisional_singleton_sensitivity_rows": exported_sensitivity,
        "aggregate_report": report,
    }
    validate_research_export(document)
    return document


def canonical_json(document: Any) -> bytes:
    return json.dumps(document, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def validate_research_export(document: dict[str, Any]) -> None:
    expected_top = {
        "research_mode", "strict_unknown_legacy_admission", "final_holdout_rows_exported",
        "unsupported_segment_rows", "primary_rows", "provisional_singleton_sensitivity_rows", "aggregate_report",
    }
    if not isinstance(document, dict) or set(document) != expected_top:
        raise ExportRuleError("research export top-level schema mismatch")
    if document["research_mode"] != "R8_CROSS_SECTION_RESEARCH" or document["strict_unknown_legacy_admission"] is not False or document["final_holdout_rows_exported"] is not False:
        raise ExportRuleError("research mode must remain isolated from strict and final-holdout modes")
    if type(document["unsupported_segment_rows"]) is not int or document["unsupported_segment_rows"] < 0:
        raise ExportRuleError("unsupported segment count must be a non-negative integer")
    report = document["aggregate_report"]
    if not isinstance(report, dict) or set(report) != {v[0] for v in SEGMENT_MAP.values()}:
        raise ExportRuleError("aggregate report must contain exactly six supported segments")
    aggregate_counts = {
        "source_rows", "original_eur_rows", "group_count", "ambiguous_groups", "unresolved_singleton_groups",
        "linked_object_candidate_groups", "deterministic_candidate_groups", "provisional_singleton_groups",
        "primary_research_rows", "sensitivity_rows", "missing_geo_rows", "original_eur_missing_geo_rows",
        "sealed_holdout_rows", "sealed_holdout_groups", "spatial_eligible_groups",
        "spatial_missing_or_multicell_groups", "spatial_holdout_groups", "small_cell_suppressed_rows",
        "small_cell_suppressed_groups",
    }
    optional_features = set(OPTIONAL_FEATURE_FIELDS)
    exclusion_reasons = {
        "UNSUPPORTED_SEGMENT", "NON_EUR_SOURCE_CURRENCY_MDL", "NON_EUR_SOURCE_CURRENCY_USD",
        "MISSING_OR_UNSUPPORTED_SOURCE_CURRENCY", "RENTAL_UNIT_CONFLICT", "MISSING_DETAIL_PRICE_ROW",
        "CONFLICTING_SALE_RENTAL_ROWS", "MISSING_OR_NONPOSITIVE_PRICE", "SOURCE_DETAIL_PRICE_DISAGREEMENT",
        "NOT_ELIGIBLE", "AMBIGUOUS_IDENTITY_COMPONENT", "INSUFFICIENT_DUPLICATE_SEARCH_EVIDENCE",
        "MISSING_OR_NONPOSITIVE_AREA",
    }
    ambiguous_reasons = {
        "CONFLICTING_LINKED_OBJECT_IDS", "CONFLICTING_PROPERTY_TYPES",
        "CONFLICTING_NORMALIZED_LOCATION_HIERARCHY", "INCOMPATIBLE_AREA_WITHIN_LINKED_COMPONENT",
    }
    expected_aggregate = aggregate_counts | {
        "original_eur_share", "excluded_rows_by_reason", "ambiguous_groups_by_reason",
        "optional_feature_missing_counts", "optional_feature_invalid_counts",
    }
    for stats in report.values():
        if not isinstance(stats, dict) or set(stats) != expected_aggregate:
            raise ExportRuleError("aggregate report segment schema mismatch")
        for key in aggregate_counts:
            if type(stats[key]) is not int or stats[key] < 0:
                raise ExportRuleError("aggregate report counts must be non-negative integers")
        share = stats["original_eur_share"]
        if isinstance(share, bool) or not isinstance(share, (int, float)) or not math.isfinite(share) or not 0 <= share <= 1:
            raise ExportRuleError("aggregate report share must be finite and between zero and one")
        for key, allowed in (("excluded_rows_by_reason", exclusion_reasons), ("ambiguous_groups_by_reason", ambiguous_reasons)):
            counts = stats[key]
            if not isinstance(counts, dict) or not set(counts) <= allowed:
                raise ExportRuleError("aggregate report reason counters outside closed enum")
            if any(type(count) is not int or count < 0 for count in counts.values()):
                raise ExportRuleError("aggregate report reason counters must be non-negative integers")
        for key in ("optional_feature_missing_counts", "optional_feature_invalid_counts"):
            counts = stats[key]
            if not isinstance(counts, dict) or set(counts) != optional_features:
                raise ExportRuleError("aggregate report optional-feature counters schema mismatch")
            if any(type(count) is not int or count < 0 for count in counts.values()):
                raise ExportRuleError("aggregate report optional-feature counters must be non-negative integers")
    seen_rows: set[str] = set()
    group_assignments: dict[str, tuple[str, str | None, str]] = {}
    for sensitivity_only, rows in ((False, document["primary_rows"]), (True, document["provisional_singleton_sensitivity_rows"])):
        if not isinstance(rows, list):
            raise ExportRuleError("row collections must be arrays")
        for row in rows:
            if not isinstance(row, dict) or set(row) != EXPORT_FIELDS:
                raise ExportRuleError("export row closed schema mismatch")
            if not all(isinstance(row[k], str) and SAFE_CELL.fullmatch(row[k]) for k in ("row_key", "group_key")):
                raise ExportRuleError("export pseudonymous keys must be SHA-256 HMAC hex strings")
            if row["row_key"] in seen_rows:
                raise ExportRuleError("export row keys must be globally unique")
            seen_rows.add(row["row_key"])
            if row["segment"] not in {v[0] for v in SEGMENT_MAP.values()} or row["split"] not in {"train", "validation"}:
                raise ExportRuleError("export segment or split outside closed enum")
            if row["spatial_split"] not in {None, "spatial_train", "spatial_holdout"}:
                raise ExportRuleError("export spatial split outside closed enum")
            target = row["target"]
            if not isinstance(target, dict) or set(target) != {"amount", "currency", "unit"} or target["currency"] != "EUR":
                raise ExportRuleError("target does not match closed EUR/unit schema")
            try:
                amount = Decimal(target["amount"])
            except (InvalidOperation, TypeError):
                raise ExportRuleError("target amount must be a decimal string") from None
            if not amount.is_finite() or amount <= 0:
                raise ExportRuleError("target amount must be finite and positive")
            unit_expected = next(unit for segment, unit in SEGMENT_MAP.values() if segment == row["segment"])
            if target["unit"] != unit_expected:
                raise ExportRuleError("target unit conflicts with segment")
            provenance = row["label_provenance"]
            if not isinstance(provenance, dict) or set(provenance) != {"source_currency", "source_field", "crosscheck"}:
                raise ExportRuleError("label provenance schema mismatch")
            expected_field = "sale_price" if unit_expected == "sale_total" else "rent_amount"
            if provenance != {"source_currency": "EUR", "source_field": expected_field, "crosscheck": "DETAIL_AND_LISTING_SOURCE_AMOUNT_EQUAL"}:
                raise ExportRuleError("label provenance outside reviewed enum")
            features = row["features"]
            if not isinstance(features, dict) or set(features) != FEATURES:
                raise ExportRuleError("features must contain exactly the reviewed feature allowlist")
            for value in features.values():
                if value is not None and (not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value)):
                    raise ExportRuleError("feature values must be finite numeric or null")
            if row["spatial_cell"] is not None and (not isinstance(row["spatial_cell"], str) or not SAFE_CELL.fullmatch(row["spatial_cell"])):
                raise ExportRuleError("spatial cell must be opaque HMAC hex or null")
            if row["review_status"] != "UNKNOWN_LEGACY":
                raise ExportRuleError("research mode must preserve UNKNOWN_LEGACY")
            assignment = (row["split"], row["spatial_split"], expected_tier := ("PROVISIONAL_SINGLETON_ONLY" if sensitivity_only else "LINKED_OR_CANDIDATE_GROUP"))
            previous = group_assignments.setdefault(row["group_key"], assignment)
            if previous != assignment:
                raise ExportRuleError("a group cannot cross ordinary/spatial split or sensitivity tiers")
            evidence = row["group_evidence_class"]
            if row["sensitivity_tier"] != expected_tier:
                raise ExportRuleError("row placed in wrong sensitivity collection")
            if sensitivity_only and evidence != "PROVISIONAL_SINGLETON_SENSITIVITY_ONLY":
                raise ExportRuleError("sensitivity rows require provisional singleton evidence class")
            if not sensitivity_only and evidence not in {"LINKED_OBJECT_CANDIDATE_GROUP", "DETERMINISTIC_DUPLICATE_CANDIDATE_GROUP"}:
                raise ExportRuleError("primary rows require non-singleton candidate group class")
    canonical_json(document)


def synthetic_fixture() -> list[dict[str, Any]]:
    def record(identifier: str, **overrides: Any) -> dict[str, Any]:
        base = {
            "listing_id_internal": identifier,
            "source_internal": "999.md",
            "source_listing_id_internal": f"internal-{identifier}",
            "property_type": "APARTMENT",
            "offer_type": "SALE",
            "listing_source_amount": 100000,
            "listing_source_currency": "EUR",
            "has_sale_row": True,
            "sale_amount": 100000,
            "sale_currency": "EUR",
            "has_rental_row": False,
            "rental_amount": None,
            "rental_currency": None,
            "rental_period_type": None,
            "linked_object_id_internal": None,
            "country_internal": "Moldova",
            "region_internal": "Chisinau",
            "city_internal": "Chisinau",
            "locality_internal": None,
            "district_internal": "Centru",
            "street_internal": "Stefan cel Mare",
            "street_number_internal": "10",
            "total_area_m2": 70,
            "rooms": 2,
            "floor": 3,
            "floors_total": 9,
            "land_area_m2": None,
            "construction_year": 2000,
            "latitude_internal": 47.0101,
            "longitude_internal": 28.8601,
            "location_precision": "EXACT",
            "search_scope_complete": True,
        }
        base.update(overrides)
        return base

    return [
        record("a1", linked_object_id_internal="obj-1"),
        record("a2", linked_object_id_internal="obj-1", offer_type="RENT_MONTHLY", listing_source_amount=600, sale_amount=None, has_sale_row=False, has_rental_row=True, rental_amount=600, rental_currency="EUR", rental_period_type="PER_MONTH", source_price_placeholder=None),
        record("a3", street_number_internal="11", latitude_internal=47.01011, longitude_internal=28.86011),
        record("a4", latitude_internal=None, longitude_internal=None, location_precision="UNKNOWN", search_scope_complete=False, country_internal=None, region_internal=None, city_internal=None, locality_internal=None, district_internal=None, street_internal=None, street_number_internal=None),
        record("a5", linked_object_id_internal="obj-2", street_number_internal="12", total_area_m2=70, latitude_internal=None, longitude_internal=None, location_precision="UNKNOWN", search_scope_complete=False),
        record("a6", street_number_internal="13", total_area_m2=120, latitude_internal=47.03, longitude_internal=28.95),
        record("a7", listing_source_amount=100000, listing_source_currency="MDL", sale_amount=100000, sale_currency="MDL"),
        record("a8", has_rental_row=True, has_sale_row=True, rental_amount=1000, rental_currency="EUR", rental_period_type="PER_MONTH"),
        record("a9", property_type="HOUSE", offer_type="RENT_DAILY", listing_source_amount=150, sale_amount=None, sale_currency=None, has_sale_row=False, has_rental_row=True, rental_amount=150, rental_currency="EUR", rental_period_type="PER_DAY", latitude_internal=47.02, longitude_internal=28.9, street_internal=None, street_number_internal=None),
    ]


def self_check() -> dict[str, Any]:
    result = build_research_export(synthetic_fixture(), b"synthetic-only-secret-key")
    validate_research_export(result)
    encoded = canonical_json(result)
    decoded = json.loads(encoded)
    if canonical_json(decoded) != encoded:
        raise ExportRuleError("canonical serialization is not stable")
    if any(set(row) != EXPORT_FIELDS for row in result["primary_rows"] + result["provisional_singleton_sensitivity_rows"]):
        raise ExportRuleError("closed export allowlist regression")
    if any(row["review_status"] != "UNKNOWN_LEGACY" for row in result["primary_rows"] + result["provisional_singleton_sensitivity_rows"]):
        raise ExportRuleError("research mode must preserve UNKNOWN_LEGACY")
    return {
        "status": "PASS_SYNTHETIC_OFFLINE_ONLY",
        "input_rows": len(synthetic_fixture()),
        "primary_rows": len(result["primary_rows"]),
        "sensitivity_rows": len(result["provisional_singleton_sensitivity_rows"]),
        "segments_reported": len(result["aggregate_report"]),
        "canonical_sha256": hashlib.sha256(encoded).hexdigest(),
        "db_or_real_data": False,
        "training": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-check", action="store_true", help="execute only the built-in synthetic fixture")
    args = parser.parse_args()
    if not args.self_check:
        parser.error("only --self-check is supported; no real input/export path exists in this offline package")
    try:
        print(json.dumps(self_check(), ensure_ascii=False, sort_keys=True, allow_nan=False))
        return 0
    except (ExportRuleError, TypeError, ValueError) as exc:
        print(json.dumps({"status": "FAIL", "reason": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
