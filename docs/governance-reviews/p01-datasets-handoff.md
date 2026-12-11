# P-01 experimental datasets writer handoff

Status: PREPARED / RUNTIME NOT RUN / NOT ACCEPTED. Date: 2026-10-30. Writer: named `milestone_executor`, delegated by Coordinator. No reviewer or subagent was invoked by this writer. No acceptance or milestone completion is asserted.

Scope: [approved package plan](../p01-datasets-reproducibility-plan.md), [contract/design](../P01_EXPERIMENTAL_DATASETS.md); REQ-004/005/008/012, OWN-002/015/018/023, NFR-002/003, SC-002/003/009. Owner window/reused-history/retain-all decisions and canonical baseline were read; `scope-guard` / `smoke-verification` were applied. No ML training/window threshold/production publish or mutable feature-store work was added.

## Changes and provenance

- New `ExperimentalDatasetService`, `ExperimentalDatasetCodec`, `ExperimentalDatasetController`; additive V21 only. Legacy DatasetProfileService, V20 and previous product implementations remain untouched.
- Three new pure test classes; new `FixtureExperimentalDatasetScenario` appended after all previous scenarios in the existing ingestion test. Existing support expects 21 applied migrations instead of 20. No prior assertion removed. Same two runtime suites, same owned ingest/cleanup schemas, same 15 safety cases, same 30-second body and 300-second overall budget.
- Separate retained tables, immutable payload-only source selection, inclusive explicit observedFrom/asOf, ALL_OBSERVATIONS, latest dated audit cutoff, segment/basis labels, stable version/lineage IDs, canonical exact-decimal UTF-8 export/hash, rowCount/criteria/queryId metadata, capability auth on every route, server allowlist pagination/NULLS LAST. Resource guards reject >10,000 candidates entirely, statement10s/transaction30s. No WorkingDB migration was applied.
- [Initial dirty status](../evidence/p01-datasets-2026-10-30/initial-dirty-status.txt) and [stat](../evidence/p01-datasets-2026-10-30/initial-dirty-stat.txt) were captured before edits. They are not initial content hashes. [Original runtime contract](../evidence/p01-datasets-2026-10-30/fixture-contract-before.json) was copied before refreshing its pins and retains exact preexisting backend input digests from the preceding package. Automated comparison in [preparation checks](../evidence/p01-datasets-2026-10-30/preparation-checks.json) finds exactly the two existing backend fixture files above changed plus eight new backend inputs. Existing source/evidence from prior packages was preserved.
- Canonical state/acceptance/changelog are Coordinator-owned and were not changed by writer. New docs/evidence and this handoff are writer-owned. No commit/push, download, Docker call, backend/DB process, listener, live scraping or runtime command was executed.

## Actual offline evidence

[Preparation checks](../evidence/p01-datasets-2026-10-30/preparation-checks.json), [final pure log](../evidence/p01-datasets-2026-10-30/pure-tests-final.log), copied exact eight JUnit XML suites in the same directory:

- Offline initial compile: exit0,15.657s.
- Selected pure tests: **34 executed,0failures,0errors,0skips**, exit0,19.895s. Includes 10 new dataset tests, existing identity/FX/admin cases and15safety cases. Earlier30-test successful log is retained; counts are not additive.
- One intermediate fixture-only compilation failure (`JsonNode.findValuesAsText` unavailable) is retained in `pure-tests-compile-failure.log`; replaced by explicit iteration, later compile/tests passed.
- Final fixture-only old-API/sort assertions were added after the34-test run; `compile-final.log` records compilation of the exact final fixture source. Those assertions are NOT RUN until approved runtime.
- Python guard tests: **13 executed/0failures/errors/skips**, exit0 (`python-guards.log`).
- Offline preflight: exit0 / READY_FOR_SAFETY_REVIEW,204pinned inputs, no unavailable prerequisites, runtime_executed=false (`preflight.json`). This is readiness for review only.

Exact pure command from `backend` (JDK25 and cached executable, no dependency download):

```powershell
$env:JAVA_HOME='C:/Program Files/Microsoft/jdk-25.0.4.7-hotspot'
& 'C:/Users/alexc/.m2/wrapper/dists/apache-maven-3.9.16-bin/5grr65jo27hi51sujmtcldfovl/apache-maven-3.9.16/bin/mvn.cmd' -o -B '-Dtest=ExperimentalDatasetCodecTest,ExperimentalDatasetServiceTest,ExperimentalDatasetAuthorizationTest,ListingReviewAuthorizationTest,ListingReuseReviewServiceTest,ListingVersionServiceTest,ListingFxProvenanceTest,SmokeSafetyConfigurationTest' -DfailIfNoTests=true '-DargLine=-javaagent:C:/Users/alexc/.m2/repository/org/mockito/mockito-core/5.23.0/mockito-core-5.23.0.jar' test
# Final compilation only, after fixture assertions were refined:
& 'C:/Users/alexc/.m2/wrapper/dists/apache-maven-3.9.16-bin/5grr65jo27hi51sujmtcldfovl/apache-maven-3.9.16/bin/mvn.cmd' -o -B -DskipTests test-compile
```

From root:

```powershell
& D:/Miniconda3/python.exe -B scripts/smoke_preflight.py --spec scripts/smoke/fixture-contract.json --offline
# Workspace TEMP/TMP and PYTHONIOENCODING=utf-8 used, as existing testing policy specifies:
& D:/Miniconda3/python.exe -B -m unittest discover -s scripts/tests -p test_smoke_preflight.py -v
```

## Independent safety/runtime/result gates

Current [fixture contract](../../scripts/smoke/fixture-contract.json) SHA256: `a82cd524523066e2a4746cdd19a251207b4625072770dbbdb28cc326b1323427`. The previous runtime grant is invalid for this snapshot. Writer stops mutations after the final evidence manifest.

Coordinator must obtain a fresh independent safety review of exact sources/contract, then create its own exact grant before executing the existing launcher. The launcher still uses pinned owned local cached containers, network none, pre-Flyway identity/schema checks, exact TLS allowlist and scheduler removal; no lifecycle/cleanup guard was widened. A future approved run should execute15safety+2main tests, all previous retention/version/availability/HTTP/queue/checkpoint assertions and the new dataset scenario. The previous ingest body lasted16.099s; added prepared SQL/API assertions have no measured runtime yet. If30s is exceeded, retain failure and design a separately reviewed bounded case; do not increase deadlines silently.

New runtime assertions require six segments, before/inside/exact-boundary/after observations, late decision rejection, pending/UNSURE/superseded/legacy/unknown conversion rejection, current pending not excluding prior resolved observations, removed historical included/public analog excluded, SAME/DIFFERENT groups, immutable prices/FX, rowCount/contentHash/queryId, unchanged old SQL rows and old GET examples, unchanged bytes/hash after source/review mutation, empty freeze, immutable tables/audit/completed membership, unauthorized freeze/examples/export and authorized request validation/export/pagination/sort. Resource overflow is proven by pure service mock (no writes), not by creating10,001DB fixtures.

After approved runtime, a fresh independent result/code review must assess actual outcomes and limitations. Cross-source physical duplicates/splits/calibration/ML quality, final OP-03 origin/window, all other P-01 carried regression/UI/OPEN gates and complete47acceptance remain OPEN. This package alone does not satisfy the P-01 Exit Gate.
