"""Audit pending pilot candidates against nearby current and archive listings."""
import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import sys

from p02_lightweight_experiment import table_rows
from p02_reconcile_pilot_preview import (
    BACKUP_SHA, IDENTITY_FIELDS, current_keys, filter_reason, location, prior_index, reconcile,
)
from p02_r8_research_export_r6 import COORDINATE_MATCH_METRES, area_compatible, haversine_metres


def spatial_index(rows):
    buckets = defaultdict(list)
    coverage = Counter()
    for row in rows:
        coverage["rows"] += 1
        latitude, longitude = location(row)
        if latitude is not None and longitude is not None:
            coverage["valid_geography"] += 1
        if latitude is not None and longitude is not None and area_compatible(row["total_area_m2"], row["total_area_m2"]):
            coverage["valid_geography_and_area"] += 1
            buckets[math.floor(latitude * 1000), math.floor(longitude * 1000)].append(row)
    return buckets, dict(coverage)


def same_if_known(left, right):
    return left is None or right is None or str(left) == str(right)


def close_match(query, buckets):
    lat, lon = location(query)
    if lat is None or lon is None:
        return False
    a, b = math.floor(lat * 1000), math.floor(lon * 1000)
    for i in range(a - 1, a + 2):
        for j in range(b - 1, b + 2):
            for row in buckets.get((i, j), ()):
                if row["source_listing_id"] == query["source_listing_id"]:
                    continue
                if (not area_compatible(query["total_area_m2"], row["total_area_m2"])
                        or not same_if_known(query["rooms"], row["rooms"])
                        or not same_if_known(query["floor"], row["floor"])):
                    continue
                distance = haversine_metres(lat, lon, *location(row))
                if distance is not None and distance <= COORDINATE_MATCH_METRES:
                    return True
    return False


def audit(rows, backup, restore):
    ids, keys = prior_index(restore, backup)
    # Reuse the first-pass schema/duplicate checks before inspecting candidates.
    preview, exclusions = reconcile(rows, ids, keys, b"discarded-in-memory")
    counts = Counter(key for row in rows for key in current_keys(row))
    eligible = [row for row in rows if filter_reason(row, ids, keys, counts) is None]
    if len(eligible) != len(preview):
        raise ValueError("First-pass reconciliation mismatch")
    prior = (row for row in table_rows(restore, backup, "property_listing",
                                     ("source", "property_type", *IDENTITY_FIELDS, "total_area_m2", "rooms", "floor"))
             if row["source"] == "SOURCE_999_MD" and row["property_type"] == "APARTMENT")
    archive_index, coverage = spatial_index(prior)
    current_index, _ = spatial_index(rows)
    decisions = Counter()
    for row in eligible:
        flags = (close_match(row, archive_index), close_match(row, current_index))
        decision = {
            (True, True): "both_signals", (True, False): "archive_signal",
            (False, True): "current_signal", (False, False): "no_nearby_signal",
        }[flags]
        decisions[decision] += 1
    return {
        "status": "READ_ONLY_IDENTITY_TRIAGE_NOT_APPROVAL", "source_rows": len(rows),
        "prior_backup_sha256": BACKUP_SHA, "archive_coverage": coverage, "first_pass_exclusions": exclusions,
        "first_pass_pending": len(eligible), "nearby_signal_by_candidate": dict(decisions),
        "evaluation_approved_rows": 0,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backup", type=Path, required=True)
    parser.add_argument("--pg-restore", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    rows = []
    for line in sys.stdin:
        if len(rows) >= 5000 or len(line) > 16384:
            raise ValueError("Projection exceeds resource limits")
        rows.append(json.loads(line))
    if not rows:
        raise ValueError("Projection is empty")
    report = audit(rows, args.backup, args.pg_restore)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
    print(json.dumps(report))


if __name__ == "__main__":
    main()
