"""Materialize all research duplicate candidates, with no identity decisions."""
from collections import Counter
import math

from scipy.spatial import cKDTree

from p02_improvement_data import read_csv, write_json
from p02_improvement_study import ROOT, coord, csv_save, numeric
from p02_lightweight_experiment import digest


def main():
    rows = read_csv(ROOT / "development-enriched.csv")
    xy = coord(rows)
    records, counts = [], Counter()
    for i, j in sorted(cKDTree(xy).query_pairs(.15)):
        a, b = rows[i], rows[j]
        if abs(numeric(a, "total_area_m2") - numeric(b, "total_area_m2")) > max(1, .02 * numeric(a, "total_area_m2")):
            continue
        known = [k for k in ("rooms", "floor", "floors_total") if a[k] and b[k]]
        conflicts = [k for k in known if float(a[k]) != float(b[k])]
        label = "conflicting_unit_features" if conflicts else "compatible_unit_features" if "floor" in known and "rooms" in known else "insufficient_unit_features"
        counts[label] += 1
        records.append({"left_row_key": a["row_key"], "right_row_key": b["row_key"],
            "same_conservative_group": a["group"] == b["group"], "category": label,
            "distance_m_approx": round(float(((xy[i] - xy[j]) ** 2).sum() ** .5) * 1000, 2),
            "area_delta_m2": abs(numeric(a, "total_area_m2") - numeric(b, "total_area_m2")),
            "conflicting_fields": ",".join(conflicts), "manual_decision": "PENDING"})
    path = ROOT / "duplicate-manual-queue.csv"
    csv_save(path, records, list(records[0]))
    write_json(ROOT / "duplicate-queue-manifest.json", {"pairs": len(records), "categories": dict(counts),
        "csv_sha256": digest(path), "decision": "All PENDING; feature conflicts do not prove different objects; compatible features do not prove same object.",
        "groups_changed": False, "db_writes": False})
    print(dict(counts))


if __name__ == "__main__":
    main()
