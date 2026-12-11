"""One exploratory apartment-sale experiment on a legacy PostgreSQL archive."""
import argparse
from collections import Counter
import csv
import hashlib
import json
import math
from pathlib import Path
import random
import re
import statistics
import subprocess
import time
import unicodedata


BACKUP_SHA = "77056b0a4e148ef9ba78ad3131ecfa7c9907924d9f9af56b7632abafb0c029dc"
FEATURES = ("total_area_m2", "rooms", "floor", "floors_total", "construction_year")
SEED = 1701
MAX_ROWS = 3500


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def table_rows(restore, backup, table, fields):
    """Read a single COPY stream. No SQL is executed or written to disk."""
    with subprocess.Popen(
        [str(restore), "--data-only", f"--table={table}", "--file=-", str(backup)],
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
    ) as process:
        indexes = None
        completed = False
        try:
            for line in process.stdout:
                if indexes is None:
                    prefix = f"COPY public.{table} (".encode()
                    if line.startswith(prefix) and line.rstrip().endswith(b") FROM stdin;"):
                        columns = line[len(prefix):].split(b") FROM stdin;", 1)[0].decode().split(", ")
                        indexes = [columns.index(field) for field in fields]
                    continue
                if line.rstrip(b"\r\n") == b"\\.":
                    completed = True
                    break
                cells = line.rstrip(b"\r\n").split(b"\t")
                if len(cells) != len(columns):
                    raise ValueError(f"Unexpected COPY row width in {table}")
                yield {
                    key: None if cells[index] == b"\\N" else cells[index].decode("utf-8")
                    for key, index in zip(fields, indexes)
                }
            process.stdout.read()
            if process.wait() != 0 or not completed:
                raise ValueError(f"Incomplete offline COPY stream for {table}")
        finally:
            if process.poll() is None:
                process.kill()


def norm(value):
    value = unicodedata.normalize("NFKC", value or "").casefold()
    return re.sub(r"[\W_]+", "", value)


def number(value, low, high):
    if value is None:
        return None
    parsed = float(value)
    return parsed if low <= parsed <= high else None


def prepare(restore, backup):
    if digest(backup) != BACKUP_SHA:
        raise ValueError("Unexpected backup hash")
    sales = {}
    for row in table_rows(restore, backup, "property_sale_listing", ("listing_id", "sale_price", "currency")):
        if row["currency"] == "EUR":
            sales[row["listing_id"]] = number(row["sale_price"], 5000, 1_000_000)
    links = {}
    for row in table_rows(restore, backup, "property_object_listing_link", ("listing_id", "object_id")):
        links.setdefault(row["listing_id"], set()).add(row["object_id"])

    roots = {}

    def root(key):
        while roots.setdefault(key, key) != key:
            roots[key] = roots[roots[key]]
            key = roots[key]
        return key

    candidates = []
    audit = Counter()
    fields = (
        "id", "source", "source_price_amount", "source_currency", "property_type", "offer_type",
        "is_active", "parse_status", "region", "city", "locality", "street", "street_number",
        "latitude", "longitude", *FEATURES,
    )
    for row in table_rows(restore, backup, "property_listing", fields):
        if (row["source"], row["property_type"], row["offer_type"]) != ("SOURCE_999_MD", "APARTMENT", "SALE"):
            audit["other_source_or_segment"] += 1
            continue
        audit["source_segment_rows"] += 1
        if row["is_active"] != "t" or row["parse_status"] != "PARSED":
            audit["inactive_or_unparsed"] += 1
            continue
        target = sales.get(row["id"])
        if target is None or row["source_currency"] != "EUR" or number(row["source_price_amount"], 5000, 1_000_000) != target:
            audit["missing_or_inconsistent_direct_eur"] += 1
            continue
        area = number(row["total_area_m2"], 12, 350)
        rooms = number(row["rooms"], 1, 12)
        latitude = number(row["latitude"], 45.4, 48.6)
        longitude = number(row["longitude"], 26.5, 30.3)
        if None in (area, rooms, latitude, longitude):
            audit["missing_or_out_of_range_features"] += 1
            continue
        objects = links.get(row["id"], set())
        if len(objects) != 1:
            audit["no_unique_legacy_object_link"] += 1
            continue
        keys = [("object", next(iter(objects)))]
        city = norm(row["locality"]) or norm(row["city"])
        street, building = norm(row["street"]), norm(row["street_number"])
        if city and street and building:
            keys.append(("building", norm(row["region"]), city, street, building))
        keys.append(("coordinate", round(latitude, 4), round(longitude, 4)))
        for key in keys[1:]:
            roots[root(key)] = root(keys[0])
        candidates.append((keys[0], {
            "target_eur": target, "total_area_m2": area, "rooms": rooms,
            "floor": number(row["floor"], -3, 70), "floors_total": number(row["floors_total"], 1, 80),
            "construction_year": number(row["construction_year"], 1850, 2026),
            "geo_lat_cell": math.floor(latitude * 50), "geo_lon_cell": math.floor(longitude * 50),
        }))

    # Keep one observation per known object and assign entire connected groups together.
    rng = random.Random(SEED)
    rng.shuffle(candidates)
    unique = {}
    for key, row in candidates:
        unique.setdefault(key, row)
    sample = list(unique.items())[:MAX_ROWS]
    groups = sorted({root(key) for key, _ in sample})
    if len(sample) < 500 or len(groups) < 100:
        raise ValueError(f"Insufficient eligible support: {len(sample)} rows, {len(groups)} groups; {dict(audit)}")
    rng.shuffle(groups)
    labels = {key: index for index, key in enumerate(groups)}
    validation_cut = max(1, len(groups) // 5)
    rows = []
    for key, row in sample:
        group = labels[root(key)]
        rows.append({"group": group, "split": "validation" if group < validation_cut else "train", **row})
    audit.update(eligible_before_object_deduplication=len(candidates), unique_legacy_objects=len(unique),
                 sampled_rows=len(rows), sampled_groups=len(groups))
    return rows, dict(audit)


def train(rows, output):
    from catboost import CatBoostRegressor, __version__

    training = [row for row in rows if row["split"] == "train"]
    validation = [row for row in rows if row["split"] == "validation"]
    train_groups = {row["group"] for row in training}
    valid_groups = {row["group"] for row in validation}
    if train_groups & valid_groups or min(len(training), len(validation)) < 100:
        raise ValueError("Insufficient split support or group overlap")
    target = [row["target_eur"] for row in validation]

    def metrics(predictions):
        errors = [abs(actual - prediction) for actual, prediction in zip(target, predictions)]
        return {"mae_eur": statistics.mean(errors),
                "median_ape_pct": 100 * statistics.median(error / actual for error, actual in zip(errors, target)),
                "wape_pct": 100 * sum(errors) / sum(target)}

    parameters = dict(iterations=150, depth=5, learning_rate=0.08, random_seed=SEED,
                      thread_count=2, allow_writing_files=False, verbose=False)
    results = {"median_baseline": metrics([statistics.median(row["target_eur"] for row in training)] * len(target))}
    for name, features in (("without_geo", FEATURES), ("with_geo", (*FEATURES, "geo_lat_cell", "geo_lon_cell"))):
        def matrix(part):
            return [[float("nan") if row[key] is None else row[key] for key in features] for row in part]

        model = CatBoostRegressor(**parameters)
        model.fit(matrix(training), [math.log(row["target_eur"]) for row in training])
        results[name] = metrics([math.exp(value) for value in model.predict(matrix(validation), thread_count=2)])
        model.save_model(str(output / f"{name}.cbm"))
    return {
        "catboost_version": __version__, "parameters": parameters, "metrics": results,
        "train_rows": len(training), "validation_rows": len(validation),
        "train_groups": len(train_groups), "validation_groups": len(valid_groups),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pg-restore", type=Path, required=True)
    parser.add_argument("--backup", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started = time.monotonic()
    rows, audit = prepare(args.pg_restore, args.backup)
    args.output.mkdir(parents=True, exist_ok=False)
    dataset = args.output / "dataset.csv"
    with dataset.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    report = {
        "status": "EXPLORATORY_LEGACY_UNVERIFIED_IDENTITY",
        "backup_sha256": BACKUP_SHA, "dataset_sha256": digest(dataset), "audit": audit,
        "scope": "active apartment-sale asking prices in EUR with coordinates and one legacy object link",
        "split": "seeded group split using linked objects, normalized buildings and matching rounded coordinates",
        "limitations": "Legacy identities not reviewed. Residual cross-group duplicates possible. No temporal or final holdout.",
        **train(rows, args.output),
        "elapsed_seconds": round(time.monotonic() - started, 2),
    }
    with (args.output / "report.json").open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
    print(json.dumps(report))


if __name__ == "__main__":
    main()
