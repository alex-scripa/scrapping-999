"""Verify R4 frozen artifact manifests and the verbatim interim review hash."""
from pathlib import Path
import hashlib

ROOT = Path(__file__).resolve().parents[1]


def verify_manifest(path: Path) -> tuple[int, list[str]]:
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line or line[0] not in "0123456789abcdef":
            continue
        digest, relative = line.split("  ", 1)
        rows.append((digest, relative))
    mismatches = [relative for digest, relative in rows
                  if hashlib.sha256((ROOT / relative).read_bytes()).hexdigest() != digest]
    return len(rows), mismatches


if __name__ == "__main__":
    r4_package = ROOT / "docs/evidence/p02/r8-export/runtime-package/r4-topology/snapshot-sha256.txt"
    r5_package = ROOT / "docs/evidence/p02/r8-export/runtime-package/r5-topology/snapshot-sha256.txt"
    offline_package = ROOT / "docs/evidence/p02/r8-export/offline-package/snapshot-sha256.txt"
    review = ROOT / "docs/governance-reviews/p02-r8-runtime-topology-review-r4-interim.md"
    r4_count, r4_bad = verify_manifest(r4_package)
    r5_count, r5_bad = verify_manifest(r5_package)
    offline_count, offline_bad = verify_manifest(offline_package)
    review_hash = hashlib.sha256(review.read_bytes()).hexdigest()
    print(f"r4_snapshot_files={r4_count} verified={r4_count-len(r4_bad)} mismatches={r4_bad}")
    print(f"r5_snapshot_files={r5_count} verified={r5_count-len(r5_bad)} mismatches={r5_bad}")
    print(f"offline_package_files={offline_count} verified={offline_count-len(offline_bad)} mismatches={offline_bad}")
    print(f"interim_review_sha256={review_hash}")
    if r4_bad or r5_bad or offline_bad:
        raise SystemExit(1)
