# P-02: enriched model and uncertainty study

Started 17 November; separate-window capture and final checks on 18 November 2026, Europe/Bucharest. Status: READY_FOR_INDEPENDENT_EVIDENCE_REVIEW. This is an exploratory research stage, not P-02/product acceptance or permission to publish a new model.

## Outcome

Additional structural and geographical features improved the within-run development comparison. The separately screened nine-row source window did **not** establish a reliable improvement. Retain both the old models and the new candidate for comparison; do not promote the new candidate on these results.

All 44 pre-existing export artifacts, including old models and consumed test files, were hashed before work and verified unchanged afterwards. [Original artifact inventory](improvement-20261117-old-artifacts.json). No DB writes, restore, service start, new scraping, production-code changes, model replacement, commit or push were performed in this stage.

## Scope, source and separation

[Plan fixed before fitting](improvement-20261117-plan.md): SC-007/009, OWN-005/010/011/018, TECH-01/02/05; owner expressly authorized execution and required preserving old models. Output root: `runtime/exports/p02-improvement-20261117/`. All new scripts have `p02_improvement_` names. Historical test CSVs were hashed for integrity, not reopened for predictions or selection.

Allowlisted enrichment replayed the pinned November 4 backup offline via `pg_restore --data-only --table ... --file=-`; no SQL restoration occurred. It recovered all 8,038 development rows, exactly matching their previous targets, base features, order and group labels. Backup scanning necessarily encounters other source rows to reproduce deterministic source selection; only the existing development membership was exported and used for model development. No addresses, source/object IDs, photos, contacts or descriptions were exported. Precise source-reported coordinates and normalized locality/feature categories were retained. Source precision labels are not independent verification of coordinate accuracy.

Deterministic splitting uses **60/20/20 percent of groups**, not rows:

| Partition | Rows | Conservative groups | Largest group |
| --- | ---: | ---: | ---: |
| Fit/search | 3,294 | 1,225 | 120 |
| Calibration only | 3,738 | 408 | 2,200 |
| Within-run assessment only | 1,006 | 409 | 76 |

No group crosses these three partitions. These rows belonged to the historically used development set; the new within-run assessment is **not a previously untouched external holdout**. Counts are skewed because of the large group. We did not reshuffle after viewing metrics. Physical object identity remains unreviewed; group separation does not prove zero physical overlap.

Candidate selection used fit-only three-fold grouped CV and three-fold spatial-block CV. Spatial validation removes rows where conservative groups cross assigned blocks; excluded counts and fold sizes are retained in `cv-results.json`. The selection criterion, fixed before fitting, was equal-weight mean of pooled grouped/spatial MAE, ties by grid order. This compared ten candidates through 60 fold fits, followed by four final model fits (two control refits, selected point model and quantile model). Search elapsed 371 seconds, two CPU threads per fit.

The old saved models had been trained on all 8,038 development rows. Their in-sample assessment scores would be misleading, so the within-run comparison uses **new separate refits of their configurations** on the same 3,294 fit rows as the candidate. Actual historical saved models are compared only in the separate source window.

## Data and duplicate findings

`data-profile.json` records every field's missingness and cardinality. Construction year, bedrooms, loggia count, heating and several other fields have no usable values. Bathroom count is present in 6,351/8,038 rows; balcony count in 4,689; building type in 2,409; layout in 5,764; normalized condition in 6,869; renovation level in 3,406. Fourteen rows report floor above total floors. No rows were removed based on prediction errors.

The largest legacy connected group contains 2,200 listings, 507 distinct reported coordinates and six normalized city labels, spanning latitude 46.943740–47.126144 and longitude 28.742931–28.921309. City labels can be aliases; this is a grouping quality warning, not proof of six different cities or of listing identity. `group-quality.json` preserves the top groups. Automatic group relaxation would risk leakage, so grouping remained unchanged.

The new research triage separates compatible unit features, conflicting unit features and insufficient information. It materialized **14,764 nearby candidate pairs**, all manual decisions PENDING:

- 3,089 compatible pairs: possible duplicates, not automatic merges;
- 11,643 pairs with conflicting floor/room/building-floor values: possible separate units or source errors, not automatic identity approval;
- 32 pairs with insufficient unit evidence.

`duplicate-manual-queue.csv` contains every pair with pseudonymous row keys, category, approximate distance, area difference and conflicting fields. This is an offline review queue, not an integration into the admin UI and not completed human review. Every pair lies within approximately 150 m and within max(1 m², 2% of left area). No DB identity decisions were written.

## Fixed candidate search

| Candidate | Grouped MAE, EUR | Spatial MAE, EUR | Selection score, EUR |
| --- | ---: | ---: | ---: |
| Old structural configuration | 38,807 | 44,749 | 41,778 |
| Old coarse-geography configuration | 29,405 | 36,994 | 33,199 |
| Enriched structural, depth 8 | 32,063 | 36,357 | 34,210 |
| Enriched geography, depth 8 | 22,884 | 32,638 | 27,761 |
| Multiscale categories, depth 8 | 23,126 | 38,408 | 30,767 |
| Neighbor-price features, depth 8 | 23,412 | 41,124 | 32,268 |
| **Enriched geography, depth 6** | **23,071** | **31,876** | **27,474** |
| Neighbor-price features, depth 6 | 23,388 | 39,921 | 31,654 |
| Enriched geography, EUR MAE objective | 24,449 | 33,487 | 28,968 |
| Neighbor-price features, EUR MAE objective | 24,772 | 37,873 | 31,323 |

Winner: CatBoost depth 6, 1,000 iterations, learning rate 0.05, L2 10, log-price RMSE, seed 20261117. This is the best of this fixed grid, not every possible model. The selected recipe uses area/room/floor features, available structural fields, source coordinates, region/city/district and structural categories. Neighbor-price features did not improve this selection criterion and were not retained in the chosen model.

Neighbor-price experiments used only fold-training references, excluding the query's entire group. Training features additionally excluded a deterministic inner group bucket. Validation/calibration/assessment target prices never entered these neighbor features. As-of historical availability was not established: these are backup-snapshot association experiments, not a validated time-causal production neighbor feature.

## Within-run assessment: 1,006 rows

Model files, reference data and calibration were serialized and hash-locked before opening assessment predictions. Assessment used serialized files. Later readback reproduced all three point-model outputs exactly and reproduced both calibration corrections exactly.

| Metric | Old structural refit | Old geography refit | New candidate |
| --- | ---: | ---: | ---: |
| MAE, EUR | 37,782 | 25,988 | **21,429** |
| Median APE | 24.18% | 16.53% | **10.72%** |
| WAPE | 29.01% | 19.95% | **16.45%** |
| Within ±5% | 11.93% | 17.40% | **23.96%** |

Candidate MAE is 4,559 EUR lower than the matched geography refit, about 17.54%. A descriptive 2,000-draw conservative-group bootstrap gives [2,568; 6,941] EUR. Development reuse, unreviewed identity and the historical selection process limit interpretation; this is not market-wide proof.

For 838 rows below EUR 180,000, candidate MAE is 13,918 EUR versus 18,179 EUR for the geography refit. For 168 expensive rows, it is 58,893 versus 64,935 EUR. Expensive-property bias remains negative (candidate mean error −30,422 EUR). `error-analysis.json` includes post-assessment error summaries by area, city, missing condition/floor and the worst 25 pseudonymous errors. No subsequent tuning used these diagnostics.

Model importance places area first, followed by locality/coordinates, renovation, housing stock, district and condition. This describes this model's behavior, not causal price effects or proof that each field independently helps. For a future short form, area, rooms and location remain essential; condition/renovation and housing stock merit optional clarification. Missing construction year cannot justify asking users for it based on this experiment. No UI or approved input contract was changed.

## Confidence and intervals

A second CatBoost model predicts log-price quantiles 0.1 and 0.9. The separate calibration partition calibrates a target **90%** interval using nonnegative quantile nonconformity, **maximum residual per group**, and finite rank ceil((408+1)×0.9)=369. Correction is 34,799.66 EUR. A predeclared relative-residual reference uses correction 0.4420466. Quantile calibration is not selected or narrowed using assessment results.

On within-run assessment, quantile-conformal intervals cover **94.93% of rows** and **91.20% of complete groups**, but median interval width is **103,364 EUR**, approximately **98.81% of actual price**. The relative reference covers 95.43% of rows and 91.69% of groups, median width 97,942 EUR. These wide intervals are a useful negative finding, not a precise valuation product.

Support labels low/medium/high refer only to fewer than 3, 3–9 or at least 10 distinct compatible training groups within 5 km; the count is capped at 25. They are **not a probability that the predicted price is correct**. An eventual information tooltip should explain the number/location of supporting examples and interval limitations rather than promise “90% confidence” for an individual object. No UI label was published.

Methods: [CatBoost quantile objectives](https://catboost.ai/docs/en/concepts/loss-functions-regression), [conformalized quantile regression](https://arxiv.org/abs/1905.03222), [split-conformal finite-sample calibration and assumptions](https://arxiv.org/abs/2107.07511). Applying a maximum per conservative group is this study's adaptation. Exchangeability under geographical/time shift has not been established, so coverage guarantees are not asserted.

## Separate source window: nine screened listings

The candidate package manifest was locked at SHA-256 `c38d2e1ac0cee70774c9b82315336797204638824798ba16cb45f060e4f69fc1` **before** the read-only source extraction. Capture: **2026-11-18T00:04:23.662494+02:00**, source window from November 16 inclusive to capture. These are later source observations than the previous November 9–15 pilot, not a claim that listings first appeared after model freezing.

Query uses repeatable-read READ ONLY, 40-second statement timeout, bounded streams, explicit completion footer and ROLLBACK. The process checks SQL exit and the footer before saving selection or inference. It read 677 candidate snapshots and 71,526 earlier live observations, plus pinned archived-card/history matching. It excluded 628 prior-building/coordinate signals, 19 invalid core-feature rows, four invalid/non-direct EUR prices, two current identity ambiguities and 15 additional nearby signals. **Nine** remained. Exact retained timestamps and anonymized matching evidence were saved. No raw source stream was retained; its fingerprint cannot independently replay extraction, and physical independence remains unverified. Source-reported prices are asking prices, not completed-sale prices.

| Model | MAE, EUR | Median APE | Within ±5% |
| --- | ---: | ---: | ---: |
| Historical saved model without geography | 32,845 | 41.85% | 1/9 |
| Historical saved model with geography | 21,324 | 13.60% | 2/9 |
| Old structural configuration, new fit-only refit | 28,535 | 32.95% | 2/9 |
| Old geography configuration, new fit-only refit | **19,154** | **5.31%** | **4/9** |
| New enriched candidate | 21,001 | 11.96% | 1/9 |

The historical saved models used 8,038 training rows, while the new refits/candidate used 3,294, so historical versus new is an artifact comparison with unequal training support. The matched fit-only geography control beats the new candidate on this tiny window. Relative to the historical geography artifact, candidate MAE improves only 323 EUR; the descriptive nine-row bootstrap interval is [−11,158; 13,231] EUR and candidate errors improve on four rows but worsen on five. Relative to the matched geography refit it worsens by 1,847 EUR. Neither comparison establishes a reliable external win.

The nominal-90% quantile interval covers **7/9**, or 77.78%, with median width 75,820 EUR. This sample cannot validate 90% future coverage. The nine rows are now consumed: do not retune on them or reuse them as untouched evaluation data. All five point-model outputs were independently replayed locally from serialized artifacts with exact equality before review.

## Checks, commands and execution limits

All commands use `.tmp-p02-catboost-venv/Scripts/python.exe -B` unless stated otherwise. Relevant scripts and outputs:

1. `scripts/p02_improvement_data.py --backup runtime/backups/scrapping999-p02-20261104T100405Z-fb37d0e4.dump --pg-restore "C:/Program Files/PostgreSQL/17/bin/pg_restore.exe" --development runtime/exports/p02-isolated-search-r1/development.csv --output runtime/exports/p02-improvement-20261117` — exit 0, exact 8,038-row replay.
2. `-m unittest discover -s scripts/tests -p test_p02_improvement_study.py -v` — final **18 tests, exit 0**, including group isolation, query/own-group/bucket target exclusion, group-max calibration/rank, missing support, duplicate uncertainty, feature contract, tampering/replay and partial-SQL refusal. Logs retain earlier 16/17-test stages too.
3. `scripts/p02_improvement_study.py` — exit 0, bounded search/calibration/assessment; full `training-log.txt` retained. Do not rerun against the existing output directory.
4. `scripts/p02_improvement_pair_queue.py` — exit 0, 14,764 PENDING pairs, no group or DB changes.
5. `scripts/p02_improvement_verify.py --output runtime/exports/p02-improvement-20261117/verification-final.json` — exit 0, all 44 historical pins unchanged, CV selection reproduced, saved-model assessment and calibration exactly reproduced. Earlier `verification.json` is historical and predates external transport hardening; current verification uses `verification-final.json`.
6. `scripts/p02_improvement_external.py capture --backup ... --pg-restore ... --manifest-sha c38d2e1ac0cee70774c9b82315336797204638824798ba16cb45f060e4f69fc1` — exit 0, approved read-only capture using a single Python-managed Docker process. Query text is retained as `external-projection.sql`.
7. `scripts/p02_improvement_external.py evaluate` — exit 0, one locked separate-window comparison. Subsequent verification only reloaded saved models and metrics; no fitting/reselection.

Failed attempts are not hidden: default-sandbox Docker access was denied and the downstream consumer encountered empty input (exit 1), leaving an empty directory/log archived as `external-attempt-sandbox-denied*`. An approved PowerShell multi-process pipeline then failed with “pipe being closed”; the shell reported exit 0 but produced no selection and is classified **ERROR**, not successful extraction. It was replaced by a single Python-managed native process with checked exit code, timeout and complete-stream footer. No inference or model changes occurred during either failed attempt. No auto-approval rejection was bypassed.

The stage finishes with preserved research evidence and independent review, regardless of whether a model wins. Best supported current conclusion: useful within-development improvement, **inconclusive separate-window benefit**, broad intervals, and a concrete grouping/data-quality problem requiring review. Existing models stay intact and no publication action is taken.
