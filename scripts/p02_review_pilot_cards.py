"""Compare pending pilot cards to archived cards and historical snapshots."""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import secrets
import sys

from p02_lightweight_experiment import digest, norm, table_rows
from p02_reconcile_pilot_preview import (
    BACKUP_SHA, FIELDS, IDENTITY_FIELDS, PROJECTION, current_keys, filter_reason,
    identity_keys, location, prior_index, reconcile,
)
from p02_r8_research_export_r6 import area_compatible, haversine_metres


CARD_FIELDS = ("layout_type", "building_type", "location_precision")
FEATURES = ("total_area_m2", "rooms", "floor", "floors_total", *CARD_FIELDS)
RADIUS_METRES = 150


def building(row):
    return next((key for key in identity_keys(row) if key[0] == "building"), None)


def bucket(row):
    lat, lon = location(row)
    if lat is None or lon is None:
        return None
    return math.floor(lat / 0.003), math.floor(lon / 0.003)


def relation(left, right):
    if left is None or right is None or left == "" or right == "":
        return "unknown"
    return "same" if left == right else "different"


def pair(query, reference):
    if query["source_listing_id"] == reference["source_listing_id"]:
        return None
    if not area_compatible(query["total_area_m2"], reference["total_area_m2"]):
        return None
    distance = haversine_metres(*location(query), *location(reference))
    address = relation(building(query), building(reference))
    if address != "same" and (distance is None or distance > RADIUS_METRES):
        return None
    room = relation(query["rooms"], reference["rooms"])
    floor = relation(query["floor"], reference["floor"])
    layout = relation(norm(query.get("layout_type")), norm(reference.get("layout_type")))
    build_type = relation(norm(query.get("building_type")), norm(reference.get("building_type")))
    floors_total = relation(query.get("floors_total"), reference.get("floors_total"))
    conflicts = (address, room, floor, layout, build_type, floors_total).count("different")
    if conflicts:
        category = "conflicting_fields"
    elif address == "same" and room == floor == "same":
        category = "same_building_and_unit_features"
    elif distance is not None and distance <= 50:
        category = "nearby_50m_compatible"
    else:
        category = "weak_150m_or_address_signal"
    return {
        "category": category, "distance_m_rounded": round(distance) if distance is not None else None,
        "building": address, "rooms": room, "floor": floor, "layout": layout,
        "building_type": build_type, "floors_total": floors_total,
        "area_delta_m2": round(abs(float(query["total_area_m2"]) - float(reference["total_area_m2"])), 1),
    }


class Index:
    def __init__(self, rows):
        self.geo = defaultdict(list)
        self.addresses = defaultdict(list)
        self.coverage = Counter()
        for row in rows:
            self.coverage["rows"] += 1
            if not area_compatible(row.get("total_area_m2"), row.get("total_area_m2")):
                continue
            cell, address = bucket(row), building(row)
            if cell is not None:
                self.geo[cell].append(row)
            if address:
                self.addresses[address].append(row)
            if cell is not None or address:
                self.coverage["indexed_rows"] += 1

    def review(self, query):
        key = bucket(query)
        candidates = list(self.addresses.get(building(query), ()))
        if key is not None:
            a, b = key
            for i in range(a - 1, a + 2):
                for j in range(b - 1, b + 2):
                    candidates.extend(self.geo.get((i, j), ()))
        order = {"same_building_and_unit_features": 0, "nearby_50m_compatible": 1,
                 "weak_150m_or_address_signal": 2, "conflicting_fields": 3}
        matches = {}
        for other in candidates:
            result = pair(query, other)
            if result is None:
                continue
            rank = (order[result["category"]], result["distance_m_rounded"] is None,
                    result["distance_m_rounded"] or 0, result["area_delta_m2"])
            key = other["source_listing_id"]
            if key not in matches or rank < matches[key][0]:
                matches[key] = rank, result
        categories = Counter(item[1]["category"] for item in matches.values())
        best = min(matches.values(), key=lambda item: item[0])[1] if matches else None
        return {"distinct_candidate_ids": len(matches), "categories": dict(categories), "best_pair": best}


def copy_json(value):
    if not value:
        return {}
    chars = {"\\": "\\", "n": "\n", "r": "\r", "t": "\t", "b": "\b", "f": "\f", "v": "\v"}
    unescaped = re.sub(r"\\([\\nrtbfv])", lambda match: chars[match[1]], value)
    parsed = json.loads(unescaped)
    return parsed if isinstance(parsed, dict) else {}


def history_rows(restore, backup, listing_ids):
    fields = ("listing_id", "typed_features", "raw_location")
    for record in table_rows(restore, backup, "property_listing_snapshot", fields):
        source_id = listing_ids.get(record["listing_id"])
        if source_id is None:
            continue
        info, geo = copy_json(record["typed_features"]), copy_json(record["raw_location"])
        row = {key: geo.get(key) for key in IDENTITY_FIELDS}
        row["source_listing_id"] = source_id
        row["street_number"] = geo.get("streetNumber") or geo.get("street_number")
        row.update({key: info.get(key) for key in FEATURES})
        yield row


def run(rows, backup, restore, *, bundle=False, new_after=None):
    if any(set(row) != PROJECTION | set(CARD_FIELDS) for row in rows):
        raise ValueError("Unexpected detail projection fields")
    ids, keys = prior_index(restore, backup)
    slim = [{key: row[key] for key in PROJECTION} for row in rows]
    preview, excluded = reconcile(slim, ids, keys, secrets.token_bytes(32))
    counts = Counter(key for row in rows for key in current_keys(row))
    pending = [row for row in rows if filter_reason(row, ids, keys, counts) is None]
    if len(pending) != len(preview):
        raise ValueError("First-pass count mismatch")
    excluded_consumed = 0
    if new_after is not None:
        pairs = [(row, exported) for row, exported in zip(pending, preview, strict=True)
                 if datetime.fromisoformat(row["first_seen_at"]) > new_after]
        excluded_consumed = len(pending) - len(pairs)
        pending = [row for row, _ in pairs]
        preview = [exported for _, exported in pairs]
    listing_ids = {}

    def archive_cards():
        fields = ("id", "source", "property_type", *IDENTITY_FIELDS, *FEATURES)
        for row in table_rows(restore, backup, "property_listing", fields):
            if row["source"] == "SOURCE_999_MD" and row["property_type"] == "APARTMENT":
                listing_ids[row["id"]] = row["source_listing_id"]
                for key in ("rooms", "floor", "floors_total"):
                    row[key] = int(row[key]) if row[key] is not None else None
                yield row

    archive = Index(archive_cards())
    history = Index(history_rows(restore, backup, listing_ids))
    current = Index(rows)
    cases, summary = [], Counter()
    for ordinal, (row, export_row) in enumerate(zip(pending, preview, strict=True), 1):
        reviews = {name: index.review(row) for name, index in
                   (("archive_card", archive), ("archive_history", history), ("current_batch", current))}
        categories = {name for review in reviews.values() for name in review["categories"]}
        if categories - {"conflicting_fields"}:
            outcome = "possible_match"
        elif categories:
            outcome = "only_conflicting_pairs"
        else:
            outcome = "no_screening_match"
        summary[outcome] += 1
        case = {"case": ordinal, "decision": "PENDING", "screening": outcome, "comparisons": reviews}
        if bundle:
            case["group_key"] = export_row["group_key"]
        cases.append(case)
    report = {
        "status": "CARD_REVIEW_PENDING_SOURCE_IDENTITY", "source_rows": len(rows),
        "prior_backup_sha256": BACKUP_SHA, "first_pass_exclusions": excluded,
        "archive_card_coverage": dict(archive.coverage), "archive_history_coverage": dict(history.coverage),
        "first_pass_pending": len(pending), "screening_counts": dict(summary),
        "excluded_consumed_capture_rows": excluded_consumed,
        "required_first_seen_after": new_after.isoformat() if new_after else None,
        "evaluation_approved_rows": 0, "cases": cases,
    }
    return (report, preview) if bundle else report


def write_json(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def write_bundle(output, rows, report, preview, captured_at):
    output.mkdir(parents=True, exist_ok=False)
    pending = output / "pending.csv"
    with pending.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, FIELDS)
        writer.writeheader()
        writer.writerows(preview)
    write_json(output / "card-review.json", report)
    write_json(output / "bundle.json", {
        "status": "UNREVIEWED_PILOT_BUNDLE",
        "captured_at": captured_at.isoformat(),
        "source_sha256": hashlib.sha256(
            json.dumps(rows, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
        ).hexdigest(),
        "pending_sha256": digest(pending),
        "card_review_sha256": digest(output / "card-review.json"),
        "source_rows": len(rows),
    })
    write_json(output / "decisions-template.json", {
        "bundle_sha256": digest(output / "bundle.json"),
        "decisions": [{"group_key": case["group_key"], "decision": "PENDING", "reason": ""}
                      for case in report["cases"]],
    })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backup", type=Path, required=True)
    parser.add_argument("--pg-restore", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--bundle", action="store_true", help="Write a linked CSV, review and decision template")
    parser.add_argument("--new-after", type=datetime.fromisoformat,
                        help="Exclude observations present at or before a consumed capture")
    args = parser.parse_args()
    if args.new_after is not None and args.new_after.tzinfo is None:
        parser.error("--new-after must include a timezone")
    captured_at = None
    if args.bundle:
        header = json.loads(sys.stdin.readline(16385))
        if set(header) != {"projection_captured_at"}:
            raise ValueError("Missing database projection timestamp")
        captured_at = datetime.fromisoformat(header["projection_captured_at"])
        if captured_at.tzinfo is None or captured_at > datetime.now(timezone.utc):
            raise ValueError("Invalid database projection timestamp")
    rows = []
    for line in sys.stdin:
        if len(rows) >= 5000 or len(line) > 16384:
            raise ValueError("Projection exceeds resource limits")
        rows.append(json.loads(line))
    if not rows:
        raise ValueError("Projection is empty")
    if args.bundle:
        report, preview = run(rows, args.backup, args.pg_restore, bundle=True, new_after=args.new_after)
        write_bundle(args.output, rows, report, preview, captured_at)
    else:
        report = run(rows, args.backup, args.pg_restore, new_after=args.new_after)
        write_json(args.output, report)
    print(json.dumps({key: value for key, value in report.items() if key != "cases"}))


if __name__ == "__main__":
    main()
