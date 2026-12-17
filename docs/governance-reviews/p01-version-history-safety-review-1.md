SAFETY_VERDICT=CHANGES_REQUIRED

Reviewed frozen working tree at HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`. This is a pre-runtime package review, not milestone acceptance.

Verified identities:

- Snapshot manifest SHA256: `21745aab31784dcf12856e86950c082ea8e6900079c74e103f64035baaf53d38`.
- Fixture contract SHA256: `41cf0bb95e9e3a77717f0850a647420a356f5c6f49b0e1f9060c0bbd6ba69fdc`.
- All 261 manifest entries match current files; contract contains 187 pinned inputs.
- All 29 declared package changes match their recorded before/current hashes. Four build-wrapper/POM paths absent from before-snapshot are byte-identical to HEAD. No earlier migration changed.
- Launcher SHA256 remains `73093321a6c9ca5ac0f4e843623c2074a988796da16b02001490f7761ccea7b4`, identical to before-snapshot.

**EV-001-P01-FX — FAIL: EUR conversion provenance is hashed but not retained.**

`ListingPersistenceService.java:120–121` includes `eurRate.value()` and `eurRate.date()` in version identity. However, current-row persistence at lines 95–96, subtype persistence at lines 252–260 and price-history persistence at lines 269–270 store only the **source** conversion rate/date. `ListingVersionService.java:66–73` archives those current/subtype rows without adding the EUR conversion inputs.

Consequently, a historical version cannot reproduce its EUR calculation from retained provenance. Concrete negative example: source price MDL 1000, source rate 1 and unchanged source date; EUR rates 20.00001 and 20.00002 both produce rounded EUR 50.00. Distinct versions are created, but neither archived observation identifies the actual EUR rate used. SHA256 fingerprints cannot recover the missing inputs. A different EUR rate date is likewise only hashed.

This contradicts the package’s converted-price provenance claim in `docs/governance-reviews/p01-version-history-handoff.md:12` and its replay purpose. The fixture does not detect the loss: `FixtureVersionHistoryScenario.java:91–96` forces EUR and passes the same rate/date for both conversions.

Required correction: retain explicit source/EUR rate values and dates with each immutable new observation, preserve unknown legacy provenance honestly, and add bounded non-EUR, FX-only and date-only assertions proving retrieval, version separation, price association and unchanged old observations. No full ML training is required. Repin and freeze the corrected snapshot for fresh review.

Other inspected behavior:

- V20 adds version/review structures without destructive history backfill; its trigger protects observation payload/time/origin/baseline and refuses version deletion.
- Ingestion acquires the natural-key advisory lock and current-row lock; review locks the same current row and checks expected version. SAME/DIFFERENT/UNSURE and superseded pending handling are represented in source and prepared assertions.
- Pending exclusions exist in public list/map/EDA/association queries, new dataset capture and both ML views. Runtime SQL behavior remains **NOT RUN**.
- Review reads/writes share default-disabled bearer authorization; malformed configuration fails closed. UI token remains component-local, requests use Authorization headers, and successful review responses use no-store. No token logging/persistence was found in the inspected paths.
- Retain-all purge remains unscheduled/no-SQL, and its existing fixture assertions remain intact.

The isolation boundary itself showed no new lifecycle escape: unchanged pinned images, local named-pipe Docker endpoint, runner network none, PostgreSQL sharing its owned namespace, tmpfs PGDATA, no host mounts/published ports, pre-refresh database identity guard, scheduling-processor removal, exact HTTPS request guards, ordinary TLS validation and ownership-checked teardown. The new scenario extends the existing ingestion case; it creates no additional database lifecycle.

Checks actually executed:

- Read-only Python hash/provenance/XML inspection: exit 0; no manifest mismatches; seven stored XML reports total 36 tests, zero failures/errors/skips.
- `D:/Miniconda3/python.exe -B scripts/smoke_preflight.py --spec scripts/smoke/fixture-contract.json --offline`: exit 0; READY_FOR_SAFETY_REVIEW, 187 inputs, errors/unavailable empty, runtime_executed=false.
- `D:/Miniconda3/python.exe -B scripts/update_progress_artifacts.py --check`: exit 0; “Governance consistency PASS: 47 requirements.”

Stored logs support the writer’s 102-main/33-test compilation, 36 selected pure tests, 13 Python guards and frontend build claims. I did not rerun Maven/frontend tests; these are inspected historical results, not fresh executions. One inspection command had a PowerShell parse ERROR and was corrected; initial shell startup also emitted a conda-profile error, avoided in subsequent checks.

**Permitted run boundary now: offline read-only checks only. No backend/Docker/DB execution is approved for this contract.** After correction and fresh approval, execution must remain the exact guarded two-test launcher with a new contract-bound Coordinator grant. No working DB, live scraping, deployment, broader suite, acceptance promotion or P-01 completion is authorized.
