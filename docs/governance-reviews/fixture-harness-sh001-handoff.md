# SH-001 correction handoff

2026-10-30. **READY_FOR_SAFETY_REVIEW / READY_FOR_RE-REVIEW.** Writer applied only [safety-review-1 SH-001](fixture-harness-safety-review-1.md), following `.agents/skills/reviewer-corrections/SKILL.md`. No runtime grant, Docker/backend/DB/TLS listener/generation or network operation by writer. Baseline/EV-001/MGOV-6 and 47 unconfirmed acceptance statuses remain unchanged.

| Finding | Confirmed? | Correction files | Test result | Evidence | Remaining |
|---|---|---|---|---|---|
| SH-001 | Yes: ordinary SimpleClientHttpRequestFactory enables GET redirects | New test-only `FixtureHttpTransport.java`; `SmokeSafetyConfiguration.java`, `SmokeSafetyConfigurationTest.java`, `FixtureSmokeSupport.java`; contract pins, testing/state append | Offline Java13/0failures/errors/skips, all27test sources compiled; Python7/0failures/errors/skips; preflight0; default adapter2; governance0/47 | [Checks](../evidence/fixture-harness-sh001-2026-10-30/checks.json), [before](../evidence/fixture-harness-sh001-2026-10-30/before-snapshot.json), [after](../evidence/fixture-harness-sh001-2026-10-30/after-snapshot.json), new log/XML | Fresh independent safety verdict; runtime redirect/TLS probes and two main tests NOT RUN |

The guarded test-only URLConnection factory validates exact HTTPS GET URI tuples/routes **before** calling the superclass createRequest/openConnection. Detail/probe paths and strict BNM date query are explicit; wrong authority/port, HTTP, userinfo, fragment, unlisted/encoded routes, extra query and non-GET are refused. Only exact `/probe` URIs from the newly started owned wrong-SAN/untrusted listeners are temporarily allowed, then revoked. This preserves real negative TLS probes while denying other loopback origins/routes.

After standard Spring preparation the factory explicitly sets `instanceFollowRedirects(false)`; no TLS verifier/trust bypass exists. The interceptor checks each request too, closes every3xx response and throws IOException. The real CatalogHttpClient retains limiter/retry behavior and receives this guarded RestClient through a pre-ordinary-bean factory-definition replacement. Real parser/normalizer/validator/persistence are unchanged.

Four added pure tests run in the existing `SmokeSafetyConfigurationTest` suite before PG in the unchanged launcher: invalid request matrix with openConnection count0; observed superclass GETredirect true followed by explicit false without connecting; all100statuses300–399 rejected/closed with one execution; guarded RestClient replacement before original factory could instantiate, with external request blocked before connection. Current total13 includes the previous9 guards.

The ingestion test's existing pre-upsert TLS probe now also requests an owned302 response with a loopback Location target. Configured one retry means exactly2origin requests; target count must be0, unmatched requests0. The journal is then reset before the original ingestion assertions. This runtime probe code compiled but was **not executed**. Both main tests and standard TLS rejection behavior still require approved isolated execution.

Only the named Java test package, contract, docs/testing/state and this handoff/new evidence changed. Launcher, wrappers, preflight/Python tests, production/POM/schema/Compose, acceptance/requirements, old snapshots/reports/evidence, roles/skills/hooks remain untouched. State/testing additions are append-only. The before manifest has406files: previous404prepared inputs plus prepared-self and Coordinator's preserved review. The new after manifest excludes only itself.

Host Maven used explicit JDK25, cached3.9.16, `-o`, selected `SmokeSafetyConfigurationTest`, explicit cached Mockito5.23.0 javaagent; exact command/result in checks. No dependencies installed or downloaded. New source and changed helpers are honestly repinned in the173input contract; no earlier manifest or review was rewritten. No writer self-closes SH-001.

After fresh independent APPROVE, Coordinator alone may create the existing execution-grant schema with `verdict=APPROVE`, `runtime_authorized=true`, actual `independent_reviewer` identity/report and the **new exact** `spec_sha256` from checks. No grant exists now. Entry command remains:

```powershell
& D:/Miniconda3/python.exe -B scripts/run_fixture_smoke.py --spec scripts/smoke/fixture-contract.json --execute --approval docs/governance-reviews/fixture-smoke-execution-grant.json
```
