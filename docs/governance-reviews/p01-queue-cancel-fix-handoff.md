# P-01 EV-001-P01-QS-01 — READY_FOR_RE_REVIEW

2026-10-30. Applied `reviewer-corrections` to the single finding from [fresh safety review](p01-queue-scheduler-safety-review-1.md). Scope, production lease/refresh behavior, fixture lifecycle, guards and resource limits from [original handoff](p01-queue-scheduler-handoff.md) remain unchanged. No runtime authorization or product acceptance is claimed.

| Finding ID | Confirmed? | Files | Test result | Evidence | Remaining |
|---|---|---|---|---|---|
| EV-001-P01-QS-01 | Yes; regression reproduced first | CatalogDiscoveryService.java, CatalogDiscoveryServiceTest.java, fixture-contract.json | Before fix1test/1failure; after fix5tests/0failures/errors/skips | [Checks](../evidence/p01-queue-cancel-fix-2026-10-30/checks.json), preserved XML/logs | Fresh independent review; no runtime run |

Production correction is one cancellation check immediately after the empty-catalog progress callback and before successful completion/checkpoint recording. The new pure test exercises public `discoverConfiguredSegments(null, callback, cancelled)` with an empty catalog. Its callback sets cancellation, and assertions require the cancellation exception, exactly one callback, no successful checkpoint or invalidation, no discovery upsert and a saved CANCELLED run. Before applying the production fix this test failed because no exception was raised. The corrected entire affected suite passed.

Only affected cached offline Maven compile/test was executed; the earlier42Java/13Python results are retained historical evidence and were not rerun. New preflight exit0 reports196 matching inputs/READY_FOR_SAFETY_REVIEW/runtime=false. No fixture helper or lifecycle changes were needed: the full public null-job caller contract is covered by the pure regression, while prior prepared DB job-fence cases remain unchanged and NOT RUN.

[New source manifest](../evidence/p01-queue-cancel-fix-2026-10-30/source-manifest.json), [new after snapshot](../evidence/p01-queue-cancel-fix-2026-10-30/after-snapshot.json) and [new exact contract](../../scripts/smoke/fixture-contract.json) supersede the rejected identity only. All previous review reports, evidence and manifests remain immutable. New checks record exact commands, source/contract hashes and actual result artifacts. Backend/DB/Docker/TLS runtime remains NOT RUN; Coordinator must obtain fresh independent safety review and issue a grant bound to the revised contract before any such execution. GR-001 and P-01 acceptance remain open.
