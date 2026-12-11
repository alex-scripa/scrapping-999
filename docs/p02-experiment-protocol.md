# P-02 — проект протокола первого ограниченного эксперимента

Статус: **READY_FOR_RE-REVIEW** после исправлений EV-001…EV-005 R1. Это фиксирует предлагаемую методику до любого экспорта/обучения. Это не acceptance PASS, не разрешение читать строки, запускать обучение или открывать final holdout. Numeric quality/admission gates остаются OPEN до ограниченного исследования и отдельного решения владельца.

## Источники и границы доказательств

- Основания: [approved scope](p02-scope-proposal.md), [решение владельца](decisions/2026-11-04-p02-execution.md), [execution plan](p02-execution-plan.md), [решение об окнах](decisions/2026-10-30-training-window-evaluation.md), [решение о повторном использовании объявлений](decisions/2026-10-30-reused-listing-history.md), [legacy follow-on](evidence/p02/legacy-audit/follow-on-protocol.md).
- R8 aggregate `profile.json` — [frozen profile](evidence/p02/legacy-audit/runs/f549842b1c58fadda07bde4b/profile.json), SHA-256 `7b07450c9c1f74572bbdcbc2231e4fa3dbf78c2b481c389ce8f8b93c39987c45`; проверенный путь включает завершающую `b`. Его копия и review snapshot R1 сохранены в [R1 archive](evidence/p02/experiment-protocol/reviews/r1/manifest.md). В прежней авторской сессии артефакт не был доступен; эта correction-сессия проверила hash и ключевые агрегаты непосредственно.
- R8 насчитал 74 698 строк до отбора и дедупликации. Сегменты: квартиры/продажа 42 541; дома/продажа 11 009; квартиры/посуточно 3 203; дома/посуточно 230; квартиры/помесячно 16 463; дома/помесячно 1 252. Дома/посуточно: 43 без координат, 165 связаны с объектами, 164 distinct linked objects, 65 строк без object link. Эти связи неполны: legacy profile не содержит review schema и показывает 100% текущих строк без immutable version lineage. Числа не являются независимыми допустимыми примерами.
- Legacy review status неизвестен для всех строк, потому что review schema отсутствует. Текущая политика — такие строки `UNKNOWN_LEGACY_REVIEW` исключаются из этого эксперимента, как и строки без доказанного duplicate-group/singleton resolution. Это консервативное правило не переопределяет данные; R8 показывает `LEGACY_CURRENT_ROW_NOT_TRAIN_ADMITTED` как причину exclusion. USD также присутствует в R8 и исключён текущим label contract до отдельно reviewed USD→EUR FX evidence.
- История `property_listing`, history, snapshots и lifecycle событий не доказывает неизменную идентичность объекта/версии и дату доступности признака. Legacy history не входит в обучающие строки и не служит temporal holdout. Нынешние строки — только срез на дату pinned snapshot.

## Страты, EUR-метка и допуск

Каждая оценка и таблица результатов хранит шесть раздельных страт: `apartment_sale`, `house_sale`, `apartment_rent_daily`, `house_rent_daily`, `apartment_rent_monthly`, `house_rent_monthly`. Сегменты не объединяются для обучения, выбора, метрик или выводов; общая строка допустима лишь как дополнительное summary с явным размером каждого сегмента. Нулевую поддержку или недостаток независимых групп показывать как `INSUFFICIENT_SUPPORT`, без скрытого pooled результата.

Target — цена предложения 999.md, не цена сделки:

| Сегмент | Целевая единица | Валидная метка |
|---|---|---|
| sale | `sale_total` | положительная полная цена объекта в EUR |
| daily rent | `per_day` | положительная цена аренды за сутки в EUR |
| monthly rent | `per_month` | положительная цена аренды за месяц в EUR |

`EUR` сумма используется без конвертации. В текущем протоколе поддержан `MDL`, если datestamped rate record с SHA-256 объявлен источником `BNM_OFFICIAL_DAILY`, а интервал `fx_rate_date..fx_valid_through` покрывает дату снимка/наблюдения цены. Checker пересчитывает SHA-256 канонического record tuple `{currency=MDL, fx_rate_to_eur, fx_rate_date, fx_valid_through, fx_source}` и отвергает несоответствие rate/date/hash, future rate date и target вне declared validity interval. Missing/nonpositive rate или невалидный provenance дают `INVALID_OR_UNASOF_LABEL`. USD и иная валюта до отдельного reviewed source/rate contract исключаются. Эта локальная проверка связывает объявленные rate и даты между собой, но **не** подтверждает подлинность BNM-публикации. Export contract обязан сверить canonical record и rate с отдельно pinned официальным FX артефактом до реального запуска. Цена, единица, валюта, курс и все производные остаются label/metadata, никогда не predictor.

Строка допускается только из pinned immutable snapshot при валидной метке, `review_status` в `{SAME_OBJECT, DIFFERENT_OBJECT}` с review evidence key и `duplicate_status` в `{CONFIRMED_GROUP, SINGLETON_VERIFIED}` с duplicate evidence key. `PENDING`, `INSUFFICIENT_DATA` и `UNKNOWN_LEGACY` всегда исключаются, но не удаляются. Parser status, «текущая» строка и отсутствие видимой reuse-метки не доказывают identity review. Для R8 отсутствие review schema означает unknown для каждого ряда, поэтому R8 применяется как aggregate source profile, не как training input. Подготовленный `audit_rows` по каждому сегменту отчитывает rows/groups до фильтров, eligible rows/groups после всех фильтров, wholly excluded groups, причины исключения и unresolved candidate-link groups; group counts считаются по pseudonymous connected component, не по строкам. Причины на группах могут перекрываться, поэтому не суммировать их как взаимоисключающие. Неиспользуемые поля строк не копировать в export.

## Безопасный input contract и признаки

Экспорт делается отдельно после exact reviewed contract; протокол и checker экспорт не создают. Закрытая schema: ровно поля `row_key`, `segment`, `source_amount`, `source_currency`, `fx_rate_to_eur`, `fx_rate_date`, `fx_valid_through`, `fx_source`, `fx_record_sha256`, `target_date`, `target_unit`, `feature_names`, `features`, `group_key`, `spatial_cell`, `review_status`, `review_evidence_key`, `duplicate_status`, `duplicate_evidence_key`. Дополнительные и отсутствующие поля отклоняются; вложенные нечисловые feature values не принимаются; все значения features — finite numeric/null или короткий safe code/null по типу allowlisted поля. `row_key`, `group_key` и evidence keys — 64 hex псевдонима/manifest reference; таблица соответствия остаётся вне набора. Snapshot/source/schema/hash/FX manifest и exclusion report фиксируются отдельно. Запрещены URLs, исходные IDs, адреса, точные координаты, тексты, контакты, agent/seller и raw attributes.

Базовый predictor allowlist (только доступное к прогнозному моменту):

- объект: `area_sqm`, `rooms`, `floor`, `total_floors`, `condition_code`, `furnishing_code`, `land_area_sqm`, `build_year`; отсутствующее оставлять как missing и добавлять признак missingness только для allowlisted поля;
- geography ablation: безопасный районный код, округлённая ячейка порядка 5 км (`grid_5km_code`) и/или расстояние до центра на основе заранее утверждённой координатной обработки; точные координаты не экспортируются. Для основной пары использовать один и тот же фиксированный набор из доступных гео-полей;
- категория segment — только стратификационный ключ, не feature.

Вычисляемый feature допускается лишь при документированной формуле, source field, времени доступности и privacy review. Пропуск не заполнять из validation/holdout: числовой median, категориальная мода и missing indicators обучаются внутри train fold. Гео-значение не выводит район/город из текста в этом scope. Соседние цены, цена объекта, цена за площадь и любые price-derived/target-производные признаки исключены; будущие/после cutoff соседи исключены. Нет доказанного as-of соседского источника — признак соседских цен отложен.

Проверяемый offline контракт реализован в [scripts/p02_experiment_protocol.py](../scripts/p02_experiment_protocol.py). Он разрешает только allowlist и строго различает синтетическую самопроверку от input validation. `--input` — не команда экспорта или разрешение на реальные строки.

## Идентичность, дубли и разбиения

Единица независимой группировки — физический объект/неразрешённая связная группа возможных дублей, не строка объявления. Подтверждённые `property_object_listing_link` связи объединить. Подозрение на один объект между source listings объединять консервативно, если связь подтверждена независимо от цены и исходная идентичность может оставаться локально; неоднозначные пары помечать агрегированно, включать в sensitivity exclusion и не разносить известную связь между split. Одинаковый URL не является доказательством одного объекта; разные URL не доказывают разных объектов. Отдельно показывать: размер известных групп, singleton, unresolved candidate links, долю строк в неполных/неразрешённых связях. В legacy snapshot без lineage/review группы неполны; групповой анализ помечается слабым.

Обычная оценка: group-hash split с seed `20261104`, детерминированным SHA-256 от pseudonymous connected-component key, 60/20/20 train/validation/sealed final holdout. Assignment строится только по eligible rows после source, review, duplicate и label фильтров; одна группа неделима. `audit_rows` до split показывает по сегменту counts групп/строк до и после фильтров, unresolved candidate groups и wholly excluded groups. Неиспользованные/исключённые группы не входят ни в один split и должны быть перечислены как агрегаты. Пропорции назначения групп не гарантируют поддержку в каждой страте. До owner numeric gates final holdout закрыт.

Пространственный stress test использует только группы обычных `train` и `validation` (development). Все обычные `locked_holdout` группы исключаются до просмотра/назначения spatial cells и остаются sealed; checker возвращает только aggregated count sealed rows/groups. Удержанные cells порядка 5 км назначаются целиком; для группы с отсутствующей ячейкой или несколькими ячейками исключается вся группа со всеми её rows. `spatial_splits` выдаёт split assignments только для пригодных development-групп, а также исключённые rows/groups по каждой причине и число уникальных исключённых групп. Spatial train/holdout групповые множества не пересекаются. Весь spatial результат — development диагностика, не финальный holdout и не географическая репрезентативность страны.

Temporal holdout возможен только на immutable observation/version timestamps, которые доказывают доступность строки и признаков на cutoff. `first_seen`, `last_seen`, `created_at`, parser/run timestamp из legacy не заменяют этот контракт. До него текущий срез не называется temporal evaluation; окна истории и confidence не оцениваются на нём.

## Baseline, geo ablation и анализ возраста

Для каждой страты baseline — медиана target EUR, вычисленная исключительно на rows ordinary train (либо spatial train для spatial diagnostics). `fit_train_only_segment_median` проверяет, что train/evaluation groups disjoint, fit считает медианы только из train `target_eur`, а prediction проходит по evaluation segment без чтения evaluation target. В eval target mutation regression проверяется равенство prediction arrays. `model_features` проецирует только BASE/GEO allowlist и исключает labels/targets/metadata до model call. Кандидатная модель и stack фиксируются следующим этапом по фактическому support/runtime; для выбранного кандидата варианты с/без geography используют те же fit groups, folds, tuning budget и paired eval rows.

На validation и после owner gates на sealed final holdout отдельно предоставить: (A) baseline/no-geo на всех пригодных строках, (B) geo model и no-geo candidate на общих строках с пригодной географией, (C) coverage и отдельную ошибку всех вариантов по missingness/geography groups. Для честной парной абляции основная разница рассчитывается только на идентичных group/row targets с валидной географией; дополнительно показать no-geo на полном наборе, но не смешивать разницу покрытия с эффектом geography.

Возрастные окна — только будущий sensitivity analysis, если доступна достоверная immutable история: 30, 90, 180, 365 дней и всё доступное окно; age отсчитывается назад от одинакового forecast cutoff по valid observation timestamp. Зафиксировать окна до оценки, применять их к одной и той же downstream validation-схеме и одинаковым объектным группам. Отчитывать coverage/segment/groupholdout вместе с качеством. Численное время хранения не выводить автоматически; данные сохраняются, пока владелец отдельно не изменил retention. Без immutable provenance/дат — `NOT EVALUABLE`, никаких оконных сравнений.

## Метрики, uncertainty и критерии выбора

По каждому сегменту, split, baseline/candidate/ablation и варианту покрытия отчитывать число строк и независимых групп, coverage/долю exclusions, `MAE (EUR)`, `median APE = median(|ŷ-y|/y)` и `WAPE = sum(|ŷ-y|)/sum(y)`. Деноминатор APE положителен по label contract. Не использовать средние между сегментами как решение. Показать распределение ошибки по географическим группам и missingness bands.

Для paired candidate-minus-no-geo и candidate-minus-baseline разницы: bootstrap 2,000 раз с replacement по независимым group keys (все строки выбранной группы вместе), seed `20261104`, percentile 95% interval. Отдельно привести point estimate и CI по каждой из шести страт; при слишком малом support/неопределённом group identity отмечать `UNSTABLE`, не интерпретировать отсутствие статистического сигнала как эквивалентность. Любые confidence/интервалы прогноза калибровать только на выделенной calibration части из development/validation; отдельно показывать coverage vs empirical error и низкое покрытие. UI ±5% не является метрикой.

Model selection может выполняться только на development/validation: выбрать конфигурацию, minimising per-segment MAE с отдельным рассмотрением всех сегментов; межсегментный один скаляр не используется. Это порядок сравнения, а не numeric admission gate. Численный порог качества, допустимое ухудшение к baseline, минимальный support для утверждения качества, confidence tolerance и финальные условия владелец фиксирует после ограниченного исследования, но до открытия final holdout. Сейчас все эти значения **OPEN**.

## Reproducibility, бюджет и границы запуска

Seed для splits/bootstrap — `20261104`; dataset/split/features/model/environment manifests и SHA-256 фиксируются до запуска. Split assignment делается на connected groups; feature transformations fit только внутри train; candidate/no-geo/geo получают одинаковые training rows, folds, tuning budget и early stopping policy. Для каждой ошибки/повторной попытки сохраняются command, exit code, environment, elapsed, counts, warnings, skips и artifact hashes. Synthetic checks ниже не устанавливают библиотеки ML и не обучают модель.

Бюджет этого offline пакета: CPU ≤2, RAM ≤1 GiB, временные файлы ≤100 MiB, wall ≤5 минут, persistent output ≤1 MiB; фактические проверки заняли меньше минуты и пишут только малые JSON/текстовые результаты. Для следующего потенциального ограниченного training run предлагается (требует отдельного review и grant): ≤2 CPU, ≤8 GiB RAM, ≤5 GiB scratch, ≤4 часа wall, один pinned локальный dataset, один worker, без сети/БД и без параллельного full run. Это верхний proposal, не уже разрешённое исполнение; фактический бюджет должен быть сопоставлен с реальным поддержанным набором и модельным stack перед запуском.

Не запускались и этим протоколом не разрешены: restore/backend/DB, чтение реальных listing rows, export, обучение/оценка на реальных строках, открытие final holdout, live HTTP/scraping, retention cleanup, deployment/rollout. Для них потребуются отдельные exact contracts/reviews/grants согласно `AGENTS.md` и плану P-02.

## Offline команды

Из корня репозитория:

```powershell
D:/Miniconda3/python.exe -B scripts/p02_experiment_protocol.py --self-check
D:/Miniconda3/python.exe -B -m unittest scripts.tests.test_p02_experiment_protocol
```

Обе команды используют синтетические данные. Входная валидация отдельна и никогда не должна применяться к реальному export до соответствующих approvals:

```powershell
D:/Miniconda3/python.exe -B scripts/p02_experiment_protocol.py --input <санитизированный-json>
```

После protocol review offline контур ещё должен получить следующий отдельно одобренный dataset-export contract, real feature/FX provenance, documented per-segment group counts и разрешённый ограниченный training plan. Final holdout открывается только после owner numeric gates и свежего exact approval.
