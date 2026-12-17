"""Bounded P-02 CatBoost fit/predict and paired cohort evaluation."""
from __future__ import annotations

import math
import os
import random
import statistics
import time
from collections import defaultdict
from typing import Any

SEGMENTS = (
    "apartment_sale", "house_sale", "apartment_rent_daily",
    "house_rent_daily", "apartment_rent_monthly", "house_rent_monthly",
)
NUMERIC_FEATURES = ("area_sqm", "rooms", "floor", "total_floors", "land_area_sqm", "build_year")
METRICS = ("mae", "median_ape_pct", "wape_pct")


class ExperimentError(RuntimeError):
    pass


def normalize_export_rows(document: dict[str, Any], *, deadline: float | None = None) -> list[dict[str, Any]]:
    """Translate validated R7 rows to the private, in-memory model row shape."""
    result = []
    for index, row in enumerate(document["primary_rows"]):
        if index % 512 == 0 and deadline is not None and time.monotonic() >= deadline:
            raise ExperimentError("WALL_TIME_LIMIT")
        result.append({
            "row_key": row["row_key"], "group_key": row["group_key"],
            "segment": row["segment"], "split": row["split"],
            "spatial_split": row["spatial_split"],
            "target": float(row["target"]["amount"]), "unit": row["target"]["unit"],
            "features": dict(row["features"]), "spatial_cell": row["spatial_cell"],
        })
    return result


def synthetic_rows() -> list[dict[str, Any]]:
    """Small deterministic six-stratum fixture; no source or real export used."""
    rows = []
    for segment_index, segment in enumerate(SEGMENTS):
        unit = "sale_total" if segment.endswith("sale") else ("per_day" if "daily" in segment else "per_month")
        serial = 0
        for split, prefix, cells in (
            # Each geography cohort needs two disjoint groups so the synthetic
            # smoke exercises the same support gate as a real evaluation.
            ("train", "tr", ("1" * 64, "2" * 64, None, "3" * 64, "4" * 64, None)),
            ("validation", "va", ("5" * 64, "6" * 64, None, "7" * 64, "8" * 64, None)),
        ):
            for group_index, cell in enumerate(cells):
                group = f"{segment_index:02d}{prefix}{group_index:02d}".encode().hex().ljust(64, "0")[:64]
                for repeat in range(2):
                    serial += 1
                    rows.append({
                        "row_key": f"{segment_index:02d}{serial:06d}".encode().hex().ljust(64, "0")[:64],
                        "group_key": group, "segment": segment, "split": split,
                        "spatial_split": "spatial_train" if group_index % 2 == 0 else "spatial_holdout",
                        "target": float(80000 + segment_index * 1000 + serial * 125), "unit": unit,
                        "features": {"area_sqm": 50.0 + serial, "rooms": 2.0,
                                     "floor": None if serial % 3 == 0 else 3.0,
                                     "total_floors": 9.0, "land_area_sqm": None,
                                     "build_year": 2000.0 + serial % 20},
                        "spatial_cell": cell,
                    })
    return rows


def _check_group_integrity(rows: list[dict[str, Any]]) -> None:
    seen_rows: set[str] = set()
    assignments: dict[str, tuple[str, str, str]] = {}
    for row in rows:
        if row["row_key"] in seen_rows:
            raise ExperimentError("DUPLICATE_ROW_KEY")
        seen_rows.add(row["row_key"])
        split = row["split"]
        spatial_split = row["spatial_split"] or "NONE"
        # Split/tier consistency is global in the exporter; fitting remains
        # stratified by segment below.
        assignment = (split, spatial_split)
        previous = assignments.setdefault(row["group_key"], assignment)
        if previous != assignment:
            raise ExperimentError("GROUP_CROSSES_SEGMENT_OR_SPLIT")
        if not math.isfinite(row["target"]) or row["target"] <= 0:
            raise ExperimentError("INVALID_TARGET")
        expected_unit = "sale_total" if row["segment"].endswith("sale") else ("per_day" if "daily" in row["segment"] else "per_month")
        if row["unit"] != expected_unit:
            raise ExperimentError("TARGET_UNIT_MISMATCH")
        if set(row["features"]) != set(NUMERIC_FEATURES):
            raise ExperimentError("FEATURE_ALLOWLIST_MISMATCH")


def _assert_disjoint_groups(train_rows: list[dict[str, Any]], eval_rows: list[dict[str, Any]]) -> None:
    train_groups = {row["group_key"] for row in train_rows}
    eval_groups = {row["group_key"] for row in eval_rows}
    if train_groups & eval_groups:
        raise ExperimentError("GROUP_LEAKAGE_ACROSS_TRAIN_EVAL")


def _supports(train_rows: list[dict[str, Any]], eval_rows: list[dict[str, Any]]) -> tuple[str, int, int]:
    train_groups = len({row["group_key"] for row in train_rows})
    eval_groups = len({row["group_key"] for row in eval_rows})
    if not train_rows or not eval_rows or train_groups < 2:
        return "INSUFFICIENT_SUPPORT", train_groups, eval_groups
    return ("UNSTABLE" if eval_groups < 2 else "COMPUTED"), train_groups, eval_groups


def _feature_matrix(rows: list[dict[str, Any]], *, with_geo: bool) -> list[list[Any]]:
    matrix = []
    for row in rows:
        values = [float("nan") if value is None else float(value)
                  for value in (row["features"][name] for name in NUMERIC_FEATURES)]
        if with_geo:
            if row["spatial_cell"] is None:
                raise ExperimentError("GEO_COHORT_CONTAINS_NULL_CELL")
            values.append(row["spatial_cell"])
        matrix.append(values)
    return matrix


def _missing_counts(rows: list[dict[str, Any]]) -> dict[str, int]:
    return {name: sum(row["features"][name] is None for row in rows) for name in NUMERIC_FEATURES}


def _metric_values(targets: list[float], predictions: list[float]) -> dict[str, float]:
    if not targets or len(targets) != len(predictions):
        raise ExperimentError("METRIC_INPUT_INVALID")
    errors = [abs(actual - predicted) for actual, predicted in zip(targets, predictions)]
    return {
        "mae": statistics.fmean(errors),
        "median_ape_pct": statistics.median(error / actual * 100 for error, actual in zip(errors, targets)),
        "wape_pct": sum(errors) / sum(abs(value) for value in targets) * 100,
    }


def _percentile(sorted_values: list[float], fraction: float) -> float:
    position = (len(sorted_values) - 1) * fraction
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return sorted_values[lower]
    return sorted_values[lower] + (sorted_values[upper] - sorted_values[lower]) * (position - lower)


def _group_bootstrap(eval_rows: list[dict[str, Any]], left: list[float], right: list[float], *,
                     samples: int, seed: int, deadline: float,
                     max_ram_bytes: int = 8 * 1024**3) -> dict[str, Any]:
    by_group: dict[str, list[int]] = defaultdict(list)
    for index, row in enumerate(eval_rows):
        by_group[row["group_key"]].append(index)
    group_keys = sorted(by_group)
    targets = [row["target"] for row in eval_rows]
    point_left = _metric_values(targets, left)
    point_right = _metric_values(targets, right)
    point_difference = {metric: point_left[metric] - point_right[metric] for metric in METRICS}
    if len(group_keys) < 2:
        return {"status": "UNSTABLE", "groups": len(group_keys), "resamples": 0,
                "point_difference": point_difference, "ci95": None}
    rng = random.Random(seed)
    differences: dict[str, list[float]] = {metric: [] for metric in METRICS}
    for sample_index in range(samples):
        if time.monotonic() >= deadline:
            raise ExperimentError("WALL_TIME_LIMIT")
        if sample_index % 16 == 0 and _current_rss_bytes() >= max_ram_bytes:
            raise ExperimentError("RAM_LIMIT")
        sampled_groups = [rng.choice(group_keys) for _ in group_keys]
        indexes = [index for group in sampled_groups for index in by_group[group]]
        y = [targets[index] for index in indexes]
        left_metrics = _metric_values(y, [left[index] for index in indexes])
        right_metrics = _metric_values(y, [right[index] for index in indexes])
        for metric in METRICS:
            differences[metric].append(left_metrics[metric] - right_metrics[metric])
    return {
        "status": "COMPUTED", "groups": len(group_keys), "resamples": samples,
        "point_difference": {metric: point_left[metric] - point_right[metric] for metric in METRICS},
        "ci95": {metric: [_percentile(sorted(values), 0.025), _percentile(sorted(values), 0.975)]
                 for metric, values in differences.items()},
        "direction": "left_minus_right; lower candidate error yields a negative value",
    }


class _BudgetCallback:
    def __init__(self, deadline: float, max_ram_bytes: int):
        self.deadline = deadline
        self.max_ram_bytes = max_ram_bytes
        self.stop_reason: str | None = None

    def after_iteration(self, info: Any) -> bool:
        if time.monotonic() >= self.deadline:
            self.stop_reason = "WALL_TIME_LIMIT"
            return False
        if _current_rss_bytes() > self.max_ram_bytes:
            self.stop_reason = "RAM_LIMIT"
            return False
        return True


def _current_rss_bytes() -> int:
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                        ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                        ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]

        counters = Counters()
        counters.cb = ctypes.sizeof(counters)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.GetCurrentProcess.restype = wintypes.HANDLE
        psapi = ctypes.WinDLL("psapi", use_last_error=True)
        psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
        psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
        handle = kernel32.GetCurrentProcess()
        if not psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
            raise ExperimentError("RAM_MONITOR_UNAVAILABLE")
        return int(counters.WorkingSetSize)
    try:
        import resource
    except ImportError:
        raise ExperimentError("RAM_MONITOR_UNAVAILABLE") from None
    value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return int(value if os.name == "darwin" else value * 1024)


def _fit_predict(train_rows: list[dict[str, Any]], eval_rows: list[dict[str, Any]], *,
                 with_geo: bool, model_config: dict[str, Any], deadline: float,
                 max_ram_bytes: int) -> list[float]:
    from catboost import CatBoostRegressor

    if time.monotonic() >= deadline:
        raise ExperimentError("WALL_TIME_LIMIT")
    if _current_rss_bytes() >= max_ram_bytes:
        raise ExperimentError("RAM_LIMIT")
    params = dict(model_config)
    params.update({"task_type": "CPU", "thread_count": 2, "used_ram_limit": "8gb",
                   "allow_writing_files": False, "verbose": False})
    callback = _BudgetCallback(deadline, max_ram_bytes)
    model = CatBoostRegressor(**params)
    model.fit(_feature_matrix(train_rows, with_geo=with_geo),
              [row["target"] for row in train_rows],
              cat_features=[len(NUMERIC_FEATURES)] if with_geo else None,
              callbacks=[callback])
    if callback.stop_reason:
        raise ExperimentError(callback.stop_reason)
    if time.monotonic() >= deadline or _current_rss_bytes() >= max_ram_bytes:
        raise ExperimentError("WALL_TIME_LIMIT" if time.monotonic() >= deadline else "RAM_LIMIT")
    predictions = model.predict(_feature_matrix(eval_rows, with_geo=with_geo), thread_count=2)
    if time.monotonic() >= deadline or _current_rss_bytes() >= max_ram_bytes:
        raise ExperimentError("WALL_TIME_LIMIT" if time.monotonic() >= deadline else "RAM_LIMIT")
    return [float(value) for value in predictions]


def _support_report(train_rows: list[dict[str, Any]], eval_rows: list[dict[str, Any]], status: str,
                    train_groups: int, eval_groups: int) -> dict[str, Any]:
    return {"status": status, "train_rows": len(train_rows), "train_groups": train_groups,
            "evaluation_rows": len(eval_rows), "evaluation_groups": eval_groups,
            "train_numeric_nulls": _missing_counts(train_rows),
            "evaluation_numeric_nulls": _missing_counts(eval_rows)}


def build_cohorts(segment_rows: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    """Select each eval cohort once so paired arms receive the same rows/groups."""
    ordinary_train = [row for row in segment_rows if row["split"] == "train"]
    ordinary_eval = [row for row in segment_rows if row["split"] == "validation"]
    paired_train = [row for row in ordinary_train if row["spatial_cell"] is not None]
    paired_eval = [row for row in ordinary_eval if row["spatial_cell"] is not None]
    spatial_train = [row for row in segment_rows if row["spatial_split"] == "spatial_train" and row["spatial_cell"] is not None]
    spatial_eval = [row for row in segment_rows if row["spatial_split"] == "spatial_holdout" and row["spatial_cell"] is not None]
    return {"ordinary_train": ordinary_train, "ordinary_eval": ordinary_eval,
            "paired_train": paired_train, "paired_eval": paired_eval,
            "spatial_train": spatial_train, "spatial_eval": spatial_eval}


def _run_full_nogeo(train_rows: list[dict[str, Any]], eval_rows: list[dict[str, Any]], *,
                    config: dict[str, Any], samples: int, seed: int, deadline: float,
                    max_ram_bytes: int) -> dict[str, Any]:
    _assert_disjoint_groups(train_rows, eval_rows)
    status, train_groups, eval_groups = _supports(train_rows, eval_rows)
    result = _support_report(train_rows, eval_rows, status, train_groups, eval_groups)
    result["missing_geo_rows"] = {"train": sum(r["spatial_cell"] is None for r in train_rows),
                                  "evaluation": sum(r["spatial_cell"] is None for r in eval_rows)}
    if status == "INSUFFICIENT_SUPPORT":
        result["geography_missingness_subgroups"] = {
            name: {"status": "INSUFFICIENT_SUPPORT", "evaluation_rows": 0, "evaluation_groups": 0,
                   "candidate_metrics": None, "baseline_metrics": None, "candidate_minus_baseline": None}
            for name in ("geo_present", "geo_missing")
        }
        return result
    predictions = _fit_predict(train_rows, eval_rows, with_geo=False, model_config=config,
                               deadline=deadline, max_ram_bytes=max_ram_bytes)
    baseline = statistics.median(row["target"] for row in train_rows)
    targets = [row["target"] for row in eval_rows]
    baseline_predictions = [baseline] * len(eval_rows)
    result["candidate_metrics"] = _metric_values(targets, predictions)
    result["baseline_metrics"] = _metric_values(targets, baseline_predictions)
    result["candidate_minus_baseline"] = _group_bootstrap(
        eval_rows, predictions, baseline_predictions, samples=samples, seed=seed, deadline=deadline,
        max_ram_bytes=max_ram_bytes)
    result["geography_missingness_subgroups"] = {}
    for subgroup_name, selected in (
        ("geo_present", [i for i, row in enumerate(eval_rows) if row["spatial_cell"] is not None]),
        ("geo_missing", [i for i, row in enumerate(eval_rows) if row["spatial_cell"] is None]),
    ):
        subgroup_rows = [eval_rows[i] for i in selected]
        subgroup_predictions = [predictions[i] for i in selected]
        subgroup_baseline = [baseline_predictions[i] for i in selected]
        subgroup_groups = len({row["group_key"] for row in subgroup_rows})
        if not subgroup_rows:
            result["geography_missingness_subgroups"][subgroup_name] = {
                "status": "INSUFFICIENT_SUPPORT", "evaluation_rows": 0, "evaluation_groups": 0,
                "candidate_metrics": None, "baseline_metrics": None, "candidate_minus_baseline": None,
            }
            continue
        result["geography_missingness_subgroups"][subgroup_name] = {
            "status": "COMPUTED" if subgroup_groups >= 2 else "UNSTABLE",
            "evaluation_rows": len(subgroup_rows), "evaluation_groups": subgroup_groups,
            "candidate_metrics": _metric_values([r["target"] for r in subgroup_rows], subgroup_predictions),
            "baseline_metrics": _metric_values([r["target"] for r in subgroup_rows], subgroup_baseline),
            "candidate_minus_baseline": _group_bootstrap(
                subgroup_rows, subgroup_predictions, subgroup_baseline, samples=samples,
                seed=seed + (1 if subgroup_name == "geo_present" else 2), deadline=deadline,
                max_ram_bytes=max_ram_bytes),
        }
        if subgroup_groups < 2:
            result["geography_missingness_subgroups"][subgroup_name]["status"] = "UNSTABLE"
    if result["candidate_minus_baseline"]["status"] != "COMPUTED":
        result["status"] = "UNSTABLE"
    return result


def _run_matched_pair(train_rows: list[dict[str, Any]], eval_rows: list[dict[str, Any]], *,
                      config: dict[str, Any], samples: int, seed: int, deadline: float,
                      max_ram_bytes: int) -> dict[str, Any]:
    if any(row["spatial_cell"] is None for row in train_rows + eval_rows):
        raise ExperimentError("MATCHED_GEO_COHORT_HAS_NULL_CELL")
    _assert_disjoint_groups(train_rows, eval_rows)
    status, train_groups, eval_groups = _supports(train_rows, eval_rows)
    result = _support_report(train_rows, eval_rows, status, train_groups, eval_groups)
    result["paired_row_keys_equal"] = True
    result["paired_group_sets_equal"] = True
    if status == "INSUFFICIENT_SUPPORT":
        return result
    no_geo = _fit_predict(train_rows, eval_rows, with_geo=False, model_config=config,
                          deadline=deadline, max_ram_bytes=max_ram_bytes)
    with_geo = _fit_predict(train_rows, eval_rows, with_geo=True, model_config=config,
                            deadline=deadline, max_ram_bytes=max_ram_bytes)
    baseline_value = statistics.median(row["target"] for row in train_rows)
    baseline = [baseline_value] * len(eval_rows)
    targets = [row["target"] for row in eval_rows]
    result["no_geo_metrics"] = _metric_values(targets, no_geo)
    result["geo_metrics"] = _metric_values(targets, with_geo)
    result["baseline_metrics"] = _metric_values(targets, baseline)
    result["geo_minus_no_geo"] = _group_bootstrap(
        eval_rows, with_geo, no_geo, samples=samples, seed=seed, deadline=deadline, max_ram_bytes=max_ram_bytes)
    result["no_geo_minus_baseline"] = _group_bootstrap(
        eval_rows, no_geo, baseline, samples=samples, seed=seed + 1, deadline=deadline, max_ram_bytes=max_ram_bytes)
    result["geo_minus_baseline"] = _group_bootstrap(
        eval_rows, with_geo, baseline, samples=samples, seed=seed + 2, deadline=deadline, max_ram_bytes=max_ram_bytes)
    if eval_groups < 2:
        result["status"] = "UNSTABLE"
    return result


def run_experiment(rows: list[dict[str, Any]], *, model_config: dict[str, Any],
                   bootstrap_samples: int = 2000, seed: int = 20261104,
                   max_ram_bytes: int = 8 * 1024**3, wall_seconds: int = 7200,
                   synthetic: bool = False) -> dict[str, Any]:
    start = time.monotonic()
    deadline = start + wall_seconds
    _check_group_integrity(rows)
    outputs: dict[str, Any] = {}
    for segment_index, segment in enumerate(SEGMENTS):
        segment_rows = [row for row in rows if row["segment"] == segment]
        if not segment_rows:
            outputs[segment] = {
                "status": "INSUFFICIENT_SUPPORT", "reason": "NO_PRIMARY_ROWS",
                "coverage": {"ordinary_train_rows": 0, "ordinary_train_groups": 0,
                             "ordinary_validation_rows": 0, "ordinary_validation_groups": 0,
                             "ordinary_train_missing_geo_rows": 0, "ordinary_validation_missing_geo_rows": 0,
                             "spatial_train_rows": 0, "spatial_train_geo_rows": 0,
                             "spatial_holdout_rows": 0, "spatial_holdout_geo_rows": 0,
                             "spatial_missing_or_unassigned_rows": 0},
                "ordinary_full_cohort_no_geo": {"status": "INSUFFICIENT_SUPPORT", "train_rows": 0, "evaluation_rows": 0},
                "ordinary_matched_geo_pair": {"status": "INSUFFICIENT_SUPPORT", "train_rows": 0, "evaluation_rows": 0},
                "spatial_stress_matched_pair": {"status": "INSUFFICIENT_SUPPORT", "train_rows": 0, "evaluation_rows": 0},
            }
            continue
        cohorts = build_cohorts(segment_rows)
        ordinary_train, ordinary_eval = cohorts["ordinary_train"], cohorts["ordinary_eval"]
        paired_train, paired_eval = cohorts["paired_train"], cohorts["paired_eval"]
        spatial_train, spatial_eval = cohorts["spatial_train"], cohorts["spatial_eval"]
        outputs[segment] = {
            "target_unit": segment_rows[0]["unit"],
            "coverage": {
                "ordinary_train_rows": len(ordinary_train),
                "ordinary_train_groups": len({row["group_key"] for row in ordinary_train}),
                "ordinary_validation_rows": len(ordinary_eval),
                "ordinary_validation_groups": len({row["group_key"] for row in ordinary_eval}),
                "ordinary_train_missing_geo_rows": sum(row["spatial_cell"] is None for row in ordinary_train),
                "ordinary_validation_missing_geo_rows": sum(row["spatial_cell"] is None for row in ordinary_eval),
                "spatial_train_rows": sum(row["spatial_split"] == "spatial_train" for row in segment_rows),
                "spatial_train_geo_rows": len(spatial_train),
                "spatial_holdout_rows": sum(row["spatial_split"] == "spatial_holdout" for row in segment_rows),
                "spatial_holdout_geo_rows": len(spatial_eval),
                "spatial_missing_or_unassigned_rows": sum(row["spatial_split"] is None or row["spatial_cell"] is None for row in segment_rows),
            },
            "ordinary_full_cohort_no_geo": _run_full_nogeo(
                ordinary_train, ordinary_eval, config=model_config, samples=bootstrap_samples,
                seed=seed + segment_index * 10, deadline=deadline, max_ram_bytes=max_ram_bytes),
            "ordinary_matched_geo_pair": _run_matched_pair(
                paired_train, paired_eval, config=model_config, samples=bootstrap_samples,
                seed=seed + segment_index * 10 + 3, deadline=deadline, max_ram_bytes=max_ram_bytes),
            "spatial_stress_matched_pair": _run_matched_pair(
                spatial_train, spatial_eval, config=model_config, samples=bootstrap_samples,
                seed=seed + segment_index * 10 + 6, deadline=deadline, max_ram_bytes=max_ram_bytes),
        }
    if time.monotonic() >= deadline:
        raise ExperimentError("WALL_TIME_LIMIT")
    return {
        "status": "SYNTHETIC_SMOKE_PASS" if synthetic else "RESEARCH_METRICS_COMPUTED",
        "research_only": True,
        "synthetic": synthetic,
        "segments": outputs,
        "pooled_metrics": False,
        "group_ids_or_row_ids_emitted": False,
        "predictions_emitted": False,
        "final_holdout_used": False,
        "runtime": {"cpu_threads": 2, "in_process_ram_cap_bytes": max_ram_bytes,
                    "wall_seconds_cap": wall_seconds, "scratch_files": None,
                    "scratch_usage_enforced": False,
                    "os_isolation": "NOT_PROVEN_BY_IN_PROCESS_RUNNER",
                    "elapsed_seconds": round(time.monotonic() - start, 6)},
        "bootstrap": {"resamples": bootstrap_samples, "seed": seed, "unit": "whole evaluation groups"},
    }
