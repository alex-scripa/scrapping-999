RESULT=VERIFIED_AVAILABILITY_RESTORATION_PACKAGE

VERDICT: PASS_WITH_FINDINGS — bounded availability/transitions and HTTP restoration package only. Full P-01 Exit Gate remains unfulfilled; P-01 stays IN_PROGRESS.

Reviewed AGENTS.md, collaboration policy, canonical goals/requirements/specification/plan/acceptance/state, P-01 execution and availability/reuse decisions, package plan, source delta, safety review, grant and actual runtime artifacts. Traceability: REQ-003/004/005/011, OWN-002/016, NFR-002/003, SC-002/008/009.

Independent read-only checks:

- Snapshot manifest SHA256 matches `8c801b1eaaddf372a13de45dafb37254b39084eb39a8554fb4738a43560a5d2f`; all 194 source/contract references, one handoff and seven evidence references match current bytes.
- Contract SHA256 matches `4567bec001be8fa31e171d0ce524850304deebd131a7d9848adbc0d968f43a9d`; all 193 pinned inputs match.
- All 735 run-input entries match. Independent recomputation using pathname/NUL/hash/newline confirms `2afb7927f27e62c931cc34b294d1a69d6cf078fb77c9ae8375807a6192fba53a`.
- All 14 output-manifest entries match. Grant SHA256 matches `607a59ccaa3dce3ded9610cca7c8ae4ee890bc88832377daacc085d7cb6376f7`.
- Previous availability package’s handoff and 20 evidence references remain byte-identical. Existing source changes are exactly the four declared paths; the new restoration helper completes the five-path corrective delta. No production changes occur in that correction.
- Offline preflight: exit 0, 193 inputs, errors/unavailable empty, runtime false.
- Governance `--check`: exit 0, 47 requirements.
- Read-only Python SHA256/JSON/XML inspections: exit 0. One initial PowerShell source-search command had a syntax error; corrected source inspection succeeded.

Actual run `docs/evidence/smoke-20261030T164858Z-4e22b13b` is substantiated by matching XML, events and result: exit 0, 49.065 seconds, 15 safety plus two main tests, zero failures/errors/skips, teardown_errors empty. Ingestion elapsed 13.787 seconds; cleanup 1.908 seconds. The 30-second test-body timeout remains enabled. PostgreSQL readiness exit-2 responses precede successful readiness.

EV-001-P01-AV-01 — CLOSED for successful HTTP restoration.

Source: `FixtureHttpRestorationScenario`, ingestion invocation, production `DetailProcessingService`, matching ingestion XML.

Check/result: after three controlled 404 observations spaced 24 hours apart, assertions require confirmed unavailability and active list/map exclusion. Exactly one owned queue row is prepared with source, identity, canonical URL and COMPLETED predicates. Real `DetailProcessingService.process(1)` then executes queue selection→HTTPS detail→parser→normalizer→validator→BNM→transactional persistence.

Executed assertions prove completion, ACTIVE/reset state, null last404/inactive timestamps, unchanged version/lineage/immutable payload, preserved price-history IDs/source/conversion facts/valid_from and old lifecycle rows, exact new lifecycle sequence, restored active APIs, detail2/BNM2, journal4 and unmatched0. Existing observation-period timestamps may extend; complete row immutability is not claimed.

Recheck: no additional correction required within this proof boundary.

EV-001-P01-RHTTP-01 — RESOLVED as a task-reference correction.

Source/check: actual handoff and `docs/evidence/p01-restoration-http-2026-10-30/checks.json`, verified by SHA256. The evidence file is `checks.json`; no `commands.json` file correction is needed.

Preserved regression is supported by unchanged source/evidence identity and the new executed XML markers. Active list/facet and shared map filtering require both active boolean and ACTIVE availability. Assertions retain first404 exclusion, exact interval boundaries, duplicate/stale observations, single deactivation, pending exclusions and reset behavior. Both APARTMENT and HOUSE traverse SALE→monthly USD→daily→SALE with correct current sale/rental subtype rows, rental periods, price bases, currency/rate/date/amount associations, four immutable versions/history rows, unchanged lineage and frozen rows. Version/reuse/FX and 3650-day retention assertions also execute successfully. Retained nine pure suites total 48 tests without failures/errors/skips; these were not rerun.

Isolation source and runtime events agree: network-none runner, PostgreSQL sharing its owned namespace, loopback/tmpfs, no host binds or published ports, strict HTTPS/request/redirect checks, positive and negative TLS assertions, scheduling suppression, pre-Flyway configuration/identity/empty-schema checks and independent cleanup interception. Ownership labels match before removal; events 38/40 successfully remove both exact owned IDs. Coordinator’s empty Docker-label postcheck is supplementary reported evidence; I did not rerun Docker.

GR-001 — NONBLOCKING package limitation; mandatory remaining P-01 follow-up.

Source: restoration helper’s explicit queue UPDATE and package plan. Check/result: synthetic queue preparation proves restoration once queued; it does not prove production rediscovery/requeue of confirmed-inactive listings. Recheck: verify actual scheduler/discovery recovery and checkpoint/ownership behavior in its separately controlled package before full P-01 closure.

No files were edited. No Docker/Maven/backend/DB/network runtime was launched during this review. Remaining carried regression, historical/rental dataset gates and unresolved dependencies remain open; all 47 acceptance entries remain unconfirmed. This verdict authorizes no deployment, release or product COMPLETE.
