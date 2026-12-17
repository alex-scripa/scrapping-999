# Runtime JUnit launcher cache correction

2026-10-30. **READY_FOR_SAFETY_REVIEW**. The second approved [bounded attempt](../evidence/smoke-20261030T100149Z-f81db00e/result.json) stopped exit2 UNAVAILABLE on absent `junit-platform-launcher:6.0.3` before pure tests/PG creation, with teardown_errors=[]; all previous runs/reviews/evidence are preserved. No runtime was performed by this correction writer.

Surefire also selects a launcher matching the actual project engine. The preserved executed host pure-suite XML classpath contains `junit-platform-engine-6.0.3.jar`; second Linux failure explicitly requests launcher6.0.3. [Closure audit](../evidence/fixture-cache2-2026-10-30/junit-closure.json) checks launcher6.0.3 POM (no parent), BOM6.0.3, engine/commons6.0.3, apiguardian1.1.2, jspecify1.0.0 and transitive opentest4j1.3.0 against exact pinned imagecache bytes. All are present except the launcher JAR/POM/_remote.repositories. No alternate version guessed or fullcache copied.

New [version2 supplement manifest](../evidence/fixture-cache2-2026-10-30/supplement-manifest.json): **20 files,939188bytes**, comprising the previous17files copied unchanged into a NEW ignored owned runtime root plus only3existing host launcher6.0.3 files. Previous supplementroot/manifest and records remain unchanged. Hostcache unchanged, no dependency binary in Git, no download/install/build/pull. Source hashes/provenance remain independently checkable. Linux resolution with this supplement remains NOT RUN; another missing prerequisite still stops offline before PG.

The preflight allowlist adds only exact `org/junit/platform/junit-platform-launcher/6.0.3` and recognizes the exact new evidence-manifest path/version2 with limit20files. Version1 remains supported/limit17. Existing root/path/hash/junction/traversal/unlisted/basecache-overwrite guards and launcher tar-copy/namespace/HTTP/DB/TLS/scheduling rules are unchanged. Python adds a negative test accepting exact6.0.3 and rejecting6.0.4/arbitrary coordinate. Java and launcher sources are unchanged.

[Checks](../evidence/fixture-cache2-2026-10-30/checks.json), [before](../evidence/fixture-cache2-2026-10-30/before-snapshot.json), [after](../evidence/fixture-cache2-2026-10-30/after-snapshot.json) record current scope/commands/hashes. Python10tests/0failures/errors/skips, preflight0, adapter2 NOT_RUN, governance0/47. Host pure Java not rerun because unchanged; prior13 remains historical evidence. Requirements/acceptance/production unchanged, baseline/EV-001/MGOV-6 and all other EV/OP/product gates BLOCKED.

Old grant intentionally mismatches new contract. Fresh reviewer must approve this exact delta; Coordinator then updates grant to checks' new `spec_sha256`, real reviewer identity/report, `verdict=APPROVE`, `runtime_authorized=true`. Writer created no grant. Same bounded command after approval:

```powershell
& D:/Miniconda3/python.exe -B scripts/run_fixture_smoke.py --spec scripts/smoke/fixture-contract.json --execute --approval docs/governance-reviews/fixture-smoke-execution-grant.json
```
