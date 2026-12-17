# P-01 Independent Exit Gate Re-review

**VERDICT: PASS_WITH_FINDINGS.** The P-01 Exit Gate can close at the approved stabilization scope. I found no mandatory P-01 check that is failed, unrun, or missing evidence. I made no edits and did not run product tests. `docs/acceptance.md` remains unchanged; its 47 entries are still unconfirmed. `PROJECT_STATE.md` still says P-01 is `IN_PROGRESS` pending this review, so the coordinator must record the verdict.

## Snapshot and checks

The repository is at `HEAD 623f3d494d864e529a3f032c93646ecfe3ef37e5`. All supplied snapshot hashes match, including `PROJECT_STATE.md`, requirements, acceptance, crosswalk, execution record, handoff, residual checklist, R9 contract/result, importer rows, and UI screenshot manifest.

`D:/Miniconda3/python.exe -B scripts/update_progress_artifacts.py --check` returned **PASS: 47 requirements**. I visually inspected all six UI screenshots. R9 records 15 safety and 3 fixture tests, with zero failures, errors, skips, or teardown errors; its saved exact-label cleanup postcheck has exit 0 and empty output.

## GR-001 findings

1. **REQ-007 rendered UI states — RESOLVED.**  
   **Source:** `requirements.md` REQ-007; the P-01 crosswalk and previous review’s GR-001 finding.  
   **Evidence/result:** `ui-render-check.md` and `ui-render-manifest.json` cover EDA and quality in normal, empty, and error states. The six screenshots show populated views, explicit empty-state messages, and error panels with retry actions. Frontend tests report 3/3 passing; `vue-tsc -b && vite build` succeeds.  
   **Limit:** the UI was rendered against a loopback synthetic API. This verifies rendered states, not backend/UI integration. That matches the bounded claim in the report.  
   **Recheck:** the visual evidence, screenshot hashes, test log, and build log are present under `docs/evidence/p01-integrated-stabilization/`.

2. **REQ-010 importer-to-feature evidence — RESOLVED, with a cross-run boundary.**  
   **Source:** `requirements.md` REQ-010; R9 contract; `FixtureGeoModelScenario.java`; importer output and R9 run artifacts.  
   **Evidence/result:** the production importer exported three database-read POI rows. The R9 contract pins that export and the test resource; their parsed JSON objects are equal, and both link to the pinned `sample.osm` SHA `fb5c233affa215e9d000816fa5e24f697c5f1b57402d60947e7a23caf109ce37`. R9 loads those rows into its disposable fixture DB, invokes production `GeoModelFeatureService.rebuild()`, and asserts the dataset hash, version-aware comparables, POI counts/distances, map results, and repeatability. R9’s JUnit output records `actualImporterRows=true`.  
   **Limit:** importer and feature service ran in separate disposable DB executions; this is a hash-pinned, artifact-mediated chain, not one process or one DB transaction. The exported JSON and test resource have different byte hashes because their formatting differs, but their parsed objects match and both files are separately pinned by R9.  
   **Recheck:** `p01-geo-db-c57.../imported-pois.json`, `backend/src/test/resources/smoke/osm-import-output.json`, R9 `input-snapshot.json`, `result.json`, JUnit, and `r9-container-postcheck.json` support this linkage.

3. **R8 exact-label cleanup transcript — RESOLVED.**  
   **Source:** previous review GR-001 finding and `r8-container-postcheck.json`.  
   **Evidence/result:** saved exact-label Docker query exited 0 and returned an empty output array. R9 has its own equivalent empty-label postcheck.  
   **Recheck:** read the two postcheck sidecars under `docs/evidence/p01-integrated-stabilization/`.

## Criterion dispositions

All dispositions below concern the finite, approved P-01 scope. They do not change owner acceptance statuses.

| ID | Disposition | Basis |
|---|---|---|
| REQ-001 | PASS | GraphQL/canonical URL and malformed-response checks; discovery error/checkpoint and queue restart evidence. |
| REQ-002 | PASS | Disposable queue scenarios cover duplicate upserts, terminal outcomes, competing claims, lease recovery, and rollback. |
| REQ-003 | PASS | Actual ingestion plus parser, offer-classification, validation, and malformed-source fixtures. |
| REQ-004 | PASS | BNM rate/date and failure tests plus persisted effective-date assertion in R6. |
| REQ-005 | PASS | Version history, FX-only changes, pending exclusion, manual review outcomes, and frozen export replay have scoped evidence. |
| REQ-006 | PASS | R8 covers HTTP job start, failed and cancelled jobs, persisted counters/events, cancellation idempotence, and source/history preservation. |
| REQ-007 | PASS | Server-side table/API checks and six rendered EDA/quality states; UI evidence is synthetic-API-only. |
| REQ-008 | PASS | Rebuild stability, duplicate keys, pending exclusion, profile generation, and source/history preservation. |
| REQ-009 | PASS | Independently reviewed queue ownership/recovery and checkpoint restart/overlap evidence; real-clock recurring operation is not claimed. |
| REQ-010 | PASS | Actual importer export is artifact-linked to R9’s version-aware feature and map checks; separate-run limitation recorded above. |
| REQ-011 | PASS | Independently reviewed 404 spacing, network error, restoration, and history preservation fixtures. |
| REQ-012 | PASS | Historical/rental dataset selection, replay, and export hash are independently reviewed; model-quality gates remain later work. |
| NFR-001 | PASS | Shared limiter, bounded retry, `Retry-After`, anti-bot stop, and wiring regression evidence. |
| NFR-002 | PASS WITH FINDINGS | Contact-pattern canaries cover scoped ingestion/error paths; free-text seller/location and mutation of old records are not established by this evidence. |
| NFR-003 | PASS | Rebuild scenarios compare source rows and history before/after and show preservation. |
| NFR-004 | PASS | Table inventory, keyboard/default/direction checks, and four endpoint pagination/NULL ordering evidence. |
| OWN-002 | PASS | Apartment/house and sale/monthly/daily distinctions appear in transition and dataset fixtures; no population-wide coverage claim. |
| OWN-015 | PASS | Retention and parameterized historical selection are evidenced; final training window remains P-02. |
| OWN-016 | PASS | First404, spaced confirmation, restoration, and network-error distinctions have scoped evidence. |
| OWN-017 | PASS | SAME/DIFFERENT/UNSURE review paths, stale decisions, and pending exclusion are evidenced. |
| OWN-023 | PASS | Retain-all, historical access, and no-age-purge behavior have scoped evidence. |
| OWN-025 | PASS | Shared external HTTP ceiling and retry routing have focused evidence. |

## Remaining finding

**NFR-002 coverage is bounded.** The P-01 canary evidence establishes recognized contact-pattern sanitation in tested paths; it does not establish handling of all free-text seller/location content or rewriting historical records. The residual checklist records this limit, and I found no accepted P-01 criterion requiring historical mutation. This finding does not block this milestone verdict; it must not be represented as broader privacy acceptance.

**Exit decision:** PASS_WITH_FINDINGS. P-01’s approved Exit Gate can close after the coordinator records this verdict. Keep the 47 acceptance statuses unchanged and retain the synthetic-UI and artifact-mediated R9 limitations in the milestone record.