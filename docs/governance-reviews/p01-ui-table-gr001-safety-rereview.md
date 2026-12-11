# P-01 UI tables — GR-001 safety re-review

**Verdict: APPROVE — runtime authorized for the exact bounded command below after a matching Coordinator grant is present.**  
**Review type:** independent read-only source/contract review; no runtime was executed.  
**Repository HEAD:** `623f3d494d864e529a3f032c93646ecfe3ef37e5` (matches the contract `head`). Worktree is substantially dirty; contract pins were checked against current files.  
**Contract:** `scripts/smoke/fixture-contract.json`  
**Contract SHA-256:** `45fbbce615f3b66f9a366e711c166833475ae5de5948874a94f1a04f18b2fe4c`  
**Pinned input set:** 205 paths; the re-review manifest declares tree SHA-256 `33e5b1b22f446b85a9241b21957991bcabdccd1bed5e2622efc3c1d257950a1c`.

## EV-001 re-check — resolved

I re-read `FixtureTablePaginationSmokeTest`. `verifyMapCell()` now computes `gridX` and `gridY` from the synthetic HOUSE coordinates and zoom-16 cell width. It issues no `GET /api/v1/listings/map` request. The pagination test's request paths are limited to these four paginated endpoint families:

- `/api/v1/listings`
- `/api/v1/listings/map/cell`
- `/api/v1/scraping-runs/{id}/observations`
- `/api/v1/admin/listing-reviews`

The repeated requests vary only paging/sort/filter parameters within those routes; invalid-sort cases are GETs to the same routes expecting HTTP 400. Admin review requests carry the fixture-only bearer token. No other API path appears in this test's request construction. **EV-001 is resolved for the table-pagination test.** The selected pre-existing ingestion and discovery-cleanup suites remain selected as described by the contract; the four-route statement above concerns the new pagination test.

## Exact input and offline check

- `git rev-parse HEAD` — exit **0**, `623f3d494d864e529a3f032c93646ecfe3ef37e5`.
- `D:/Miniconda3/python.exe -B scripts/smoke_preflight.py --spec scripts/smoke/fixture-contract.json --offline` — exit **0**; `READY_FOR_SAFETY_REVIEW`, `errors=[]`, `unavailable=[]`, `runtime_executed=false`, `file_count=205`. This independently checks the current bytes for all contract-pinned sources, fixtures, and cache inputs and checks that no backend source input is unmanifested. It is only an offline pin/precondition check.
- Independent SHA-256 calculation over the contract bytes — `45fbbce615f3b66f9a366e711c166833475ae5de5948874a94f1a04f18b2fe4c`, matching the requested contract identity.
- The frozen re-review manifest and preparation record both identify the same contract SHA, 205 pinned paths, selected tests, and `300/120/120/30/30` second limits. The preflight passed all 205 declared file pins.
- No Maven/backend compile, Docker operation, TLS listener, Spring context, database, API smoke, migration, live source, deployment, training, or working-database access was performed. Dynamic outcomes remain **NOT RUN**, not PASS.

## Isolation and bounded-resource review

- The runner uses only the contract's local Docker named pipe and requires already-cached image IDs. It checks the engine OS and inspects both exact immutable image IDs before creating containers. Maven runs offline; dependency pulls, downloads, and builds are excluded.
- The runner container uses `--network none`; the PostgreSQL container joins only that runner's network namespace and configures `listen_addresses=127.0.0.1`. The runner checks that only loopback is present and no non-loopback route exists. No published ports, host binds, devices, extra hosts, links, host namespaces, or host Docker socket are configured.
- Container inspection requires the expected image and per-run ownership label, no privilege escalation, all capabilities dropped, no added capabilities, no port exposure, and resource limits. Runner memory is capped at 2 GiB, PostgreSQL at 512 MiB, each at one CPU and 256 PIDs. PostgreSQL data and socket directories are the only permitted mounts and are tmpfs; PostgreSQL runs as UID/GID `70:70`.
- PostgreSQL receives a fresh random 24-hex run token, fresh credentials, and three databases named `fixture_<token>_ingest`, `fixture_<token>_cleanup`, and `fixture_<token>_tables`; only the table test context selects the `tables` database. The smoke initializer accepts only an allowlisted case, derives the datasource URL itself, rejects inherited/config-import/alternate datasource settings, and verifies the effective database, user, loopback address/port, token/case sentinel, and empty public schema using a read-only connection before Spring refresh/Flyway. Flyway is scoped to `public` in that disposable database.
- Scraping schedule, discovery/detail startup runners, catalog segments, and GraphQL are disabled and the scheduler processor is removed before ordinary beans are created. HTTP properties point only to the fixture HTTPS server at `127.0.0.1`; the runner has no egress. The pagination test itself performs only loopback HTTP reads against the application and synthetic SQL inserts into the `tables` fixture DB.
- The selected suites are exactly the three contract-pinned smoke suites. The pagination case has a 30-second JUnit body bound and 120-second setup bound; individual HTTP requests have 2-second connect and 5-second request deadlines. Overall runtime is capped at 300 seconds, readiness at 120 seconds, and the runner's final teardown window at 30 seconds. Maven is invoked offline with only the exact selected suites and no-test/skipped/extra-suite guards.
- Teardown inspects the recorded exact container ID and verifies the random ownership label before removal, in PostgreSQL-then-runner order, with bounded removal calls. If startup fails during a timed-out create, recovery inspects only the exact intended name and removes nothing unless the ownership label matches. A nonempty teardown error list must fail the run; it cannot be reported as PASS.

These controls provide a sufficiently isolated, bounded fixture for the stated synthetic table checks. Filesystem evidence for cached prerequisites is not proof of runtime behavior; the runtime result and teardown still require a separate result review. This approval does not close GR-001, NFR-004, SC-005, or P-01.

## Runtime authorization and exact scope

**`runtime_authorized=true` for one run of this exact contract only, after the Coordinator creates a grant with `verdict=APPROVE`, `runtime_authorized=true`, this contract SHA-256, and this report/reviewer identity.** The review itself does not create the grant. Re-run the offline preflight and confirm the contract hash and all 205 pins still match immediately before execution.

Exact authorized command:

```powershell
D:/Miniconda3/python.exe -B scripts/run_fixture_smoke.py --spec scripts/smoke/fixture-contract.json --execute --approval docs/governance-reviews/p01-ui-table-gr001-execution-grant.json
```

Authorized scope is limited to the three contract-selected suites, the token-bound disposable fixture PostgreSQL databases, their private network-namespace runner/PostgreSQL containers, fixture-only loopback HTTPS material, and evidence captured under the runner's new owned evidence directory. The exact contract SHA and 205 pinned inputs above must remain unchanged. Limits remain overall/readiness/context/test/teardown = **300/120/120/30/30 seconds**. No working/research database, root Compose stack, `.env`, external network or source, image pull, host mount/port, deployment, migration outside the disposable fixture, or product/acceptance status update is authorized.

The runner must always attempt only its owned-container teardown, verify identity/labels first, remove PostgreSQL then runner, and finish within the 30-second teardown window. Any timeout, test failure, unavailable prerequisite, identity mismatch, changed pin, or teardown error is a non-PASS result and must be preserved for an independent result review. Runtime remains **NOT RUN** as of this report.
