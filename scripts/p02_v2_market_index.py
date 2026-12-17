"""P-02 v2: weekly market-trend indices from asking prices (exploratory).

1. Hedonic time-dummy index of NEW listings: log(price) on log(area), rooms, floor
   position, housing stock, condition, location fixed effects and week dummies.
   exp(week coefficient) is the quality-adjusted price level relative to the base
   week. Weeks start on Monday; the August first-sweep backlog is excluded because
   its "first seen" date is not a listing date.
2. Within-listing asking-price revisions: share of priced listings that cut/raise,
   and the median size of revisions per week.
Bootstrap (by listing) gives 90% bands. Asking prices only; not transaction prices.
"""
import csv
import datetime as dt
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

OUT = Path("runtime/exports/p02-v2-20261212")
START = dt.datetime(2026, 9, 28, tzinfo=dt.timezone.utc)  # after the August sweep and the September 21-27 catch-up backlog
END = dt.datetime(2026, 12, 7, tzinfo=dt.timezone.utc)    # last complete week starts here
SEED = 20261212
SEGMENTS = {
    "apartment_sale_all": ("APARTMENT", "SALE", None),
    "apartment_sale_chisinau": ("APARTMENT", "SALE", "кишин"),
    "apartment_rent_month_chisinau": ("APARTMENT", "RENT_MONTHLY", "кишин"),
    "house_sale_all": ("HOUSE", "SALE", None),
}
LIMITS = {"SALE": (5_000, 1_500_000, 150, 8_000), "RENT_MONTHLY": (80, 5_000, 1, 60)}


def ts(text):
    return dt.datetime.fromisoformat(text.replace(" ", "T"))


def num(text):
    try:
        return float(text)
    except (TypeError, ValueError):
        return math.nan


def week(t):
    return (t - START).days // 7


def norm(text):
    return " ".join((text or "").split()).casefold().replace("ё", "е") or "__missing__"


def design(rows):
    """Dummy-encoded hedonic design; rare levels pooled into 'other'."""
    cats = {
        "rooms": lambda r: str(min(int(num(r["rooms"])), 5)) if math.isfinite(num(r["rooms"])) else "na",
        "floorpos": lambda r: ("na" if not (math.isfinite(num(r["floor"])) and math.isfinite(num(r["floors_total"])))
                               else "ground" if num(r["floor"]) <= 1 else "top" if num(r["floor"]) == num(r["floors_total"]) else "mid"),
        "stock": lambda r: norm(r["housing_stock"]),
        "condition": lambda r: norm(r["condition_normalized"]),
        "place": lambda r: norm(r["district"]) + "|" + norm(r["city"]) if norm(r["region"]).startswith("кишин") else norm(r["city"]),
    }
    columns, blocks = ["intercept", "log_area"], [np.ones(len(rows)), np.log([num(r["total_area_m2"]) for r in rows])]
    for name, fn in cats.items():
        values = [fn(r) for r in rows]
        counts = Counter(values)
        values = [v if counts[v] >= 30 else "other" for v in values]
        levels = sorted(set(values), key=lambda v: (-counts.get(v, 0), v))[1:]  # drop most common as base
        for level in levels:
            columns.append(f"{name}={level}")
            blocks.append(np.array([v == level for v in values], dtype=float))
    weeks = sorted({r["_week"] for r in rows})
    for w in weeks[1:]:
        columns.append(f"week={w}")
        blocks.append(np.array([r["_week"] == w for r in rows], dtype=float))
    return np.column_stack(blocks), columns, weeks


def hedonic(rows, draws=200):
    x, columns, weeks = design(rows)
    y = np.log([num(r["price_eur"]) for r in rows])
    beta = np.linalg.lstsq(x, y, rcond=None)[0]
    week_cols = [columns.index(f"week={w}") for w in weeks[1:]]
    level = np.concatenate([[0.0], beta[week_cols]])
    rng = np.random.default_rng(SEED)
    boot = []
    for _ in range(draws):
        idx = rng.integers(0, len(y), len(y))
        b = np.linalg.lstsq(x[idx], y[idx], rcond=None)[0]
        boot.append(np.concatenate([[0.0], b[week_cols]]))
    boot = np.array(boot)
    counts = Counter(r["_week"] for r in rows)
    residual = y - x @ beta
    return {
        "r2": float(1 - residual.var() / y.var()),
        "rows": len(rows),
        "weeks": [{"week_start": str((START + dt.timedelta(weeks=w)).date()), "listings": counts[w],
                   "index": round(100 * math.exp(l), 2),
                   "low_90": round(100 * math.exp(np.percentile(boot[:, i], 5)), 2),
                   "high_90": round(100 * math.exp(np.percentile(boot[:, i], 95)), 2)}
                  for i, (w, l) in enumerate(zip(weeks, level))],
    }


def trend(points):
    """Least-squares monthly drift (% per 30 days) of log index across weeks, weighted by listings."""
    w = np.array([p["listings"] for p in points], dtype=float)
    t = np.arange(len(points)) * 7 / 30
    y = np.log([p["index"] / 100 for p in points])
    a = np.column_stack((np.ones_like(t), t)) * np.sqrt(w)[:, None]
    slope = np.linalg.lstsq(a, y * np.sqrt(w), rcond=None)[0][1]
    return round((math.exp(slope) - 1) * 100, 2)


def main():
    listings = list(csv.DictReader((OUT / "index-listings.csv").open(encoding="utf-8")))
    result = {"method": __doc__.strip().splitlines()[0], "segments": {}}
    for key, (ptype, offer, region) in SEGMENTS.items():
        low, high, ppm_low, ppm_high = LIMITS[offer]
        rows = []
        for r in listings:
            if r["property_type"] != ptype or r["offer_type"] != offer:
                continue
            if region and not norm(r["region"]).startswith(region):
                continue
            t, price, area = ts(r["first_seen_at"]), num(r["price_eur"]), num(r["total_area_m2"])
            if not (START <= t < END + dt.timedelta(days=7)) or not (low <= price <= high):
                continue
            if not (12 <= area <= (1000 if ptype == "HOUSE" else 350)) or not (ppm_low <= price / area <= ppm_high):
                continue
            r["_week"] = week(t)
            rows.append(r)
        index = hedonic(rows)
        index["base_week"] = index["weeks"][0]["week_start"]
        index["monthly_drift_pct"] = trend(index["weeks"])
        first, last = index["weeks"][0], index["weeks"][-1]
        index["change_first_to_last_week_pct"] = round(last["index"] - first["index"], 2)
        result["segments"][key] = index
        print(key, index["rows"], "R2=%.3f" % index["r2"], "drift/month=%s%%" % index["monthly_drift_pct"],
              [p["index"] for p in index["weeks"]], flush=True)

    # within-listing asking-price revisions
    changes = defaultdict(lambda: {"priced": set(), "cuts": [], "raises": []})
    for r in csv.DictReader((OUT / "index-price-changes.csv").open(encoding="utf-8")):
        if r["offer_type"] not in ("SALE", "RENT_MONTHLY"):
            continue
        t = ts(r["changed_at"])
        if not START <= t < END + dt.timedelta(days=7) or not r["old_amount"] or r["old_currency"] != r["currency"]:
            continue
        old, new = num(r["old_amount"]), num(r["new_amount"])
        if old <= 0 or new <= 0 or old == new:
            continue
        change = math.log(new / old)
        if abs(change) > math.log(2):
            continue  # likely data-entry errors or currency/basis switches
        bucket = changes[(r["property_type"], r["offer_type"], week(t))]
        (bucket["cuts"] if change < 0 else bucket["raises"]).append(change)
    revisions = {}
    for (ptype, offer, w), b in sorted(changes.items()):
        key = f"{ptype.lower()}_{offer.lower()}"
        revisions.setdefault(key, []).append({
            "week_start": str((START + dt.timedelta(weeks=w)).date()), "cuts": len(b["cuts"]), "raises": len(b["raises"]),
            "median_cut_pct": round((math.exp(float(np.median(b["cuts"]))) - 1) * 100, 2) if b["cuts"] else None,
            "median_raise_pct": round((math.exp(float(np.median(b["raises"]))) - 1) * 100, 2) if b["raises"] else None})
    result["price_revisions"] = revisions
    for key, weeks in revisions.items():
        cuts, raises = sum(w["cuts"] for w in weeks), sum(w["raises"] for w in weeks)
        print(key, "cuts", cuts, "raises", raises, flush=True)
    (OUT / "market-index.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
