**RESULT=VERIFIED_NARROW_SMOKE**

Независимый evidence_verifier: `/root/fixture_runtime_evidence_review`. Read-only проверка; применён `smoke-verification`. Docker, Maven runtime, backend/БД, сеть и listeners повторно не запускались; файлы не изменялись.

**Snapshot и происхождение**

HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`, branch `master`, workspace dirty, index пуст. Проверен запуск [smoke-20261030T102452Z-49e20c3e](docs/evidence/smoke-20261030T102452Z-49e20c3e/result.json), завершённый `2026-10-30T10:25:40Z`: **exit 0**, duration `47.286s`.

Независимый пересчёт SHA256 подтвердил:

| Объект | SHA256 / результат |
|---|---|
| Текущий contract | `016429210d6a359c62c26c2bb1e8188eb383422c901ccdbcb768bcdcbcadec10`; все **177 pins** совпали |
| Grant | `e851958c75d10f3276ffc7431ffa278ce2206c98984c2d5e54008451b548a96a`; совпадает с result, разрешает именно этот contract |
| Run input manifest | **513 files**, `da77456bacbcc06353f5f8ad0a55b254eea68dd665a43a2d31361584700cc159`; все текущие bytes совпали |
| Current manifest | **528 files**, `996f171527eba99a54e2bd7d4c194e0d730e36b3a2b69f82d777390fd8874cc2`; единственные additions — 15 файлов этого run |
| Output manifest | `27d1d848681695bab4cb046c3813ba5887f40d5db849acf3599435d7581efe11`; все **14 entries** совпали, отсутствующих/лишних файлов нет |
| Events | `982a61258ef05ffdd78c2f9ecac6b9857649cf437bd53aa6f92d2784dcf45c71` |

Current digest повторно проверен после review и сохранился.

Относительно `fixture-harness-2026-10-30/input-snapshot.json` все **204 существовавших backend/frontend/ml paths**, оба Compose, POM, production sources/config, SQL migrations, owner requirements/matrix, requirements и acceptance неизменны. Все 11 новых backend paths находятся в test sources/resources.

**Фактическое исполнение**

Согласованы `result.json`, события Maven и JUnit XML:

- Pure safety: **15 executed, failures/errors/skipped=0**, BUILD SUCCESS.
- Main smoke: ровно **2 executed, failures/errors/skipped=0**, BUILD SUCCESS.
- Оставшийся pure `.txt` в `junit/` относится к предыдущему stage этого же run; main XML ровно два, лишнего executed suite нет.
- Runtime: Temurin `25.0.4+7`, Maven `3.9.16`, offline `-o`, exact selected tests, explicit enable flag и truststore.

Прочитаны tests, bootstrap, guard, HTTPS server/transport и соответствующие production services. Ingestion выполняет real upsert дважды → одну natural-key queue row → HTTPS detail/BNM → parser/normalizer/validator/persistence → PostgreSQL → GET listings/detail/history. Assertions проверяют один detail request, один BNM request, отсутствие unmatched requests, EUR `119000`, rate `20`, MDL `2380000`, area `57`, history/snapshot/lifecycle.

Cleanup test проверяет две физические observations, API cutoff до удаления, затем ровно один deliberate real purge: **2→1 rows**, API неизменен, aggregates сохранены, automatic cleanup `0`, explicit cleanup `1`.

Обе отдельные disposable БД проходят pre-refresh database/user/address/port/token/case/sentinel/empty-public guards и получают **19 успешных Flyway migrations**. Scheduling processor отсутствует; unarmed purge перехватывается до SQL.

Positive TLS, wrong-SAN и untrusted-issuer assertions исполнены; отрицательные probes требуют `SSLHandshakeException` и пустой request journal. Redirect probe отвергнут до upsert, **targetRequestCount=0**. Production `CatalogHttpClient` работает через проверенный test transport с exact loopback allowlist.

**Изоляция и очистка**

Сохранённые inspect/events подтверждают pinned images, runner `network=none`, PG в namespace exact runner, loopback-only PG, tmpfs, отсутствие host binds/published ports, ownership labels. Network-interface/default-route probe завершился exit 0. Readiness сначала дал два exit 2, затем exit 0; это сохранённые readiness retries.

Оба exact owned container ID удалены: две команды `rm -f`, обе exit 0 с ожидаемым ID; `teardown_errors=[]`. Рабочая БД независимо не запрашивалась.

Экспортированы только public certificates/hashes. PEM hashes совпали, server SAN=`127.0.0.1`; private keys/PKCS12 не экспортированы. Найденные password fields в events/JUnit redacted; private-key markers отсутствуют.

**История и свежие проверки**

Предыдущие результаты сохранены:

- `095441`: **UNAVAILABLE/exit2**, отсутствующий cached Surefire provider.
- `100149`: **UNAVAILABLE/exit2**, отсутствующий cached JUnit launcher.
- `100653`: **FAIL/exit1**, два main ERROR из-за Jetty.
- `101922`: **FAIL/exit1**, два pre-refresh identity ERROR.

Они не переобозначены PASS. Все прежние bytes входят в проверенный run input.

Свежие команды из repo root:

| Команда | Exit / наблюдение |
|---|---|
| `git rev-parse HEAD`, `git branch --show-current`, `git status --porcelain=v1`, `git diff --cached --name-only` | 0; revision/dirty state/index проверены |
| `D:/Miniconda3/python.exe -B scripts/smoke_preflight.py --spec scripts/smoke/fixture-contract.json --offline` | 0; READY_FOR_SAFETY_REVIEW, 177 files, runtime=false |
| `D:/Miniconda3/python.exe -B scripts/update_progress_artifacts.py --check` | 0; consistency PASS:47 |
| Python stdin hash/XML/event audits | 0; результаты выше |

Одна вспомогательная попытка чтения canonical docs дала **ERROR/exit1, cp1251 decoding**; повтор с UTF-8 завершился exit0. CI files под `.github` не обнаружены; CI PASS не заявляется.

**Границы verdict**

Новых material EVR findings нет. Для EV-001 наличие исполненного isolated smoke подтверждено **только в scope этих двух tests**; полное закрытие EV-001/MGOV-6 автоматически не следует.

EV-002 retention/F13 остаётся; подтверждена fixture isolation, не принятие retention policy. EV-003 historical/rental training и EV-004 OSM coverage остаются неподтверждёнными. Полные ML/UI/regression проверки этим run не покрыты. OP-01…10, MGOV-4 и MGOV-9 сохранены. Все 47 acceptance statuses остаются «Неподтверждено». Migration PASS и product COMPLETE не объявляются.
