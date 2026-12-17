# GR-001 server-pagination fixture — corrected safety re-review

**Status: READY_FOR_RE-REVIEW. Runtime is NOT RUN and NOT AUTHORIZED.** This handoff applies only EV-001 from the prior independent safety report [p01-ui-table-gr001-safety-review.md](p01-ui-table-gr001-safety-review.md), whose contents are preserved unchanged.

## EV-001 correction

The prior reviewer found that `FixtureTablePaginationSmokeTest.verifyMapCell()` made an extra `GET /api/v1/listings/map` request to discover grid coordinates, outside the four-endpoint scope. This call has been removed. `verifyMapCell()` now derives `gridX` and `gridY` from the same constants used to insert the synthetic HOUSE rows: latitude `45.36`, longitude `26.56`, zoom 16, and the documented `0.00375°` cell width for zoom 13–19. It then requests only `/api/v1/listings/map/cell` for the map table.

The test's only API routes are now the four reviewed table endpoints: `/api/v1/listings`, `/api/v1/listings/map/cell`, `/api/v1/scraping-runs/{id}/observations`, and `/api/v1/admin/listing-reviews`. No owner scope was broadened.

## Frozen inputs and checks

- Exact fixture-contract SHA-256: `45fbbce615f3b66f9a366e711c166833475ae5de5948874a94f1a04f18b2fe4c`.
- Pinned inputs: 205; sorted input tree SHA-256: `33e5b1b22f446b85a9241b21957991bcabdccd1bed5e2622efc3c1d257950a1c`.
- Manifest: [`contract-input-manifest-rereview.json`](../evidence/p01-ui-table-paging-correction-2026-11-03/contract-input-manifest-rereview.json).
- Offline preflight: exit 0, `READY_FOR_SAFETY_REVIEW`, errors=[], unavailable=[], runtime_executed=false; captured in [`preflight-rereview.log`](../evidence/p01-ui-table-paging-correction-2026-11-03/preflight-rereview.log).
- Python harness guards: exit 0, 13 passed, 0 failures/errors/skips; captured in [`guard-tests-rereview.log`](../evidence/p01-ui-table-paging-correction-2026-11-03/guard-tests-rereview.log). The expected no-grant message is emitted by its negative guard test.
- Runtime limits remain unchanged: overall/readiness/context/test/teardown = `300/120/120/30/30` seconds.
- Backend compile, Docker, TLS listener, Spring, API and PostgreSQL smoke were not run. No grant file was created. The changed Java test is not claimed compiled.

## Required review

Please independently re-read the current source and exact contract pins, confirm EV-001 is resolved and the fixture issues only the four scoped table routes, then re-check DB/container/network/cleanup isolation and unchanged budgets. Return a fresh safety verdict for the exact SHA above. The prior REJECT report stays immutable. This correction itself does not authorize runtime; after an APPROVE, the Coordinator must still issue a matching exact grant before the bounded command in [the correction plan](../p01-ui-table-gr001-correction.md) may run. GR-001, NFR-004 and P-01 remain open until dynamic results are independently reviewed.
