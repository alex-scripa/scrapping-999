"""Descriptive comparison on the unreviewed November 10 pilot preview."""
import csv
import json
from pathlib import Path

from catboost import CatBoostRegressor
import numpy as np

from p02_evaluate_frozen_geography import FROZEN_SHA, paired_interval
from p02_lightweight_comparables import matrix, metrics
from p02_lightweight_experiment import digest


ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "runtime/exports/p02-pilot-review-bundle-20261110"
MODELS = ROOT / "runtime/exports/p02-geography-candidate-r1"
OUTPUT = ROOT / "runtime/exports/p02-pilot-interim-20261114"


def main():
    bundle = json.loads((BUNDLE / "bundle.json").read_text())
    if (digest(BUNDLE / "pending.csv") != bundle["pending_sha256"]
            or digest(BUNDLE / "card-review.json") != bundle["card_review_sha256"]
            or digest(MODELS / "manifest.json") != FROZEN_SHA):
        raise ValueError("Changed input artifact")
    with (BUNDLE / "pending.csv").open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    review = json.loads((BUNDLE / "card-review.json").read_text())
    cases = review["cases"]
    if (len(rows) != 41 or len(cases) != len(rows)
            or len({row["group_key"] for row in rows}) != len(rows)
            or [row["group_key"] for row in rows] != [case["group_key"] for case in cases]):
        raise ValueError("Unlinked review records")
    specs = json.loads((MODELS / "manifest.json").read_text())["artifacts"]
    for spec in specs.values():
        if digest(MODELS / spec["file"]) != spec["sha256"]:
            raise ValueError("Model digest mismatch")
    OUTPUT.mkdir(exist_ok=False)
    # Mark these labels consumed before prediction, without changing the formal evaluator.
    with (OUTPUT / "started.json").open("x", encoding="utf-8") as stream:
        json.dump({"bundle_sha256": digest(BUNDLE / "bundle.json"),
                   "pending_sha256": bundle["pending_sha256"],
                   "model_manifest_sha256": FROZEN_SHA,
                   "evaluation_status": "INTERIM_UNVERIFIED_IDENTITIES",
                   "fresh_independent_followup": "Exclude every object present at or before this capture, including reposts.",
                   "prior_capture": bundle["captured_at"]}, stream, indent=2)
    target = matrix(rows, ("target_eur",))[:, 0]
    predictions = {}
    for label, spec in specs.items():
        model = CatBoostRegressor()
        model.load_model(str(MODELS / spec["file"]))
        values = np.exp(model.predict(matrix(rows, spec["feature_order"]), thread_count=2))
        if not np.all(np.isfinite(values)):
            raise ValueError("Non-finite prediction")
        predictions[label] = values
    subsets = {"all_pending": np.ones(len(rows), dtype=bool),
               **{name: np.array([case["screening"] == name for case in cases])
                  for name in ("no_screening_match", "only_conflicting_pairs", "possible_match")},
               "price_ge_180k": target >= 180000}
    results = {}
    for name, mask in subsets.items():
        if not np.any(mask):
            continue
        scores = {label: metrics(target[mask], values[mask]) for label, values in predictions.items()}
        results[name] = {
            "metrics": scores,
            "mae_improvement_eur": scores["without_geography"]["mae_eur"] - scores["with_geography"]["mae_eur"],
            "descriptive_95pct_interval_eur": paired_interval(
                target[mask], predictions["without_geography"][mask],
                predictions["with_geography"][mask],
                [row["group_key"] for row, include in zip(rows, mask, strict=True) if include]),
        }
    report = {
        "status": "INTERIM_UNVERIFIED_IDENTITIES_NOT_FINAL_PILOT",
        "bundle_sha256": digest(BUNDLE / "bundle.json"), "model_manifest_sha256": FROZEN_SHA,
        "runner_sha256": digest(Path(__file__)), "source_capture": bundle["captured_at"],
        "results": results,
        "limitations": "Small, nonrandom preview. Identity unreviewed, groups may be dependent. Intervals descriptive. Formal approval count remains zero.",
    }
    with (OUTPUT / "report.json").open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
    print(json.dumps(report))


if __name__ == "__main__":
    main()
