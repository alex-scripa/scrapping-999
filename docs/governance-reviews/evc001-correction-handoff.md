# EV-C001 correction handoff

2026-10-30, Europe/Bucharest. Writer governance_fixer; **READY_FOR_RE-REVIEW**. Scope — только EV-C001 из [независимого report](ev005-correction-review.md). EV-005 этим reviewer уже CLOSED документально; EV-001/MGOV-6 остаётся BLOCKED. Writer EV-C001 не закрывает и acceptance не принимает.

| Finding | Correction | Actual check / evidence | Remaining |
|---|---|---|---|
| EV-C001, подтверждён статически | [Smoke plan](../smoke-remediation-plan.md): exact HTTPS detail URL, WireMock HTTPS, IP SAN=127.0.0.1, dedicated smoke-JVM fixture truststore при штатной hostname/chain verification; будущие TLS artifacts/hashes и negative cases | [checks.json](../evidence/evc001-2026-10-30/checks.json): actual source reads, governance --check и read-only delta/hash assertions | Fresh independent review; TLS/Surefire/JSSE wiring и loopback probes остаются будущими preparation prerequisites |

Источник воспроизведения: ListingValidator требует https; CatalogHttpClientConfiguration использует RestClient/SimpleClientHttpRequestFactory без TLS-specific API; CatalogHttpClient передаёт URI этому client. План не обещает отсутствующий factory setter и не меняет client/validator. Конкретные WireMock/JDK/Surefire compatibility steps требуется подтвердить локальными cached sources до реализации; никакой внешний lookup/runtime сейчас не выполнялся.

Before manifest: [before-snapshot.json](../evidence/evc001-2026-10-30/before-snapshot.json), 362 paths, digest `f4914e26908bdfab110ed0fc013bdb8871ba4ebce40645cd5073a3549908d4b8`. От предыдущего EV-005 after manifest: modified/deleted=0; дополнительно прежний after-snapshot.json (он исключал self) и единственный report-intake ev005-correction-review.md. Старые manifests/reports не перезаписаны.

Exact allowed correction delta: modified только docs/smoke-remediation-plan.md и PROJECT_STATE.md; additions только этот handoff и docs/evidence/evc001-2026-10-30/{before-snapshot.json,after-snapshot.json,checks.json}; удалений относительно before нет. [After manifest](../evidence/evc001-2026-10-30/after-snapshot.json) исключает только self. Все остальные before paths, включая 204 product files, acceptance/requirements/owner/assessment/skills/roles/config и прошлые evidence/reports, должны сохранять байты. Проверки и actual exits хранятся в checks.json, не означают product acceptance.

Применены reviewer-corrections/smoke-verification. Изменения только plan/state/handoff/evidence; helper scripts не добавлялись. Никаких Docker/backend/БД/Maven/network/certificate generation/dependency installs/commit/push/hooks. Старые gates не ослаблялись. После writer Coordinator создаёт fresh evidence_verifier с real agent_type и fork_turns=none; review отвечает по repo sources и exact snapshot.
