# Specification — current vs target

Актуальное P-01 расширение: [experimental historical/rental datasets verified](docs/governance-reviews/p01-datasets-result-review.md). Separate V21 immutable datasets с explicit as-of/bounds и canonical export/hash; legacy activeSALE profiles не изменены. AR-002 закрыт только по experimental selection/replay scope, final train/window/production coverage/MLquality ещё OPEN. V21 не применялась к workingDB; deployment/training не выполнялись.

Актуальный P-01 пакет: [queue/scheduler/checkpoints независимо проверен](docs/governance-reviews/p01-queue-scheduler-result-review.md). Production refresh confirmed-inactive, lease/job generation ownership, cancellation/terminal и segment checkpoint fencing исправлены и проверены в [run](docs/evidence/smoke-20261030T175435Z-072130e9/result.json). GR-001 CLOSED в bounded scope; real-clock recurring cron/per-page resume не заявлены, рабочая БД/deployment не обновлялись. Старые gaps ниже сохраняют baseline; полная acceptance не закрыта.

Актуальное P-01 изменение: [availability/transitions + HTTP restoration verified](docs/governance-reviews/p01-availability-result-review.md). Active list/facet/map учитывают availability_status ACTIVE, HTTP restoration/reset и sale/monthly/daily transitions проверены изолированно. Автоматическая requeue confirmed-inactive/scheduler остаётся GR-001. Working deployment не обновлялся; baseline-описания ниже исторические.

Актуальный P-01 пакет: [version-history/reuse независимо проверен](docs/governance-reviews/p01-version-history-result-review.md), [изолированный run](docs/evidence/smoke-20261030T145357Z-5c9ffdb5/result.json): immutable версии/lineage, ручные решения и ограничения pending, точные FX rates/dates. V20 применена только на disposable DB; working deployment не обновлялся. Исторические описания gaps ниже сохраняют baseline, полная product acceptance не закрыта.

Актуальное изменение P-01: [retain-all discovery observations реализован и независимо проверен](docs/governance-reviews/p01-retention-result-review.md). Возрастные фильтры API и scheduled deletion убраны, legacy age settings игнорируются; старые описания cutoff/cleanup ниже относятся к baseline до исправления. Подтверждён только bounded package, working deployment не обновлялся.

Дата 2026-10-30, [input snapshot](docs/migration-baseline.md). Статическое описание, runtime не запускался. Требования: [inventory](requirements.md). OPEN — решение отсутствует; current code не считается target approval.

## Current: research foundation

[backend/pom.xml](backend/pom.xml): Java 25, Spring Boot 4.1.0, JPA/JDBC/Flyway; [frontend/package.json](frontend/package.json): Vue/TypeScript/Vite/Chart.js/Leaflet; [Compose](docker-compose.yml): PostgreSQL 17, backend, frontend; [geo Compose](docker-compose.geo.yml) opt-in. Найдены V1–V19; V12–V19 untracked на входе. Применённая DB schema **не проверена**.

Current flow: public GraphQL discovery → natural key (source, source_listing_id) queue → отдельный detail HTTP/parser/classifier/normalizer/validator → transactional property_listing + sale/rental projection + price/history/snapshots/lifecycle → derived features/duplicate candidates/EDA/dataset → REST/research Vue. Источники: [architecture](docs/architecture.md), [DetailProcessingService](backend/src/main/java/com/project/scrapping999/detail/DetailProcessingService.java), [ListingPersistenceService](backend/src/main/java/com/project/scrapping999/detail/ListingPersistenceService.java), [controllers](backend/src/main/java/com/project/scrapping999/api).

[ScrapingJobService](backend/src/main/java/com/project/scrapping999/scraping/ScrapingJobService.java), ScheduledWorkQueueService, StaleJobRecoveryService и V16/V17/V19 описывают persistent requests, job ownership/recovery и checkpoints. Допуск единственного scheduler instance — операционная граница, не доказанная distributed coordination. Конфиг schedule default false, refresh batch 800; constructor fallback ScrapingSchedule 2000. Значения не подменяют owner acceptance.

[ListingAvailabilityService](backend/src/main/java/com/project/scrapping999/detail/ListingAvailabilityService.java) использует 3 подтверждения с интервалом 24h. F18 требует first404 temporary exclusion, повторные подтверждения и различение network errors; число/интервал OP-04. Research [map query](backend/src/main/java/com/project/scrapping999/api/ListingMapQueryService.java) допускает historical rows, activeOnly проверяет is_active; это не контракт public comparables и не исключение всех suspected.

[DatasetProfileService](backend/src/main/java/com/project/scrapping999/data/DatasetProfileService.java): SOURCE_WHERE — is_active=TRUE / SALE; CLEAN_WHERE и TRAINING_WHERE требуют availability_status=ACTIVE, positive price/area checks. generate() → captureExamples() → INSERT с TRAINING_WHERE создаёт frozen rows и metadata/group keys. Новые examples исключают suspected/inactive независимо от возраста; rental datasets этим path не поддержаны. Ранее замороженная строка не обязательно удаляется при поздней недоступности listing. historicalReplayAvailable=false. Хранение history/frozen rows не доказывает historical replay, leakage safety или применение train window (AR-002).

[Router](frontend/src/router.ts) содержит dashboard/listings/detail/map/eda/collection/quality. В reviewed snapshot не обнаружены работающий estimate/training/serving/model publication flow и доказанная защита admin. [ml/geo](ml/geo) содержит importer/test fixture; roadmap не training implementation. Полнота i18n и runtime table compliance не проверены.

## Target / Current→Target crosswalk

| Target / IDs | Current gap | Обязательный observable gate |
|---|---|---|
| Public ML estimate, input/URL, all Moldova/segments: OWN-001…009, TECH-04 | Research UI/ingestion ≠ estimate flow; frozen SALE ≠ coverage | Сегментные manual/location/URL UI→API→versioned model fixtures; 0.95P/1.05P и inclusion границ; conversion date/source OP-09 |
| Geography/confidence/sparse: OWN-005/010/011, TECH-01/02/05 | Geo features не доказали uplift; confidence не определён | Независимые holdout/temporal/group/spatial/leakage проверки; согласованные calibration/metrics, sparse/invalid-input cases; OP-01/02/05/07 |
| Comparables/map/analytics/dedup: OWN-012/013/014/016/017 | Research history map/candidates ≠ public analogs/manual admin | First404/retired не доступны как аналоги; restoration/network cases; two-card one/different/unsure; analytics methodology OP-04/07/09 |
| Historical and rental train: OWN-002/015/018, REQ-012 | active-only SALE frozen generator, historicalReplayAvailable=false | Отдельно sale/daily/monthly fixtures, frozen rows/metadata/version hashes; после OP-03 historical window inside/boundary/outside и начало отсчёта; suspected train требует отдельного контракта |
| Retraining/promotion/history: OWN-018/019/020/023/024, TECH-03 | Scraping schedule не retraining; publication/auth не доказаны | Приоритет quality→new data→schedule; failed gate не меняет champion; admin publish после tests; versioned artifacts/audit/rollback, OP-06/08 |
| Access/i18n/operations: OWN-021/022/026 | Research operations views не безопасный public service | Anonymous estimate/map/analogs; запрет admin без auth; RU/RO/EN forms/results/errors; operational infrastructure OP-10, без выдуманного SLA |
| Collection/privacy/sorting: REQ-001…011, NFR-001…004, OWN-025 | Код/tests есть, текущий полный run отсутствует | Idempotency, transitions, source-vs-FX, cancel/recovery, limiter budget, non-personal payload, полный table inventory/server allowlist/NULL/keyboard |

## Side effects / isolation boundary

Старт backend может запустить Flyway и фоновые writes. Startup/schedule off недостаточно: [application entry](backend/src/main/java/com/project/scrapping999/Scrapping999Application.java) включает scheduling глобально; [DiscoveryObservationService](backend/src/main/java/com/project/scrapping999/discovery/DiscoveryObservationService.java) — самостоятельный @Service с @Scheduled purgeExpiredObservations(). scraping.schedule.enabled относится к ScrapingSchedule, не к cleanup.

Default [observation-retention-days=30](backend/src/main/resources/application.yml) используется retentionCutoff(): page() ограничивает API count/items; purge удаляет observations батчами. Это **установленное расхождение OWN-023/F13**; исключение discovery observations из сохраняемой истории не согласовано. Не утверждается фактическое удаление в действующей БД; default не распространяется на всю listing history. Исправление поведения вне миграции (AR-001).

Discovery/detail/BNM, dataset generation, backfill/rebuild endpoints, stale recovery и import пишут в БД; OSM importer использует TRUNCATE внутри transaction. Leaflet может обращаться к внешним map providers. Всё это исключено из writer checks.

Будущий smoke: только disposable DB/volume без .env и production credentials, loopback fixture HTTP, запрет внешнего egress и startup/scraping schedule off. **До backend старта** доказать отдельное предотвращение непреднамеренного cleanup; намеренная cleanup-проверка только disposable observations с контролем DELETE и API cutoff **до** удаления. Этот harness не реализован; setting retention=large либо schedule=false не доказательство изоляции. [Smoke](docs/testing.md) blocked, placeholder exit 2.

Текущее уточнение 2026-10-30: абзац о неготовом harness выше — историческое состояние Session C; [actual bounded smoke](docs/evidence/smoke-20261030T102452Z-49e20c3e/result.json) и [independent verification](docs/governance-reviews/fixture-runtime-evidence-review.md) подтверждают только narrow ingestion/API/cleanup. По [новому owner decision](docs/decisions/2026-10-30-governance-boundary.md) migration boundary — MGOV-only; OP-10 остаётся product scope после accepted baseline. Остальной обязательный regression перенесён в первую стабилизацию и блокирует product release; implementation/requirements/acceptance claims этим не повышены.

## Divergences D01–D06

| ID | Исторический конфликт | Текущее решение / остаток |
|---|---|---|
| D01 | 40/100/200 requests/min | U18 ceiling 200/min ORIGINAL; docs old values historical, shared limiter runtime evidence нужен |
| D02 | Immediate 404 vs 3 spaced 404 | F18 policy принята; numeric OP-04; старый README не target |
| D03 | daily/monthly vs более широкие enums | U06 задаёт MVP daily/monthly/sale; UNKNOWN и extra rental policy требуют технического контракта |
| D04 | Frozen / historical dataset | captureExamples active-only SALE; replay=false; historical/rental/leakage gates OPEN |
| D05 | Moldova vs Chişinău business | U06 вся Молдова; business monetization не утверждена |
| D06 | Grid vs OSM/Leaflet | WT foundation расширен; не автоматическое доказательство полезности модели |

## OPEN register / dependency

OP-04/07, уточнение владельца: [старое объявление может быть полностью переиспользовано](docs/decisions/2026-10-30-reused-listing-history.md). Прежние данные сохраняются для модели, текущие обновляются; восстановление URL не доказывает прежний объект. Подозрения при изменении адреса/площади/типа передаются администратору на ручную проверку; одно изменение цены не означает замену. До ручного решения спорная новая версия сохраняется в БД, но исключена из пользовательских аналогов и новых обучающих выборок. Решения администратора согласованы: тот же объект — продолжить историю, другой — отделить новую с сохранением старой, недостаточно данных — оставить спорную версию на проверке вне аналогов/train. После первых двух решений снимается ручная блокировка, остальные критерии доступности/качества/возраста продолжают действовать по [разрешению выполнения P-01](docs/decisions/2026-10-30-p01-execution.md). Пороги выявления и детали availability/reset уточняются в ходе исполнения.

OP-04, новое решение для P-01: [три подтверждения 404, минимум 24 часа между засчитанными проверками](docs/decisions/2026-10-30-404-confirmation-policy.md). Число/интервал теперь согласованы, минимум 48 часов от первого до третьего; восстановление/сброс и свежесть аналогов ещё OPEN. Более ранние отметки ниже об OPEN числах сохраняют историю решения.

OP-04: [first404/confirmed/restored policy подтверждена владельцем](docs/decisions/2026-10-30-availability-restoration.md): временное исключение из аналогов после первой 404, снятие после повторных проверок, возврат при восстановлении. Число/интервалы и технические детали остаются OPEN; текущие constants не приняты автоматически.

OP-03: [способ выбора согласован владельцем](docs/decisions/2026-10-30-training-window-evaluation.md) — сравнить возрастные окна по качеству модели и выявить закономерности. Значение/начало отсчёта OPEN; в P-01 подготовка и параметризуемые fixtures, в P-02 эксперимент. До отдельного решения об очистке все данные сохраняются.

Решение retention 2026-10-30: [хранить все данные, включая техническую историю, до отдельного решения об очистке](docs/decisions/2026-10-30-retention-all-data.md). Policy F13/OWN-023 согласована, AR-001 остаётся gap реализации; OP-08 открыт в остальных частях, OP-03 не решён этим подтверждением.

Актуализация 2026-10-30: [владелец утвердил первый этап P-01 и его состав](docs/decisions/2026-10-30-p01-scope.md). OP-10 решён в этой части; инфраструктура публичного доступа/admin security остаются OPEN. Ниже сохранён исходный состав вопросов; прочие параметры не утверждены этим решением.

Содержание OP сохранено из owner source дословно; решения не выбраны. Старые O01…O08 из historical assessment не требуют повторно подтверждать уже отвеченные U/F.

| ID | Открытый вопрос |
|---|---|
| OP-01 | Метрики, выбор временных/географических/объектных разбиений, baseline, пороги общего и сегментного качества |
| OP-02 | Определение уверенности, шкала, калибровка и текст причин; связь с coverage/ошибкой, отдельно от ±5% |
| OP-03 | Окно включения снятых объявлений в train; начало отсчёта; проверка кандидата 3 месяца |
| OP-04 | Число/интервал подтверждений 404, восстановление доступности и критерий свежести активного аналога |
| OP-05 | Окончательный набор полей, missing-values policy, допуск объектов с некорректными/недостаточными входами |
| OP-06 | Пороги ухудшения качества и достаточного прироста, расписание/cooldown; как получать независимую оценку качества со временем |
| OP-07 | Геокодирование/точность адреса и карты, алгоритм аналогов, группы дублей/неуверенные решения и их влияние на split |
| OP-08 | Детальный test gate модели/API, воспроизводимость, мониторинг/откат, хранение/затраты и состав логов |
| OP-09 | Методика анализа районов/динамики/недооценённых объектов; currency conversion date/source, детализация локализации |
| OP-10 | Формальный текущий milestone, порядок реализации, инфраструктура публичного доступа и admin security |

| Зависимость | Блокирует |
|---|---|
| OP-01/02/05/07/08 | P-02 dataset/model/confidence validation |
| OP-03 | Historical train admission, origin of age и boundary fixtures P-01/P-02; 3 месяца только кандидат |
| OP-04/07 | Availability/comparables/manual duplicate split policy P-01/P-03 |
| OP-06/08 | Retraining thresholds, cooldown, monitoring/rollback и publication P-04 |
| OP-09 | Currency source/date, analytics и localization details P-03 |
| OP-10 | Формальный product milestone, порядок/infra/security; P-* пока предложения |
| F13 vs discovery retention | P-01 retention contract; отдельное согласованное исключение или разрешённое исправление |
| Cleanup isolation | Любой backend/DB smoke start |

Fixed ±5% не calibrated interval; storage retention не train age; first404 analog exclusion не blanket historical training ban. Никакие новые сроки, provider, framework, model registry или численные ML gates не выбираются этим документом.
