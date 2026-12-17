"""Freeze the spatial-CV candidate and its matched no-geography control."""
import argparse
import csv
import json
from pathlib import Path
import time

from catboost import CatBoostRegressor, __version__
import numpy as np

from p02_geography_search import DEV_SHA, SEED
from p02_lightweight_comparables import GEO, matrix
from p02_lightweight_experiment import FEATURES, digest


SCORES_SHA = "ade63fc3c704c1bd8ebf3344788b382658302497a4042fc00fc33955050b03fe"
SETTINGS = {
    "loss_function": "RMSE", "depth": 8, "iterations": 900, "learning_rate": 0.06,
    "l2_leaf_reg": 10, "thread_count": 2, "random_seed": SEED,
    "allow_writing_files": False, "verbose": False,
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--development", type=Path, required=True)
    parser.add_argument("--scores", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if digest(args.development) != DEV_SHA or digest(args.scores) != SCORES_SHA:
        raise ValueError("Development or search report hash mismatch")
    scores = json.loads(args.scores.read_text(encoding="utf-8"))["regimes"]["spatial_blocks"]["scores"]
    winner = min(scores, key=lambda score: score["mae_eur"])
    if (winner["family"], winner["geography"], winner["settings"]) != (
        "catboost", "numeric", [8, 900, 0.06, 10, "log_rmse"]
    ):
        raise ValueError("Frozen configuration does not match the spatial CV winner")
    with args.development.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) != 8038:
        raise ValueError("Unexpected development row count")
    start = time.monotonic()
    target = np.log(matrix(rows, ("target_eur",))[:, 0])
    args.output.mkdir(parents=True, exist_ok=False)
    artifacts = {}
    for name, fields in (("with_geography", (*FEATURES, *GEO)), ("without_geography", FEATURES)):
        values = matrix(rows, fields)
        model = CatBoostRegressor(**SETTINGS)
        model.fit(values, target)
        before = model.predict(values[:64], thread_count=2)
        path = args.output / f"{name}.cbm"
        model.save_model(str(path))
        restored = CatBoostRegressor()
        restored.load_model(str(path))
        after = restored.predict(values[:64], thread_count=2)
        if not np.all(np.isfinite(np.exp(after))):
            raise ValueError("Non-finite prediction in artifact check")
        np.testing.assert_array_equal(before, after)
        artifacts[name] = {
            "file": path.name, "sha256": digest(path), "feature_order": fields,
            "readback": "64 development predictions match exactly",
        }
    manifest = {
        "status": "FROZEN_CANDIDATES_UNTESTED_ON_FRESH_DATA",
        "development_sha256": DEV_SHA, "search_report_sha256": SCORES_SHA,
        "runner_sha256": digest(Path(__file__)), "training_rows": len(rows),
        "catboost_version": __version__, "settings": SETTINGS, "target": "natural log of EUR asking price",
        "prediction": "exponentiate to return EUR", "artifacts": artifacts,
        "elapsed_seconds": round(time.monotonic() - start, 2),
    }
    with (args.output / "manifest.json").open("x", encoding="utf-8") as stream:
        json.dump(manifest, stream, indent=2)
        stream.write("\n")
    print(json.dumps(manifest))


if __name__ == "__main__":
    main()
