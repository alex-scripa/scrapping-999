RESULT=VERIFIED_VERSION_HISTORY_PACKAGE  
VERDICT: PASS — bounded version-history/reuse package only.

Independent read-only review found no blocking defect in the reviewed package. EV-001-P01-FX is CLOSED by implementation and executed PostgreSQL evidence. This does not close the whole P-01 milestone or promote acceptance statuses.

Verified identities:

- Corrected snapshot: `f3e4e4fea5347bd5b18b1c92e18a4542abbc911d72fa81698dba35ec77f29981`; all 277 entries match current files.
- Fixture contract: `a1d2ede05ea93b30adb1c9740fd3a6e894d7c1f203f31a2af1113f4b9ffa7ca4`.
- Run input digest: `7b9fe1d719f8c8fe87cc716cacd806c22c2dd1e84369ca0c8f177c4480f81355`; independently recomputed using the launcher’s digest algorithm; all 654 captured files match.
- Execution grant: `f106f4d68aa0c62ff9e19f36ee83ab76b4d82b32c183cdc76bef3c2417554177`, matching `result.json` and the corrected contract.
- Every file listed by the run’s output manifest matches its recorded SHA256.

GR-001 — no blocking finding.

**Source:** Canonical goals/requirements/specification/state/implementation/testing documents, owner execution/reuse decisions, package plan and handoffs, actual production/fixture sources and diffs, corrected snapshot, grant and `smoke-20261030T145357Z-5c9ffdb5`.

**Command/check:** Read-only Python SHA256 and XML inspection; direct source/event inspection; `D:/Miniconda3/python.exe -B scripts/smoke_preflight.py --spec scripts/smoke/fixture-contract.json --offline`; `D:/Miniconda3/python.exe -B scripts/update_progress_artifacts.py --check`.

**Result:** Both commands exited 0. Offline preflight reports 188 pinned inputs, no errors/unavailable prerequisites, runtime_executed=false. Governance validator reports 47 consistent requirements. Stored original/corrected pure XML totals are respectively 36/0/0/0 and 24/0/0/0. Actual runtime XML independently confirms 15 safety tests plus two main tests, with zero failures/errors/skips; run exit 0, duration 49.399 seconds, teardown_errors=[].

Code and executed fixture agree on the substantive behavior:

- Immutable observations preserve prior payloads, price association and observed time; source identity is separate from lineage.
- Price-only changes remain clear. Pending versions are retained and excluded from public comparison sets and newly generated datasets.
- SAME preserves lineage; DIFFERENT starts another; UNSURE keeps restrictions. Superseded unresolved observations remain excluded.
- Expected-version checks reject stale HTTP decisions with 409. Concurrent resolved decisions have one winner.
- Existing frozen rows remain unchanged; new frozen rows reference the current observation. Unknown legacy prices remain retrievable without inventing identity or historical FX provenance.
- Review reads/writes use a default-disabled, fail-closed bearer capability.

EV-001-P01-FX closure is supported by actual JDBC serialization and PostgreSQL assertions: retained exact source/EUR rates and ISO dates allow replay; MDL1000 with EUR rates 20.00001 and 20.00002 yields separate versions despite both rounding to EUR50.00. EUR-date-only and source-date-only changes retain their actual inputs and per-version price association. Seller asking-price event counts remain unchanged across these FX changes.

Events show V1–V20 successfully applied inside the owned disposable PostgreSQL environment. The runner has network mode `none`; PostgreSQL shares that namespace, uses tmpfs data, and has no host mount or published port. Exact owned container IDs were removed successfully. Retention regression reports rows2→2/API2, oldestAgeDays=3650, automaticCleanup=0 and explicit legacy purge without deletion.

**Recheck:** Required if reviewed source/contract inputs change. Preserve this verdict and manifests unchanged; later administrative evidence additions are separate deltas.

Limitations: I did not rerun Docker, Maven, backend, DB or network operations. Stored frontend build evidence and 16 synthetic browser cases support the UI behavior but are not backend proof; those runtime UI artifacts remain outside the frozen writer snapshot. Full carried regression, historical/rental selection, model evaluation and remaining P-01 gates are outstanding. P-01 remains IN_PROGRESS; all 47 acceptance entries remain unconfirmed.
