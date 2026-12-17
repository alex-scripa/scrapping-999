# Независимая проверка correction snapshot EV-005

Дата проверки: 2026-10-30, завершение около 08:07:41 UTC / 10:07:41 Europe/Bucharest. Роль: evidence_verifier, новый контекст `fork_turns=none`; автором проверяемых изменений не являюсь.

**EV-005 CLOSED только как документальная коррекция.** Acceptance criteria и продуктовые статусы сохранены. Обнаружен **EV-C001: smoke-план не определяет HTTPS/TLS prerequisite для реального detail path**. План остаётся PLAN ONLY; EV-001/MGOV-6 остаётся BLOCKED. Этот отчёт не принимает миграцию или продукт.

**1. Проверенный revision и manifest identity**

Cwd: `D:/project/scrapping-999`.

| Проверка | Наблюдение |
|---|---|
| Branch | `master` |
| HEAD | `623f3d494d864e529a3f032c93646ecfe3ef37e5` |
| Количество commits | 1 |
| Git status, полный untracked inventory | 51 modified tracked, 175 untracked |
| Staged paths | Нет |
| `git config --get core.hooksPath` | Exit 1, stdout пустой: значение отсутствует |
| Python | `D:/Miniconda3/python.exe`, Python 3.14.7 |

HEAD сам по себе не идентифицирует проверяемое содержимое: рабочее дерево dirty.

Независимый hashing выполнялся собственным Python через stdin с `-B`, без исполнения writer verification script. Алгоритм: sorted unique existing Git cached/others non-ignored paths; для каждого файла SHA256 bytes; общий digest — UTF-8 `path + NUL + lowercase SHA256 + LF`.

| Manifest | Entries | Независимо пересчитанный digest |
|---|---:|---|
| Historical migration final | 353 | `14fae5e747a5305eef825b11af1f49a2eac87d2b2c733f6533121eb9b5419ed2` |
| EV-005 before | 355 | `5e53c888906f149f410a25c9aa4d7789233fcc2951057c479703573447972d47` |
| EV-005 after, исключён только self | 360 | `68fdb799af19cad1221207d5d24fdb2c4d3911b59969b6eaf9b6c19dadab5fbd` |
| Текущее дерево, включая after self | 361 | `08aa9b6779efef9cd36a033a4bce8cfbf405b7f75f204662d5593e3160076b2e` |

Все три сохранённых manifest digests совпали с собственным пересчётом. Текущее дерево без `docs/evidence/ev005-2026-10-30/after-snapshot.json` **полностью равно after manifest**, без modified/deleted/unexpected added paths. Повтор перед завершением дал тот же результат.

SHA256 самого after-snapshot.json:

`b57a0c1f371b76e6891f2c1035b2905e8b4b9d84b4956d9adb2331e912f87681`

Предел: manifests охватывают non-ignored Git paths, не ignored runtime artifacts, БД или секреты.

**2. Actual delta и неизменность источников**

Независимый before → current comparison:

Modified existing:

- `AGENTS.md`
- `PROJECT_STATE.md`
- `requirements.md`

Added:

- `docs/smoke-remediation-plan.md`
- `docs/governance-reviews/ev005-correction-handoff.md`
- `docs/evidence/ev005-2026-10-30/before-snapshot.json`
- `docs/evidence/ev005-2026-10-30/after-snapshot.json`
- `docs/evidence/ev005-2026-10-30/checks.json`
- `docs/evidence/ev005-2026-10-30/read-commands.json`

Deleted: **0**.

Остальные **352 before paths совпадают byte-for-byte**, включая:

| Product subtree | Files | Результат |
|---|---:|---|
| backend | 153 | Не изменены |
| frontend | 45 | Не изменены |
| ml | 6 | Не изменены |
| Всего product files | 204 | Не изменены |

Не изменены канонические цели, specification, implementation-plan, acceptance, owner sources/matrix, assessment/migration plan, сохранённые reviewer reports/history, старые input/final/writer-checks, scripts, policy, kit, skills и roles.

Исторический final → before:

- Modified: 0.
- Deleted: 0.
- Added: сам `docs/evidence/migration-2026-10-30/final-snapshot.json` и Coordinator report-intake `docs/governance-reviews/evidence-review.md`.

Это объясняет 353 → 355 entries. Старый final исключал себя и предшествовал сохранению reviewer report. Его нельзя использовать как current manifest после report-intake/correction. Handoff явно проводит эту границу; старые файлы не переписаны.

Сравнение старого input → старого final независимо воспроизвело сохранённый migration delta: 3 modified existing и 20 additions, без удалений. Это проверка исторической manifest structure, а не повторная продуктовая приёмка.

**3. EV-005 — CLOSED, документальная область**

В [requirements.md:158](/D:/project/scrapping-999/requirements.md:158) теперь явно сказано:

> «численный budget OPEN D01» — исторический статус исходной assessment-таблицы до U18

Текущий ceiling 200/min указан в том же Source и сохранён в NFR-001 Acceptance.

Независимая обратная замена единственного нового Source-фрагмента на прежний дала before SHA256 всего requirements.md. Следовательно:

- изменено только это поле Source;
- NFR-001 Acceptance, runtime verification gap и Run evidence не изменены;
- OWN-025 полностью сохранён;
- остальные requirements, SC/milestone mapping и статусы не изменены.

Сверены исходная assessment D01, owner U18 и OWN-025 matrix: исторический выбор числа отделён от текущего ceiling. Требование учитывать общий budget discovery/detail/BNM/retries и необходимость executed limiter evidence сохранены.

Inventory: **47 уникальных ID — 12 REQ, 4 NFR, 26 OWN, 5 TECH**. В acceptance — 47 detail entries, все 47 имеют статус **«Неподтверждено»**. Сам acceptance-файл неизменён:

`5a178b2431199000c8693fd4659931d662ffb35fad9708c037e197b182a0fab1`

**CLOSED относится к неоднозначности текста EV-005. Это не подтверждение runtime limiter или OWN-025 PASS.**

**4. Coordinator workflow и сохранённые ограничения**

Независимая обратная замена нового orchestration paragraph в AGENTS.md на прежний manual-workflow paragraph дала before hash всего файла. Табличные правила сохранены полностью.

PROJECT_STATE.md совпадает с before после удаления только добавленного handoff suffix: подтверждён append-only характер изменения.

Новый workflow соответствует явной инструкции владельца, предоставленной для этой проверки:

- Coordinator использует реальный `agent_type`;
- writers работают последовательно;
- reviewer — новый экземпляр с `fork_turns=none`;
- reviewer независимо читает repo sources и exact snapshot;
- writer/reviewer не изменяют mutable docs одновременно;
- ответы reviewer сохраняются дословно;
- manual sessions остаются fallback;
- writer не принимает собственную работу.

`docs/codex-collaboration.md` byte-for-byte равен kit policy. Утверждение о границах sandbox сохранено: **role text — процессное ограничение, отдельного read-only filesystem sandbox не создаёт**.

Первичный исторический owner chat этим review не аутентифицирован; соответствие оценено относительно явных предоставленных инструкций.

**5. Проверка smoke-плана по реальным исходникам**

[План](/D:/project/scrapping-999/docs/smoke-remediation-plan.md) честно помечен PLAN ONLY / NOT CONFIGURED / NOT RUN. Отсутствие executed smoke само по себе не является новым finding против такого документа.

Обоснованные части плана:

- `CatalogDiscoveryService.java:177` действительно создаёт `https://999.md/ru/<id>`. Перенаправление только GraphQL не изолирует последующий detail.
- `DiscoveryUpsertService` принимает переданный canonical URL. Начать узкий path с реального upsert возможно без production discovery seam.
- `DetailProcessingService.process(1)` читает canonical URL из queue, вызывает реальные parser, normalizer, validator, BNM и persistence.
- BNM клиент использует configurable URL template, текущую Europe/Chisinau date и `Value / Nominal`. Для EUR цена 119000 и rate 20 дают MDL 2380000; один EUR rate используется повторно в рамках обработки.
- Persistence содержит source identity, sale/rental routing, price history, snapshot и FIRST_SEEN path.
- Указанные GET listings/detail/price-history и scraping-runs observations endpoints существуют.
- `@EnableScheduling` включён глобально. `DiscoveryObservationService` — самостоятельный service с `@Scheduled`; scraping.schedule.enabled=false его не отключает.
- `page()` применяет retention cutoff до DELETE, purge отдельно удаляет старые observations. Проверять API cutoff до явного purge и сохранять run aggregates — содержательно верно.
- Обычные datasource defaults и root Compose ведут к обычной DB/persistent volume. План правильно запрещает их использование.
- Testcontainers integration tests имеют `disabledWithoutDocker=true` и destructive DELETE; они не являются готовым безопасным универсальным harness.

Предложенное удаление Scheduled processor definition через test-only static BeanFactoryPostProcessor — конкретный кандидат. Его работоспособность и порядок против cached Spring implementation **UNVERIFIED**; документ правильно делает независимое source review и pure safety probe обязательными до backend startup.

DB/Docker/egress preconditions описаны достаточно конкретно для последующей подготовки: local-only Docker context, cached pinned images, network none/shared owned namespace, loopback binding, отсутствие published ports/host mounts/socket, tmpfs DB, generated credentials, pre-Flyway identity/sentinel/schema checks, env allowlist, bounded execution и teardown только по exact IDs/labels. Их исполнение и Docker compatibility **NOT RUN**. DB UID/tmpfs permissions и реальные flags остаются обязательными preparation checks, как и указано в плане.

Будущие preflight/launcher/test/profile/HTML/XML files действительно отсутствуют. Существуют только текущие smoke adapters. Предлагаемые команды поэтому являются будущими интерфейсами; они не выдаются за выполненные. Maven `-o` с exact selected tests и fail-if-no-tests согласуется с объявленным стеком, но cache/image availability не проверена.

Узкий path не закрывает весь MGOV-6. План явно сохраняет gaps transitions/404/source-vs-FX/frozen rows/ownership/checkpoints/sort/NULL/keyboard и отдельные owner/product gates.

**6. Новый finding**

**EV-C001 — MEDIUM, OPEN: в плане отсутствует обязательный HTTPS/TLS fixture contract для detail ingestion**

Evidence:

- [ListingValidator.java:16](/D:/project/scrapping-999/backend/src/main/java/com/project/scrapping999/detail/ListingValidator.java:16) принимает canonical URL только со scheme `https`.
- [DetailProcessingService.java:74](/D:/project/scrapping-999/backend/src/main/java/com/project/scrapping999/detail/DetailProcessingService.java:74) сначала загружает detail.
- [DetailProcessingService.java:86](/D:/project/scrapping-999/backend/src/main/java/com/project/scrapping999/detail/DetailProcessingService.java:86) затем проверяет canonical URL, до BNM/persistence.
- При CatalogContractException queue переводится в FAILED, `failed++`.
- [План:7](/D:/project/scrapping-999/docs/smoke-remediation-plan.md:7), будущие файлы и startup prerequisites предусматривают loopback detail/BNM HTTP и WireMock, но не определяют HTTPS listener, certificate identity, SAN/trust или способ применения test-only trust к реальному HTTP client.

Следствие: обычный `http://127.0.0.1:<port>/...` может успешно вернуть HTML, но реальный validator отклонит его; assertions completed=1/BNM GET=1/persistence не выполнятся. Если подразумевается HTTPS, обязательные TLS prerequisites пока не заданы.

Точечная correction плана:

- явно выбрать detail canonical URL `https://127.0.0.1:<fixture-port>/...`;
- описать fixture HTTPS listener и certificate с подходящей identity/SAN;
- задать узко ограниченный test-only trust для реального client, без отключения hostname/certificate verification и без production edits;
- включить TLS fixture/trust artifacts в будущий файловый scope, hashes/preflight и negative guard cases;
- сохранить это будущим preparation/review prerequisite.

**Для закрытия этого документального finding executed smoke не требуется.** Нужна конкретизация плана, затем независимая проверка изменённого snapshot. Production milestone или изменение ListingValidator этим finding не запрашиваются.

**7. Реальные команды и пределы результатов**

Все последующие shell calls выполнялись с `login=false`.

| Собственная команда/проверка | Exit | Наблюдение |
|---|---:|---|
| `git branch --show-current`, `git rev-parse HEAD`, status/index/count queries | 0 | Revision/status приведены выше |
| `git config --get core.hooksPath` | 1 | Значение отсутствует |
| `D:/Miniconda3/python.exe -B --version` | 0 | Python 3.14.7 |
| `D:/Miniconda3/python.exe -B scripts/update_progress_artifacts.py --check` | 0 | `Governance consistency PASS: 47 requirements` |
| `D:/Miniconda3/python.exe -B scripts/check_migration_scope.py` | 1 | Unauthorized additions, неподдержанные editor links в verbatim report, `final manifest stale` |
| Собственные read-only Python hash/delta/reverse-text/inventory/link checks | 0 у завершённых повторов | Результаты приведены выше |
| Read-only parsing historical Surefire XML | 0 | 21 XML / 70 tests / 1 failure / 0 errors / 0 skipped |

Scope checker не исправлялся и не объявляется PASS. Его nonzero воспроизводит итоговый writer record. Он проверяет старый Session C allowlist/final; новые report/correction paths за его пределами. Исторический final действительно не является current.

Editor links вида `/D:/...:line` старый relative-link checker разрешает некорректно. Собственная нормализация Windows editor paths подтвердила существование всех 14 целей в verbatim evidence-review.md; отчёт не изменялся. В текущих modified/new Markdown также отсутствующих link targets не обнаружено.

Собственные ошибки проверки сохранены в интерпретации:

- Первый shell с login profile вывел conda startup error; общий shell exit был 0. Это environment ERROR, не успешная инициализация conda.
- Первая вспомогательная Python-команда после успешного hashing завершилась exit 1 из-за неверного предположения о структуре старого writer JSON. Metadata extraction затем повторена успешно с действительным ключом `results`; hashing также повторён успешно.
- Один exploratory `rg` включал ошибочно предположенный путь `DetailOnStartupRunner.java` и сообщил, что файла нет. Последующий `rg --files`/source search установил реальный startup runner — `DiscoveryOnStartupRunner`. Это ошибка моего запроса, не ложный path claim документов.

Изучены 6 correction check records и 15 старых writer results. Новые записи сохраняют exit 0 validator, exit 1 scope checker, exit 2 placeholder и exit 0 inline assertions. Их воспроизводимые scope/hash/validator результаты независимо подтверждены; историческая последовательность каждого запуска по JSON отдельно **UNVERIFIED**.

`scripts/smoke.py` в этом review **не запускался**: прочитан исходник с единственным NOT CONFIGURED output и `sys.exit(2)`. Сохранённый writer exit 2 согласуется с кодом, но не является новым executed smoke.

Governance unit suites, OSM test, Maven/backend/frontend/API/БД/Docker/HTTP/training/deployment — **NOT RUN в этой проверке**.

Исторический Surefire failure:

`ManualCatalogSmokeTest.publicCatalogPagesOneAndTwoAreAccessibleAndDistinct`

XML manifest по filenames+hash:

`073f560df5d065b796c0f887cc6f2011e179b806318c85020a1706e4e1fd70e7`

Он совпадает с прежним report. Suite timestamps отсутствуют; текущая revision identity этого исторического run не доказана. Это не current product PASS и не доказательство текущего regression failure. CI files под `.github`/`.gitlab` не обнаружены.

**8. Сохраняемые findings и gates**

| Finding | Текущий вывод |
|---|---|
| EV-001 | **OPEN / BLOCKER:** isolated smoke отсутствует; MGOV-6 не выполнен |
| EV-002 | **OPEN:** retention cutoff/independent scheduled DELETE и конфликт F13 сохранены; cleanup isolation не исполнена |
| EV-003 | **OPEN:** `TRAINING_WHERE` active SALE и `historicalReplayAvailable=false` не доказывают historical/rental training |
| EV-004 | **OPEN coverage gap:** OSM fixture test ранее SKIP при отсутствии osmium; нового executed evidence нет |
| EV-005 | **CLOSED только документально:** исторический OPEN квалифицирован, 200/min и runtime acceptance неизменны |
| EV-C001 | **OPEN:** требуется точечный HTTPS/TLS contract в plan-only документе |

OP-10/MGOV-4, остальные обязательные MGOV-6 checks, MGOV-9 и продуктовая приёмка сохраняются. Все 47 acceptance statuses остаются неподтверждёнными.

Репозиторий, evidence и отчёты мной не изменялись. `--write-summary`, `--write-manifest`, installer apply, commit/push/hooks и сетевые операции не выполнялись. Отчёт передан Coordinator для дословного сохранения и последующей передачи fresh migration_reviewer после обработки EV-C001.
