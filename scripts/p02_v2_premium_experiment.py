"""P-02 v2: does the expensive segment need its own model?

All variants use the v2 windows, features and neighbour prices and are scored once on the
same later test window. Routing never looks at the asking price (unknown at prediction
time for a fair comparison): rows are routed by the global model's own prediction.
  global      - the v2 model as is
  calibrated  - global prediction passed through a monotone log-log correction per predicted
                price band, fitted on the calibration window (fixes shrinkage of expensive flats)
  specialist  - a second model trained only on training rows priced >= 110k EUR, used for test
                rows whose global prediction is >= 150k EUR
  weighted    - one global model with sample weights growing with price (expensive rows count more)
Bands are reported both by actual price (diagnosis) and by predicted price (what routing sees).
"""
import json
import time
from pathlib import Path

import numpy as np
from catboost import CatBoostRegressor, Pool

import p02_v2_train as v2

OUT = Path("runtime/exports/p02-v2-20261212")
ROUTE_AT = 150_000
SPECIALIST_MIN = 110_000
BANDS = (("below_60k", 0, 60_000), ("60k_120k", 60_000, 120_000), ("120k_180k", 120_000, 180_000),
         ("180k_plus", 180_000, float("inf")))


def fit(train, nb_train, iterations, weights=None):
    x, cats, names = v2.matrix(train, "neighbours", nb_train)
    m = CatBoostRegressor(loss_function="RMSE", iterations=iterations, depth=8, learning_rate=.06, l2_leaf_reg=6,
                          random_seed=v2.SEED, thread_count=v2.THREADS, allow_writing_files=False, verbose=False)
    m.fit(Pool(x, np.log(v2.target(train)), cat_features=cats, feature_names=names, weight=weights))
    return m, cats, names


def predict(model, rows, nb):
    m, cats, names = model
    x, _, _ = v2.matrix(rows, "neighbours", nb)
    return np.exp(m.predict(Pool(x, cat_features=cats, feature_names=names)))


def band_calibration(pred_cal, y_cal):
    """Per predicted band: log(y) = a + b*log(p) by least squares; identity where a band is thin."""
    out = []
    for _, lo, hi in BANDS:
        m = (pred_cal >= lo) & (pred_cal < hi)
        if m.sum() < 80:
            out.append((lo, hi, 0.0, 1.0))
            continue
        b, a = np.polyfit(np.log(pred_cal[m]), np.log(y_cal[m]), 1)
        out.append((lo, hi, float(a), float(b)))
    return out


def apply_calibration(pred, table):
    result = pred.copy()
    for lo, hi, a, b in table:
        m = (pred >= lo) & (pred < hi)
        result[m] = np.exp(a + b * np.log(pred[m]))
    return result


def report(y, pred_global, preds):
    def by(mask_of):
        return {name: {variant: v2.metrics(y[m], p[m]) for variant, p in preds.items()}
                for name, lo, hi in BANDS for m in [mask_of(lo, hi)] if m.sum() >= 20}
    return {"overall": {variant: v2.metrics(y, p) for variant, p in preds.items()},
            "by_actual_price": by(lambda lo, hi: (y >= lo) & (y < hi)),
            "by_predicted_price": by(lambda lo, hi: (pred_global >= lo) & (pred_global < hi))}


def main():
    started = time.monotonic()
    rows, _ = v2.clean(v2.load(OUT / "dataset.csv"))
    v2.unit_groups(rows)
    parts, _ = v2.split(rows)
    train = parts["fit"] + parts["valid"]
    cal, test = parts["calibration"], parts["test"]
    import hashlib
    for r in train:
        r["_fold"] = int(hashlib.sha256(r["group"].encode()).hexdigest()[:8], 16) % 5
    refs = v2.Neighbours(train)
    nb_train, nb_cal, nb_test = refs.features(train, own_fold=True), refs.features(cal), refs.features(test)
    iterations = json.loads((OUT / "manifest.json").read_text())["selection"]["neighbours"]["best_iteration"]

    glob = fit(train, nb_train, iterations)
    p_test, p_cal = predict(glob, test, nb_test), predict(glob, cal, nb_cal)
    y, y_cal = v2.target(test), v2.target(cal)

    table = band_calibration(p_cal, y_cal)
    calibrated = apply_calibration(p_test, table)

    rich = v2.target(train) >= SPECIALIST_MIN
    spec_rows = [r for r, keep in zip(train, rich) if keep]
    spec = fit(spec_rows, nb_train[rich], iterations)
    route = p_test >= ROUTE_AT
    specialist = p_test.copy()
    specialist[route] = predict(spec, [r for r, m in zip(test, route) if m], nb_test[route])

    w = np.clip(v2.target(train) / 100_000, 0.5, 3.0)
    weighted = predict(fit(train, nb_train, iterations, weights=w), test, nb_test)

    preds = {"global": p_test, "calibrated": calibrated, "specialist": specialist, "weighted": weighted}
    result = {"route_at_predicted_eur": ROUTE_AT, "specialist_trained_on_eur_at_least": SPECIALIST_MIN,
              "specialist_training_rows": int(rich.sum()), "routed_test_rows": int(route.sum()),
              "calibration_table": [{"from": lo, "to": None if hi == float("inf") else hi, "a": a, "b": b}
                                    for lo, hi, a, b in table],
              **report(y, p_test, preds), "elapsed_seconds": round(time.monotonic() - started, 1)}
    (OUT / "premium-experiment.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    for section in ("overall",):
        print(section, {k: round(v["mae_eur"]) for k, v in result[section].items()})
    for section in ("by_actual_price", "by_predicted_price"):
        for band, variants in result[section].items():
            print(section, band, {k: (round(v["mae_eur"]), round(v["median_ape_pct"], 1), round(v["mean_error_eur"]))
                                  for k, v in variants.items()}, variants["global"]["rows"])


if __name__ == "__main__":
    main()
