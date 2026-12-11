GR-001 — **INSUFFICIENT_EVIDENCE** for the scoped NFR-001 / OWN-025 P-01 package. No files were changed and no tests or runtime were run during this review.

**Verified evidence**

- `source-manifest.json`: independently recomputed SHA-256 values match all 12 listed source and plan files. `evidence-manifest.json`: hashes match the final test log, execution record, and source manifest.
- `execution.md` records the exact offline Maven command with JDK 25 selected for that process. `maven-focused-tests.txt` ends with exit 0 and 7 tests, 0 failures, errors, or skips. The two PowerShell/JDK 17 setup failures and the intermediate test-harness failure are distinguished from that final pass.
- Source inspection confirms GraphQL discovery, detail processing, and BNM calls use `CatalogHttpClient`; configuration supplies one shared `GlobalRequestLimiter`. The rate configuration computes a 300 ms floor for 200 requests/min and preserves stricter intervals.
- Focused tests use `MockRestServiceServer` bound to `RestClient.Builder`; they use no listener, socket, live HTTP, database, or backend runtime. Retry delays are injected; the aggregate spacing test waits against the real limiter.
- Tests cover bounded retries and retry counters, Retry-After delta seconds and HTTP-date, anti-bot immediate stop, and aggregate spacing including a retry. The production permit fix releases only if acquisition succeeded.
- `docs/acceptance.md` leaves NFR-001, OWN-025, and REQ-004 `Неподтверждено`; the plan remains `READY_FOR_INDEPENDENT_REVIEW`. The state records P-01 as `IN_PROGRESS`.

**Finding GR-001-P01-HTTP-01 — interrupted-waiter regression assertion can miss permit over-release.**

Source: `backend/src/test/java/com/project/scrapping999/http/GlobalRequestLimiterTest.java`, `interruptedWaiterDoesNotReleaseAnotherThreadsPermit()`. After starting two contenders, the test waits only until the `entered` latch changes from 2 to 1, then immediately asserts it equals 1 and checks `maximumConcurrent`. If an over-released semaphore lets the second contender enter, that thread may simply not be scheduled before the assertion. The test can therefore pass without reliably proving that the second contender remains blocked while the first holds the permit. The recorded pass is not sufficient evidence for this mandatory concurrency invariant.

**Recheck:** make the test coordinate both contender starts and verify the second cannot enter while the first holds its permit (or otherwise wait deterministically for the second’s blocked state); preserve the regression test and rerun the exact offline Java 25 command recorded in `docs/evidence/p01-http-limiter-2026-11-03/execution.md`, updating the final log and manifest.

All other reviewed package evidence is consistent with the scoped plan. The interrupted-waiter gate remains unproven pending that recheck.
