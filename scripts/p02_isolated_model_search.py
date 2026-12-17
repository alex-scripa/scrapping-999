"""Fixed-budget legacy asking-price search with two sealed exploratory tests."""
import argparse
from collections import Counter
import csv
from itertools import product
import json
from pathlib import Path
import random
import time

from catboost import CatBoostRegressor, __version__
import numpy as np

import p02_lightweight_experiment as source
from p02_lightweight_comparables import DATASET_SHA, GEO, comparables, matrix, metrics


SEED = 20261108
FEATURE_SETS = ("structural", "geography", "comparables")
GRID = tuple(product(FEATURE_SETS, ("log_rmse", "eur_mae"), (4, 6, 8), (200, 500), (0.04, 0.1)))
BASELINE = ("geography", "log_rmse", 5, 150, 0.08)
SPLITS = ("development", "new_groups", "new_cells")
RUNNER = Path(__file__)


def write_json(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def groups(rows):
    return {str(row["group"]) for row in rows}


def cell(row):
    return int(row["geo_lat_cell"]), int(row["geo_lon_cell"])


def verify_isolation(development, new_groups, new_cells, seen_groups):
    partitions = (groups(development), groups(new_groups), groups(new_cells))
    if any(partitions[i] & partitions[j] for i, j in ((0, 1), (0, 2), (1, 2))):
        raise ValueError("Cross-partition object groups")
    if seen_groups & (partitions[1] | partitions[2]):
        raise ValueError("Previously observed test object group")
    if {cell(row) for row in new_cells} & {cell(row) for row in development + new_groups}:
        raise ValueError("Cold cell intersects another partition")


def prepare(root, backup, pg_restore, r1):
    if source.digest(r1) != DATASET_SHA:
        raise ValueError("Unexpected R1 dataset")
    old_rows = read_csv(r1)
    # Reuse the pinned extractor's deterministic ordering and expand its row ceiling.
    original_cap = source.MAX_ROWS
    try:
        source.MAX_ROWS = 10_000
        rows, audit = source.prepare(pg_restore, backup)
    finally:
        source.MAX_ROWS = original_cap
    fields = [name for name in rows[0] if name not in {"group", "split"}]
    for old, new in zip(old_rows, rows[:len(old_rows)], strict=True):
        if any((float(old[key]) if old[key] else None) != new[key] for key in fields):
            raise ValueError("R1 rows do not match archive extraction order")
    prefix = rows[:len(old_rows)]
    seen_groups = groups(prefix)
    seen_cells = {cell(row) for row in prefix}
    novel = [row for row in rows if str(row["group"]) not in seen_groups]
    cold = [row for row in novel if cell(row) not in seen_cells]
    cold_groups = groups(cold)
    cold_cells = {cell(row) for row in cold}
    group_pool = sorted(groups(novel) - cold_groups)
    random.Random(SEED).shuffle(group_pool)
    held_groups = set(group_pool[:300])
    group_test = [row for row in novel if str(row["group"]) in held_groups and cell(row) not in cold_cells]
    development = [row for row in rows if str(row["group"]) not in cold_groups | held_groups
                   and cell(row) not in cold_cells]
    verify_isolation(development, group_test, cold, seen_groups)
    if len(group_test) < 300 or len(cold) < 75 or len(development) < 7000:
        raise ValueError("Insufficient disjoint evaluation support")
    root.mkdir(parents=True, exist_ok=False)
    files = {}
    for name, part in zip(SPLITS, (development, group_test, cold), strict=True):
        path = root / f"{name}.csv"
        with path.open("x", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, ["group", *fields])
            writer.writeheader()
            writer.writerows({k: row[k] for k in writer.fieldnames} for row in part)
        files[name] = {"sha256": source.digest(path), "rows": len(part), "groups": len(groups(part)),
                       "cells": len({cell(row) for row in part})}
    manifest = {
        "status": "TESTS_SEALED_BEFORE_SEARCH", "files": files, "source_audit": audit,
        "r1_dataset_sha256": DATASET_SHA, "backup_sha256": source.BACKUP_SHA,
        "runner_sha256": source.digest(RUNNER), "source_runner_sha256": source.digest(Path(source.__file__)),
        "comparables_runner_sha256": source.digest(RUNNER.with_name("p02_lightweight_comparables.py")),
        "grid": GRID, "baseline": BASELINE, "selection": "pooled development CV MAE, then grid order",
        "previously_seen_groups": sorted(seen_groups), "seed": SEED,
        "excluded_rows": len(rows) - sum(item["rows"] for item in files.values()),
    }
    write_json(root / "manifest.json", manifest)
    print(json.dumps(files))


def load(root, manifest, name):
    path = root / f"{name}.csv"
    if source.digest(path) != manifest["files"][name]["sha256"]:
        raise ValueError(f"Changed {name} input")
    return read_csv(path)


def development_folds(rows):
    counts = Counter(row["group"] for row in rows)
    keys = sorted(counts)
    random.Random(SEED).shuffle(keys)
    sizes = [0, 0, 0]
    assignment = {}
    for key in sorted(keys, key=counts.get, reverse=True):
        index = min(range(3), key=sizes.__getitem__)
        assignment[key] = index
        sizes[index] += counts[key]
    return np.array([assignment[row["group"]] for row in rows])


def features(rows, refs, training):
    base = matrix(rows, source.FEATURES)
    geo = np.column_stack((base, matrix(rows, GEO)))
    return {"structural": base, "geography": geo,
            "comparables": np.column_stack((geo, comparables(rows, refs, training=training)))}


def y_values(rows):
    return matrix(rows, ("target_eur",))[:, 0]


def fit(config, inputs, target):
    _, loss, depth, iterations, rate = config
    model = CatBoostRegressor(loss_function="RMSE" if loss == "log_rmse" else "MAE",
                              depth=depth, iterations=iterations, learning_rate=rate,
                              thread_count=2, random_seed=SEED, allow_writing_files=False, verbose=False)
    model.fit(inputs, np.log(target) if loss == "log_rmse" else target)
    return model


def predict(model, config, inputs):
    result = model.predict(inputs, thread_count=2)
    if config[1] == "log_rmse":
        result = np.exp(result)
    if not np.all(np.isfinite(result)):
        raise ValueError("Non-finite prediction")
    return result


def check_plan(root):
    manifest = read_json(root / "manifest.json")
    for key, path in (
        ("runner_sha256", RUNNER), ("source_runner_sha256", Path(source.__file__)),
        ("comparables_runner_sha256", RUNNER.with_name("p02_lightweight_comparables.py")),
    ):
        if source.digest(path) != manifest[key]:
            raise ValueError(f"Changed pinned runner: {key}")
    if tuple(map(tuple, manifest["grid"])) != GRID or tuple(manifest["baseline"]) != BASELINE:
        raise ValueError("Changed frozen grid")
    return manifest


def search(root):
    start = time.monotonic()
    manifest = check_plan(root)
    dev = load(root, manifest, "development")
    membership = development_folds(dev)
    prepared = []
    for fold in range(3):
        train = [row for row, index in zip(dev, membership, strict=True) if index != fold]
        valid = [row for row, index in zip(dev, membership, strict=True) if index == fold]
        if groups(train) & groups(valid):
            raise ValueError("Development fold group overlap")
        prepared.append((features(train, train, True), y_values(train),
                         features(valid, train, False), y_values(valid)))
    scores = []
    for index, config in enumerate((*GRID, BASELINE)):
        errors, rows = [], 0
        for train_x, train_y, val_x, val_y in prepared:
            model = fit(config, train_x[config[0]], train_y)
            error = np.abs(predict(model, config, val_x[config[0]]) - val_y)
            errors.append(float(error.sum()))
            rows += len(error)
        scores.append({"config": config, "pooled_mae_eur": sum(errors) / rows})
        if (index + 1) % 12 == 0:
            print(f"Scored {index + 1}/{len(GRID) + 1} configurations", flush=True)
    winner = min(scores, key=lambda row: row["pooled_mae_eur"])
    full_x, full_y = features(dev, dev, True), y_values(dev)
    frozen_models = {}
    for name, config in (("winner", winner["config"]), ("fixed_geo", BASELINE)):
        path = root / f"{name}.cbm"
        fit(config, full_x[config[0]], full_y).save_model(str(path))
        frozen_models[name] = {"config": config, "sha256": source.digest(path)}
    write_json(root / "cv_scores.json", scores)
    write_json(root / "selection.json", {
        "status": "LOCKED_BEFORE_TEST", "models": frozen_models, "candidate_count": len(scores),
        "winner_cv_mae_eur": winner["pooled_mae_eur"], "fixed_geo_cv_mae_eur": scores[-1]["pooled_mae_eur"],
        "cv_scores_sha256": source.digest(root / "cv_scores.json"),
        "manifest_sha256": source.digest(root / "manifest.json"), "catboost_version": __version__,
        "validation_fold_sizes": np.bincount(membership).tolist(),
        "elapsed_seconds": round(time.monotonic() - start, 2),
    })
    print(json.dumps(read_json(root / "selection.json")))


def evaluate(root):
    manifest = check_plan(root)
    selection = read_json(root / "selection.json")
    if (source.digest(root / "manifest.json") != selection["manifest_sha256"]
            or source.digest(root / "cv_scores.json") != selection["cv_scores_sha256"]):
        raise ValueError("Changed locked selection inputs")
    dev = load(root, manifest, "development")
    models = {}
    for name, pinned in selection["models"].items():
        path = root / f"{name}.cbm"
        if source.digest(path) != pinned["sha256"]:
            raise ValueError(f"Changed locked {name} model")
        model = CatBoostRegressor()
        model.load_model(str(path))
        models[name] = model
    write_json(root / "evaluation_started.json", {"selection_sha256": source.digest(root / "selection.json")})
    group_test = load(root, manifest, "new_groups")
    cell_test = load(root, manifest, "new_cells")
    verify_isolation(dev, group_test, cell_test, set(manifest["previously_seen_groups"]))
    results = {}
    for name, rows in (("new_groups", group_test), ("new_cells", cell_test)):
        inputs, target = features(rows, dev, False), y_values(rows)
        results[name] = {"train_median": metrics(target, np.full(len(rows), np.median(y_values(dev))))}
        for label, model in models.items():
            config = selection["models"][label]["config"]
            prediction = predict(model, config, inputs[config[0]])
            results[name][label] = metrics(target, prediction)
            expensive = target >= 180_000
            if np.any(expensive):
                results[name][label]["price_ge_180k"] = metrics(target[expensive], prediction[expensive])
    write_json(root / "test_results.json", results)
    print(json.dumps(results))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("prepare", "search", "evaluate"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--backup", type=Path)
    parser.add_argument("--pg-restore", type=Path)
    parser.add_argument("--r1-dataset", type=Path)
    args = parser.parse_args()
    if args.phase == "prepare":
        if not all((args.backup, args.pg_restore, args.r1_dataset)):
            parser.error("prepare requires --backup, --pg-restore and --r1-dataset")
        prepare(args.output, args.backup, args.pg_restore, args.r1_dataset)
    elif args.phase == "search":
        search(args.output)
    else:
        evaluate(args.output)


if __name__ == "__main__":
    main()
