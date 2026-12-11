# Brownfield assessment — ASSESSOR

> Дополнение 2026-10-29: после исходной оценки владелец уточнил цель первой версии. Читайте [решения владельца](owner-requirements.ru.md), [черновик матрицы](owner-requirements-matrix.md) и дополнение в конце этого файла. Основной текст от 2026-10-28 сохранён как исторический snapshot: его OPEN и «обучение позже» не заменяют более поздние ответы владельца. Новых product test runs эта подготовка handoff не содержит.

Дата: 2026-10-28 (Europe/Bucharest). Режим: BROWNFIELD, ручная Session A. Это оценка, не независимый review и не принятая governance baseline. Миграция не начата.

## 1. Baseline и ограничения

- Репозиторий: `D:\project\scrapping-999`; branch: `master`.
- HEAD: `623f3d494d864e529a3f032c93646ecfe3ef37e5`.
- Единственный коммит в доступном `git log`: `623f3d4`, 2026-09-06T18:16:27+03:00, `Initial research platform implementation`. Более ранний путь реализации из Git восстановить нельзя.
- На входе: 51 modified tracked file, 45 untracked entries по `git status --short` (каталоги могут сворачиваться в одну запись). Нет staged изменений. Точный список приведён в приложении A.
- Это **HEAD + dirty working tree**, а не реализация одного SHA. Незакоммиченные V12–V19, новые сервисы, тесты, карта и документы входят в наблюдаемую реализацию, но не в HEAD.
- До записи документов сняты SHA-256 318 доступных Git tracked/untracked файлов вне ignored runtime. Контрольные суммы ключевых источников приведены в приложении B. Это позволяет отличить исследованный текст от будущих изменений; не заменяет сохранённый полный snapshot.
- Только два разрешённых документа создаются этой сессией. Код, конфиги, агенты, hooks и skills не изменяются; commit/push и обращения к живой БД/999.md не выполняются. `.env` и содержимое backup не читались.
- Прочитаны [START_HERE_RU](../governance-migration-kit/START_HERE_RU.md), [manual sessions](../governance-migration-kit/prompts/MANUAL_CODEX_SESSIONS.md), [Session A](../governance-migration-kit/prompts/SESSIONS/01_ASSESSOR.md), [assessment prompt](../governance-migration-kit/prompts/01_ASSESS.md), [роль](../governance-migration-kit/agents/governance_assessor.toml), README/FAQ kit и его основные шаблоны. Корневого COLLABORATION_POLICY.md нет; прочитана [политика внутри kit](../governance-migration-kit/COLLABORATION_POLICY.md). Для этой сессии действуют явные ограничения пользователя и manual workflow: без делегирования и самопроверки в роли reviewer.

## 2. Источники истины и provenance

CONFIRMED означает факт непосредственно в указанном источнике; это не означает подтверждение владельцем или успешную эксплуатацию. DERIVED — вывод из источников; OPEN — отсутствует доказательство/решение. Kit определяет процедуру, не цели продукта. WT ниже означает рабочее дерево этой даты; HEAD — SHA из §1.

| ID | Источник / revision | Что подтверждает | Уверенность и предел |
|---|---|---|---|
| S01 | README.md в HEAD, `git show HEAD:README.md` | Исследовательская платформа публичной недвижимости Молдовы, EDA/ML-ready данные, история и безопасный сбор | CONFIRMED как самый ранний доступный intent; исходный авторский brief и approval отсутствуют |
| S02 | [architecture](architecture.md), [phase-3 contract](phase-3-sale-rental-data-contract.md), [phase-3 processing](phase-3-detail-processing.md), HEAD/WT | Разделение discovery/detail, natural key, sale/rental, privacy, история, SQL ML views | CONFIRMED содержание; реальное выполнение контрактов требует тестов |
| S03 | [catalog investigation](999-md-catalog-investigation.md), HEAD/WT; дата текста 2026-08-06 | Исследование HTML/GraphQL, клиентский контракт, исходный лимит 40/min | CONFIRMED исторический отчёт, не свежая проверка внешнего сайта |
| S04 | [README](../README.md), [overview](PROJECT_OVERVIEW.md), [current system](CURRENT_SYSTEM.md), WT | Текущая формулировка research goal, UI/API, ограничения | CONFIRMED документы; «implemented» не равно accepted |
| S05 | [automated collection](AUTOMATED_COLLECTION.ru.md), [geo](GEO_ML_FEATURES.ru.md), WT untracked | Расписание, checkpoints, refresh и локальный OSM | CONFIRMED описание + соответствующий код; approval OPEN |
| S06 | [ML roadmap](ML_ROADMAP.ru.md), WT untracked | Asking-price target, ограничения as-of, benchmark/shadow позднее | CONFIRMED как roadmap; не обязательство обучить модель сейчас |
| S07 | [business model](BUSINESS_MODEL.ru.md), WT untracked, дата текста 2026-10-17 | Estate Pulse, B2B/B2C, отчёты, расширение, предлагаемые цены и пилот | CONFIRMED гипотезы, документ прямо отрицает поручение реализовать их |
| S08 | backend/src/main, frontend/src, docker-compose*.yml, WT | Текущая реализация и side effects, перечисленные в §5 | CONFIRMED статическое наблюдение, не end-to-end PASS |
| S09 | backend/src/test; backend/target/surefire-reports, ignored локальные файлы | Набор проверок и сохранённые результаты | CONFIRMED артефакты; нет связи с точным dirty snapshot |
| S10 | runtime/sample-audit.json; outputs/sample-audit-20260808/verification-summary.txt | Ручной аудит 50 строк от 2026-08-08 | CONFIRMED исторический run, не репрезентативность всех данных |
| S11 | [AGENTS.md](../AGENTS.md), WT untracked + явные инструкции владельца в этом чате | Сортировка всех таблиц, defaults, server allowlist, NULL last, доступность | CONFIRMED действующая процедурная/интерфейсная граница |
| S12 | Git history/status и проверка путей §1/§8 | Нет PROJECT_STATE, goals/requirements/spec/plan/acceptance baseline, CI workflow | CONFIRMED в исследованном репозитории; внешние issues/chats не предоставлены |

Отдельного исходного ТЗ, утверждённых issue/PR/ADR, решения владельца о scope и исторических review-вердиктов не найдено. Git не содержит ссылок на цепочку согласований. Внешние страницы, цитируемые проектом, заново не проверялись: эта оценка описывает источники репозитория и не подтверждает актуальность внешних правил/лицензий.

## 3. Original Goal / Current Effective Goal / Goal Drift

**Original Goal — DERIVED из S01/S02:** воспроизводимо собирать публичные неперсональные объявления квартир и домов Молдовы с 999.md, сохранять идентичность объявления, нормализованные характеристики, цены/историю, готовить данные для EDA, feature engineering и будущих ML-экспериментов. Обоснование прямо присутствует в первом доступном README; первоначальность относительно отсутствующего авторского ТЗ — OPEN.

**Current Effective Goal — DERIVED из S04–S06/S08:** тот же исследовательский контур плюс долговечное автоматическое обновление, более осторожная доступность, пространственная аналитика/OSM, замороженные примеры датасета с target ASKING_PRICE_MDL. Обучение, serving и автоматическое продвижение моделей отсутствуют в проверенном контуре; roadmap явно откладывает их.

**Drift:** подтверждённого изменения основной цели нет. Расширение реализации относительно HEAD есть; полномочие считать эти расширения принятым scope — OPEN. Estate Pulse — отдельная продуктовая гипотеза, а не замена research goal.

| ID | Расхождение | Наблюдение / источник | Классификация / решение |
|---|---|---|---|
| D01 | HTTP budget | S03: 40/min, 1.5s; HEAD README и WT CURRENT_SYSTEM/architecture: 100/min, 600ms; WT README/overview/application.yml/Compose: 200/min, 300ms | CONFIRMED документационный/конфигурационный drift. OPEN какой лимит утверждён владельцем; ничего не «исправлялось» |
| D02 | Деактивация после 404 | WT README/CURRENT_SYSTEM ещё описывают деактивацию по 404; ListingAvailabilityService и V18 требуют 3 подтверждений с интервалом >=24h, legacy inactive выделены отдельно | CONFIRMED изменение семантики, документальная синхронизация и acceptance OPEN |
| D03 | Аренда | README/overview выделяют daily/monthly; phase-3 contract, OfferType и classifier предусматривают weekly/long-term/other | CONFIRMED различная полнота контрактов, OPEN окончательный перечень и критерии для UNKNOWN |
| D04 | «Исторический ML dataset» | S06 и DatasetProfileService явно `historicalReplayAvailable=false`; текущий geo feature store хранит последнее состояние | CONFIRMED предел реализации. Замороженный выпуск не доказывает отсутствие temporal leakage |
| D05 | Geography scope | Исходный сбор — квартиры/дома по Молдове; бизнес-гипотеза — квартиры на продажу в городе Кишинёве | Не доказанный goal drift: S07 не утверждён. Не сужать сбор без решения |
| D06 | Геослой | HEAD: grid без внешних POI; WT: локальный PBF импорт, Leaflet карта, geo features V12/V14 | CONFIRMED расширение, DERIVED совместимость с research intent, scope approval OPEN |

## 4. Candidate success criteria и требования

Это **кандидаты**, не принятый requirements.md и не acceptance matrix. Нельзя вычислять процент готовности до проверки полного инвентаря и решений владельца. «Есть код/тест» ниже означает наличие реализации/проверки, а не выполнение требования.

| SC | Кандидат результата | Источник / происхождение | Как доказывать |
|---|---|---|---|
| SC-001 | Повторяемый сбор не создаёт второе объявление того же источника/ID и сохраняет наблюдения | S01/S02 CONFIRMED текст, DERIVED критерий | Fixture discovery повторно + PostgreSQL integration |
| SC-002 | Поддерживаемые sale/rental предложения дают согласованные поля, subtype, цену и историю | S01/S02 | Parser/normalizer + transactional integration по типам |
| SC-003 | Исследователь получает проверяемую EDA/feature/dataset версию без удаления исходных строк | S01/S04/S06 | SQL/API fixtures, frozen dataset, provenance; as-of отдельно |
| SC-004 | Оператор видит результат, ошибки и отмену сбора при соблюдении границ доступа | S01/S02/S03 | Fault fixtures, cancellation/recovery integration, UI smoke |
| SC-005 | Таблицы сортируются целиком по понятному порядку, доступны клавиатурой | S11 CONFIRMED требование | Полный UI inventory, server pagination, NULL cases, keyboard smoke |

В следующей таблице Java paths сокращены относительно `backend/src/main/java/com/project/scrapping999/`, tests — относительно `backend/src/test/java/com/project/scrapping999/`. Все кандидаты требуют принятия в MGOV-1/2.

| ID → SC | Кандидат / происхождение | Реализация WT | Тест / evidence gap |
|---|---|---|---|
| REQ-001 → SC-001 | Discovery apartments/houses, канонический URL, oldest-first; S01/S03 CONFIRMED | infrastructure/graphql/GraphQlCatalogClient.java; discovery/CatalogDiscoveryService.java; application.yml | infrastructure/graphql/GraphQlCatalogClientTest; discovery/CatalogDiscoveryServiceTest; живой контракт не перепроверен |
| REQ-002 → SC-001 | Idempotent natural key, терминальные states сохраняются; S02 CONFIRMED | discovery/DiscoveryUpsertService.java; ListingDiscoveryQueueRepository.java; V1–V3 | DiscoveryQueueRepositoryIntegrationTest; свежий PostgreSQL run отсутствует |
| REQ-003 → SC-002 | Detail отдельно от discovery, классификация/normalization/validation; S02 CONFIRMED | detail/DetailProcessingService, DetailPageParser, PropertyNormalizer, OfferTypeClassifier | DetailPageParserTest, PropertyNormalizerTest, OfferTypeClassifierTest, DetailProcessingServiceTest; D03 OPEN |
| REQ-004 → SC-002 | Исходная валюта, dated BNM rate и MDL, subtype атомарно; S01/S02 CONFIRMED | detail/BnmExchangeRateClient, ListingPersistenceService; V4/V6/V7 | ListingPersistenceIntegrationTest; отдельное покрытие отказов BNM/дат курса требует инвентаризации |
| REQ-005 → SC-002 | Цена, snapshots/lifecycle сохраняются при изменениях; S01/S02 CONFIRMED | ListingPersistenceService; V11/V18 | ListingPersistenceIntegrationTest; source price vs FX проверять отдельно; immutable replay всех полей не доказан |
| REQ-006 → SC-004 | Асинхронные jobs, counters/events/cancel; S01/S02 CONFIRMED | scraping/ScrapingJobService; api/ScrapingJobController; V8/V9; CollectionView.vue | DetailProcessingServiceTest частично; UI cancel/recovery end-to-end не выполнен |
| REQ-007 → SC-003 | Search/filter/pagination, detail, EDA/quality UI/API; S01/S04 CONFIRMED | api/PropertyListingQueryService, EdaQueryService, FeatureAssociationService; frontend/src/router.ts | PropertyListingQueryServiceTest, EdaQueryServiceIntegrationTest; frontend имеет build script, test script отсутствует |
| REQ-008 → SC-003 | Rebuildable features, duplicate candidates, profiles; S01/S04 CONFIRMED | data/DerivedFeatureService, DuplicateDetectionService, DatasetProfileService; V11 | DataIntelligenceServiceIntegrationTest; accuracy dedup/coverage на размеченной выборке OPEN |
| REQ-009 → SC-004 | Durable schedule, incremental/full checkpoints, refresh, stale recovery; S05 DERIVED scope | scraping/ScrapingSchedule, ScheduledWorkQueueService, StaleJobRecoveryService; DiscoveryScanPlanner; V16/V17/V19 | ScrapingScheduleTest, DiscoveryScanPlannerTest, DiscoveryQueueRepositoryIntegrationTest; process restart/один scheduler не доказаны текущим run |
| REQ-010 → SC-003 | Map, локальные OSM POI, versioned comparables; S05 DERIVED scope | api/ListingMapQueryService; data/GeoModelFeatureService/Calculator; ml/geo/import_osm_pois.py; V12/V14; MapView.vue | ListingMapQueryServiceTest, GeoModelFeature*Test; Python тест §7; runtime PBF без проверенной связи с dataset |
| REQ-011 → SC-002 | 3 spaced 404, legacy availability, source price semantics; S06 DERIVED scope | ListingAvailabilityService; ListingPersistenceService; V18 | ListingPersistenceIntegrationTest и DiscoveryQueueRepositoryIntegrationTest содержат связанные сценарии; актуальное прохождение OPEN |
| REQ-012 → SC-003 | Frozen SALE dataset examples, asking-price target, grouping/version metadata; S06 DERIVED scope | DatasetProfileService; V18 dataset_profile_listing; DataIntelligenceController | DataIntelligenceServiceIntegrationTest; строгий historical replay/temporal benchmark не выполнен |
| NFR-001 → SC-004 | Shared limiter, bounded retry, Retry-After, stop anti-bot; S01–S03 CONFIRMED, численный budget OPEN D01 | http/GlobalRequestLimiter, CatalogHttpClient, CatalogHttpClientConfiguration | ScrapingHttpRateConfigTest; полное fault/rate regression evidence отсутствует |
| NFR-002 → SC-002/003 | Неперсональные sanitized данные; без фото/контактов/обхода; S01/S02 CONFIRMED | detail/DescriptionSanitizer, ListingPersistenceService snapshot whitelist | Fixture parser/normalizer тесты есть; отдельный негативный privacy regression pack не доказан |
| NFR-003 → SC-003 | Analytical cleaning не удаляет source listings, dedup только candidates; S01/S02 CONFIRMED | data/DuplicateDetectionService, DatasetProfileService; V11 | Integration tests есть; отделять замену subtype/атрибутов от удаления источника |
| NFR-004 → SC-005 | Sort defaults/direction, server allowlist, NULL last, keyboard; S11 CONFIRMED | api/PropertyListingQueryService:270+, ListingMapQueryService:210+, discovery/DiscoveryObservationService; SortableHeader.vue; sortableTable.ts | Статически defaults firstSeenAtAsc / activeDesc / pageAsc; native button + aria-sort; исчерпывающий table audit/UI smoke отсутствует |

Traceability сейчас заканчивается на коде и именах тестов: Goal → SC → REQ/NFR — предложено здесь; → milestone — реконструкция §6; → implementation/test — таблица; → актуальный run/review — пробел. ID не означают новые обязательства и не разрешают продуктовую работу.

## 5. Архитектура Current vs Planned и критические side effects

**Current, статически CONFIRMED (S08):** Java 25 / Spring Boot 4.1.0 / JPA+JDBC / Flyway; Vue+TypeScript/Vite/Chart.js и Leaflet; PostgreSQL 17. Compose — три базовых сервиса, geo importer отдельным opt-in Compose. SQL миграции V1–V11 в HEAD, V12–V19 только WT; их наличие не доказывает применение к БД.

Поток: публичный GraphQL → idempotent queue → последовательные detail GET → parse/classify/normalize/validate → transactional current listing + sale/rental + история/снимки → derived EDA/features/API/UI. Natural key — source + source_listing_id; физический объект — отдельная кандидатная группировка, не замена исходного ID.

WT добавляет persistent scheduled requests, checkpoint planner (full при первом скане/уменьшении count/истечении периода; иначе tail overlap), наблюдения discovery, availability policy, frozen training rows и ownership recovery. Расписание по умолчанию выключено; defaults application.yml/Compose — 800 refresh rows, HTTP 200/min; fallback конструктора ScrapingSchedule — 2000. Различать effective config и fallback. Документация требует одного scheduler instance; distributed coordination не принята.

**Критические данные:** queue ownership/status, job/run counters, исходные amount/currency и dated rates, price intervals, content fingerprints, sanitized raw payloads, snapshots, lifecycle, OSM SHA/method version, dataset frozen features/group keys. DatasetProfileService явно фиксирует advertised asking price и отсутствие historical replay.

**Side effects, требующие изоляции будущих проверок:**

- Запуск backend может применить Flyway; startup jobs/расписание зависят от конфигурации. Обычный health-check против неизвестного окружения не заменяет изолированный smoke.
- Discovery/detail вызывают внешние 999.md/BNM и меняют operational БД; rebuild/backfill endpoints и профиль датасета тоже пишут данные.
- ListingPersistenceService заменяет атрибуты и несовместимый subtype внутри транзакции; это не удаление исторического source listing.
- DiscoveryObservationService имеет retention cleanup (default 30 дней); наблюдения скана не бессрочный audit trail.
- OSM importer импортирует локальный PBF в PostgreSQL, а geo rebuild пересчитывает слой. Наличие файла не означает успешный импорт.
- Leaflet UI и providers карт — отдельная внешняя зависимость; исходный «без внешних geo calls» относился к backend grid, его нельзя распространять на всю новую UI-карту.

**Planned, не реализовано/не принято:** append-only as-of feature history и replay, leakage-safe temporal/spatial benchmark, baseline models, experiment tracking, registry, shadow/canary/prediction API (S06). MLflow — предложение, не установленная обязательная архитектура. Auth/public serving, saved reports, PDF, коммерческие роли/оплаты и extension — гипотезы S07, не текущая acceptance. Численные метрики ML, SLA и коммерческие результаты владельцем не приняты.

## 6. Исторические, текущий и будущие milestones

В проекте нет принятого implementation-plan/PROJECT_STATE с milestone ID, Exit Gates и независимыми verdicts. Нельзя ретроспективно назвать legacy phases COMPLETE по правилам нового kit.

| Период / условное имя | Источник | Реально доказано | Не доказано |
|---|---|---|---|
| Historical H-CATALOG, исследование 2026-08-06 | S03, старые manual reports | Датированный текст о HTML/GraphQL и локальные результаты | Свежий live контракт; исходный HTML smoke имел failure |
| Historical H-DETAIL, «Фаза 3» | phase-3 docs, V4–V7, HEAD | Контракт sale/rental, код и fixtures | Дата отдельного завершения, владелец/gate/review |
| Historical H-RESEARCH | единственный HEAD, V8–V11, README/UI/EDA | Код платформы включён в initial commit | Подтверждённое выполнение полного исходного ТЗ |
| Current candidate C-DATA-RELIABILITY | WT V12–V19; S05/S06; карта/sorting | Есть расширения geo, schedule, lifecycle, dataset и тесты | Принятое имя/граница текущего milestone, согласования, свежая регрессия |
| Future F-ASOF | S06 | Явно описан пробел исторической пригодности | Implementation и acceptance |
| Future F-BENCHMARK / F-SERVING | S06 | Предлагаемые этапы и ограничения | Run artifacts обучения, model metrics/approval |
| Future business exploration | S07 | Гипотезы Estate Pulse | Поручение, спрос, оплаты, лицензионная готовность |

H-*/C-*/F-* — только метки этой реконструкции, не существующие milestone IDs. **Текущий формальный milestone: OPEN / не установлен.** Текущая разрешённая работа — assessment; после review возможна MGOV baseline, продуктовые milestones не начинаются.

## 7. Проверки, reports и run artifacts

### Выполнено в этой сессии

1. Git read-only: `git status --short`, `git branch --show-current`, `git rev-parse HEAD`, `git log -15 --date=iso-strict --format='%h %ad %s'`, `git show HEAD:README.md`, `git show HEAD:docs/architecture.md`, `git diff --stat`. Результаты §1; diff — 51 files, 2486 insertions, 244 deletions; Git предупредил о LF→CRLF, файлы не переписаны.
2. Поиск `rg --files` и проверки путей: не найдены самостоятельные goals/requirements/specification/implementation-plan/PROJECT_STATE/CHANGELOG, scripts/smoke.sh, .github/workflows, .agents/skills. Kit templates исключались из продуктовых документов. Первый `rg` с Windows wildcard `http/*.java` завершился ошибкой пути; повторный `rg -n 'Testcontainers|Disabled|Tag|EnabledIf' backend/src/test/java` успешно прочитал весь набор.
3. `git config --get core.hooksPath` — значение не задано; в .git/hooks найдены только *.sample. .codex содержит agents; .codex/config.toml не найден.
4. Read-only Python (`D:\Miniconda3\python.exe -B`) распарсил 21 Surefire XML и summary JSON; результаты ниже. No bytecode cache. Записи отчётов не запускались и не обновлялись.
5. `& D:\Miniconda3\python.exe -B -m unittest discover -s ml/geo -p test_import_osm_pois.py -v` → exit 0; **2 discovered, 1 PASS, 1 SKIP** (osmium отсутствует), failures/errors 0, 0.001s. Проверен supported-infrastructure classifier; чтение OSM fixture не выполнено. Это единственный свежий product test run данной оценки.
6. Сняты контрольные суммы tracked/untracked источников; после создания обоих документов повторный SHA-256 manifest comparison подтвердил: **0 изменённых/добавленных/удалённых файлов вне двух разрешённых документов** среди 318 исследованных файлов. Git status отличается добавлением этих документов. Read-only Python-проверка относительных Markdown-ссылок: broken links = 0 в обоих документах; в плане присутствуют все 10 заголовков MGOV-0…MGOV-9. Это проверка артефактов, не независимый review.

Maven tests, frontend build/browser smoke, Docker/Testcontainers и API smoke в этой сессии **NOT RUN**. Они пишут build artifacts, могут требовать downloads/Docker/БД; в assessor scope достаточно зафиксировать отсутствие свежего evidence. Внешний live smoke, импорт, SQL migrations, rebuild, backfill, training и deployment не запускались.

### Существующее evidence, не текущий PASS

- `backend/target/surefire-reports/TEST-*.xml`: 21 файл, суммарно **70 tests, 1 failure, 0 errors, 0 skipped**. Это арифметика смешанного каталога, **не единый test run**. Часть mtime — 2026-08-06, SampleAudit — 2026-08-08, большинство — 2026-09-29 UTC. XML не задают suite timestamp; mtime не доказывает время запуска и provenance.
- ManualCatalogSmokeTest: failure `publicCatalogPagesOneAndTwoAreAccessibleAndDistinct`, `Expecting actual not to be empty`, строка 44. Сохранённый report не даёт права утверждать, что текущий GraphQL discovery сломан; он также не позволяет заявить smoke PASS.
- Обычный Maven profile исключает tag manual-smoke (pom.xml); manual-smoke profile снимает исключение. SampleAuditTest тоже manual-smoke, делает живые запросы. Нельзя бездумно запускать этот profile как «безопасный smoke».
- PostgreSQL integration tests помечены `@Testcontainers(disabledWithoutDocker = true)`: отсутствие Docker может превратить критические проверки в SKIP. Для принятия нужно отдельно показать executed/skipped и image/schema.
- `runtime/sample-audit.json`, generated_at 2026-08-08T17:53:30.402897400Z: 50 случайных активных строк; 49 fetched, 1 HTTP404; 3 raw-attribute mismatches, 21 typed mismatches; все 50 с raw attributes/snapshot/amenities. `outputs/sample-audit-20260808/verification-summary.txt` отмечает историческую потерю renovation_level и source updates. Это проблема, наблюдавшаяся в августе; текущий статус исправления не проверен.
- `outputs/.../sample-audit-comparison.xlsx` и inspect.ndjson/PNG существуют; просмотрены текстовые verification summary/formula-errors, workbook заново не пересчитывался и не валидировался. «0 formula search matches» не означает корректность scraping.
- `runtime/backups/scrapping999-before-v12-20260924.dump` существует (68 347 204 bytes), но restore/integrity/freshness не проверены. Это не текущий backup и не gate rollback.
- `runtime/osm/moldova-latest.osm.pbf` существует (101 131 131 bytes); импорт/соответствие OSM SHA в БД не проверены.
- Старые runtime backend/refresh logs существуют; не считались evidence текущего run и не публиковались целиком. Live scraping_run/job записи не читались.
- Бизнес-документ от 2026-10-17 приводит 65 149 listing rows и другие агрегаты; это **цитата локального отчёта**, не проверка текущей БД и не KPI готовности.
- Frontend package.json имеет dev/build/preview, отдельного test script нет; CI workflow не найден. Свежего фронтенд build evidence нет.

### Safe verification для следующей стадии

Дешёвые unit/fixture проверки без сети отделить от Testcontainers integration и tagged live smoke. Изолированный regression должен покрыть queue states/checkpoints/ownership/recovery, 404 restoration, source-price vs FX semantics, frozen dataset и pagination/sort/NULL. Smoke сначала настроить на disposable DB + fixture HTTP с выключенными startup/schedule, затем отдельно keyboard/UI. Full training/массовый rebuild/длинный live сбор — отдельное согласование. Детали стадий — [migration plan](brownfield-migration-plan.md).

## 8. Bootstrap conflicts и evidence gaps

- AGENTS.md содержит обязательные правила сортировки: будущий governance addendum должен **добавляться**, не заменять их.
- .codex/agents уже содержит 11 установленных ролей (предыдущая операция пользователя); это существующий untracked state, не установка этой сессии. Нельзя автоматически затирать TOML или выдавать manual Session A за loaded custom runtime.
- Корневого COLLABORATION_POLICY.md нет; после принятия можно сохранить реальную политику kit в docs/codex-collaboration.md. Отсутствие корневой копии не блокировало чтение.
- README, docs/README, architecture, phase-3 notes и CURRENT_SYSTEM уже существуют. Не заменять их шаблонами. Разногласия D01–D06 должны быть видны как решения, а не молча устранены.
- Governance files/validator/smoke/skills отсутствуют вне kit. Шаблонные TODO/REQ-001 не являются фактами проекта.
- core.hooksPath не задан, hooks sample-only; установка hooks — opt-in после baseline и аудита, не автоматическая часть assessment.
- runtime/outputs/target ignored: evidence может исчезнуть при переносе checkout. До acceptance нужен очищенный от чувствительных данных run manifest с командой, временем, исходным snapshot, результатами/skip и checksums.
- Один initial commit + грязное дерево не дают отдельной истории V12–V19 и причин решений. Нет доказуемого Goal→approval→milestone→test run→review.
- Нет принятого SLA, порогов качества/дублей/ML error и success KPI. Нельзя подставлять предлагаемые бизнес-цены/пилоты или произвольные проценты.

## 9. OPEN decisions и риски

| ID | Решение / риск | Владелец решения / где блокирует |
|---|---|---|
| O01 | Подтвердить реконструированный research goal и при необходимости предоставить авторское ТЗ/старые чаты/утверждения | Владелец; MGOV-1/2, не мешает независимому assessment review |
| O02 | Подтвердить, какие WT расширения V12–V19/map/sort/schedule входят в принятый scope | Владелец; MGOV-2/3/4 |
| O03 | Выбрать один утверждённый HTTP budget и согласовать тексты/конфиги D01 | Владелец; acceptance limiter, не повышать автоматически |
| O04 | Утвердить 404 semantics, rental enum scope, UNKNOWN/terminal policy D02/D03 | Владелец + contract review; MGOV-2/3/5 |
| O05 | Назначить текущий product milestone и приоритет: стабилизация данных/as-of/benchmark; бизнес-гипотезы отдельно | Владелец; MGOV-4, не начинать milestone сейчас |
| O06 | Согласовать measurable data quality/coverage и будущие ML gates после baseline | Владелец; не выдумывать SLA/accuracy/процент |
| O07 | Зафиксировать reviewable dirty snapshot, допустимость переносимых sanitized run artifacts и изолированный test environment | Writer/coordinator с владельцем; MGOV-0/6/9 |
| O08 | Коммерческие права, public deployment/auth и extension | Владелец, только если scope изменится; не блокирует локальный research assessment |

Главные технические риски: устаревший evidence, skipped integrations, миграции без проверенного replay, temporal leakage, single-instance scheduler, недокументированные source schema changes и рассогласованные defaults. Не подтверждены ни полная реализация исходного ТЗ, ни непригодность всего проекта. Правильный статус baseline — **не принята; evidence incomplete**.

## 10. Handoff

Original goal — research dataset/EDA/ML preparation (DERIVED); current goal — расширенный тот же контур; drift/decisions — §3/§9. Current controlled milestone — OPEN. Fresh tests — 1 PASS / 1 SKIP Python; backend/frontend/runtime smoke — NOT RUN, старый manual smoke FAIL. Процент готовности неизвестен.

Дальше: новый независимый Codex-чат читает исходники и [Session B](../governance-migration-kit/prompts/SESSIONS/02_ASSESSMENT_REVIEWER.md), возвращает assessment verdict. Только независимый APPROVE допускает дальнейшее рассмотрение миграции; нерешённые product intent вопросы нельзя утверждать от имени владельца. Эта сессия не исполняет миграцию и не создаёт review-отчёт.

## Приложение A. Входной git status --short

```text
 M .gitignore
 M README.md
 M backend/src/main/java/com/project/scrapping999/Scrapping999Application.java
 M backend/src/main/java/com/project/scrapping999/api/DataIntelligenceController.java
 M backend/src/main/java/com/project/scrapping999/api/DataQualityController.java
 M backend/src/main/java/com/project/scrapping999/api/DetailRunController.java
 M backend/src/main/java/com/project/scrapping999/api/PropertyListingController.java
 M backend/src/main/java/com/project/scrapping999/api/PropertyListingQueryService.java
 M backend/src/main/java/com/project/scrapping999/api/ScrapingJobController.java
 M backend/src/main/java/com/project/scrapping999/api/ScrapingRunController.java
 M backend/src/main/java/com/project/scrapping999/config/ScrapingProperties.java
 M backend/src/main/java/com/project/scrapping999/data/DatasetProfileService.java
 M backend/src/main/java/com/project/scrapping999/detail/DetailProcessingService.java
 M backend/src/main/java/com/project/scrapping999/detail/DetailProgress.java
 M backend/src/main/java/com/project/scrapping999/detail/ListingPersistenceService.java
 M backend/src/main/java/com/project/scrapping999/detail/OfferTypeClassifier.java
 M backend/src/main/java/com/project/scrapping999/discovery/CatalogDiscoveryService.java
 M backend/src/main/java/com/project/scrapping999/discovery/ListingDiscoveryQueueRepository.java
 M backend/src/main/java/com/project/scrapping999/domain/ScrapingRun.java
 M backend/src/main/java/com/project/scrapping999/http/CatalogHttpClientConfiguration.java
 M backend/src/main/java/com/project/scrapping999/scraping/ScrapingJobService.java
 M backend/src/main/resources/application.yml
 M backend/src/test/java/com/project/scrapping999/data/DataIntelligenceServiceIntegrationTest.java
 M backend/src/test/java/com/project/scrapping999/detail/DetailProcessingServiceTest.java
 M backend/src/test/java/com/project/scrapping999/detail/ListingPersistenceIntegrationTest.java
 M backend/src/test/java/com/project/scrapping999/detail/OfferTypeClassifierTest.java
 M backend/src/test/java/com/project/scrapping999/discovery/DiscoveryQueueRepositoryIntegrationTest.java
 M backend/src/test/java/com/project/scrapping999/http/EmbeddedCatalogDataInvestigationTest.java
 M backend/src/test/java/com/project/scrapping999/http/ManualCatalogSmokeTest.java
 M docker-compose.yml
 M docs/API.md
 M docs/OPERATIONS.md
 M docs/PROJECT_OVERVIEW.md
 M docs/README.md
 M docs/scraping-jobs-api.md
 M docs/ui-api.md
 M docs/ui.md
 M frontend/nginx.conf
 M frontend/package.json
 M frontend/pnpm-lock.yaml
 M frontend/src/api/client.ts
 M frontend/src/api/types.ts
 M frontend/src/layout/AppShell.vue
 M frontend/src/router.ts
 M frontend/src/style.css
 M frontend/src/views/CollectionView.vue
 M frontend/src/views/DashboardView.vue
 M frontend/src/views/EdaView.vue
 M frontend/src/views/ListingDetailView.vue
 M frontend/src/views/ListingsView.vue
 M frontend/src/views/QualityView.vue
?? .codex/
?? .env.example
?? AGENTS.md
?? backend/src/main/java/com/project/scrapping999/api/ListingMapQueryService.java
?? backend/src/main/java/com/project/scrapping999/data/CollectionQualityMetricsService.java
?? backend/src/main/java/com/project/scrapping999/data/GeoModelFeatureCalculator.java
?? backend/src/main/java/com/project/scrapping999/data/GeoModelFeatureService.java
?? backend/src/main/java/com/project/scrapping999/detail/ListingAvailabilityService.java
?? backend/src/main/java/com/project/scrapping999/discovery/DiscoveryObservationService.java
?? backend/src/main/java/com/project/scrapping999/discovery/DiscoveryScanPlanner.java
?? backend/src/main/java/com/project/scrapping999/discovery/DiscoverySegmentCheckpointService.java
?? backend/src/main/java/com/project/scrapping999/scraping/ScheduledWorkQueueService.java
?? backend/src/main/java/com/project/scrapping999/scraping/ScrapingSchedule.java
?? backend/src/main/java/com/project/scrapping999/scraping/StaleJobRecoveryService.java
?? backend/src/main/resources/db/migration/V12__add_osm_and_model_geo_features.sql
?? backend/src/main/resources/db/migration/V13__track_detail_contract_failures.sql
?? backend/src/main/resources/db/migration/V14__strengthen_model_geo_features.sql
?? backend/src/main/resources/db/migration/V15__retain_discovery_listing_observations.sql
?? backend/src/main/resources/db/migration/V16__persist_scheduled_scraping_requests.sql
?? backend/src/main/resources/db/migration/V17__add_discovery_mode_and_checkpoints.sql
?? backend/src/main/resources/db/migration/V18__confirmed_availability_and_training_snapshots.sql
?? backend/src/main/resources/db/migration/V19__track_detail_job_queue_ownership.sql
?? backend/src/test/java/com/project/scrapping999/api/ListingMapQueryServiceTest.java
?? backend/src/test/java/com/project/scrapping999/api/PropertyListingQueryServiceTest.java
?? backend/src/test/java/com/project/scrapping999/config/
?? backend/src/test/java/com/project/scrapping999/data/GeoModelFeatureCalculatorTest.java
?? backend/src/test/java/com/project/scrapping999/data/GeoModelFeatureServiceIntegrationTest.java
?? backend/src/test/java/com/project/scrapping999/discovery/CatalogDiscoveryServiceTest.java
?? backend/src/test/java/com/project/scrapping999/discovery/DiscoveryScanPlannerTest.java
?? backend/src/test/java/com/project/scrapping999/scraping/
?? docker-compose.geo.yml
?? docs/AUTOMATED_COLLECTION.ru.md
?? docs/BUSINESS_MODEL.ru.md
?? docs/CURRENT_SYSTEM.md
?? docs/DATA_QUALITY.ru.md
?? docs/GEO_ML_FEATURES.ru.md
?? docs/MAP_AND_REFRESH.ru.md
?? docs/ML_ROADMAP.ru.md
?? frontend/src/components/ListingsLeafletMap.vue
?? frontend/src/components/SortableHeader.vue
?? frontend/src/env.d.ts
?? frontend/src/utils/sortableTable.ts
?? frontend/src/views/MapView.vue
?? governance-migration-kit/
?? ml/geo/
```

## Приложение B. SHA-256 ключевых источников WT

Хеши сняты до записи assessment. Полный in-session manifest охватывал 318 файлов, ignored runtime исключён. Для reviewer сохранять тот же snapshot либо заново оценить изменившиеся источники.

| Путь | SHA-256 |
|---|---|
| `AGENTS.md` | `6cc6d823e350e5de70c4b128832f0e21b3db96456375ff2ccb43b4e47f806905` |
| `README.md` | `6b91960f9c9e9e0cbdb09b93f1e85c4aab67a930f1fe3d2783da1c5f76df4af2` |
| `backend/pom.xml` | `ff2e9fb5c484abdc598d5947635c8c41ef0a89862be743a8103bf6d75d73be83` |
| `backend/src/main/java/com/project/scrapping999/data/DatasetProfileService.java` | `44e483086c89dd3aba70ac2c39e08e4a92b14e2c08e83993b7a6f519c1b9caf7` |
| `backend/src/main/java/com/project/scrapping999/detail/ListingAvailabilityService.java` | `d88ed47adcb7f8593ada0e38989a62540b89a71e8126d1bb5f288e53402c3119` |
| `backend/src/main/resources/application.yml` | `f657e8dc1efa380832db4af4deaeb0b0707363550e82b12864df0a5b46a8fe38` |
| `backend/src/main/resources/db/migration/V18__confirmed_availability_and_training_snapshots.sql` | `0ec616d820c97ec577da7cefa2e77fb8d984a224323396182d680540f6e8088b` |
| `docker-compose.yml` | `3995b37451475d26e8f526fc6fe80cd45dde28e7e9bd6da45eb962841a4f96a7` |
| `docs/AUTOMATED_COLLECTION.ru.md` | `ee0fac24b7e66e6138bb04b498b54e8b09237d8ea34d4fbe420d65e0e72fc065` |
| `docs/BUSINESS_MODEL.ru.md` | `f07f2266849997ddcf23f626d2941469404bd059a76a2573d7628ef6024eef54` |
| `docs/CURRENT_SYSTEM.md` | `213792f29fd327049ef28301ac1e7591b73c41aea8c0215a99475a007b627f14` |
| `docs/GEO_ML_FEATURES.ru.md` | `855ff20576b5a3ffe8d439c4ed7cc91123607ff725fa977a997a67df8d681bac` |
| `docs/ML_ROADMAP.ru.md` | `a5419e3bcab2f27eeca2fb15bdbbf5d886bd5950af3bfb2a4d6a74e6be507175` |
| `docs/PROJECT_OVERVIEW.md` | `79ac2ba139c83979f58f23dedc2e7b5927693399172000396259862c34b203b4` |
| `docs/architecture.md` | `e5d65394cb1d26d17efe5f2155782836f0682c192b0255e3c851175f3e279f38` |
| `frontend/package.json` | `b797e73e0140d4b40da01e9444bca32d4dc590d53e2ea904351afc20949f2494` |
| `frontend/src/components/SortableHeader.vue` | `379764e88d57a7962f1a9def565e556baaf1946a5ad47b9028e26381fc777f0e` |
| `frontend/src/utils/sortableTable.ts` | `eb1ee21e163de76b428bbf3868cf45d9c48c7a969a9a0e45de3cdf0bb0463844` |

**ASSESSMENT READY FOR REVIEW**

## Дополнение 2026-10-29 — текущий owner intent перед независимым review

Владелец прямо запросил запись своих ответов в проект и подготовку reviewer prompt. Это разрешённая подготовка assessment handoff, не начало миграции. Созданы [owner source](owner-requirements.ru.md), [draft matrix](owner-requirements-matrix.md), [reviewer prompt](assessment-reviewer-prompt.ru.md); исходные production files не редактировались.

**Original Goal (§3) сохраняется как историческая реконструкция. Current desired Goal теперь ORIGINAL по новым ответам владельца:** публичный веб-сервис оценки цены предложения недвижимости по данным 999.md, характеристикам, географии и соседним предложениям. Рабочая ML-модель, её обновление, пользовательский UI и доступные аналоги входят в первую версию. Это разрешённое владельцем расширение направления, а не установленный исторический intent или принятая техническая реализация.

Scope: вся Молдова; квартиры/дома; продажа, daily/monthly rental; ручные характеристики + адрес/карта либо URL; короткая форма с дополнительным блоком; EUR/MDL; RU/RO/EN; анонимный пользователь и отдельный admin. Plugin и объяснение индивидуальных вкладов факторов отложены. Уверенность с подсказкой остаётся.

Новые решения изменяют старую OPEN-карту:

| Старый вопрос | Что уточнено владельцем | Что остаётся OPEN |
|---|---|---|
| O01 / goal drift | Текущая целевая первая версия теперь задана ответами U/F | Авторское первоначальное ТЗ всё ещё не найдено; новая цель его не подменяет |
| O02 / scope WT | Нужны карта/аналоги, география, ML/data update и history | Это не approval всех V12–V19, OSM-алгоритма или текущей архитектуры |
| O03 / D01 | Верхний HTTP budget 200/min подтверждён U18 | Старые тексты расходятся; limiter runtime/тайминги и тесты не перепроверены |
| O04 / D02/D03 | MVP sale/daily/monthly; first404 исключает из аналогов, снятие после повторов | Число/интервал 404 и техническое поведение других enum/UNKNOWN |
| O05 | Публичная оценка/модель обязательны MVP, plugin позже | Формальный product milestone и его план/exit gate ещё не приняты |
| O06 | ±5% отображение и classification; low coverage → low confidence forecast | Метрики качества, confidence method, data/model gates и все thresholds |
| O07 | Эта запись передаёт ответы и test gaps новому reviewer | Полная snapshot/evidence portability, изолированный test environment |
| O08 | Public web/admin — текущая цель, а не только бизнес-гипотеза | Коммерциализация, public infra/security/provider/права не утверждены; plugin позже |

Не приписывать владельцу неподтверждённые детали:

- Модель оценивает цену предложения, не подтверждённую сделку.
- Диапазон 0.95P…1.05P и классификация относительно него не гарантируют ошибку <=5% и не являются откалиброванным интервалом.
- Снятые объявления — history/train, не пользовательские аналоги; подозреваемые после первого 404 тоже исключаются из аналогов.
- Три месяца — кандидат train window снятых, не accepted expiry и не период сбора.
- F13 отменяет месячный retention: историю/версии/расчёты сохранять без выбранного срока удаления; состав логов и стоимость уточнять.
- Retraining priority quality→new data→schedule; тесты обязательны, публикует только администратор. «Best practices» ещё нужно преобразовать в критерии.
- Низкое покрытие района не является техническим разрешением выдавать произвольный прогноз при невалидном вводе.

Матрица OWN-* — черновой слой соответствия; все implementation statuses Неподтверждено, старые REQ/NFR IDs не заменены. Свежей проверки product tests/ML metrics/serving нет. §7 описывает прежнюю сессию, не новые результаты.

После исторической оценки отдельно по прямому запросу владельца установлены 8 skills в .agents/skills. Это известная смена snapshot, не скрытая миграция; agents установлены ранее. В этой подготовке skills/hooks/config не изменяются.

Нужен новый независимый ASSESSMENT reviewer по [готовому промпту](assessment-reviewer-prompt.ru.md), затем его полный ответ writer сможет сохранить дословно. Достаточность assessment не равна готовности MVP. Самоодобрение и переход к реализации здесь не выполняются.

## Дополнение 2026-10-30 — документальные corrections AR-001/AR-002

Основание: [независимый assessment review](governance-reviews/assessment-review.md). Проверены только основания этих findings по текущим исходникам; исторический текст и evidence выше сохранены. Это работа governance_fixer, не миграция и не новый verdict.

**AR-001 — подтверждено статически.** [Scrapping999Application](../backend/src/main/java/com/project/scrapping999/Scrapping999Application.java) включает `@EnableScheduling`. Условие `scraping.schedule.enabled` относится к [ScrapingSchedule](../backend/src/main/java/com/project/scrapping999/scraping/ScrapingSchedule.java), но отсутствует у `@Service` [DiscoveryObservationService](../backend/src/main/java/com/project/scrapping999/discovery/DiscoveryObservationService.java). Поэтому `scraping.schedule.enabled=false` не отключает его самостоятельный `@Scheduled purgeExpiredObservations()`.

`retentionCutoff()` используется дважды: `page()` ограничивает count/items по `last_observed_at>=cutoff`, скрывая старые наблюдения через API ещё до удаления; `purgeExpiredObservations()` физически удаляет строки с `last_observed_at<cutoff`. Default retention — 30 дней в конструкторе и [application.yml](../backend/src/main/resources/application.yml). Это текущие ограничения видимости и хранения именно discovery observations, а не установленный срок удаления всей истории listings. Сохранение run aggregates не доказывает сохранение самих наблюдений. Применялась ли очистка к действующей БД, не проверялось.

Это конкретное расхождение с F13/OWN-023: соответствие текущего retention не утверждено; исключение наблюдений из сохраняемой истории нельзя принимать молча. Численный срок хранения здесь не выбирается. Будущий smoke должен отдельно учитывать cleanup и его side effects даже при выключенных discovery/refresh schedule/startup; использовать только disposable DB. Подробности будущей изоляции — в дополнении плана; backend для этой коррекции не запускался.

**AR-002 — подтверждено статически.** В [DatasetProfileService](../backend/src/main/java/com/project/scrapping999/data/DatasetProfileService.java) `SOURCE_WHERE` отбирает `is_active=TRUE AND offer_type='SALE'`; `CLEAN_WHERE` дополнительно требует `availability_status='ACTIVE'` и quality predicates. `TRAINING_WHERE` тоже требует active SALE/ACTIVE и используется при вставке frozen rows в `captureExamples()`, вызываемом из `generate()`. В reviewer этот шаг назван `freezeExamples()`; фактическое имя метода в проверенном дереве — `captureExamples()`. Отчёт reviewer не редактируется.

Metadata профиля согласована с этим ограничением: `offerType=SALE`, `isActive=true`, `availabilityStatus=ACTIVE`, `excludeSuspectedUnavailable=true`, `excludeConfirmedInactive=true`, `historicalReplayAvailable=false`. Генерация новых frozen examples исключает suspected/inactive независимо от возраста; сохранённые в БД исторические строки сами по себе не становятся training examples через этот path. Это установленный current→target gap, отдельный от неизвестного окна OP-03. Наличие frozen SALE examples не подтверждает daily/monthly rental datasets из OWN-002.

F03/OWN-015 требует сохранять снятые для истории/обучения. Их исторические training examples требуют отдельного решения и проверки после OP-03; численное окно не принято. Исключение снятых/first404 из пользовательских аналогов OWN-012/016 не переносится автоматически на training examples. Будущие dataset gates должны отдельно подтвердить историю снятых, допустимость по принятому окну и покрытие sale/daily/monthly в связи с OWN-002/015/018; готовность обучения или отсутствие leakage здесь не подтверждены.

### Проверки и handoff fixer

Безопасные read-only команды выполнены из корня репозитория 2026-10-30; вывод сопоставлен с полными методами и F03/F13/OP-03. C1 — проверка оснований AR-001:

```powershell
rg -n '@EnableScheduling|@ConditionalOnProperty|@Service|observation-retention-days|@Scheduled|retentionCutoff|last_observed_at[<>]|DELETE FROM' backend/src/main/java/com/project/scrapping999/Scrapping999Application.java backend/src/main/java/com/project/scrapping999/scraping/ScrapingSchedule.java backend/src/main/java/com/project/scrapping999/discovery/DiscoveryObservationService.java backend/src/main/resources/application.yml
```

C2 — проверка оснований AR-002:

```powershell
rg -n 'SOURCE_WHERE|CLEAN_WHERE|TRAINING_WHERE|criteria.put|excludeSuspectedUnavailable|excludeConfirmedInactive|historicalReplayAvailable|captureExamples' backend/src/main/java/com/project/scrapping999/data/DatasetProfileService.java
```

C3 — сверка corrections с документацией:

```powershell
rg -n 'AR-001|AR-002|disposable|OP-03|OWN-015|OWN-023' docs/brownfield-assessment.md docs/brownfield-migration-plan.md docs/owner-requirements-matrix.md
Get-FileHash -LiteralPath docs/governance-reviews/assessment-review.md -Algorithm SHA256
```

| Finding ID | Confirmed? | Files / минимальное изменение | Test result | Evidence | Remaining |
|---|---|---|---|---|---|
| AR-001 | Да, статически | Этот appendix, appendix плана, OWN-023: независимость cleanup, API cutoff и DELETE, конфликт F13, отдельная изоляция smoke | C1/C3 exit 0; формулировки сверены с исходниками. Runtime tests NOT RUN | @EnableScheduling; условие только у ScrapingSchedule; page()/purgeExpiredObservations()/retentionCutoff(); default в application.yml | Соответствие retention F13/исключение не утверждены; воздействие на действующую БД неизвестно; изоляция cleanup для будущего smoke не доказана |
| AR-002 | Да, статически | Этот appendix, appendix плана, OWN-015/E07: active-only SALE, исключение suspected/inactive, отдельные historical/rental dataset gates | C2/C3 exit 0; F03/OP-03 и OWN-002/015/018 сопоставлены. DB/training NOT RUN | SQL predicates, metadata, generate() → captureExamples() → TRAINING_WHERE | OP-03 OPEN; historical examples и daily/monthly coverage не доказаны; связанные dataset/model gates OP-01/05/07/08 остаются открыты |

SHA-256 reviewer report до и после правок: `c213c340d0361d2e382cbf5158b0183791e5f36afdec0c0bf26f5368a8ee5be5`; отчёт сохранён дословно. Численные параметры не утверждены; production code/config не изменены, backend/БД не запускались, миграция не начата. Для повторного ASSESSMENT review новые численные решения не нужны; требуется новый независимый reviewer. Этот handoff не закрывает findings за reviewer и не разрешает миграцию.

**READY_FOR_RE-REVIEW**

