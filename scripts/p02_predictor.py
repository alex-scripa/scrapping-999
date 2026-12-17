"""P-02 price estimation service: serves the active model of every segment over HTTP (internal, for the backend).

GET  /health   loaded segments, their active run and reference counts.
POST /predict  {"segment", "features": {...}, "listing_id"?, "asking_price_eur"?}
               -> estimate with a 90% interval, neighbour support and comparable listings nearby.

The active (promoted) run of each segment is read from model_training_run; it is reloaded when another run is
promoted and the reference listings are refreshed periodically, so comparables include listings the model never
saw. Comparables are active listings only; repeats of one unit are collapsed to the newest listing.
"""
import datetime as dt
import json
import math
import os
import subprocess
import tempfile
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np
from catboost import CatBoostRegressor, Pool

import p02_v2_train as v2
from p02_trainer import DATASET_SQL, psql

PORT = int(os.environ.get("PREDICTOR_PORT", "8091"))
CHECK_SECONDS = float(os.environ.get("PREDICTOR_CHECK_SECONDS", "60"))
REFS_MAX_AGE = float(os.environ.get("PREDICTOR_REFS_MAX_AGE_SECONDS", "1800"))
MAX_COMPARABLES = 60
TEXT_FIELDS = v2.CATEGORICAL + ("gas_supply", "water_supply_type", "sewerage_type", "property_subtype", "description")
NUMBER_FIELDS = tuple(dict.fromkeys(v2.NUMERIC + ("land_area_m2", "latitude", "longitude")))


def export_rows(key):
    seg = v2.SEGMENTS[key]
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "dataset.csv"
        with path.open("w", encoding="utf-8") as out:
            done = subprocess.run(["psql", "-X", "-q", "-v", "ON_ERROR_STOP=1",
                                   "-v", f"property_type={seg['property_type']}", "-v", f"offer_type={seg['offer_type']}",
                                   "-f", str(DATASET_SQL)], stdout=out, stderr=subprocess.PIPE, text=True, check=False)
        if done.returncode:
            raise RuntimeError(f"reference export failed: {done.stderr.strip()}")
        rows, _ = v2.clean(v2.load(path), key)
    v2.unit_groups(rows)
    return rows


class Segment:
    """One loaded active model with its reference listings."""

    def __init__(self, key, run_id, model_dir, rows):
        self.key, self.run_id = key, run_id
        manifest = json.loads((model_dir / "manifest.json").read_text(encoding="utf-8"))
        results = json.loads((model_dir / "results.json").read_text(encoding="utf-8"))
        self.winner = manifest.get("winner") or results["winner"]
        self.numeric = tuple(manifest.get("numeric_features") or v2.NUMERIC)
        self.categorical = tuple(manifest.get("categorical_features") or ())
        self.point = CatBoostRegressor().load_model(str(model_dir / "models" / f"{self.winner}.cbm"))
        self.quantile = CatBoostRegressor().load_model(str(model_dir / "models" / "quantile.cbm"))
        self.correction = results["interval_90"]["log_correction"]
        self.group_corrections = results["interval_90"].get("group_corrections") or {}
        self.band_errors = {k: v.get(self.winner, v) for k, v in results.get("by_price_band", {}).items()}
        self.test = results["test"][self.winner]
        self.data_cutoff = manifest.get("data_cutoff")
        self.loaded_at = time.time()
        self.rows = rows
        self.by_id = {int(r["row_key"]): r for r in rows}
        self.refs = v2.Neighbours(rows)
        active = [r for r in rows if r.get("is_active") == "t"]
        xy, ok = v2.coords(active)
        self.active = [r for r, good in zip(active, ok) if good]
        self.active_xy = xy[ok]
        self.lock = threading.Lock()

    def info(self):
        return {"run_id": self.run_id, "winner": self.winner, "references": len(self.rows),
                "active_with_coordinates": len(self.active), "data_cutoff": self.data_cutoff,
                "loaded_at": dt.datetime.fromtimestamp(self.loaded_at, dt.timezone.utc).isoformat()}

    def query_row(self, features, listing_id):
        known = self.by_id.get(int(listing_id)) if listing_id else None
        row = {k: "" for k in TEXT_FIELDS + NUMBER_FIELDS}
        if known:
            row.update({k: known.get(k, "") for k in row})
        for k in TEXT_FIELDS:
            if features.get(k) not in (None, ""):
                row[k] = str(features[k])
        for k in NUMBER_FIELDS:
            value = features.get(k)
            if value not in (None, ""):
                number = float(value)
                if math.isfinite(number):
                    row[k] = repr(number)
        lat, lon = v2.number(row["latitude"]), v2.number(row["longitude"])
        if not (45.4 <= lat <= 48.6 and 26.5 <= lon <= 30.3):
            row["latitude"] = row["longitude"] = ""
        row["group"] = known["group"] if known else "__query__"
        row["_first_seen"] = dt.datetime.now(dt.timezone.utc)
        return row

    def predict(self, features, listing_id=None, asking_price=None):
        row = self.query_row(features, listing_id)
        area = v2.number(row["total_area_m2"])
        if not area > 0:
            raise ValueError("Нужна общая площадь")
        nb = self.refs.features([row])
        x, cats, names = v2.matrix([row], self.winner, nb, numeric=self.numeric, categorical=self.categorical)
        pool = Pool(x, cat_features=cats, feature_names=names)
        with self.lock:
            estimate = float(np.exp(self.point.predict(pool))[0])
            bounds = np.sort(self.quantile.predict(pool), axis=1)[0]
        correction = self.group_corrections.get(
            v2.interval_group(estimate, row, v2.SEGMENTS[self.key]["bands"]), self.correction)
        low, high = math.exp(bounds[0] - correction), math.exp(bounds[2] + correction)
        support = int(nb[0, 2]) if math.isfinite(nb[0, 2]) else 0
        comparables, widened = self.comparables(row, area)
        band = self.band_of(estimate)
        band_error = self.band_errors.get(band) or {}
        top_edge = v2.SEGMENTS[self.key]["bands"][-1]
        has_point = bool(row["latitude"])
        confidence = ("LOW" if not has_point or support < 3
                      else "HIGH" if support >= 10 and estimate < top_edge else "MEDIUM")
        result = {
            "segment": self.key, "run_id": self.run_id, "estimate_eur": estimate, "low_eur": low, "high_eur": high,
            "estimate_per_m2_eur": estimate / area, "confidence": confidence, "has_coordinates": has_point,
            "neighbour_support": support,
            "neighbour_median_eur_m2": None if not math.isfinite(nb[0, 0]) else float(nb[0, 0]),
            "typical_error_pct": band_error.get("median_ape_pct", self.test.get("median_ape_pct")),
            "above_top_band": estimate >= top_edge, "comparables_widened": widened,
            "comparables": comparables,
        }
        if asking_price and comparables:
            ppm = float(asking_price) / area
            values = np.array([c["price_per_m2_eur"] for c in comparables])
            result["share_cheaper_pct"] = float((values < ppm).mean() * 100)
            result["comparables_median_eur_m2"] = float(np.median(values))
        elif comparables:
            result["comparables_median_eur_m2"] = float(np.median([c["price_per_m2_eur"] for c in comparables]))
        return result

    def band_of(self, value):
        edges = v2.SEGMENTS[self.key]["bands"]
        masks = v2.band_masks(np.array([value]), edges)
        return next(name for name, m in masks.items() if m[0])

    def comparables(self, row, area):
        if not row["latitude"] or not len(self.active):
            return [], False
        point = np.array([v2.number(row["latitude"]) * 111.2, v2.number(row["longitude"]) * 75.9])
        rooms = v2.number(row["rooms"])
        found = self._comparables(row, point, area, rooms, radius=1.5, area_band=(.8, 1.25), room_gap=0)
        if len(found) >= 5:
            return found, False
        return self._comparables(row, point, area, rooms, radius=3.0, area_band=(.6, 1.6), room_gap=1), True

    def _comparables(self, row, point, area, rooms, radius, area_band, room_gap):
        dist = np.sqrt(((self.active_xy - point) ** 2).sum(axis=1))
        best = {}
        for i in np.flatnonzero(dist <= radius):
            r = self.active[i]
            if r["group"] == row["group"]:
                continue
            r_area, r_rooms = v2.number(r["total_area_m2"]), v2.number(r["rooms"])
            if not area_band[0] * area <= r_area <= area_band[1] * area:
                continue
            if math.isfinite(rooms) and math.isfinite(r_rooms) and abs(r_rooms - rooms) > room_gap:
                continue
            current = best.get(r["group"])
            if current is None or r["_first_seen"] > current[1]["_first_seen"]:
                best[r["group"]] = (dist[i], r, (current[2] + 1) if current else 1)
            else:
                best[r["group"]] = (current[0], current[1], current[2] + 1)
        ordered = sorted(best.values(), key=lambda item: (item[0], int(item[1]["row_key"])))[:MAX_COMPARABLES]
        out = []
        for distance, r, listings in ordered:
            price, r_area = v2.number(r["target_eur"]), v2.number(r["total_area_m2"])
            out.append({"listing_id": int(r["row_key"]), "price_eur": price, "total_area_m2": r_area,
                        "price_per_m2_eur": price / r_area, "rooms": _num(r["rooms"]), "floor": _num(r["floor"]),
                        "floors_total": _num(r["floors_total"]), "land_area_m2": _num(r.get("land_area_m2")),
                        "condition": r.get("renovation_level") or r.get("condition_normalized") or None,
                        "distance_km": float(distance), "unit_listings": listings,
                        "first_seen_at": r["_first_seen"].isoformat()})
        return out


def _num(text):
    value = v2.number(text)
    return None if not math.isfinite(value) else value


class Registry:
    def __init__(self):
        self.segments = {}
        self.errors = {}

    def refresh(self):
        found = psql("SELECT model_key, id, artifact_path FROM model_training_run WHERE promoted;")
        active = {key: (int(run_id), path) for key, run_id, path in found if key in v2.SEGMENTS and path}
        for key, (run_id, path) in active.items():
            current = self.segments.get(key)
            stale = current is None or current.run_id != run_id or time.time() - current.loaded_at > REFS_MAX_AGE
            if not stale:
                continue
            try:
                self.segments[key] = Segment(key, run_id, Path(path), export_rows(key))
                self.errors.pop(key, None)
                print(f"loaded {key} run #{run_id}: {len(self.segments[key].rows)} references", flush=True)
            except Exception as error:  # keep serving the previous model
                self.errors[key] = f"{type(error).__name__}: {error}"
                traceback.print_exc()
        for key in list(self.segments):
            if key not in active:
                del self.segments[key]

    def loop(self):
        while True:
            try:
                self.refresh()
            except Exception:
                traceback.print_exc()
            time.sleep(CHECK_SECONDS)


REGISTRY = Registry()


class Handler(BaseHTTPRequestHandler):
    def _send(self, status, body):
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path != "/health":
            return self._send(404, {"message": "not found"})
        self._send(200, {"segments": {k: s.info() for k, s in REGISTRY.segments.items()}, "errors": REGISTRY.errors})

    def do_POST(self):
        if self.path != "/predict":
            return self._send(404, {"message": "not found"})
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))) or b"{}")
            key = body.get("segment") or v2.DEFAULT_SEGMENT
            segment = REGISTRY.segments.get(key)
            if segment is None:
                return self._send(503, {"message": f"Модель для сегмента {key} не загружена"})
            self._send(200, segment.predict(body.get("features") or {}, body.get("listing_id"),
                                            body.get("asking_price_eur")))
        except (ValueError, TypeError) as error:
            self._send(400, {"message": str(error)})
        except Exception as error:
            traceback.print_exc()
            self._send(500, {"message": f"{type(error).__name__}: {error}"})

    def log_message(self, fmt, *args):  # one short line per request
        print("%s %s" % (self.command, self.path), flush=True)


def main():
    REGISTRY.refresh()
    threading.Thread(target=REGISTRY.loop, daemon=True).start()
    print(f"p02-predictor listening on :{PORT}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
