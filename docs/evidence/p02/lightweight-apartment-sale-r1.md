# P-02 lightweight apartment-sale experiment R1

The owner authorized one exploratory run on a small sanitized sample of the legacy backup, with object identity explicitly unverified. The run addresses SC-007 and TECH-01/02/05 within the approved research scope and follows the NFR-002 field restrictions. The formal P-02 training and final evaluation rules remain in the experiment protocol.

## Input and comparison

- Source was the 2026-11-04 PostgreSQL backup with SHA-256 `77056b0a4e148ef9ba78ad3131ecfa7c9907924d9f9af56b7632abafb0c029dc`. Its selected tables were streamed through `pg_restore --file=-` without a PostgreSQL connection. No raw COPY output was persisted.
- The starting apartment-sale segment contained 42,541 rows. The filters retained 8,738 active, parsed listings with consistent direct EUR asking prices, area, room count, coordinates, and one legacy object link. Deduplication by linked object retained 8,473 rows. The fixed-seed sample contains 3,500 rows.
- Grouping links listings by legacy object, normalized building address and matching rounded coordinates before sampling. The fixed-seed split has 2,949 train rows in 1,051 groups and 551 validation rows in 262 groups, with zero overlap of assigned groups. Residual duplicate objects across groups are possible. This is cross-sectional validation with no temporal, spatial or final holdout evaluation.
- Both CatBoost variants use area, rooms, floor, building floors and construction year. The geo variant adds latitude and longitude cells of 0.02 degrees. The target is the natural log of the EUR asking price. Predictions are converted back to EUR before evaluation. The dataset contains only the target, allowed features, generated group index and split.

| Variant | MAE, EUR | Median APE | WAPE |
|---|---:|---:|---:|
| Train median | 48,708.83 | 29.19% | 37.52% |
| CatBoost without geography | 33,936.00 | 21.77% | 26.14% |
| CatBoost with geography | 27,342.59 | 19.19% | 21.06% |

On this validation sample, adding geography reduced MAE by 19.43% relative to CatBoost without geography. The result applies to this filtered legacy sample of apartment sales and remains exploratory.

## Reproduction and evidence

Runner SHA-256 is `51978f138393ad3fcee226b67b0fd28d5b9ad1e61aa54c6fe4f35aae54050bef`. CatBoost 1.2.10, Python 3.14.7, seed 1701, 150 iterations per variant, depth 5, learning rate 0.08 and two threads. The parent invoked the command with a 120-second timeout. It exited 0 in 3.5 seconds measured inside the runner.

```powershell
.tmp-p02-catboost-venv/Scripts/python.exe -B scripts/p02_lightweight_experiment.py --pg-restore "C:/Program Files/PostgreSQL/17/bin/pg_restore.exe" --backup runtime/backups/scrapping999-p02-20261104T100405Z-fb37d0e4.dump --output runtime/exports/p02-lightweight-apartment-sale-r1
```

The output directory is local and ignored by Git. A separate readback check verified the exact CSV field set, row counts, dataset digest, group separation, and both model files. Reloaded model predictions reproduced both reported validation MAEs. The check exited 0.

| Artifact | SHA-256 |
|---|---|
| dataset.csv | `b69485abdddb496c296cda259c965614841c3eb3f2aa2e7c961a495b45468174` |
| report.json | `285cf8a5556b9e891d3826420da9f5ab8c22ce1a522fd1fa02bd0f3e39845408` |
| without_geo.cbm | `77797c4a438e13c68a90a4bf28da1c4dd56f21373802ea006db4e4e2e3896c53` |
| with_geo.cbm | `665f17a95e1faa80e9cdc8e4005bbe76711a6ce276f3bcadc15f24220169edde` |
