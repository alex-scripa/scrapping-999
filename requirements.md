# Requirements inventory

Дата 2026-10-30. Snapshot и источники: [baseline](docs/migration-baseline.md), [goals](PROJECT_GOALS.md). Статус документа: READY_FOR_INDEPENDENT_REVIEW; inventory не является принятой product baseline.

Стабильные REQ-001…012/NFR-001…004 сохранены как legacy DERIVED candidates из assessment. ORIGINAL/DERIVED/OPEN — provenance, не implementation status. OWN-001…026 сохранены ORIGINAL по owner U/F (OWN-004 preliminary fields и OWN-024 состав остаются частично DERIVED); TECH-01…05 сохранены DERIVED proposals. Новые REQ aliases для OWN не вводятся. OP — register решений, не требования и не denominator. Canonical implementation status — [docs/acceptance.md](docs/acceptance.md).

Foundation и owner target пересекаются; это не 47 независимых features. Счётчик — только полнота документального inventory; без принятого scope процент готовности продукта не вычисляется. Все milestones P-* ниже — предложения, не разрешённый product plan.

## Полный inventory

### REQ-001 — Discovery apartments/houses, канонический URL, oldest-first

**Origin:** DERIVED
**Source:** [assessment §4](docs/brownfield-assessment.md), S01/S03 CONFIRMED; [source register S01–S12](docs/brownfield-assessment.md). Legacy candidate, не первичное ТЗ.
**Authority:** Реконструированный foundation candidate; не объявляется новым прямым требованием владельца.
**SC:** SC-001
**Milestone:** P-01 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** Discovery apartments/houses, канонический URL, oldest-first. Проверить fixtures и весь соответствующий контракт, включая отрицательные сценарии; текущие constants не owner thresholds.
**Implementation / evidence locator:** infrastructure/graphql/GraphQlCatalogClient.java; discovery/CatalogDiscoveryService.java; application.yml
**Verification gap:** infrastructure/graphql/GraphQlCatalogClientTest; discovery/CatalogDiscoveryServiceTest; живой контракт не перепроверен
**Run evidence:** [writer-checks](docs/evidence/migration-2026-10-30/writer-checks.json) не доказывает выполнение этого требования. Свежего полного product run/gate нет.

### REQ-002 — Idempotent natural key, терминальные states сохраняются

**Origin:** DERIVED
**Source:** [assessment §4](docs/brownfield-assessment.md), S02 CONFIRMED; [source register S01–S12](docs/brownfield-assessment.md). Legacy candidate, не первичное ТЗ.
**Authority:** Реконструированный foundation candidate; не объявляется новым прямым требованием владельца.
**SC:** SC-001
**Milestone:** P-01 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** Idempotent natural key, терминальные states сохраняются. Проверить fixtures и весь соответствующий контракт, включая отрицательные сценарии; текущие constants не owner thresholds.
**Implementation / evidence locator:** discovery/DiscoveryUpsertService.java; ListingDiscoveryQueueRepository.java; V1–V3
**Verification gap:** DiscoveryQueueRepositoryIntegrationTest; свежий PostgreSQL run отсутствует
**Run evidence:** [writer-checks](docs/evidence/migration-2026-10-30/writer-checks.json) не доказывает выполнение этого требования. Свежего полного product run/gate нет.

**Актуальная evidence P-01:** [независимый queue/scheduler package review](docs/governance-reviews/p01-queue-scheduler-result-review.md) / [run](docs/evidence/smoke-20261030T175435Z-072130e9/result.json) подтверждают bounded natural-key/terminal/lease/recovery/refresh и segment checkpoint restart/cancel сценарии. GR-001 CLOSED; real-clock recurring cron, per-page offsets и полное выполнение требования не заявляются. Прежние Verification gap выше — baseline; acceptance статус не повышен.

### REQ-003 — Detail отдельно от discovery, классификация/normalization/validation

**Origin:** DERIVED
**Source:** [assessment §4](docs/brownfield-assessment.md), S02 CONFIRMED; [source register S01–S12](docs/brownfield-assessment.md). Legacy candidate, не первичное ТЗ.
**Authority:** Реконструированный foundation candidate; не объявляется новым прямым требованием владельца.
**SC:** SC-002
**Milestone:** P-01 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** Detail отдельно от discovery, классификация/normalization/validation. Проверить fixtures и весь соответствующий контракт, включая отрицательные сценарии; текущие constants не owner thresholds.
**Implementation / evidence locator:** detail/DetailProcessingService, DetailPageParser, PropertyNormalizer, OfferTypeClassifier
**Verification gap:** DetailPageParserTest, PropertyNormalizerTest, OfferTypeClassifierTest, DetailProcessingServiceTest; D03 OPEN
**Run evidence:** [writer-checks](docs/evidence/migration-2026-10-30/writer-checks.json) не доказывает выполнение этого требования. Свежего полного product run/gate нет.

### REQ-004 — Исходная валюта, dated BNM rate и MDL, subtype атомарно

**Origin:** DERIVED
**Source:** [assessment §4](docs/brownfield-assessment.md), S01/S02 CONFIRMED; [source register S01–S12](docs/brownfield-assessment.md). Legacy candidate, не первичное ТЗ.
**Authority:** Реконструированный foundation candidate; не объявляется новым прямым требованием владельца.
**SC:** SC-002
**Milestone:** P-01 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** Исходная валюта, dated BNM rate и MDL, subtype атомарно. Проверить fixtures и весь соответствующий контракт, включая отрицательные сценарии; текущие constants не owner thresholds.
**Implementation / evidence locator:** detail/BnmExchangeRateClient, ListingPersistenceService; V4/V6/V7
**Verification gap:** ListingPersistenceIntegrationTest; отдельное покрытие отказов BNM/дат курса требует инвентаризации
**Run evidence:** [writer-checks](docs/evidence/migration-2026-10-30/writer-checks.json) не доказывает выполнение этого требования. Свежего полного product run/gate нет.

### REQ-005 — Цена, snapshots/lifecycle сохраняются при изменениях

**Origin:** DERIVED
**Source:** [Прямое уточнение владельца о переиспользовании объявления](docs/decisions/2026-10-30-reused-listing-history.md), 2026-10-30; [assessment §4](docs/brownfield-assessment.md), S01/S02 CONFIRMED; [source register S01–S12](docs/brownfield-assessment.md). Legacy candidate, не первичное ТЗ.
**Authority:** Исходный foundation candidate DERIVED сохранён; уточнение о сохранении прежних данных и обновлении текущих при переиспользовании source URL — ORIGINAL по прямому решению владельца 2026-10-30.
**SC:** SC-002
**Milestone:** P-01 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** Цена, snapshots/lifecycle сохраняются при изменениях. При полном переиспользовании source ID/URL прежние данные сохраняются в БД для модели, текущее представление обновляется новыми; старые цены не переносятся на новый набор характеристик без сохранения исходной версии. Подозрения на замену при изменении адреса/площади/типа недвижимости передаются администратору на ручную проверку; обычное изменение цены само по себе не означает замену. Спорная новая версия сохраняется в БД, но до ручного решения администратора исключена из пользовательских аналогов и новых обучающих выборок. Прежняя история сохраняется. Решения администратора: «Тот же объект» — продолжение истории; «Другой объект» — отдельная новая история с сохранением старой; «Недостаточно данных» — продолжение проверки с исключением спорной версии из аналогов/train. После первых двух решений снимается ручная блокировка; допуск в аналоги/train определяется обычными правилами доступности, качества и возраста данных по [решению о выполнении P-01](docs/decisions/2026-10-30-p01-execution.md). Точные критерии/пороги распознавания остаются OPEN. Проверить fixtures и весь соответствующий контракт, включая отрицательные сценарии; текущие constants не owner thresholds.
**Implementation / evidence locator:** ListingPersistenceService; V11/V18
**Verification gap:** ListingPersistenceIntegrationTest; source price vs FX проверять отдельно; immutable replay всех полей не доказан
**Run evidence:** [writer-checks](docs/evidence/migration-2026-10-30/writer-checks.json) не доказывает выполнение этого требования. Свежего полного product run/gate нет.

**Актуальная evidence P-01:** [independent version-history/reuse review](docs/governance-reviews/p01-version-history-result-review.md) и [run](docs/evidence/smoke-20261030T145357Z-5c9ffdb5/result.json) подтверждают bounded immutable version/lineage/price provenance/review сценарии. Полный carried regression и весь REQ-005 ещё не приняты; acceptance статус не повышен.

### REQ-006 — Асинхронные jobs, counters/events/cancel

**Origin:** DERIVED
**Source:** [assessment §4](docs/brownfield-assessment.md), S01/S02 CONFIRMED; [source register S01–S12](docs/brownfield-assessment.md). Legacy candidate, не первичное ТЗ.
**Authority:** Реконструированный foundation candidate; не объявляется новым прямым требованием владельца.
**SC:** SC-004
**Milestone:** P-01 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** Асинхронные jobs, counters/events/cancel. Проверить fixtures и весь соответствующий контракт, включая отрицательные сценарии; текущие constants не owner thresholds.
**Implementation / evidence locator:** scraping/ScrapingJobService; api/ScrapingJobController; V8/V9; CollectionView.vue
**Verification gap:** DetailProcessingServiceTest частично; UI cancel/recovery end-to-end не выполнен
**Run evidence:** [writer-checks](docs/evidence/migration-2026-10-30/writer-checks.json) не доказывает выполнение этого требования. Свежего полного product run/gate нет.

### REQ-007 — Search/filter/pagination, detail, EDA/quality UI/API

**Origin:** DERIVED
**Source:** [assessment §4](docs/brownfield-assessment.md), S01/S04 CONFIRMED; [source register S01–S12](docs/brownfield-assessment.md). Legacy candidate, не первичное ТЗ.
**Authority:** Реконструированный foundation candidate; не объявляется новым прямым требованием владельца.
**SC:** SC-003
**Milestone:** P-01 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** Search/filter/pagination, detail, EDA/quality UI/API. Проверить fixtures и весь соответствующий контракт, включая отрицательные сценарии; текущие constants не owner thresholds.
**Implementation / evidence locator:** api/PropertyListingQueryService, EdaQueryService, FeatureAssociationService; frontend/src/router.ts
**Verification gap:** PropertyListingQueryServiceTest, EdaQueryServiceIntegrationTest; frontend имеет build script, test script отсутствует
**Run evidence:** [writer-checks](docs/evidence/migration-2026-10-30/writer-checks.json) не доказывает выполнение этого требования. Свежего полного product run/gate нет.

**Последнее ограниченное P-01 evidence (acceptance не изменена):** [R8 run](docs/evidence/smoke-20261104T074938Z-154adac7/result.json) подтвердил API negative cases; [шесть headless screenshots](docs/evidence/p01-integrated-stabilization/ui-render-check.md) проверяют EDA и quality normal/empty/error с синтетическими API-ответами; [frontend tests 3/3 и production build](docs/evidence/p01-integrated-stabilization/frontend-tests-rerun.log). Backend/UI production integration этим UI run не заявляется.

### REQ-008 — Rebuildable features, duplicate candidates, profiles

**Origin:** DERIVED
**Source:** [assessment §4](docs/brownfield-assessment.md), S01/S04 CONFIRMED; [source register S01–S12](docs/brownfield-assessment.md). Legacy candidate, не первичное ТЗ.
**Authority:** Реконструированный foundation candidate; не объявляется новым прямым требованием владельца.
**SC:** SC-003
**Milestone:** P-01 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** Rebuildable features, duplicate candidates, profiles. Проверить fixtures и весь соответствующий контракт, включая отрицательные сценарии; текущие constants не owner thresholds.
**Implementation / evidence locator:** data/DerivedFeatureService, DuplicateDetectionService, DatasetProfileService; V11
**Verification gap:** DataIntelligenceServiceIntegrationTest; accuracy dedup/coverage на размеченной выборке OPEN
**Run evidence:** [writer-checks](docs/evidence/migration-2026-10-30/writer-checks.json) не доказывает выполнение этого требования. Свежего полного product run/gate нет.

### REQ-009 — Durable schedule, incremental/full checkpoints, refresh, stale recovery

**Origin:** DERIVED
**Source:** [assessment §4](docs/brownfield-assessment.md), S05 DERIVED scope; [source register S01–S12](docs/brownfield-assessment.md). Legacy candidate, не первичное ТЗ.
**Authority:** Реконструированный foundation candidate; не объявляется новым прямым требованием владельца.
**SC:** SC-004
**Milestone:** P-01 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** Durable schedule, incremental/full checkpoints, refresh, stale recovery. Проверить fixtures и весь соответствующий контракт, включая отрицательные сценарии; текущие constants не owner thresholds.
**Implementation / evidence locator:** scraping/ScrapingSchedule, ScheduledWorkQueueService, StaleJobRecoveryService; DiscoveryScanPlanner; V16/V17/V19
**Verification gap:** ScrapingScheduleTest, DiscoveryScanPlannerTest, DiscoveryQueueRepositoryIntegrationTest; process restart/один scheduler не доказаны текущим run
**Run evidence:** [writer-checks](docs/evidence/migration-2026-10-30/writer-checks.json) не доказывает выполнение этого требования. Свежего полного product run/gate нет.

**Актуальная evidence P-01:** [независимый queue/scheduler package review](docs/governance-reviews/p01-queue-scheduler-result-review.md) / [run](docs/evidence/smoke-20261030T175435Z-072130e9/result.json) подтверждают bounded natural-key/terminal/lease/recovery/refresh и segment checkpoint restart/cancel сценарии. GR-001 CLOSED; real-clock recurring cron, per-page offsets и полное выполнение требования не заявляются. Прежние Verification gap выше — baseline; acceptance статус не повышен.

### REQ-010 — Map, локальные OSM POI, versioned comparables

**Origin:** DERIVED
**Source:** [assessment §4](docs/brownfield-assessment.md), S05 DERIVED scope; [source register S01–S12](docs/brownfield-assessment.md). Legacy candidate, не первичное ТЗ.
**Authority:** Реконструированный foundation candidate; не объявляется новым прямым требованием владельца.
**SC:** SC-003
**Milestone:** P-01 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** Map, локальные OSM POI, versioned comparables. Проверить fixtures и весь соответствующий контракт, включая отрицательные сценарии; текущие constants не owner thresholds.
**Implementation / evidence locator:** api/ListingMapQueryService; data/GeoModelFeatureService/Calculator; ml/geo/import_osm_pois.py; V12/V14; MapView.vue
**Verification gap:** ListingMapQueryServiceTest, GeoModelFeature*Test; Python тест §7; runtime PBF без проверенной связи с dataset
**Run evidence:** [writer-checks](docs/evidence/migration-2026-10-30/writer-checks.json) не доказывает выполнение этого требования. Свежего полного product run/gate нет.

**Последнее ограниченное P-01 evidence (acceptance не изменена):** production OSM importer run [сохранил точные импортированные строки и SHA](docs/evidence/p01-integrated-stabilization/p01-geo-db-c57ea13be50146f68de4da31b37e65c3/imported-pois.json); [R9 isolated run](docs/evidence/smoke-20261104T081751Z-0dbd5365/result.json) подал эти строки в `GeoModelFeatureService` и подтвердил version-aware geo features/map. Нужен финальный независимый Exit Gate review.

### REQ-011 — 3 spaced 404, legacy availability, source price semantics

**Origin:** DERIVED
**Source:** [Явное утверждение числа/интервала для P-01](docs/decisions/2026-10-30-404-confirmation-policy.md), 2026-10-30; [assessment §4](docs/brownfield-assessment.md), S06 DERIVED scope; [source register S01–S12](docs/brownfield-assessment.md). Legacy candidate, не первичное ТЗ.
**Authority:** Реконструированный foundation candidate; не объявляется новым прямым требованием владельца.
**SC:** SC-002
**Milestone:** P-01 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** Различать first404, повторные подтверждения, восстановление, network errors; для P-01 владелец утвердил три засчитанных 404 с интервалом минимум 24 часа между соседними подтверждениями (минимум 48 часов от первого до третьего), слишком частые проверки не увеличивают счётчик. Критерий восстановления/сброс и свежесть аналогов OP-04 ещё OPEN.
**Implementation / evidence locator:** ListingAvailabilityService; ListingPersistenceService; V18
**Verification gap:** ListingPersistenceIntegrationTest и DiscoveryQueueRepositoryIntegrationTest содержат связанные сценарии; актуальное прохождение OPEN
**Run evidence:** [writer-checks](docs/evidence/migration-2026-10-30/writer-checks.json) не доказывает выполнение этого требования. Свежего полного product run/gate нет.

**Актуальная evidence P-01:** [independent bounded availability/restoration/transitions review](docs/governance-reviews/p01-availability-result-review.md) / [run](docs/evidence/smoke-20261030T164858Z-4e22b13b/result.json) подтверждают временные границы404,HTTP restoration/reset и apartment/house sale/monthly/daily fixtures. Actual scheduler rediscovery/requeue confirmed-inactive остаётся GR-001; весь REQ/P-01 ещё не закрыт, acceptance статус не повышен.

### REQ-012 — Frozen SALE dataset examples, asking-price target, grouping/version metadata

**Origin:** DERIVED
**Source:** [assessment §4](docs/brownfield-assessment.md), S06 DERIVED scope; [source register S01–S12](docs/brownfield-assessment.md). Legacy candidate, не первичное ТЗ.
**Authority:** Реконструированный foundation candidate; не объявляется новым прямым требованием владельца.
**SC:** SC-003
**Milestone:** P-01 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** Проверить frozen SALE rows, asking-price target, group keys и version metadata на fixtures; active-only текущий contract не принимается за target historical/rental coverage или historical replay.
**Implementation / evidence locator:** DatasetProfileService; V18 dataset_profile_listing; DataIntelligenceController
**Verification gap:** DataIntelligenceServiceIntegrationTest; строгий historical replay/temporal benchmark не выполнен
**Run evidence:** [writer-checks](docs/evidence/migration-2026-10-30/writer-checks.json) не доказывает выполнение этого требования. Свежего полного product run/gate нет.

**Актуальная P-01 experimental evidence:** [независимый datasets/reproducibility review](docs/governance-reviews/p01-datasets-result-review.md) / [run](docs/evidence/smoke-20261030T182355Z-58f9c873/result.json) подтверждает version-based six-segment historical/rental freeze/replay, включая ранее eligible снятые наблюдения, as-of/dating и immutable export. Старый activeSALE DatasetProfileService остаётся неизменным. Final training admission/window/quality, duplicate split и полное выполнение требования не приняты; acceptance статус не повышен.

### NFR-001 — Shared limiter, bounded retry, Retry-After, stop anti-bot

**Origin:** DERIVED
**Source:** [assessment §4](docs/brownfield-assessment.md), S01–S03 CONFIRMED; «численный budget OPEN D01» — исторический статус исходной assessment-таблицы до U18, который установил ceiling 200/min; [source register S01–S12](docs/brownfield-assessment.md). Legacy candidate, не первичное ТЗ.
**Authority:** Реконструированный foundation candidate; не объявляется новым прямым требованием владельца.
**SC:** SC-004
**Milestone:** P-01 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** Общий ceiling 200 запросов/мин по U18; bounded retry, Retry-After и stop на anti-bot. Проверить совокупный budget всех клиентов/retries; старые 40/100 не текущий лимит.
**Implementation / evidence locator:** http/GlobalRequestLimiter, CatalogHttpClient, CatalogHttpClientConfiguration
**Scoped package evidence:** [focused offline run](docs/evidence/p01-http-limiter-2026-11-03/maven-focused-tests.txt), 7/7; [independent review PASS](docs/governance-reviews/p01-http-limiter-result-review-2.md). Confirms aggregate shared-client/retry spacing, bounded retry, delta/date Retry-After, anti-bot stop and interruption/concurrency regression.
**Verification gap:** Полное требование и acceptance остаются неподтверждёнными; scoped tests не являются deployment/runtime evidence и не закрывают полный P-01 gate.

### NFR-002 — Неперсональные sanitized данные

**Origin:** DERIVED
**Source:** [assessment §4](docs/brownfield-assessment.md), без фото/контактов/обхода; S01/S02 CONFIRMED; [source register S01–S12](docs/brownfield-assessment.md). Legacy candidate, не первичное ТЗ.
**Authority:** Реконструированный foundation candidate; не объявляется новым прямым требованием владельца.
**SC:** SC-002 / SC-003
**Milestone:** P-01 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** Неперсональные sanitized данные. Проверить fixtures и весь соответствующий контракт, включая отрицательные сценарии; текущие constants не owner thresholds.
**Implementation / evidence locator:** detail/DescriptionSanitizer, ListingPersistenceService snapshot whitelist
**Verification gap:** Fixture parser/normalizer тесты есть; отдельный негативный privacy regression pack не доказан
**Run evidence:** [writer-checks](docs/evidence/migration-2026-10-30/writer-checks.json) не доказывает выполнение этого требования. Свежего полного product run/gate нет.

### NFR-003 — Analytical cleaning не удаляет source listings, dedup только candidates

**Origin:** DERIVED
**Source:** [assessment §4](docs/brownfield-assessment.md), S01/S02 CONFIRMED; [source register S01–S12](docs/brownfield-assessment.md). Legacy candidate, не первичное ТЗ.
**Authority:** Реконструированный foundation candidate; не объявляется новым прямым требованием владельца.
**SC:** SC-003
**Milestone:** P-01 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** Analytical cleaning не удаляет source listings, dedup только candidates. Проверить fixtures и весь соответствующий контракт, включая отрицательные сценарии; текущие constants не owner thresholds.
**Implementation / evidence locator:** data/DuplicateDetectionService, DatasetProfileService; V11
**Verification gap:** Integration tests есть; отделять замену subtype/атрибутов от удаления источника
**Run evidence:** [writer-checks](docs/evidence/migration-2026-10-30/writer-checks.json) не доказывает выполнение этого требования. Свежего полного product run/gate нет.

### NFR-004 — Sort defaults/direction, server allowlist, NULL last, keyboard

**Origin:** DERIVED
**Source:** [assessment §4](docs/brownfield-assessment.md), S11 CONFIRMED; [source register S01–S12](docs/brownfield-assessment.md). Legacy candidate, не первичное ТЗ.
**Authority:** Реконструированный foundation candidate; не объявляется новым прямым требованием владельца.
**SC:** SC-005
**Milestone:** P-01 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** Каждая data table: явный естественный default и направление, сортировка содержательных столбцов, server allowlist для server pagination, NULL last в обоих направлениях, keyboard/aria.
**Implementation / evidence locator:** api/PropertyListingQueryService:270+, ListingMapQueryService:210+, discovery/DiscoveryObservationService; SortableHeader.vue; sortableTable.ts
**Scoped evidence:** [Инвентарь 14 таблиц/8 views и frontend checks](docs/evidence/p01-ui-tables-2026-11-03/table-inventory.md); synthetic keyboard/default/ARIA UI checks в `docs/evidence/p01-ui-tables-2026-11-03/browser/`. Динамические isolated API/SQL проверки четырёх server-paginated таблиц прошли в [run](docs/evidence/smoke-20261103T193154Z-66eb0745/result.json); [result review](docs/governance-reviews/p01-ui-table-gr001-result-review.md) и supplemental recheck [подтверждают GR-001 closure](docs/governance-reviews/p01-ui-table-gr001-postcheck-rereview.md). Три предшествующие fixture failures сохранены отдельно. Это только scoped package evidence: requirement acceptance NFR-004, REQ-007, SC-005 и P-01 не повышались.
**Оставшийся gate:** Не объявлять NFR-004 выполненным по одному пакету. Выполнить полный P-01 carried regression/exit review и сверить все связанные критерии на принятом snapshot.

### OWN-001 — Публичная первая версия с реальным ML-прогнозом цены предложения

**Origin:** ORIGINAL
**Source:** [owner source](docs/owner-requirements.ru.md), U01–U05, U13, F01; [owner matrix](docs/owner-requirements-matrix.md), OWN-001 / E01…E11.
**Authority:** Прямое текущее намерение владельца из записи U/F; критерий проверки — конкретизация, численные OPEN не приняты.
**SC:** SC-006
**Milestone:** P-03 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** Введённый поддерживаемый объект проходит UI→модель→результат; model/version/dataset воспроизводимы
**Implementation / evidence locator:** E01/E02 — исследовательский контур; serving/training в прежней оценке не подтверждены
**Verification gap:** E01/E02 — исследовательский контур; serving/training в прежней оценке не подтверждены
**Run evidence:** [writer-checks](docs/evidence/migration-2026-10-30/writer-checks.json) не доказывает выполнение этого требования. Свежего полного product run/gate нет.

### OWN-002 — Вся Молдова, квартиры/дома, продажа/daily/monthly

**Origin:** ORIGINAL
**Source:** [owner source](docs/owner-requirements.ru.md), U06; [owner matrix](docs/owner-requirements-matrix.md), OWN-002 / E01…E11.
**Authority:** Прямое текущее намерение владельца из записи U/F; критерий проверки — конкретизация, численные OPEN не приняты.
**SC:** SC-006
**Milestone:** P-01 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** Все заявленные сегменты доступны и раздельно проверены; цены продажи/суток/месяца не смешаны
**Implementation / evidence locator:** E03 содержит больше rental enums; инвентарь coverage/model quality OPEN
**Verification gap:** E03 содержит больше rental enums; инвентарь coverage/model quality OPEN
**Run evidence:** [writer-checks](docs/evidence/migration-2026-10-30/writer-checks.json) не доказывает выполнение этого требования. Свежего полного product run/gate нет.

### OWN-003 — Ввод характеристик и адреса либо точки на карте

**Origin:** ORIGINAL
**Source:** [owner source](docs/owner-requirements.ru.md), U03, F07; [owner matrix](docs/owner-requirements-matrix.md), OWN-003 / E01…E11.
**Authority:** Прямое текущее намерение владельца из записи U/F; критерий проверки — конкретизация, численные OPEN не приняты.
**SC:** SC-006
**Milestone:** P-03 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** Каждый способ задаёт расположение объекта для одного расчёта; переключение не теряет данные
**Implementation / evidence locator:** E04 — существующая карта listings, это не доказательство формы оценки/геокодинга
**Verification gap:** E04 — существующая карта listings, это не доказательство формы оценки/геокодинга
**Run evidence:** [writer-checks](docs/evidence/migration-2026-10-30/writer-checks.json) не доказывает выполнение этого требования. Свежего полного product run/gate нет.

### OWN-004 — Короткая форма + раскрываемые уточнения

**Origin:** ORIGINAL
**Source:** [owner source](docs/owner-requirements.ru.md), U07, F07/F08; [owner matrix](docs/owner-requirements-matrix.md), OWN-004 / E01…E11.
**Authority:** Прямое текущее намерение владельца из записи U/F; критерий проверки — конкретизация, численные OPEN не приняты.
**SC:** SC-006
**Milestone:** P-03 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** Базовый расчёт доступен без раскрытия допполей; правила final inputs проверены на данных
**Implementation / evidence locator:** Состав и missing-values policy OP-05; UX/модель не проверены
**Verification gap:** Состав и missing-values policy OP-05; UX/модель не проверены
**Run evidence:** [writer-checks](docs/evidence/migration-2026-10-30/writer-checks.json) не доказывает выполнение этого требования. Свежего полного product run/gate нет.

### OWN-005 — География и соседние предложения участвуют в оценке

**Origin:** ORIGINAL
**Source:** [owner source](docs/owner-requirements.ru.md), U01/U05/U12; [owner matrix](docs/owner-requirements-matrix.md), OWN-005 / E01…E11.
**Authority:** Прямое текущее намерение владельца из записи U/F; критерий проверки — конкретизация, численные OPEN не приняты.
**SC:** SC-007
**Milestone:** P-02 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** Зафиксирован эксперимент с/без геопризнаков на независимых сегментах и проверкой leakage
**Implementation / evidence locator:** E05; наличие geo features не доказывает полезность модели, требуемая величина эффекта OPEN
**Verification gap:** E05; наличие geo features не доказывает полезность модели, требуемая величина эффекта OPEN
**Run evidence:** [writer-checks](docs/evidence/migration-2026-10-30/writer-checks.json) не доказывает выполнение этого требования. Свежего полного product run/gate нет.

### OWN-006 — Проверка объекта по ссылке 999.md

**Origin:** ORIGINAL
**Source:** [owner source](docs/owner-requirements.ru.md), U13; [owner matrix](docs/owner-requirements-matrix.md), OWN-006 / E01…E11.
**Authority:** Прямое текущее намерение владельца из записи U/F; критерий проверки — конкретизация, численные OPEN не приняты.
**SC:** SC-006
**Milestone:** P-03 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** URL поддерживаемого объявления даёт характеристики, прогноз, сравнение исходной цены и аналоги
**Implementation / evidence locator:** E03 умеет ingestion detail; пользовательский URL→estimate flow не доказан
**Verification gap:** E03 умеет ingestion detail; пользовательский URL→estimate flow не доказан
**Run evidence:** [writer-checks](docs/evidence/migration-2026-10-30/writer-checks.json) не доказывает выполнение этого требования. Свежего полного product run/gate нет.

### OWN-007 — Прогноз и диапазон ±5%

**Origin:** ORIGINAL
**Source:** [owner source](docs/owner-requirements.ru.md), F05; [owner matrix](docs/owner-requirements-matrix.md), OWN-007 / E01…E11.
**Authority:** Прямое текущее намерение владельца из записи U/F; критерий проверки — конкретизация, численные OPEN не приняты.
**SC:** SC-006
**Milestone:** P-03 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** Нижняя граница 0.95P, верхняя 1.05P для прогноза P, включая согласованные rounding rules
**Implementation / evidence locator:** Пользовательский prediction contract/rounding не проверены; это не ML error gate
**Verification gap:** Пользовательский prediction contract/rounding не проверены; это не ML error gate
**Run evidence:** [writer-checks](docs/evidence/migration-2026-10-30/writer-checks.json) не доказывает выполнение этого требования. Свежего полного product run/gate нет.

### OWN-008 — Оценка/диапазон в EUR и MDL

**Origin:** ORIGINAL
**Source:** [owner source](docs/owner-requirements.ru.md), F06; [owner matrix](docs/owner-requirements-matrix.md), OWN-008 / E01…E11.
**Authority:** Прямое текущее намерение владельца из записи U/F; критерий проверки — конкретизация, численные OPEN не приняты.
**SC:** SC-006
**Milestone:** P-03 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** Оба отображения согласованно пересчитаны; conversion date/source определены
**Implementation / evidence locator:** E03 содержит BNM conversion ingestion; прогноз и дата пересчёта OPEN OP-09
**Verification gap:** E03 содержит BNM conversion ingestion; прогноз и дата пересчёта OPEN OP-09
**Run evidence:** [writer-checks](docs/evidence/migration-2026-10-30/writer-checks.json) не доказывает выполнение этого требования. Свежего полного product run/gate нет.

### OWN-009 — Классификация цены объявления относительно прогноза

**Origin:** ORIGINAL
**Source:** [owner source](docs/owner-requirements.ru.md), F14; [owner matrix](docs/owner-requirements-matrix.md), OWN-009 / E01…E11.
**Authority:** Прямое текущее намерение владельца из записи U/F; критерий проверки — конкретизация, численные OPEN не приняты.
**SC:** SC-006
**Milestone:** P-03 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** <0.95P: ниже; [0.95P,1.05P]: в пределах; >1.05P: выше; граничные тесты
**Implementation / evidence locator:** Не называть гарантированной ценой сделки/доказанным arbitrage; E01 не подтверждает UI flow
**Verification gap:** Не называть гарантированной ценой сделки/доказанным arbitrage; E01 не подтверждает UI flow
**Run evidence:** [writer-checks](docs/evidence/migration-2026-10-30/writer-checks.json) не доказывает выполнение этого требования. Свежего полного product run/gate нет.

### OWN-010 — Уверенность и подсказка ⓘ

**Origin:** ORIGINAL
**Source:** [owner source](docs/owner-requirements.ru.md), F04; [owner matrix](docs/owner-requirements-matrix.md), OWN-010 / E01…E11.
**Authority:** Прямое текущее намерение владельца из записи U/F; критерий проверки — конкретизация, численные OPEN не приняты.
**SC:** SC-007
**Milestone:** P-02 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** Показатель и понятная причина доступны пользователю; шкала/формула согласованы
**Implementation / evidence locator:** OP-02; степень уверенности не подменяется фиксированным ±5%
**Verification gap:** OP-02; степень уверенности не подменяется фиксированным ±5%
**Run evidence:** [writer-checks](docs/evidence/migration-2026-10-30/writer-checks.json) не доказывает выполнение этого требования. Свежего полного product run/gate нет.

### OWN-011 — При малом покрытии района прогноз с низкой уверенностью

**Origin:** ORIGINAL
**Source:** [owner source](docs/owner-requirements.ru.md), F20; [owner matrix](docs/owner-requirements-matrix.md), OWN-011 / E01…E11.
**Authority:** Прямое текущее намерение владельца из записи U/F; критерий проверки — конкретизация, численные OPEN не приняты.
**SC:** SC-007
**Milestone:** P-02 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** Sparse-data сценарий возвращает прогноз и низкую уверенность по принятой политике
**Implementation / evidence locator:** Численные sparse/quality thresholds и границы применимости OP-01/02/05
**Verification gap:** Численные sparse/quality thresholds и границы применимости OP-01/02/05
**Run evidence:** [writer-checks](docs/evidence/migration-2026-10-30/writer-checks.json) не доказывает выполнение этого требования. Свежего полного product run/gate нет.

### OWN-012 — Пользовательские аналоги только доступные

**Origin:** ORIGINAL
**Source:** [owner source](docs/owner-requirements.ru.md), U12, F03; [owner matrix](docs/owner-requirements-matrix.md), OWN-012 / E01…E11.
**Authority:** Прямое текущее намерение владельца из записи U/F; критерий проверки — конкретизация, численные OPEN не приняты.
**SC:** SC-008
**Milestone:** P-03 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** Снятые и временно исключённые объекты не возвращаются как аналоги даже при наличии в истории/train
**Implementation / evidence locator:** E04/E05; аналог ≠ строка исторической research-карты; требуется новый контракт
**Verification gap:** E04/E05; аналог ≠ строка исторической research-карты; требуется новый контракт
**Run evidence:** [writer-checks](docs/evidence/migration-2026-10-30/writer-checks.json) не доказывает выполнение этого требования. Свежего полного product run/gate нет.

### OWN-013 — Пользовательская карта и подбор аналогов по географии/характеристикам

**Origin:** ORIGINAL
**Source:** [owner source](docs/owner-requirements.ru.md), U12; [owner matrix](docs/owner-requirements-matrix.md), OWN-013 / E01…E11.
**Authority:** Прямое текущее намерение владельца из записи U/F; критерий проверки — конкретизация, численные OPEN не приняты.
**SC:** SC-008
**Milestone:** P-03 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** Карта показывает выбранные доступные аналоги; фильтры/алгоритм имеют проверяемую спецификацию
**Implementation / evidence locator:** E04; similarity rules OP-07
**Verification gap:** E04; similarity rules OP-07
**Run evidence:** [writer-checks](docs/evidence/migration-2026-10-30/writer-checks.json) не доказывает выполнение этого требования. Свежего полного product run/gate нет.

### OWN-014 — Динамика цен, районы, поиск предложений ниже оценки

**Origin:** ORIGINAL
**Source:** [owner source](docs/owner-requirements.ru.md), U11; [owner matrix](docs/owner-requirements-matrix.md), OWN-014 / E01…E11.
**Authority:** Прямое текущее намерение владельца из записи U/F; критерий проверки — конкретизация, численные OPEN не приняты.
**SC:** SC-008
**Milestone:** P-03 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** Для каждого сценария есть определённые расчёт/период/срез и пользовательское представление
**Implementation / evidence locator:** E01/E06 — EDA foundation, новые сценарии и критерии OP-09
**Verification gap:** E01/E06 — EDA foundation, новые сценарии и критерии OP-09
**Run evidence:** [writer-checks](docs/evidence/migration-2026-10-30/writer-checks.json) не доказывает выполнение этого требования. Свежего полного product run/gate нет.

### OWN-015 — Снятые сохраняются для истории и допускаются в train

**Origin:** ORIGINAL
**Source:** [Решение об экспериментальном выборе окна](docs/decisions/2026-10-30-training-window-evaluation.md), 2026-10-30; [owner source](docs/owner-requirements.ru.md), F03/F13; [owner matrix](docs/owner-requirements-matrix.md), OWN-015 / E01…E11.
**Authority:** Прямое текущее намерение владельца из записи U/F; критерий проверки — конкретизация, численные OPEN не приняты.
**SC:** SC-009
**Milestone:** P-01 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** История не удаляется по факту снятия; после решения OP-03 отдельно проверить включение исторических training examples снятых в пределах принятого окна. Исключение из пользовательских аналогов OWN-012/016 не является общим запретом на train
**Implementation / evidence locator:** E07: текущий frozen dataset path — только SALE, is_active=TRUE и availability_status='ACTIVE'; suspected/inactive исключены независимо от возраста. Хранение строк в БД не доказывает их включение в dataset. Окно OP-03 OPEN; daily/monthly dataset coverage OWN-002 и gates OWN-018 требуют отдельного подтверждения (AR-002)
**Verification gap:** E07: текущий frozen dataset path — только SALE, is_active=TRUE и availability_status='ACTIVE'; suspected/inactive исключены независимо от возраста. Хранение строк в БД не доказывает их включение в dataset. Окно OP-03 OPEN; daily/monthly dataset coverage OWN-002 и gates OWN-018 требуют отдельного подтверждения (AR-002)
**Run evidence:** [writer-checks](docs/evidence/migration-2026-10-30/writer-checks.json) не доказывает выполнение этого требования. Свежего полного product run/gate нет.

**Уточнение OP-03:** метод выбора утверждён — сравнение возрастных окон по качеству модели; численное окно и начало отсчёта не выбраны. P-01 проверяет воспроизводимые параметризуемые выборки, P-02 — эксперимент и обоснование выбора. Срок отбора для обучения не является разрешением удаления исходной истории.

**Актуальная P-01 experimental evidence:** [независимый datasets/reproducibility review](docs/governance-reviews/p01-datasets-result-review.md) / [run](docs/evidence/smoke-20261030T182355Z-58f9c873/result.json) подтверждает version-based six-segment historical/rental freeze/replay, включая ранее eligible снятые наблюдения, as-of/dating и immutable export. Старый activeSALE DatasetProfileService остаётся неизменным. Final training admission/window/quality, duplicate split и полное выполнение требования не приняты; acceptance статус не повышен.

### OWN-016 — Первый 404 исключает из аналогов

**Origin:** ORIGINAL
**Source:** [Явное утверждение числа/интервала для P-01](docs/decisions/2026-10-30-404-confirmation-policy.md), 2026-10-30; [Подтверждение first404/снятия/восстановления](docs/decisions/2026-10-30-availability-restoration.md), 2026-10-30; [owner source](docs/owner-requirements.ru.md), F18; [owner matrix](docs/owner-requirements-matrix.md), OWN-016 / E01…E11.
**Authority:** Прямое текущее намерение владельца из записи U/F; критерий проверки — конкретизация, численные OPEN не приняты.
**SC:** SC-008
**Milestone:** P-01 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** Первая 404 временно исключает объявление из пользовательских аналогов; снятие требует повторных подтверждений, при восстановлении доступности объявление возвращается в аналоги с учётом остальных критериев сопоставимости. История сохраняется; first404/confirmed404/restored/network-error различимы, network errors не снятие. Для P-01 число/интервал утверждены: три засчитанных 404 с интервалом минимум 24 часа между соседними подтверждениями; технический критерий восстановления/сброс и свежесть аналогов OP-04 OPEN
**Implementation / evidence locator:** E07: код содержит 3 подтверждения с интервалом минимум 24 часа; теперь это явно утверждено владельцем для P-01, но свежие boundary/restoration tests ещё не исполнены
**Verification gap:** E07: код содержит 3 подтверждения с интервалом минимум 24 часа; теперь это явно утверждено владельцем для P-01, но свежие boundary/restoration tests ещё не исполнены
**Run evidence:** [writer-checks](docs/evidence/migration-2026-10-30/writer-checks.json) не доказывает выполнение этого требования. Свежего полного product run/gate нет.

### OWN-017 — Admin сравнение/ручная разметка дублей

**Origin:** ORIGINAL
**Source:** [owner source](docs/owner-requirements.ru.md), U10/F16; [owner matrix](docs/owner-requirements-matrix.md), OWN-017 / E01…E11.
**Authority:** Прямое текущее намерение владельца из записи U/F; критерий проверки — конкретизация, численные OPEN не приняты.
**SC:** SC-008
**Milestone:** P-01 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** Две карточки, характеристики/адрес/история, выбор one/different/unsure, сохранение решения
**Implementation / evidence locator:** E08 содержит candidates/link tables; ручной workflow и влияние на train/split требуют проверки
**Verification gap:** E08 содержит candidates/link tables; ручной workflow и влияние на train/split требуют проверки
**Run evidence:** [writer-checks](docs/evidence/migration-2026-10-30/writer-checks.json) не доказывает выполнение этого требования. Свежего полного product run/gate нет.

### OWN-018 — Обучение с новыми данными, обязательные тесты перед заменой

**Origin:** ORIGINAL
**Source:** [owner source](docs/owner-requirements.ru.md), U04/F09; [owner matrix](docs/owner-requirements-matrix.md), OWN-018 / E01…E11.
**Authority:** Прямое текущее намерение владельца из записи U/F; критерий проверки — конкретизация, численные OPEN не приняты.
**SC:** SC-009
**Milestone:** P-02 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** Непрошедшая gate версия не заменяет рабочую; отчёт для каждой кандидатной версии
**Implementation / evidence locator:** E02/E09: roadmap не является работающим training pipeline; gates OP-01/08
**Verification gap:** E02/E09: roadmap не является работающим training pipeline; gates OP-01/08
**Run evidence:** [writer-checks](docs/evidence/migration-2026-10-30/writer-checks.json) не доказывает выполнение этого требования. Свежего полного product run/gate нет.

**Актуальная P-01 experimental evidence:** [независимый datasets/reproducibility review](docs/governance-reviews/p01-datasets-result-review.md) / [run](docs/evidence/smoke-20261030T182355Z-58f9c873/result.json) подтверждает version-based six-segment historical/rental freeze/replay, включая ранее eligible снятые наблюдения, as-of/dating и immutable export. Старый activeSALE DatasetProfileService остаётся неизменным. Final training admission/window/quality, duplicate split и полное выполнение требования не приняты; acceptance статус не повышен.

### OWN-019 — Публикует администратор после тестов

**Origin:** ORIGINAL
**Source:** [owner source](docs/owner-requirements.ru.md), F10; [owner matrix](docs/owner-requirements-matrix.md), OWN-019 / E01…E11.
**Authority:** Прямое текущее намерение владельца из записи U/F; критерий проверки — конкретизация, численные OPEN не приняты.
**SC:** SC-009
**Milestone:** P-04 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** Успешные тесты переводят в ожидание; публикация только отдельным admin действием
**Implementation / evidence locator:** Auth/model registry/publish audit не подтверждены
**Verification gap:** Auth/model registry/publish audit не подтверждены
**Run evidence:** [writer-checks](docs/evidence/migration-2026-10-30/writer-checks.json) не доказывает выполнение этого требования. Свежего полного product run/gate нет.

### OWN-020 — Триггеры: ухудшение→накопление→расписание

**Origin:** ORIGINAL
**Source:** [owner source](docs/owner-requirements.ru.md), F11; [owner matrix](docs/owner-requirements-matrix.md), OWN-020 / E01…E11.
**Authority:** Прямое текущее намерение владельца из записи U/F; критерий проверки — конкретизация, численные OPEN не приняты.
**SC:** SC-009
**Milestone:** P-04 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** При нескольких причинах фиксируется приоритетная; lower triggers работают без higher, не all-of
**Implementation / evidence locator:** E09; существующее scraping schedule не retraining schedule; OP-06
**Verification gap:** E09; существующее scraping schedule не retraining schedule; OP-06
**Run evidence:** [writer-checks](docs/evidence/migration-2026-10-30/writer-checks.json) не доказывает выполнение этого требования. Свежего полного product run/gate нет.

### OWN-021 — Анонимный расчёт/карта/аналоги, отдельный admin вход

**Origin:** ORIGINAL
**Source:** [owner source](docs/owner-requirements.ru.md), U17/F12; [owner matrix](docs/owner-requirements-matrix.md), OWN-021 / E01…E11.
**Authority:** Прямое текущее намерение владельца из записи U/F; критерий проверки — конкретизация, численные OPEN не приняты.
**SC:** SC-010
**Milestone:** P-04 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** Посетителю не нужен аккаунт; неавторизованный пользователь не выполняет admin действия
**Implementation / evidence locator:** E01 router содержит collection/quality views; UI route сам по себе не access control
**Verification gap:** E01 router содержит collection/quality views; UI route сам по себе не access control
**Run evidence:** [writer-checks](docs/evidence/migration-2026-10-30/writer-checks.json) не доказывает выполнение этого требования. Свежего полного product run/gate нет.

### OWN-022 — RU/RO/EN всей первой версии

**Origin:** ORIGINAL
**Source:** [owner source](docs/owner-requirements.ru.md), F15; [owner matrix](docs/owner-requirements-matrix.md), OWN-022 / E01…E11.
**Authority:** Прямое текущее намерение владельца из записи U/F; критерий проверки — конкретизация, численные OPEN не приняты.
**SC:** SC-010
**Milestone:** P-03 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** Формы, результаты, подсказки, статусы/ошибки локализованы, переключение работает
**Implementation / evidence locator:** E01 router сейчас RU titles; полнота i18n независимым review не проверена
**Verification gap:** E01 router сейчас RU titles; полнота i18n независимым review не проверена
**Run evidence:** [writer-checks](docs/evidence/migration-2026-10-30/writer-checks.json) не доказывает выполнение этого требования. Свежего полного product run/gate нет.

### OWN-023 — Сохранять историю, версии и расчёты без текущего срока удаления

**Origin:** ORIGINAL
**Source:** [Решение о хранении технической истории](docs/decisions/2026-10-30-retention-all-data.md), прямой ответ владельца 2026-10-30; [owner source](docs/owner-requirements.ru.md), U14/F13; [owner matrix](docs/owner-requirements-matrix.md), OWN-023 / E01…E11.
**Authority:** Прямое текущее намерение владельца из записи U/F; критерий проверки — конкретизация, численные OPEN не приняты.
**SC:** SC-009
**Milestone:** P-01 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** Доступны datasets/model versions/test results/calculations/history; месячный expiry не применяется как owner policy; включая техническую историю сбора/discovery observations, без автоматического удаления по возрасту до отдельного решения владельца об очистке
**Implementation / evidence locator:** E10/E09/E11: cutoff скрывает старые discovery observations в API, отдельный scheduled cleanup удаляет их; default 30 дней — факт кода/конфига, не решение владельца. scraping.schedule.enabled=false не отключает cleanup. Расхождение с F13 установлено; owner policy теперь согласована: хранить также observations без текущего срока удаления; исправление и проверка реализации остаются в P-01, storage cost OP-08 OPEN (AR-001)
**Verification gap:** E10/E09/E11: cutoff скрывает старые discovery observations в API, отдельный scheduled cleanup удаляет их; default 30 дней — факт кода/конфига, не решение владельца. scraping.schedule.enabled=false не отключает cleanup. Расхождение с F13 установлено; owner policy теперь согласована: хранить также observations без текущего срока удаления; исправление и проверка реализации остаются в P-01, storage cost OP-08 OPEN (AR-001)
**Run evidence:** [writer-checks](docs/evidence/migration-2026-10-30/writer-checks.json) не доказывает выполнение этого требования. Свежего полного product run/gate нет.

**Актуальная P-01 evidence:** [независимый review первого retain-all пакета](docs/governance-reviews/p01-retention-result-review.md) подтвердил removal API age cutoff/scheduled deletion и неизменность старых observations в isolated run smoke-20261030T135806Z-313a47ed. Описанные выше 30-day cutoff/cleanup — состояние до этого исправления. Это не полное выполнение OWN-023 для всех видов данных и не обновление working deployment; acceptance статус не повышен.

### OWN-024 — Логирование процесса

**Origin:** ORIGINAL
**Source:** [owner source](docs/owner-requirements.ru.md), F13; [owner matrix](docs/owner-requirements-matrix.md), OWN-024 / E01…E11.
**Authority:** Прямое текущее намерение владельца из записи U/F; критерий проверки — конкретизация, численные OPEN не приняты.
**SC:** SC-009
**Milestone:** P-04 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** Есть договорённый audit событий сбора/ошибок/train/test/admin publish; traceable run IDs
**Implementation / evidence locator:** E10 — jobs/events foundation; полный состав/операционные ограничения OP-08
**Verification gap:** E10 — jobs/events foundation; полный состав/операционные ограничения OP-08
**Run evidence:** [writer-checks](docs/evidence/migration-2026-10-30/writer-checks.json) не доказывает выполнение этого требования. Свежего полного product run/gate нет.

### OWN-025 — HTTP ceiling 200 запросов/мин

**Origin:** ORIGINAL
**Source:** [owner source](docs/owner-requirements.ru.md), U18; [owner matrix](docs/owner-requirements-matrix.md), OWN-025 / E01…E11.
**Authority:** Прямое текущее намерение владельца из записи U/F; критерий проверки — конкретизация, численные OPEN не приняты.
**SC:** SC-004
**Milestone:** P-01 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** Shared limiter не превышает установленный budget, retries/BNM/discovery/detail учитываются
**Scoped package evidence:** [focused offline run](docs/evidence/p01-http-limiter-2026-11-03/maven-focused-tests.txt), 7/7; [independent review PASS](docs/governance-reviews/p01-http-limiter-result-review-2.md). The tested shared limiter resolves the approved 200/min ceiling to 300 ms minimum spacing and aggregates clients/retries.
**Verification gap:** Scoped code tests do not prove deployed traffic behavior; OWN-025 and full P-01 acceptance remain unconfirmed pending complete milestone review.

### OWN-026 — Не требовать конкретного времени ответа сейчас

**Origin:** ORIGINAL
**Source:** [owner source](docs/owner-requirements.ru.md), F19; [owner matrix](docs/owner-requirements-matrix.md), OWN-026 / E01…E11.
**Authority:** Прямое текущее намерение владельца из записи U/F; критерий проверки — конкретизация, численные OPEN не приняты.
**SC:** SC-010
**Milestone:** P-04 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** Не выдавать произвольный SLA за согласованную приёмку; retries/timeouts специфицировать технически
**Implementation / evidence locator:** Жёсткий порог времени OPEN; это не разрешение бесконечных запросов
**Verification gap:** Жёсткий порог времени OPEN; это не разрешение бесконечных запросов
**Run evidence:** [writer-checks](docs/evidence/migration-2026-10-30/writer-checks.json) не доказывает выполнение этого требования. Свежего полного product run/gate нет.

### TECH-01 — Temporal/group/spatial evaluation, независимый holdout, проверка source/target leakage

**Origin:** DERIVED
**Source:** [owner matrix](docs/owner-requirements-matrix.md), TECH-01, основание OWN-005/018, ML_ROADMAP.
**Authority:** Предложение, не owner approval. Требуется согласовать технический контракт до реализации.
**SC:** SC-007
**Milestone:** P-02 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** Temporal/group/spatial evaluation, независимый holdout, проверка source/target leakage. Принятая validation strategy и воспроизводимый run
**Implementation / evidence locator:** Предлагаемая техническая конкретизация; стек и реализация не утверждены.
**Verification gap:** Принятая validation strategy и воспроизводимый run
**Run evidence:** [writer-checks](docs/evidence/migration-2026-10-30/writer-checks.json) не доказывает выполнение этого требования. Свежего полного product run/gate нет.

### TECH-02 — Общие/сегментные metrics + baseline/champion comparison + API tests

**Origin:** DERIVED
**Source:** [owner matrix](docs/owner-requirements-matrix.md), TECH-02, основание F09 и обсуждение ML practices.
**Authority:** Предложение, не owner approval. Требуется согласовать технический контракт до реализации.
**SC:** SC-007
**Milestone:** P-02 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** Общие/сегментные metrics + baseline/champion comparison + API tests. Метрики, численные thresholds, неприкосновенность final holdout при repeated promotion
**Implementation / evidence locator:** Предлагаемая техническая конкретизация; стек и реализация не утверждены.
**Verification gap:** Метрики, численные thresholds, неприкосновенность final holdout при repeated promotion
**Run evidence:** [writer-checks](docs/evidence/migration-2026-10-30/writer-checks.json) не доказывает выполнение этого требования. Свежего полного product run/gate нет.

### TECH-03 — Versioned artifacts, мониторинг и rollback опубликованной модели

**Origin:** DERIVED
**Source:** [owner matrix](docs/owner-requirements-matrix.md), TECH-03, основание OWN-018/019/023/024.
**Authority:** Предложение, не owner approval. Требуется согласовать технический контракт до реализации.
**SC:** SC-009
**Milestone:** P-04 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** Versioned artifacts, мониторинг и rollback опубликованной модели. Дизайн, проверяемая процедура отката, аудит
**Implementation / evidence locator:** Предлагаемая техническая конкретизация; стек и реализация не утверждены.
**Verification gap:** Дизайн, проверяемая процедура отката, аудит
**Run evidence:** [writer-checks](docs/evidence/migration-2026-10-30/writer-checks.json) не доказывает выполнение этого требования. Свежего полного product run/gate нет.

### TECH-04 — Автогеопризнаки и заполнение доступных полей по URL с исправлением

**Origin:** DERIVED
**Source:** [owner matrix](docs/owner-requirements-matrix.md), TECH-04, основание F07/F08/U13.
**Authority:** Предложение, не owner approval. Требуется согласовать технический контракт до реализации.
**SC:** SC-006
**Milestone:** P-03 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** Автогеопризнаки и заполнение доступных полей по URL с исправлением. Геокодер, разрешённые источники, input/source consistency и UI acceptance
**Implementation / evidence locator:** Предлагаемая техническая конкретизация; стек и реализация не утверждены.
**Verification gap:** Геокодер, разрешённые источники, input/source consistency и UI acceptance
**Run evidence:** [writer-checks](docs/evidence/migration-2026-10-30/writer-checks.json) не доказывает выполнение этого требования. Свежего полного product run/gate нет.

### TECH-05 — Проверяемая методика уверенности отдельно от fixed ±5%

**Origin:** DERIVED
**Source:** [owner matrix](docs/owner-requirements-matrix.md), TECH-05, основание OWN-010/011.
**Authority:** Предложение, не owner approval. Требуется согласовать технический контракт до реализации.
**SC:** SC-007
**Milestone:** P-02 (PROPOSED / PLANNED; [gate](implementation-plan.md))
**Acceptance:** Проверяемая методика уверенности отдельно от fixed ±5%. Шкала, эмпирическая проверка качества/тексты для низкого покрытия
**Implementation / evidence locator:** Предлагаемая техническая конкретизация; стек и реализация не утверждены.
**Verification gap:** Шкала, эмпирическая проверка качества/тексты для низкого покрытия
**Run evidence:** [writer-checks](docs/evidence/migration-2026-10-30/writer-checks.json) не доказывает выполнение этого требования. Свежего полного product run/gate нет.

## Source interpretation / OPEN

Legacy table implementation paths относительны backend/src/main/java/com/project/scrapping999; test names — backend/src/test/java/com/project/scrapping999. S* и E* сохраняют смысл из assessment/owner matrix. Все ссылки относятся к входному dirty snapshot, не только HEAD. ORIGINAL не приписывает текущие U/F первому commit.

D01–D06/AR-001/AR-002 и OP-01…10: [specification](specification.md). Никакие code constants, default retention, SLA или ML thresholds не утверждаются молча. Историческая REQ-011 с 3/24h теперь явно отделяет implementation от целевого F18/OP-04; NFR-001 принимает owner ceiling U18; REQ-012 остаётся foundation frozen SALE, а target historical/rental gates — OWN-002/015/018. Это прослеживаемая конкретизация, не изменение product code.
