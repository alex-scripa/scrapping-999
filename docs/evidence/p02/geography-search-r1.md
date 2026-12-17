# P-02 paired geography search on development data

The experiment extends the approved exploratory apartment-sale research under SC-007 and TECH-01/02/05. It reads only the pinned 8,038-row development CSV from the [isolated search](isolated-model-search-r1.md). Neither consumed test set was opened. This is development comparison on legacy asking prices with unverified object identities.

The plan was written before fitting. It fixes 36 configurations across CatBoost, ridge regression and nearest neighbors. Every geographic variant has a no-geography counterpart with the same model settings. CatBoost compares numeric cells, numeric cells plus categorical cells at 0.02 and 0.06 degrees, and comparable prices. Ridge uses 24 training-derived spatial landmarks with Gaussian features. Nearest neighbors compares standardized structural distance with and without a spatial term. Imputation, scaling, comparable prices and landmarks use training rows within the fold. The year of construction is missing for all rows, and standardized models replace that column with a constant.

The grouped folds have 2,680, 2,679 and 2,679 validation rows. The spatial folds use 0.10-degree blocks and contain 3,562, 1,431 and 1,652 validation rows. A deterministic assignment drops 1,393 rows from the spatial regime to preserve both object-group and block separation. Each retained group is in exactly one validation fold per regime. The two regimes reuse development rows and do not form independent test samples. Training and validation are disjoint within each fold. The spatial blocks can touch.

| Model and geographic features | Group CV MAE | Matched no-geo MAE | Spatial CV MAE | Matched no-geo MAE |
|---|---:|---:|---:|---:|
| CatBoost, multiscale cells | 28,148 EUR | 37,431 EUR | 37,878 EUR | 43,279 EUR |
| CatBoost, numeric cells | 28,350 EUR | 37,431 EUR | 36,526 EUR | 43,279 EUR |
| CatBoost, numeric cells and comparables | 28,647 EUR | 37,431 EUR | 42,027 EUR | 43,529 EUR |
| Ridge, spatial landmarks | 32,173 EUR | 38,674 EUR | 42,000 EUR | 42,810 EUR |
| Nearest neighbors, spatial distance | 33,288 EUR | 39,695 EUR | 42,160 EUR | 44,678 EUR |

Each table entry chooses the lowest development MAE for that representation in that regime. The counterpart uses the same settings in the same folds. Direct comparisons between regimes also reflect their different retained samples. The best grouped CatBoost configuration used depth 8, 900 trees, learning rate 0.10, L2 of 3 and RMSE on log price. The best spatial configuration used numeric cells, depth 8, 900 trees, learning rate 0.06, L2 of 10 and RMSE on log price. It had 28,957 EUR in grouped CV. Numeric and multiscale CatBoost improved pooled MAE in all six matched comparisons in both regimes. Comparables improved just one of six matched spatial comparisons. The complete scores retain all fold metrics and unfavorable outcomes.

The run completed in 286.91 seconds with a 900-second outer timeout. It used CatBoost 1.2.10 and the existing NumPy and SciPy environment. The process exited 0. A NumPy warning reported the wholly missing construction-year column. An aggregate readback verified matching grids and score counts across regimes.

```powershell
.tmp-p02-catboost-venv/Scripts/python.exe -B scripts/p02_geography_search.py --development runtime/exports/p02-isolated-search-r1/development.csv --output runtime/exports/p02-geography-search-r1
```

- Plan SHA-256 `e4326537050bfa7319ce94f13ca51a96bfd647858b88dbd0d89ccc079347878d`.
- Score report SHA-256 `ade63fc3c704c1bd8ebf3344788b382658302497a4042fc00fc33955050b03fe`.
- CatBoost parameter reference [Parameter tuning](https://catboost.ai/docs/en/concepts/parameter-tuning).

These results select development candidates. A new independent estimate requires untouched data and a candidate frozen before evaluation.
