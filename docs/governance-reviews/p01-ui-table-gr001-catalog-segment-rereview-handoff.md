# GR-001 pagination fixture — `catalog_segment` correction

**Status: READY_FOR_RE-REVIEW. No current-source Java compile or runtime was run.** This handoff records only the second preserved runtime failure [`smoke-20261103T192509Z-b3d49a54`](../evidence/smoke-20261103T192509Z-b3d49a54/result.json). Both that run and the earlier [`smoke-20261103T192148Z-034367f5`](../evidence/smoke-20261103T192148Z-034367f5/result.json) remain unchanged.

## Failure and minimal correction

The second run's JUnit report records a `DataIntegrityViolationException` from `seedObservations()`: `scraping_run.catalog_segment` is NOT NULL. Migration V2 drops the column default, so a synthetic discovery run must provide a value explicitly. The fixture `INSERT` now names `catalog_segment` and supplies the synthetic constant `FIXTURE`, matching [`DiscoveryCleanupIsolationSmokeTest`](../../backend/src/test/java/com/project/scrapping999/smoke/DiscoveryCleanupIsolationSmokeTest.java).

No endpoint, row set, sort/page assertion, timeout, cleanup, or harness runtime guard changed. The previous correction still binds all `timestamptz` values through `Timestamp.from(Instant)`. Both failed run artifacts remain untouched; the Coordinator reports the owned-label postcheck is empty.

## Current frozen contract

- Contract SHA-256: `86bf39cc2f0194568d2ab44e9ab1b2013dbc1141c8408aee0ff421cff96e1298`.
- 205 exact input pins; sorted input tree SHA-256: `eb61dd39c14cea1033a30ca630c4909433b67e077ac38ba3f66fa5cbfddf6be2`.
- Input manifest: [`contract-input-manifest-catalog-segment-rereview.json`](../evidence/p01-ui-table-paging-correction-2026-11-03/contract-input-manifest-catalog-segment-rereview.json).
- Offline preflight: exit 0, `READY_FOR_SAFETY_REVIEW`, errors=[], unavailable=[], runtime_executed=false; captured in [`preflight-catalog-segment-rereview.log`](../evidence/p01-ui-table-paging-correction-2026-11-03/preflight-catalog-segment-rereview.log).
- Python harness guards: exit 0, 13 passed, 0 failures/errors/skips; captured in [`guard-tests-catalog-segment-rereview.log`](../evidence/p01-ui-table-paging-correction-2026-11-03/guard-tests-catalog-segment-rereview.log).
- Runtime limits unchanged: overall/readiness/context/test/teardown = `300/120/120/30/30` seconds.

The Java source with the `catalog_segment` binding has not been compiled or executed. No current-source Docker, TLS, Spring, API, or PostgreSQL run occurred. The two earlier failed outcomes are evidence, not a pass. A fresh independent safety review must check this exact contract/source before a new exact grant is considered; any later result still requires an independent milestone review.
