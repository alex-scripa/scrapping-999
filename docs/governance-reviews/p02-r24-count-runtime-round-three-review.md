# P-02 R24 independent round-three review

**Offline verdict — PASS_WITH_FINDINGS.** EV-001.R24.4 and EV-001.R24.8 are closed for the reviewed snapshot. One nonblocking fixture-evidence wording finding remains.

**External PostgreSQL/Docker fixture — HARD BLOCKED / NOT RUN. Production admission — BLOCK / NOT RUN.** The real candidate-pair total remains unknown. Streaming grouping stays **HOLD**.

## Snapshot and checks

Reviewed dirty `master` on 2026-11-07 at HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`. The R24 files are untracked. An in-memory Python audit exited **0**, matched all 48 live files and archived copies, verified all 45 source pins, and compiled all 14 Python files in the manifest without writing bytecode.

| Artifact | Observed SHA-256 |
|---|---|
| Round-three correction snapshot manifest | `3dca89754ea91f078e88d11536fca8db64921d6458ecd4ecbc97c10062fbf6fc` |
| Source pins | `8d65a3169989e93686e7191b13f5210adc868d2ec6586ae991457479eacb7c42` |
| Runtime dependency map | `7ae96e916a3bc5b1d2d34a2e3d68edffb78387dc841b85981175484bf7c29b7a` |
| Count contract | `e7fe994d0ef7a93d48f40d6a3294e71f79e2154ac0f550fe049da787284d8a77` |

- **PASS, exit 0.** `D:/Miniconda3/python.exe -B -m unittest scripts.tests.test_p02_r8_candidate_pair_counter_r1 scripts.tests.test_p02_r8_pair_count_worker_r1 scripts.tests.test_p02_r8_pair_count_controller_r1 scripts.tests.test_p02_r8_pair_count_runtime_controller_r1 scripts.tests.test_fixture_restore_to_count_r24 -v` ran 51 tests in 13.398 s with zero failures, errors, or skips.
- **PASS, exit 0.** `D:/Miniconda3/python.exe -B scripts/p02_r8_pair_count_runtime_controller_r1.py --preflight-only` returned `READY_FOR_INDEPENDENT_REVIEW`, 45 artifacts, and `runtime_authorized=false`.
- **PASS, exit 0.** `D:/Miniconda3/python.exe -B scripts/update_progress_artifacts.py --check` returned `Governance consistency PASS: 47 requirements`. A separate table parse confirmed all 47 statuses are `Неподтверждено`.

## Findings

- **EV-001.R24.4 — closed offline.** The regression invokes the actual `main()` with a faulting stdout and stubbed commit. A separate subprocess probe closed a real OS stdout pipe before allowing `main()` to proceed. The child exited **0** after the stubbed `COUNT_COMPLETE`, with only the probe marker on stderr. The probe substituted admission, adapter construction, and orchestration in memory. [CLI reporting](/D:/project/scrapping-999/scripts/p02_r8_pair_count_runtime_controller_r1.py:1340) · [Regression](/D:/project/scrapping-999/scripts/tests/test_p02_r8_pair_count_runtime_controller_r1.py:706)
- **EV-001.R24.8 — closed offline.** The controller hashes the `COUNT_RESULT_STAGED` bytes before cleanup. After cleanup, the writer hashes the distinct serialized final receipt before file fsync and atomic final-name creation. The final digest is returned by the writer. The receipt stores the staging digest. The contract, map, validator, orchestration event-order regression, and writer byte check agree. [Contract](/D:/project/scrapping-999/docs/evidence/p02/r8-export/runtime-package/r24-candidate-pair-count/count-contract-r1.json:100) · [Writer](/D:/project/scrapping-999/scripts/p02_r8_pair_count_runtime_controller_r1.py:1215) · [Regression](/D:/project/scrapping-999/scripts/tests/test_p02_r8_pair_count_runtime_controller_r1.py:208)
- **EV-001.R24.9 — nonblocking evidence wording.** The proof plan calls 10 seconds an enforced elapsed-time limit. The SQLite harness checks elapsed time after restore and counting complete. An injected-clock probe exited **0** after confirming that counting completed with three pairs before `SYNTHETIC_FIXTURE_TIME_LIMIT_EXCEEDED` was raised. Describe 10 seconds as a post-run rejection threshold or add an execution deadline. [Proof plan](/D:/project/scrapping-999/docs/evidence/p02/r8-export/runtime-package/r24-candidate-pair-count/disposable-fixture-proof-plan-r24.md:14) · [Elapsed check](/D:/project/scrapping-999/docs/evidence/p02/r8-export/runtime-package/r24-candidate-pair-count/fixture-only-r24/fixture_restore_to_count_r24.py:81)

## Fixture boundary and next step

The pinned fixture CLI returned **2** for `--preflight-only` with `FIXTURE_PACKAGE_READY_VM_BLOCKED`. Its `--synthetic-run` returned **0** in 0.002277 s. It loaded four synthetic apartment-sale rows into in-memory SQLite and called the production blocker-union counter, yielding three unique pairs. The fixture exercises address blocking. All coordinates are null, so coordinate matching and cross-blocker deduplication are outside this vertical check.

The inventory template contains null placeholders. The fixture CLI rejects external execution even if inventory passes its shape check because the external adapter is absent. The smallest actionable offline step is to implement and pin the four-row PostgreSQL/Docker fixture adapter, using only the explicit dedicated SSH endpoint from verified inventory. Independently verify the VM identity, SSH host key, engine, immutable images, and resource inventory, then obtain fresh fixture-only authorization for the exact command and cleanup owner. The first bounded run must verify source locking and read-only mounts, mounted-byte identity, namespace and resource limits, and exact teardown before receipt commit. Production additionally requires protected issuance and a replay ledger that persists across restart.

No Docker, external database, network, real keys, backup body, or real rows were accessed. No repository files or acceptance statuses were edited. Delivered to the Coordinator. No migration reviewer was active for direct delivery.
