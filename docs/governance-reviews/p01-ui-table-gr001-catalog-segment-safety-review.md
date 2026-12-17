# P-01 UI tables GR-001 — independent fixture safety review

**Verdict: APPROVE — `runtime_authorized: true` for one matching run only, after a new Coordinator grant binds the exact contract SHA below.**

## Scope and revision

- Reviewed handoff: `docs/governance-reviews/p01-ui-table-gr001-catalog-segment-rereview-handoff.md`.
- Repository `HEAD`: `623f3d494d864e529a3f032c93646ecfe3ef37e5` (`master`). The worktree has many modified and untracked files; the smoke contract pins the reviewed inputs independently of `HEAD`.
- Reviewed contract: `scripts/smoke/fixture-contract.json`, SHA-256 `86bf39cc2f0194568d2ab44e9ab1b2013dbc1141c8408aee0ff421cff96e1298`.
- Pinned inputs: 205; sorted pinned-input tree SHA-256 `eb61dd39c14cea1033a30ca630c4909433b67e077ac38ba3f66fa5cbfddf6be2`.
- I did not compile Java, start a container, access PostgreSQL, or run application/runtime smoke.

## Independent checks and outcomes

| Check | Command / method | Result |
|---|---|---|
| Offline contract preflight | `D:/Miniconda3/python.exe -B scripts/smoke_preflight.py --spec scripts/smoke/fixture-contract.json` | **PASS, exit 0**; `READY_FOR_SAFETY_REVIEW`, `errors=[]`, `unavailable=[]`, `runtime_executed=false`, `file_count=205`. |
| Guard suite, first invocation | `D:/Miniconda3/python.exe -B -m unittest -v scripts.tests.test_smoke_preflight` with default temp path | **ERROR, exit 1** because the sandbox denied writes under its default Windows temp path (`PermissionError` in test setup); no Docker/runtime was called. |
| Guard suite, retry | Same command with `TEMP` and `TMP` set to `D:\project\scrapping-999\scripts` | **PASS, exit 0**; 13 tests, 0 failures/errors/skips. Output: `UNAVAILABLE: exact fresh safety review and Coordinator execution grant required` is the test’s fail-closed assertion, not a suite failure. |
| Contract digest and pins | Local read-only SHA-256 verification against the rereview manifest | **PASS**; contract SHA and tree SHA match; all 205 paths exist; zero bad file hashes. Compared with the prior `contract-input-manifest-runtime-failure-rereview.json`, exactly one pinned input changed: `backend/src/test/java/com/project/scrapping999/smoke/FixtureTablePaginationSmokeTest.java` (`248f837e…` → `eba66393…`). |
| Preserved failure artifacts | Recomputed every file SHA listed by each run’s `output-manifest.json` | **PASS for artifact integrity**; both run directories have all 16 listed files, zero missing or mismatched hashes. Both `result.json` records say `exit=1`, `runtime_executed=true`, and `teardown_errors=[]`. These are failed runs, never passes. |

The default-temp guard attempt is retained here as an environmental **ERROR**; the retry in the writable workspace temp directory passed. I did not alter source or prior run evidence. The output manifests demonstrate current artifact consistency, while they cannot independently prove that files were never changed and restored before this review; historical immutability is therefore **UNVERIFIED** beyond the self-consistent manifests and the Coordinator’s reported empty owned-label postcheck. No prior-run content is used as acceptance evidence.

## Correction and endpoint scope

The new pin delta is limited to the pagination smoke source. Its current `seedObservations()` inserts the `catalog_segment` column with synthetic literal `FIXTURE`, and `Timestamp.from(Instant)` remains in use. This matches the explicit `FIXTURE` value in `DiscoveryCleanupIsolationSmokeTest`. The second preserved JUnit report identifies the prior failure as the NOT NULL `scraping_run.catalog_segment` violation. The first report identifies the earlier `Instant` JDBC binding error; the current source converts those values to `Timestamp`.

`FixtureTablePaginationSmokeTest.serverSortIsAppliedBeforePageLimitsForAllTableEndpoints` exercises these four paginated API paths: listings, map cell, discovery observations, and admin listing reviews. It includes default ordering, sort/page assertions, null placement, stable ties, out-of-range pages, and invalid-sort rejection. The contract continues to select exactly the three suites `FixtureIngestionSmokeTest`, `DiscoveryCleanupIsolationSmokeTest`, and `FixtureTablePaginationSmokeTest`; test/compile timeout configuration is unchanged.

## Isolation and run bounds

Source and preflight contract checks establish the reviewed safety properties:

- Runner is pinned to a Linux amd64 image digest and its cache/filesystem identity evidence; Docker endpoint is the local Docker Desktop Linux named pipe. Images use `--pull never`.
- Runner starts with `--network none`; the database joins only the runner’s network namespace. Harness checks require runner network mode `none`, verify only loopback/no default route, and re-inspect both containers immediately before Java execution.
- PostgreSQL uses the pinned image, UID `70:70`, tmpfs-only data/socket mounts, and `listen_addresses=127.0.0.1`. Harness rejects binds, devices, extra hosts, published ports, foreign mounts/namespaces, privilege, added capabilities, and unbounded resources. The smoke creates uniquely tokenized disposable databases and requires an exact per-fixture schema identity.
- Host child-process environment is allowlisted; application execution is offline Maven (`-o`) and the runtime contract does not use a working database, live catalog, external network, deployment, or training.
- Limits remain overall/readiness/context/test/teardown = `300/120/120/30/30` seconds. Runner and PostgreSQL resource ceilings remain bounded. Teardown inspects exact owned IDs and label before removal; result recording treats teardown errors as failure.

The two preserved runs report empty teardown errors. The handoff also records an empty owned-label postcheck by the Coordinator. I did not independently query Docker because this review authorizes only a future exact run and must not touch runtime state.

## Authorization boundary

This approval authorizes **one** execution of `scripts/run_fixture_smoke.py --spec scripts/smoke/fixture-contract.json --execute` only when a new Coordinator grant explicitly binds SHA-256 `86bf39cc2f0194568d2ab44e9ab1b2013dbc1141c8408aee0ff421cff96e1298` and identifies this independent reviewer. Any contract/input change requires a new review. This approval is not a runtime result, test PASS, requirement acceptance, or milestone acceptance; the newly authorized run must be reported from its actual result and reviewed independently.
