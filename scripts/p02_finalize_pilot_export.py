"""Build an evaluation input from a post-window bundle and reviewed decisions."""
import argparse
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import re

from p02_lightweight_experiment import digest
from p02_reconcile_pilot_preview import END, FIELDS
from p02_review_pilot_cards import write_json


PRIOR_SPLIT_SHA = "34273e6e480d1867126eeaf04e9f4affb4c0d53fc3394004afd91758e92f5183"
REASONS = {
    "APPROVE": {"DISTINCT_IDENTITY_REVIEWED"},
    "EXCLUDE": {"PRIOR_OR_POSSIBLE_DUPLICATE", "INSUFFICIENT_IDENTITY_EVIDENCE"},
}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def finalize(bundle_dir, decisions_path, reviewed_sha, output, now):
    if now < END:
        raise ValueError("Pilot window is still open")
    manifest_path = bundle_dir / "bundle.json"
    bundle = read_json(manifest_path)
    captured = datetime.fromisoformat(bundle["captured_at"])
    if not END <= captured <= now:
        raise ValueError("A new bundle captured after the pilot cutoff is required")
    if not re.fullmatch(r"[0-9a-f]{64}", reviewed_sha) or digest(decisions_path) != reviewed_sha:
        raise ValueError("Reviewed decision digest mismatch")
    decisions = read_json(decisions_path)
    if (set(decisions) != {"bundle_sha256", "decisions"} or decisions["bundle_sha256"] != digest(manifest_path)
            or bundle["status"] != "UNREVIEWED_PILOT_BUNDLE"):
        raise ValueError("Decisions do not match the unreviewed bundle")
    pending_path, review_path = bundle_dir / "pending.csv", bundle_dir / "card-review.json"
    if digest(pending_path) != bundle["pending_sha256"] or digest(review_path) != bundle["card_review_sha256"]:
        raise ValueError("Bundle content digest mismatch")
    with pending_path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if tuple(reader.fieldnames or ()) != FIELDS:
            raise ValueError("Unexpected pilot columns")
        rows = list(reader)
    cases = read_json(review_path)["cases"]
    expected = {row["group_key"] for row in rows}
    if (len(expected) != len(rows) or len(cases) != len(rows)
            or {case["group_key"] for case in cases} != expected
            or not all(re.fullmatch(r"[0-9a-f]{64}", key) for key in expected)):
        raise ValueError("Bundle rows and case keys differ")
    choices = {}
    for decision in decisions["decisions"]:
        if set(decision) != {"group_key", "decision", "reason"}:
            raise ValueError("Unexpected decision fields")
        key, choice, reason = (decision[name] for name in ("group_key", "decision", "reason"))
        if key not in expected or key in choices or reason not in REASONS.get(choice, set()):
            raise ValueError("Every case requires one final decision with an allowed reason")
        choices[key] = choice
    if set(choices) != expected:
        raise ValueError("Some cases lack a reviewed decision")
    if any(choices[case["group_key"]] == "APPROVE" and case["screening"] == "possible_match" for case in cases):
        raise ValueError("Possible duplicate cannot enter this pilot")
    eligible = [row for row in rows if choices[row["group_key"]] == "APPROVE"]
    if len(eligible) < 2 or bundle["source_rows"] < len(rows):
        raise ValueError("Insufficient approved groups or inconsistent source count")
    output.mkdir(parents=True, exist_ok=False)
    csv_path = output / "fresh.csv"
    with csv_path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, FIELDS)
        writer.writeheader()
        writer.writerows(eligible)
    reconciliation = output / "reconciliation.json"
    write_json(reconciliation, {
        "status": "PREPARED_FROM_REVIEWED_DECISIONS", "reviewed_decisions_sha256": reviewed_sha,
        "bundle_sha256": digest(manifest_path), "source_rows": bundle["source_rows"],
        "approved_groups": len(eligible), "excluded_rows": bundle["source_rows"] - len(eligible),
        "scope": "Reviewer-supplied object separation decisions; automated screening is not proof of identity.",
    })
    write_json(output / "manifest.json", {
        "dataset_sha256": digest(csv_path), "source_sha256": bundle["source_sha256"],
        "snapshot_date": captured.astimezone(END.tzinfo).date().isoformat(),
        "prior_split_manifest_sha256": PRIOR_SPLIT_SHA, "reconciliation_report_sha256": digest(reconciliation),
        "eligible_rows": len(eligible), "eligible_groups": len(eligible),
        "excluded_prior_or_unresolved_rows": bundle["source_rows"] - len(eligible),
        "cross_snapshot_overlap_groups": 0, "segment": "apartment_sale", "target": "direct_eur_asking_price",
    })


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--decisions", type=Path, required=True)
    parser.add_argument("--reviewed-decisions-sha", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    finalize(args.bundle, args.decisions, args.reviewed_decisions_sha, args.output, datetime.now(timezone.utc))
