**BLOCK — офлайн-пакет требует исправлений перед подготовкой runtime-контракта.**

Проверен HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`; рабочее дерево dirty, пакет untracked. Изменений не вносил.

Проверки:

- `D:/Miniconda3/python.exe -B scripts/p02_r8_research_export.py --self-check` — exit **0**, `PASS_SYNTHETIC_OFFLINE_ONLY`, SHA результата `c18bf7fca493ac1fd5d0e8c53c401858f73f4adb07d31d424a501d856741f333`.
- `D:/Miniconda3/python.exe -B -m unittest scripts.tests.test_p02_r8_research_export` — exit **0**, **19 tests, OK**, 0.024s.
- SHA манифеста совпал с переданным `4ab70360dcfc44c0721dfd97e929f827d5977dfb03e2f5bd24901cdfebf31e26`. Совпали **6/7** перечисленных файлов. SHA профиля R8 совпал.
- Дополнительные синтетические проверки через `D:/Miniconda3/python.exe -B -` — исправленный диагностический вызов exit **0**, результаты ниже. Первый диагностический вызов завершился **ERROR / exit 1**: выбранный одиночный ID оказался sealed, обращение к пустому списку дало `IndexError`; он не считается PASS.

**EV-001 — FAIL: snapshot не соответствует манифесту.**  
`snapshot-sha256.txt:7` ожидает для `handoff.md` SHA `017df731ea0afe0a10fa77a296f07c8205477afb9eccbe58e847d1bf0a5779e5`. Фактически `Get-FileHash`/Python дали `fa6fb65ea7c6936d2ef709a2d0102e7c8517197c93139dff9f07f90dfbb31abc`. Остальные шесть файлов совпали. Нужен заново зафиксированный целостный пакет.

**EV-002 — FAIL: положительная конечная площадь не обязательна для primary.**  
`contract-v1.md:31` требует positive finite area. В `scripts/p02_r8_research_export.py:403,476` EUR-строка включается без проверки результата `_features`. Воспроизведение: взять первый fixture record, выбрать ID через первый `devN`, для которого `_ordinary_split([id]) != "sealed_holdout"`, установить `total_area_m2=None`, вызвать `build_research_export([row], secret)`. Получена primary-строка с `features.area_sqm=None`, target `100000 EUR`. Валидатор её принимает. Нужны явный фильтр, счётчик исключения и отрицательные тесты.

**EV-003 — FAIL: K=10 обходится группами без допустимых строк.**  
`contract-v1.md:69` требует десять **eligible development groups**. Однако `scripts/p02_r8_research_export.py:464` добавляет группу в cell count даже при пустом `group_targets`. В синтетическом примере одна допустимая EUR-группа и девять development-групп с USD, разными object IDs и street numbers, но той же 5km ячейкой, дали:

```text
primary_rows=1
spatial_cell=57b4f65ab6dcd672f11cb96c453796272832ede339d88ed70bab7f2f49c321b1
small_cell_suppressed_rows=0
```

Единственная допустимая группа получила раскрытый токен. Считать следует группы после всех обязательных фильтров допуска.

**EV-004 — FAIL: validator не закрывает aggregate output.**  
`scripts/p02_r8_research_export.py:560` проверяет только шесть имён сегментов. Добавление `aggregate_report["apartment_sale"]["raw_address"]="secret street 123"` в штатный результат проходит `validate_research_export` без ошибки. Аналогично не проверяются структура и типы счётчиков. Это пробел в заявленной closed privacy boundary; нужна закрытая схема агрегатов и отрицательные тесты.

**EV-005 — FAIL: обработка optional features расходится со схемой и контрактом.**  
V6 определяет `land_area_m2 NUMERIC(14,2)`, но `_features` на строке 344 требует целочисленность и для `land_area_sqm`. Синтетическое значение `20.25` превращается в `None`. Кроме того, предусмотренных `contract-v1.md:31` aggregate invalid/missing counters для optional features в отчёте нет. Следует сохранить допустимую дробную площадь земли и добавить обещанный учёт.

SQL использует явные колонки и соответствует прочитанным V4/V6/V11 определениям. Граф строится до EUR-фильтра и разбиения; provisional singleton отделён от primary; sealed row records не возвращаются. HMAC domains и формула 5km присутствуют. Эти наблюдения не устраняют findings.

Реальная схема, полнота поиска по R8 и достаточность приватности — **UNVERIFIED**. PostgreSQL, Docker, реальные строки/экспорт, обучение и открытие holdout — **NOT RUN**.

Следующий gate: исправить EV-001…005, добавить воспроизводящие synthetic regressions, заморозить новый manifest и передать свежему независимому reviewer. После принятия офлайн-пакета — точный runtime/isolation contract и предусмотренный grant. Пороговые значения и политики пакета остаются предложениями; данный review не создаёт дополнительных owner approvals для обычных исправлений.
