# GR-001 correction — READY_FOR_ISOLATION_REVIEW

**Owner:** `/root/p01_ui_paging_correction_executor` (milestone_executor)  
**Finding:** [GR-001 in the independent UI tables review](p01-ui-tables-result-review.md)  
**Scope:** P-01, NFR-004 / SC-005 only.  
**Status:** Test and fixture preparation complete; **no backend/DB smoke run**; no claim that GR-001, NFR-004, or P-01 is closed/accepted.

## Change summary

- Added `FixtureTablePaginationSmokeTest`, selected as a third isolated JUnit suite. It starts a separate `tables` fixture database via `FixtureSmokeSupport`; existing ingestion method and its 30-second body budget were not extended.
- Expanded the pre-refresh test-only identity guard to accept only the exact case names `ingest`, `cleanup`, or `tables`; `FixtureSmokeSupport` checks the same case allowlist before starting its local TLS fixture listener. The runner creates a fresh `fixture_<random token>_tables` database and inserts its token/case sentinel before Spring/Flyway.
- The synthetic test seeds five records for each relevant endpoint. It queries actual API pages 0–2 at size 2 for listings, map-cell listings, discovery observations, and admin pending reviews. It asserts the endpoint's default ordering, ascending/descending title order across the full result, NULL-last on both directions, exact stable tie order, empty out-of-range page, and HTTP 400 for an invalid sort field.
- The harness contract is pinned to **205 inputs**, exact contract SHA-256 `31c6a5d6c61f43d61c2eb0184ae0b52f2df5c54a5797077d1ee7a739f5f9fd94`, pinned-input tree SHA-256 `bc3964e0f0291bdce4d167da9f56f818cdac115e408901c5ef992855ef9d56e3`.
- Existing overall/readiness/context/test-body/teardown limits remain exactly `300/120/120/30/30` seconds. No production API, backend main code, migration, dataset, acceptance, or state file changed.

## Checks performed before safety review

| Command | Result | Limit |
|---|---|---|
| `D:/Miniconda3/python.exe -B scripts/smoke_preflight.py --offline` | Exit 0, `READY_FOR_SAFETY_REVIEW`, errors=[], unavailable=[], runtime_executed=false, 205 pinned inputs | Offline hashes/contract only |
| `D:/Miniconda3/python.exe -B -m unittest scripts.tests.test_smoke_preflight -v` | Exit 0, 13 passed | Python harness guards only |

Full captured outputs are in [`preflight.log`](../evidence/p01-ui-table-paging-correction-2026-11-03/preflight.log) and [`guard-tests.log`](../evidence/p01-ui-table-paging-correction-2026-11-03/guard-tests.log). The expected `UNAVAILABLE: exact fresh safety review and Coordinator execution grant required` line is printed by the negative no-grant guard test; it did not run Docker and the unittest suite ended OK.

The new Java test was **not compiled or executed**. Docker, TLS listeners, Spring, backend API, PostgreSQL, working DB, external network/source, dependency installation, migrations, deployment and training were not used. Existing runner image/cache identities remain pinned as inputs; execution capability is not asserted by offline preflight.

## Required next review

A fresh independent `evidence_verifier` must check the exact contract and all pinned source hashes, the new synthetic fixture SQL/API coverage, case/DB identity before Spring/Flyway, exact JUnit selection, network and container isolation, no cleanup access outside the new disposable DB/owned containers, and unchanged resource/time limits. It must approve the exact contract SHA above or reject with findings. Only after an APPROVE may the Coordinator consider issuing a matching runtime grant and launching the exact command in `p01-ui-table-gr001-correction.md`. A new post-run independent `milestone_reviewer` is still required to determine whether GR-001 is resolved.
