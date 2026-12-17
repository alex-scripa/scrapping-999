# Project goals

Дата 2026-10-30. BROWNFIELD governance draft / READY_FOR_INDEPENDENT_REVIEW. [Snapshot](docs/migration-baseline.md). Этот документ переносит имеющиеся решения, не подписывает owner approval и не разрешает начать product milestones.

## Problem / provenance

Объявления меняются и исчезают, цена зависит от характеристик и местоположения; валюты/дубли/пробелы данных мешают сопоставлению. Ранний доступный intent — исследовательская платформа (HEAD README, единственный доступный commit 623f3d4; [assessment S01/S02](docs/brownfield-assessment.md)). Первоначальное авторское ТЗ и approval chain неизвестны. Historical Original Goal — DERIVED: воспроизводимый безопасный сбор публичных неперсональных Moldova listings для истории, EDA и будущего ML.

Текущий желаемый goal — ORIGINAL по [owner U/F](docs/owner-requirements.ru.md): постоянно доступный публичный веб-сервис, оценивающий **цену предложения** квартиры/дома по характеристикам/адресу/точке либо URL 999.md; география и соседние предложения участвуют в модели; рабочая обновляемая ML-модель входит в MVP. Это позднейшее расширение research intent; текущий код остаётся foundation. Запись U/F — структурированная transcription без полного первичного чата, не signed approval.

## In scope / target

Вся Молдова; квартиры/дома; sale/daily/monthly. Короткая форма и раскрываемые уточнения, карта/доступные аналоги, анализ районов/динамики/ниже оценки, confidence с подсказкой, EUR/MDL, RU/RO/EN. Диапазон 0.95P–1.05P — отображение; границы классификации включены, это не accuracy guarantee. При sparse coverage прогноз с low confidence в пределах принятого input contract. Анонимный публичный flow и отдельный защищённый admin, ручная разметка дублей и admin publication только после тестов. История/версии/расчёты сохраняются по F13 без выбранного expiry. Триггеры переобучения: ухудшение → накопление → расписание.

## Out of scope

Plugin отложен U04; объяснение индивидуального вклада факторов отложено F17. Billing/subscriptions/CRM/риелторский кабинет не утверждены. PDF/export/notifications/внешний пользовательский API не обязательны U16. Transaction price не target F01. Внутренний web API допустим. Миграция не реализует продукт.

## Invariants

Сохранить source identity и sanitized public data; privacy/access/anti-bot boundaries не отменены U18/F13. HTTP ceiling 200/min не разрешает обход ограничений. Не смешивать retained history, train age window, freshness и retraining cadence. Снятые/first404 исключены из пользовательских аналогов, не автоматически из historical train. Нет автоматического принятия V12–V19; существование кода не доказывает выполнение. Table sorting rules AGENTS.md обязательны NFR-004.

## Success criteria / измеримые формы проверки

SC-001…005 сохранены из assessment; остаются DERIVED foundation criteria. SC-006…010 — предлагаемые проверяемые формы текущих owner outcomes. Численные пороги и детали, которых нет в U/F, остаются OPEN.

| SC | Наблюдаемый критерий | Requirements / verification |
|---|---|---|
| SC-001 | Повторный fixture discovery не создаёт второй source listing, сохраняет допустимые states | REQ-001/002; disposable PostgreSQL integration |
| SC-002 | Sale/rental normalization, subtype transitions, currency/history/availability согласованы | REQ-003/004/005/011, NFR-002; fixtures и negative cases |
| SC-003 | Search/EDA/features/frozen datasets имеют проверяемые версии без destructive source cleaning | REQ-007/008/010/012, NFR-002/003; SQL/API fixtures |
| SC-004 | Jobs наблюдаемы/cancellable/recoverable, bounded HTTP и антибот-остановка | REQ-006/009, NFR-001, OWN-025; fault/rate/restart fixtures |
| SC-005 | Полный inventory таблиц проходит default/server/NULL/keyboard проверки | NFR-004; UI inventory и server fixtures |
| SC-006 | Поддерживаемый manual/location/URL ввод проходит UI→версионированная модель→EUR/MDL результат и корректные ±5%/границы | OWN-001/002/003/004/006/007/008/009, TECH-04; end-to-end fixtures по сегментам |
| SC-007 | Независимая evaluation проверяет geography, сегменты, leakage и confidence отдельно от ±5% | OWN-005/010/011, TECH-01/02/05; split/threshold/calibration OP-01/02/05/07/08 |
| SC-008 | Аналоги исключают first404/снятые; карта/аналитика/ручные дубли имеют проверяемые правила | OWN-012/013/014/016/017; fixtures, UX checks, OP-04/07/09 |
| SC-009 | Dataset/model/test/calculation history воспроизводима; непрошедшая gate версия не публикуется, triggers приоритетны | OWN-015/018/019/020/023/024, TECH-03; historical/rental dataset, promotion/rollback tests |
| SC-010 | Anonymous/admin boundaries, RU/RO/EN и доступность сервиса проверены на целевой инфраструктуре | OWN-021/022/026; authorization/i18n/operational fixtures, OP-10; жёсткий SLA не задан |

Полные ID→SC→milestone связи: [requirements](requirements.md). Формулы/сценарии проверяемы, но ML numerical gates не выдуманы. Эти SC не означают согласованный формальный product milestone.

## OPEN и изменения прежних решений

Канонические [OP-01…OP-10](docs/owner-requirements.ru.md) с зависимостями перенесены в [specification](specification.md). F13 заменяет U14 «месяц»; F02 «3 месяца» лишь кандидат для train. F18 не утверждает 3/24h. O03 прежнего assessment закрыт U18; текущий goal/охват уточнены, повторное интервью по уже данным ответам не требуется. Original missing brief остаётся historical uncertainty. OP-10, numerical gates и конкретный product plan не утверждены. [Acceptance](docs/acceptance.md) отражает evidence, а не желание.
