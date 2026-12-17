# Closed-window exploratory comparison, 17 November 2026

Status: RESULTS_READY_FOR_INDEPENDENT_EVIDENCE_REVIEW. Scope: SC-007, TECH-01/02/05; owner explicitly authorized the exploratory study. This completes the closed-window comparison, not product acceptance or formal P-02 completion.

## Question and inputs

Compare the already frozen CatBoost pair with and without geography on newly observed apartment-sale listings. The observation window is November 9 inclusive through November 16 exclusive, Europe/Bucharest. The read-only capture was made at 2026-11-17T18:17:01.239756+02:00. Features and asking prices came from the latest persisted snapshot inside the window, rather than today's mutable card values. Asking prices are not completed transaction prices.

Input code: `scripts/p02_closed_pilot_projection.sql` and `scripts/p02_closed_pilot_study.py`. The SQL uses a repeatable-read, read-only transaction and ends with ROLLBACK. It reads bounded projections without contacts, photos or descriptions. No database writes, restore, training, service changes or production model replacement occurred.

Both model files remain in `runtime/exports/p02-geography-candidate-r1/`. They were previously trained on the same 8,038 development rows; this run performed inference only. No earlier holdout was reopened. The consumed November 10 exploratory capture was excluded conservatively, together with historical matching signals. Neither selection nor thresholds were changed after seeing predictions.

## Selection

The read-only inventory found 3,349 apartment listings first seen in the pilot window, including other offer types; all had a window observation. The latest window observation identified 1,863 sale candidates. From these:

| Stage | Rows |
| --- | ---: |
| Sale candidates | 1,863 |
| Excluded because already present at the consumed November 10 capture | 671 |
| Excluded by technical/archive reconciliation | 1,133 |
| Remaining before strict identity screening | 59 |
| Withheld because additional matching signals existed | 44 |
| Evaluated, without automatic physical-identity approval | 15 |

The 1,133 exclusions comprise 1,082 prior building/coordinate signals, 25 unavailable/out-of-range coordinates, 16 ambiguous current groups, one inconsistent price, four area/room failures, and five prices without direct EUR. Strict screening uses archived cards, 269,059 archived observations, 41,640 prior live observations and current candidate comparisons. Geographic/area coverage is incomplete: 56,893/62,207 archived cards, 222,469/269,059 archived observations and 38,186/41,640 live prior observations were usable for their matching index.

Rejecting even conflicting pairs is deliberately conservative. Different flats in one building can be excluded. Consequently these 15 rows are a spatially selective sample, not a representative sample of Moldova. Absence of a matching signal does not establish physical independence or absence of reposts. All 15 identity statuses remain unverified; formal review-gated exporters/evaluators were not bypassed or relabelled as approved.

The independent input review found no material blocker to this expressly authorized exploratory comparison. Its EV-001.INPUT.1 remains UNVERIFIED: the raw SQL stream and per-row raw matching evidence were not retained. Its source fingerprint cannot independently reconstruct the original query output or exact timestamps from the date-only sanitized CSV. See [verbatim input review](../../governance-reviews/p02-closed-pilot-input-review-20261117.md).

## Results

| Metric, 15 rows | Without geography | With geography |
| --- | ---: | ---: |
| MAE, EUR | 53,261 | 18,450 |
| Median absolute percentage error | 37.18% | 28.38% |
| WAPE | 45.11% | 15.63% |
| Signed mean error, EUR | -11,097 | -909 |
| Predictions within ±5% | 0/15 | 4/15 |

MAE improved by 34,811 EUR (65.36%) on this sample. The descriptive 2,000-resample paired interval is [10,547; 74,298] EUR. Bootstrap groups are pseudonymous rows with unverified physical identity; this interval is not evidence of market-wide generalization or certified independence.

Sensitivity checks recomputed metrics from saved predictions. Geography had smaller absolute error on 13 rows and larger error on two. Leaving out any one row retained a positive mean improvement, from 18,265 to 38,414 EUR. Thus one extreme observation alone does not explain the sign of this result.

For the 12 rows below 180,000 EUR, MAE was 29,719 EUR without geography versus 14,611 EUR with geography; median percentage error was 48.96% versus 31.79%. For the three rows at or above 180,000 EUR, MAE was 147,430 versus 33,805 EUR. Three expensive properties cannot establish reliability for that segment. The earlier four-property interim result was different and remains preserved, without pooling or rewriting it.

Geography helped on this particular screened sample. The 28.38% median percentage error and 4/15 coverage of ±5% do not justify portraying ±5% as a reliable prediction interval. No calibrated confidence estimate, transaction-price validation or production quality claim follows from this study.

## Artifacts and verification

Output directory: `runtime/exports/p02-closed-pilot-20261117/`. Files: `screened.csv`, `selection.json`, `reconciliation.json`, `evaluation_started.json`, `predictions.csv`, `results.json`, `sensitivity.json`. Selection was locked and independently inspected before evaluation. The exclusive evaluation marker was checked to refuse creation on replay. The runner compiled and existing matching logic was exercised with compatible, conflicting and distant synthetic pairs.

Evaluation command (exit 0, executed once):

```powershell
.tmp-p02-catboost-venv/Scripts/python.exe -B scripts/p02_closed_pilot_study.py evaluate --output runtime/exports/p02-closed-pilot-20261117 --models runtime/exports/p02-geography-candidate-r1
```

| Artifact | SHA-256 |
| --- | --- |
| screened.csv | 78eebf0c4183c40f9d3e490caece84d41c0bed93ddf3b8f8181b75e250c90c82 |
| selection.json | 17e3a2b5aada36e4769d9edbe98dbb4c706cff757074a3ec8d4dfe2e0b006445 |
| reconciliation.json | 8b762e7bf6ccecb71d4349a5139bcd4cbebfaa619ed8b7b750977a7f33aab7b0 |
| predictions.csv | a61c81c8ec6f47b22df5f54ef4034c05cfb8e1ea3c571daf2b08b2993583aada |
| results.json | b482ad28245dbb165c4201c03f69c2855b36e95c4ecf6e4982963ed9ca593940 |
| runner | aa820836c3a5743d99053c51d4aa97efe3114ea4c2b9e8a3ddd42f07dc649c9c |
| frozen model manifest | b6dc6fe37b0db67263174213cdd9077d94b68b5e7db6a9de090bc02aa475fe1b |
| with geography model | ac1b57b7eb50498638216ec760493676903c7c319fc6687951f74d495a2b164b |
| without geography model | e65258f3ff14bd6d4395239e4500e608288bbb1a86238183d1f4da63f1587807 |

This sample is now consumed for model selection. Further tuning must stay on development folds and use a separately reserved future evaluation sample. Product acceptance remains unchanged. Current evidence supports retaining geography as a research candidate while improving and validating error/confidence calibration; it does not support deploying a guaranteed ±5% estimate.
