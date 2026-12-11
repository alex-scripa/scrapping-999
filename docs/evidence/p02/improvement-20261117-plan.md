# P-02 improvement study — authorized execution plan

Owner instruction, 2026-11-17: execute the proposed data/features, duplicate-triage, model-improvement, confidence and separate-evaluation work end to end; preserve all old models for comparison.

Decision: IN_SCOPE, exploratory extension of SC-007/009, OWN-005/010/011/018, TECH-01/02/05. No acceptance status, DB mutation, production model replacement, scraping, deployment or service start is included.

## Frozen boundaries before fitting

- All previous runtime export artifacts, model files and consumed test CSVs are read-only inputs. Record hashes before and after. Outputs live only under a new `runtime/exports/p02-improvement-20261117/` directory and new scripts/docs.
- Enrich only the pinned 8,038-row development partition, SHA-256 `3cc99112cb97ba78aa74bd5b1ecdb6eafeb51f77801956f32b02dc65da16b6be`. Replay deterministic extraction from the November 4 pinned backup to recover exact row correspondence. Scanning the backup for joins necessarily encounters other source rows; do not export, predict on or score historical test partitions. Assert all existing development values and group assignments match exactly before fitting.
- Retain conservative existing connected-building groups for every split. New pair triage distinguishes feature conflicts, possible same object and insufficient information; it does not assert identity or relax evaluation admission. No raw contacts, descriptions, photos, exact address or source IDs are exported.
- Split development groups deterministically into fit 60%, calibration 20%, assessment 20% with seed 20261117. This is new within-run separation, not an unseen external test: this development partition was used in earlier research. No group may occur in two partitions. Temporal generalization and true identity remain unproven.
- Candidate selection uses only fit partition CV: three grouped folds and three spatial-block folds. Fixed finite grid includes fair refits of old structural/coarse-geography configurations, enriched structural features, exact coordinates/locality, multiscale geography and train-only comparable-price features. Select lowest equal-weight mean of grouped and spatial pooled MAE; tie by grid order. Old saved models trained on all development rows must not be compared by their in-sample scores.
- Any target-derived neighbor feature uses only fold-training groups; train rows exclude their own group and a deterministic inner bucket. No calibration, assessment, test or later observation target may enter training features. Backup neighbor features represent contemporaneous asking-price association, not a proven historical as-of deployment feature.
- Fixed CPU budget: two threads per fit; no GPU, no indefinite search. Candidate settings are recorded by executable plan before fits. No error-based row filtering.
- Fit selected point model and quantile model on fit partition only. Calibrate 90% intervals only on calibration groups, using group-max nonconformity and finite-sample rank. Compare conformalized quantile intervals and a relative-residual reference without selecting between them on assessment. Assess once after model/calibration hashes are locked; retain per-row predictions and diagnostics.
- Density confidence labels describe data support, not a calibrated probability. Report coverage, width and ±5% hit rate separately. No promise of 5% accuracy.
- Freeze a new candidate package with preprocessing/features/reference data and exact saved-model readback. Then inspect a separate post-November-16 source window if persisted observations exist. Exclude all older IDs/building/nearby signals and consumed pilot data before inference. Lock final package before seeing external prices. Any insufficient sample produces an explicit coverage result, never replacement by consumed tests.

## Deliverables and exit checks

New allowlisted enrichment, aggregate data-quality/duplicate-triage report, split manifest, bounded candidate CV results and OOF predictions, new models/reference/calibration package, locked within-run assessment, separate-window result or explicit insufficient-data finding, reproducible commands, source/artifact hashes and independently preserved evidence review.

Meaningful synthetic tests must cover group disjointness, neighbor target isolation, finite-sample calibration, duplicate triage, saved-input tampering/replay refusal and preprocessing. Run project governance validator at finalization; do not mark P-02 or product COMPLETE. Fresh evidence_verifier independently checks exact outputs and limitations after writers stop. The authorized research stage ends with reviewed evidence, including negative/inconclusive findings, rather than an invented numerical target.
