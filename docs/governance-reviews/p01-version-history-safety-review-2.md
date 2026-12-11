SAFETY_VERDICT=APPROVED_FOR_STAGED_EXECUTION

Independent read-only re-review at HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`, with the existing dirty working tree. No files edited or runtime started.

Verified identities:

- Corrected snapshot manifest SHA256: `f3e4e4fea5347bd5b18b1c92e18a4542abbc911d72fa81698dba35ec77f29981`; all 277 entries match actual files.
- Corrected contract SHA256: `a1d2ede05ea93b30adb1c9740fd3a6e894d7c1f203f31a2af1113f4b9ffa7ca4`; 188 pinned inputs.
- Original manifest remains `21745aab31784dcf12856e86950c082ea8e6900079c74e103f64035baaf53d38`.
- Before-snapshot matches every original manifest entry. The five-path correction delta has matching before/after hashes, including the newly added pure test.
- All 43 previously pinned frontend files remain byte-identical. Original pinned handoff/evidence remain unchanged except the explicitly declared source/contract corrections.
- Launcher SHA256 remains `73093321a6c9ca5ac0f4e843623c2074a988796da16b02001490f7761ccea7b4`.

**EV-001-P01-FX — CLOSED for source/preparation review. Runtime verification remains NOT RUN.**

Actual production code now retains the missing inputs. `ListingPersistenceService` supplies numeric source/EUR rates and explicit ISO dates, together with source fingerprint, to `ListingVersionService`. Its immutable observation INSERT binds this JSON into `payload.conversion`. Rate precision survives normalization, including `20.00001` versus `20.00002`. Existing source amount/currency and converted subtype prices remain available for replay. Legacy capture passes NULL conversion without inventing historical EUR provenance.

The new pure regression exercises both production services through mocked JDBC and inspects actual version-INSERT arguments. It covers MDL1000, distinct exact EUR rates yielding the same rounded EUR50.00, EUR date-only identity changes and unknown legacy conversion.

The bounded ingestion scenario additionally prepares source-date-only changes, explicit retrieval, per-version price association, unchanged seller-price event counts, immutable earlier payload, unchanged frozen dataset row and a new frozen row associated with current price/features. These assertions are substantive source checks, but their PostgreSQL execution is **NOT RUN**.

Owner scope was reconstructed from goals, requirements/specification, P-01 plan and execution/reuse decisions: preserve previous observations while updating current source projection; send meaningful identity changes for SAME/DIFFERENT/UNSURE review; retain and exclude pending versions from public analogues/new datasets. Public account architecture, model training, deployment and full P-01 completion remain outside this gate.

Other inspected package behavior remains consistent with that boundary:

- Ingestion uses natural-key advisory locking and current-row locking. Review locks that row and requires the expected current version; stale/concurrent decisions have prepared assertions.
- Pending filters remain in public list/map/EDA/association queries, new dataset capture and both ML views.
- Administrative reads and writes require the default-disabled bearer capability; malformed configuration fails closed.
- V20 preserves unknown legacy associations and protects observation payload/time/origin/baseline against rewrites and versions against deletion.
- Retain-all fixture assertions remain present.

The complete fixture lifecycle retains network-none runner, PostgreSQL sharing its owned namespace, tmpfs PGDATA, no host mounts/published ports, local named-pipe Docker endpoint, pinned images/cache and verified local supplement. Effective configuration and SQL sentinel identity are checked before Spring refresh/Flyway; scheduling processors are removed independently of configuration flags. HTTPS transport retains exact request allowlisting, redirect refusal and normal certificate/hostname validation. Teardown checks exact container IDs/ownership. Limits remain overall300s, context120s, test30s and teardown30s.

Exactly two main tests remain selected: `FixtureIngestionSmokeTest` and `DiscoveryCleanupIsolationSmokeTest`. The correction adds no database case, lifecycle, mount, port or external network permission.

Checks actually executed:

- Read-only Python hash/provenance/XML inspection: exit **0**, no corrected manifest mismatches; five corrected stored XML reports total **24 tests, 0 failures/errors/skips**. Original seven reports total36/0/0/0.
- `D:/Miniconda3/python.exe -B scripts/smoke_preflight.py --spec scripts/smoke/fixture-contract.json --offline`: exit **0**, READY_FOR_SAFETY_REVIEW,188 inputs, empty errors/unavailable, runtime_executed=false.
- `D:/Miniconda3/python.exe -B scripts/update_progress_artifacts.py --check`: exit **0**, “Governance consistency PASS:47 requirements.”
- `git rev-parse HEAD` and `git status --short`: inspected revision and dirty state. `git diff --quiet` returned **1**, reflecting existing differences.

Stored final Maven log supports102 main/34 test compilation and24 passing selected pure tests. Earlier compilation failure and serialization error remain recorded. Maven/frontend/Python guard tests were **not rerun** here; their stored results are historical evidence. Inspection-only path/glob errors were corrected using actual repository paths.

**Permitted boundary:** Coordinator may issue a fresh grant bound to the exact corrected contract for the guarded disposable two-test launcher. This verdict is not an execution grant or runtime PASS. No working database, live scraping, broader suite, deployment, acceptance promotion or P-01 completion is approved. Fresh independent result review remains required.
