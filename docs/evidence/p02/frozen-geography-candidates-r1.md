# P-02 frozen geography candidates

The spatial CV winner from the [paired geography search](geography-search-r1.md) and its matched no-geography control were refit on all 8,038 development listings. The shared CatBoost 1.2.10 settings are depth 8, 900 trees, learning rate 0.06, L2 of 10, seed 20261108, two threads and RMSE on log EUR asking price. Both models use area, rooms, floor, number of floors and construction year. The geographic model adds the two numeric 0.02-degree cell indexes. Construction year is missing throughout this development snapshot. The manifest fixes the ordered inputs and model hashes.

The training command exited 0 in 3.21 seconds as measured by the runner, with a 120-second parent timeout. After saving and reloading each model, its predictions on 64 development rows matched exactly and were finite after exponentiation. This is an artifact check. The runner did not read the previous test files or compute fresh accuracy.

```powershell
.tmp-p02-catboost-venv/Scripts/python.exe -B scripts/p02_freeze_geography_candidate.py --development runtime/exports/p02-isolated-search-r1/development.csv --scores runtime/exports/p02-geography-search-r1/report.json --output runtime/exports/p02-geography-candidate-r1
```

| Artifact | SHA-256 |
|---|---|
| Development CSV | `3cc99112cb97ba78aa74bd5b1ecdb6eafeb51f77801956f32b02dc65da16b6be` |
| Search report | `ade63fc3c704c1bd8ebf3344788b382658302497a4042fc00fc33955050b03fe` |
| Freeze runner | `d796f3dae29d76823fb2a7dd4495fd89be357bf2b23646e49242de61485e6dd7` |
| Model with geography | `ac1b57b7eb50498638216ec760493676903c7c319fc6687951f74d495a2b164b` |
| Model without geography | `e65258f3ff14bd6d4395239e4500e608288bbb1a86238183d1f4da63f1587807` |

## Fresh evaluation protocol

Use a newer independently sourced apartment-sale export, with consistent direct EUR asking prices, the same feature definitions, and a documented observation date. Before looking at scores, pin the source, the row selection, both model hashes and the split. Exclude objects or unresolved duplicate groups linked to any earlier development or test partition. Reconcile object identity across snapshots through a controlled source-side mapping. Generated group indexes in the old CSV are local to that extraction and cannot prove cross-snapshot isolation on their own. Keep source identifiers out of the sanitized evaluation file.

Evaluate both frozen models once on the same eligible rows and calculate the paired change in MAE in EUR. Report a 95% paired bootstrap interval over groups with 2,000 resamples and seed 20261108, median absolute percentage error, and mean signed error for the pre-existing band from 180,000 EUR. For any distinct geographic test, separate its blocks and object groups from all earlier partitions and the other test. Report exclusion counts and support before metrics. The outcome is exploratory, and formal acceptance retains its separate protocol.

Local inventory contained no suitable fresh export or newer backup than the one dated 2026-11-04. The two prior test sets have already been evaluated. Fresh evaluation is pending.

## Evaluator

`scripts/p02_evaluate_frozen_geography.py` accepts a sanitized CSV, its manifest, the separately reviewed manifest hash, and a reconciliation report. The input must use these exact columns in order:

```text
group_key,observed_date,target_eur,total_area_m2,rooms,floor,floors_total,construction_year,geo_lat_cell,geo_lon_cell
```

Use 64 lowercase hexadecimal characters for group pseudonyms. All observation dates must be after 2026-11-04 and on or before the stated snapshot date. The manifest binds the input hashes, the prior split, the eligible row and group counts, and the number excluded as prior or unresolved objects. The evaluator checks the evidence binding and the reported zero overlap. The separate reconciliation review establishes whether that claim is supported by the source.

```powershell
.tmp-p02-catboost-venv/Scripts/python.exe -B scripts/p02_evaluate_frozen_geography.py --dataset <fresh.csv> --manifest <manifest.json> --reviewed-manifest-sha <reviewed-sha256> --reconciliation <reviewed-reconciliation-report> --models runtime/exports/p02-geography-candidate-r1
```

A successful run writes aggregate metrics under `runtime/exports/p02-fresh-evaluations/<dataset-sha256>/`. The runner exclusively creates that directory before parsing labels. It refuses a second run for the same file in this checkout. This is a local guard.

The end-to-end check on two synthetic rows loaded both real frozen models, emitted the expected aggregate fields, refused a repeated invocation and refused a manifest reporting overlap. The first test attempt hit a filesystem access error in the OS temporary directory. The workspace-local rerun exited 0. No old test CSV or fresh real dataset was evaluated.
