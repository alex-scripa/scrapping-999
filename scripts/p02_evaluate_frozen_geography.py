"""Evaluate the exact frozen CatBoost pair once on a reviewed fresh export."""
import argparse
import csv
from datetime import date
import json
from pathlib import Path
import re

from catboost import CatBoostRegressor
import numpy as np

from p02_lightweight_comparables import GEO, matrix, metrics
from p02_lightweight_experiment import FEATURES, digest


TRAIN_SNAPSHOT_DATE = date(2026, 11, 4)
FROZEN_SHA = "b6dc6fe37b0db67263174213cdd9077d94b68b5e7db6a9de090bc02aa475fe1b"
PRIOR_SPLIT_SHA = "34273e6e480d1867126eeaf04e9f4affb4c0d53fc3394004afd91758e92f5183"
HEX = re.compile(r"[0-9a-f]{64}")
FIELDS = ("group_key", "observed_date", "target_eur", *FEATURES, *GEO)
MANIFEST_FIELDS = {
    "dataset_sha256", "source_sha256", "snapshot_date", "prior_split_manifest_sha256",
    "reconciliation_report_sha256", "eligible_rows", "eligible_groups",
    "excluded_prior_or_unresolved_rows", "cross_snapshot_overlap_groups",
    "segment", "target",
}


def verify_inputs(dataset, manifest, reviewed_manifest_sha, reconciliation):
    if not HEX.fullmatch(reviewed_manifest_sha) or digest(manifest) != reviewed_manifest_sha:
        raise ValueError("Fresh manifest does not match the reviewed hash")
    record = json.loads(manifest.read_text(encoding="utf-8"))
    if not isinstance(record, dict) or set(record) != MANIFEST_FIELDS:
        raise ValueError("Unexpected fresh manifest fields")
    if (record["dataset_sha256"] != digest(dataset)
            or record["reconciliation_report_sha256"] != digest(reconciliation)
            or record["prior_split_manifest_sha256"] != PRIOR_SPLIT_SHA
            or not HEX.fullmatch(record["source_sha256"])):
        raise ValueError("Fresh input provenance mismatch")
    for key in ("eligible_rows", "eligible_groups", "excluded_prior_or_unresolved_rows",
                "cross_snapshot_overlap_groups"):
        if type(record[key]) is not int or record[key] < 0:
            raise ValueError("Manifest counts must be nonnegative integers")
    if (record["cross_snapshot_overlap_groups"] != 0 or record["eligible_groups"] < 2
            or record["eligible_rows"] < record["eligible_groups"]
            or record["segment"] != "apartment_sale" or record["target"] != "direct_eur_asking_price"
            or date.fromisoformat(record["snapshot_date"]) <= TRAIN_SNAPSHOT_DATE):
        raise ValueError("Fresh manifest violates the evaluation protocol")
    return record


def load_rows(dataset, record):
    with dataset.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if tuple(reader.fieldnames or ()) != FIELDS:
            raise ValueError("Unexpected evaluation columns")
        rows = list(reader)
    if len(rows) != record["eligible_rows"]:
        raise ValueError("Unexpected evaluation row count")
    group_keys = []
    snapshot_date = date.fromisoformat(record["snapshot_date"])
    for row in rows:
        if set(row) != set(FIELDS) or any(value is None for value in row.values()):
            raise ValueError("Unexpected evaluation row width")
        observed = date.fromisoformat(row["observed_date"])
        if not HEX.fullmatch(row["group_key"]) or not TRAIN_SNAPSHOT_DATE < observed <= snapshot_date:
            raise ValueError("Invalid pseudonym or non-fresh observation")
        group_keys.append(row["group_key"])
        for key, minimum, maximum in (
            ("target_eur", 5000, 1_000_000), ("total_area_m2", 12, 350), ("rooms", 1, 12),
            ("geo_lat_cell", 2270, 2430), ("geo_lon_cell", 1325, 1515),
        ):
            value = float(row[key])
            if not minimum <= value <= maximum or (key in GEO and not value.is_integer()):
                raise ValueError(f"Out of range evaluation field: {key}")
        for key, minimum, maximum in (("floor", -3, 70), ("floors_total", 1, 80), ("construction_year", 1850, 2026)):
            if row[key] and not minimum <= float(row[key]) <= maximum:
                raise ValueError(f"Out of range evaluation field: {key}")
    if len(set(group_keys)) != record["eligible_groups"]:
        raise ValueError("Unexpected evaluation group count")
    return rows, group_keys


def paired_interval(target, base, geo, groups):
    _, indexes = np.unique(groups, return_inverse=True)
    counts = np.bincount(indexes)
    improvements = np.bincount(indexes, weights=np.abs(base - target) - np.abs(geo - target))
    rng = np.random.default_rng(20261108)
    draws = []
    for _ in range(2000):
        picks = rng.integers(0, len(counts), len(counts))
        draws.append(improvements[picks].sum() / counts[picks].sum())
    return np.percentile(draws, [2.5, 97.5]).tolist()


def evaluate(args):
    record = verify_inputs(args.dataset, args.manifest, args.reviewed_manifest_sha, args.reconciliation)
    models = args.models / "manifest.json"
    if digest(models) != FROZEN_SHA:
        raise ValueError("Frozen model manifest hash mismatch")
    pinned = json.loads(models.read_text(encoding="utf-8"))["artifacts"]
    for spec in pinned.values():
        if digest(args.models / spec["file"]) != spec["sha256"]:
            raise ValueError("Frozen model hash mismatch")
    # The token is local to this checkout. Claim the exact dataset before reading labels.
    state = Path(__file__).resolve().parents[1] / "runtime/exports/p02-fresh-evaluations"
    state.mkdir(parents=True, exist_ok=True)
    output = state / record["dataset_sha256"]
    output.mkdir(exist_ok=False)
    rows, groups = load_rows(args.dataset, record)
    target = matrix(rows, ("target_eur",))[:, 0]
    predictions = {}
    for name, spec in pinned.items():
        model = CatBoostRegressor()
        model.load_model(str(args.models / spec["file"]))
        pred = np.exp(model.predict(matrix(rows, spec["feature_order"]), thread_count=2))
        if not np.all(np.isfinite(pred)):
            raise ValueError("Non-finite prediction")
        predictions[name] = pred
    base, geo = predictions["without_geography"], predictions["with_geography"]
    score = {name: metrics(target, pred) for name, pred in predictions.items()}
    expensive = target >= 180_000
    report = {
        "dataset_sha256": record["dataset_sha256"], "reviewed_manifest_sha256": args.reviewed_manifest_sha,
        "frozen_model_manifest_sha256": FROZEN_SHA, "support": record, "metrics": score,
        "mae_improvement_eur": score["without_geography"]["mae_eur"] - score["with_geography"]["mae_eur"],
        "mae_improvement_95pct_group_bootstrap_eur": paired_interval(target, base, geo, groups),
        "price_ge_180k": {"rows": int(expensive.sum()), **{
            name: metrics(target[expensive], pred[expensive]) for name, pred in predictions.items()
            if expensive.any()
        }},
    }
    with (output / "report.json").open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
    print(json.dumps(report))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--reviewed-manifest-sha", required=True)
    parser.add_argument("--reconciliation", type=Path, required=True)
    parser.add_argument("--models", type=Path, required=True)
    evaluate(parser.parse_args())
