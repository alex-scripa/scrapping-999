"""Replay saved predictions/metrics and verify old artifacts, without fitting."""
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path

from catboost import CatBoostRegressor
import numpy as np

from p02_improvement_data import read_csv, write_json
from p02_improvement_study import GRID, ROOT, interval_metrics, partition, predict_package
from p02_lightweight_comparables import matrix, metrics
from p02_lightweight_experiment import digest


def main(output=None):
    old = json.loads(Path("docs/evidence/p02/improvement-20261117-old-artifacts.json").read_text())
    changed = [p for p, sha in old.items() if not Path(p).is_file() or digest(Path(p)) != sha]
    if changed:
        raise ValueError(f"Historical artifacts changed: {changed}")
    rows = read_csv(ROOT / "development-enriched.csv")
    parts = partition(rows)
    predrows = read_csv(ROOT / "assessment-predictions.csv")
    valid = parts["assessment"]
    if [r["row_key"] for r in predrows] != [r["row_key"] for r in valid]:
        raise ValueError("Assessment membership/order changed")
    preds, cal, refs = predict_package(ROOT / "candidate", valid)
    y = matrix(valid, ("target_eur",))[:, 0]
    target_csv = np.array([float(r["target_eur"]) for r in predrows])
    np.testing.assert_array_equal(target_csv, y)
    report = json.loads((ROOT / "assessment-results.json").read_text())
    exact = {}
    for name, values in preds.items():
        if name == "quantile":
            continue
        expected = np.array([float(r[name]) for r in predrows])
        np.testing.assert_array_equal(values, expected)
        exact[name] = float(np.max(np.abs(values - expected)))
        score = metrics(y, values)
        for metric, value in score.items():
            if not np.isclose(value, report["metrics"][name][metric], rtol=1e-12, atol=1e-9):
                raise ValueError("Stored metric mismatch")
    bounds = np.sort(preds["quantile"], axis=1)
    low, high = np.maximum(0, bounds[:, 0] - cal["cqr_correction_eur"]), bounds[:, 1] + cal["cqr_correction_eur"]
    np.testing.assert_array_equal(low, [float(r["cqr_low"]) for r in predrows])
    np.testing.assert_array_equal(high, [float(r["cqr_high"]) for r in predrows])
    # Reproduce calibration from the serialized package and calibration partition.
    from p02_improvement_study import group_quantile
    cal_preds, _, _ = predict_package(ROOT / "candidate", parts["calibration"])
    cal_y = matrix(parts["calibration"], ("target_eur",))[:, 0]
    cal_bounds = np.sort(cal_preds["quantile"], axis=1)
    cqr_score = np.maximum.reduce((cal_bounds[:, 0] - cal_y, cal_y - cal_bounds[:, 1], np.zeros(len(cal_y))))
    reproduced_cqr, _ = group_quantile(cqr_score, [r["group"] for r in parts["calibration"]])
    reproduced_rel, _ = group_quantile(np.abs(cal_y - cal_preds["candidate"]) / np.maximum(cal_preds["candidate"], 1),
                                     [r["group"] for r in parts["calibration"]])
    np.testing.assert_equal(reproduced_cqr, cal["cqr_correction_eur"])
    np.testing.assert_equal(reproduced_rel, cal["relative_correction"])
    cvrows = read_csv(ROOT / "cv-predictions.csv")
    cv = json.loads((ROOT / "cv-results.json").read_text())
    cv_scores = {}
    for regime in ("grouped", "spatial"):
        cv_scores[regime] = []
        for i in range(len(GRID)):
            part = [r for r in cvrows if r["regime"] == regime and int(r["candidate"]) == i]
            score = np.mean([abs(float(r["prediction_eur"]) - float(r["target_eur"])) for r in part])
            np.testing.assert_allclose(score, cv["regimes"][regime]["mae_eur"][i], rtol=1e-12)
            cv_scores[regime].append(float(score))
    selected = int(np.argmin((np.array(cv_scores["grouped"]) + cv_scores["spatial"]) / 2))
    assert selected == cv["winner_index"]
    group_values = defaultdict(list)
    delta = np.abs(preds["old_geography_refit"] - y) - np.abs(preds["candidate"] - y)
    for r, value in zip(valid, delta, strict=True):
        group_values[r["group"]].append(float(value))
    values = list(group_values.values())
    sums = np.array([sum(v) for v in values])
    counts = np.array([len(v) for v in values])
    rng = np.random.default_rng(20261117)
    draws = []
    for _ in range(2000):
        picked = rng.integers(0, len(values), len(values))
        draws.append(sums[picked].sum() / counts[picked].sum())
    features = {}
    manifest = json.loads((ROOT / "candidate/manifest.json").read_text())
    model = CatBoostRegressor()
    model.load_model(str(ROOT / "candidate" / manifest["models"]["candidate"]["path"]))
    features = dict(sorted(zip(manifest["models"]["candidate"]["features"],
                               model.get_feature_importance().tolist(), strict=True), key=lambda item: -item[1]))
    sizes = Counter(r["group"] for r in rows)
    summary = {"status": "REPLAY_PASS_NOT_PRODUCT_ACCEPTANCE", "historical_files_verified_unchanged": len(old),
        "saved_model_exact_readback_max_difference_eur": exact, "cv_winner_reproduced": selected,
        "serialized_models_calibration_corrections_exact_match": True,
        "assessment_groups": len(group_values), "candidate_vs_refit_geography_mae_improvement_eur": float(delta.mean()),
        "descriptive_paired_group_bootstrap_95pct_eur": np.percentile(draws, [2.5, 97.5]).tolist(),
        "largest_group_sizes": [n for _, n in sizes.most_common(10)],
        "partition_largest_groups": {name: max(Counter(r["group"] for r in part).values()) for name, part in parts.items()},
        "candidate_feature_importance_not_causal": features,
        "source_pins": {str(p).replace('\\', '/'): digest(p) for p in [Path(__file__),
            Path("scripts/p02_improvement_data.py"), Path("scripts/p02_improvement_study.py"), Path("scripts/p02_improvement_external.py"),
            Path("scripts/tests/test_p02_improvement_study.py")]}}
    write_json(output or ROOT / "verification.json", summary)
    print(json.dumps(summary))


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    main(parser.parse_args().output)
