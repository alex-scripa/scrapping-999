# Матрица соответствия целевому продукту — черновик для assessment review

Implementation evidence P-01: [experimental datasets independently verified](governance-reviews/p01-datasets-result-review.md) для OWN-002/015/018/023 и REQ-012. Legacy activeSALE generator неизменён; новый отдельный frozen selection/replay покрывает historical/rental experimental scope. Это implementation/evidence дополнение, не новое owner decision: final admission/window/production coverage/MLquality и acceptance статусы не утверждены.

Актуальное уточнение P-01 / REQ-005 / OWN-015/016/018/023: [переиспользование source URL](decisions/2026-10-30-reused-listing-history.md) требует сохранения прежних данных для модели при обновлении текущего объявления. Определение замены и возврат новой версии OPEN; historical evidence/statuses ниже не повышены.

Дополнение OP-03: [владелец выбрал экспериментальное сравнение возрастных окон по модели](decisions/2026-10-30-training-window-evaluation.md) перед выбором срока. Значение/начало отсчёта OPEN, все данные пока сохраняются. Это уточнение актуальнее прежних записей ниже о полностью несогласованном способе выбора.

Актуальное дополнение 2026-10-30: [прямое решение владельца о хранении всех данных](decisions/2026-10-30-retention-all-data.md) уточняет F13/OWN-023 и включает техническую историю/discovery observations без текущего срока удаления. Retention policy согласована; AR-001 остаётся незакрытым по реализации и evidence. Окно обучения OP-03 отдельно и пока не выбрано. Исторические записи ниже сохраняют provenance.

Дата: 2026-10-29. Branch `master`, HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5` + незакоммиченное дерево. Источник текущего намерения: [ответы владельца](owner-requirements.ru.md), U/F references ниже. Матрица не является принятой `docs/acceptance.md`, новым implementation-plan или разрешением миграции.

## Как читать

- OWN-* — новые идентификаторы текущих owner requirements; не переименовывают исторические candidate REQ-*/NFR-*/SC-* из assessment.
- ORIGINAL = прямое текущее требование владельца, DERIVED = предложенная конкретизация, OPEN = непринятый вариант.
- Для **всех** OWN-* статус фактического выполнения: **Неподтверждено**. В этой сессии не запускались product tests, не проверялся полный код. Existing-code ссылки — ориентиры для независимой проверки, не доказательство PASS.
- Требование может быть продуктово согласовано и технически не завершено/не реализовано. Reviewer должен уточнить фактическое соответствие по исходникам.
- Указанные способы проверки — предлагаемые acceptance checks. Численные gates, test datasets и текущие milestones ещё не утверждены. Процент готовности не вычисляется.

## Требования

| ID | Требование / происхождение | Источник | Предлагаемый критерий приёмки | Ориентир реализации / evidence gap |
|---|---|---|---|---|
| OWN-001 | Публичная первая версия с реальным ML-прогнозом цены предложения; ORIGINAL | U01–U05, U13, F01 | Введённый поддерживаемый объект проходит UI→модель→результат; model/version/dataset воспроизводимы | E01/E02 — исследовательский контур; serving/training в прежней оценке не подтверждены |
| OWN-002 | Вся Молдова, квартиры/дома, продажа/daily/monthly; ORIGINAL | U06 | Все заявленные сегменты доступны и раздельно проверены; цены продажи/суток/месяца не смешаны | E03 содержит больше rental enums; инвентарь coverage/model quality OPEN |
| OWN-003 | Ввод характеристик и адреса либо точки на карте; ORIGINAL | U03, F07 | Каждый способ задаёт расположение объекта для одного расчёта; переключение не теряет данные | E04 — существующая карта listings, это не доказательство формы оценки/геокодинга |
| OWN-004 | Короткая форма + раскрываемые уточнения; ORIGINAL, поля предварительные | U07, F07/F08 | Базовый расчёт доступен без раскрытия допполей; правила final inputs проверены на данных | Состав и missing-values policy OP-05; UX/модель не проверены |
| OWN-005 | География и соседние предложения участвуют в оценке; ORIGINAL | U01/U05/U12 | Зафиксирован эксперимент с/без геопризнаков на независимых сегментах и проверкой leakage | E05; наличие geo features не доказывает полезность модели, требуемая величина эффекта OPEN |
| OWN-006 | Проверка объекта по ссылке 999.md; ORIGINAL | U13 | URL поддерживаемого объявления даёт характеристики, прогноз, сравнение исходной цены и аналоги | E03 умеет ingestion detail; пользовательский URL→estimate flow не доказан |
| OWN-007 | Прогноз и диапазон ±5%; ORIGINAL | F05 | Нижняя граница 0.95P, верхняя 1.05P для прогноза P, включая согласованные rounding rules | Пользовательский prediction contract/rounding не проверены; это не ML error gate |
| OWN-008 | Оценка/диапазон в EUR и MDL; ORIGINAL | F06 | Оба отображения согласованно пересчитаны; conversion date/source определены | E03 содержит BNM conversion ingestion; прогноз и дата пересчёта OPEN OP-09 |
| OWN-009 | Классификация цены объявления относительно прогноза; ORIGINAL | F14 | <0.95P: ниже; [0.95P,1.05P]: в пределах; >1.05P: выше; граничные тесты | Не называть гарантированной ценой сделки/доказанным arbitrage; E01 не подтверждает UI flow |
| OWN-010 | Уверенность и подсказка ⓘ; ORIGINAL | F04 | Показатель и понятная причина доступны пользователю; шкала/формула согласованы | OP-02; степень уверенности не подменяется фиксированным ±5% |
| OWN-011 | При малом покрытии района прогноз с низкой уверенностью; ORIGINAL | F20 | Sparse-data сценарий возвращает прогноз и низкую уверенность по принятой политике | Численные sparse/quality thresholds и границы применимости OP-01/02/05 |
| OWN-012 | Пользовательские аналоги только доступные; ORIGINAL | U12, F03 | Снятые и временно исключённые объекты не возвращаются как аналоги даже при наличии в истории/train | E04/E05; аналог ≠ строка исторической research-карты; требуется новый контракт |
| OWN-013 | Пользовательская карта и подбор аналогов по географии/характеристикам; ORIGINAL | U12 | Карта показывает выбранные доступные аналоги; фильтры/алгоритм имеют проверяемую спецификацию | E04; similarity rules OP-07 |
| OWN-014 | Динамика цен, районы, поиск предложений ниже оценки; ORIGINAL | U11 | Для каждого сценария есть определённые расчёт/период/срез и пользовательское представление | E01/E06 — EDA foundation, новые сценарии и критерии OP-09 |
| OWN-015 | Снятые сохраняются для истории и допускаются в train; ORIGINAL | F03/F13 | История не удаляется по факту снятия; после решения OP-03 отдельно проверить включение исторических training examples снятых в пределах принятого окна. Исключение из пользовательских аналогов OWN-012/016 не является общим запретом на train | E07: текущий frozen dataset path — только SALE, is_active=TRUE и availability_status='ACTIVE'; suspected/inactive исключены независимо от возраста. Хранение строк в БД не доказывает их включение в dataset. Окно OP-03 OPEN; daily/monthly dataset coverage OWN-002 и gates OWN-018 требуют отдельного подтверждения (AR-002) |
| OWN-016 | Первый 404 исключает из аналогов; снятие после подтверждений; ORIGINAL | F18 | Сценарии first404/confirmed404/restored/network-error различимы; network errors не снятие | E07: код 3 подтверждения/24h — факт implementation, owner number/interval ещё не утверждены |
| OWN-017 | Admin сравнение/ручная разметка дублей; ORIGINAL | U10/F16 | Две карточки, характеристики/адрес/история, выбор one/different/unsure, сохранение решения | E08 содержит candidates/link tables; ручной workflow и влияние на train/split требуют проверки |
| OWN-018 | Обучение с новыми данными, обязательные тесты перед заменой; ORIGINAL | U04/F09 | Непрошедшая gate версия не заменяет рабочую; отчёт для каждой кандидатной версии | E02/E09: roadmap не является работающим training pipeline; gates OP-01/08 |
| OWN-019 | Публикует администратор после тестов; ORIGINAL | F10 | Успешные тесты переводят в ожидание; публикация только отдельным admin действием | Auth/model registry/publish audit не подтверждены |
| OWN-020 | Триггеры: ухудшение→накопление→расписание; ORIGINAL | F11 | При нескольких причинах фиксируется приоритетная; lower triggers работают без higher, не all-of | E09; существующее scraping schedule не retraining schedule; OP-06 |
| OWN-021 | Анонимный расчёт/карта/аналоги, отдельный admin вход; ORIGINAL | U17/F12 | Посетителю не нужен аккаунт; неавторизованный пользователь не выполняет admin действия | E01 router содержит collection/quality views; UI route сам по себе не access control |
| OWN-022 | RU/RO/EN всей первой версии; ORIGINAL | F15 | Формы, результаты, подсказки, статусы/ошибки локализованы, переключение работает | E01 router сейчас RU titles; полнота i18n независимым review не проверена |
| OWN-023 | Сохранять историю, версии и расчёты без текущего срока удаления; ORIGINAL | U14/F13 | Доступны datasets/model versions/test results/calculations/history; месячный expiry не применяется как owner policy; исключение discovery observations из сохраняемой истории нельзя принимать молча | E10/E09/E11: cutoff скрывает старые discovery observations в API, отдельный scheduled cleanup удаляет их; default 30 дней — факт кода/конфига, не решение владельца. scraping.schedule.enabled=false не отключает cleanup. Расхождение с F13 установлено; соответствие/исключение не утверждены, storage cost OP-08 OPEN (AR-001) |
| OWN-024 | Логирование процесса; ORIGINAL, состав DERIVED | F13 | Есть договорённый audit событий сбора/ошибок/train/test/admin publish; traceable run IDs | E10 — jobs/events foundation; полный состав/операционные ограничения OP-08 |
| OWN-025 | HTTP ceiling 200 запросов/мин; ORIGINAL | U18 | Shared limiter не превышает установленный budget, retries/BNM/discovery/detail учитываются | E11; default config не заменяет executed limiter tests |
| OWN-026 | Не требовать конкретного времени ответа сейчас; ORIGINAL | F19 | Не выдавать произвольный SLA за согласованную приёмку; retries/timeouts специфицировать технически | Жёсткий порог времени OPEN; это не разрешение бесконечных запросов |

## Предлагаемые технические конкретизации (не owner approval)

| ID | Кандидат DERIVED | Основание | Что ещё нужно |
|---|---|---|---|
| TECH-01 | Temporal/group/spatial evaluation, независимый holdout, проверка source/target leakage | OWN-005/018, ML_ROADMAP | Принятая validation strategy и воспроизводимый run |
| TECH-02 | Общие/сегментные metrics + baseline/champion comparison + API tests | F09 и обсуждение ML practices | Метрики, численные thresholds, неприкосновенность final holdout при repeated promotion |
| TECH-03 | Versioned artifacts, мониторинг и rollback опубликованной модели | OWN-018/019/023/024 | Дизайн, проверяемая процедура отката, аудит |
| TECH-04 | Автогеопризнаки и заполнение доступных полей по URL с исправлением | F07/F08/U13 | Геокодер, разрешённые источники, input/source consistency и UI acceptance |
| TECH-05 | Проверяемая методика уверенности отдельно от fixed ±5% | OWN-010/011 | Шкала, эмпирическая проверка качества/тексты для низкого покрытия |

Эти строки не создают новые согласованные численные обязательства и не выбирают ML framework/model registry/provider. Формальный milestone для них OPEN.

## Отложено / не утверждено

- Браузерный плагин — отложен U04.
- Объяснение индивидуального влияния факторов — отложено F17; confidence tooltip остаётся.
- PDF/export/уведомления/saved collections/пользовательский внешний API не являются обязательным MVP по U16.
- CRM, кабинет риелтора, подписки и монетизация не утверждены текущим интервью.
- Цена закрытой сделки не target F01.
- MAE/MAPE/доля ошибок <=5%, calibrated 95% interval и fixed 3 months не утверждены.
- Список моделей/стек training/hosting budget, цены закрытых сделок, сроки релиза не выбраны.

## Code/evidence index для независимого reviewer

Пути — точки начала проверки, не готовый ответ.

| Ref | Источники |
|---|---|
| E01 | [README](../README.md), [CURRENT_SYSTEM](CURRENT_SYSTEM.md), [router](../frontend/src/router.ts), [исторический assessment](brownfield-assessment.md) |
| E02 | [ml directory](../ml), [ML roadmap](ML_ROADMAP.ru.md), [pom](../backend/pom.xml), [frontend package](../frontend/package.json) |
| E03 | [DetailProcessingService](../backend/src/main/java/com/project/scrapping999/detail/DetailProcessingService.java), [ListingPersistenceService](../backend/src/main/java/com/project/scrapping999/detail/ListingPersistenceService.java), [OfferType](../backend/src/main/java/com/project/scrapping999/domain/OfferType.java) |
| E04 | [MapView](../frontend/src/views/MapView.vue), [ListingMapQueryService](../backend/src/main/java/com/project/scrapping999/api/ListingMapQueryService.java) |
| E05 | [GeoModelFeatureService](../backend/src/main/java/com/project/scrapping999/data/GeoModelFeatureService.java), [geo contract](GEO_ML_FEATURES.ru.md) |
| E06 | [EdaQueryService](../backend/src/main/java/com/project/scrapping999/api/EdaQueryService.java), [EdaView](../frontend/src/views/EdaView.vue) |
| E07 | [ListingAvailabilityService](../backend/src/main/java/com/project/scrapping999/detail/ListingAvailabilityService.java), [DatasetProfileService](../backend/src/main/java/com/project/scrapping999/data/DatasetProfileService.java), [V18](../backend/src/main/resources/db/migration/V18__confirmed_availability_and_training_snapshots.sql). AR-002: SOURCE_WHERE/CLEAN_WHERE/TRAINING_WHERE и metadata подтверждают active-only SALE; generate() вызывает captureExamples(), где применяется TRAINING_WHERE. historicalReplayAvailable=false; это не поддержка снятых historical examples или rental datasets |
| E08 | [DuplicateDetectionService](../backend/src/main/java/com/project/scrapping999/data/DuplicateDetectionService.java) |
| E09 | [ScrapingSchedule](../backend/src/main/java/com/project/scrapping999/scraping/ScrapingSchedule.java), [ML roadmap](ML_ROADMAP.ru.md) |
| E10 | [ScrapingJobService](../backend/src/main/java/com/project/scrapping999/scraping/ScrapingJobService.java), [DiscoveryObservationService](../backend/src/main/java/com/project/scrapping999/discovery/DiscoveryObservationService.java) |
| E11 | [application.yml](../backend/src/main/resources/application.yml), [limiter](../backend/src/main/java/com/project/scrapping999/http/GlobalRequestLimiter.java), [config test](../backend/src/test/java/com/project/scrapping999/config/ScrapingHttpRateConfigTest.java) |

Старые reports из backend/target и ignored runtime не перезапускались и не считаются актуальным PASS. Итоговая traceability после migration должна связать OWN с принятыми SC/REQ/NFR и milestone, сохранив ссылки на U/F и не теряя старые IDs. Здесь осознанно не присваивается статус «Выполнено» и не создаётся fiction review.

