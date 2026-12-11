# P-02: начальный аудит данных и ML foundation

Дата: 2026-11-04. Status: STATIC_SOURCE_AUDIT; read-only. Runtime, рабочая БД, live source и обучение не запускались.

## Scope guard

Decision: **IN_SCOPE**. Владелец утвердил P-02 целиком. Источники: [P-02 scope proposal](../p02-scope-proposal.md), SC-006/007/009, OWN-005/010/011/018, TECH-01/02/05 и [решение сравнивать возраст данных по результатам модели](../decisions/2026-10-30-training-window-evaluation.md). Этот шаг ограничен чтением источников и схемы; он не создаёт training pipeline и не утверждает численные ML gates.

## Что уже есть по исходникам

- `property_listing_version` хранит неизменяемые наблюдения с `observed_at`, JSONB payload, lineage, происхождением и review status; отдельные неизменяемые review events содержат решение и время.
- `experimental_dataset` и `experimental_dataset_row` хранят frozen export, as-of/observed bounds, row count и SHA-256. Metadata прямо называет эти наборы experimental и оставляет cross-source duplicate gates открытыми.
- Текущий `ExperimentalDatasetService` технически допускает APARTMENT/HOUSE × SALE/RENT_MONTHLY/RENT_DAILY, положительную цену/площадь и датированный FX. Он требует lineage и допускает CLEAR либо SAME/DIFFERENT, если соответствующее решение принято не позже as-of. Pending, неразрешённое и неидентифицированное автоматически отбрасываются.
- Payload/schema содержат цену и валюту, площадь, комнаты, этажи, координаты, raw address и typed features; гео таблицы хранят OSM POI и рассчитанные model geo features. Это доступные кандидаты признаков, не доказательство их полноты, качества или полезности.
- Код замораживания задаёт `observed_from`/`as_of`, но само наличие этих полей не выбирает начало возраста train window. Численный OP-03 период остаётся открытым; история хранится согласно решению владельца.
- В `ml/` найден только географический OSM importer и его тесты. В найденных ML источниках нет trainer, evaluator, split implementation, model registry или confidence calibration pipeline. Наличие feature/EDA services не является модельным экспериментом.

## Что статический аудит не установил

Нет фактического row count, полноты, распределения возраста/цены/валюты, missingness, географического охвата, label noise, качества координат или количества независимых объектов по каждому из шести сегментов. Нельзя по исходникам заключить, что history достаточно для temporal/group/spatial holdout, что объекты из разных source IDs дедуплицированы, или что observations представляют реальные предложения без смещения отбора.

Особенно важно: P-01 экспериментальный technical admission проверяет допустимость полей и сохранность примеров, но не доказывает ML suitability, отсутствие межлистинговых дублей, representativeness, target quality или разрешение на production training. Retired examples могут рассматриваться только в согласованных исторических экспериментах; пользовательские аналоги остаются active-only.

## Следующий контролируемый шаг

Сформировать план read-only data profiling на конкретном frozen disposable dataset: источник и hash, выбранные шесть сегментов, поля/категории профилирования, privacy treatment, вычислительные ресурсы и проверка изоляции. Сначала оценить counts/missingness/age/geography/group coverage и возможные leakage; после этого утвердить воспроизводимые split/metric protocol и конкретный training budget. Любой disposable DB runtime требует независимого exact-snapshot isolation review и grant согласно repository policy. Только после подготовленного протокола приступать к model training.

Итог: этап начат; первый read-only source audit завершён. Data profile NOT RUN, experiments NOT RUN, численные thresholds и age windows NOT SELECTED.
