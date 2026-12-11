"""Read-only post-November-16 source-window screen and frozen package inference."""
import argparse
from collections import Counter
from datetime import datetime, timedelta
import hashlib
import hmac
import json
import math
from pathlib import Path
import secrets
import sys
import io
import subprocess

import numpy as np

from p02_audit_pilot_identity import close_match, spatial_index
from p02_improvement_data import CATEGORICAL, NUMERIC, write_json
from p02_improvement_study import ROOT, csv_save, interval_metrics, predict_package
from p02_lightweight_comparables import matrix, metrics
from p02_lightweight_experiment import FEATURES as BASE_FEATURES, digest, norm, number
from p02_reconcile_pilot_preview import IDENTITY_FIELDS, current_keys, identity_keys, location, prior_index
from p02_review_pilot_cards import FEATURES, Index, history_rows, table_rows

START = datetime.fromisoformat("2026-11-16T00:00:00+02:00")


def generate_sql():
    location_fields = {"region", "city", "locality", "district", "subdistrict", "location_precision"}
    attrs = []
    for key in (*NUMERIC, *CATEGORICAL):
        source = "geo" if key in location_fields else "features"
        attrs += [f"'{key}'", f"p.{source}->'{key}'"]
    original = Path("scripts/p02_closed_pilot_projection.sql").read_text()
    # Version the query; the old SQL file and its window remain unchanged.
    sql = original.replace("2026-11-09 00:00:00+02", "2026-11-16 00:00:00+02")
    sql = sql.replace("AND observation.captured_at < TIMESTAMPTZ '2026-11-16 00:00:00+02'", "AND observation.captured_at <= transaction_timestamp()")
    sql = sql.replace("AND p.first_seen_at < TIMESTAMPTZ '2026-11-16 00:00:00+02'", "AND p.first_seen_at <= transaction_timestamp()")
    sql = sql.replace("2026-11-10 19:29:50.843177+02", "2026-11-15 23:59:59.999999+02")
    sql = sql.replace("'location_precision', NULL,\n    'object_ids'", "'location_precision', NULL,\n    'attributes', jsonb_build_object(" + ", ".join(attrs) + "),\n    'object_ids'")
    if "'attributes'" not in sql:
        raise ValueError("SQL template enrichment failed")
    return sql.replace("ROLLBACK;", "SELECT jsonb_build_object('kind', 'capture_complete', 'captured_at', transaction_timestamp());\nROLLBACK;")


def consume(root, backup, restore, expected_manifest):
    package = root / "candidate"
    if digest(package / "manifest.json") != expected_manifest:
        raise ValueError("Package changed after external capture authorization")
    external = root / "external"
    header = json.loads(sys.stdin.readline(16385))
    captured = datetime.fromisoformat(header["captured_at"])
    if header.get("kind") != "capture" or captured <= START:
        raise ValueError("Invalid capture")
    candidates, prior = [], []
    raw = hashlib.sha256()
    complete = False
    for line in sys.stdin:
        if len(line) > 16384:
            raise ValueError("Oversized row")
        raw.update(line.encode())
        row = json.loads(line)
        kind = row.pop("kind")
        if complete:
            raise ValueError("Rows after completion marker")
        if kind == "capture_complete":
            if datetime.fromisoformat(row["captured_at"]) != captured:
                raise ValueError("Capture footer mismatch")
            complete = True
        elif kind == "candidate" and len(candidates) < 5000:
            candidates.append(row)
        elif kind == "prior_observation" and len(prior) < 500000:
            prior.append(row)
        else:
            raise ValueError("Unexpected row or cap overflow")
    if not complete:
        raise ValueError("Incomplete SQL projection; no artifacts or inference permitted")
    if len({r["source_listing_id"] for r in candidates}) != len(candidates):
        raise ValueError("Repeated source listing")
    external.mkdir(exist_ok=False)
    ids, keys = prior_index(restore, backup)
    prior_ids = {r["source_listing_id"] for r in prior}
    prior_keys = set(key for r in prior for key in identity_keys(r))
    all_prior_ids, all_prior_keys = ids | prior_ids, keys | prior_keys
    counts = Counter(key for r in candidates for key in current_keys(r))
    exclusions, preliminary = Counter(), []
    for r in candidates:
        lat, lon = location(r)
        first, observed = datetime.fromisoformat(r["first_seen_at"]), datetime.fromisoformat(r["last_scraped_at"])
        if not START <= first <= observed <= captured:
            reason = "outside_new_window"
        elif r["source_listing_id"] in all_prior_ids or r["linked_prior"]:
            reason = "old_source_or_object_link"
        elif all_prior_keys.intersection(identity_keys(r)):
            reason = "prior_building_or_coordinate_signal"
        elif any(counts[k] > 1 for k in current_keys(r)) or len(r["object_ids"]) > 1:
            reason = "current_identity_ambiguity"
        elif r["is_active"] is not True:
            reason = "inactive"
        elif r["source_currency"] != "EUR" or number(r["source_price_amount"], 5000, 1_000_000) is None:
            reason = "not_direct_valid_eur"
        elif None in (lat, lon, number(r["total_area_m2"], 12, 350), number(r["rooms"], 1, 12)):
            reason = "invalid_core_features"
        else:
            reason = None
        if reason:
            exclusions[reason] += 1
        else:
            preliminary.append(r)
    listing_ids = {}

    def archived():
        for r in table_rows(restore, backup, "property_listing", ("id", "source", "property_type", *IDENTITY_FIELDS, *FEATURES)):
            if r["source"] == "SOURCE_999_MD" and r["property_type"] == "APARTMENT":
                listing_ids[r["id"]] = r["source_listing_id"]
                for key in ("rooms", "floor", "floors_total"):
                    r[key] = int(r[key]) if r[key] is not None else None
                yield r

    indexes = {"archive": Index(archived())}
    indexes["history"] = Index(history_rows(restore, backup, listing_ids))
    indexes["prior_live"] = Index(prior)
    indexes["current"] = Index(candidates)
    close, _ = spatial_index(candidates)
    salt = secrets.token_bytes(32)
    rows, cases = [], []
    for r in preliminary:
        evidence = {k: v.review(r) for k, v in indexes.items()}
        reason = any(v["distinct_candidate_ids"] for v in evidence.values()) or close_match(r, close)
        key = hmac.new(salt, r["source_listing_id"].encode(), hashlib.sha256).hexdigest()
        cases.append({"row_key": key, "screened_in": not reason, "evidence": evidence,
                      "first_seen_at": r["first_seen_at"], "observed_at": r["last_scraped_at"]})
        if reason:
            exclusions["strict_nearby_signal"] += 1
            continue
        lat, lon = location(r)
        attrs = r["attributes"]
        row = {"row_key": key, "group": key, "target_eur": number(r["source_price_amount"], 5000, 1_000_000),
               "latitude": lat, "longitude": lon, "geo_lat_cell": math.floor(lat * 50), "geo_lon_cell": math.floor(lon * 50),
               **{k: number(r[k], *limits) for k, limits in zip(BASE_FEATURES, ((12, 350), (1, 12), (-3, 70), (1, 80), (1850, 2026)), strict=True)},
               **{k: number(attrs.get(k), *limits) for k, limits in NUMERIC.items()},
               **{k: norm("t" if attrs[k] is True else "f" if attrs[k] is False else str(attrs[k]))
                  if attrs.get(k) is not None else "__missing__" for k in CATEGORICAL}}
        rows.append(row)
    fields = list(rows[0]) if rows else ["row_key", "group", "target_eur"]
    csv_save(external / "screened.csv", rows, fields)
    write_json(external / "selection.json", {"status": "SCREENED_NOT_PHYSICAL_IDENTITY_APPROVAL", "captured_at": captured.isoformat(),
        "window_start": START.isoformat(), "candidate_rows": len(candidates), "prior_observations": len(prior),
        "exclusions": dict(exclusions), "eligible_rows": len(rows), "minimum_evaluation_rows": 2,
        "package_manifest_sha256": expected_manifest, "source_projection_sha256": raw.hexdigest(),
        "csv_sha256": digest(external / "screened.csv"), "cases": cases,
        "reference_coverage": {k: dict(v.coverage) for k, v in indexes.items()},
        "limitations": "No raw source stream retained; automated screening does not prove physical independence."})
    print(json.dumps({"candidate_rows": len(candidates), "eligible_rows": len(rows), "exclusions": dict(exclusions)}), flush=True)


def evaluate(root):
    ext = root / "external"
    selected = json.loads((ext / "selection.json").read_text())
    if digest(ext / "screened.csv") != selected["csv_sha256"] or digest(root / "candidate/manifest.json") != selected["package_manifest_sha256"]:
        raise ValueError("External inputs/package changed")
    rows = __import__("p02_improvement_data").read_csv(ext / "screened.csv")
    write_json(ext / "evaluation-started.json", {"selection_sha256": digest(ext / "selection.json")})
    if len(rows) < 2:
        write_json(ext / "results.json", {"status": "INSUFFICIENT_NEW_SCREENED_DATA", "rows": len(rows), "models_evaluated": False})
        return
    predictions, cal, _ = predict_package(root / "candidate", rows)
    y = matrix(rows, ("target_eur",))[:, 0]
    bounds = np.sort(predictions.pop("quantile"), axis=1)
    low = np.maximum(0, bounds[:, 0] - cal["cqr_correction_eur"])
    high = bounds[:, 1] + cal["cqr_correction_eur"]
    # Historical frozen files are additional external-only controls, never overwritten.
    old = Path("runtime/exports/p02-geography-candidate-r1")
    from catboost import CatBoostRegressor
    frozen = json.loads((old / "manifest.json").read_text())
    for name, spec in frozen["artifacts"].items():
        if digest(old / spec["file"]) != spec["sha256"]:
            raise ValueError("Historical model changed")
        model = CatBoostRegressor()
        model.load_model(str(old / spec["file"]))
        predictions["historical_" + name] = np.exp(model.predict(matrix(rows, spec["feature_order"]), thread_count=2))
    output = [{"row_key": r["row_key"], "target_eur": yy, **{k: v[i] for k, v in predictions.items()},
               "cqr_low": low[i], "cqr_high": high[i]} for i, (r, yy) in enumerate(zip(rows, y, strict=True))]
    csv_save(ext / "predictions.csv", output, list(output[0]))
    write_json(ext / "results.json", {"status": "SEPARATE_WINDOW_EXPLORATORY_EVALUATION", "metrics": {k: metrics(y, v) for k, v in predictions.items()},
        "cqr_90": interval_metrics(y, low, high, [r["group"] for r in rows]),
        "limitations": "Small spatially selective sample; identity unverified; asking prices, no production claim."})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("sql", "consume", "capture", "evaluate"))
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--backup", type=Path)
    parser.add_argument("--pg-restore", type=Path)
    parser.add_argument("--manifest-sha")
    a = parser.parse_args()
    if a.phase == "sql":
        print(generate_sql())
    elif a.phase in ("consume", "capture"):
        if not a.backup or not a.pg_restore or not a.manifest_sha:
            parser.error("consume needs pinned manifest and backup/pg-restore")
        if a.phase == "capture":
            # One native process avoids PowerShell cross-process pipe lifetime issues.
            # Raw allowlisted JSON exists in memory only; no secrets are printed.
            result = subprocess.run(["docker", "compose", "exec", "-T", "postgres", "sh", "-c",
                'psql -X -qAt -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"'],
                input=generate_sql(), text=True, encoding="utf-8", capture_output=True, timeout=130)
            if result.returncode:
                raise RuntimeError(f"Read-only projection failed (exit {result.returncode}): {result.stderr[:2000]}")
            sys.stdin = io.StringIO(result.stdout)
        consume(a.root, a.backup, a.pg_restore, a.manifest_sha)
    else:
        evaluate(a.root)
