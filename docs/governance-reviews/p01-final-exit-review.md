# P-01 independent Exit Gate review

**Verdict: FAIL (REJECT).** P-01 remains `IN_PROGRESS`; the milestone Exit Gate is not passed. This is a scoped milestone verdict, not a change to the owner-facing acceptance matrix.

**Review scope:** exact `HEAD` `623f3d494d864e529a3f032c93646ecfe3ef37e5`, the current P-01 crosswalk of 22 IDs, canonical goals/requirements/specification/plan/acceptance/state, implementation and test changes, run artifacts, and prior scoped reviews. I made no repository edits and did not execute product tests.

## Snapshot and evidence checks

The requested current SHA-256 values match for `PROJECT_STATE.md`, `docs/acceptance.md`, the criterion crosswalk, execution record, handoff, residual checklist, R8 contract, and R8 result. The R8 contract hash matches the exact runtime grant. `HEAD` also matches the run’s recorded HEAD.

R8 records exit 0, 15 safety tests and 3 fixture tests, with zero failures, errors, skips, or teardown errors. Its JUnit and event artifacts substantiate the bounded async failure/cancellation, persisted counters/events, source/history preservation, and invalid-query assertions. The earlier R7 failure and initial R8 Docker-access failure are retained and not counted as passes.

The current governance/evidence docs differ from five hashes in R8’s input snapshot, consistent with those records being updated after the run. The review found no basis to treat R8 as having run against the current *documentation* snapshot; its result does record the exact code-run inputs and contract. R8 container removal is recorded in events, but I found no R8 standalone Docker label postcheck artifact. This is a provenance refinement, not the primary reason for rejection.

The current worktree is broadly modified and untracked relative to the sole initial commit. The bounded runtime’s pinned input record is therefore relevant; `HEAD` alone does not describe the product code snapshot.

## GR-001 findings

1. **Blocking — REQ-007 UI states remain NOT RUN.**  
   **Source:** `requirements.md` REQ-007; `implementation-plan.md` P-01 verification and Exit Gate; `criterion-crosswalk.md` REQ-007; `ui-check-attempt.md`.  
   **Evidence/result:** backend/API and table checks exist, but the recorded UI attempt says no browser page state or screenshot was obtained. The crosswalk explicitly leaves rendered EDA/quality normal, empty, and error states unexecuted.  
   **Why it blocks:** the mapped REQ-007 criterion includes usable normal/empty/error UI states, and P-01 requires every linked observable criterion and carried check to be confirmed.  
   **Recheck:** execute the existing UI fixture in a browser session with access; preserve results for all three states and verify rendered behavior.

2. **Blocking evidence gap — REQ-010 importer-to-feature path is not demonstrated end to end.**  
   **Source:** `requirements.md` REQ-010; `criterion-crosswalk.md` REQ-010; `residual-checklist.md` REQ-010.  
   **Evidence/result:** the OSM importer transaction has a scoped PASS review for parsing/import traceability, empty-input rejection, and deterministic repeat import. Separate R5/R6 fixtures cover version-aware geo features and map results. The crosswalk itself says imported-POI-to-feature linkage remains split between these checks.  
   **Why it blocks:** the mapped criterion combines local POI import with version-aware comparable features; the evidence does not show that imported rows are consumed by the feature path.  
   **Recheck:** run a bounded fixture using imported POIs as the input to feature calculation and verify persisted version-aware feature output, or provide source-backed evidence that the accepted criterion does not require this linkage.

3. **Evidence refinement — R8 Docker postcheck claim lacks a saved transcript.**  
   **Source:** `PROJECT_STATE.md` claims an empty exact ownership-label postcheck; the R8 run directory contains `events.json`, `owned-resources.json`, and `result.json`, but no R8 postcheck sidecar.  
   **Evidence/result:** events show inspection/removal of the owned runner and PostgreSQL containers and the result has no teardown errors; the separate claimed empty-label query is not reproducible from a saved artifact.  
   **Recheck:** retain the exact read-only label query and empty output alongside the R8 result if that postcheck is required as a separate cleanup proof.

## Criterion dispositions

“PASS” below means the finite P-01 evidence is supported within its stated bounds; it does **not** set an owner acceptance status to complete.

| ID | Disposition | Review |
|---|---|---|
| REQ-001 | PASS | GraphQL/canonical URL and malformed-response checks, plus discovery checkpoint/error fixture evidence are recorded. |
| REQ-002 | PASS | Duplicate upsert, terminal state, competing lease/owner and rollback evidence is recorded in the scoped queue/scheduler package. |
| REQ-003 | PASS | Detail parsing, offer classification, invalid source cases and persistence behavior have offline and isolated fixture evidence. |
| REQ-004 | PASS | BNM dated-rate/failure tests and R6 persisted effective-date assertion support the bounded criterion. |
| REQ-005 | PASS | Version-history/reuse, source-vs-FX, pending exclusion and review outcomes have scoped independent review; detection thresholds remain outside P-01. |
| REQ-006 | PASS | R8 result/JUnit covers HTTP start, failed and cancelled jobs, terminal status/counters, idempotent cancellation and source/history preservation. |
| REQ-007 | **FAIL — NOT RUN** | Backend/table evidence exists; rendered EDA/quality normal, empty and error states remain unexecuted. |
| REQ-008 | PASS | Rebuild stability, duplicate keys, source/history preservation and frozen profile evidence are recorded in scoped runs/reviews. |
| REQ-009 | PASS | Queue ownership/recovery and segment checkpoint restart/overlap scenarios have scoped independent review; recurring wall-clock scheduling is not claimed. |
| REQ-010 | **INSUFFICIENT EVIDENCE** | Import and versioned feature/map evidence exist separately; imported-POI-to-feature linkage is explicitly unresolved. |
| REQ-011 | PASS | Spaced 404, network failure and restoration fixture evidence has an independent scoped review. |
| REQ-012 | PASS | Frozen historical/rental dataset selection and replay/hash evidence has scoped review; model leakage and quality gates remain later-stage work. |
| NFR-001 | PASS | Shared limiter, retry bounds, `Retry-After`, anti-bot stop and wiring regression have focused executed evidence. |
| NFR-002 | PASS WITH FINDINGS | Canary redaction is tested across specified ingestion/error paths; free-text seller/location coverage and mutation of old records are not established by this bounded evidence. |
| NFR-003 | PASS | Analytical rebuild checks compare source rows and history before/after and show no destructive cleaning in the tested scenarios. |
| NFR-004 | PASS | Four server-paginated endpoints, NULL ordering, allowlists and 14-table keyboard/default/direction package evidence have scoped independent reviews. |
| OWN-002 | PASS | Sale/monthly/daily and apartment/house segment distinctions are represented in transition and dataset fixtures; no population-wide coverage claim is made. |
| OWN-015 | PASS | Retained historical data and parameterized historical selection are evidenced; active analog exclusion is covered by bounded availability fixtures. |
| OWN-016 | PASS | First404, spaced confirmation, restoration and network-error distinctions have scoped API/fixture evidence. |
| OWN-017 | PASS | SAME/DIFFERENT/UNSURE and pending exclusion have version-history/admin workflow evidence; precision thresholds remain open. |
| OWN-023 | PASS | Retain-all policy correction, no age deletion and historical access have scoped retention evidence; future model artifacts are not part of this stage. |
| OWN-025 | PASS | The shared HTTP ceiling is exercised by focused limiter evidence across the routed clients/retries. |

**Exit decision:** REQ-007 is a mandatory criterion with a recorded NOT RUN, so P-01 cannot close. REQ-010 also needs the stated linkage gap resolved or independently shown to be outside its accepted criterion. Keep the milestone in `READY_FOR_REVIEW`/`IN_PROGRESS` and leave `docs/acceptance.md` unchanged pending correction and fresh independent review.