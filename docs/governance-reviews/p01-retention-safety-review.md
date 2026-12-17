SAFETY_VERDICT=APPROVED_FOR_STAGED_EXECUTION

Independent read-only review of the frozen P-01 retain-all package. No blocking findings. This verdict permits the bounded fixture execution after a fresh Coordinator grant; it does not accept P-01 or any requirement.

Checked revision: `master`, HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`, with existing dirty working tree. Index empty.

Independently calculated SHA-256 identities:

- Six-file package: `c387f1cb2d2d9660c9e279a7856feb1d4a4683fe756a584770c8d3ff9f06c4fe`
- Contract’s 178 source/evidence inputs: `5f1b1c6fdc2e06eb936481ce9d2243bcf2ba0ea9b694493fb98bbd7c1b325f6d`
- Fixture contract: `169c8c45cb778d04c49d7ec1a4a8da783e837bae196b122b847430c74a11a868`
- Full nonignored snapshot, 571 files: `dac8b772e1d403f981ce477c80a70058c96266a54f6be1764588d757cbc23c8e`

Manifest digests use sorted paths and UTF-8 `path + NUL + file SHA256 + LF`. Full snapshot was measured twice and remained identical. All six package after-hashes, canonical-context hashes, and artifact-index entries matched actual files. The old contract contains 177 inputs; the sole added input is `DiscoveryObservationServiceTest.java`.

Reviewed owner scope/execution/retention decisions, AGENTS, collaboration policy, canonical governance documents, testing policy, smoke-verification skill, accepted migration-boundary review, handoff, package diff, launcher/preflight, safety configuration, transport/TLS support, selected tests and evidence.

The implementation removes both observation age filters and the scheduled destructive SQL. `purgeExpiredObservations()` remains public with its existing signature, deprecated and unscheduled, performing no SQL. Numeric legacy retention values cannot reactivate filtering/deletion. Server pagination, sort allowlist, deterministic ordering and nullable-title `NULLS LAST` remain intact. Other sorted fields are nonnullable in V15. Existing FK cascade semantics remain outside this correction.

The retention fixture meaningfully checks a 3650-day-old observation through the real GET API, both rows visible, pagination across pages, age sorting in both directions, title NULL placement in both directions, unchanged complete observation rows and run aggregates after the explicit compatibility call, zero automatic calls, one explicit call and no fixture outbound requests.

Safety boundaries are adequate for this staged run:

- Fixed local Docker named pipe; immutable runner/PostgreSQL IDs; no pulls/builds.
- Runner `network=none`, verified loopback-only interface/no default route; PostgreSQL shares exactly that runner namespace and listens on `127.0.0.1`.
- No host binds, published ports, Docker socket, foreign volumes or privileged namespaces; PostgreSQL data/socket storage uses bounded tmpfs.
- Fresh token/password and separate ingestion/retention databases. Effective datasource/config checks and read-only sentinel verification precede Spring refresh, DataSource/Flyway construction and migrations.
- Scheduling processor removed before ordinary beans; startup runners refused. The cleanup observer still refuses unarmed calls; its explicitly armed real method is now harmless.
- Exact HTTPS GET allowlist enforced before connection; redirects disabled and rejected. Fixture CA trust retains standard chain/hostname verification, with negative TLS probes.
- Pinned base Maven cache hashes checked inside the runner; all 20 supplement files verified and restricted to reviewed coordinates without overwriting base cache.
- Overall execution deadline 300 seconds, bounded suboperations, then 30-second owned teardown. Removal checks exact container ID and ownership token; no shared-volume cleanup.

Executed checks:

- `D:/Miniconda3/python.exe -B scripts/smoke_preflight.py --offline`: **exit 0**, `READY_FOR_SAFETY_REVIEW`, 178 files, `errors=[]`, `unavailable=[]`, `runtime_executed=false`.
- Read-only Python hash/XML/snapshot checks: **exit 0**, no hash mismatches; repeat snapshot identical.
- `git diff --cached --quiet`: **exit 0**, empty index.

Saved evidence corroborates 22 Java tests: 7 service cases plus 15 safety tests, failures/errors/skips zero, `BUILD SUCCESS`; and 13 Python guard tests, `OK`. These are inspected recorded results, **not independently rerun PASS**. Tests exercise meaningful refusal, isolation, SQL, ownership and report-handling boundaries.

Reviewer read error: an exploratory read guessed nonexistent `detail/DetailOnStartupRunner.java`; subsequent repository search established only `DiscoveryOnStartupRunner` implements the startup-runner interface. This is not a missing evidence path.

Docker, Maven, backend/DB, TLS listeners and network execution: **NOT RUN by this reviewer**. Fresh retain-all runtime behavior remains **UNVERIFIED**. Historical `smoke-20261030T102452Z-49e20c3e` demonstrates previous destructive behavior and supplies no retain-all proof.

Allowed boundary: Coordinator may issue a fresh exact-contract grant and run `scripts/run_fixture_smoke.py --execute --approval <fresh-grant>` using canonical Python, unchanged reviewed inputs and existing pinned local images/cache. Require new evidence showing exactly two main tests, zero failures/errors/skips, retain-all 2→2/API=2 assertions and empty teardown errors. Source/contract drift requires renewed review. Full P-01 regression, independent result review and acceptance remain outstanding. No files were changed.
