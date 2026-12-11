SAFETY_VERDICT=APPROVED_FOR_STAGED_EXECUTION

Independent read-only delta review. No blocking EV-001 finding identified. Corrected dataset runtime remains **NOT RUN**; SQL/API outcomes and package acceptance remain **UNVERIFIED**.

Reviewed revision: HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`, existing dirty workspace.

Exact identity:

- Before contract SHA256: `a82cd524523066e2a4746cdd19a251207b4625072770dbbdb28cc326b1323427`.
- Current contract SHA256: `fac9dbb83754123c5abfbc0d3a202367ef9f3da6477d488281f078c389792930`.
- Both contracts contain204 pins. Exactly one pin changed: `backend/src/test/java/com/project/scrapping999/smoke/FixtureExperimentalDatasetScenario.java`.
- Helper before SHA256: `e4cd1c0b254394673bd86ff191445c275953ba443deea36809a29f3485e1460f`.
- Helper current SHA256: `d13b06449536a202bd29393a02c13dd7360d2e4254f5f0f34509a28cb021b6d8`.

Independent byte/hash comparison found all204 current inputs and all nine writer-manifest entries matching; final manifest recheck also found zero mismatches. Retained helper bytes reproduce the old pin exactly. Contract fields outside `files` are unchanged.

The complete helper diff changes only the legacy request to `/api/v1/listings?isActive=true&q=ds-&page=0&size=100` and adds exact membership of four eligible source IDs. Existing explicit pending/retired exclusions remain. The six source IDs derive from APARTMENT/HOUSE × SALE/RENT_MONTHLY/RENT_DAILY; APARTMENT-SALE is pending and APARTMENT-RENT_MONTHLY retired. Production source confirms maximum size100, explicit active filtering and `q` matching source IDs. All production, migrations, prior scenarios, pure tests, lifecycle and guard bytes match the previously reviewed contract. Production was not changed to accommodate the fixture.

Commands actually executed:

- `D:/Miniconda3/python.exe -B scripts/smoke_preflight.py --spec scripts/smoke/fixture-contract.json --offline` — **exit0**, `READY_FOR_SAFETY_REVIEW`,204files, errors=[], unavailable=[], runtime_executed=false.
- `D:/Miniconda3/python.exe -B scripts/update_progress_artifacts.py --check` — **exit0**, `Governance consistency PASS: 47 requirements`; this verifies consistency only.
- Read-only Python hash/diff/XML checks — **exit0**, results above.
- Git/source/evidence reads completed. An initial login-shell profile emitted a conda startup ERROR; subsequent commands used `login=false`. One exploratory combined read returned **exit1** because guessed `scripts/fixture_smoke_guard.py` is absent; actual guard/lifecycle sources were subsequently inspected with exit0. This was no referenced-evidence defect.

Retained compile log reports45 test sources compiled, `BUILD SUCCESS`,4.649s; preparation metadata records exit0. Maven was **not rerun**.

Prior runtime `smoke-20261030T181910Z-93137d18` remains **FAIL**: result exit1,57.2925432s,teardown_errors=[]. XML confirms15 safety cases passed, cleanup passed, ingestion failed HTTP400 at helper line57 before freeze. Its result SHA256 matches `01cee39ab68afbc61908115c5cc95046039fcdeb01165a7aac1714645fac3766`.

Actual correction evidence files: `compile-final.log`, `confirmed-failure.txt`, `fixture-contract-before.json`, `FixtureExperimentalDatasetScenario.before.java.txt`, `preflight.json`, `preparation-checks.json`, `writer-output-manifest.json`.

Reuse the previous safety boundary only for a fresh exact-contract Coordinator grant: unchanged two main tests plus15 safety cases;30s body/300s overall; network-none runner; PG in exact runner namespace; tmpfs; no host ports/mounts/socket; TLS checks/negative probes/exact allowlist; pre-Flyway identity/sentinel/schema checks; scheduler removal; ownership-checked teardown. Preserve failures and require independent result review.

No Docker, Maven, backend, DB or network execution occurred in this review. No full P-01,47-requirement acceptance, deployment or ML approval is granted.
