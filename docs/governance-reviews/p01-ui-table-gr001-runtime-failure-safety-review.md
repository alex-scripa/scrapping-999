# GR-001 pagination fixture — runtime-failure correction safety review

**Verdict: APPROVE — runtime authorized only for one run matching this exact contract, after a fresh Coordinator grant.**

**Review type:** independent, read-only source and isolation review. No compile or runtime was run for this review.

## Reviewed snapshot

- Repository HEAD: `623f3d494d864e529a3f032c93646ecfe3ef37e5`; contract `head` matches. The worktree is substantially dirty, so authorization is limited to the pinned contract inputs, not arbitrary later source changes.
- Contract: `scripts/smoke/fixture-contract.json`, SHA-256 `1b6205cb45385776056f1d3547f05d1226233dad1bee714bd150edd47ba8647e`.
- Pin manifest: `docs/evidence/p01-ui-table-paging-correction-2026-11-03/contract-input-manifest-runtime-failure-rereview.json`; 205 pins, input tree SHA-256 `1a788cd28367da3aa7dc51f4fcbcd7a972ef929510d204e9008b7f3f36f85c47`.
- Manifest comparison against the prior rereview snapshot found exactly one changed pinned source: `FixtureTablePaginationSmokeTest.java`. The runner and preflight hashes are unchanged. The four `Instant` values bound to `timestamptz` columns now pass through `Timestamp.from(value)`; inspection found no change to rows, endpoint calls, sorting assertions, runner controls, or limits.

## Fresh checks and preserved failure

- `D:/Miniconda3/python.exe -B scripts/smoke_preflight.py --offline` — **exit 0**; `READY_FOR_SAFETY_REVIEW`, errors and unavailable lists empty, 205 inputs, `runtime_executed=false`. This independently rechecked current pins; it does not verify Java compilation or behavior.
- Read the handoff and preserved run `docs/evidence/smoke-20261103T192148Z-034367f5`. Its result records exit 1, 54.663 seconds, `teardown_errors=[]`; the JUnit report shows one test error during fixture seeding with PostgreSQL's inability to infer a SQL type for `Instant`. The handoff records the Coordinator's empty exact-label postcheck. These are historical failure/teardown facts, not evidence that the correction passes.
- The new preparation metadata and preflight log both state runtime was not executed. This review also did not compile or run the corrected Java test. GR-001/NFR-004/P-01 remain open pending a separately reviewed result.

## Scope and isolation checks

- The contract selects exactly `FixtureIngestionSmokeTest`, `DiscoveryCleanupIsolationSmokeTest`, and `FixtureTablePaginationSmokeTest`; the table test covers exactly four API paths: listings, map cell, discovery observations, and admin listing reviews. Map-cell coordinates are calculated from synthetic fixture constants locally; no map overview API request is made.
- The runner uses the pinned local Docker Desktop Linux named-pipe endpoint and already cached image IDs. The runner container has `--network none`; PostgreSQL joins only its private network namespace, listens on `127.0.0.1`, and has no published ports. The runner proves only loopback is available. Container inspection rejects unexpected networking, mounts, devices, capabilities, privilege settings, or excessive memory/PID limits. PostgreSQL storage and socket directories are the only permitted tmpfs mounts; there are no host binds, Docker socket mounts, pulls, or downloads.
- Each run gets a random 24-hex token and password. It creates a token-named database/user and `smoke_guard.identity` sentinel per case. Before Flyway/context refresh, the test bootstrap checks effective properties, exact fixture profile/case, datasource URL/user, PostgreSQL database/user/address/port, sentinel token/case, and an empty public schema. The `tables` case cannot select a host-configured datasource. Scheduler/discovery startup is disabled and the scheduled annotation processor is removed; the test binds only the explicitly constructed fixture HTTP transport. No live source or working database path was found.
- The contract retains overall/readiness/context/test/teardown deadlines of `300/120/120/30/30` seconds. The runner chooses only the three pinned test classes, requires the selected tests to execute without skips, and records/sanitizes reports on failure. Teardown removes only inspected exact container IDs carrying the current run's ownership label; PostgreSQL data is ephemeral tmpfs.

## Authorization boundary

`runtime_authorized: true` applies only to one run with the exact contract SHA above and only after the Coordinator issues a fresh matching grant. The existing `p01-ui-table-gr001-execution-grant.json` names stale contract SHA `45fbbce615f3b66f9a366e711c166833475ae5de5948874a94f1a04f18b2fe4c` and cannot authorize this run. No grant was issued by this review. Any source, pin, contract, or run-scope change requires a new preflight, independent safety review, and exact Coordinator grant. Preserve the result and require a fresh independent result review after the one authorized run.

No working database, host/research database, live source, external network, deployment, training, or acceptance-status change is authorized.
