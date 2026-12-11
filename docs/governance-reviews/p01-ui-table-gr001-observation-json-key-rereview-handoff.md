# GR-001 pagination fixture — observation JSON title key correction

**Status: READY_FOR_RE-REVIEW. No current-source Java compile or runtime was run.** The three prior failed runs remain unchanged: [`smoke-20261103T192148Z-034367f5`](../evidence/smoke-20261103T192148Z-034367f5/result.json), [`smoke-20261103T192509Z-b3d49a54`](../evidence/smoke-20261103T192509Z-b3d49a54/result.json), and [`smoke-20261103T192816Z-50c19eea`](../evidence/smoke-20261103T192816Z-50c19eea/result.json).

## Finding and minimal correction

The third run showed that `DiscoveryObservationService.page()` selects `o.preview_title` without an alias, so `JdbcTemplate.queryForList()` exposes that response map key as `preview_title`. The test's shared pagination helper had read `title` for every endpoint, falsely classifying all observation records as null. Source inspection confirmed the keys: Listings `title` is on the `ListingSummary` response; Map cell records expose `title`; Admin review query returns `p.title`; Discovery observations expose `preview_title`.

The helper now accepts an explicit title JSON key per endpoint: `title` for listings/map/admin and `preview_title` for observations. The fixture still checks the actual three non-null then two null rows in ascending and descending order, plus the existing exact ID tie order across pages. No production code, APIs, row values, route scope, runner, timeout, or cleanup behavior changed.

## Current frozen contract and checks

- Contract SHA-256: `f8b95a2f52b4a88cff6002e329d375c648c0860245ae3d3e9526bd801ec42be0`.
- 205 exact pins; sorted input tree SHA-256: `c15e45c7cd6d16f576ad16ccde73eb23ad9d2fa133ef9fb735086849213c6721`.
- Input manifest: [`contract-input-manifest-observation-json-key-rereview.json`](../evidence/p01-ui-table-paging-correction-2026-11-03/contract-input-manifest-observation-json-key-rereview.json).
- Offline preflight: exit 0, `READY_FOR_SAFETY_REVIEW`, errors=[], unavailable=[], runtime_executed=false; captured in [`preflight-observation-json-key-rereview.log`](../evidence/p01-ui-table-paging-correction-2026-11-03/preflight-observation-json-key-rereview.log).
- Python harness guards: exit 0, 13 passed, 0 failures/errors/skips; captured in [`guard-tests-observation-json-key-rereview.log`](../evidence/p01-ui-table-paging-correction-2026-11-03/guard-tests-observation-json-key-rereview.log).
- Runtime limits remain `300/120/120/30/30` seconds.

The current Java source has not been compiled or executed. No current-source backend/DB runtime occurred; all previous failure artifacts are preserved. A new independent safety review must verify this exact source/contract before a new grant is considered. GR-001 remains open pending an authorized successful run and independent result review.
