# P-01 UI table GR-001 correction — safety review

**Verdict: REJECT — runtime authorization denied.**  
**Review type:** read-only source and evidence audit; runtime was not executed.  
**Contract:** `scripts/smoke/fixture-contract.json`  
**Contract SHA-256:** `31c6a5d6c61f43d61c2eb0184ae0b52f2df5c54a5797077d1ee7a739f5f9fd94`  
**Repository HEAD:** `623f3d494d864e529a3f032c93646ecfe3ef37e5` (matches the contract's `head`). The worktree is substantially dirty; the 205 declared inputs are checked by the offline preflight.

## EV-001 — the new test calls an additional API endpoint

`FixtureTablePaginationSmokeTest.verifyMapCell()` first calls `GET /api/v1/listings/map` to obtain `gridX` and `gridY`, then calls the map-cell table endpoint. The correction handoff limits this fixture to four table endpoints: listings, map-cell listings, discovery observations, and admin pending reviews. The map overview request is a fifth API route. It is read-only and its data is synthetic, but it is outside the stated four-endpoint scope. The fixture therefore does not satisfy the requested exact API scope.

Source checked: `backend/src/test/java/com/project/scrapping999/smoke/FixtureTablePaginationSmokeTest.java`, `verifyMapCell()`; route declarations in `backend/src/main/java/com/project/scrapping999/api/PropertyListingController.java` distinguish `/map` and `/map/cell`.

## Isolation and contract findings

- The current contract's SHA-256 matches the requested digest. The contract selects exactly `FixtureIngestionSmokeTest`, `DiscoveryCleanupIsolationSmokeTest`, and `FixtureTablePaginationSmokeTest`, and pins the unchanged limits `300/120/120/30/30` seconds.
- `D:/Miniconda3/python.exe -B scripts/smoke_preflight.py --offline` — **exit 0**, `READY_FOR_SAFETY_REVIEW`, `errors=[]`, `unavailable=[]`, `runtime_executed=false`, `file_count=205`. This validates each declared source/fixture/cache hash against the current files and rejects unmanifested backend source inputs. It is an offline pin check, not runtime evidence.
- `D:/Miniconda3/python.exe -B -m unittest scripts.tests.test_smoke_preflight -v` with `TEMP` and `TMP` directed to the repository workspace — **exit 0**, 13 tests passed, zero failures/errors/skips. The displayed `UNAVAILABLE: exact fresh safety review and Coordinator execution grant required` is the expected negative-guard test output. This verifies harness guard behavior only; it does not execute Docker or the fixture runtime.
- An initial attempt at the same unittest command with the default sandbox temp location failed with **ERROR** because Python could not write under the sandbox's `AppData/.../Temp`; it did not modify product files. The successful retry used the workspace temp location.
- Static source inspection confirms the runner uses the pinned local Docker endpoint, a `--network none` runner, PostgreSQL sharing that isolated network namespace, no published ports, no host binds/devices/extra hosts, and only the two PostgreSQL tmpfs mounts. Container inspection rejects ports, unexpected mounts, capabilities, privilege, and resource-limit deviations. The runner invokes Maven offline with the exact three test selections and fails if tests are missing or skipped.
- PostgreSQL is created as a fresh token-named fixture instance, with separate `fixture_<token>_tables` DB and a token/case sentinel. `FixtureSmokeSupport` accepts only the exact `tables` case among the allowlist, constructs the JDBC URL itself, and installs an initializer that validates effective datasource properties and reads back DB, user, loopback server address, sentinel identity, and an empty public schema before context refresh/Flyway. The table test seeds synthetic rows through JDBC.
- Teardown checks exact owned container IDs and labels before removal; PostgreSQL data and socket paths are tmpfs. Readiness, application/test deadlines, total run, and teardown are bounded as pinned. Static source review finds no working-DB, live-source, dependency-download, deployment, or model-training path in the reviewed runner flow. Docker/Maven/cache runtime identity remains only contract-pinned and has not been exercised in this review.
- The handoff's `contract-input-manifest.json` and `preparation-checks.json` both report the requested 205-input tree digest `bc3964e0f0291bdce4d167da9f56f818cdac115e408901c5ef992855ef9d56e3`. The offline preflight passed all 205 individual file pins. Runtime source/hash checks inside the disposable runner were not run.

## Runtime authorization and allowed scope

**Runtime authorized: NO.** Do not run the fixture smoke command under this review. No Docker container, TLS listener, Spring context, PostgreSQL process, migration, or backend API was started.

The only commands independently checked here were the offline preflight and the Python harness unit suite shown above. The exact future runtime command from the handoff is **not authorized** by this verdict:

```powershell
D:/Miniconda3/python.exe -B scripts/run_fixture_smoke.py --spec scripts/smoke/fixture-contract.json --execute --approval docs/governance-reviews/p01-ui-table-gr001-execution-grant.json
```

After the map overview API call is brought within the owner's four-endpoint scope or the scope is explicitly revised and frozen, obtain a fresh independent safety review against the resulting exact contract and sources. Only that review plus a matching Coordinator grant can authorize the exact runtime command. No GR-001, NFR-004, SC-005, or P-01 acceptance is established here.
