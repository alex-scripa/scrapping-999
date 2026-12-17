"""P-02 v2: decompose the v2 gain on the same temporal test window.

Every variant is fitted on the same training window and scored once on the same
test rows as p02_v2_train.py. Variants isolate one change at a time:
  baseline       - old R1 feature set (area, rooms, floors, 0.02-degree cells)
  nov_recipe     - November winner recipe (enriched geography, depth 6, 1000 it, lr .05, L2 10)
  nov_recipe_8k  - same recipe on ~8k training rows, active listings only (old data volume)
  full           - v2 features without neighbour prices
  neighbours     - v2 model (all features + neighbour prices)
Paired group bootstrap gives intervals for MAE differences against v2.
"""
import json
from pathlib import Path
import random

import numpy as np
from catboost import CatBoostRegressor, Pool

import p02_v2_train as v2

OUT = Path("runtime/exports/p02-v2-20261212")


def fit_predict(mode, train, test, nb_train, nb_test, iterations, **params):
    x, cats, names = v2.matrix(train, mode, nb_train)
    z, _, _ = v2.matrix(test, mode, nb_test)
    config = dict(depth=8, learning_rate=.06, l2_leaf_reg=6) | params
    m = CatBoostRegressor(loss_function="RMSE", iterations=iterations, random_seed=v2.SEED,
                          thread_count=v2.THREADS, allow_writing_files=False, verbose=False, **config)
    m.fit(Pool(x, np.log(v2.target(train)), cat_features=cats, feature_names=names))
    return np.exp(m.predict(Pool(z, cat_features=cats, feature_names=names)))


def main():
    manifest = json.loads((OUT / "manifest.json").read_text(encoding="utf-8"))
    rows, _ = v2.clean(v2.load(OUT / "dataset.csv"))
    v2.unit_groups(rows)
    parts, _ = v2.split(rows)
    train, test = parts["fit"] + parts["valid"], parts["test"]
    for r in train:
        r["_fold"] = int(v2.hashlib.sha256(r["group"].encode()).hexdigest()[:8], 16) % 5
    refs = v2.Neighbours(train)
    nb_train, nb_test = refs.features(train, own_fold=True), refs.features(test)

    groups = sorted({r["group"] for r in train if r["is_active"] == "t"})
    random.Random(v2.SEED).shuffle(groups)
    small = []
    by_group = {}
    for r in train:
        if r["is_active"] == "t":
            by_group.setdefault(r["group"], []).append(r)
    for g in groups:
        if len(small) >= 8038:
            break
        small += by_group[g]

    it = manifest["selection"]
    preds = {
        "baseline": fit_predict("baseline", train, test, None, None, it["baseline"]["best_iteration"]),
        "nov_recipe": fit_predict("full", train, test, None, None, 1000, depth=6, learning_rate=.05, l2_leaf_reg=10),
        "nov_recipe_8k": fit_predict("full", small, test, None, None, 1000, depth=6, learning_rate=.05, l2_leaf_reg=10),
        "full": fit_predict("full", train, test, None, None, it["full"]["best_iteration"]),
        "neighbours": fit_predict("neighbours", train, test, nb_train, nb_test, it["neighbours"]["best_iteration"]),
    }
    y = v2.target(test)
    test_groups = np.array([r["group"] for r in test])
    unique = np.unique(test_groups)
    index = {g: np.flatnonzero(test_groups == g) for g in unique}
    rng = np.random.default_rng(v2.SEED)
    draws = [np.concatenate([index[g] for g in rng.choice(unique, len(unique))]) for _ in range(2000)]
    result = {"test_rows": int(len(y)), "train_rows": len(train), "train_rows_8k_variant": len(small), "variants": {}}
    best = np.abs(preds["neighbours"] - y)
    for name, p in preds.items():
        err = np.abs(p - y)
        diffs = [float(err[d].mean() - best[d].mean()) for d in draws]
        result["variants"][name] = {**v2.metrics(y, p),
            "mae_minus_v2_eur": float(err.mean() - best.mean()),
            "mae_minus_v2_ci95": [float(np.percentile(diffs, 2.5)), float(np.percentile(diffs, 97.5))],
            "v2_better_rows_pct": float(np.mean(best < err) * 100)}
        print(name, json.dumps({k: round(v, 1) if isinstance(v, float) else v
                                for k, v in result["variants"][name].items()}), flush=True)
    (OUT / "comparison.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
