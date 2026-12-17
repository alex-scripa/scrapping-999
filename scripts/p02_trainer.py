"""P-02 trainer worker: serves the model_training_run queue that the backend fills.

Jobs
  TRAIN     export the dataset, train v2 on rolling windows, compare with the active model
            (champion) on the same fresh listings it has never seen, promote only if not worse.
  EVALUATE  score the active model on listings first seen after its data cutoff (live drift check).
  IMPORT    done once at start-up: registers an existing v2 study run as the first active model.

Each job carries its model_key: one segment (apartment sale, monthly apartment rent, house sale), see
p02_v2_train.SEGMENTS. Talks to PostgreSQL through psql (PG* environment variables); model files live under
MODELS_DIR. Old run files are pruned after every training (see prune_runs).
"""
import contextlib
import datetime as dt
import io
import json
import math
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

import numpy as np
from catboost import CatBoostRegressor, Pool

import p02_v2_train as v2

DEFAULT_KEY = v2.DEFAULT_SEGMENT
KEEP_MODEL_RUNS = int(os.environ.get("KEEP_MODEL_RUNS", "5"))
MODELS_DIR = Path(os.environ.get("MODELS_DIR", "/models"))
DATASET_SQL = Path(os.environ.get("DATASET_SQL", Path(__file__).with_name("p02_v2_dataset.sql")))
BOOTSTRAP_DIR = os.environ.get("BOOTSTRAP_DIR")
POLL_SECONDS = float(os.environ.get("POLL_SECONDS", "10"))
WORKER = os.environ.get("WORKER_NAME", socket.gethostname())
VERSION = "p02-trainer-1"
MIN_FRESH_ROWS = 200

current_job = {"id": None}


def psql(script, **variables):
    """Run SQL through psql with :'name' variables (quoted by psql); returns unaligned rows."""
    args = ["psql", "-X", "-q", "-At", "-v", "ON_ERROR_STOP=1", "-F", "\t"]
    for name, value in variables.items():
        args += ["-v", f"{name}={'' if value is None else value}"]
    done = subprocess.run(args + ["-f", "-"], input=script, text=True, capture_output=True, check=False)
    if done.returncode:
        raise RuntimeError(f"psql failed: {done.stderr.strip()}")
    return [line.split("\t") for line in done.stdout.splitlines() if line]


def heartbeat_loop():
    while True:
        try:
            state = f"RUNNING #{current_job['id']}" if current_job["id"] else "IDLE"
            psql("""
                INSERT INTO model_worker_heartbeat (worker, state, seen_at, version)
                VALUES (:'worker', :'state', now(), :'version')
                ON CONFLICT (worker) DO UPDATE SET state = EXCLUDED.state, seen_at = now(), version = EXCLUDED.version;
                UPDATE model_training_run SET heartbeat_at = now() WHERE id = NULLIF(:'job', '')::bigint;
            """, worker=WORKER, state=state, version=VERSION, job=current_job["id"] or "")
        except Exception as error:  # keep beating even if one write fails
            print("heartbeat failed:", error, flush=True)
        time.sleep(20)


def metrics(y, p):
    return v2.metrics(y, p) if len(y) else None


def by_band(y, p, key=DEFAULT_KEY):
    masks = v2.band_masks(y, v2.SEGMENTS[key]["bands"])
    return {name: metrics(y[m], p[m]) for name, m in masks.items() if m.sum() >= 20}


def export_dataset(target_dir, key=DEFAULT_KEY):
    seg = v2.SEGMENTS[key]
    target_dir.mkdir(parents=True, exist_ok=True)
    path = target_dir / "dataset.csv"
    with path.open("w", encoding="utf-8") as out:
        done = subprocess.run(["psql", "-X", "-q", "-v", "ON_ERROR_STOP=1",
                               "-v", f"property_type={seg['property_type']}", "-v", f"offer_type={seg['offer_type']}",
                               "-f", str(DATASET_SQL)],
                              stdout=out, stderr=subprocess.PIPE, text=True, check=False)
    if done.returncode:
        raise RuntimeError(f"dataset export failed: {done.stderr.strip()}")
    return path


def load_rows(path, key=DEFAULT_KEY):
    rows, _ = v2.clean(v2.load(path), key)
    v2.unit_groups(rows)
    return rows


def parse(value):
    return dt.datetime.fromisoformat(value)


def evaluate(model_dir, rows, eval_rows):
    """Predict eval_rows with the model in model_dir, rebuilding its neighbour references from its own windows."""
    manifest = json.loads((model_dir / "manifest.json").read_text(encoding="utf-8"))
    results = json.loads((model_dir / "results.json").read_text(encoding="utf-8"))
    w = manifest["window_dates"]
    v2.configure_windows(parse(w["valid_start"]), parse(w["train_end"]), parse(w["cal_end"]))
    parts, _ = v2.split(rows)
    refs = v2.Neighbours(parts["fit"] + parts["valid"])
    nb = refs.features(eval_rows)
    winner = manifest.get("winner") or results["winner"]
    numeric = tuple(manifest.get("numeric_features") or v2.NUMERIC)
    categorical = tuple(manifest.get("categorical_features") or ())
    point = CatBoostRegressor().load_model(str(model_dir / "models" / f"{winner}.cbm"))
    x, cats, names = v2.matrix(eval_rows, winner, nb, numeric=numeric, categorical=categorical)
    pool = Pool(x, cat_features=cats, feature_names=names)
    pred = np.exp(point.predict(pool))
    quantile = CatBoostRegressor().load_model(str(model_dir / "models" / "quantile.cbm"))
    bounds = np.sort(quantile.predict(pool), axis=1)
    correction = results["interval_90"]["log_correction"]
    low, high = np.exp(bounds[:, 0] - correction), np.exp(bounds[:, 2] + correction)
    return pred, low, high


def scored(y, pred, low, high, key=DEFAULT_KEY):
    covered = (low <= y) & (y <= high)
    return {**metrics(y, pred), "interval_coverage_pct": float(covered.mean() * 100),
            "median_interval_width_pct": float(np.median((high - low) / y) * 100), "by_price_band": by_band(y, pred, key)}


def fresh_rows(rows, cutoff):
    """Listings first seen after the cutoff whose unit was not already listed before it (no reposts)."""
    known = {r["group"] for r in rows if r["_first_seen"] <= cutoff}
    return [r for r in rows if r["_first_seen"] > cutoff and r["group"] not in known]


def shared_rows(rows, champion_cutoff, test_start):
    """Rows neither model has seen: after both the champion's data and the challenger's training/calibration
    windows, and not reposts of a unit listed before either of them."""
    boundary = max(champion_cutoff, test_start - dt.timedelta(microseconds=1))
    return fresh_rows(rows, boundary)


def parse_db_time(value):
    """psql prints timestamptz as '2026-12-11 21:55:46.19+00'."""
    return dt.datetime.fromisoformat(value.replace(" ", "T", 1))


def champion(key=DEFAULT_KEY):
    found = psql("""
        SELECT id, artifact_path, data_cutoff FROM model_training_run
         WHERE model_key = :'model' AND promoted LIMIT 1;
    """, model=key)
    if not found:
        return None
    run_id, path, cutoff = found[0]
    return {"id": int(run_id), "dir": Path(path), "cutoff": parse_db_time(cutoff)}


def settings():
    row = psql("SELECT max_mae_regression_pct, min_interval_coverage_pct FROM model_training_settings WHERE id = 1;")[0]
    return float(row[0]), float(row[1])


def summary(results):
    winner = results["winner"]
    return {"winner": winner, "test": results["test"][winner], "baseline_test": results["test"].get("baseline"),
            "interval_90": results["interval_90"],
            "by_price_band": {k: v[winner] for k, v in results["by_price_band"].items()},
            "by_neighbour_support": results.get("by_neighbour_support"),
            "feature_importance_top15": results.get("feature_importance_top15")}


def run_train(job_id, log, key=DEFAULT_KEY):
    run_dir = MODELS_DIR / f"run-{job_id}"
    export_dataset(run_dir, key)
    with contextlib.redirect_stdout(log):
        v2.main(run_dir, rolling=True, segment=key)
    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    results = json.loads((run_dir / "results.json").read_text(encoding="utf-8"))
    out = {"summary": summary(results), "rows": manifest["rows"], "windows": manifest["window_dates"],
           "elapsed_seconds": manifest["elapsed_seconds"]}
    champ = champion(key)
    max_regression, min_coverage = settings()
    decision, reason, comparison = "PROMOTED", "Первая модель: активной модели ещё нет.", None
    if champ:
        rows = load_rows(run_dir / "dataset.csv", key)
        w = manifest["window_dates"]
        test_start = parse(w["cal_end"])
        shared = shared_rows(rows, champ["cutoff"], test_start)
        if len(shared) < MIN_FRESH_ROWS:
            decision = "KEPT_CHAMPION"
            reason = (f"Для честного сравнения нужно {MIN_FRESH_ROWS}+ новых объявлений, которых не видела ни одна "
                      f"из моделей, а есть {len(shared)}. Активная модель оставлена; можно сделать активной вручную.")
        else:
            y = v2.target(shared)
            challenger = scored(y, *evaluate(run_dir, rows, shared), key)
            incumbent = scored(y, *evaluate(champ["dir"], rows, shared), key)
            comparison = {"rows": len(shared), "champion_run_id": champ["id"], "champion": incumbent,
                          "challenger": challenger}
            limit = incumbent["mae_eur"] * (1 + max_regression / 100)
            if challenger["mae_eur"] > limit:
                decision = "KEPT_CHAMPION"
                reason = (f"MAE новой модели {challenger['mae_eur']:,.0f} € хуже активной {incumbent['mae_eur']:,.0f} € "
                          f"больше чем на {max_regression:g}%.").replace(",", " ")
            elif challenger["interval_coverage_pct"] < min_coverage:
                decision = "KEPT_CHAMPION"
                reason = f"Покрытие 90% интервала {challenger['interval_coverage_pct']:.1f}% ниже порога {min_coverage:g}%."
            else:
                delta = (challenger["mae_eur"] / incumbent["mae_eur"] - 1) * 100
                reason = (f"На {len(shared)} общих новых объявлениях MAE {challenger['mae_eur']:,.0f} € против "
                          f"{incumbent['mae_eur']:,.0f} € ({delta:+.1f}%).").replace(",", " ")
    out["comparison"] = comparison
    finish(job_id, metrics=out, decision=decision, reason=reason, promote=decision == "PROMOTED",
           cutoff=manifest["data_cutoff"], rows=sum(manifest["rows"].values()), path=run_dir,
           champion_id=champ["id"] if champ else None, key=key)
    prune_runs(key, log)


MIN_EVAL_ROWS = 20


def evaluation_reason(fresh_count):
    if fresh_count < MIN_EVAL_ROWS:
        return (f"Новых объявлений, которых модель не видела: {fresh_count}. "
                f"Для оценки нужно хотя бы {MIN_EVAL_ROWS}; проверьте после следующего сбора данных.")
    return f"Проверено на {fresh_count} новых объявлениях, которых модель не видела."


def run_evaluate(job_id, log, key=DEFAULT_KEY):
    champ = champion(key)
    if not champ:
        raise RuntimeError("Нет активной модели для проверки")
    run_dir = MODELS_DIR / f"eval-{job_id}"
    rows = load_rows(export_dataset(run_dir, key), key)
    fresh = fresh_rows(rows, champ["cutoff"])
    print(f"fresh rows after {champ['cutoff'].isoformat()}: {len(fresh)}", file=log, flush=True)
    out = {"fresh_rows": len(fresh), "champion_run_id": champ["id"]}
    if len(fresh) >= MIN_EVAL_ROWS:
        y = v2.target(fresh)
        out["fresh"] = scored(y, *evaluate(champ["dir"], rows, fresh), key)
    shutil.rmtree(run_dir, ignore_errors=True)  # evaluation keeps no copy of the data
    reason = evaluation_reason(len(fresh))
    finish(job_id, metrics=out, decision="NOT_APPLICABLE", reason=reason, promote=False,
           cutoff=max(r["_first_seen"] for r in rows).isoformat(), rows=len(fresh), path=None,
           champion_id=champ["id"], key=key)


def prune_plan(runs, keep_models=KEEP_MODEL_RUNS):
    """runs: (id, promoted, status) of one segment's TRAIN/IMPORT runs that still have files, newest first.
    Returns (ids whose dataset copy goes, ids whose whole folder goes). The active model keeps everything,
    the newest run keeps its dataset, the newest keep_models successful runs keep their model files."""
    drop_data, drop_all = [], []
    kept_models = 0
    for index, (run_id, promoted, status) in enumerate(runs):
        if promoted:
            continue
        if status == "SUCCEEDED" and kept_models < keep_models:
            kept_models += 1
            if index > 0:
                drop_data.append(run_id)
        else:
            drop_all.append(run_id)
    return drop_data, drop_all


def prune_runs(key, log=None):
    rows = psql("""
        SELECT id, promoted, status FROM model_training_run
         WHERE model_key = :'model' AND kind IN ('TRAIN', 'IMPORT') AND status IN ('SUCCEEDED', 'FAILED')
           AND (artifact_path IS NOT NULL OR status = 'FAILED')
         ORDER BY id DESC;
    """, model=key)
    runs = [(int(r[0]), r[1] == "t", r[2]) for r in rows]
    drop_data, drop_all = prune_plan(runs)
    for run_id in drop_data:
        (MODELS_DIR / f"run-{run_id}" / "dataset.csv").unlink(missing_ok=True)
    for run_id in drop_all:
        shutil.rmtree(MODELS_DIR / f"run-{run_id}", ignore_errors=True)
    if drop_all:
        psql("UPDATE model_training_run SET artifact_path = NULL WHERE id = ANY(string_to_array(:'ids', ',')::bigint[]);",
             ids=",".join(map(str, drop_all)))
    if log is not None and (drop_data or drop_all):
        print(f"pruned: datasets of runs {drop_data}, files of runs {drop_all}", file=log, flush=True)


def finish(job_id, metrics, decision, reason, promote, cutoff, rows, path, champion_id, key=DEFAULT_KEY):
    psql("""
        BEGIN;
        UPDATE model_training_run SET promoted = false
         WHERE model_key = :'model' AND promoted AND :'promote' = 'true';
        UPDATE model_training_run
           SET status = 'SUCCEEDED', finished_at = now(), metrics = :'metrics'::jsonb, decision = :'decision',
               decision_reason = :'reason', promoted = (:'promote' = 'true'),
               promoted_at = CASE WHEN :'promote' = 'true' THEN now() END,
               data_cutoff = :'cutoff'::timestamptz, dataset_rows = :'rows'::integer,
               artifact_path = NULLIF(:'path', ''), champion_run_id = NULLIF(:'champion', '')::bigint
         WHERE id = :'job'::bigint;
        COMMIT;
    """, model=key, promote="true" if promote else "false", metrics=json.dumps(metrics, ensure_ascii=False),
         decision=decision, reason=reason, cutoff=cutoff, rows=rows, path=str(path) if path else "",
         champion=champion_id or "", job=job_id)


def fail(job_id, error, log_tail):
    psql("""
        UPDATE model_training_run SET status = 'FAILED', finished_at = now(), error = :'error', log_tail = :'log'
         WHERE id = :'job'::bigint;
    """, error=error[-4000:], log=log_tail, job=job_id)


def bootstrap():
    """Register the existing v2 study run as the first active model, once."""
    if not BOOTSTRAP_DIR or not Path(BOOTSTRAP_DIR, "results.json").exists():
        return
    if psql("SELECT 1 FROM model_training_run WHERE model_key = :'model' AND kind IN ('TRAIN', 'IMPORT') LIMIT 1;",
            model=DEFAULT_KEY):
        return
    source = Path(BOOTSTRAP_DIR)
    run_id = psql("""
        INSERT INTO model_training_run (model_key, kind, status, trigger, started_at, worker)
        VALUES (:'model', 'IMPORT', 'RUNNING', 'BOOTSTRAP', now(), :'worker') RETURNING id;
    """, model=DEFAULT_KEY, worker=WORKER)[0][0]
    target = MODELS_DIR / f"run-{run_id}"
    shutil.copytree(source / "models", target / "models", dirs_exist_ok=True)
    manifest = json.loads((source / "manifest.json").read_text(encoding="utf-8"))
    results = json.loads((source / "results.json").read_text(encoding="utf-8"))
    rows = load_rows(source / "dataset.csv")
    manifest.setdefault("window_dates", {"valid_start": "2026-10-15T00:00:00+00:00",
                                         "train_end": "2026-11-01T00:00:00+00:00", "cal_end": "2026-11-20T00:00:00+00:00"})
    manifest.setdefault("winner", results["winner"])
    manifest.setdefault("data_cutoff", max(r["_first_seen"] for r in rows).isoformat())
    (target / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    (target / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    out = {"summary": summary(results), "rows": manifest["rows"], "windows": manifest["window_dates"],
           "elapsed_seconds": manifest.get("elapsed_seconds"), "comparison": None}
    finish(run_id, metrics=out, decision="PROMOTED", reason="Модель v2 из исследования 12.12.2026 импортирована как стартовая.",
           promote=True, cutoff=manifest["data_cutoff"], rows=sum(manifest["rows"].values()), path=target, champion_id=None)
    print("bootstrapped run", run_id, flush=True)


def claim():
    found = psql("""
        UPDATE model_training_run SET status = 'RUNNING', started_at = now(), heartbeat_at = now(), worker = :'worker'
         WHERE id = (SELECT id FROM model_training_run
                      WHERE status = 'QUEUED'
                      ORDER BY requested_at, id LIMIT 1 FOR UPDATE SKIP LOCKED)
        RETURNING id, kind, model_key;
    """, worker=WORKER)
    return (int(found[0][0]), found[0][1], found[0][2]) if found else None


class Tee(io.TextIOBase):
    def __init__(self):
        self.buffer = io.StringIO()

    def write(self, text):
        self.buffer.write(text)
        # sys.stdout may be this object (redirect_stdout), so echo to the real stream.
        sys.__stdout__.write(text)
        sys.__stdout__.flush()
        return len(text)

    def tail(self, chars=6000):
        return self.buffer.getvalue()[-chars:]


def main():
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    psql("""
        UPDATE model_training_run SET status = 'FAILED', finished_at = now(), error = 'Воркер перезапущен во время работы'
         WHERE status = 'RUNNING' AND worker = :'worker';
    """, worker=WORKER)
    threading.Thread(target=heartbeat_loop, daemon=True).start()
    bootstrap()
    print(f"{VERSION} {WORKER}: waiting for jobs", flush=True)
    while True:
        job = claim()
        if not job:
            time.sleep(POLL_SECONDS)
            continue
        job_id, kind, key = job
        current_job["id"] = job_id
        log = Tee()
        print(f"job #{job_id} {kind} {key} started", file=log, flush=True)
        try:
            if key not in v2.SEGMENTS:
                raise RuntimeError(f"Неизвестный сегмент модели: {key}")
            (run_train if kind == "TRAIN" else run_evaluate)(job_id, log, key)
            psql("UPDATE model_training_run SET log_tail = :'log' WHERE id = :'job'::bigint;", log=log.tail(), job=job_id)
        except Exception as error:
            traceback.print_exc(file=log)
            fail(job_id, f"{type(error).__name__}: {error}", log.tail())
        finally:
            current_job["id"] = None


if __name__ == "__main__":
    main()
