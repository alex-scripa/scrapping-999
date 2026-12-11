# CatBoost R4 correction handoff

State: `OFFLINE_CORRECTIONS_READY_FOR_REVIEW`; GR-001.5 and GR-001.6 remain BLOCKING. The historical R3 and R4 verdicts are unchanged. Real training, OS probes, and acceptance were not run or approved.

## Frozen input

The checked R3 correction snapshot, R3 review, exact R4 review, R3 handoff, and R3 verification are preserved under `reviews/r4/archive/`. Its 15-entry manifest SHA-256 is recorded in `verification-r4-corrections.json`. Exact R4 review SHA-256: `59a939b672e7e9e537122eaa6a82bb7f634001c2f44da5a98a3a818060edcb0a`.

## Offline corrections

- `_reserve_one_use_grant` now compares the fully parsed grant reread immediately before exclusive reservation with the previously verified grant, as well as checking the original byte hash and `grant_id == run_id`. A regression replays the original byte hash with a changed parsed ID and verifies that no reservation file is created.
- `_runtime_snapshot` now includes all regular files under both active `sys.prefix` and `sys.base_prefix`; traversal checks the shared deadline for every directory entry, rejects reparse points, and retains file-count, aggregate-byte, mutation, and time limits.
- Synthetic staging uses bounded chunked hashing and copy with a common 2 GiB byte limit and 300-second wall limit. The manifest records measured source bytes and elapsed staging time.
- The real `--train` path remains fail-closed before grant reservation and before export or receipt access.

## Verification

- `.tmp-p02-catboost-venv/Scripts/python.exe -B -m unittest ml.p02.tests.test_catboost_experiment -v` — 26 tests passed, including the changed grant-ID replay regression, base-runtime content mutation, and offline synthetic staging.
- `D:/Miniconda3/python.exe -B -m py_compile ml/p02/catboost_experiment.py ml/p02/catboost_supervisor.py ml/p02/tests/test_catboost_experiment.py` — passed.
- Tests include a synthetic CatBoost fit; no OS isolation APIs, ACL changes, listeners, network attempts, real export, key, database, Docker, or final holdout were accessed.

## Remaining blocking requirements

- GR-001.5: the trusted-store reader still uses PowerShell ACL output and path-based file access; it does not use native handles and effective-access checks, a separate trusted broker identity, or broker-owned reservation markers.
- GR-001.6: `catboost_supervisor.py` still only stages offline files. It does not launch an AppContainer process in a Job Object, verify token/job/affinity/limits, enforce OS-level read/write and network denial, or provide watchdog/memory/cleanup probe evidence. No technical infeasibility finding is claimed. The R4 request for an executable synthetic Windows launcher is therefore not complete.
- No OS probe is authorized by this handoff. `--train` remains closed.

The packet is provided for Coordinator direction on the remaining native launcher and trusted-broker work. This writer handoff does not self-accept any requirement and does not request a PASS verdict.
