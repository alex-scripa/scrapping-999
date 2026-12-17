"""P-02 v2: apartment-sale asking-price model trained on the full listing table.

Differences from the November study (improvement-20261117):
* uses all EUR apartment-sale listings (active and inactive), not an 8k active subset;
* evaluates on a strictly later time window (listings first seen after the training
  and calibration windows), excluding reposts of already known units;
* conservative unit groups join only identical units (object link or same point,
  floor, rooms and area), so buildings are not chained into city-sized groups;
* neighbour price features use only earlier/other-unit references;
* prediction intervals are split-conformal in log space (multiplicative), so
  their width scales with price instead of a single EUR offset;
* Latin/Cyrillic look-alike letters in categories are normalised.

Exploratory research artefact: it does not change acceptance state or publish a model.
"""
import argparse
import csv
import datetime as dt
import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path
import time

import numpy as np
from catboost import CatBoostRegressor, Pool, __version__ as CATBOOST_VERSION
from scipy.spatial import cKDTree

SEED = 20261212
TRAIN_END = dt.datetime(2026, 11, 1, tzinfo=dt.timezone.utc)
CAL_END = dt.datetime(2026, 11, 20, tzinfo=dt.timezone.utc)
VALID_START = dt.datetime(2026, 10, 15, tzinfo=dt.timezone.utc)  # early stopping / selection inside train
EPOCH = dt.datetime(2026, 7, 1, tzinfo=dt.timezone.utc)
# Rolling windows for scheduled retraining, counted back from the newest listing (same lengths as the study).
TEST_DAYS, CALIBRATION_DAYS, VALID_DAYS = 22, 19, 17


def configure_windows(valid_start, train_end, cal_end):
    """Override the fixed study windows (used by the trainer and by champion re-evaluation)."""
    global VALID_START, TRAIN_END, CAL_END
    VALID_START, TRAIN_END, CAL_END = valid_start, train_end, cal_end


def rolling_windows(newest):
    day = newest.replace(hour=0, minute=0, second=0, microsecond=0)
    cal_end = day - dt.timedelta(days=TEST_DAYS - 1)
    train_end = cal_end - dt.timedelta(days=CALIBRATION_DAYS)
    return train_end - dt.timedelta(days=VALID_DAYS), train_end, cal_end


def window_dates():
    return {"valid_start": VALID_START.isoformat(), "train_end": TRAIN_END.isoformat(), "cal_end": CAL_END.isoformat()}
THREADS = 4

NUMERIC = ("total_area_m2", "rooms", "floor", "floors_total", "bathrooms", "balcony_count",
           "ceiling_height_m", "living_area_m2", "kitchen_area_m2")
CATEGORICAL = ("housing_stock", "building_type", "layout_type", "condition_normalized",
               "renovation_level", "move_in_ready", "seller_category", "heating_type",
               "region", "city", "district")
# Facts sellers mention only in the description (Russian and Romanian). A flag is 1/0, or missing
# without a description. The text itself never becomes a feature, only these yes/no facts.
TEXT_FLAGS = {
    "kw_autonomous_heating": r"автономн|autonom",
    "kw_furniture": r"мебел|mobil",
    "kw_appliances": r"техник|electrocasnic|бытов",
    "kw_parking": r"парков|паркинг|гараж|parcare|garaj|parking",
    "kw_mortgage": r"ипотек|ipotec|prima cas",
    "kw_urgent": r"срочн|urgent",
    "kw_negotiable": r"торг|negociab",
    "kw_pool_sauna": r"бассейн|piscin|саун|saun",
    "kw_view": r"панорам|вид на |priveli",
    "kw_air_conditioning": r"кондиционер|condi[tț]ioner|aer condi",
    "kw_unfinished": r"без ремонт|f[aă]r[aă] repara|требует ремонт|necesit[aă] repar|бел(ый|ом) вариант|сер(ый|ом) вариант|varianta (alb|sur)",
    "kw_new_building": r"новостро|bloc nou|construc[tț]i[ea]? nou|сдан в эксплуат|dat [iî]n exploatare",
    "kw_designer": r"дизайн|design",
    "kw_terrace": r"терас|teras",
    "kw_fireplace": r"камин|[sș]emineu",
    "kw_pets": r"животн|animal",
}
TEXT_FLAG_PATTERNS = {k: re.compile(v) for k, v in TEXT_FLAGS.items()}
FLAGS = tuple(TEXT_FLAGS)
SUBTYPE = ("property_subtype",)

# Model segments. Apartment sale keeps the study's filters and features unchanged.
SEGMENTS = {
    "P02_APARTMENT_SALE": {
        "label": "Продажа квартир", "property_type": "APARTMENT", "offer_type": "SALE",
        "price": (5_000, 1_500_000), "area": (12, 350), "price_per_m2": (300, 6_000), "rooms": (1, 12),
        "numeric": NUMERIC + FLAGS, "bands": (60_000, 120_000, 180_000), "categorical": SUBTYPE,
    },
    "P02_APARTMENT_RENT_MONTHLY": {
        "label": "Аренда квартир помесячно", "property_type": "APARTMENT", "offer_type": "RENT_MONTHLY",
        "price": (80, 5_000), "area": (12, 350), "price_per_m2": (2, 40), "rooms": (1, 12),
        "numeric": NUMERIC + FLAGS, "bands": (400, 700, 1_000), "categorical": SUBTYPE,
    },
    "P02_HOUSE_SALE": {
        "label": "Продажа домов", "property_type": "HOUSE", "offer_type": "SALE",
        "price": (5_000, 2_000_000), "area": (20, 1_000), "price_per_m2": (50, 5_000), "rooms": (1, 30),
        # Houses: land, utilities and distance to the capital matter far more than for flats.
        "numeric": NUMERIC + ("land_area_m2", "dist_center_km") + FLAGS, "bands": (60_000, 120_000, 250_000),
        "categorical": ("gas_supply", "water_supply_type", "sewerage_type") + SUBTYPE,
    },
}
DEFAULT_SEGMENT = "P02_APARTMENT_SALE"



def band_masks(y, edges):
    """Price bands by actual price; apartment-sale keys stay as in the study for continuity."""
    a, b, c = edges
    if edges == (60_000, 120_000, 180_000):
        names = ("below_60k", "60k_120k", "120k_180k", "at_least_180k")
    else:
        names = (f"0_{a}", f"{a}_{b}", f"{b}_{c}", f"{c}_inf")
    return dict(zip(names, (y < a, (y >= a) & (y < b), (y >= b) & (y < c), y >= c)))


LOOKALIKE = str.maketrans({"a": "а", "c": "с", "e": "е", "o": "о", "p": "р", "x": "х",
                           "y": "у", "k": "к", "m": "м", "t": "т", "h": "н", "b": "в"})


def parse_time(text):
    return dt.datetime.fromisoformat(text.replace(" ", "T")) if text else None


def number(text):
    try:
        value = float(text)
    except (TypeError, ValueError):
        return math.nan
    return value if math.isfinite(value) else math.nan


def category(text):
    text = " ".join((text or "").split()).casefold()
    if not text:
        return "__missing__"
    if any("а" <= ch <= "я" or ch == "ё" for ch in text):
        text = text.translate(LOOKALIKE)
    return text.replace("ё", "е")


def load(path):
    """Rows in listing-id order: CatBoost results depend on row order, and PostgreSQL returns rows
    in whatever physical order it has, so an unsorted export retrains to a different model."""
    with path.open(encoding="utf-8", newline="") as stream:
        return sorted(csv.DictReader(stream), key=lambda r: int(r["row_key"]))


def clean(rows, segment=DEFAULT_SEGMENT):
    """Plausibility filters; every exclusion is counted, nothing is filtered by model error."""
    seg = SEGMENTS[segment]
    (p_lo, p_hi), (a_lo, a_hi), (m_lo, m_hi), (r_lo, r_hi) = seg["price"], seg["area"], seg["price_per_m2"], seg["rooms"]
    kept, reasons = [], Counter()
    for r in rows:
        price, area = number(r["target_eur"]), number(r["total_area_m2"])
        rooms, floor, total = number(r["rooms"]), number(r["floor"]), number(r["floors_total"])
        if not p_lo <= price <= p_hi:
            reasons[f"price_outside_{p_lo}_{p_hi}"] += 1
            continue
        if not a_lo <= area <= a_hi:
            reasons[f"area_missing_or_outside_{a_lo}_{a_hi}"] += 1
            continue
        if not m_lo <= price / area <= m_hi:
            reasons[f"price_per_m2_outside_{m_lo}_{m_hi}"] += 1
            continue
        if math.isfinite(rooms) and not r_lo <= rooms <= r_hi:
            reasons[f"rooms_outside_{r_lo}_{r_hi}"] += 1
            continue
        if math.isfinite(floor) and math.isfinite(total) and floor > total:
            reasons["floor_above_building"] += 1
            continue
        lat, lon = number(r["latitude"]), number(r["longitude"])
        if not (45.4 <= lat <= 48.6 and 26.5 <= lon <= 30.3):
            r["latitude"] = r["longitude"] = ""
        r["_first_seen"] = parse_time(r["first_seen_at"])
        kept.append(r)
    return kept, dict(reasons)


def unit_groups(rows):
    """Union identical units only: object link, or the same point+floor+rooms+area."""
    parent = {}

    def find(key):
        parent.setdefault(key, key)
        while parent[key] != key:
            parent[key] = parent[parent[key]]
            key = parent[key]
        return key

    def union(a, b):
        parent[find(a)] = find(b)

    for r in rows:
        keys = ["o:" + r["object_key"]]
        if r["latitude"] and r["floor"] and r["rooms"]:
            keys.append("u:%.4f:%.4f:%s:%s:%d" % (float(r["latitude"]), float(r["longitude"]),
                        r["floor"], r["rooms"], round(float(r["total_area_m2"]))))
        for k in keys[1:]:
            union(keys[0], k)
        r["_keys"] = keys
    for r in rows:
        r["group"] = find(r["_keys"][0])
    return rows


def split(rows):
    parts = {"fit": [], "valid": [], "calibration": [], "test": []}
    for r in rows:
        t = r["_first_seen"]
        name = ("fit" if t < VALID_START else "valid" if t < TRAIN_END
                else "calibration" if t < CAL_END else "test")
        parts[name].append(r)
    seen = {r["group"] for r in parts["fit"]}
    dropped = {}
    for name in ("valid", "calibration", "test"):
        before = len(parts[name])
        parts[name] = [r for r in parts[name] if r["group"] not in seen]
        dropped[name] = before - len(parts[name])
        seen |= {r["group"] for r in parts[name]}
    return parts, dropped


def coords(rows):
    lat = np.array([number(r["latitude"]) for r in rows])
    lon = np.array([number(r["longitude"]) for r in rows])
    return np.column_stack((lat * 111.2, lon * 75.9)), np.isfinite(lat)


class Neighbours:
    """Median EUR/m2 of up to 20 nearest comparable references within 1.5 km."""

    def __init__(self, refs):
        xy, ok = coords(refs)
        self.refs = [r for r, good in zip(refs, ok) if good]
        self.xy = xy[ok]
        self.tree = cKDTree(self.xy)
        self.ppm = np.array([number(r["target_eur"]) / number(r["total_area_m2"]) for r in self.refs])
        self.area = np.array([number(r["total_area_m2"]) for r in self.refs])
        self.rooms = np.array([number(r["rooms"]) for r in self.refs])
        self.groups = np.array([r["group"] for r in self.refs])
        self.fold = np.array([r.get("_fold", -1) for r in self.refs])

    def features(self, rows, own_fold=False):
        xy, ok = coords(rows)
        out = np.full((len(rows), 4), np.nan)
        for i, (r, point, good) in enumerate(zip(rows, xy, ok)):
            if not good:
                continue
            idx = np.asarray(self.tree.query_ball_point(point, 1.5), dtype=int)
            if idx.size == 0:
                out[i, 2] = 0
                continue
            mask = self.groups[idx] != r["group"]
            if own_fold:
                mask &= self.fold[idx] != r["_fold"]
            area, rooms = number(r["total_area_m2"]), number(r["rooms"])
            mask &= (self.area[idx] >= .6 * area) & (self.area[idx] <= 1.6 * area)
            if math.isfinite(rooms):
                mask &= np.abs(self.rooms[idx] - rooms) <= 1
            idx = idx[mask]
            dist = np.sqrt(((self.xy[idx] - point) ** 2).sum(axis=1))
            order = np.argsort(dist, kind="stable")[:20]
            values = self.ppm[idx[order]]
            out[i, 2] = len(values)
            if len(values) >= 3:
                out[i, 0] = float(np.median(values))
                out[i, 1] = float(np.median(dist[order]))
                out[i, 3] = float(np.median(values)) * area
        return out


NEIGHBOUR_NAMES = ["nb_median_eur_m2", "nb_median_dist_km", "nb_count", "nb_price_estimate"]


CENTER = (47.0245, 28.8323)  # Chișinău, Piața Marii Adunări Naționale


def feature(r, key):
    """Numeric feature of a row; dist_center_km is derived from the coordinates."""
    if key == "dist_center_km":
        lat, lon = number(r.get("latitude")), number(r.get("longitude"))
        if not (math.isfinite(lat) and math.isfinite(lon)):
            return math.nan
        return math.hypot((lat - CENTER[0]) * 111.2, (lon - CENTER[1]) * 75.9)
    if key in TEXT_FLAG_PATTERNS:
        text = (r.get("description") or "").casefold()
        return float(bool(TEXT_FLAG_PATTERNS[key].search(text))) if text.strip() else math.nan
    return number(r.get(key))


def interval_group(estimate, row, edges):
    """Calibration group of a prediction: band of the *estimated* price (known at prediction time)
    and Chisinau vs elsewhere. Errors differ a lot between these groups, so one width does not fit all."""
    band = sum(estimate >= e for e in edges)
    place = "chisinau" if category(row.get("region")).startswith("кишин") else "other"
    return f"{band}|{place}"


def conformal(scores):
    scores = np.sort(np.asarray(scores))
    rank = math.ceil((len(scores) + 1) * .9)
    return float(scores[min(rank, len(scores)) - 1])


MIN_GROUP_CALIBRATION = 150


def matrix(rows, mode, neighbour_values=None, numeric=NUMERIC, categorical=()):
    names, cats = [], []
    values = []
    for r in rows:
        area, rooms = number(r["total_area_m2"]), number(r["rooms"])
        floor, total = number(r["floor"]), number(r["floors_total"])
        lat, lon = number(r["latitude"]), number(r["longitude"])
        if mode == "baseline":
            row = [area, rooms, floor, total,
                   math.floor(lat * 50) if math.isfinite(lat) else math.nan,
                   math.floor(lon * 50) if math.isfinite(lon) else math.nan]
        else:
            row = [feature(r, k) for k in numeric]
            row += [area / rooms if rooms and math.isfinite(rooms) else math.nan,
                    floor / total if math.isfinite(floor) and total and math.isfinite(total) else math.nan,
                    float(floor == total) if math.isfinite(floor) and math.isfinite(total) else math.nan,
                    float(floor <= 1) if math.isfinite(floor) else math.nan,
                    (r["_first_seen"] - EPOCH).total_seconds() / 86400,
                    lat, lon]
            row += [category(r.get(k)) for k in (*CATEGORICAL, *categorical)]
            row += [f"{math.floor(lat / w)}:{math.floor(lon / w)}" if math.isfinite(lat) else "__missing__"
                    for w in (.01, .03)]
        values.append(row)
    if mode == "baseline":
        names = ["total_area_m2", "rooms", "floor", "floors_total", "geo_lat_cell", "geo_lon_cell"]
    else:
        names = [*numeric, "area_per_room", "floor_fraction", "top_floor", "ground_floor",
                 "days_since_2026_07_01", "latitude", "longitude", *CATEGORICAL, *categorical, "cell_001", "cell_003"]
        cats = list(range(len(numeric) + 7, len(names)))
    x = np.asarray(values, dtype=object)
    if mode == "neighbours":
        x = np.column_stack((x, neighbour_values))
        names = names + NEIGHBOUR_NAMES
    return x, cats, names


def target(rows):
    return np.array([number(r["target_eur"]) for r in rows])


def model(loss, iterations, **extra):
    return CatBoostRegressor(loss_function=loss, iterations=iterations, depth=8, learning_rate=.06,
                             l2_leaf_reg=6, random_seed=SEED, thread_count=THREADS,
                             allow_writing_files=False, verbose=False, **extra)


def metrics(y, p):
    ape = np.abs(p - y) / y
    return {"rows": int(len(y)), "mae_eur": float(np.mean(np.abs(p - y))),
            "median_ape_pct": float(np.median(ape) * 100), "wape_pct": float(np.abs(p - y).sum() / y.sum() * 100),
            "mean_error_eur": float(np.mean(p - y)),
            "within_5_pct": float(np.mean(ape <= .05) * 100), "within_10_pct": float(np.mean(ape <= .10) * 100),
            "within_20_pct": float(np.mean(ape <= .20) * 100)}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main(out, rolling=False, segment=DEFAULT_SEGMENT):
    started = time.monotonic()
    seg = SEGMENTS[segment]
    numeric = seg["numeric"]
    categorical = seg.get("categorical", ())
    data_path = out / "dataset.csv"
    raw = load(data_path)
    rows, excluded = clean(raw, segment)
    newest = max(r["_first_seen"] for r in rows)
    if rolling:
        configure_windows(*rolling_windows(newest))
    unit_groups(rows)
    parts, reposts = split(rows)
    sizes = Counter(r["group"] for r in rows)
    print(json.dumps({"raw": len(raw), "kept": len(rows), "excluded": excluded,
                      "parts": {k: len(v) for k, v in parts.items()}, "reposts_dropped": reposts,
                      "largest_group": max(sizes.values())}, ensure_ascii=False), flush=True)

    fit, valid, cal, test = parts["fit"], parts["valid"], parts["calibration"], parts["test"]
    train = fit + valid
    # Out-of-fold neighbour features for training rows (5 group folds); later windows use all train refs.
    for r in train:
        r["_fold"] = int(hashlib.sha256(r["group"].encode()).hexdigest()[:8], 16) % 5
    refs_fit = Neighbours(fit)
    refs_train = Neighbours(train)
    nb = {"fit": refs_fit.features(fit, own_fold=True), "valid": refs_fit.features(valid),
          "train": refs_train.features(train, own_fold=True),
          "calibration": refs_train.features(cal), "test": refs_train.features(test)}

    # 1) selection on the later October window with early stopping
    selection = {}
    for mode in ("baseline", "full", "neighbours"):
        xf, cats, names = matrix(fit, mode, nb["fit"], numeric=numeric, categorical=categorical)
        xv, _, _ = matrix(valid, mode, nb["valid"], numeric=numeric, categorical=categorical)
        m = model("RMSE", 3000, od_type="Iter", od_wait=150, use_best_model=True)
        m.fit(Pool(xf, np.log(target(fit)), cat_features=cats, feature_names=names),
              eval_set=Pool(xv, np.log(target(valid)), cat_features=cats, feature_names=names))
        pred = np.exp(m.predict(Pool(xv, cat_features=cats, feature_names=names)))
        selection[mode] = {"best_iteration": int(m.get_best_iteration()) + 1, "valid": metrics(target(valid), pred)}
        print(mode, json.dumps(selection[mode]["valid"]), flush=True)
    candidates = ("full", "neighbours")
    winner = min(candidates, key=lambda k: selection[k]["valid"]["mae_eur"])

    # 2) refit on the whole training window with the selected iteration count
    package = out / "models"
    package.mkdir(exist_ok=True)
    models = {}
    for mode in ("baseline", winner):
        x, cats, names = matrix(train, mode, nb["train"], numeric=numeric, categorical=categorical)
        m = model("RMSE", selection[mode]["best_iteration"])
        m.fit(Pool(x, np.log(target(train)), cat_features=cats, feature_names=names))
        path = package / f"{mode}.cbm"
        m.save_model(str(path))
        models[mode] = (m, cats, names)
    x, cats, names = matrix(train, winner, nb["train"], numeric=numeric, categorical=categorical)
    q = model("MultiQuantile:alpha=0.1,0.5,0.9", max(300, selection[winner]["best_iteration"]))
    q.fit(Pool(x, np.log(target(train)), cat_features=cats, feature_names=names))
    q.save_model(str(package / "quantile.cbm"))

    def predict(mode, rows, key):
        m, cats, names = models[mode]
        x, _, _ = matrix(rows, mode, nb[key], numeric=numeric, categorical=categorical)
        return np.exp(m.predict(Pool(x, cat_features=cats, feature_names=names)))

    def bounds(rows, key):
        x, _, _ = matrix(rows, winner, nb[key], numeric=numeric, categorical=categorical)
        b = np.sort(q.predict(Pool(x, cat_features=cats, feature_names=names)), axis=1)
        return b[:, 0], b[:, 2]

    # 3) split-conformal calibration of the 80% quantile band to 90% in log space: one global
    #    correction, plus one per (estimated price band, Chisinau/other) group with enough rows.
    ycal = np.log(target(cal))
    lo, hi = bounds(cal, "calibration")
    cal_scores = np.maximum(lo - ycal, ycal - hi)
    correction = conformal(cal_scores)
    cal_point = predict(winner, cal, "calibration")
    cal_groups = np.array([interval_group(p, r, seg["bands"]) for p, r in zip(cal_point, cal)])
    group_corrections = {g: conformal(cal_scores[cal_groups == g]) for g in sorted(set(cal_groups))
                         if (cal_groups == g).sum() >= MIN_GROUP_CALIBRATION}

    # 4) one-time evaluation on the later test window
    y = target(test)
    result = {"status": "EXPLORATORY_TEMPORAL_HOLDOUT", "winner": winner}
    preds = {mode: predict(mode, test, "test") for mode in models}
    result["test"] = {mode: metrics(y, p) for mode, p in preds.items()}
    lo, hi = bounds(test, "test")
    test_groups = [interval_group(p, r, seg["bands"]) for p, r in zip(preds[winner], test)]
    corr = np.array([group_corrections.get(g, correction) for g in test_groups])
    low, high = np.exp(lo - corr), np.exp(hi + corr)
    covered = (low <= y) & (y <= high)
    tg = np.array(test_groups)
    result["interval_90"] = {"log_correction": correction, "multiplier": math.exp(correction),
                             "group_corrections": group_corrections,
                             "by_group": {g: {"rows": int((tg == g).sum()),
                                              "coverage_pct": float(covered[tg == g].mean() * 100),
                                              "median_width_pct_of_price": float(np.median(((high - low) / y)[tg == g]) * 100)}
                                          for g in sorted(set(test_groups))},
                             "coverage_pct": float(covered.mean() * 100),
                             "median_width_pct_of_price": float(np.median((high - low) / y) * 100),
                             "median_width_eur": float(np.median(high - low))}
    point = preds[winner]
    bands = band_masks(y, seg["bands"])
    result["by_price_band"] = {k: {mode: metrics(y[m], p[m]) for mode, p in preds.items()}
                               for k, m in bands.items() if m.any()}
    chisinau = np.array([category(r["region"]).startswith("кишин") for r in test])
    result["by_region"] = {"chisinau": metrics(y[chisinau], point[chisinau]),
                           "other_or_unknown": metrics(y[~chisinau], point[~chisinau])}
    has_geo = np.array([bool(r["latitude"]) for r in test])
    result["by_coordinates"] = {"with": metrics(y[has_geo], point[has_geo]),
                                "without": metrics(y[~has_geo], point[~has_geo])}
    support = nb["test"][:, 2]
    result["by_neighbour_support"] = {
        label: {**metrics(y[m], point[m]), "interval_coverage_pct": float(covered[m].mean() * 100)}
        for label, m in (("low_0_2", support < 3), ("medium_3_9", (support >= 3) & (support < 10)),
                         ("high_10_plus", support >= 10)) if m.any()}
    win_model, _, win_names = models[winner]
    ranked = sorted(zip(win_names, win_model.get_feature_importance()), key=lambda item: -item[1])
    result["feature_importance_top15"] = [{"feature": f, "importance": round(float(v), 2)} for f, v in ranked[:15]]

    manifest = {"created_utc": dt.datetime.now(dt.timezone.utc).isoformat(), "catboost": CATBOOST_VERSION,
                "seed": SEED, "dataset_sha256": sha(data_path), "runner_sha256": sha(__file__),
                "windows": {"fit": f"< {VALID_START.date()}", "valid": f"{VALID_START.date()}..{TRAIN_END.date()}",
                            "calibration": f"{TRAIN_END.date()}..{CAL_END.date()}", "test": f">= {CAL_END.date()}"},
                "window_dates": window_dates(), "data_cutoff": newest.isoformat(), "winner": winner,
                "segment": segment, "numeric_features": list(numeric), "categorical_features": list(categorical),
                "rows": {k: len(v) for k, v in parts.items()}, "reposts_dropped": reposts,
                "excluded": excluded, "largest_group": max(sizes.values()), "selection": selection,
                "models": {p.name: sha(p) for p in sorted(package.glob("*.cbm"))},
                "elapsed_seconds": round(time.monotonic() - started, 1)}
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "results.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("runtime/exports/p02-v2-20261212"))
    parser.add_argument("--rolling", action="store_true", help="windows counted back from the newest listing")
    parser.add_argument("--segment", choices=sorted(SEGMENTS), default=DEFAULT_SEGMENT)
    args = parser.parse_args()
    main(args.out, args.rolling, args.segment)
