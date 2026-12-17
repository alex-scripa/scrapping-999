"""Bounded development-only comparison and group-calibrated uncertainty study."""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
import math
from pathlib import Path
import random
import time

from catboost import CatBoostRegressor, Pool, __version__
import numpy as np
from scipy.spatial import cKDTree

from p02_geography_search import spatial_folds
from p02_improvement_data import read_csv, write_json
from p02_isolated_model_search import development_folds
from p02_lightweight_comparables import matrix, metrics
from p02_lightweight_experiment import FEATURES, digest

SEED = 20261117
ROOT = Path("runtime/exports/p02-improvement-20261117")
EXTRA_NUM = ("bathrooms", "living_area_m2", "kitchen_area_m2", "ceiling_height_m", "balcony_count")
STRUCT_CAT = ("housing_stock", "building_type", "layout_type", "condition_normalized", "renovation_level", "move_in_ready")
GEO_CAT = ("region", "city", "district")
# mode, depth, iterations, learning rate, L2, loss
GRID = [
    ("old_structural", 8, 900, .06, 10, "log_rmse"),
    ("old_geography", 8, 900, .06, 10, "log_rmse"),
    ("structural", 8, 700, .06, 10, "log_rmse"),
    ("geography", 8, 700, .06, 10, "log_rmse"),
    ("multiscale", 8, 700, .06, 10, "log_rmse"),
    ("neighbors", 8, 700, .06, 10, "log_rmse"),
    ("geography", 6, 1000, .05, 10, "log_rmse"),
    ("neighbors", 6, 1000, .05, 10, "log_rmse"),
    ("geography", 6, 700, .06, 10, "eur_mae"),
    ("neighbors", 6, 700, .06, 10, "eur_mae"),
]


def partition(rows):
    keys = sorted({r["group"] for r in rows})
    random.Random(SEED).shuffle(keys)
    a, b = int(.6 * len(keys)), int(.8 * len(keys))
    lookup = {g: "fit" if i < a else "calibration" if i < b else "assessment" for i, g in enumerate(keys)}
    return {name: [r for r in rows if lookup[r["group"]] == name]
            for name in ("fit", "calibration", "assessment")}


def numeric(row, key):
    return float(row[key]) if row.get(key) not in (None, "") else np.nan


def coord(rows):
    return matrix(rows, ("latitude", "longitude")) * [111.0, 75.0]


def neighbor_features(queries, refs, training):
    """Group/bucket excluded, fold-training-only target features and support."""
    if not refs:
        raise ValueError("No training references")
    xy = coord(refs)
    tree = cKDTree(xy)
    area = matrix(refs, ("total_area_m2",))[:, 0]
    rooms = matrix(refs, ("rooms",))[:, 0]
    prices = matrix(refs, ("target_eur",))[:, 0] / area
    groups = np.array([str(r["group"]) for r in refs])
    buckets = np.array([int(hashlib.sha256(g.encode()).hexdigest()[:8], 16) % 5 for g in groups])
    result = []
    for q, point in zip(queries, coord(queries), strict=True):
        a, rm = numeric(q, "total_area_m2"), numeric(q, "rooms")
        indexes = np.asarray(tree.query_ball_point(point, 5), dtype=int)
        eligible = (groups[indexes] != str(q["group"])) & (np.abs(rooms[indexes] - rm) <= 1)
        eligible &= (area[indexes] >= .75 * a) & (area[indexes] <= 1.25 * a)
        if training:
            bucket = int(hashlib.sha256(str(q["group"]).encode()).hexdigest()[:8], 16) % 5
            eligible &= buckets[indexes] != bucket
        indexes = indexes[eligible]
        dist = np.sqrt(np.sum((xy[indexes] - point) ** 2, axis=1))
        ordered = indexes[np.argsort(dist, kind="stable")]
        chosen = {}
        for i in ordered:
            chosen.setdefault(groups[i], int(i))
            if len(chosen) == 25:
                break
        values = prices[list(chosen.values())]
        count = len(values)
        median = float(np.median(values)) if count >= 3 else np.nan
        result.append((median, median * a, count, float(np.std(values)) if count >= 3 else np.nan))
    return np.asarray(result)


def make_features(rows, refs, mode, training=False):
    old_fields = list(FEATURES)
    if mode.startswith("old_"):
        fields = old_fields + (["geo_lat_cell", "geo_lon_cell"] if mode == "old_geography" else [])
        return matrix(rows, fields), [], fields
    fields = [*old_fields, *EXTRA_NUM, "area_per_room", "floor_fraction", "top_floor", "floor_inconsistent"]
    if mode != "structural":
        fields += ["latitude", "longitude", "geo_lat_cell", "geo_lon_cell"]
    categories = list(STRUCT_CAT) + (list(GEO_CAT) if mode != "structural" else [])
    if mode == "multiscale":
        categories += ["cell_002", "cell_005", "cell_010"]
    values = []
    for r in rows:
        floor, total = numeric(r, "floor"), numeric(r, "floors_total")
        a, rm = numeric(r, "total_area_m2"), numeric(r, "rooms")
        derived = {"area_per_room": a / rm, "floor_fraction": floor / total,
                   "top_floor": float(floor == total) if np.isfinite(floor) else np.nan,
                   "floor_inconsistent": float(floor > total) if np.isfinite(floor) else np.nan}
        row = [derived[k] if k in derived else numeric(r, k) for k in fields]
        row += [str(r.get(k) or "__missing__") for k in categories if not k.startswith("cell_")]
        if mode == "multiscale":
            row += [f"{math.floor(numeric(r, 'latitude') / w)}:{math.floor(numeric(r, 'longitude') / w)}"
                    for w in (.02, .05, .1)]
        values.append(row)
    x = np.asarray(values, dtype=object)
    cat = list(range(len(fields), len(fields) + len(categories)))
    names = fields + categories
    if mode == "neighbors":
        x = np.column_stack((x, neighbor_features(rows, refs, training)))
        names += ["neighbor_median_m2", "neighbor_total", "neighbor_groups", "neighbor_std_m2"]
    return x, cat, names


def fit_model(config, train, valid, quantiles=False):
    mode, depth, iterations, rate, reg, loss = config
    x, cat, names = make_features(train, train, mode, True)
    z, cat_z, names_z = make_features(valid, train, mode)
    assert cat == cat_z and names == names_z
    y = matrix(train, ("target_eur",))[:, 0]
    objective = "MultiQuantile:alpha=0.1,0.9" if quantiles else "MAE" if loss == "eur_mae" else "RMSE"
    model = CatBoostRegressor(depth=depth, iterations=iterations, learning_rate=rate, l2_leaf_reg=reg,
        loss_function=objective, thread_count=2, random_seed=SEED, allow_writing_files=False, verbose=False)
    model.fit(Pool(x, label=np.log(y) if quantiles or loss == "log_rmse" else y, cat_features=cat,
                   feature_names=names))
    pred = model.predict(Pool(z, cat_features=cat, feature_names=names), thread_count=2)
    pred = np.exp(pred) if quantiles or loss == "log_rmse" else pred
    if not np.all(np.isfinite(pred)) or np.any(pred <= 0):
        raise ValueError("Invalid model predictions")
    return model, pred, names, cat


def group_quantile(scores, groups, alpha=.1):
    values = defaultdict(list)
    for score, group in zip(scores, groups, strict=True):
        values[str(group)].append(float(score))
    maxima = sorted(max(v) for v in values.values())
    rank = math.ceil((len(maxima) + 1) * (1 - alpha))
    if not maxima or rank > len(maxima) or not np.all(np.isfinite(maxima)):
        raise ValueError("Insufficient finite calibration groups")
    return maxima[rank - 1], {"groups": len(maxima), "rank": rank, "alpha": alpha, "unit": "group maximum"}


def interval_metrics(y, low, high, groups):
    covered = (low <= y) & (y <= high)
    all_group = defaultdict(list)
    for g, v in zip(groups, covered, strict=True):
        all_group[str(g)].append(bool(v))
    return {"row_coverage_pct": float(100 * covered.mean()),
            "all_rows_in_group_coverage_pct": 100 * sum(all(v) for v in all_group.values()) / len(all_group),
            "median_width_eur": float(np.median(high - low)),
            "median_width_pct_of_price": float(np.median((high - low) / y) * 100)}


def duplicate_triage(rows):
    xy = coord(rows)
    counts = Counter()
    examples = defaultdict(list)
    for i, j in sorted(cKDTree(xy).query_pairs(.15)):
        a, b = rows[i], rows[j]
        if abs(numeric(a, "total_area_m2") - numeric(b, "total_area_m2")) > max(1, .02 * numeric(a, "total_area_m2")):
            continue
        known = [k for k in ("rooms", "floor", "floors_total") if a[k] and b[k]]
        if any(float(a[k]) != float(b[k]) for k in known):
            label = "conflicting_unit_features_manual_review_not_duplicate_proof"
        elif "floor" in known and "rooms" in known:
            label = "compatible_unit_features_possible_duplicate_manual_review"
        else:
            label = "insufficient_unit_features_manual_review"
        counts[label] += 1
        if len(examples[label]) < 20:
            examples[label].append({"left": a["row_key"], "right": b["row_key"],
                                   "same_conservative_group": a["group"] == b["group"]})
    return {"radius_m_approx": 150, "area_tolerance": "max(1m2, 2% of left area)",
            "counts": dict(counts), "examples": dict(examples),
            "decision": "No auto-merge, auto-approval or group relaxation; conflicts may be listing errors."}


def csv_save(path, rows, fields):
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fields)
        writer.writeheader()
        writer.writerows(rows)


def run(root):
    data_path = root / "development-enriched.csv"
    manifest = json.loads((root / "data-manifest.json").read_text())
    if digest(data_path) != manifest["enriched_sha256"]:
        raise ValueError("Enriched input changed")
    rows = read_csv(data_path)
    parts = partition(rows)
    if min(len(v) for v in parts.values()) < 500:
        raise ValueError("Insufficient partition rows")
    sets = [set(r["group"] for r in v) for v in parts.values()]
    if any(sets[i] & sets[j] for i in range(3) for j in range(i)):
        raise ValueError("Cross-partition groups")
    write_json(root / "experiment-plan.json", {"status": "LOCKED_BEFORE_FIT", "grid": GRID, "seed": SEED,
        "data_sha256": digest(data_path), "runner_sha256": digest(Path(__file__)), "catboost_version": __version__,
        "selection": "mean grouped/spatial pooled fit-only CV MAE, tie grid order", "splits": {
            k: {"rows": len(v), "groups": len({r['group'] for r in v})} for k, v in parts.items()},
        "assessment_limit": "Previously used development rows; not a clean unseen external test"})
    csv_save(root / "split-membership.csv", [{"row_key": r["row_key"], "group": r["group"], "partition": k}
             for k, part in parts.items() for r in part], ["row_key", "group", "partition"])
    write_json(root / "duplicate-triage.json", duplicate_triage(rows))
    fit = parts["fit"]
    records, aggregate = [], {}
    start = time.monotonic()
    for regime, assignment in (("grouped", development_folds(fit)), ("spatial", spatial_folds(fit))):
        scores = [[] for _ in GRID]
        sizes = []
        for fold in range(3):
            train = [r for r, f in zip(fit, assignment, strict=True) if f >= 0 and f != fold]
            valid = [r for r, f in zip(fit, assignment, strict=True) if f == fold]
            if {r["group"] for r in train} & {r["group"] for r in valid} or min(len(train), len(valid)) < 100:
                raise ValueError("Invalid CV group split")
            if regime == "spatial":
                cells = lambda part: {(int(r["geo_lat_cell"]) // 5, int(r["geo_lon_cell"]) // 5) for r in part}
                if cells(train) & cells(valid):
                    raise ValueError("Spatial block overlap")
            y = matrix(valid, ("target_eur",))[:, 0]
            sizes.append(len(valid))
            for ci, config in enumerate(GRID):
                model, pred, _, _ = fit_model(config, train, valid)
                scores[ci].append(float(np.abs(pred - y).sum()))
                records.extend({"regime": regime, "fold": fold, "candidate": ci, "row_key": r["row_key"],
                                "group": r["group"], "target_eur": yy, "prediction_eur": pp}
                               for r, yy, pp in zip(valid, y, pred, strict=True))
                print(f"{regime} fold={fold + 1} candidate={ci} MAE={np.abs(pred-y).mean():.0f}", flush=True)
            del model
        aggregate[regime] = {"fold_sizes": sizes, "excluded_rows": int(np.sum(assignment < 0)),
            "mae_eur": [sum(s) / sum(sizes) for s in scores],
            "fold_mae_eur": [[s / n for s, n in zip(items, sizes, strict=True)] for items in scores]}
    combined = (np.array(aggregate["grouped"]["mae_eur"]) + np.array(aggregate["spatial"]["mae_eur"])) / 2
    winner = int(np.argmin(combined))
    csv_save(root / "cv-predictions.csv", records, list(records[0]))
    write_json(root / "cv-results.json", {"regimes": aggregate, "combined_mae_eur": combined.tolist(),
        "winner_index": winner, "winner": GRID[winner], "elapsed_seconds": time.monotonic() - start})
    model_dir = root / "candidate"
    model_dir.mkdir()
    cal = parts["calibration"]
    ycal = matrix(cal, ("target_eur",))[:, 0]
    models, predictions_cal = {}, {}
    for name, config in (("old_structural_refit", GRID[0]), ("old_geography_refit", GRID[1]), ("candidate", GRID[winner])):
        model, pred, names, cat = fit_model(config, fit, cal)
        path = model_dir / f"{name}.cbm"
        model.save_model(str(path))
        models[name] = {"path": path.name, "sha256": digest(path), "config": config, "features": names, "cat_features": cat}
        predictions_cal[name] = pred
    quantile, bounds, names, cat = fit_model(GRID[winner], fit, cal, quantiles=True)
    quantile.save_model(str(model_dir / "quantile.cbm"))
    bounds = np.sort(bounds, axis=1)
    # Nonnegative correction preserves base quantile intervals when calibration already covers.
    cqr_score = np.maximum.reduce((bounds[:, 0] - ycal, ycal - bounds[:, 1], np.zeros(len(ycal))))
    correction, qinfo = group_quantile(cqr_score, [r["group"] for r in cal])
    point = predictions_cal["candidate"]
    rel, rel_info = group_quantile(np.abs(ycal - point) / np.maximum(point, 1), [r["group"] for r in cal])
    reference = model_dir / "training-reference.csv"
    csv_save(reference, fit, list(fit[0]))
    write_json(model_dir / "calibration.json", {"cqr_correction_eur": correction, "cqr": qinfo,
        "relative_correction": rel, "relative": rel_info, "calibration_rows": len(cal),
        "calibration_row_keys": [r["row_key"] for r in cal],
        "note": "Group-max split conformal; exchangeability not established for time/spatial shift."})
    models["quantile"] = {"path": "quantile.cbm", "sha256": digest(model_dir / "quantile.cbm"),
        "config": GRID[winner], "features": names, "cat_features": cat, "quantiles": [.1, .9]}
    write_json(model_dir / "manifest.json", {"status": "FROZEN_BEFORE_WITHIN_RUN_ASSESSMENT", "models": models,
        "training_reference_sha256": digest(reference), "calibration_sha256": digest(model_dir / "calibration.json"),
        "source_runner_sha256": digest(Path(__file__)), "source_data_sha256": digest(data_path),
        "cv_results_sha256": digest(root / "cv-results.json"), "scope": "Exploratory apartment SALE EUR; identity unverified"})
    # Assessment and readback use only serialized models and pinned training references.
    assess(root, parts["assessment"])


def predict_package(package, rows):
    manifest = json.loads((package / "manifest.json").read_text())
    if digest(package / "training-reference.csv") != manifest["training_reference_sha256"] or digest(package / "calibration.json") != manifest["calibration_sha256"]:
        raise ValueError("Changed package references/calibration")
    refs = read_csv(package / "training-reference.csv")
    predictions = {}
    for name, spec in manifest["models"].items():
        path = package / spec["path"]
        if digest(path) != spec["sha256"]:
            raise ValueError("Changed serialized model")
        x, cat, names = make_features(rows, refs, spec["config"][0])
        if names != spec["features"] or cat != spec["cat_features"]:
            raise ValueError("Feature contract mismatch")
        model = CatBoostRegressor()
        model.load_model(str(path))
        value = model.predict(Pool(x, cat_features=cat, feature_names=names), thread_count=2)
        predictions[name] = np.exp(value) if name == "quantile" or spec["config"][-1] == "log_rmse" else value
    return predictions, json.loads((package / "calibration.json").read_text()), refs


def assess(root, rows):
    package = root / "candidate"
    write_json(root / "assessment-started.json", {"package_manifest_sha256": digest(package / "manifest.json"),
               "assessment_row_keys_sha256": hashlib.sha256(json.dumps([r["row_key"] for r in rows]).encode()).hexdigest()})
    predictions, cal, refs = predict_package(package, rows)
    y = matrix(rows, ("target_eur",))[:, 0]
    groups = [r["group"] for r in rows]
    bounds = np.sort(predictions.pop("quantile"), axis=1)
    low = np.maximum(0, bounds[:, 0] - cal["cqr_correction_eur"])
    high = bounds[:, 1] + cal["cqr_correction_eur"]
    point = predictions["candidate"]
    rlow, rhigh = np.maximum(0, point * (1 - cal["relative_correction"])), point * (1 + cal["relative_correction"])
    # Support uses only non-target compatibility count, independent of prediction error.
    support = neighbor_features(rows, refs, False)[:, 2]
    labels = np.where(support < 3, "low", np.where(support < 10, "medium", "high"))
    output = [{"row_key": r["row_key"], "group": r["group"], "target_eur": yy,
        **{name: float(pred[i]) for name, pred in predictions.items()},
        "cqr_low": low[i], "cqr_high": high[i], "relative_low": rlow[i], "relative_high": rhigh[i],
        "support_groups": int(support[i]), "support_label": str(labels[i])}
        for i, (r, yy) in enumerate(zip(rows, y, strict=True))]
    csv_save(root / "assessment-predictions.csv", output, list(output[0]))
    result = {"status": "WITHIN_RUN_ASSESSMENT_NOT_EXTERNAL_TEST", "metrics": {name: metrics(y, p) for name, p in predictions.items()},
        "cqr_90": interval_metrics(y, low, high, groups), "relative_90": interval_metrics(y, rlow, rhigh, groups),
        "support": {label: {"rows": int(np.sum(labels == label)), "metrics": metrics(y[labels == label], point[labels == label]),
                           "interval": interval_metrics(y[labels == label], low[labels == label], np.array(high)[labels == label], np.array(groups)[labels == label])}
                    for label in ("low", "medium", "high") if np.any(labels == label)},
        "price_bins": {name: {k: metrics(y[mask], pred[mask]) for k, pred in predictions.items()}
                       for name, mask in (("below_180k", y < 180000), ("at_least_180k", y >= 180000)) if mask.any()},
        "limitations": "Prior development reuse; physical identity unreviewed; group maxima conservative; no temporal guarantee; no production promotion."}
    write_json(root / "assessment-results.json", result)
    print(json.dumps({"winner": json.loads((root / 'cv-results.json').read_text())["winner"], "assessment": result}), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    run(parser.parse_args().root)
