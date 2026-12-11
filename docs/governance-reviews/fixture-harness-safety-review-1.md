**SAFETY_VERDICT=CHANGES_REQUIRED**

Независимый safety/evidence review для Coordinator и последующего migration_reviewer. Harness не исполнял; файлы не изменял.

**Проверенный snapshot**

- Branch: `master`; HEAD: `623f3d494d864e529a3f032c93646ecfe3ef37e5`; dirty working tree.
- Prepared manifest: **404 файла**, SHA256 `5b1d1358c25bf9e2df161b2e9db16255658b7eef77d36523211f9a1036546ce8`.
- Contract SHA256: `b1508dfd3487df0a5b227e580a3b6f9ddb24e92c84e3ef0aa7175d7f8fb47cb3`.
- Независимый пересчёт всех existing nonignored inputs совпал с prepared manifest; повтор после проверок также совпал.
- Input→prepared: изменены только `PROJECT_STATE.md`, `docs/testing.md`, три smoke adapters; новые пути соответствуют заявленному harness/evidence scope. Все остальные исходные файлы, включая `src/main`, POM, SQL, Compose, owner/assessment sources, прежние evidence и acceptance, неизменны.

Scope guard: **IN_SCOPE** по отдельному разрешению владельца на harness preparation и ограниченное исполнение после независимой проверки изоляции. Это не разрешение product P-* и не acceptance.

**Блокирующее finding**

**SH-001 — FAIL: запрет redirects и exact request allowlist не enforced реальным HTTP transport.**

Места:

- `backend/src/main/java/com/project/scrapping999/http/CatalogHttpClientConfiguration.java:14` — используется обычный `SimpleClientHttpRequestFactory`.
- `backend/src/test/java/com/project/scrapping999/smoke/SmokeSafetyConfiguration.java:77` — `validateBase()` проверяет конфигурационную строку origin.
- `backend/src/test/java/com/project/scrapping999/smoke/FixtureSmokeSupport.java:126` — TLS probes не проверяют redirect rejection.

Независимо прочитан bytecode cached Spring Web **7.0.8**: `SimpleClientHttpRequestFactory.prepareConnection()` вызывает `setInstanceFollowRedirects("GET".equals(httpMethod))`. Следовательно, реальные fixture GET автоматически следуют redirects. Test-only transport override или проверка каждого исходящего URI отсутствуют. Pure test с `/redirect` проверяет недопустимый **base URL**, а не обработку HTTP redirect.

Это расходится с явным safety contract плана: только exact HTTPS authority/port/routes, redirects запрещены. Network-none обеспечивает внешнюю изоляцию и существенно ограничивает последствия; доказательств доступа к shared DB не найдено. Но он не реализует обещанный transport guard и не запрещает переход к другому loopback listener/route.

Минимальная коррекция: **test-only** guarded request transport для настоящего `CatalogHttpClient`/RestClient, сохраняющий стандартную TLS validation и реальные parser/normalizer/validator/persistence. До открытия соединения проверять разрешённые HTTPS tuples/routes; отключить автоматические redirects и отвергать 3xx. Добавить pure negative coverage до PG stage; loopback redirect probe перед upsert должен доказать отсутствие обращения к target. `src/main`/POM менять для этого review не разрешено. После коррекции — новые hashes и fresh safety review.

**Фактические проверки**

Все команды выполнялись из repository root с `D:/Miniconda3/python.exe -B`:

| Проверка | Фактический результат |
|---|---|
| `scripts/smoke_preflight.py --spec scripts/smoke/fixture-contract.json --offline` | exit **0**, 172 pinned inputs, `READY_FOR_SAFETY_REVIEW`, runtime=false |
| `-m unittest discover -s scripts/tests -p test_smoke_preflight.py -v` | Первая попытка: **ERROR**, exit **1**, 14 ошибок setup/cleanup из-за sandbox TEMP; assertions не проверены |
| Та же unittest-команда с `TEMP=TMP=D:/project/scrapping-999/runtime/governance-test-tmp` | exit **0**, **7 tests**, failures/errors/skips=0 |
| `scripts/smoke.py` | фактический Python exit **2**, `NOT_RUN`, runtime=false |
| `scripts/update_progress_artifacts.py --check` | exit **0**, `Governance consistency PASS: 47 requirements` |

`--write-summary` не выполнял: reviewer read-only, acceptance не редактировался.

Сохранённые Maven log/XML согласованы: **9 pure Java tests**, failures/errors/skips=0. Это preparation run, **не текущий повтор Java**. Все referenced command logs существуют; cache manifests содержат 97 Maven-distribution и 3457 repository файлов, их пересчитанные digests совпадают с metadata. Host Spring context/beans/core JAR hashes совпадают с pinned runner-cache hashes. Локальный `javap -c -p` завершился exit 0 и подтвердил порядок factory postprocessors → bean postprocessors → ordinary singleton initialization.

**Проверенные ограничения и пределы**

По источникам launcher enforce: explicit local Docker pipe, immutable image IDs/`--pull never`, override entrypoint/healthcheck, network-none runner, PG в его namespace, UID:GID70:70, owned tmpfs, отсутствие host mounts/ports/socket/privileged, clean execution environment, copied-source/cache hash checks и offline pure stage до PG. Pre-refresh initializer проверяет effective DS/config и DB sentinel до Flyway; scheduling processor удаляется до ordinary beans. Cleanup observer запрещает неявный purge до SQL. Teardown ограничен точными owned IDs с повторной проверкой labels; shared-resource deletion не обнаружен.

Docker processes, backend/DB, TLS generation/listeners, Linux Maven execution и **два main smoke tests — NOT RUN**. Metadata stopped containers не считается runtime PASS. TLS probes и compatibility остаются будущими enforced stages.

**Дальнейший gate**

Текущий execution grant создавать нельзя. После исправления и fresh approval Coordinator должен сформировать grant с `verdict=APPROVE`, `runtime_authorized=true`, реальной identity/path независимого reviewer и **новым** `spec_sha256`; нынешний contract hash для исправленного harness недействителен.

Автоматическая остановка обязательна при несовпадении input/image/cache/ownership/network identity, pure-stage failure/skip, ошибке DS sentinel/scheduling/TLS/redirect guard, timeout, дополнительных suites или unsuccessful teardown. Ослаблять изоляцию, загружать dependencies/images либо переключаться на host DB нельзя.

**EV-001/MGOV-6, остальные EV/OP/product gates и 47 неподтверждённых acceptance этим review не закрываются.**
