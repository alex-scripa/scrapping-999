**VERDICT: PASS for the bounded R3 runtime. INSUFFICIENT_EVIDENCE for P-01 closure.**

Read-only review; no runtime or file edits.

Verified [R3 result](D:/project/scrapping-999/docs/evidence/smoke-20261103T210600Z-d3caac41/result.json), [contract](D:/project/scrapping-999/scripts/smoke/p01-integrated-fixture-contract-r3.json), and matching [grant](D:/project/scrapping-999/docs/evidence/p01-integrated-stabilization/isolated-runtime-grant-r3.json):

- All **208 contract pins**, **1,088 input-snapshot hashes**, and **16 output-manifest hashes** match. Independently recomputed canonical input digest: `5f6b9dfb63959435be5fd4b1a2f9aa1a9a5b24cea8d68939d38a1885c04868dc`.
- Contract SHA `96a1db3dcc4462aca622b65a05b3f17f7c83bbedc9540ca0e8674ffc260a2690` and grant SHA match the recorded result.
- Surefire XML and recorded Maven output independently confirm **15 safety + 3 main tests**, zero failures/errors/skips, both builds successful. Exit `0`, duration **68.137 seconds**, `teardown_errors=[]`.
- Owned runner/PostgreSQL removals returned exit `0`. [Postcheck](D:/project/scrapping-999/docs/evidence/p01-integrated-stabilization/r3-container-postcheck.json) uses the exact owned token and records empty output.
- R2→R3 input changes are limited to `FixtureIngestionSmokeTest.java` and newly pinned `BnmFailureContractTest.java`. The latter is **not among R3’s selected tests**; its separate offline evidence must remain distinguished.

**GR-001 OPEN — REQ-006 complete asynchronous job contract.**  
Source: [executed assertions](D:/project/scrapping-999/backend/src/test/java/com/project/scrapping999/smoke/FixtureIngestionSmokeTest.java:102), [residual checklist](D:/project/scrapping-999/docs/evidence/p01-integrated-stabilization/residual-checklist.md).  
Command/result: recorded R3 execution passed one successful detail job, `RUNNING` return, terminal `SUCCESS`, expected counters, one stored run, four ordered unique events, cursor/limit behavior and terminal overview.  
Limit: start invokes the controller bean directly; HTTP POST/202 is untested. Failed/cancelled outcomes, remaining start entry points, live running API state and full stored-run/API counter reconciliation are unproven here.  
Recheck: exercise these remaining cases against controlled work, comparing stored rows/events with HTTP responses and expected counters.

**GR-001 OPEN — REQ-007 full listing/EDA/quality contract.**  
Source: [executed assertions](D:/project/scrapping-999/backend/src/test/java/com/project/scrapping999/smoke/FixtureIngestionSmokeTest.java:143).  
Command/result: R3 passed combined filters with matching/excluded results, facet total, EDA total and area exclusion, and read-only quality summary for one valid apartment sale listing.  
Limit: these checks precede mixed sale/rental fixtures. Invalid/missing-field populations, bad parameters, broader EDA aggregates, quality issues and normal/empty/error UI behavior remain unverified.  
Recheck: seed known mixed populations and assert calculated outputs, negative responses and corresponding visible UI states.

**GR-001 OPEN — REQ-008/NFR-003 analytical rebuild and preservation.**  
Source: [executed assertions](D:/project/scrapping-999/backend/src/test/java/com/project/scrapping999/smoke/FixtureIngestionSmokeTest.java:88), [R2 review](D:/project/scrapping-999/docs/governance-reviews/p01-integrated-r2-result-review.md).  
Command/result: R3 repeats one duplicate rebuild/profile generation and proves identical complete `property_listing` row projections.  
Limit: repeated rebuild stability, known candidate/noncandidate groups, derived-feature parity and preservation of source history tables are not established.  
Recheck: compare those outputs and history before/after repeated rebuilds; retain pending-review exclusion assertions.

**GR-001 OPEN — Remaining P-01 Exit Gate evidence.**  
Source: [mandatory Exit Gate](D:/project/scrapping-999/implementation-plan.md:45), [residual checklist](D:/project/scrapping-999/docs/evidence/p01-integrated-stabilization/residual-checklist.md).  
Result: R3 preserves prior guarded regression and adds useful bounded async/API evidence. It does not execute remaining discovery/detail negatives and pagination contracts, published-date semantics, local OSM integration, or resolve privacy coverage for legacy data, location fields and other logging paths.  
Recheck: complete the documented residual checks, reconcile carried evidence and obtain a fresh final milestone review.

P-01 must remain open; no requirement acceptance status or product completion is justified by this scoped PASS.
