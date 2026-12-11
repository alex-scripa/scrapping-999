# P-01 retention package handoff

Status: **READY_FOR_INDEPENDENT_REVIEW**, 2026-10-30. This is one bounded package within P-01, not a milestone Exit Gate or product acceptance. No reviewer was called by the writer.

Decision: **IN_SCOPE** — OWN-023 / REQ-005 / SC-009, preserving NFR-004. Authority: [accepted baseline](migration-boundary-rereview.md), [owner retain-all decision](../decisions/2026-10-30-retention-all-data.md), [P-01 execution authorization](../decisions/2026-10-30-p01-execution.md). Every code/config/test change concerns observation history retention and its existing paginated API. Reuse identity, availability, model/data training policy and other P-01 work remain outside this package.

## Frozen package

[Manifest](../evidence/p01-retention-2026-10-30/manifest.json) records exact before/after SHA-256 for six package files, HEAD/branch and Coordinator-owned canonical context hashes. [Before contents](../evidence/p01-retention-2026-10-30/before.json) and [package diff](../evidence/p01-retention-2026-10-30/package.diff) preserve actual dirty-tree inputs after Coordinator administration edits; git HEAD alone is not this baseline. Existing unrelated dirty files were preserved. Writer owns only those six implementation/contract files, this new handoff and the new evidence directory.

Fixture contract SHA-256: `169c8c45cb778d04c49d7ec1a4a8da783e837bae196b122b847430c74a11a868`.

Changes:

- `DiscoveryObservationService`: remove count/items age predicates, physical DELETE loop and scheduling annotation; retain existing server sort allowlist, pageAsc default, stable ties, 1..100 size clamp and NULLS LAST title directions.
- Keep existing constructor signature and legacy int property binding, defaulting to zero. Any supplied nonzero age is ignored with a startup warning. There is no selectable destructive policy. Keep deprecated `purgeExpiredObservations()` as an unscheduled SQL-free compatibility method for existing callers/fixture instrumentation. Legacy cron settings cannot restore scheduling. Zero is only a legacy placeholder, not an age cutoff.
- Remove default retention/cleanup cron mappings from application YAML; document retain-all there. No schema or POM changes.
- Add seven pure service tests for legacy ages -1/0/1/30/365, no SQL from purge, absent scheduling, full-run count/pagination query and sort-injection rejection.
- Change existing disposable retention smoke from cutoff/2→1 purge to all-history/2→2 retention. Fixture keeps its old 30-day property deliberately. A 3650-day-old row must appear in API, survive explicit legacy purge, paginate/sort by age, and remain NULL last for both title directions. Exact observation rows and aggregate run row must remain unchanged; automatic cleanup calls remain zero. The safety unit test now requires zero JDBC interactions after the explicit legacy call.

## Executed evidence

[Commands/results](../evidence/p01-retention-2026-10-30/commands.json) records exact commands, environment, exits, scope and earlier failed attempts. No dependency download/install, Docker lifecycle, backend/DB startup or working database operation occurred.

- Explicit cached Maven 3.9.16, offline, JDK25, cached Mockito javaagent: compilation of all 98 main and 29 test sources succeeded; selected service/safety tests **22 run, 0 failures/errors/skips**. [Log](../evidence/p01-retention-2026-10-30/unit-tests.log), copied JUnit XML in the same evidence directory. Safety tests use minimal in-memory bean contexts, mocked JDBC and pure route handling; they do not start the application, DB or HTTPS listener.
- Python preflight unit suite: **13 tests, OK**, with temp directory explicitly inside workspace. [Log](../evidence/p01-retention-2026-10-30/preflight-unit-tests.log). Its printed grant-required UNAVAILABLE is an expected refusal test, not a backend run.
- [Offline preflight](../evidence/p01-retention-2026-10-30/offline-preflight.json): exit 0, READY_FOR_SAFETY_REVIEW, 178 inputs, no errors/unavailable prerequisites, runtime_executed=false. Source and cache supplement bytes are present; this does not prove fresh runtime behavior.
- [Governance --check](../evidence/p01-retention-2026-10-30/governance-check.log): exit 0, 47 requirements consistent. Coordinator retains ownership of canonical/state/acceptance/progress generation; writer did not alter those artifacts or statuses. Coordinator must run the required `--write-summary` then `--check` as part of administrative intake.

Earlier attempt details are preserved: inherited wrong JAVA_HOME failed release25 compilation; corrected JDK25 without javaagent stalled on Mockito attachment and was interrupted; next run failed one stale destructive-purge test expectation, which was corrected; Python inherited sandbox temp failed permissions, resolved by workspace TEMP/TMP. No failed attempt is represented as PASS.

## Required next gate and limits

Coordinator must obtain a **fresh independent isolation/safety review of this exact source and fixture contract**, then issue a fresh exact runtime grant before using the existing `scripts/run_fixture_smoke.py` launcher. Old runtime grants and historical 2→1 purge evidence do not authorize or verify this version. The launcher, images, network-none/shared isolated namespace, tmpfs DB, scheduling suppression, HTTP guards, cache supplement and ownership teardown design are unchanged. Main suites remain exactly two, and both main runtime tests are **NOT RUN** for this package.

Required runtime outcomes: ingestion remains valid; old observation visible through real GET API; server pages/sort and NULL directions correct; 2 rows before/after explicit no-op; entire observation/aggregate content unchanged; 0 automatic and 1 explicit legacy call; no retention-case outbound requests; 0 failures/errors/skips; teardown_errors empty. Independent evidence/milestone review must assess results afterward. Full P-01 regression and other acceptance obligations remain outstanding.

Compatibility/risk: API totals/pages now include previously hidden retained observations, so clients may see larger totals. Storage grows until an explicit future deletion decision; this is the approved retain-all behavior, not a storage SLA. Existing deleted history cannot be recovered by this change. Existing run FK cascade semantics and other deletion paths outside this service are unchanged and not claimed reviewed. Legacy numeric retention settings cannot enable deletion; malformed nonnumeric legacy values may still fail Spring integer binding, as before. Deprecated method may be removed only with a separately reviewed caller migration.

No commit, push, merge, hooks or acceptance/product COMPLETE changes were made. Historical evidence/reviews were preserved.
