"""Filter an allowlisted read-only projection and write an unreviewed pilot preview."""
import argparse
from collections import Counter
import csv
from datetime import datetime
import hashlib
import hmac
import json
import math
from pathlib import Path
import secrets
import sys

from p02_lightweight_experiment import BACKUP_SHA, FEATURES, digest, norm, number, table_rows


START = datetime.fromisoformat("2026-11-09T00:00:00+02:00")
END = datetime.fromisoformat("2026-11-16T00:00:00+02:00")
FIELDS = ("group_key", "observed_date", "target_eur", *FEATURES, "geo_lat_cell", "geo_lon_cell")
IDENTITY_FIELDS = ("source_listing_id", "region", "city", "locality", "street", "street_number", "latitude", "longitude")
PROJECTION = set(IDENTITY_FIELDS) | set(FEATURES) | {
    "first_seen_at", "last_scraped_at", "parse_status", "source_price_amount", "source_currency",
    "sale_price", "sale_currency", "object_ids", "linked_prior",
}


def identity_keys(row):
    city = norm(row["locality"]) or norm(row["city"])
    street, building = norm(row["street"]), norm(row["street_number"])
    if city and street and building:
        yield ("building", city, street, building)
    latitude, longitude = location(row)
    if latitude is not None and longitude is not None:
        yield ("coordinate", round(latitude, 4), round(longitude, 4))


def location(row):
    return number(row["latitude"], 45.4, 48.6), number(row["longitude"], 26.5, 30.3)


def prior_index(restore, backup):
    if digest(backup) != BACKUP_SHA:
        raise ValueError("Unexpected prior backup hash")
    ids, keys = set(), set()
    for row in table_rows(restore, backup, "property_listing", ("source", "property_type", *IDENTITY_FIELDS)):
        if row["source"] != "SOURCE_999_MD":
            continue
        ids.add(row["source_listing_id"])
        if row["property_type"] == "APARTMENT":
            keys.update(identity_keys(row))
    return ids, keys


def timestamp(value):
    try:
        result = datetime.fromisoformat(value)
        return result if result.tzinfo is not None else None
    except (TypeError, ValueError):
        return None


def filter_reason(row, ids, old_keys, counts):
    if row["source_listing_id"] in ids:
        return "prior_listing_id"
    if row["linked_prior"]:
        return "object_link_to_prior_listing"
    if old_keys.intersection(identity_keys(row)):
        return "possible_prior_building_or_coordinate"
    if any(counts[key] > 1 for key in current_keys(row)) or len(row["object_ids"]) > 1:
        return "ambiguous_current_group"
    if row["parse_status"] != "PARSED":
        return "unparsed_listing"
    if row["source_currency"] != "EUR" or row["sale_currency"] != "EUR":
        return "not_direct_eur"
    price = number(row["source_price_amount"], 5000, 1_000_000)
    if price is None or price != number(row["sale_price"], 5000, 1_000_000):
        return "missing_or_inconsistent_price"
    latitude, longitude = location(row)
    if latitude is None or longitude is None:
        return "missing_or_out_of_range_geography"
    if number(row["total_area_m2"], 12, 350) is None or number(row["rooms"], 1, 12) is None:
        return "missing_or_out_of_range_area_or_rooms"
    first, scraped = timestamp(row["first_seen_at"]), timestamp(row["last_scraped_at"])
    if first is None or scraped is None or not START <= first <= scraped < END:
        return "missing_or_out_of_window_observation"
    return None


def current_keys(row):
    return [*identity_keys(row), *(("object", key) for key in row["object_ids"])]


def reconcile(rows, prior_ids, prior_keys, secret):
    if len(rows) > 5000:
        raise ValueError("Projection exceeds the 5,000-row ceiling")
    for row in rows:
        if (set(row) != PROJECTION or not isinstance(row["source_listing_id"], str)
                or not row["source_listing_id"] or type(row["linked_prior"]) is not bool
                or not isinstance(row["object_ids"], list)
                or not all(isinstance(key, str) for key in row["object_ids"])):
            raise ValueError("Unexpected projection schema")
    if len({row["source_listing_id"] for row in rows}) != len(rows):
        raise ValueError("Duplicate source identity in projection")
    counts = Counter(key for row in rows for key in current_keys(row))
    excluded, pending = Counter(), []
    for row in rows:
        reason = filter_reason(row, prior_ids, prior_keys, counts)
        if reason:
            excluded[reason] += 1
            continue
        latitude, longitude = location(row)
        pseudonym = hmac.new(secret, row["source_listing_id"].encode(), hashlib.sha256).hexdigest()
        pending.append({
            "group_key": pseudonym, "observed_date": timestamp(row["last_scraped_at"]).astimezone(START.tzinfo).date(),
            "target_eur": row["source_price_amount"],
            "total_area_m2": row["total_area_m2"], "rooms": row["rooms"],
            "floor": number(row["floor"], -3, 70), "floors_total": number(row["floors_total"], 1, 80),
            "construction_year": number(row["construction_year"], 1850, 2026),
            "geo_lat_cell": math.floor(latitude * 50), "geo_lon_cell": math.floor(longitude * 50),
        })
    return pending, dict(excluded)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backup", type=Path, required=True)
    parser.add_argument("--pg-restore", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    rows = []
    for line in sys.stdin:
        if len(rows) >= 5001 or len(line) > 16384:
            raise ValueError("Projection exceeds resource limits")
        rows.append(json.loads(line))
    if not rows:
        raise ValueError("Projection is empty")
    ids, keys = prior_index(args.pg_restore, args.backup)
    pending, excluded = reconcile(rows, ids, keys, secrets.token_bytes(32))
    args.output.mkdir(parents=True, exist_ok=False)
    preview = args.output / "pending.csv"
    with preview.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, FIELDS)
        writer.writeheader()
        writer.writerows(pending)
    report = {
        "status": "PREVIEW_PENDING_IDENTITY_REVIEW",
        "source_rows": len(rows), "excluded_first_reason": excluded,
        "pending_rows": len(pending), "pending_at_least_180k_eur": sum(row["target_eur"] >= 180000 for row in pending),
        "evaluation_approved_rows": 0, "prior_backup_sha256": BACKUP_SHA, "preview_sha256": digest(preview),
        "identity_limit": "Exact source IDs, existing object links, building and rounded-coordinate blockers only.",
    }
    with (args.output / "report.json").open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
    print(json.dumps(report))


if __name__ == "__main__":
    main()
