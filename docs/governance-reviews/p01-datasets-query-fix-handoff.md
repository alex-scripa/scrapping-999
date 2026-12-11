# P-01 dataset fixture query correction

Status: **READY_FOR_RE_REVIEW**, writer frozen. Correction follows Coordinator's actual-runtime finding; `reviewer-corrections` applied. No package acceptance or runtime success is asserted.

| Finding ID | Confirmed? | Files | Test result | Evidence | Remaining |
|---|---|---|---|---|---|
| P01-DATASET-FIXTURE-QUERY-01 | Yes: old helper requested size200, existing listing API permits1–100; unfiltered search also intentionally permits retained inactive listings | Only FixtureExperimentalDatasetScenario.java and its contract pin | Exact final fixture compiled offline, exit0; offline preflight READY_FOR_SAFETY_REVIEW/204inputs, exit0; runtime after correction NOT RUN | [Failure extract](../evidence/p01-datasets-query-fix-2026-10-30/confirmed-failure.txt), [checks](../evidence/p01-datasets-query-fix-2026-10-30/preparation-checks.json), [preflight](../evidence/p01-datasets-query-fix-2026-10-30/preflight.json) | Fresh independent safety review, new exact Coordinator grant, bounded runtime, independent result review |

Source diagnosis: `PropertyListingQueryService.MAX_PAGE_SIZE=100` and `validate()` reject200. Search adds active availability only for explicit `isActive=true`; its retained-data research mode is broader. The production API is unchanged. Helper now calls `/api/v1/listings?isActive=true&q=ds-&page=0&size=100`. The namespace filter isolates the six synthetic dataset listings. The assertion additionally requires exactly the four eligible IDs and still explicitly excludes the pending `ds-APARTMENT-SALE` and removed `ds-APARTMENT-RENT_MONTHLY`. This prevents an empty/unrelated page from satisfying exclusion assertions.

Actual prior run [smoke-20261030T181910Z-93137d18](../evidence/smoke-20261030T181910Z-93137d18/result.json) is retained verbatim: exit1, ingestion failure before dataset freeze SQL,57.2925432s overall,teardown_errors=[]. Coordinator reported its owned-container label postcheck empty; writer did not query Docker. Its failure is not reclassified as PASS. All prior review reports/manifests remain unchanged.

The new evidence directory contains an exact pre-edit helper copy and original contract. Their matching hash proves before provenance: helper `e4cd1c0b254394673bd86ff191445c275953ba443deea36809a29f3485e1460f`. The corrected helper is `d13b06449536a202bd29393a02c13dd7360d2e4254f5f0f34509a28cb021b6d8`. Automated comparison confirms this is the only changed pinned source file; all production services/migrations/pure tests, previous scenarios, lifecycle/identity/TLS/cleanup guards, test selection and deadlines remain unchanged.

Old contract SHA256: `a82cd524523066e2a4746cdd19a251207b4625072770dbbdb28cc326b1323427`.

New exact contract SHA256: **`fac9dbb83754123c5abfbc0d3a202367ef9f3da6477d488281f078c389792930`**. The preceding execution grant is invalid for these changed bytes. No backend/DB/Docker/listener/runtime, downloads, commit or push was executed during this correction. Canonical state/acceptance/changelog remain Coordinator-owned.

Actual command from `backend`:

```powershell
$env:JAVA_HOME='C:/Program Files/Microsoft/jdk-25.0.4.7-hotspot'
& 'C:/Users/alexc/.m2/wrapper/dists/apache-maven-3.9.16-bin/5grr65jo27hi51sujmtcldfovl/apache-maven-3.9.16/bin/mvn.cmd' -o -B -DskipTests test-compile
```

[Compile log](../evidence/p01-datasets-query-fix-2026-10-30/compile-final.log): exit0. From root, `D:/Miniconda3/python.exe -B scripts/smoke_preflight.py --spec scripts/smoke/fixture-contract.json --offline`: exit0. Unchanged34Java/13Python pure checks were not repeated and are not claimed as new executed evidence. Current SQL/API behavior remains unverified until approved runtime reaches the dataset scenario successfully. Writer stops mutations after the new output manifest.
