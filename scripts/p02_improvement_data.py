"""Allowlisted enrichment of the pinned development rows; no SQL execution."""
import argparse
from collections import Counter
import csv
import hashlib
import json
import math
from pathlib import Path
import random

import p02_lightweight_experiment as old

DEV_SHA = "3cc99112cb97ba78aa74bd5b1ecdb6eafeb51f77801956f32b02dc65da16b6be"
NUMERIC = {"bedrooms": (0, 12), "bathrooms": (0, 12), "living_area_m2": (0, 350),
           "kitchen_area_m2": (0, 150), "ceiling_height_m": (1.5, 6),
           "balcony_count": (0, 15), "loggia_count": (0, 15),
           "location_confidence": (0, 1), "address_normalization_confidence": (0, 1)}
CATEGORICAL = ("region", "city", "locality", "district", "subdistrict", "housing_stock",
               "building_type", "layout_type", "condition_normalized", "renovation_level",
               "construction_stage", "move_in_ready", "heating_type", "location_precision")
BASE = ("target_eur", *old.FEATURES, "geo_lat_cell", "geo_lon_cell")


def write_json(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def prepare(backup, restore, development, output):
    if old.digest(backup) != old.BACKUP_SHA or old.digest(development) != DEV_SHA:
        raise ValueError("Pinned input changed")
    expected = read_csv(development)
    sales = {}
    for row in old.table_rows(restore, backup, "property_sale_listing", ("listing_id", "sale_price", "currency")):
        if row["currency"] == "EUR":
            sales[row["listing_id"]] = old.number(row["sale_price"], 5000, 1_000_000)
    links = {}
    for row in old.table_rows(restore, backup, "property_object_listing_link", ("listing_id", "object_id")):
        links.setdefault(row["listing_id"], set()).add(row["object_id"])
    roots = {}

    def root(key):
        while roots.setdefault(key, key) != key:
            roots[key] = roots[roots[key]]
            key = roots[key]
        return key

    fields = tuple(dict.fromkeys(("id", "source", "source_price_amount", "source_currency", "property_type",
        "offer_type", "is_active", "parse_status", "region", "city", "locality", "street", "street_number",
        "latitude", "longitude", *old.FEATURES, *NUMERIC, *CATEGORICAL)))
    candidates = []
    for row in old.table_rows(restore, backup, "property_listing", fields):
        if (row["source"], row["property_type"], row["offer_type"]) != ("SOURCE_999_MD", "APARTMENT", "SALE"):
            continue
        if row["is_active"] != "t" or row["parse_status"] != "PARSED":
            continue
        target = sales.get(row["id"])
        if target is None or row["source_currency"] != "EUR" or old.number(row["source_price_amount"], 5000, 1_000_000) != target:
            continue
        area, rooms = old.number(row["total_area_m2"], 12, 350), old.number(row["rooms"], 1, 12)
        lat, lon = old.number(row["latitude"], 45.4, 48.6), old.number(row["longitude"], 26.5, 30.3)
        if None in (area, rooms, lat, lon) or len(links.get(row["id"], set())) != 1:
            continue
        keys = [("object", next(iter(links[row["id"]])))]
        city = old.norm(row["locality"]) or old.norm(row["city"])
        street, building = old.norm(row["street"]), old.norm(row["street_number"])
        if city and street and building:
            keys.append(("building", old.norm(row["region"]), city, street, building))
        keys.append(("coordinate", round(lat, 4), round(lon, 4)))
        for key in keys[1:]:
            roots[root(key)] = root(keys[0])
        enriched = {"target_eur": target, "total_area_m2": area, "rooms": rooms,
            "floor": old.number(row["floor"], -3, 70), "floors_total": old.number(row["floors_total"], 1, 80),
            "construction_year": old.number(row["construction_year"], 1850, 2026),
            "geo_lat_cell": math.floor(lat * 50), "geo_lon_cell": math.floor(lon * 50),
            "latitude": lat, "longitude": lon,
            **{k: old.number(row[k], *limits) for k, limits in NUMERIC.items()},
            **{k: old.norm(row[k]) or "__missing__" for k in CATEGORICAL}}
        enriched["row_key"] = hashlib.sha256(("p02-development:" + row["id"]).encode()).hexdigest()
        candidates.append((keys[0], enriched))
    rng = random.Random(old.SEED)
    rng.shuffle(candidates)
    unique = {}
    for key, row in candidates:
        unique.setdefault(key, row)
    sample = list(unique.items())[:10000]
    all_groups = sorted({root(key) for key, _ in sample})
    rng.shuffle(all_groups)
    labels = {key: i for i, key in enumerate(all_groups)}
    wanted_groups = {r["group"] for r in expected}
    selected = [{"group": str(labels[root(key)]), **row} for key, row in sample
                if str(labels[root(key)]) in wanted_groups]
    if len(selected) != len(expected):
        raise ValueError("Development replay count mismatch")
    for a, b in zip(expected, selected, strict=True):
        if a["group"] != b["group"] or any((float(a[k]) if a[k] else None) != b[k] for k in BASE):
            raise ValueError("Development replay row/group mismatch")
    output.mkdir(parents=True, exist_ok=False)
    path = output / "development-enriched.csv"
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, selected[0].keys())
        writer.writeheader()
        writer.writerows(selected)
    profile = {}
    for key in selected[0]:
        values = [r[key] for r in selected]
        profile[key] = {"missing": sum(v is None or v == "__missing__" for v in values),
                        "distinct_nonmissing": len({v for v in values if v is not None and v != "__missing__"})}
    write_json(output / "data-profile.json", {"rows": len(selected), "groups": len(wanted_groups), "fields": profile,
        "floor_above_total": sum(r["floor"] is not None and r["floors_total"] is not None
                                 and r["floor"] > r["floors_total"] for r in selected),
        "note": "No error-based filtering. Legacy object identity is unreviewed."})
    write_json(output / "data-manifest.json", {"backup_sha256": old.BACKUP_SHA, "development_sha256": DEV_SHA,
        "enriched_sha256": old.digest(path), "runner_sha256": old.digest(Path(__file__)),
        "source_replay_rows": len(sample), "exported_rows": len(selected), "exact_base_row_match": True,
        "other_partition_csvs_opened": False, "privacy": "No source/object IDs, street, text, contacts or photos exported"})
    print(json.dumps({"exported_rows": len(selected), "sha256": old.digest(path)}), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--backup", type=Path, required=True)
    p.add_argument("--pg-restore", type=Path, required=True)
    p.add_argument("--development", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    prepare(a.backup, a.pg_restore, a.development, a.output)
