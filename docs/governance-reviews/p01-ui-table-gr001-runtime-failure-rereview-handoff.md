# GR-001 pagination fixture — timestamp binding correction

**Status: READY_FOR_RE-REVIEW. No current-snapshot Java compile or runtime was run.** This handoff records only the correction for the failure in preserved run [`smoke-20261103T192148Z-034367f5`](../evidence/smoke-20261103T192148Z-034367f5/result.json). That failed run remains immutable.

## Failure and minimal correction

The JUnit report for `FixtureTablePaginationSmokeTest` records PostgreSQL JDBC error: “Can't infer the SQL type to use for an instance of java.time.Instant.” The failure occurred in `seedListings()` before endpoint assertions. The runner recorded exit 1, duration 54.663 seconds, and `teardown_errors=[]`; the Coordinator confirmed the exact `scrapping999.fixture-smoke` ownership-label postcheck was empty.

The test now converts each `Instant` fixture argument used for PostgreSQL `timestamptz` fields through `Timestamp.from(value)`: listing first/last seen time, pending review version observed time, discovery run start time, and observation first/last seen time. No API route, fixture row, sort assertion, runner guard, timeout, or runtime contract was changed for this correction.

## Current frozen contract

- Contract SHA-256: `1b6205cb45385776056f1d3547f05d1226233dad1bee714bd150edd47ba8647e`.
- 205 exact source/fixture/cache input pins; input tree SHA-256: `1a788cd28367da3aa7dc51f4fcbcd7a972ef929510d204e9008b7f3f36f85c47`.
- Input manifest: [`contract-input-manifest-runtime-failure-rereview.json`](../evidence/p01-ui-table-paging-correction-2026-11-03/contract-input-manifest-runtime-failure-rereview.json).
- Offline preflight: exit 0, `READY_FOR_SAFETY_REVIEW`, errors=[], unavailable=[], runtime_executed=false, 205 pins. See [`preflight-runtime-failure-rereview.log`](../evidence/p01-ui-table-paging-correction-2026-11-03/preflight-runtime-failure-rereview.log).
- Python harness guards: exit 0, 13 passed, failures/errors/skips=0. The expected no-grant text comes from the negative guard. See [`guard-tests-runtime-failure-rereview.log`](../evidence/p01-ui-table-paging-correction-2026-11-03/guard-tests-runtime-failure-rereview.log).
- Container/run limits unchanged: overall/readiness/context/test/teardown = `300/120/120/30/30` seconds.

The old independent safety verdicts and failed run remain unchanged. No backend compile, database, or container runtime was started on this exact corrected source. The Java type-binding fix is not claimed verified until fresh approval and a separately issued exact runtime grant. GR-001/NFR-004/P-01 remain open.

## Required next action

Obtain a fresh independent safety review for the exact contract SHA above, including the timestamp binding change and isolation. Runtime remains unauthorized until that review approves and the Coordinator issues a matching grant. After any authorized rerun, preserve all outcomes and request a fresh independent result review.
