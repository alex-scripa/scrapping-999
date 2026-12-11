**VERDICT: APPROVE**

Повторный независимый ASSESSMENT review выполнен **30 октября 2026 года**, Europe/Bucharest, для `D:/project/scrapping-999`.

**AR-001 и AR-002 закрыты в части документальных исправлений.** Исправления достаточны, соответствуют текущим исходникам и не добавляют новый продуктовый scope. Новых findings не обнаружено.

Вердикт относится к assessment и migration plan. Он не подтверждает готовность продукта, исправление установленных технических разрывов или прохождение migration gate. Файлы не изменялись, миграция не запускалась, дочерние агенты не создавались.

**Baseline и идентификация проверенного snapshot**

| Параметр | Результат |
|---|---|
| Ветка | `master` |
| HEAD | `623f3d494d864e529a3f032c93646ecfe3ef37e5` |
| История | Один доступный коммит: `Initial research platform implementation`, 2026-09-06 |
| Modified tracked files | 51 |
| Untracked files, `--untracked-files=all` | 146 |
| Staged changes | Нет |
| Tracked diff | 2486 insertions, 244 deletions |
| Manifest | 332 существующих tracked/untracked non-ignored файла |
| Повторный контроль manifest | Совпадает с первым замером этой проверки |

SHA-256 текущего manifest:

```text
8089c1aedc456066a83680c9542e3c1a01d52f5f385334b5fba77e26c7c3bae0
```

Алгоритм: уникальные существующие файлы из `git ls-files --cached --others --exclude-standard -z`; пути отсортированы средствами Python; запись — `path + NUL + lowercase SHA256 + LF`; итоговая последовательность кодируется UTF-8 и хешируется SHA-256. Ignored runtime/build artifacts сюда не входят.

| Документ | Текущий SHA-256 |
|---|---|
| `docs/owner-requirements.ru.md` | `65bdaa64c286ca28c09e885401119bd557035f98977432d6bb2bdac0725ede80` |
| `docs/owner-requirements-matrix.md` | `d0f853f3e9bd49f49b6319115fe149b4f2b4ff201bc038086bb4eaa55afea6e9` |
| `docs/brownfield-assessment.md` | `d8c1983f98cc8779953164e107f9d3995ae5fde52084cb92f6ccc1c582cf026f` |
| `docs/brownfield-migration-plan.md` | `64124d409d7fb52da84e6ef6233fc87a8842c264be95c807e3a14e6b57d768a2` |
| `docs/governance-reviews/assessment-review.md` | `c213c340d0361d2e382cbf5158b0183791e5f36afdec0c0bf26f5368a8ee5be5` |
| `docs/assessment-reviewer-prompt.ru.md` | `95c38367b25414b9b14e767a534b5cc34f17c674b9d18448229a5532986fd565` |

Независимо проверена связь с первым review: из текущего manifest исключён добавленный сохранённый review, а хеши трёх исправляемых документов заменены значениями, записанными первым reviewer. Получены **331 файл** и точное совпадение с прежним manifest:

```text
f027de09a034ea169a4210d25247f50994f6247947443b0fa5b461098f5ac1e7
```

Таким образом, относительно snapshot первого review изменения non-ignored файлов ограничиваются тремя проверяемыми документами и добавлением сохранённого review. Это проверка по manifest, а не принятие заявления fixer. Все **18 контрольных сумм приложения B assessment** также совпали с текущими файлами.

**Источники и метод проверки**

Прочитаны reviewer prompt, первый review, Session B, конфигурация `assessment_reviewer`, общий review prompt и корневой `AGENTS.md`. Для проверки происхождения требований применён [requirements-reconstruction skill](D:/project/scrapping-999/.agents/skills/requirements-reconstruction/SKILL.md).

До проверки исправлений самостоятельно исследованы:

- `HEAD:README.md`, `HEAD:docs/PROJECT_OVERVIEW.md`, `HEAD:docs/architecture.md`;
- application entrypoint, scheduling/configuration, discovery retention;
- dataset predicates, metadata, создание и чтение frozen examples, SQL V18;
- availability implementation и связанные integration test sources;
- backend dependencies/controllers, frontend router, Nginx и состав `ml/`;
- research map, сортировка, HTTP limiter/configuration и использование общего HTTP client;
- сохранённые Surefire XML.

Затем сопоставлены owner U01–U19/F01–F20, OWN-001…OWN-026, TECH-*, OP-*, исторические части assessment/плана и дополнения от 2026-10-29/30.

Использованы read-only Git-команды, `rg`, чтение файлов и Python с `-B` для вычисления manifest, сравнения контрольных сумм, разбора XML и проверки относительных Markdown-ссылок. В трёх исправленных документах broken relative links не обнаружены.

**Статус прежних findings**

| Finding | Прежняя severity | Статус повторного review |
|---|---|---|
| AR-001 | MEDIUM | **CLOSED — документальная коррекция достаточна** |
| AR-002 | MEDIUM | **CLOSED — документальная коррекция достаточна** |

Закрытие findings означает устранение недостатков оценки и плана. Описанные ими ограничения реализации сохраняются.

**AR-001 — независимый retention cleanup и конфликт с F13**

Ожидалось явно раскрыть независимость cleanup от scraping schedule, ограничение API-видимости и физического хранения, расхождение с F13 и требования к будущему smoke.

Независимое evidence исходников:

- [Scrapping999Application.java:10](D:/project/scrapping-999/backend/src/main/java/com/project/scrapping999/Scrapping999Application.java:10): `@EnableScheduling`.
- [ScrapingSchedule.java:13](D:/project/scrapping-999/backend/src/main/java/com/project/scrapping999/scraping/ScrapingSchedule.java:13): условие `scraping.schedule.enabled` относится к этому компоненту.
- [DiscoveryObservationService.java:19](D:/project/scrapping-999/backend/src/main/java/com/project/scrapping999/discovery/DiscoveryObservationService.java:19): самостоятельный `@Service`, без соответствующего условия.
- В том же сервисе: `page()` применяет cutoff к count/items, строки 64–79; `purgeExpiredObservations()` имеет собственный `@Scheduled` и выполняет DELETE, строки 101–118; `retentionCutoff()` вычисляется из `retentionDays`, строки 125–126.
- [application.yml:31](D:/project/scrapping-999/backend/src/main/resources/application.yml:31): default retention — 30 дней.

Исправления достаточны:

- [Assessment:361](D:/project/scrapping-999/docs/brownfield-assessment.md:361) явно различает управление schedule и cleanup.
- Строки 363–365 раскрывают API cutoff, DELETE, default 30 дней, область действия именно discovery observations и непринятое соответствие F13.
- [План:197](D:/project/scrapping-999/docs/brownfield-migration-plan.md:197) переносит разрыв в MGOV-3/5/6/7.
- Строка 199 требует disposable DB, fixture HTTP, отдельной проверенной изоляции cleanup до запуска backend и проверки cutoff/DELETE.
- [OWN-023:39](D:/project/scrapping-999/docs/owner-requirements-matrix.md:39) больше не оставляет установленное расхождение неопределённой гипотезой.

Документы не утверждают, что очистка выполнялась в действующей БД, и не распространяют 30-дневный retention на всю историю listings.

**Решение: CLOSED.** Дополнительная коррекция для одобрения assessment не нужна. Соответствие реализации F13 и изоляция будущего smoke остаются техническими задачами.

**AR-002 — active-only SALE dataset против historical/rental target**

Ожидалось отделить неизвестное окно OP-03 от установленного ограничения генератора и включить проверки historical/rental coverage в будущие gates.

Независимое evidence в [DatasetProfileService.java](D:/project/scrapping-999/backend/src/main/java/com/project/scrapping999/data/DatasetProfileService.java:27):

- строки 27–35: `SOURCE_WHERE` ограничивает источник активными SALE; `CLEAN_WHERE` и `TRAINING_WHERE` дополнительно требуют `availability_status='ACTIVE'`;
- строки 65–81: metadata фиксирует SALE/active/ACTIVE, исключение suspected/confirmed inactive и `historicalReplayAvailable=false`;
- строки 105 и 109: вызов и определение `captureExamples()`;
- строки 216–218: `TRAINING_WHERE` применяется непосредственно при INSERT frozen rows.

Следовательно, **создание новых frozen examples** исключает текущие suspected/inactive listings независимо от их возраста и не поддерживает rental datasets через этот path. Это не означает автоматическое удаление ранее замороженного примера, если исходное объявление позднее стало недоступным.

Исправления достаточны:

- [Assessment:367](D:/project/scrapping-999/docs/brownfield-assessment.md:367) точно описывает predicates и call chain.
- Строки 369–371 отделяют хранение истории от включения в dataset, неизвестное окно — от active-only ограничения, пользовательские аналоги — от training examples.
- [OWN-015:31](D:/project/scrapping-999/docs/owner-requirements-matrix.md:31) и E07, строка 78, раскрывают concrete implementation gap и необходимость отдельного подтверждения daily/monthly coverage.
- [План:201](D:/project/scrapping-999/docs/brownfield-migration-plan.md:201) связывает его с MGOV-3/5/6 и OWN-002/015/018.
- Строки 205–208 предусматривают проверки границ принятого historical window, отдельных sale/daily/monthly datasets, самостоятельный контракт для suspected и проверки воспроизводимости/leakage.

Три месяца не превращены в утверждённое окно. Новые метрики, thresholds, SQL или продуктовые обязательства не добавлены.

**Решение: CLOSED.** Реализация historical/rental dataset path остаётся неподтверждённой; это корректно отражённая будущая работа.

**Отдельная проверка `captureExamples()` / `freezeExamples()`**

Фактическое имя — **`captureExamples()`**:

```text
DatasetProfileService.generate()
  → captureExamples(profileId, generatedAt)       строка 105
  → private void captureExamples(...)            строка 109
  → INSERT ... formatted(TRAINING_WHERE)           строка 218
```

Поиск `freezeExamples|captureExamples` в backend/docs показал: `freezeExamples()` присутствует в ссылке первого review и пояснении этой неточности; определения такого метода в backend не найдено.

Контрольная сумма `DatasetProfileService.java` совпадает с историческим приложением B, а сравнение manifest подтверждает неизменность файла относительно первого review. **Это неточность первого отчёта, а не переименование метода fixer.** Она не отменяет основание AR-002: predicates и место их применения подтверждены непосредственно кодом.

Сохранённый первый review оставлен неизменным; правильное имя отражено в исправленных документах.

**Fidelity, traceability и scope drift**

Новой потери или выдумывания верхнеуровневых требований не обнаружено.

| Область | Результат |
|---|---|
| Историческая и текущая цель | Research foundation отделён от позднейшей цели публичного ML-сервиса |
| Охват | Вся Молдова, квартиры/дома, sale/daily/monthly сохранены |
| Цена | Asking price; сделочная цена не заявлена |
| ±5% и confidence | Диапазон отображения/классификация отделены от accuracy и confidence |
| Доступность | Снятые/first404 исключаются из пользовательских аналогов; числа подтверждений остаются OPEN |
| Сроки | Retention, freshness, train window и retraining cadence не смешаны |
| Обновление модели | Приоритет quality→new data→schedule, обязательные тесты и публикация администратором сохранены |
| UI | Характеристики/адрес/карта/URL, короткая форма, EUR/MDL, RU/RO/EN, anonymous/admin и ручная разметка дублей сохранены |
| Отложенный scope | Plugin, feature-attribution explanation и коммерческие функции не добавлены автоматически |
| Traceability | OWN→U/F и предлагаемые проверки присутствуют; legacy SC/REQ/NFR IDs сохранены; фиктивный процент готовности отсутствует |

Полный crosswalk к принятой acceptance baseline остаётся результатом будущей миграции. Это не существующее доказательство выполнения требований.

**Соответствие оценки текущей реализации**

Документы сохраняют существенные ограничения, подтверждённые независимым просмотром:

- В проверенном дереве не обнаружены работающие training/serving и model publication flows. `ml/geo` содержит importer и его тесты.
- Frontend router описывает research/operations views; полноценный пользовательский estimate flow не обнаружен.
- В просмотренных application sources/dependencies не обнаружены механизмы authentication/authorization, подтверждающие защищённый admin. Внешняя инфраструктура доступа не проверялась.
- Research map допускает historical listings; `activeOnly` проверяет `is_active`, что само по себе не исключает first404/suspected.
- Availability implementation использует 3 подтверждения с интервалом 24 часа. Эти числа не выданы за утверждённое решение владельца.
- Frozen examples и group keys не объявлены доказательством historical replay или leakage safety.
- Сортировка и HTTP configuration рассматриваются как implementation evidence, без заявления полного UI/runtime PASS.

**Проверки evidence и ограничения**

Независимо распарсены существующие **21 Surefire XML: 70 tests, 1 failure, 0 errors, 0 skipped**. Failure относится к `ManualCatalogSmokeTest`. Это смешанный сохранённый каталог, а не текущий test run.

Manifest XML совпадает с первым review:

```text
073f560df5d065b796c0f887cc6f2011e179b806318c85020a1706e4e1fd70e7
```

В этой повторной проверке:

- **Новых product test runs: 0.**
- Предыдущие Python PASS/SKIP не переобозначались текущими результатами.
- Maven, frontend build/browser smoke, Docker/Testcontainers и runtime API checks — **NOT RUN**.
- Не выполнялись обращения к 999.md/BNM/БД, startup/schedule/Flyway, import/rebuild/backfill, training или deployment.
- Полный прежний owner chat отсутствует. Проверена внутренняя согласованность writer transcription, цитат и матрицы; подлинность и полнота отсутствующего диалога независимо не удостоверены.

Статической проверки достаточно для закрытия этих документальных findings. Она не заменяет будущую проверку продукта.

**OPEN-вопросы и условия следующих этапов**

**Открытых условий, препятствующих APPROVE assessment, не осталось.** Готовая ML-модель и новые численные решения владельца для этого вердикта не требуются.

Для последующих этапов сохраняются зависимости:

| Этап | Необходимые решения/evidence |
|---|---|
| Governance migration | Перенос OP-* с зависимостями, сохранение provenance и snapshot, без фиктивного выполнения |
| Запуск backend smoke | Проверенная изоляция cleanup, disposable DB и fixture HTTP |
| Retention implementation | Приведение к F13 либо явно согласованное исключение для discovery observations |
| Dataset/training | OP-03 и связанные OP-01/05/07/08; historical window, rental coverage, состав examples и leakage checks |
| Confidence/аналоги | OP-02/04/07 |
| Retraining/publication | Измеримые triggers, candidate gates, admin publication, monitoring/rollback |
| Public release | Согласованный milestone scope, admin security, инфраструктура, локализация и currency contract |

**Новые findings: отсутствуют. VERDICT: APPROVE.**

Документальные исправления AR-001/AR-002 приняты. Assessment gate пройден для проверенного snapshot; миграция в этой сессии не выполнялась.