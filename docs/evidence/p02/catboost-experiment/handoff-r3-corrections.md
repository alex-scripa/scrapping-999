# CatBoost R3 correction handoff

**Status: READY_FOR_INDEPENDENT_RE-REVIEW of the offline corrections. Real training remains BLOCKED; OS supervisor enforcement is not implemented or tested.** The historical R3 verdict remains `FAIL` and is preserved verbatim. GR-001.7–8 were left unchanged.

## Finding matrix

| Finding ID | Confirmed? | Files | Test result | Evidence | Remaining |
|---|---|---|---|---|---|
| GR-001.5 | Yes. A caller-selected `--grant` path is removed; grant source is a fixed owner-provisioned Windows store, checked for exact protected ACLs. Verdict parsing accepts one exact `VERDICT: APPROVE` line only. Grant pins a single run ID, exact export/receipt/report paths and hashes, launcher, plan/artifacts, and full active Python environment snapshot. Reservation is exclusive and in the fixed consumed directory before any future input read. | `ml/p02/catboost_experiment.py`, `ml/p02/tests/test_catboost_experiment.py` | 25 tests pass, including rehashed lookalike/contradictory verdicts, caller-selected path rejection, changed run/runtime binding, bounded plan read, ACL mutation, and one-use replay. | `verification-r3-corrections.json`; R3 archive manifest `reviews/r3/archive/MANIFEST.sha256` | The protected store is not provisioned on this host; actual ACL verification is unit-tested with synthetic records, not live OS evidence. Current `--train` still exits closed before export/receipt access. |
| GR-001.6 | Yes. The plan reader now uses the bounded chunk reader. Runtime pins cover the active Python executable and all regular files under `sys.prefix`, with file-count, aggregate-byte, mutation, chunk-size, and time bounds. | `ml/p02/catboost_experiment.py`, `ml/p02/tests/test_catboost_experiment.py` | 25 tests pass; tiny synthetic runtime-tree test verifies content changes alter the runtime hash and bounded plan test verifies the chunk-reader path. | `verification-r3-corrections.json` | Native AppContainer/Job Object launcher and OS probes are **not implemented/run**. The offline staging module prepares exact hashes and synthetic probe payloads only. GR-001.6 remains blocking for real training until a runnable supervisor is independently reviewed and its OS canaries pass. |
| GR-001.7 | Confirmed in R2 and preserved. | `ml/p02/experiment_engine.py`, tests | Covered by full 25-test run and fresh synthetic smoke. | `reports/synthetic-smoke-20261105-r3-corrections.json` | Future real-data output is still not established. |
| GR-001.8 | Confirmed in R2 and preserved. | `ml/p02/experiment_engine.py`, tests | Covered by full 25-test run and R7 self-check. | `verification-r3-corrections.json` | Future real-data output is still not established. |

## Exact R3 provenance

- Review R3 is archived verbatim at `reviews/r3/archive/docs/governance-reviews/p02-catboost-experiment-review-r3.md`, SHA-256 `a495a75ca0fcf887277267e0e7379666df61d273683afa996c94cb1bd8b86e62`.
- The pre-correction R3 snapshot has 16 archived files. `reviews/r3/archive/MANIFEST.sha256` SHA-256 is `d388826cce565887cdd33891e316dd8400b0e3c0250c213794e85b00b4a23cd1`.
- The R2 review, archived snapshot, and wheelhouse remain unchanged.

## Fresh checks and synthetic staging

- `.tmp-p02-catboost-venv/Scripts/python.exe -B -m unittest ml.p02.tests.test_catboost_experiment -v` — 25 tests, PASS.
- `D:/Miniconda3/python.exe -B -m py_compile ml/p02/catboost_experiment.py ml/p02/experiment_engine.py ml/p02/catboost_supervisor.py ml/p02/supervisor_probe_child.py ml/p02/tests/test_catboost_experiment.py` — PASS.
- `D:/Miniconda3/python.exe -B -m pip --python .tmp-p02-catboost-venv/Scripts/python.exe check` — `No broken requirements found`.
- Fresh synthetic CatBoost smoke: `SYNTHETIC_SMOKE_PASS`, six strata, report SHA-256 `3a8ab42902ff99299e7c3970be759d1419b26a43506d211a80da46952b75ae43`.
- R7 exporter `--self-check` — `PASS_SYNTHETIC_OFFLINE_ONLY`; no real data or training.
- Offline stage preparation: `STAGED_SYNTHETIC_ONLY_NOT_EXECUTED`, 10 source files hash-verified; empty report channel only. No process, listener, ACL change, network attempt, timeout/memory probe, real export, key, database, Docker, or final holdout was touched.

## Independent review request

Please review the exact changed snapshot and the honest remaining gap. Preserve the response verbatim. Confirm whether the fixed trusted store schema and GR-001.5 corrections are sound. For GR-001.6, review the staged probe payload and plan, and specify or authorize the native Windows launcher implementation needed before any OS probe. Do not enable real `--train` or execute probes based on this handoff; the current implementation intentionally remains fail-closed.
