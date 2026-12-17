SAFETY_VERDICT=APPROVED_FOR_STAGED_EXECUTION

Approval applies only to this bounded availability/transitions package and the unchanged isolated fixture workflow. Runtime remains **NOT RUN**.

Reviewed identity:

- HEAD: `623f3d494d864e529a3f032c93646ecfe3ef37e5`, dirty workspace.
- Manifest SHA256: `dd0f51e330e658cd7c45d8c1aa3999382c22867e9edc85a3c46c6db92a78e4f3`.
- Contract SHA256: `66b73a55cbf95dabc361e3256304bcf19911a29343a2aa99cc97b7c4abad1196`.
- Independently hashed all 193 manifest files, one handoff and 20 evidence files: no missing paths or hash mismatches. Contract contains 192 pinned inputs.
- Comparing the 179-file before-snapshot against current bytes found precisely four modified existing paths. Together with the four declared new tests/helper, this agrees with the eight-path package delta. The broader existing dirty workspace is not attributed to this package.

Independent checks actually executed:

- Read-only Python SHA256/XML inspection: exit **0**. Nine saved JUnit suites total **48 tests, zero failures/errors/skips**. Saved freeze log agrees: BUILD SUCCESS. Maven/Java tests were **not rerun** by this reviewer; this validates recorded evidence, not a fresh Java execution.
- `D:/Miniconda3/python.exe -B scripts/smoke_preflight.py --spec scripts/smoke/fixture-contract.json --offline`: exit **0**, `READY_FOR_SAFETY_REVIEW`, 192 inputs, no errors/unavailable prerequisites, `runtime_executed=false`.
- `D:/Miniconda3/python.exe -B scripts/update_progress_artifacts.py --check`: exit **0**, `Governance consistency PASS: 47 requirements`.
- `D:/Miniconda3/python.exe -B -m unittest discover -s scripts/tests -p test_smoke_preflight.py -v`: first attempt exit **1**, **ERROR**, caused by sandbox TEMP permissions during setup/cleanup, before assertions. Repeated with process-local TEMP/TMP=`D:/project/scrapping-999/runtime/governance-test-tmp`: exit **0**, **13 tests OK**. The printed missing-grant UNAVAILABLE message is an expected negative-test output.

Focused source review confirms the two production changes restrict explicitly active list/facet and map queries to both `is_active=true` and `availability_status='ACTIVE'`. Unfiltered research queries retain suspected/confirmed-unavailable rows; existing pending identity-review exclusion remains independent. The package does not change retention, availability persistence, schema, version-history or FX implementation.

Prepared substantive assertions cover controlled 24h/48h boundaries, repeated/older observations, one deactivation, restoration/reset, pending admission restrictions, and APARTMENT/HOUSE SALE→monthly USD→daily→SALE. They inspect actual SQL state, API responses, subtype/basis/currency/rate/date associations, immutable payloads and frozen rows. These new integration assertions remain **UNVERIFIED at runtime**.

EV-001-P01-AV-01 — nonblocking evidence-description limitation:

The handoff describes restoration as “validator-accepted detail persistence.” Actual restoration calls delegate to `FixtureVersionHistoryScenario.persist` (lines 97–104), which directly invokes persistence with `List.of()` warnings, bypassing `ListingValidator` and `DetailProcessingService`. Therefore these restoration assertions establish persistence/API behavior if executed; they do not independently establish the complete successful HTTP→validation→restoration path. The separate failure-path pure tests do exercise the real validator. Carry this limitation into the result review and avoid the stronger evidence claim.

Safety boundary remains intact: runner network `none`; owned PostgreSQL shares that namespace, binds loopback and uses tmpfs; no host mounts, socket or published ports; pinned local images with pull disabled; source/cache byte verification; effective configuration and database identity checks before Flyway; scheduling processor removal and cleanup observer; exact HTTPS request allowlist, redirects denied, normal certificate/hostname checks; owned-ID/label teardown. The new helper creates no additional listener or lifecycle.

Allowed next step: Coordinator issues a **new exact-contract execution grant**, then runs only the existing launcher selecting the two specified main tests after its pure safety stage. Preserve limits: overall 300s, readiness/context 120s, test body 30s, teardown 30s. A timeout requires preserved failure evidence and renewed review before changing limits. Fresh independent result/code review must follow execution and teardown.

No Docker, Maven, backend, database, network, deployment or product/document edits were performed during this review. P-01 remains IN_PROGRESS; all 47 acceptance entries remain unconfirmed.
