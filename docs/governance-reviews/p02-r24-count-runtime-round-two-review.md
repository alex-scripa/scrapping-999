# P-02 R24 independent review of round-two corrections

**Offline verdict: CHANGES_REQUIRED.** The staging and receipt writer corrections pass. The CLI can still report failure after a successful commit, and the contract leaves the digest order ambiguous.

**Runtime verdict: BLOCK.** Keep production admission disabled. Runtime smoke is **NOT RUN**. Streaming grouping stays **HOLD**, and the real pair total remains unknown.

## Snapshot and independent checks

Reviewed dirty `master` at HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`. The R24 package and scripts are untracked. These SHA-256 hashes identify the reviewed bytes.

| Artifact | Observed SHA-256 |
|---|---|
| `count-contract-r1.json` | `aec8120d2f47df8e339650acc5334fa533909f0d6174cd59008fdd6a7de665c9` |
| `runtime-dependency-map-r1.json` | `61a1fc367aa844c4259df0384875501ccdca3b2148aa5eb32e1d894d531b762c` |
| `source-pins-r24.json` | `fcee8bce7e336a7648b6684c6393187042a37b5f1e4e4ab0d6723afcee963d1d` |

- **PASS, exit 0.** `D:/Miniconda3/python.exe -B -m unittest scripts.tests.test_p02_r8_candidate_pair_counter_r1 scripts.tests.test_p02_r8_pair_count_worker_r1 scripts.tests.test_p02_r8_pair_count_controller_r1 scripts.tests.test_p02_r8_pair_count_runtime_controller_r1 -v` ran 47 tests in 16.166 seconds with zero failures, errors, or skips.
- **PASS, exit 0.** `D:/Miniconda3/python.exe -B scripts/p02_r8_pair_count_runtime_controller_r1.py --preflight-only` returned `READY_FOR_INDEPENDENT_REVIEW`, the exact contract and map hashes, 38 source artifacts, and `runtime_authorized=false`.
- **PASS, exit 0.** `D:/Miniconda3/python.exe -B scripts/update_progress_artifacts.py --check` reported `Governance consistency PASS: 47 requirements`. All 47 acceptance rows remain `Неподтверждено`.
- **PASS, exit 0.** An in-memory `D:/Miniconda3/python.exe -B -` audit matched all 38 source pins, all 32/40/39 archived entries, and both prior BLOCK reports. It compiled all four R24 modules in memory. The first audit exited 1 because it omitted the `repo/` prefix used by two archives. The corrected audit verified every entry.

## Findings

| Finding | Disposition |
|---|---|
| **EV-001.R24.3** | **Closed offline.** Empty deterministic-name recovery remains ambiguous for both create roles. The tests verify retention of dependent containers and owned paths. Actual daemon late completion and recovery remain **UNVERIFIED**. |
| **EV-001.R24.4** | **OPEN, reproduced at the CLI boundary.** Staging uses `COUNT_RESULT_STAGED`, and the production writer makes the atomic final-name creation its commit point without a post-commit hash readback. An independent, fully mocked `python -B -` probe returned exit 0 after demonstrating that a `BrokenPipeError` on stdout following a stubbed `COUNT_COMPLETE` makes `main` return **3** with `REFUSED_OR_FAILED` and `COUNT_RUNTIME_FAILED`. Keep post-commit stdout errors outside the run-failure path and add a regression. [CLI success reporting](/D:/project/scrapping-999/scripts/p02_r8_pair_count_runtime_controller_r1.py:1391) |
| **EV-001.R24.5** | **Offline correction verified.** The launcher checks numeric mutation rights on both executables and their parent paths. The restore adapter checks the mounted file hash before restore and rechecks the locked host bytes afterward. The effective Windows ACLs and sharing restrictions, daemon bind identity, and bytes actually consumed by restore remain **UNVERIFIED**. [Launcher ACL check](/D:/project/scrapping-999/scripts/p02_r8_pair_count_runtime_controller_r1.py:400) · [Restore boundary](/D:/project/scrapping-999/scripts/p02_r8_pair_count_runtime_controller_r1.py:571) |
| **EV-001.R24.6** | **Fixture protocol verified. Production remains BLOCKED.** An independent in-memory Ed25519 probe exited 0. It rejected a wrong issuer and signed changes to scope, contract, pin set, review hash, review verdict, token, issue time and expiry before ledger consumption. The fixture ledger received the expected token, expiry and canonical payload digest. Two concurrent attempts produced one success and one replay conflict. The CLI still has a hard fail-closed guard, and the verifier has no production wiring, protected trust anchor or restart-persistent replay ledger. [Verifier](/D:/project/scrapping-999/scripts/p02_r8_pair_count_runtime_controller_r1.py:92) · [CLI guard](/D:/project/scrapping-999/scripts/p02_r8_pair_count_runtime_controller_r1.py:1381) |
| **EV-001.R24.7** | **Closed offline for polling.** The direct block-key regression observes five RSS probes over 512 synthetic rows, at entry and each 128-row boundary. Effective cgroups, Linux RSS, shared memory and full-run fit remain **UNVERIFIED**. [Block-key polling](/D:/project/scrapping-999/scripts/p02_r8_candidate_pair_counter_r1.py:113) |
| **EV-001.R24.8** | **OPEN for wording.** Both historical review links resolve, and the lifecycle now places cleanup before final commit. Clarify “after cleanup compute digest” in the contract, map and validator. The controller hashes the staged aggregate **before** cleanup. The final writer separately hashes the serialized receipt **after** cleanup and before commit. [Contract](/D:/project/scrapping-999/docs/evidence/p02/r8-export/runtime-package/r24-candidate-pair-count/count-contract-r1.json:100) · [Staged hash](/D:/project/scrapping-999/scripts/p02_r8_pair_count_runtime_controller_r1.py:1070) · [Receipt writer](/D:/project/scrapping-999/scripts/p02_r8_pair_count_runtime_controller_r1.py:1215) |

## Smallest actionable fixture sequence

1. Fix the two offline findings and pin the fixture-only harness, synthetic input specification, exact command, immutable images, engine endpoint, resource limits and cleanup owner. The controller discards ambient endpoint settings and selects a fixed named pipe. The plan needs to specify how that pipe reaches a dedicated engine in the disposable VM, or how a separately pinned fixture adapter selects the dedicated endpoint.
2. After separate fixture authorization, check the launcher ACLs and empty engine inventory first. Run one tiny synthetic restore-to-count path with a known aggregate. Verify mount and namespace isolation before restore, deny host mutation while the source handle is held, deny writes through the container bind, compare mounted bytes before restore, check effective resource limits, and verify exact teardown before receipt commit. Exercise lost create responses for both roles and verify retention before any separate exact-ID recovery.
3. Exercise the signer and ledger separately using fixture identities and keys. Check concurrent consume, expiry, outage, persistence across restart and resistance to reset by the workspace identity. Reserve the 74,698-row synthetic resource test for a later bounded run after the small proof succeeds. Its result would establish fit for the tested synthetic workload.

No Docker, database, network, production keys, backup body, real rows, or runtime execution were used. The CLI fault probe substituted the adapter and orchestrator in memory. No repository files or acceptance statuses were edited. Delivered to the Coordinator. No migration reviewer was active for direct delivery.
