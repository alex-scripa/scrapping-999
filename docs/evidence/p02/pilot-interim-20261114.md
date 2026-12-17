# Intermediate frozen-model comparison on November 14

The owner requested the next study before the prospective window closed. This intermediate run uses the linked 41-row preview captured on November 10 at 19:29 Bucharest time. It does not use the later 1,504-candidate inventory because a reconciled export of that inventory is unavailable. Both frozen models were loaded after manifest and model hash checks. Neither was refitted.

The input remains unreviewed for physical object identity. A possible duplicate subgroup is reported to disclose the entire input, and is unsuitable for an independent evaluation claim. All metrics below describe this small convenience preview. They do not establish formal pilot acceptance.

| Preview subgroup | Rows | Geography MAE, EUR | No-geography MAE, EUR |
|---|---:|---:|---:|
| All pending candidates | 41 | 23,976.57 | 31,846.22 |
| No screening match | 10 | 39,875.74 | 62,536.68 |
| Only conflicting pairs | 23 | 20,435.50 | 22,907.83 |
| Possible match | 8 | 14,283.20 | 19,180.99 |
| Asking price at least EUR 180,000 | 4 | 93,216.85 | 63,476.67 |

The overall MAE reduction was EUR 7,869.64 or 24.71%. The descriptive paired bootstrap interval was −1,544 to +17,289 EUR, using 2,000 resamples and seed 20261108. Unknown object dependence makes the interval provisional. Median absolute percentage error was 19.84% with geography and 31.20% without it. Within 5% were 17.07% and 21.95% respectively. Both models underestimated each of the four high-price observations. The geography model's mean signed error in this band was −93,216.85 EUR.

## Consumption and future evaluation

These labels have now been evaluated. The complete bundle and row keys are pinned in the local start record. Do not use these rows or their reposts as untouched future evaluation data. The old preview uses one-time pseudonyms and has no persisted source-ID mapping, so its keys alone cannot support cross-snapshot exclusion. A conservative future source-side screen must exclude every object present at or before this preview capture, including reposts, in addition to the original training/test exclusions. If that exclusion cannot be established, the next result remains exploratory.

The finalizer for the prospective pilot was not changed or invoked. No identity approvals were generated. The 16 November window-end plan remains a separate workflow requiring new reconciliation and explicit accounting for this intermediate consumption.

## Reproduction

```powershell
.tmp-p02-catboost-venv/Scripts/python.exe -B scripts/p02_interim_pilot_comparison.py
```

The run exited 0. Input CSV and card-review hashes and all 41 row links were verified before predictions. A local consumed marker was written first. A readback audit recomputed aggregate errors from reloaded models, confirmed input and model hashes, and checked support totals. Models and training data were unchanged.

Local report is `runtime/exports/p02-pilot-interim-20261114/report.json`.
