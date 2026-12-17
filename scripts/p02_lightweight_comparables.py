"""Add group-isolated comparable prices to the fixed P-02 exploratory split."""
import argparse
import csv
import json
from pathlib import Path

from catboost import CatBoostRegressor
import numpy as np

from p02_lightweight_experiment import FEATURES, SEED, digest


DATASET_SHA = "b69485abdddb496c296cda259c965614841c3eb3f2aa2e7c961a495b45468174"
MODELS = {
    "without_geo": "77797c4a438e13c68a90a4bf28da1c4dd56f21373802ea006db4e4e2e3896c53",
    "with_geo": "665f17a95e1faa80e9cdc8e4005bbe76711a6ce276f3bcadc15f24220169edde",
}
GEO = ("geo_lat_cell", "geo_lon_cell")


def matrix(rows, fields):
    return np.array([[float(row[key]) if row[key] else np.nan for key in fields] for row in rows])


def comparables(queries, references, training):
    """Return neighbor median EUR/m² and number of distinct contributing groups."""
    ref_geo = matrix(references, GEO)
    ref_area, ref_rooms = matrix(references, FEATURES[:2]).T
    ref_groups = np.array([int(row["group"]) for row in references])
    ref_price_m2 = matrix(references, ("target_eur",))[:, 0] / ref_area
    results = []
    for row, geo in zip(queries, matrix(queries, GEO), strict=True):
        group = int(row["group"])
        delta = (ref_geo - geo) * [2.22, 1.50]
        distance_sq = np.sum(delta ** 2, axis=1)
        area, rooms = float(row["total_area_m2"]), float(row["rooms"])
        eligible = ((distance_sq <= 5 ** 2) & (ref_groups != group)
                    & (np.abs(ref_rooms - rooms) <= 1)
                    & (ref_area >= area * 0.75) & (ref_area <= area * 1.25))
        if training:
            eligible &= ref_groups % 5 != group % 5
        candidates = np.flatnonzero(eligible)
        order = np.argsort(distance_sq[candidates], kind="stable")
        chosen = {}
        for index in candidates[order]:
            chosen.setdefault(int(ref_groups[index]), float(ref_price_m2[index]))
            if len(chosen) == 15:
                break
        count = len(chosen)
        results.append((float(np.median(list(chosen.values()))) if count >= 3 else np.nan, count))
    return np.asarray(results)


def metrics(target, prediction):
    residual = prediction - target
    error = np.abs(residual)
    return {
        "rows": len(target), "mae_eur": float(error.mean()),
        "median_ape_pct": float(100 * np.median(error / target)),
        "wape_pct": float(100 * error.sum() / target.sum()),
        "bias_eur": float(residual.mean()),
        "within_5_pct": float(100 * np.mean(error / target <= 0.05)),
    }


def paired_group_interval(target, before, after, groups):
    _, indexes = np.unique(groups, return_inverse=True)
    counts = np.bincount(indexes)
    improvements = np.bincount(indexes, weights=np.abs(before - target) - np.abs(after - target))
    picks = np.random.default_rng(SEED).integers(0, len(counts), size=(2000, len(counts)))
    draws = improvements[picks].sum(axis=1) / counts[picks].sum(axis=1)
    return np.percentile(draws, [2.5, 97.5]).tolist()


def diagnostics(rows, target, predictions):
    coords = matrix(rows, GEO).astype(int)
    # Aggregate 5 x 5 input cells to avoid interpreting sparse individual cells.
    zones = [f"{lat}:{lon}" for lat, lon in coords // 5]
    prices = np.digitize(target, [70_000, 120_000, 180_000])
    areas = np.digitize(matrix(rows, FEATURES[:1])[:, 0], [45, 65, 90])
    results = {}
    for name, labels in (("geo_zones", zones), ("price_eur_bins", prices), ("area_m2_bins", areas)):
        labels = np.asarray(labels)
        results[name] = {
            str(label): {model: metrics(target[labels == label], prediction[labels == label])
                         for model, prediction in predictions.items()}
            for label in np.unique(labels) if np.count_nonzero(labels == label) >= 15
        }
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--r1", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    dataset = args.r1 / "dataset.csv"
    if digest(dataset) != DATASET_SHA:
        raise ValueError("Unexpected R1 dataset")
    with dataset.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    train = [row for row in rows if row["split"] == "train"]
    valid = [row for row in rows if row["split"] == "validation"]
    if (len(train), len(valid)) != (2949, 551) or {r["group"] for r in train} & {r["group"] for r in valid}:
        raise ValueError("Unexpected split")
    target = matrix(valid, ("target_eur",))[:, 0]
    predictions = {}
    for name, fields in (("without_geo", FEATURES), ("with_geo", (*FEATURES, *GEO))):
        path = args.r1 / f"{name}.cbm"
        if digest(path) != MODELS[name]:
            raise ValueError(f"Unexpected {name} model")
        model = CatBoostRegressor()
        model.load_model(str(path))
        predictions[name] = np.exp(model.predict(matrix(valid, fields), thread_count=2))

    train_neighbors = comparables(train, train, training=True)
    valid_neighbors = comparables(valid, train, training=False)
    params = dict(iterations=150, depth=5, learning_rate=0.08, random_seed=SEED,
                  thread_count=2, allow_writing_files=False, verbose=False)
    model = CatBoostRegressor(**params)
    model.fit(np.column_stack((matrix(train, (*FEATURES, *GEO)), train_neighbors)),
              np.log(matrix(train, ("target_eur",))[:, 0]))
    predictions["with_geo_and_comparables"] = np.exp(model.predict(
        np.column_stack((matrix(valid, (*FEATURES, *GEO)), valid_neighbors)), thread_count=2))
    report = {
        "status": "EXPLORATORY_LEGACY_UNVERIFIED_IDENTITY_REUSED_VALIDATION",
        "dataset_sha256": DATASET_SHA, "baseline_model_sha256": MODELS, "parameters": params,
        "train_rows": len(train), "validation_rows": len(valid),
        "coverage": {"train": int(np.count_nonzero(train_neighbors[:, 1] >= 3)),
                     "validation": int(np.count_nonzero(valid_neighbors[:, 1] >= 3))},
        "metrics": {key: metrics(target, value) for key, value in predictions.items()},
        "paired_mae_improvement_eur_95pct_group_bootstrap": paired_group_interval(
            target, predictions["with_geo"], predictions["with_geo_and_comparables"], [r["group"] for r in valid]),
        "diagnostics": diagnostics(valid, target, predictions),
    }
    args.output.mkdir(parents=True, exist_ok=False)
    model.save_model(str(args.output / "with_geo_and_comparables.cbm"))
    (args.output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "diagnostics"}))


if __name__ == "__main__":
    main()
