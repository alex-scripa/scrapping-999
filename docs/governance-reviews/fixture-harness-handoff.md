# Fixture harness preparation handoff

2026-10-30, Europe/Bucharest. Writer: `governance_migrator`, delegated by Coordinator. **READY_FOR_SAFETY_REVIEW. Runtime smoke NOT RUN. Baseline/EV-001/MGOV-6 BLOCKED.** No writer acceptance PASS or product COMPLETE.

## Authority / scope

Assessment [APPROVE](assessment-review.md) and [EV-C001 documentary correction](evc001-correction-review.md) were read, with canonical goals/requirements/specification/plan/state/testing and the [smoke remediation plan](../smoke-remediation-plan.md). Scope guard: **IN_SCOPE only under the new explicit owner grant**, «подготовку тестового harness и его ограниченный запуск после независимого подтверждения изоляции». Coordinator limited this writer to preparation and offline/pure checks. This overrides the older plan-only preparation prohibition for these files; it does not approve runtime before review or P-*.

The narrow verification concerns SC-001/002/003 and evidence gaps REQ-002/003/004/005/007, NFR-001/002. No requirement is changed or marked implemented. All 47 acceptance entries stay «Неподтверждено»; EV-002–004, OP-01…10, full MGOV-6/4/9 and product gates remain. No `src/main`, POM, SQL/migrations, Compose, `.env`, owner/assessment sources, old evidence, skills/agents/config/hooks were edited. No commit/push.

## Prepared implementation

- [Contract](../../scripts/smoke/fixture-contract.json) pins all backend source/resource inputs, POM/wrappers and harness scripts, fixture hashes, cached image IDs, exact two test FQCN, expected outcomes and deadlines. Every additional test-only helper is included.
- [Offline preflight](../../scripts/smoke_preflight.py) only reads files/hashes. Missing prerequisites return UNAVAILABLE/2; modified input returns FAIL/1. It never invokes Docker, DB, network, HTTP or `.env`. [Launcher](../../scripts/run_fixture_smoke.py) defaults to NOT_RUN/2, requiring an explicit exact approval before daemon operations. Python optimization is refused so safety assertions cannot disappear.
- Existing smoke adapters now delegate exact args/exit. No argument means no runtime. Local Docker endpoint is pinned, image pulls/builds/downloads absent. Runner entrypoint is replaced, healthchecks disabled, caps dropped, no-new-privileges and CPU/RAM/PID/deadline limits applied. Source is copied to a fresh `/smoke/work`, verified inside the container; the old image source is not used. Cached Maven uses its exact executable and offline mode, with explicit Mockito agent; pure safety runs before PG startup.
- PG uses the same network-none runner namespace, loopback5432, exact image-specific UID:GID70:70, owned tmpfs PGDATA/socket paths, no host mounts/ports/socket or persistent volumes. Identity/sentinel/public-schema guards run in an application initializer before refresh/DataSource/Flyway. Scheduling processor removal runs after definitions and before ordinary beans; unknown order/second processor/startup runner fails closed. A test-only observer additionally refuses unarmed real cleanup before SQL.
- TLS generation is future runtime-only keytool work in the owned runner. IP SAN127.0.0.1, fixture CA chain, one-entry PKCS12 truststore, standard hostname/chain checking and Surefire argLine are explicit. Runtime code checks artifacts and uses the real production HTTP client for positive and wrong-SAN/untrusted-issuer rejection probes. No private keys were generated here. Only public certificates and artifact hashes are exported; private stores disappear with the owned runner.
- Exactly two main JUnit tests: repeated real upsert (natural key count1)→HTTPS detail/BNM→real parser/normalizer/validator/persistence→disposable PostgreSQL→real HTTP GET card/history; separate empty DB tests automatic-cleanup suppression, API cutoff while physical count2 remains, then one explicit real purge leaving only recent row and unchanged aggregate. Fixture45d/1d and default30d describe existing behavior, not approval of retention policy.
- Lifecycle records intended exact names then created IDs/labels, checks isolation before startup and again before Java, bounds teardown, and deletes only owned IDs. Failed create recovery uses only the intended unique name plus matching label. Output records source/contract/review identities, commands, sanitized logs/XML, counts and teardown. No prune/shared resource cleanup.

## Actual evidence

[Input snapshot](../evidence/fixture-harness-2026-10-30/input-snapshot.json): 367 existing non-ignored files, manifest `0c7e614ec3924720315b3af4da13b01979906b1b7112bdcb69c1778f62e21935`, HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`, branch master, dirty working tree. [Preparation checks](../evidence/fixture-harness-2026-10-30/preparation-checks.json) and [prepared snapshot](../evidence/fixture-harness-2026-10-30/prepared-snapshot.json) provide exact commands, hashes and scope. Snapshot algorithm is sorted existing Git cached/others non-ignored paths, UTF8 `path + NUL + lowercase SHA256 + LF`; prepared excludes only itself.

Executed host checks: Java25/Maven3.9.16 `-o` selected pure safety **9 tests, failures/errors/skips0**; Python guard tests **7 tests, failures/errors/skips0**. All new Java smoke sources compiled. Governance `--check` exit0,47 requirements; no `--write-summary` because acceptance was not edited. Preflight exit0 means review readiness only; default adapter exit2 means NOT_RUN. Selected new JUnit XML is copied, old reports/evidence are preserved. Earlier attempts are not hidden: old inherited JAVA_HOME failed release25 compilation; next run exposed four test-only WireMock `get()` shadowing compilation errors, corrected; Mockito self-attach run was interrupted before results. Explicit cached `-javaagent` resolved it; current successful command is in checks/testing.

Coordinator observed cached immutable runner `sha256:33454a9972494f9e86776cdd8085788ad4042d3f655047f856842651493d8080` and postgres `sha256:b0f9560a2de083e2cc7382e75f808c7381a32852a7ec49117deedb300e552b24` through metadata and stopped, never-started containers. Their metadata/cache manifests/PG entrypoint copy are preserved under this new evidence directory. Runner cached JDK Temurin25.0.4+7; Maven `/root/.m2/wrapper/dists/apache-maven-3.9.16/56ba1f9f/bin/mvn`. PG passwd/group confirms70:70; entrypoint skips root chown/gosu when launched as70. These are filesystem observations, **not successful image/Maven/PG execution**. Host safety tests do not prove Linux runtime compatibility.

Writer did not invoke Docker daemon, backend/DB, TLS listeners/generation, live source HTTP or main smoke tests. Coordinator's separate working-DB backup is not a fixture/test target and is not restored or mounted. No actual runtime assertion is claimed from source existence.

## Next gate and exact invocation

Fresh independent safety reviewer must check this exact snapshot, effective-config/pre-refresh order and suppression against cached Spring, image/namespace ownership, TLS/client behavior, lifecycle and evidence handling. No runtime until Coordinator receives that review. Linux binaries/cache compatibility, JSSE propagation/WireMock probes, PG tmpfs startup and both smoke tests are **NOT RUN**, to be established only within reviewed isolation. Failed/missing prerequisites have no host DB/pull/build fallback. Runtime results then need fresh independent evidence verification; these two tests do not cover the remaining full MGOV-6 matrix.

Offline command (safe now):

```powershell
& D:/Miniconda3/python.exe -B scripts/smoke_preflight.py --spec scripts/smoke/fixture-contract.json --offline
```

After actual safety APPROVE, Coordinator creates `docs/governance-reviews/fixture-smoke-execution-grant.json` bound to the exact contract. Writer has not created it. Required structure:

```json
{
  "verdict": "APPROVE",
  "runtime_authorized": true,
  "independent_reviewer": "actual fresh reviewer identity and report path",
  "spec_sha256": "actual SHA256 of scripts/smoke/fixture-contract.json"
}
```

Then the bounded entrypoint is:

```powershell
& D:/Miniconda3/python.exe -B scripts/run_fixture_smoke.py --spec scripts/smoke/fixture-contract.json --execute --approval docs/governance-reviews/fixture-smoke-execution-grant.json
```

The grant is a Coordinator attestation derived from the real saved review, not a writer-generated review verdict. A missing/mismatched grant returns2 before Docker. Expected narrow runtime success requires exactly2 executed,0 skipped/failures/errors and successful owned teardown. That exit0 will not itself accept the governance baseline or complete a product milestone.
