# P-01 FX provenance correction handoff

Status: READY_FOR_RE_REVIEW. Scope: EV-001-P01-FX only. This supersedes the converted-price provenance claim of the earlier writer handoff; the earlier handoff, frozen manifest, reviewer report and evidence files remain unchanged. Runtime/backend/DB/Docker/TLS execution NOT RUN. No acceptance promotion or P-01 completion is asserted. No subagent/reviewer was invoked by this writer.

Applied skill: [reviewer-corrections](../../.agents/skills/reviewer-corrections/SKILL.md). Finding source: [verbatim independent review](p01-version-history-safety-review-1.md), SAFETY_VERDICT=CHANGES_REQUIRED. Coordinator authorized only this minimal correction after that reviewer finished. Existing REQ-004/005/008/012, OWN-015/018/023, SC-002/003/009 and NFR-002/003 trace is unchanged.

| Finding ID | Confirmed? | Files | Test result | Evidence | Remaining |
|---|---|---|---|---|---|
| EV-001-P01-FX | Yes: EUR rate/value date were included only in a hash, impossible to replay when rounded EUR amounts coincide | ListingPersistenceService.java; ListingVersionService.java; new ListingFxProvenanceTest.java; existing FixtureVersionHistoryScenario.java; fixture-contract.json | 24 selected pure tests, 0 failures/errors/skips; all 102 main/34 test sources compiled; offline preflight READY_FOR_SAFETY_REVIEW/188 inputs | [commands](../evidence/p01-version-history-fx-2026-10-30/commands.json), [pure log](../evidence/p01-version-history-fx-2026-10-30/pure-tests-final.log), five copied JUnit XML, [preflight](../evidence/p01-version-history-fx-2026-10-30/offline-preflight.log) | Fresh independent review; exact contract-bound safety approval/grant; deferred two-test disposable runtime and independent result gate |

## Minimal correction

`ListingPersistenceService` now passes the complete deterministic conversion inputs already used for version identity to `ListingVersionService`. Each newly captured DETAIL observation includes immutable `payload.conversion` with numeric `sourceRate`, ISO `sourceRateDate`, numeric `eurRate`, ISO `eurRateDate`, and the source fingerprint used by version identity. Source rate means MDL per source-currency unit; EUR rate means MDL per EUR. Top-level `source_currency`/`source_price_amount` and subtype `price_eur` remain in the same payload, allowing replay of both rounded MDL and EUR results. Stripping trailing numeric zeros does not drop rate precision: 20.00001 and 20.00002 remain distinct exact numeric values.

Explicit ISO strings avoid the repository's Jackson JavaTime default of serializing LocalDate as an array. Source lifecycle fingerprint/price-event comparison is unchanged, so FX-only or date-only observations do not become artificial seller asking-price changes. Version equality still includes all FX inputs and dates.

`ListingVersionService` binds this JSON into `jsonb_build_object('conversion', ?::jsonb, ...)` in the existing immutable payload insert. No migration or schema-wide change is needed: the existing V20 payload trigger already protects this section. A LEGACY_CURRENT archive receives `conversion: null`; existing source-rate fields remain the known legacy data, without inventing an unknown historical EUR rate/date or mutating old observations/exports. No earlier Flyway file changed. No public/admin/frontend flow or canonical governance file changed.

The protected version history endpoint already returns the complete immutable payload, so conversion provenance is retrievable without a new endpoint. Frozen dataset rows retain their own feature/asking-price data and their immutable `listing_version_id`; they are not rewritten. The prepared fixture verifies the older frozen row stays byte-identical and a newly generated row points to the current observation with the expected price/features.

## Verification actually executed

Commands and exact environment are recorded in [commands.json](../evidence/p01-version-history-fx-2026-10-30/commands.json). Explicit cached Maven 3.9.16, JDK25 and cached Mockito javaagent were used offline. Selected classes: ListingFxProvenanceTest, ListingVersionServiceTest, ListingReuseReviewServiceTest, ListingReviewAuthorizationTest, SmokeSafetyConfigurationTest. Final run: 24 tests, 0 failures/errors/skips. It compiles all production and fixture sources but starts no Boot application, DB, HTTPS listener or Docker runtime.

The new pure regression executes actual ListingPersistenceService and ListingVersionService against mocked JDBC, capturing the immutable version SQL bind payload for MDL1000/source rate1, EUR20.00001 and20.00002 (both round EUR50.00), plus a EUR date-only change. It asserts distinct version fingerprints and explicit exact rates/ISO dates in the payload bound to JDBC. A second test verifies the legacy archive's conversion bind remains NULL. This proves the production serialization/binding path; PostgreSQL execution and full immutable-row behavior are deferred.

Failed attempts are preserved: [first log](../evidence/p01-version-history-fx-2026-10-30/pure-tests.log) failed test compilation because the new test assumed a public entity constructor/setters; the test was corrected to mocked getters. [Second log](../evidence/p01-version-history-fx-2026-10-30/pure-tests-corrected.log) ran 24 tests with one error because the new regression detected LocalDate array serialization; production date fields were changed to explicit ISO strings. [Final log](../evidence/p01-version-history-fx-2026-10-30/pure-tests-final.log) passed. No failed attempt is represented as PASS.

Offline preflight returns READY_FOR_SAFETY_REVIEW, 188 pinned inputs, empty errors/unavailable, runtime_executed=false. The unchanged 13 Python guards and frontend checks were not rerun; no launcher, guard, frontend or dependency changed. Broad legacy SpringBootTest/Testcontainers suites were not run. No working DB or external network was used.

## Prepared runtime assertions — NOT RUN

The existing ingestion fixture invokes the added bounded FX scenario after its existing version/legacy checks, in the same owned ingestion database and test case. There is no additional lifecycle, database name, image, listener, network route, dependency, host mount or published port. The launcher/test names and time limits remain unchanged.

Prepared assertions cover:

- Explicit source rate1/source date and EUR20.00001 vs20.00002 for MDL1000, with both rounded EUR50.00; old/new versions remain distinct and exact EUR inputs remain retrievable.
- EUR date-only and source date-only changes produce separate observations with the actual dates retained; source asking-price event counts stay unchanged through FX-only changes, and no manual identity review is introduced by them.
- Recalculation from retained source amount/rate/EUR rate matches immutable payload MDL/subtype EUR and the price period belonging to that exact version.
- Old immutable payload remains byte-identical; old frozen dataset row remains byte-identical; the new frozen row references the newest version and keeps MDL1000 with its area71 features.
- Protected paginated history retains the conversion section; synthetic legacy archive explicitly exposes unknown conversion instead of guessed values.

These assertions are compiled and pinned, not runtime evidence. Fresh safety review plus a new exact Coordinator grant is required before the guarded two-test launcher may execute. The prior contract was not approved for execution and remains unauthorized.

## Frozen identities

Corrected contract SHA256: `a1d2ede05ea93b30adb1c9740fd3a6e894d7c1f203f31a2af1113f4b9ffa7ca4`. Previous reviewed contract: `41cf0bb95e9e3a77717f0850a647420a356f5c6f49b0e1f9060c0bbd6ba69fdc`.

[Before snapshot](../evidence/p01-version-history-fx-2026-10-30/before-snapshot.json) captures actual dirty status, HEAD and all prior reviewed paths before correction; prior-manifest mismatches were empty. [Five-path delta](../evidence/p01-version-history-fx-2026-10-30/source-delta.json) records exact before/after hashes. New corrected snapshot source/contract/evidence hashes are in `docs/evidence/p01-version-history-fx-2026-10-30/snapshot-manifest.json`; this report is included there. Original handoff/review/evidence manifests remain preserved as historical records, not silently refreshed.

Writer is stopped at READY_FOR_RE_REVIEW. Coordinator owns new reviewer orchestration, canonical state/acceptance and any later runtime grant. No commit/push/deploy was performed.
