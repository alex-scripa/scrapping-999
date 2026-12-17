**SAFETY_VERDICT=APPROVED_FOR_STAGED_EXECUTION**  
**SH-001=CLOSED** для проверенного test-only исправления. Новых блокирующих SH-002+ не выявлено.

Независимый reviewer: `/root/fixture_harness_safety_rereviewer`. Проверка read-only; продукт и документы не изменял. Docker, backend/DB, TLS generation/listeners, сеть и Maven tests не запускал.

**Snapshot и scope**

Branch `master`, HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`, dirty workspace.

Независимо пересчитаны SHA256:

| Набор | Файлов | Digest |
|---|---:|---|
| before manifest | 406 | `67c2bdc455168fed2eaf4286e7c8bbe612338950f3d6229c0a7ac9105b8989b1` |
| after manifest | 416 | `2c0a636c44e1da5b8e051c0f8dc4c62aba15a2af88456b7122f21bfe64851039` |
| actual workspace | 417 | `72de6145165390195b4271f7d66efc4d8251eaf38f4be29127fb59494a3d97b4` |

Все 416 after hashes совпали с actual; единственный дополнительный путь — сам `after-snapshot.json`. Повтор после проверок дал тот же actual digest.

Contract SHA256: **`0752af457127fe59b5feaca2b99ad7a7c800b0f78f7f8c767435eeb8d46f621d`**. Все **173** pinned inputs совпали.

Before→actual: изменены только `PROJECT_STATE.md`, `docs/testing.md`, contract и три существующих Java smoke helpers/tests; добавлены transport и новые handoff/evidence. Append-only prefixes state/testing проверены по hashes. Prepared→before не содержит изменений исходных файлов. Launcher/preflight/wrappers/Python tests, `src/main`, POM, SQL, Compose, acceptance/requirements и прежние manifest-covered evidence/reviews неизменны. Dirty product delta относительно Git HEAD существовал до этого исправления.

**SH-001**

В `FixtureHttpTransport.RequestFactory.createRequest()` exact HTTPS GET allowlist проверяется **до** superclass `createRequest()`/`openConnection()`. Разрешены только fixture authority/port/routes и строгая календарная BNM query; временные TLS-negative `/probe` URI разрешаются явно и затем отзываются.

`prepareConnection()` вызывает Spring superclass, затем явно устанавливает `setInstanceFollowRedirects(false)`. Interceptor повторно проверяет request и закрывает/отвергает все HTTP 300–399. Trust-all, permissive hostname verifier или замена реальных parser/normalizer/persistence не обнаружены.

Cached Spring Web **7.0.8** проверен через `javap -c -p`, exit **0**: superclass действительно открывает URLConnection и включает redirects для GET. Spring context bytecode также подтвердил порядок factory postprocessors → bean postprocessors → ordinary singleton initialization. Hashes проверенных host Spring JAR совпали с pinned runner-cache manifest.

Test-only bean-definition replacement сохраняет настоящий `CatalogHttpClient`, limiter и retries. Четыре pure tests проверяют блокировку до соединения, порядок redirect flags, все 100 статусов 3xx и replacement до создания исходного client bean.

Runtime 302 probe вызывается **до первого upsert**; требует два origin requests, targetRequestCount=0 и отсутствие unmatched requests. Его исполнение пока **NOT RUN**; это обязательный fail-closed этап разрешаемого запуска.

**Фактические локальные проверки**

Все Python commands: `D:/Miniconda3/python.exe -B`, cwd repository root.

| Команда | Наблюдаемый результат |
|---|---|
| `scripts/smoke_preflight.py --spec scripts/smoke/fixture-contract.json --offline` | exit **0**, 173 inputs, READY_FOR_SAFETY_REVIEW, runtime=false |
| `-m unittest discover -s scripts/tests -p test_smoke_preflight.py -v` | exit **0**, **7 tests**, OK, без failures/errors/skips |
| `scripts/smoke.py` | фактический Python exit **2**, NOT_RUN, runtime=false |
| `scripts/update_progress_artifacts.py --check` | exit **0**, `Governance consistency PASS: 47 requirements` |

Python tests использовали `TEMP=TMP=D:/project/scrapping-999/runtime/governance-test-tmp`. Первая shell-обёртка adapter сообщила exit 1; повтор с явным выводом/возвратом `$LASTEXITCODE` подтвердил Python exit **2**.

Все referenced logs существуют. Сохранённые Maven log/XML согласованы: **13 pure Java tests, failures/errors/skips=0**, 27 test sources compiled; Maven BUILD SUCCESS, завершение `2026-10-30T09:46:17Z`. Это проверенная preparation evidence, **не свежий Java rerun**. Cache manifests пересчитаны: 97 distribution, 3457 repository и 1 release file; digests совпали с metadata.

**Изоляция и разрешённые этапы**

Текущий launcher независимо прочитан. Enforced: explicit local Docker pipe; pinned immutable image IDs/`--pull never`; entrypoint/healthcheck overrides; runner network-none; PG в namespace точного runner, UID:GID70:70, owned tmpfs; отсутствие host mounts/ports/socket/capabilities. Exec использует clean environment, проверяет copied-source/cache bytes и запускает offline pure suite **до PG**.

Initializer проверяет effective datasource и owned empty-schema sentinel до DataSource/Flyway. Scheduling processor удаляется до ordinary beans; cleanup observer запрещает неявный purge до SQL. Teardown повторно проверяет exact IDs/labels; shared-resource deletion отсутствует. Deadlines ограничены, teardown failure означает nonzero.

Текущая доступность images и runtime compatibility **UNVERIFIED** до enforced stages; обход через pull/download/host DB запрещён.

Coordinator может сохранить этот ответ дословно в `docs/governance-reviews/fixture-harness-safety-review-2.md`, затем создать `docs/governance-reviews/fixture-smoke-execution-grant.json` с полями:

```json
{
  "verdict": "APPROVE",
  "runtime_authorized": true,
  "independent_reviewer": "/root/fixture_harness_safety_rereviewer; docs/governance-reviews/fixture-harness-safety-review-2.md",
  "spec_sha256": "0752af457127fe59b5feaca2b99ad7a7c800b0f78f7f8c767435eeb8d46f621d"
}
```

Разрешён только bounded command:

```powershell
& D:/Miniconda3/python.exe -B scripts/run_fixture_smoke.py --spec scripts/smoke/fixture-contract.json --execute --approval docs/governance-reviews/fixture-smoke-execution-grant.json
```

Любое identity/guard/TLS/redirect/pure-stage mismatch, skip, timeout или unsuccessful teardown требует остановки без ослабления изоляции. Owner grant уже явный; повторное разрешение владельца не требуется.

**Smoke остаётся NOT RUN. EV-001/MGOV-6 pending execution и последующие независимые reviews; baseline, остальные EV/OP/product gates и 47 неподтверждённых acceptance не закрыты.**
