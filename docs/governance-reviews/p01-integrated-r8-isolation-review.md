**R8 safety review: no EV-001 finding in the contract delta. Runtime is NOT RUN.**

Verified contract SHA-256 `a80903dea8c6458aade511e943a658a23e3c31fbdf6a33eccf80e74b0c2336f8`. A read-only pin check found 215 pinned paths, 0 missing paths, and 0 hash mismatches. HEAD is `623f3d494d864e529a3f032c93646ecfe3ef37e5`; the R8 contract and its changed source files are untracked in a broadly dirty worktree.

R7 and R8 have the same 215 paths, three test classes, and time limits. Only three source pins changed: `FixtureHttpsServer`, `FixtureIngestionSmokeTest`, and `FixtureAsyncFailureScenario`. The async scenario now runs before the restoration scenario shuts down the executor. It uses existing loopback routes, bounded waits (2, 3, and 4 seconds), snapshots and restores request history, and checks that serialized listing and history rows remain unchanged.

R7’s historical smoke result is **FAIL**, not PASS: ingestion received HTTP 500 instead of 202 because the executor had already terminated. R8 source review and matching pins do not establish an R8 runtime PASS.