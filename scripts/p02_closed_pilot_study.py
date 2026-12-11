"""Prepare a screened closed-window legacy study, then evaluate frozen models once."""
import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
import hashlib
import hmac
import json
from pathlib import Path
import secrets
import sys

from p02_audit_pilot_identity import close_match, spatial_index
from p02_lightweight_experiment import digest
from p02_reconcile_pilot_preview import END, FIELDS, PROJECTION, prior_index, reconcile
from p02_review_pilot_cards import CARD_FIELDS, Index, history_rows, IDENTITY_FIELDS, FEATURES, table_rows, write_json


CONSUMED = datetime.fromisoformat("2026-11-10T19:29:50.843177+02:00")
FROZEN_SHA = "b6dc6fe37b0db67263174213cdd9077d94b68b5e7db6a9de090bc02aa475fe1b"


def prepare(args):
    if datetime.now(timezone.utc) < END:
        raise ValueError("Pilot window is not closed")
    header = json.loads(sys.stdin.readline(16385))
    captured = datetime.fromisoformat(header["captured_at"])
    if header.get("kind") != "capture" or not END <= captured <= datetime.now(timezone.utc):
        raise ValueError("Invalid capture timestamp")
    raw_digest = hashlib.sha256()
    candidates, live_prior = [], []
    for line in sys.stdin:
        if len(line) > 16384:
            raise ValueError("Oversized projection row")
        raw_digest.update(line.encode())
        row = json.loads(line)
        kind = row.pop("kind")
        if kind == "candidate" and len(candidates) < 5000:
            if set(row) != PROJECTION | set(CARD_FIELDS) | {"is_active"}:
                raise ValueError("Unexpected candidate fields")
            candidates.append(row)
        elif kind == "prior_observation" and len(live_prior) < 500000:
            live_prior.append(row)
        else:
            raise ValueError("Unexpected record or row limit exceeded")
    if not candidates:
        raise ValueError("No candidate observations")
    ids, keys = prior_index(args.pg_restore, args.backup)
    live_ids = {row["source_listing_id"] for row in live_prior}
    before = Counter()
    selection = []
    for row in candidates:
        if datetime.fromisoformat(row["first_seen_at"]) <= CONSUMED:
            before["present_at_consumed_capture"] += 1
        elif row["source_listing_id"] in live_ids:
            before["observed_before_consumed_capture"] += 1
        elif row["is_active"] is not True:
            before["inactive_snapshot"] += 1
        else:
            selection.append(row)
    slim = [{key: row[key] for key in PROJECTION} for row in selection]
    secret = secrets.token_bytes(32)
    preview, exclusions = reconcile(slim, ids, keys, secret)
    by_key = {
        hmac.new(secret, row["source_listing_id"].encode(), hashlib.sha256).hexdigest(): row
        for row in selection
    }
    listing_ids = {}

    def archived():
        for row in table_rows(args.pg_restore, args.backup, "property_listing",
                              ("id", "source", "property_type", *IDENTITY_FIELDS, *FEATURES)):
            if row["source"] == "SOURCE_999_MD" and row["property_type"] == "APARTMENT":
                listing_ids[row["id"]] = row["source_listing_id"]
                for key in ("rooms", "floor", "floors_total"):
                    row[key] = int(row[key]) if row[key] is not None else None
                yield row

    archive = Index(archived())
    history = Index(history_rows(args.pg_restore, args.backup, listing_ids))
    consumed = Index(live_prior)
    # Compare to every candidate, including ones rejected by other filters.
    current = Index(candidates)
    geo_current, _ = spatial_index(candidates)
    rows, cases = [], []
    screening = Counter()
    for exported in preview:
        row = by_key[exported["group_key"]]
        evidence = {name: index.review(row) for name, index in (
            ("archive", archive), ("history", history), ("consumed", consumed), ("current", current))}
        # Strict screen excludes any nearby/compatible-area or building signal,
        # including pairs with conflicting attributes. The 50 m rule also
        # catches rounded-coordinate neighbors that a string comparison misses.
        excluded = any(value["distinct_candidate_ids"] for value in evidence.values()) or close_match(row, geo_current)
        screening["withheld_any_matching_signal" if excluded else "screened_no_matching_signal"] += 1
        cases.append({"group_key": exported["group_key"], "screened_in": not excluded, "evidence": evidence})
        if not excluded:
            rows.append(exported)
    args.output.mkdir(parents=True, exist_ok=False)
    csv_path = args.output / "screened.csv"
    with csv_path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    write_json(args.output / "reconciliation.json", {
        "status": "AUTOMATED_SCREEN_ONLY_PHYSICAL_IDENTITY_UNVERIFIED",
        "pre_filter": dict(before), "technical_and_archive_exclusions": exclusions,
        "pair_screen": dict(screening), "cases": cases,
        "reference_coverage": {"archive": dict(archive.coverage), "history": dict(history.coverage),
                               "consumed": dict(consumed.coverage)},
    })
    write_json(args.output / "selection.json", {
        "status": "LOCKED_SCREENED_EXPLORATORY_INPUT_NOT_IDENTITY_APPROVAL",
        "captured_at": captured.isoformat(), "source_projection_sha256": raw_digest.hexdigest(),
        "source_rows": len(candidates), "prior_live_observations": len(live_prior),
        "eligible_screened_rows": len(rows), "eligible_expensive": sum(float(row["target_eur"]) >= 180000 for row in rows),
        "csv_sha256": digest(csv_path), "reconciliation_sha256": digest(args.output / "reconciliation.json"),
        "model_manifest_sha256": FROZEN_SHA, "runner_sha256": digest(Path(__file__)),
        "rules": "Latest persisted observation in pilot window. Strict no-signal matching. Same frozen pair. No training or parameter changes.",
    })
    print(json.dumps(json.loads((args.output / "selection.json").read_text())))


def evaluate(args):
    import numpy as np
    from catboost import CatBoostRegressor
    from p02_evaluate_frozen_geography import paired_interval
    from p02_lightweight_comparables import matrix, metrics

    selection = json.loads((args.output / "selection.json").read_text())
    if (digest(args.output / "screened.csv") != selection["csv_sha256"]
            or digest(args.output / "reconciliation.json") != selection["reconciliation_sha256"]
            or digest(args.models / "manifest.json") != FROZEN_SHA):
        raise ValueError("Changed evaluation artifacts")
    specs = json.loads((args.models / "manifest.json").read_text())["artifacts"]
    for spec in specs.values():
        if digest(args.models / spec["file"]) != spec["sha256"]:
            raise ValueError("Changed frozen model")
    with (args.output / "screened.csv").open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) < 2 or len({row["group_key"] for row in rows}) != len(rows):
        raise ValueError("Insufficient support or duplicate pseudonyms")
    write_json(args.output / "evaluation_started.json", {"selection_sha256": digest(args.output / "selection.json")})
    target = matrix(rows, ("target_eur",))[:, 0]
    predictions = {}
    for name, spec in specs.items():
        model = CatBoostRegressor()
        model.load_model(str(args.models / spec["file"]))
        values = np.exp(model.predict(matrix(rows, spec["feature_order"]), thread_count=2))
        if not np.all(np.isfinite(values)):
            raise ValueError("Invalid predictions")
        predictions[name] = values
    scores = {name: metrics(target, values) for name, values in predictions.items()}
    expensive = target >= 180000
    result = {
        "status": "CLOSED_WINDOW_SCREENED_EXPLORATORY_COMPARISON",
        "selection_sha256": digest(args.output / "selection.json"),
        "models": {name: spec["sha256"] for name, spec in specs.items()},
        "metrics": scores,
        "mae_improvement_eur": scores["without_geography"]["mae_eur"] - scores["with_geography"]["mae_eur"],
        "paired_95pct_interval_eur": paired_interval(
            target, predictions["without_geography"], predictions["with_geography"],
            [row["group_key"] for row in rows]),
        "price_ge_180k": {name: metrics(target[expensive], values[expensive])
                         for name, values in predictions.items() if expensive.any()},
        "limitations": "Physical identity unverified. Spatially selective strict screening. One snapshot study. Not product acceptance.",
    }
    write_json(args.output / "results.json", result)
    with (args.output / "predictions.csv").open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("group_key", "target_eur", "without_geography_eur", "with_geography_eur"))
        writer.writerows(zip((row["group_key"] for row in rows), target,
                             predictions["without_geography"], predictions["with_geography"], strict=True))
    print(json.dumps(result))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("prepare", "evaluate"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--backup", type=Path)
    parser.add_argument("--pg-restore", type=Path)
    parser.add_argument("--models", type=Path)
    args = parser.parse_args()
    if args.phase == "prepare":
        if not args.backup or not args.pg_restore:
            parser.error("Preparation requires --backup and --pg-restore")
        prepare(args)
    else:
        if not args.models:
            parser.error("Evaluation requires --models")
        evaluate(args)
