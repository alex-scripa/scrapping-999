# GR-001 — P-01 UI table result re-review

**VERDICT: PASS_WITH_FINDINGS**

**Scope status:** The GR-001 server-pagination gap is resolved for the four paginated table endpoints in this package. The review result is ready for the Coordinator to record. This does not complete P-01 or accept NFR-004.

## Goal and boundary

The frozen inventory covers 14 tables across 8 views. The original review tied the package to SC-005 and derived requirement NFR-004: meaningful sortable columns, visible defaults and direction, server-side sorting for paginated results, NULL-last behavior, stable tie order, and keyboard-accessible headers. Its GR-001 finding was that server pagination behavior had only been inspected in source.

The frozen package review identified the source snapshot as 901 files with tree SHA-256 `4a5141f9d355bde2666dbcbd57e5858d22e665740fc23657fe876647e89c58ab` at HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`. The original review’s FAIL and its source limitation remain preserved in [the first result review](docs/governance-reviews/p01-ui-tables-result-review.md).

## Exact fixture grant and evidence integrity

- `scripts/smoke/fixture-contract.json` hashes to `f8b95a2f52b4a88cff6002e329d375c648c0860245ae3d3e9526bd801ec42be0`. The grant in `p01-ui-table-gr001-execution-grant-observation-key.json` has that same spec SHA, `verdict=APPROVE`, `runtime_authorized=true`, and names the matching independent safety review.
- The run result records approval SHA-256 `10a7731c164b9642661619df7c9730589be18c67b74389e9d79a95bca584aa13`, matching my hash of that grant.
- **Read-only provenance check:** recomputed the hashes in the run’s `input-snapshot.json`; all 990 recorded input files matched current bytes. Recomputed `output-manifest.json`: 16 files, zero mismatches.
- The three earlier failed runs remain separate and intact. Each has 16 manifest-listed files with zero hash mismatches:
  - `192148Z-034367f5`: exit 1, JDBC `Instant` type-inference failure.
  - `192509Z-b3d49a54`: exit 1, missing `scraping_run.catalog_segment`.
  - `192816Z-50c19eea`: exit 1, observation title JSON key mismatch.
  
  These are preserved failures, not passes. The correction handoffs and safety reports retain the rejected first scope review and each failure.

## Current runtime result

The current result at `docs/evidence/smoke-20261103T193154Z-66eb0745/result.json` records:

- Exit 0; runtime executed; duration 51.8849847 seconds.
- 15 pure-safety tests and 3 smoke suites, with zero failures, errors, or skips.
- `FixtureTablePaginationSmokeTest` passed; its JUnit report records 10.404 seconds. The ingestion and cleanup suites each passed one test.
- `teardown_errors=[]`. The event log records inspection of the exact owned Postgres and runner IDs followed by successful removal of each. `owned-resources.json` records those IDs and the run token.

## Four endpoint assertions against source and behavior

The current `FixtureTablePaginationSmokeTest` sends requests to only the four in-scope endpoint families. For each, it collects pages 0–2 at size 2, checks combined ordered rows and page metadata, checks an empty page 3, and expects HTTP 400 for an unsupported sort.

| Endpoint | Default behavior exercised | Ascending/descending, NULLs, and ties | Source correspondence |
|---|---|---|---|
| Listings | Omitted sort returns `firstSeenAtAsc`; page 0 is `apt-0`, `apt-1`. | `titleAsc` and `titleDesc` are checked across all pages. Equal “Alpha” rows have deterministic ID order; null titles remain last in both directions. | `PropertyListingQueryService` uses a sort switch allowlist, explicit `NULLS LAST` for title, ID tie-breaks, and applies `ORDER BY` before `LIMIT/OFFSET`. |
| Map cell | Omitted sort exercises the controller’s `activeDesc` default; expected IDs are `house-4`, `house-3`. The test derives the synthetic cell locally and does not call map overview. | `titleAsc` and `titleDesc` verify cross-page ordering, NULL-last, and deterministic ID ties. | `ListingMapQueryService` uses an allowlist and `NULLS LAST` plus ID tie-breaks for nullable title. |
| Discovery observations | Omitted sort returns `pageAsc`; page 0 contains `observation-0`, `observation-1`. | Both title directions are checked across pages; nulls and source-ID ties are asserted. The test reads `preview_title`, matching the SQL result key. | `DiscoveryObservationService` uses an allowlist and `LIMIT/OFFSET` after SQL order; title sort specifies `NULLS LAST` and source-ID tie-breaks. |
| Admin pending reviews | Omitted sort exercises the controller’s `observedAt DESC` default; page 0 returns `review-4`, `review-3`. | Explicit ascending and descending title requests cover all pages, null titles, and version-ID ties. Invalid sort is rejected. | `ListingReuseReviewService` allowlists sort fields and directions and orders by `NULLS LAST, v.id DESC` before pagination. |

The assertions and SQL behavior align. The initial inventory’s synthetic browser check separately covers visible direction, keyboard focus and Enter activation; its limitation that it did not run backend pagination is now addressed by this fixture run. The frozen inventory also records the 14-table source audit and frontend test/build evidence.

## Finding

**GR-001 — resolved for this package, with one evidence-recording limitation.** The dynamic isolated run now exercises defaults, sort directions, cross-page order, NULL-last behavior, deterministic ties, invalid sorts, and page boundaries through the actual APIs for all four server-paginated tables.

The Coordinator reports that the exact-owned Docker-label postcheck was empty, but I found no standalone postcheck command/output artifact in the current run directory. The run’s recorded container inspections, successful removal events, and empty `teardown_errors` support cleanup; the separately reported postcheck is not independently reproducible from the saved artifacts.

**Recheck:** retain the postcheck command and its empty result with the run record if that check is part of the required provenance.

## OPEN items and status

- `docs/acceptance.md` still marks NFR-004 **Неподтверждено**. This package result covers the scoped UI table work and four paginated endpoints; it does not accept all of NFR-004, REQ-007, SC-005, or P-01.
- `PROJECT_STATE.md` remains **P-01 IN_PROGRESS**. Other P-01 exit criteria remain outside this review.
- Coordinator recording of this verdict is pending.

**Final verdict: PASS_WITH_FINDINGS — GR-001 server-pagination behavior passes for the scoped four-endpoint package; the separate Docker-label postcheck transcript is not persisted.**
