RESULT=VERIFIED_DATASETS_REPRODUCIBILITY_PACKAGE  
VERDICT: PASS — scoped experimental datasets/reproducibility package only.

Independent read-only review covered AGENTS/policy, goals, requirements/specification/plan/state/acceptance/testing, package scope/design, owner training-window/reuse/retention/execution decisions, production and fixture sources, manifests, authorization, V20/V21, actual XML and lifecycle events. No files edited; no Docker, Maven, backend, DB or network execution.

**GR-001 — No blocking package finding.**

- **Source:** `ExperimentalDatasetService`, `ExperimentalDatasetCodec`, `ExperimentalDatasetController`, V21, `FixtureExperimentalDatasetScenario`, both writer handoffs and actual run `docs/evidence/smoke-20261030T182355Z-58f9c873`.
- **Command:** independent Python byte/hash/contract-delta/XML/event checks; offline preflight; governance `--check`.
- **Result:** exact reviewed sources and successful executed evidence support the scoped behavior described below.
- **Recheck:** final hash checks again found zero mismatches across all204 contract inputs and all871 run-input files.

Exact identity:

- HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`, existing dirty workspace.
- Contract SHA256 `fac9dbb83754123c5abfbc0d3a202367ef9f3da6477d488281f078c389792930`.
- Run-input manifest SHA256 independently recomputed as `cb36cc239c1064ddb55b06e2da4f93c56993dfb3a57c160f299b497f56a53d19`.
- Grant SHA256 `9807f8f746f87f778446797be09779f67fbea1510668fb5c603b2a21bfeb5ba3`.
- All14 output-manifest entries match retained artifact bytes.

The original contract grew196→204 pins: exactly eight added inputs and two changed existing fixture files. Production `DatasetProfileService`, V20, prior scenario sources, lifecycle guards and deadlines retain their preceding pins. Only the package scope description changed outside the original pin map. Correction204→204 changes exactly one source pin; fields outside `files` are identical. The full retained helper diff changes only the listing request to `isActive=true&q=ds-&page=0&size=100` and adds exact membership of four eligible IDs.

**P01-DATASET-FIXTURE-QUERY-01: CLOSED.** The first actual run remains FAIL, not reclassified. Its size200 request failed before freeze. The corrected run reaches freeze and completes its assertions.

Actual successful run:

- exit0;80.759367s overall, below unchanged300s limit.
-15 safety +2 main tests;0failures/errors/skips.
- Ingestion testcase24.988s, below unchanged30s body limit; cleanup3.595s.
- XML records successful V21 migration and all previous HTTP/FX/version/availability/queue/checkpoint markers plus `FIXTURE_EXPERIMENTAL_DATASETS`.
- Events substantiate network-none runner, namespace-sharing disposable PostgreSQL/tmpfs, ownership inspections and successful removal of both exact owned container IDs; `teardown_errors=[]`. Two early `pg_isready` exit2 results are readiness polling before successful startup.
- Coordinator's empty Docker-label postcheck was reported separately; I did not rerun Docker.

Source and assertion meaning support:

- Fifteen synthetic versions, thirteen within inclusive bounds, eight admitted observations spanning all six apartment/house × sale/monthly/daily segments.
- Observation bounds and dated audit cutoff reject future observations and future manual admission. Pending/UNSURE, superseded, legacy and unknown-conversion cases fail closed.
- Selection reads immutable observation payloads and review audit, without mutable current-feature/current-price joins. Previously eligible history survives current pending/inactive states.
- Retired historical observations enter the experimental dataset while the namespaced active-listing API returns exactly four eligible records.
- SAME shares lineage; DIFFERENT separates lineage. Persisted observations retain associated asking price, subtype period/basis and exact FX facts/dates.
- Stored canonical export/hash survives current-source and later-review mutations. Repeated freeze with the tested criteria produces identical bytes/hash; empty freeze works.
- Existing frozen SQL rows and old profile examples GET remain equal.
- Actual SQL attempts exercise refusal of dataset update, row deletion, post-completion membership insertion and review-audit update. V21 also protects the corresponding update/delete operations through triggers.
- Capability authorization guards all three routes; successful authenticated freeze/export/examples and invalid requests are exercised.
- Pagination/default descending order, server allowlist, stable version-ID ties and NULLS LAST are implemented. Runtime exercises pagination/ties; pure tests verify both-direction NULLS LAST SQL. New sortable columns are NOT NULL.

Retained pure XML independently totals34tests/0failures/errors/skips, including10new dataset tests; Python evidence records13guard tests. These were inspected, not rerun. Independent offline preflight returned exit0,204inputs, errors/unavailable empty; governance `--check` returned exit0,47requirements consistent.

The10,000-candidate rejection is proven by a pure mock test, not a10,000-row database load. Statement10s/transaction30s settings are implemented; no load-performance claim follows.

AR-002 is addressed only for experimental historical/rental frozen selection and reproducibility. OWN-002 production coverage, OWN-015 final training admission/window and OWN-018 training/evaluation/promotion remain incomplete. Cross-source physical duplicate isolation, splits, calibration, model quality and OP-03 window/origin remain OPEN; three months was not selected.

P-01 remains IN_PROGRESS. This verdict does not complete P-01, authorize workingDB/deployment/training, or change any of the47acceptance statuses.
