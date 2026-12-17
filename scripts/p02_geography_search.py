"""Paired geography ablations on development data only."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import time

from catboost import CatBoostRegressor, Pool, __version__
import numpy as np
from scipy.spatial import cKDTree

from p02_isolated_model_search import development_folds, groups, y_values
from p02_lightweight_comparables import GEO, comparables, matrix
from p02_lightweight_experiment import FEATURES, digest


DEV_SHA = "3cc99112cb97ba78aa74bd5b1ecdb6eafeb51f77801956f32b02dc65da16b6be"
SEED = 20261108
CATBOOST = (
    (6, 450, 0.08, 3, "log_rmse"),
    (8, 500, 0.10, 3, "log_rmse"),
    (8, 900, 0.06, 10, "log_rmse"),
    (8, 900, 0.10, 3, "log_rmse"),
    (10, 650, 0.06, 10, "log_rmse"),
    (8, 650, 0.08, 10, "eur_mae"),
)
GRID = (
    [("catboost", settings, geo) for settings in CATBOOST
     for geo in ("none", "numeric", "multiscale", "comparables")]
    + [("ridge", (alpha,), geo) for alpha in (1, 10, 100) for geo in ("none", "rbf")]
    + [("knn", (k,), geo) for k in (15, 40, 80) for geo in ("none", "distance")]
)


def save(path, payload):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(payload, stream, indent=2, allow_nan=False)
        stream.write("\n")


def spatial_folds(rows):
    """Keep whole spatial blocks and drop rows whose group crosses assigned folds."""
    blocks = [tuple(point) for point in matrix(rows, GEO).astype(int) // 5]
    sizes = [0, 0, 0]
    assignment = {}
    for block, count in sorted(Counter(blocks).items(), key=lambda item: (-item[1], item[0])):
        fold = min(range(3), key=sizes.__getitem__)
        assignment[block] = fold
        sizes[fold] += count
    group_counts = defaultdict(Counter)
    for row, block in zip(rows, blocks, strict=True):
        group_counts[row["group"]][assignment[block]] += 1
    group_fold = {key: min(count, key=lambda index: (-count[index], index))
                  for key, count in group_counts.items()}
    return np.array([assignment[block] if assignment[block] == group_fold[row["group"]] else -1
                     for row, block in zip(rows, blocks, strict=True)])


def standardized(train, valid):
    median = np.nanmedian(train, axis=0)
    median = np.where(np.isfinite(median), median, 0)
    train = np.where(np.isnan(train), median, train)
    valid = np.where(np.isnan(valid), median, valid)
    scale = np.maximum(train.std(axis=0), 1e-8)
    return (train - median) / scale, (valid - median) / scale


def cat_pools(train, valid, train_x, valid_x, train_geo, valid_geo):
    pools = {}
    for geo, a, b in (
        ("none", train_x, valid_x),
        ("numeric", np.column_stack((train_x, train_geo)), np.column_stack((valid_x, valid_geo))),
        ("comparables", np.column_stack((train_x, train_geo, comparables(train, train, True))),
         np.column_stack((valid_x, valid_geo, comparables(valid, train, False)))),
    ):
        pools[geo] = (a, b, None)

    def categorical(x, coordinates):
        data = np.column_stack((x, coordinates, np.empty((len(x), 2)))).astype(object)
        for index, point in enumerate(coordinates.astype(int)):
            data[index, -2:] = [f"{point[0] // width}:{point[1] // width}" for width in (1, 3)]
        return data

    pools["multiscale"] = (categorical(train_x, train_geo), categorical(valid_x, valid_geo), [7, 8])
    return pools


def fold_predictions(train, valid):
    train_x, valid_x = (matrix(part, FEATURES) for part in (train, valid))
    train_geo, valid_geo = (matrix(part, GEO) for part in (train, valid))
    y = y_values(train)
    log_y = np.log(y)
    pools = cat_pools(train, valid, train_x, valid_x, train_geo, valid_geo)
    a, b = standardized(train_x, valid_x)
    geo_a, geo_b = train_geo * [2.22, 1.50], valid_geo * [2.22, 1.50]
    centers = np.array([key for key, _ in Counter(map(tuple, geo_a)).most_common(24)])

    def basis(x, coords, use_geo):
        result = np.column_stack((x, np.clip(x, -5, 5) ** 2))
        if use_geo:
            distances = np.sum((coords[:, None] - centers[None]) ** 2, axis=2)
            result = np.column_stack((result, np.exp(-distances / (2 * 4 ** 2))))
        return result

    cache = {}
    for family, settings, geo in GRID:
        if family == "catboost":
            depth, iterations, rate, regularization, loss = settings
            x, z, categorical = pools[geo]
            model = CatBoostRegressor(depth=depth, iterations=iterations, learning_rate=rate,
                                      l2_leaf_reg=regularization, loss_function="MAE" if loss == "eur_mae" else "RMSE",
                                      thread_count=2, random_seed=SEED, allow_writing_files=False, verbose=False)
            model.fit(Pool(x, y if loss == "eur_mae" else log_y, cat_features=categorical))
            pred = model.predict(Pool(z, cat_features=categorical), thread_count=2)
            yield pred if loss == "eur_mae" else np.exp(pred)
        elif family == "ridge":
            x, z = basis(a, geo_a, geo == "rbf"), basis(b, geo_b, geo == "rbf")
            center = x.mean(axis=0)
            x, z = x - center, z - center
            beta = np.linalg.solve(x.T @ x + settings[0] * np.eye(x.shape[1]), x.T @ (log_y - log_y.mean()))
            yield np.exp(z @ beta + log_y.mean())
        else:
            if geo not in cache:
                x, z = a, b
                if geo == "distance":
                    x, z = np.column_stack((a, geo_a / 4)), np.column_stack((b, geo_b / 4))
                cache[geo] = cKDTree(x).query(z, k=80)[1]
            yield np.median(y[cache[geo][:, :settings[0]]], axis=1)


def run(data, output):
    import csv

    if digest(data) != DEV_SHA:
        raise ValueError("Unexpected development dataset")
    with data.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    output.mkdir(parents=True, exist_ok=False)
    save(output / "plan.json", {"dataset_sha256": DEV_SHA, "grid": GRID, "seed": SEED,
                               "runner_sha256": digest(Path(__file__)), "catboost_version": __version__})
    start = time.monotonic()
    report = {}
    for regime, assignment in (("grouped", development_folds(rows)), ("spatial_blocks", spatial_folds(rows))):
        fold_scores, sizes = [], []
        for fold in range(3):
            train = [row for row, index in zip(rows, assignment, strict=True) if index >= 0 and index != fold]
            valid = [row for row, index in zip(rows, assignment, strict=True) if index == fold]
            if groups(train) & groups(valid) or min(len(train), len(valid)) < 500:
                raise ValueError("Invalid fold")
            if regime == "spatial_blocks":
                if set(map(tuple, matrix(train, GEO).astype(int) // 5)) & set(map(tuple, matrix(valid, GEO).astype(int) // 5)):
                    raise ValueError("Spatial block overlap")
            target = y_values(valid)
            errors = [np.abs(pred - target) for pred in fold_predictions(train, valid)]
            scores = np.array(errors)
            if scores.shape != (len(GRID), len(valid)) or not np.all(np.isfinite(scores)):
                raise ValueError("Invalid predictions")
            fold_scores.append(scores.sum(axis=1))
            sizes.append(len(valid))
            print(f"{regime} fold {fold + 1}: {len(valid)} rows, {len(GRID)} fits", flush=True)
        total = np.sum(fold_scores, axis=0) / sum(sizes)
        report[regime] = {"validation_fold_sizes": sizes, "excluded_rows": int(np.sum(assignment < 0)),
                          "scores": [{"family": family, "settings": settings, "geography": geo,
                                      "mae_eur": float(value),
                                      "fold_mae_eur": [float(s[i] / n) for s, n in zip(fold_scores, sizes, strict=True)]}
                                     for i, ((family, settings, geo), value) in enumerate(zip(GRID, total, strict=True))]}
    save(output / "report.json", {"regimes": report, "elapsed_seconds": round(time.monotonic() - start, 2)})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--development", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run(args.development, args.output)
