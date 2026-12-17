# P-02 CatBoost correction handoff — R2 findings

Status: `READY_FOR_RE-REVIEW`; the real-data launcher remains fail-closed. This handoff addresses GR-001.5–8 only. The historical R2 reviewer verdict remains `FAIL`, preserved verbatim with the exact reviewed snapshot in `reviews/r2/archive/`. No real export was opened or trained.

## Correction matrix

| Finding | Correction | Current status |
|---|---|---|
| GR-001.5 | Positive text verdict plus machine-readable decision attestation must match the exact CLI, engine, R7 validator, plan, dependency lock, wheel manifest and environment. Grant pins plan, export, receipt, key fingerprint, limits, review and attestation. Grant ID is reserved with exclusive creation. `--validate-only` was removed from CLI. | Gate primitives and synthetic rejection/replay tests pass. Use from `--train` is held behind the OS supervisor review gate. |
| GR-001.6 | JSON input is read in bounded chunks before parse; timer begins before plan read and passes through export read, normalization, fit, predict and bootstrap. Predict has explicit `thread_count=2`; bootstrap checks RAM. Runtime reports no longer claim zero scratch usage. | In-process safeguards are tested. They are not whole-process resource or network/path isolation. Real `--train` returns `SUPERVISOR_ISOLATION_REVIEW_REQUIRED` before grant consumption or export read. Exact AppContainer/Job Object probe proposal is in `supervisor-review-plan.md` and `.json`; it has not run and must be independently reviewed first. |
| GR-001.7 | Full-cohort noGeo candidate and train-median baseline metrics are reported separately for geo-present and missing-geo evaluation rows, including row/group counts and low-support status. Report includes aggregate `UNKNOWN_LEGACY`, candidate-group evidence counts and excluded sensitivity row/group counts. | Synthetic errors differ by subgroup; one-group missing subgroup correctly reports `UNSTABLE`; no identifiers are emitted. |
| GR-001.8 | Global group integrity now matches R7 exporter contract: group split/spatial assignments must agree across strata, while fits remain separate by segment. | Valid closed-schema synthetic export with one group across two strata reaches experiment calculations; split mismatch is rejected by exporter and engine. |

## Frozen historical evidence

- Preserved R2 `FAIL` review: `docs/governance-reviews/p02-catboost-experiment-review-r2.md` (SHA-256 `90a826f2b056527849f42da0a569eee2666b3583e5269e1b8731d96f37e53df9`).
- Preserved exact pre-correction package and all 18 wheels: `reviews/r2/archive/MANIFEST.sha256` (30 files, SHA-256 `26c4c4f6202d6c8604d8e95fb8753edc19308416a7da8130d0c5f92aa1e8e217`).
- R1 historical `FAIL` and its 9-file archive remain unchanged.

## Fresh checks

- `.tmp-p02-catboost-venv/Scripts/python.exe -B -m unittest ml.p02.tests.test_catboost_experiment` — exit 0, 18 tests OK.
- `.tmp-p02-catboost-venv/Scripts/python.exe -B -m ml.p02.catboost_experiment --synthetic-smoke --output docs/evidence/p02/catboost-experiment/reports/synthetic-smoke-20261105-r6.json` — exit 0; `SYNTHETIC_SMOKE_PASS`, six strata, report 68,325 bytes, SHA-256 `0ec7f375703d23a17965fd2c13bbfbd5226ca155617678eb270a14a260667e44`. Geo-present subgroup: 4 rows / 2 groups / `COMPUTED`; geo-missing subgroup: 2 rows / 1 group / `UNSTABLE`.
- `.tmp-p02-catboost-venv/Scripts/python.exe -B -m pip check` — `No broken requirements found`.
- `D:/Miniconda3/python.exe -B -m py_compile ml/p02/catboost_experiment.py ml/p02/experiment_engine.py ml/p02/tests/test_catboost_experiment.py` — exit 0.
- `D:/Miniconda3/python.exe -B scripts/p02_r8_research_export_r5.py --self-check` — exit 0, synthetic offline only.

Machine evidence, exact current hashes, and limits are in `verification-r2-corrections.json`. `SYNTHETIC_SMOKE_PASS` is a synthetic result only. Numeric quality/admission gates remain OPEN; no acceptance or production conclusion is made.

## Required next gate

A fresh independent reviewer should review the exact CatBoost correction snapshot and the supervisor proposal. Preserve the response verbatim. Do not run the proposed supervisor probe until its exact AppContainer/Job Object implementation and command receive explicit independent approval. No real export, receipt, key, database, final holdout, network, or Docker access was performed.
