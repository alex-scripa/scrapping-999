# Acceptance — evidence inventory

Дата 2026-10-30. [Input snapshot](migration-baseline.md); [requirements](../requirements.md). **READY_FOR_INDEPENDENT_REVIEW**, не принятая baseline. Все 47 записей Неподтверждено; ни один продуктовый milestone не завершён.

Audit перед записью: изучены owner matrix/U/F, legacy assessment §4, independent APPROVE и его evidence limits, текущие dataset/retention/router/config sources. Старые mixed Surefire XML (70 tests / 1 failure) не current PASS. Safe Python classifier test не проверяет целый REQ-010; fixture OSM skip не скрывается. Свежего полного независимого product run/revision→gate evidence нет, поэтому консервативно не ставятся «Выполнено» или «Частично». Установленные gaps описаны отдельно; статус Неподтверждено не отрицает эти gaps.

Canonical statuses: Выполнено / Частично / Не выполнено / Неприменимо / Неподтверждено. Один ID — одна detail entry и одна summary row. Source authority, acceptance и milestone — в requirements; source/code existence не behavioral evidence. TECH-* — предложения, legacy REQ/NFR — реконструкция; 47 не число независимых features и не принятый denominator готовности продукта. Процент не вычисляется.

## Сводная таблица

| ID | Требование | Статус | Что осталось | Evidence |
|---|---|---|---|---|
| REQ-001 | Discovery apartments/houses, канонический URL, oldest-first | Неподтверждено | P-01; actual verification/gate отсутствуют | [inventory](../requirements.md) |
| REQ-002 | Idempotent natural key, терминальные states сохраняются | Неподтверждено | P-01; actual verification/gate отсутствуют | [inventory](../requirements.md) |
| REQ-003 | Detail отдельно от discovery, классификация/normalization/validation | Неподтверждено | P-01; actual verification/gate отсутствуют | [inventory](../requirements.md) |
| REQ-004 | Исходная валюта, dated BNM rate и MDL, subtype атомарно | Неподтверждено | P-01; actual verification/gate отсутствуют | [inventory](../requirements.md) |
| REQ-005 | Цена, snapshots/lifecycle сохраняются при изменениях | Неподтверждено | P-01; actual verification/gate отсутствуют | [inventory](../requirements.md) |
| REQ-006 | Асинхронные jobs, counters/events/cancel | Неподтверждено | P-01; actual verification/gate отсутствуют | [inventory](../requirements.md) |
| REQ-007 | Search/filter/pagination, detail, EDA/quality UI/API | Неподтверждено | P-01; actual verification/gate отсутствуют | [inventory](../requirements.md) |
| REQ-008 | Rebuildable features, duplicate candidates, profiles | Неподтверждено | P-01; actual verification/gate отсутствуют | [inventory](../requirements.md) |
| REQ-009 | Durable schedule, incremental/full checkpoints, refresh, stale recovery | Неподтверждено | P-01; actual verification/gate отсутствуют | [inventory](../requirements.md) |
| REQ-010 | Map, локальные OSM POI, versioned comparables | Неподтверждено | P-01; actual verification/gate отсутствуют | [inventory](../requirements.md) |
| REQ-011 | 3 spaced 404, legacy availability, source price semantics | Неподтверждено | P-01; actual verification/gate отсутствуют | [inventory](../requirements.md) |
| REQ-012 | Frozen SALE dataset examples, asking-price target, grouping/version metadata | Неподтверждено | P-01; actual verification/gate отсутствуют | [inventory](../requirements.md) |
| NFR-001 | Shared limiter, bounded retry, Retry-After, stop anti-bot | Неподтверждено | P-01; actual verification/gate отсутствуют | [inventory](../requirements.md) |
| NFR-002 | Неперсональные sanitized данные | Неподтверждено | P-01; actual verification/gate отсутствуют | [inventory](../requirements.md) |
| NFR-003 | Analytical cleaning не удаляет source listings, dedup только candidates | Неподтверждено | P-01; actual verification/gate отсутствуют | [inventory](../requirements.md) |
| NFR-004 | Sort defaults/direction, server allowlist, NULL last, keyboard | Неподтверждено | P-01; actual verification/gate отсутствуют | [inventory](../requirements.md) |
| OWN-001 | Публичная первая версия с реальным ML-прогнозом цены предложения | Неподтверждено | P-03; actual verification/gate отсутствуют | [inventory](../requirements.md) |
| OWN-002 | Вся Молдова, квартиры/дома, продажа/daily/monthly | Неподтверждено | P-01; actual verification/gate отсутствуют | [inventory](../requirements.md) |
| OWN-003 | Ввод характеристик и адреса либо точки на карте | Неподтверждено | P-03; actual verification/gate отсутствуют | [inventory](../requirements.md) |
| OWN-004 | Короткая форма + раскрываемые уточнения | Неподтверждено | P-03; actual verification/gate отсутствуют | [inventory](../requirements.md) |
| OWN-005 | География и соседние предложения участвуют в оценке | Неподтверждено | P-02; actual verification/gate отсутствуют | [inventory](../requirements.md) |
| OWN-006 | Проверка объекта по ссылке 999.md | Неподтверждено | P-03; actual verification/gate отсутствуют | [inventory](../requirements.md) |
| OWN-007 | Прогноз и диапазон ±5% | Неподтверждено | P-03; actual verification/gate отсутствуют | [inventory](../requirements.md) |
| OWN-008 | Оценка/диапазон в EUR и MDL | Неподтверждено | P-03; actual verification/gate отсутствуют | [inventory](../requirements.md) |
| OWN-009 | Классификация цены объявления относительно прогноза | Неподтверждено | P-03; actual verification/gate отсутствуют | [inventory](../requirements.md) |
| OWN-010 | Уверенность и подсказка ⓘ | Неподтверждено | P-02; actual verification/gate отсутствуют | [inventory](../requirements.md) |
| OWN-011 | При малом покрытии района прогноз с низкой уверенностью | Неподтверждено | P-02; actual verification/gate отсутствуют | [inventory](../requirements.md) |
| OWN-012 | Пользовательские аналоги только доступные | Неподтверждено | P-03; actual verification/gate отсутствуют | [inventory](../requirements.md) |
| OWN-013 | Пользовательская карта и подбор аналогов по географии/характеристикам | Неподтверждено | P-03; actual verification/gate отсутствуют | [inventory](../requirements.md) |
| OWN-014 | Динамика цен, районы, поиск предложений ниже оценки | Неподтверждено | P-03; actual verification/gate отсутствуют | [inventory](../requirements.md) |
| OWN-015 | Снятые сохраняются для истории и допускаются в train | Неподтверждено | P-01; actual verification/gate отсутствуют | [inventory](../requirements.md) |
| OWN-016 | Первый 404 исключает из аналогов | Неподтверждено | P-01; actual verification/gate отсутствуют | [inventory](../requirements.md) |
| OWN-017 | Admin сравнение/ручная разметка дублей | Неподтверждено | P-01; actual verification/gate отсутствуют | [inventory](../requirements.md) |
| OWN-018 | Обучение с новыми данными, обязательные тесты перед заменой | Неподтверждено | P-02; actual verification/gate отсутствуют | [inventory](../requirements.md) |
| OWN-019 | Публикует администратор после тестов | Неподтверждено | P-04; actual verification/gate отсутствуют | [inventory](../requirements.md) |
| OWN-020 | Триггеры: ухудшение→накопление→расписание | Неподтверждено | P-04; actual verification/gate отсутствуют | [inventory](../requirements.md) |
| OWN-021 | Анонимный расчёт/карта/аналоги, отдельный admin вход | Неподтверждено | P-04; actual verification/gate отсутствуют | [inventory](../requirements.md) |
| OWN-022 | RU/RO/EN всей первой версии | Неподтверждено | P-03; actual verification/gate отсутствуют | [inventory](../requirements.md) |
| OWN-023 | Сохранять историю, версии и расчёты без текущего срока удаления | Неподтверждено | P-01; actual verification/gate отсутствуют | [inventory](../requirements.md) |
| OWN-024 | Логирование процесса | Неподтверждено | P-04; actual verification/gate отсутствуют | [inventory](../requirements.md) |
| OWN-025 | HTTP ceiling 200 запросов/мин | Неподтверждено | P-01; actual verification/gate отсутствуют | [inventory](../requirements.md) |
| OWN-026 | Не требовать конкретного времени ответа сейчас | Неподтверждено | P-04; actual verification/gate отсутствуют | [inventory](../requirements.md) |
| TECH-01 | Temporal/group/spatial evaluation, независимый holdout, проверка source/target leakage | Неподтверждено | P-02; actual verification/gate отсутствуют | [inventory](../requirements.md) |
| TECH-02 | Общие/сегментные metrics + baseline/champion comparison + API tests | Неподтверждено | P-02; actual verification/gate отсутствуют | [inventory](../requirements.md) |
| TECH-03 | Versioned artifacts, мониторинг и rollback опубликованной модели | Неподтверждено | P-04; actual verification/gate отсутствуют | [inventory](../requirements.md) |
| TECH-04 | Автогеопризнаки и заполнение доступных полей по URL с исправлением | Неподтверждено | P-03; actual verification/gate отсутствуют | [inventory](../requirements.md) |
| TECH-05 | Проверяемая методика уверенности отдельно от fixed ±5% | Неподтверждено | P-02; actual verification/gate отсутствуют | [inventory](../requirements.md) |

## Полный список требований

### REQ-001 — Discovery apartments/houses, канонический URL, oldest-first

**Статус:** Неподтверждено
**Provenance:** DERIVED; [assessment §4](brownfield-assessment.md), S01/S03 CONFIRMED; [source register S01–S12](brownfield-assessment.md). Legacy candidate, не первичное ТЗ.
**Критерий:** Discovery apartments/houses, канонический URL, oldest-first. Проверить fixtures и весь соответствующий контракт, включая отрицательные сценарии; текущие constants не owner thresholds.
**SC / milestone:** SC-001; P-01 PROPOSED.
**Ориентир реализации / tests:** infrastructure/graphql/GraphQlCatalogClient.java; discovery/CatalogDiscoveryService.java; application.yml
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** infrastructure/graphql/GraphQlCatalogClientTest; discovery/CatalogDiscoveryServiceTest; живой контракт не перепроверен

### REQ-002 — Idempotent natural key, терминальные states сохраняются

**Статус:** Неподтверждено
**Provenance:** DERIVED; [assessment §4](brownfield-assessment.md), S02 CONFIRMED; [source register S01–S12](brownfield-assessment.md). Legacy candidate, не первичное ТЗ.
**Критерий:** Idempotent natural key, терминальные states сохраняются. Проверить fixtures и весь соответствующий контракт, включая отрицательные сценарии; текущие constants не owner thresholds.
**SC / milestone:** SC-001; P-01 PROPOSED.
**Ориентир реализации / tests:** discovery/DiscoveryUpsertService.java; ListingDiscoveryQueueRepository.java; V1–V3
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** DiscoveryQueueRepositoryIntegrationTest; свежий PostgreSQL run отсутствует

### REQ-003 — Detail отдельно от discovery, классификация/normalization/validation

**Статус:** Неподтверждено
**Provenance:** DERIVED; [assessment §4](brownfield-assessment.md), S02 CONFIRMED; [source register S01–S12](brownfield-assessment.md). Legacy candidate, не первичное ТЗ.
**Критерий:** Detail отдельно от discovery, классификация/normalization/validation. Проверить fixtures и весь соответствующий контракт, включая отрицательные сценарии; текущие constants не owner thresholds.
**SC / milestone:** SC-002; P-01 PROPOSED.
**Ориентир реализации / tests:** detail/DetailProcessingService, DetailPageParser, PropertyNormalizer, OfferTypeClassifier
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** DetailPageParserTest, PropertyNormalizerTest, OfferTypeClassifierTest, DetailProcessingServiceTest; D03 OPEN

### REQ-004 — Исходная валюта, dated BNM rate и MDL, subtype атомарно

**Статус:** Неподтверждено
**Provenance:** DERIVED; [assessment §4](brownfield-assessment.md), S01/S02 CONFIRMED; [source register S01–S12](brownfield-assessment.md). Legacy candidate, не первичное ТЗ.
**Критерий:** Исходная валюта, dated BNM rate и MDL, subtype атомарно. Проверить fixtures и весь соответствующий контракт, включая отрицательные сценарии; текущие constants не owner thresholds.
**SC / milestone:** SC-002; P-01 PROPOSED.
**Ориентир реализации / tests:** detail/BnmExchangeRateClient, ListingPersistenceService; V4/V6/V7
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** ListingPersistenceIntegrationTest; отдельное покрытие отказов BNM/дат курса требует инвентаризации

### REQ-005 — Цена, snapshots/lifecycle сохраняются при изменениях

**Статус:** Неподтверждено
**Provenance:** DERIVED; [assessment §4](brownfield-assessment.md), S01/S02 CONFIRMED; [source register S01–S12](brownfield-assessment.md). Legacy candidate, не первичное ТЗ.
**Критерий:** Цена, snapshots/lifecycle сохраняются при изменениях. Проверить fixtures и весь соответствующий контракт, включая отрицательные сценарии; текущие constants не owner thresholds.
**SC / milestone:** SC-002; P-01 PROPOSED.
**Ориентир реализации / tests:** ListingPersistenceService; V11/V18
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** ListingPersistenceIntegrationTest; source price vs FX проверять отдельно; immutable replay всех полей не доказан

### REQ-006 — Асинхронные jobs, counters/events/cancel

**Статус:** Неподтверждено
**Provenance:** DERIVED; [assessment §4](brownfield-assessment.md), S01/S02 CONFIRMED; [source register S01–S12](brownfield-assessment.md). Legacy candidate, не первичное ТЗ.
**Критерий:** Асинхронные jobs, counters/events/cancel. Проверить fixtures и весь соответствующий контракт, включая отрицательные сценарии; текущие constants не owner thresholds.
**SC / milestone:** SC-004; P-01 PROPOSED.
**Ориентир реализации / tests:** scraping/ScrapingJobService; api/ScrapingJobController; V8/V9; CollectionView.vue
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** DetailProcessingServiceTest частично; UI cancel/recovery end-to-end не выполнен

### REQ-007 — Search/filter/pagination, detail, EDA/quality UI/API

**Статус:** Неподтверждено
**Provenance:** DERIVED; [assessment §4](brownfield-assessment.md), S01/S04 CONFIRMED; [source register S01–S12](brownfield-assessment.md). Legacy candidate, не первичное ТЗ.
**Критерий:** Search/filter/pagination, detail, EDA/quality UI/API. Проверить fixtures и весь соответствующий контракт, включая отрицательные сценарии; текущие constants не owner thresholds.
**SC / milestone:** SC-003; P-01 PROPOSED.
**Ориентир реализации / tests:** api/PropertyListingQueryService, EdaQueryService, FeatureAssociationService; frontend/src/router.ts
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** PropertyListingQueryServiceTest, EdaQueryServiceIntegrationTest; frontend имеет build script, test script отсутствует

### REQ-008 — Rebuildable features, duplicate candidates, profiles

**Статус:** Неподтверждено
**Provenance:** DERIVED; [assessment §4](brownfield-assessment.md), S01/S04 CONFIRMED; [source register S01–S12](brownfield-assessment.md). Legacy candidate, не первичное ТЗ.
**Критерий:** Rebuildable features, duplicate candidates, profiles. Проверить fixtures и весь соответствующий контракт, включая отрицательные сценарии; текущие constants не owner thresholds.
**SC / milestone:** SC-003; P-01 PROPOSED.
**Ориентир реализации / tests:** data/DerivedFeatureService, DuplicateDetectionService, DatasetProfileService; V11
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** DataIntelligenceServiceIntegrationTest; accuracy dedup/coverage на размеченной выборке OPEN

### REQ-009 — Durable schedule, incremental/full checkpoints, refresh, stale recovery

**Статус:** Неподтверждено
**Provenance:** DERIVED; [assessment §4](brownfield-assessment.md), S05 DERIVED scope; [source register S01–S12](brownfield-assessment.md). Legacy candidate, не первичное ТЗ.
**Критерий:** Durable schedule, incremental/full checkpoints, refresh, stale recovery. Проверить fixtures и весь соответствующий контракт, включая отрицательные сценарии; текущие constants не owner thresholds.
**SC / milestone:** SC-004; P-01 PROPOSED.
**Ориентир реализации / tests:** scraping/ScrapingSchedule, ScheduledWorkQueueService, StaleJobRecoveryService; DiscoveryScanPlanner; V16/V17/V19
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** ScrapingScheduleTest, DiscoveryScanPlannerTest, DiscoveryQueueRepositoryIntegrationTest; process restart/один scheduler не доказаны текущим run

### REQ-010 — Map, локальные OSM POI, versioned comparables

**Статус:** Неподтверждено
**Provenance:** DERIVED; [assessment §4](brownfield-assessment.md), S05 DERIVED scope; [source register S01–S12](brownfield-assessment.md). Legacy candidate, не первичное ТЗ.
**Критерий:** Map, локальные OSM POI, versioned comparables. Проверить fixtures и весь соответствующий контракт, включая отрицательные сценарии; текущие constants не owner thresholds.
**SC / milestone:** SC-003; P-01 PROPOSED.
**Ориентир реализации / tests:** api/ListingMapQueryService; data/GeoModelFeatureService/Calculator; ml/geo/import_osm_pois.py; V12/V14; MapView.vue
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** ListingMapQueryServiceTest, GeoModelFeature*Test; Python тест §7; runtime PBF без проверенной связи с dataset

### REQ-011 — 3 spaced 404, legacy availability, source price semantics

**Статус:** Неподтверждено
**Provenance:** DERIVED; [assessment §4](brownfield-assessment.md), S06 DERIVED scope; [source register S01–S12](brownfield-assessment.md). Legacy candidate, не первичное ТЗ.
**Критерий:** Различать first404, повторные подтверждения, восстановление, network errors; параметры OP-04 OPEN. Числа 3/24h описывают текущую реализацию, не обязательную целевую политику.
**SC / milestone:** SC-002; P-01 PROPOSED.
**Ориентир реализации / tests:** ListingAvailabilityService; ListingPersistenceService; V18
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** ListingPersistenceIntegrationTest и DiscoveryQueueRepositoryIntegrationTest содержат связанные сценарии; актуальное прохождение OPEN

### REQ-012 — Frozen SALE dataset examples, asking-price target, grouping/version metadata

**Статус:** Неподтверждено
**Provenance:** DERIVED; [assessment §4](brownfield-assessment.md), S06 DERIVED scope; [source register S01–S12](brownfield-assessment.md). Legacy candidate, не первичное ТЗ.
**Критерий:** Проверить frozen SALE rows, asking-price target, group keys и version metadata на fixtures; active-only текущий contract не принимается за target historical/rental coverage или historical replay.
**SC / milestone:** SC-003; P-01 PROPOSED.
**Ориентир реализации / tests:** DatasetProfileService; V18 dataset_profile_listing; DataIntelligenceController
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** DataIntelligenceServiceIntegrationTest; строгий historical replay/temporal benchmark не выполнен

### NFR-001 — Shared limiter, bounded retry, Retry-After, stop anti-bot

**Статус:** Неподтверждено
**Provenance:** DERIVED; [assessment §4](brownfield-assessment.md), S01–S03 CONFIRMED, численный budget OPEN D01; [source register S01–S12](brownfield-assessment.md). Legacy candidate, не первичное ТЗ.
**Критерий:** Общий ceiling 200 запросов/мин по U18; bounded retry, Retry-After и stop на anti-bot. Проверить совокупный budget всех клиентов/retries; старые 40/100 не текущий лимит.
**SC / milestone:** SC-004; P-01 PROPOSED.
**Ориентир реализации / tests:** http/GlobalRequestLimiter, CatalogHttpClient, CatalogHttpClientConfiguration
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** ScrapingHttpRateConfigTest; полное fault/rate regression evidence отсутствует

### NFR-002 — Неперсональные sanitized данные

**Статус:** Неподтверждено
**Provenance:** DERIVED; [assessment §4](brownfield-assessment.md), без фото/контактов/обхода; S01/S02 CONFIRMED; [source register S01–S12](brownfield-assessment.md). Legacy candidate, не первичное ТЗ.
**Критерий:** Неперсональные sanitized данные. Проверить fixtures и весь соответствующий контракт, включая отрицательные сценарии; текущие constants не owner thresholds.
**SC / milestone:** SC-002 / SC-003; P-01 PROPOSED.
**Ориентир реализации / tests:** detail/DescriptionSanitizer, ListingPersistenceService snapshot whitelist
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** Fixture parser/normalizer тесты есть; отдельный негативный privacy regression pack не доказан

### NFR-003 — Analytical cleaning не удаляет source listings, dedup только candidates

**Статус:** Неподтверждено
**Provenance:** DERIVED; [assessment §4](brownfield-assessment.md), S01/S02 CONFIRMED; [source register S01–S12](brownfield-assessment.md). Legacy candidate, не первичное ТЗ.
**Критерий:** Analytical cleaning не удаляет source listings, dedup только candidates. Проверить fixtures и весь соответствующий контракт, включая отрицательные сценарии; текущие constants не owner thresholds.
**SC / milestone:** SC-003; P-01 PROPOSED.
**Ориентир реализации / tests:** data/DuplicateDetectionService, DatasetProfileService; V11
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** Integration tests есть; отделять замену subtype/атрибутов от удаления источника

### NFR-004 — Sort defaults/direction, server allowlist, NULL last, keyboard

**Статус:** Неподтверждено
**Provenance:** DERIVED; [assessment §4](brownfield-assessment.md), S11 CONFIRMED; [source register S01–S12](brownfield-assessment.md). Legacy candidate, не первичное ТЗ.
**Критерий:** Каждая data table: явный естественный default и направление, сортировка содержательных столбцов, server allowlist для server pagination, NULL last в обоих направлениях, keyboard/aria.
**SC / milestone:** SC-005; P-01 PROPOSED.
**Ориентир реализации / tests:** api/PropertyListingQueryService:270+, ListingMapQueryService:210+, discovery/DiscoveryObservationService; SortableHeader.vue; sortableTable.ts
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** Статически defaults firstSeenAtAsc / activeDesc / pageAsc; native button + aria-sort; исчерпывающий table audit/UI smoke отсутствует

### OWN-001 — Публичная первая версия с реальным ML-прогнозом цены предложения

**Статус:** Неподтверждено
**Provenance:** ORIGINAL; [owner source](owner-requirements.ru.md), U01–U05, U13, F01; [owner matrix](owner-requirements-matrix.md), OWN-001 / E01…E11.
**Критерий:** Введённый поддерживаемый объект проходит UI→модель→результат; model/version/dataset воспроизводимы
**SC / milestone:** SC-006; P-03 PROPOSED.
**Ориентир реализации / tests:** E01/E02 — исследовательский контур; serving/training в прежней оценке не подтверждены
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** E01/E02 — исследовательский контур; serving/training в прежней оценке не подтверждены

### OWN-002 — Вся Молдова, квартиры/дома, продажа/daily/monthly

**Статус:** Неподтверждено
**Provenance:** ORIGINAL; [owner source](owner-requirements.ru.md), U06; [owner matrix](owner-requirements-matrix.md), OWN-002 / E01…E11.
**Критерий:** Все заявленные сегменты доступны и раздельно проверены; цены продажи/суток/месяца не смешаны
**SC / milestone:** SC-006; P-01 PROPOSED.
**Ориентир реализации / tests:** E03 содержит больше rental enums; инвентарь coverage/model quality OPEN
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** E03 содержит больше rental enums; инвентарь coverage/model quality OPEN

### OWN-003 — Ввод характеристик и адреса либо точки на карте

**Статус:** Неподтверждено
**Provenance:** ORIGINAL; [owner source](owner-requirements.ru.md), U03, F07; [owner matrix](owner-requirements-matrix.md), OWN-003 / E01…E11.
**Критерий:** Каждый способ задаёт расположение объекта для одного расчёта; переключение не теряет данные
**SC / milestone:** SC-006; P-03 PROPOSED.
**Ориентир реализации / tests:** E04 — существующая карта listings, это не доказательство формы оценки/геокодинга
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** E04 — существующая карта listings, это не доказательство формы оценки/геокодинга

### OWN-004 — Короткая форма + раскрываемые уточнения

**Статус:** Неподтверждено
**Provenance:** ORIGINAL; [owner source](owner-requirements.ru.md), U07, F07/F08; [owner matrix](owner-requirements-matrix.md), OWN-004 / E01…E11.
**Критерий:** Базовый расчёт доступен без раскрытия допполей; правила final inputs проверены на данных
**SC / milestone:** SC-006; P-03 PROPOSED.
**Ориентир реализации / tests:** Состав и missing-values policy OP-05; UX/модель не проверены
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** Состав и missing-values policy OP-05; UX/модель не проверены

### OWN-005 — География и соседние предложения участвуют в оценке

**Статус:** Неподтверждено
**Provenance:** ORIGINAL; [owner source](owner-requirements.ru.md), U01/U05/U12; [owner matrix](owner-requirements-matrix.md), OWN-005 / E01…E11.
**Критерий:** Зафиксирован эксперимент с/без геопризнаков на независимых сегментах и проверкой leakage
**SC / milestone:** SC-007; P-02 PROPOSED.
**Ориентир реализации / tests:** E05; наличие geo features не доказывает полезность модели, требуемая величина эффекта OPEN
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** E05; наличие geo features не доказывает полезность модели, требуемая величина эффекта OPEN

### OWN-006 — Проверка объекта по ссылке 999.md

**Статус:** Неподтверждено
**Provenance:** ORIGINAL; [owner source](owner-requirements.ru.md), U13; [owner matrix](owner-requirements-matrix.md), OWN-006 / E01…E11.
**Критерий:** URL поддерживаемого объявления даёт характеристики, прогноз, сравнение исходной цены и аналоги
**SC / milestone:** SC-006; P-03 PROPOSED.
**Ориентир реализации / tests:** E03 умеет ingestion detail; пользовательский URL→estimate flow не доказан
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** E03 умеет ingestion detail; пользовательский URL→estimate flow не доказан

### OWN-007 — Прогноз и диапазон ±5%

**Статус:** Неподтверждено
**Provenance:** ORIGINAL; [owner source](owner-requirements.ru.md), F05; [owner matrix](owner-requirements-matrix.md), OWN-007 / E01…E11.
**Критерий:** Нижняя граница 0.95P, верхняя 1.05P для прогноза P, включая согласованные rounding rules
**SC / milestone:** SC-006; P-03 PROPOSED.
**Ориентир реализации / tests:** Пользовательский prediction contract/rounding не проверены; это не ML error gate
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** Пользовательский prediction contract/rounding не проверены; это не ML error gate

### OWN-008 — Оценка/диапазон в EUR и MDL

**Статус:** Неподтверждено
**Provenance:** ORIGINAL; [owner source](owner-requirements.ru.md), F06; [owner matrix](owner-requirements-matrix.md), OWN-008 / E01…E11.
**Критерий:** Оба отображения согласованно пересчитаны; conversion date/source определены
**SC / milestone:** SC-006; P-03 PROPOSED.
**Ориентир реализации / tests:** E03 содержит BNM conversion ingestion; прогноз и дата пересчёта OPEN OP-09
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** E03 содержит BNM conversion ingestion; прогноз и дата пересчёта OPEN OP-09

### OWN-009 — Классификация цены объявления относительно прогноза

**Статус:** Неподтверждено
**Provenance:** ORIGINAL; [owner source](owner-requirements.ru.md), F14; [owner matrix](owner-requirements-matrix.md), OWN-009 / E01…E11.
**Критерий:** <0.95P: ниже; [0.95P,1.05P]: в пределах; >1.05P: выше; граничные тесты
**SC / milestone:** SC-006; P-03 PROPOSED.
**Ориентир реализации / tests:** Не называть гарантированной ценой сделки/доказанным arbitrage; E01 не подтверждает UI flow
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** Не называть гарантированной ценой сделки/доказанным arbitrage; E01 не подтверждает UI flow

### OWN-010 — Уверенность и подсказка ⓘ

**Статус:** Неподтверждено
**Provenance:** ORIGINAL; [owner source](owner-requirements.ru.md), F04; [owner matrix](owner-requirements-matrix.md), OWN-010 / E01…E11.
**Критерий:** Показатель и понятная причина доступны пользователю; шкала/формула согласованы
**SC / milestone:** SC-007; P-02 PROPOSED.
**Ориентир реализации / tests:** OP-02; степень уверенности не подменяется фиксированным ±5%
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** OP-02; степень уверенности не подменяется фиксированным ±5%

### OWN-011 — При малом покрытии района прогноз с низкой уверенностью

**Статус:** Неподтверждено
**Provenance:** ORIGINAL; [owner source](owner-requirements.ru.md), F20; [owner matrix](owner-requirements-matrix.md), OWN-011 / E01…E11.
**Критерий:** Sparse-data сценарий возвращает прогноз и низкую уверенность по принятой политике
**SC / milestone:** SC-007; P-02 PROPOSED.
**Ориентир реализации / tests:** Численные sparse/quality thresholds и границы применимости OP-01/02/05
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** Численные sparse/quality thresholds и границы применимости OP-01/02/05

### OWN-012 — Пользовательские аналоги только доступные

**Статус:** Неподтверждено
**Provenance:** ORIGINAL; [owner source](owner-requirements.ru.md), U12, F03; [owner matrix](owner-requirements-matrix.md), OWN-012 / E01…E11.
**Критерий:** Снятые и временно исключённые объекты не возвращаются как аналоги даже при наличии в истории/train
**SC / milestone:** SC-008; P-03 PROPOSED.
**Ориентир реализации / tests:** E04/E05; аналог ≠ строка исторической research-карты; требуется новый контракт
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** E04/E05; аналог ≠ строка исторической research-карты; требуется новый контракт

### OWN-013 — Пользовательская карта и подбор аналогов по географии/характеристикам

**Статус:** Неподтверждено
**Provenance:** ORIGINAL; [owner source](owner-requirements.ru.md), U12; [owner matrix](owner-requirements-matrix.md), OWN-013 / E01…E11.
**Критерий:** Карта показывает выбранные доступные аналоги; фильтры/алгоритм имеют проверяемую спецификацию
**SC / milestone:** SC-008; P-03 PROPOSED.
**Ориентир реализации / tests:** E04; similarity rules OP-07
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** E04; similarity rules OP-07

### OWN-014 — Динамика цен, районы, поиск предложений ниже оценки

**Статус:** Неподтверждено
**Provenance:** ORIGINAL; [owner source](owner-requirements.ru.md), U11; [owner matrix](owner-requirements-matrix.md), OWN-014 / E01…E11.
**Критерий:** Для каждого сценария есть определённые расчёт/период/срез и пользовательское представление
**SC / milestone:** SC-008; P-03 PROPOSED.
**Ориентир реализации / tests:** E01/E06 — EDA foundation, новые сценарии и критерии OP-09
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** E01/E06 — EDA foundation, новые сценарии и критерии OP-09

### OWN-015 — Снятые сохраняются для истории и допускаются в train

**Статус:** Неподтверждено
**Provenance:** ORIGINAL; [owner source](owner-requirements.ru.md), F03/F13; [owner matrix](owner-requirements-matrix.md), OWN-015 / E01…E11.
**Критерий:** История не удаляется по факту снятия; после решения OP-03 отдельно проверить включение исторических training examples снятых в пределах принятого окна. Исключение из пользовательских аналогов OWN-012/016 не является общим запретом на train
**SC / milestone:** SC-009; P-01 PROPOSED.
**Ориентир реализации / tests:** E07: текущий frozen dataset path — только SALE, is_active=TRUE и availability_status='ACTIVE'; suspected/inactive исключены независимо от возраста. Хранение строк в БД не доказывает их включение в dataset. Окно OP-03 OPEN; daily/monthly dataset coverage OWN-002 и gates OWN-018 требуют отдельного подтверждения (AR-002)
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** E07: текущий frozen dataset path — только SALE, is_active=TRUE и availability_status='ACTIVE'; suspected/inactive исключены независимо от возраста. Хранение строк в БД не доказывает их включение в dataset. Окно OP-03 OPEN; daily/monthly dataset coverage OWN-002 и gates OWN-018 требуют отдельного подтверждения (AR-002)

### OWN-016 — Первый 404 исключает из аналогов

**Статус:** Неподтверждено
**Provenance:** ORIGINAL; [owner source](owner-requirements.ru.md), F18; [owner matrix](owner-requirements-matrix.md), OWN-016 / E01…E11.
**Критерий:** Сценарии first404/confirmed404/restored/network-error различимы; network errors не снятие
**SC / milestone:** SC-008; P-01 PROPOSED.
**Ориентир реализации / tests:** E07: код 3 подтверждения/24h — факт implementation, owner number/interval ещё не утверждены
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** E07: код 3 подтверждения/24h — факт implementation, owner number/interval ещё не утверждены

### OWN-017 — Admin сравнение/ручная разметка дублей

**Статус:** Неподтверждено
**Provenance:** ORIGINAL; [owner source](owner-requirements.ru.md), U10/F16; [owner matrix](owner-requirements-matrix.md), OWN-017 / E01…E11.
**Критерий:** Две карточки, характеристики/адрес/история, выбор one/different/unsure, сохранение решения
**SC / milestone:** SC-008; P-01 PROPOSED.
**Ориентир реализации / tests:** E08 содержит candidates/link tables; ручной workflow и влияние на train/split требуют проверки
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** E08 содержит candidates/link tables; ручной workflow и влияние на train/split требуют проверки

### OWN-018 — Обучение с новыми данными, обязательные тесты перед заменой

**Статус:** Неподтверждено
**Provenance:** ORIGINAL; [owner source](owner-requirements.ru.md), U04/F09; [owner matrix](owner-requirements-matrix.md), OWN-018 / E01…E11.
**Критерий:** Непрошедшая gate версия не заменяет рабочую; отчёт для каждой кандидатной версии
**SC / milestone:** SC-009; P-02 PROPOSED.
**Ориентир реализации / tests:** E02/E09: roadmap не является работающим training pipeline; gates OP-01/08
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** E02/E09: roadmap не является работающим training pipeline; gates OP-01/08

### OWN-019 — Публикует администратор после тестов

**Статус:** Неподтверждено
**Provenance:** ORIGINAL; [owner source](owner-requirements.ru.md), F10; [owner matrix](owner-requirements-matrix.md), OWN-019 / E01…E11.
**Критерий:** Успешные тесты переводят в ожидание; публикация только отдельным admin действием
**SC / milestone:** SC-009; P-04 PROPOSED.
**Ориентир реализации / tests:** Auth/model registry/publish audit не подтверждены
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** Auth/model registry/publish audit не подтверждены

### OWN-020 — Триггеры: ухудшение→накопление→расписание

**Статус:** Неподтверждено
**Provenance:** ORIGINAL; [owner source](owner-requirements.ru.md), F11; [owner matrix](owner-requirements-matrix.md), OWN-020 / E01…E11.
**Критерий:** При нескольких причинах фиксируется приоритетная; lower triggers работают без higher, не all-of
**SC / milestone:** SC-009; P-04 PROPOSED.
**Ориентир реализации / tests:** E09; существующее scraping schedule не retraining schedule; OP-06
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** E09; существующее scraping schedule не retraining schedule; OP-06

### OWN-021 — Анонимный расчёт/карта/аналоги, отдельный admin вход

**Статус:** Неподтверждено
**Provenance:** ORIGINAL; [owner source](owner-requirements.ru.md), U17/F12; [owner matrix](owner-requirements-matrix.md), OWN-021 / E01…E11.
**Критерий:** Посетителю не нужен аккаунт; неавторизованный пользователь не выполняет admin действия
**SC / milestone:** SC-010; P-04 PROPOSED.
**Ориентир реализации / tests:** E01 router содержит collection/quality views; UI route сам по себе не access control
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** E01 router содержит collection/quality views; UI route сам по себе не access control

### OWN-022 — RU/RO/EN всей первой версии

**Статус:** Неподтверждено
**Provenance:** ORIGINAL; [owner source](owner-requirements.ru.md), F15; [owner matrix](owner-requirements-matrix.md), OWN-022 / E01…E11.
**Критерий:** Формы, результаты, подсказки, статусы/ошибки локализованы, переключение работает
**SC / milestone:** SC-010; P-03 PROPOSED.
**Ориентир реализации / tests:** E01 router сейчас RU titles; полнота i18n независимым review не проверена
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** E01 router сейчас RU titles; полнота i18n независимым review не проверена

### OWN-023 — Сохранять историю, версии и расчёты без текущего срока удаления

**Статус:** Неподтверждено
**Provenance:** ORIGINAL; [owner source](owner-requirements.ru.md), U14/F13; [owner matrix](owner-requirements-matrix.md), OWN-023 / E01…E11.
**Критерий:** Доступны datasets/model versions/test results/calculations/history; месячный expiry не применяется как owner policy; исключение discovery observations из сохраняемой истории нельзя принимать молча
**SC / milestone:** SC-009; P-01 PROPOSED.
**Ориентир реализации / tests:** E10/E09/E11: cutoff скрывает старые discovery observations в API, отдельный scheduled cleanup удаляет их; default 30 дней — факт кода/конфига, не решение владельца. scraping.schedule.enabled=false не отключает cleanup. Расхождение с F13 установлено; соответствие/исключение не утверждены, storage cost OP-08 OPEN (AR-001)
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** E10/E09/E11: cutoff скрывает старые discovery observations в API, отдельный scheduled cleanup удаляет их; default 30 дней — факт кода/конфига, не решение владельца. scraping.schedule.enabled=false не отключает cleanup. Расхождение с F13 установлено; соответствие/исключение не утверждены, storage cost OP-08 OPEN (AR-001)

### OWN-024 — Логирование процесса

**Статус:** Неподтверждено
**Provenance:** ORIGINAL; [owner source](owner-requirements.ru.md), F13; [owner matrix](owner-requirements-matrix.md), OWN-024 / E01…E11.
**Критерий:** Есть договорённый audit событий сбора/ошибок/train/test/admin publish; traceable run IDs
**SC / milestone:** SC-009; P-04 PROPOSED.
**Ориентир реализации / tests:** E10 — jobs/events foundation; полный состав/операционные ограничения OP-08
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** E10 — jobs/events foundation; полный состав/операционные ограничения OP-08

### OWN-025 — HTTP ceiling 200 запросов/мин

**Статус:** Неподтверждено
**Provenance:** ORIGINAL; [owner source](owner-requirements.ru.md), U18; [owner matrix](owner-requirements-matrix.md), OWN-025 / E01…E11.
**Критерий:** Shared limiter не превышает установленный budget, retries/BNM/discovery/detail учитываются
**SC / milestone:** SC-004; P-01 PROPOSED.
**Ориентир реализации / tests:** E11; default config не заменяет executed limiter tests
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** E11; default config не заменяет executed limiter tests

### OWN-026 — Не требовать конкретного времени ответа сейчас

**Статус:** Неподтверждено
**Provenance:** ORIGINAL; [owner source](owner-requirements.ru.md), F19; [owner matrix](owner-requirements-matrix.md), OWN-026 / E01…E11.
**Критерий:** Не выдавать произвольный SLA за согласованную приёмку; retries/timeouts специфицировать технически
**SC / milestone:** SC-010; P-04 PROPOSED.
**Ориентир реализации / tests:** Жёсткий порог времени OPEN; это не разрешение бесконечных запросов
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** Жёсткий порог времени OPEN; это не разрешение бесконечных запросов

### TECH-01 — Temporal/group/spatial evaluation, независимый holdout, проверка source/target leakage

**Статус:** Неподтверждено
**Provenance:** DERIVED; [owner matrix](owner-requirements-matrix.md), TECH-01, основание OWN-005/018, ML_ROADMAP.
**Критерий:** Temporal/group/spatial evaluation, независимый holdout, проверка source/target leakage. Принятая validation strategy и воспроизводимый run
**SC / milestone:** SC-007; P-02 PROPOSED.
**Ориентир реализации / tests:** Предлагаемая техническая конкретизация; стек и реализация не утверждены.
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** Принятая validation strategy и воспроизводимый run

### TECH-02 — Общие/сегментные metrics + baseline/champion comparison + API tests

**Статус:** Неподтверждено
**Provenance:** DERIVED; [owner matrix](owner-requirements-matrix.md), TECH-02, основание F09 и обсуждение ML practices.
**Критерий:** Общие/сегментные metrics + baseline/champion comparison + API tests. Метрики, численные thresholds, неприкосновенность final holdout при repeated promotion
**SC / milestone:** SC-007; P-02 PROPOSED.
**Ориентир реализации / tests:** Предлагаемая техническая конкретизация; стек и реализация не утверждены.
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** Метрики, численные thresholds, неприкосновенность final holdout при repeated promotion

### TECH-03 — Versioned artifacts, мониторинг и rollback опубликованной модели

**Статус:** Неподтверждено
**Provenance:** DERIVED; [owner matrix](owner-requirements-matrix.md), TECH-03, основание OWN-018/019/023/024.
**Критерий:** Versioned artifacts, мониторинг и rollback опубликованной модели. Дизайн, проверяемая процедура отката, аудит
**SC / milestone:** SC-009; P-04 PROPOSED.
**Ориентир реализации / tests:** Предлагаемая техническая конкретизация; стек и реализация не утверждены.
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** Дизайн, проверяемая процедура отката, аудит

### TECH-04 — Автогеопризнаки и заполнение доступных полей по URL с исправлением

**Статус:** Неподтверждено
**Provenance:** DERIVED; [owner matrix](owner-requirements-matrix.md), TECH-04, основание F07/F08/U13.
**Критерий:** Автогеопризнаки и заполнение доступных полей по URL с исправлением. Геокодер, разрешённые источники, input/source consistency и UI acceptance
**SC / milestone:** SC-006; P-03 PROPOSED.
**Ориентир реализации / tests:** Предлагаемая техническая конкретизация; стек и реализация не утверждены.
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** Геокодер, разрешённые источники, input/source consistency и UI acceptance

### TECH-05 — Проверяемая методика уверенности отдельно от fixed ±5%

**Статус:** Неподтверждено
**Provenance:** DERIVED; [owner matrix](owner-requirements-matrix.md), TECH-05, основание OWN-010/011.
**Критерий:** Проверяемая методика уверенности отдельно от fixed ±5%. Шкала, эмпирическая проверка качества/тексты для низкого покрытия
**SC / milestone:** SC-007; P-02 PROPOSED.
**Ориентир реализации / tests:** Предлагаемая техническая конкретизация; стек и реализация не утверждены.
**Доказательство:**
- Актуального executed product evidence для всего требования с независимым acceptance gate нет. [Assessment APPROVE](governance-reviews/assessment-review.md) проверил оценку и план, не выполнение.
**Осталось:** Шкала, эмпирическая проверка качества/тексты для низкого покрытия

## Риски / блокеры

OWN-023/F13: самостоятельный retention cleanup observations + API cutoff default 30 дней, соответствие не утверждено (AR-001). OWN-002/015/018: captureExamples active-only SALE, нет доказательства historical/rental train/replay/leakage safety (AR-002). OWN-012/016: research map is_active не public analog availability contract. OP-01…10 и product milestone остаются OPEN.

Smoke NOT CONFIGURED, placeholder exit 2; backend/DB не запускались. [Writer checks](evidence/migration-2026-10-30/writer-checks.json) проверяют governance и узкий offline classifier, не заменяют product run. Детальные будущие проверки: [testing](testing.md), [plan](../implementation-plan.md). Independent evidence/migration verdicts ещё отсутствуют.

## Сводка статуса

- Всего: 47
- Выполнено: 0
- Частично: 0
- Не выполнено: 0
- Неприменимо: 0
- Неподтверждено: 47
- Процент готовности продукта: не вычисляется (inventory содержит legacy candidates и TECH proposals)
