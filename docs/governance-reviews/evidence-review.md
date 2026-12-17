**Независимый evidence review — Session D, 30 октября 2026, Europe/Bucharest**

Идентичность snapshot, границы миграции и результаты безопасных governance-проверок подтверждены независимо. Изменений production-файлов относительно input snapshot не обнаружено.

**MGOV-6 остаётся BLOCKED:** smoke возвращает **exit 2 / NOT CONFIGURED**, изолированного end-to-end выполнения нет. Выполнение продуктовых требований не подтверждено. Окончательная миграционная приёмка в этой проверке не выполнялась.

Прочитаны Session D, конфигурация evidence_verifier, handoff, manifests, writer-checks, канонические документы, owner sources, assessment/review, проверяемые скрипты, тесты и связанные исходники. Применены skills requirements-reconstruction и smoke-verification. Дочерние агенты не использовались.

**1. Snapshot и Git provenance**

Контрольные замеры: `2026-10-30T07:26:54 UTC` и `07:30:59 UTC`, то есть `09:26:54–09:30:59 Europe/Bucharest`.

| Параметр | Независимо установленный результат |
|---|---|
| Workspace | `D:/project/scrapping-999` |
| Branch | `master` |
| HEAD | `623f3d494d864e529a3f032c93646ecfe3ef37e5` |
| Доступная история | Один commit |
| Modified tracked | 51 |
| Untracked, `--untracked-files=all` | 168 |
| Staged changes | Нет |
| `core.hooksPath` | Не задан; `git config --get` возвращает exit 1 без вывода |
| `.codex/config.toml` | Отсутствует |
| Input manifest | 333 файла |
| Текущее non-ignored дерево | 354 файла |
| Final manifest | 353 файла, исключает только самого себя |

Manifest пересчитан собственным Python-кодом, независимо от project scope-checker: уникальные существующие пути из `git ls-files --cached --others --exclude-standard -z`, сортировка Python, SHA-256 байтов файлов, итоговые записи `path + NUL + lowercase SHA256 + LF`.

| Идентификатор | SHA-256 |
|---|---|
| Input manifest, пересчитанный digest | `88bb0c3423c9b036033d38acf2091b85925c4c700cde0edeaba2556782476719` |
| Нормализованный assessment-review snapshot, 332 файла | `8089c1aedc456066a83680c9542e3c1a01d52f5f385334b5fba77e26c7c3bae0` |
| Текущий final manifest, 353 файла | `14fae5e747a5305eef825b11af1f49a2eac87d2b2c733f6533121eb9b5419ed2` |
| Сам файл final-snapshot.json | `8253ea05b9bd53c3ef2a14986881ab17951337fed14570497b6ca3d3c269ef67` |

Текущий набор путей и все хеши **точно совпали** с [final-snapshot.json](/D:/project/scrapping-999/docs/evidence/migration-2026-10-30/final-snapshot.json). Повторный scope-check после тестов также прошёл.

Связь с assessment review воспроизведена: исключение архивного review из input manifest и подстановка его хеша для активного review дают ровно 332 файла и записанный reviewer digest `8089c1ae…c3bae0`. Хеши owner source, owner matrix, assessment и migration plan совпали с baseline.

Относительно [input-snapshot.json](/D:/project/scrapping-999/docs/evidence/migration-2026-10-30/input-snapshot.json):

- Изменены только `AGENTS.md`, `README.md`, `docs/README.md`.
- Исходные части этих документов сохранены; добавления проверены с нормализацией LF/CRLF.
- Добавлен 21 файл, включая final manifest. Scope-checker сообщает 20, поскольку исключает final manifest из собственного подсчёта.
- Удалённых файлов нет.
- Все 204 входных файла под `backend/`, `frontend/`, `ml/` сохранили хеши; новых файлов в этих каталогах миграция не добавила.
- Существующие `.agents/`, `.codex/agents/`, kit и owner/assessment sources сохранены.
- `docs/codex-collaboration.md` byte-identical `governance-migration-kit/COLLABORATION_POLICY.md`.

Следовательно, многочисленные production-изменения относительно HEAD действительно уже присутствуют во входном snapshot. Проверка подтверждает сохранение их содержимого во время миграции; она не удостоверяет историю действий, не отражённых в сохранённых артефактах.

**2. Verified и unverified claims**

| Claim | Результат проверки |
|---|---|
| Final snapshot актуален | **VERIFIED** — полный набор путей и digest совпали |
| Миграция ограничена governance scope | **VERIFIED** относительно input snapshot |
| Исходные sorting rules сохранены | **VERIFIED** |
| 8 skills / 11 roles соответствуют kit | **VERIFIED** — текущие dry-runs: все SAME |
| Inventory содержит 47 ID | **VERIFIED** — 12 REQ, 4 NFR, 26 OWN, 5 TECH |
| ID сохранены из assessment/matrix | **VERIFIED** — exact membership, без потерь и дублей |
| Каждый ID имеет SC и primary milestone | **VERIFIED** — 10 SC; распределение P-01: 22, P-02: 7, P-03: 12, P-04: 6 |
| Критерии OWN перенесены из matrix | **VERIFIED** |
| Критерии acceptance совпадают с requirements | **VERIFIED** для всех 47 detail entries |
| OP-01…OP-10 перенесены дословно | **VERIFIED** для основной таблицы OPEN в specification |
| Все acceptance entries имеют «Неподтверждено» | **VERIFIED** |
| Продуктовые требования выполнены | **UNVERIFIED** |
| Smoke пройден | **Не подтверждено: NOT CONFIGURED, exit 2** |
| Подлинность и полнота исходного owner chat | **UNVERIFIED** — доступна структурированная transcription |
| Все исторические действия writer выполнены именно в указанной последовательности | **UNVERIFIED** — JSON является сохранённым отчётом writer; текущие повторы подтверждают воспроизводимые результаты |

Проверены 507 относительных Markdown-ссылок в основных документах и sources: отсутствующих целей не найдено. Это проверка существования путей, а не доказательство содержания каждого acceptance claim.

**3. Requirements и обоснованность acceptance**

| Группа | Что подтверждено | Что остаётся неподтверждённым |
|---|---|---|
| REQ-001…012 | Сохранение legacy IDs, provenance, SC/milestone связей и критериев | Полное актуальное behavioral выполнение |
| NFR-001…004 | Требования limiter/privacy/non-destructive cleaning/sorting сохранены | Совокупный runtime budget, privacy regression, полный table/UI audit |
| OWN-001…026 | Перенос текущего owner intent и критериев из U/F и matrix | Полный публичный ML flow, coverage, confidence, admin publication, эксплуатационные контракты |
| TECH-01…05 | Сохранены как DERIVED proposals | Принятие конкретной стратегии и её executed evidence |

Статус **«Неподтверждено» для всех 47 записей обоснован** имеющимся evidence. Он не скрывает выявленные статические gaps: они раскрыты отдельно. Ни один product PASS из существования кода или governance tests не выведен. Процент готовности продукта не вычисляется.

Сохранены существенные решения и границы:

- Asking price, вся Молдова, apartments/houses, sale/daily/monthly.
- Fixed ±5% как диапазон отображения и классификации; confidence и accuracy рассматриваются отдельно.
- F13 заменяет U14; месячный retention не считается текущим owner policy.
- Три месяца остаются кандидатом train window; 3/24h — текущие implementation constants.
- First404/снятые исключаются из пользовательских аналогов; это не общий запрет historical training.
- Quality → new data → schedule, обязательные тесты перед заменой и отдельная публикация администратором.
- OP-10 остаётся OPEN; P-01…04 — предложения, без разрешения начать продуктовую работу.

Обнаружена одна локальная неоднозначность о статусе численного HTTP budget — EV-005 ниже.

**4. Реально выполненные независимые команды**

Cwd всех команд: `D:/project/scrapping-999`. Python: `D:/Miniconda3/python.exe`, версия **3.14.7**. После первоначальной ошибки conda startup profile использовался PowerShell с `login=false`.

Для двух governance test suites использовались process-local настройки:

```powershell
$env:PYTHONIOENCODING='utf-8'
$env:TEMP='D:\project\scrapping-999\runtime\governance-test-tmp'
$env:TMP=$env:TEMP
```

| Команда | Exit | Наблюдаемый результат |
|---|---:|---|
| `git rev-parse HEAD` | 0 | HEAD совпадает с baseline |
| `git branch --show-current` | 0 | `master` |
| `git rev-list --count HEAD` | 0 | `1` |
| `git status --short` / `git status --porcelain=v1 --untracked-files=all` | 0 | Dirty tree, указанные выше counts |
| `git diff --cached --name-only` | 0 | Пусто |
| `git config --get core.hooksPath` | 1 | Значение отсутствует |
| `& D:/Miniconda3/python.exe -B --version` | 0 | Python 3.14.7 |
| `& D:/Miniconda3/python.exe -B scripts/update_progress_artifacts.py --check` | 0 | `Governance consistency PASS: 47 requirements` |
| `& D:/Miniconda3/python.exe -B scripts/check_migration_scope.py` | 0 | 47 IDs, 10 SC, 3 modified existing, 20 added; no product drift |
| `& D:/Miniconda3/python.exe -B -m unittest discover -s scripts/tests -v` | 0 | **11 tests, 0 failures/errors/skips**, 0.036 s |
| `& D:/Miniconda3/python.exe -X utf8 -B -m unittest discover -s governance-migration-kit/tests -v` | 0 | **17 tests, 0 failures/errors/skips**, 0.089 s |
| `& D:/Miniconda3/python.exe -B -m unittest discover -s ml/geo -p test_import_osm_pois.py -v` | 0 | **2 discovered: 1 PASS, 1 SKIP**, 0.001 s |
| `& D:/Miniconda3/python.exe -B governance-migration-kit/scripts/install_skills.py --repo .` | 0 | 8 SAME, dry-run |
| `& D:/Miniconda3/python.exe -B governance-migration-kit/scripts/install_agents.py --repo .` | 0 | 11 SAME, dry-run |

Portable smoke исполнен с явным сохранением process exit:

```powershell
& D:/Miniconda3/python.exe -B scripts/smoke.py
$smokeExit = $LASTEXITCODE
Write-Output "SMOKE_PROCESS_EXIT=$smokeExit"
exit $smokeExit
```

Получено:

```text
SMOKE NOT CONFIGURED: disposable DB / fixture HTTP / independent cleanup isolation not verified (AR-001).
SMOKE_PROCESS_EXIT=2
```

**Exit 2 подтверждён. Это успешное воспроизведение fail-closed placeholder, но не SMOKE PASS.**

Дополнительно read-only Python через stdin пересчитал manifests, review bridge, source hashes, ID/status/criterion crosswalk, OP register, относительные ссылки и Surefire XML. Все эти команды завершились exit 0.

`--write-summary`, `--write-manifest` и installer `--apply` против настоящего репозитория **не запускались**. Unit tests использовали только временные fixture directories; после выполнения temp-каталог пуст. Финальный scope-check подтвердил неизменность проверяемого дерева.

**5. Проверка сохранённых попыток writer**

В [writer-checks.json](/D:/project/scrapping-999/docs/evidence/migration-2026-10-30/writer-checks.json) содержатся 15 records за `2026-10-29 22:31:27–22:32:31 UTC`, то есть уже 30 октября по Europe/Bucharest.

Успешные результаты validator, project/kit tests, installer dry-runs, Python version, offline classifier и portable placeholder воспроизведены выше. Историческая запись `--write-summary`, exit 0, проверена по сохранённому output и текущей согласованности summary; повторная запись не выполнялась.

Неуспешные попытки сохранены и не превращены в PASS:

| Попытка writer | Сохранённый результат | Интерпретация |
|---|---|---|
| Project tests без workspace TEMP | Exit 1; `Ran 11 tests`, `FAILED (errors=22)`, WinError 5 | **ERROR** окружения/fixture cleanup; не product failure |
| Kit tests без workspace TEMP | Exit 1, WinError 5; output усечён | **ERROR**; полный итоговый breakdown из сохранённого текста не восстановить |
| Kit с workspace TEMP, без `-X utf8` | Exit 1; 17 tests, 2 failures, 3 errors | **FAIL/ERROR** locale-dependent fixtures |
| Kit с TEMP и `-X utf8` | Exit 0, 17 tests OK | Отдельная успешная попытка; текущим повтором подтверждена |
| `powershell.exe -NoProfile -File scripts/smoke.ps1` | Exit 1, execution policy denied | **ERROR до исполнения adapter** |
| Git bash `--noprofile --norc scripts/smoke.sh` | Exit 1, NtCreateDirectoryObject access denied | **ERROR до исполнения adapter** |
| Первый прямой вызов `smoke.py` | Wrapper exit 1, output NOT CONFIGURED | Не доказательство process exit 1 |
| Повтор с capture/echo/exit | Exit 2, `SMOKE_PROCESS_EXIT=2` | **NOT CONFIGURED**, подтверждено текущим повтором |

Shell failures повторно не провоцировались; политики и sandbox не менялись. Первые длинные error outputs действительно усечены и явно помечены в JSON. Поэтому их нельзя считать полными raw logs.

Команда записи final manifest и её результат находятся в самом final manifest, отдельно от 15 records writer-checks. Её исторический вызов удостоверяется сохранённым артефактом; текущий read-only replay результата прошёл.

**6. Governance tests, kit tests и product evidence**

- **11 project governance tests** проверяют установленный project validator: namespaces, membership, duplicates, statuses, summary и отказ от записи повреждённых fixtures. Они не доказывают выполнение требований продукта.
- **17 kit tests** проверяют kit workflow/templates/agent installer и kit validator. Они не заменяют тесты установленного project validator или продукта. Выводы `COPY`, `CONFLICT`, `Installed` в этих тестах относятся к временным fixtures.
- **Offline OSM test** проверил только categories. Чтение nodes/area из OSM fixture пропущено из-за отсутствия `osmium`.
- Maven/PostgreSQL integration, frontend build/browser, API, live/manual smoke, training и deployment в этой проверке — **NOT RUN**.

Существующие ignored Surefire reports распарсены независимо:

| Параметр | Результат |
|---|---|
| XML | 21 |
| Tests | 70 |
| Failures | 1 |
| Errors / skipped | 0 / 0 |
| Failure | `ManualCatalogSmokeTest.publicCatalogPagesOneAndTwoAreAccessibleAndDistinct` |
| XML manifest по именам файлов | `073f560df5d065b796c0f887cc6f2011e179b806318c85020a1706e4e1fd70e7` |

Digest совпадает с assessment review. Suite timestamps, связывающих результаты с текущим snapshot, отсутствуют. Это **смешанный исторический каталог с failure**, а не текущий product PASS и не доказательство текущего regression failure.

**7. Findings EV-\***

**EV-001 — HIGH, BLOCKER: обязательный isolated smoke отсутствует**

- **Evidence:** [smoke.py:5](/D:/project/scrapping-999/scripts/smoke.py:5), независимый exit 2; [testing.md:43](/D:/project/scrapping-999/docs/testing.md:43); [migration plan, MGOV-6](/D:/project/scrapping-999/docs/brownfield-migration-plan.md).
- **Вывод:** MGOV-6 требует реально выполненного адаптированного smoke. Placeholder этот gate не закрывает. Handoff описывает ограничение корректно.
- **Correction:** в отдельно разрешённом scope подготовить и независимо проверить disposable DB/fixture HTTP/cleanup isolation до backend startup, затем исполнить critical path с результатами и skips. До этого сохранить BLOCKED.

**EV-002 — MEDIUM, известный технический gap: retention конфликтует с F13; cleanup isolation не доказана**

- **Evidence:** [DiscoveryObservationService.java:19](/D:/project/scrapping-999/backend/src/main/java/com/project/scrapping999/discovery/DiscoveryObservationService.java:19) — самостоятельный Service; `page()` применяет cutoff; [строка 101](/D:/project/scrapping-999/backend/src/main/java/com/project/scrapping999/discovery/DiscoveryObservationService.java:101) — отдельный Scheduled cleanup с DELETE; [application.yml:31](/D:/project/scrapping-999/backend/src/main/resources/application.yml:31) — default 30 дней. Условие schedule.enabled относится к ScrapingSchedule.
- **Вывод:** AR-001 сохранён по существу. Фактическая очистка действующей БД не проверялась. Отключение scraping schedule не является доказательством безопасности smoke.
- **Correction:** сохранить OWN-023 неподтверждённым; отдельно разрешить согласование retention contract/исключения либо исправление поведения. Cleanup проверять только на доказанно disposable fixtures.
- **Блокирует:** backend smoke до изоляции и acceptance соответствующего retention contract. Документальный перенос gap выполнен.

**EV-003 — MEDIUM, известный product evidence gap: active-only SALE не подтверждает historical/rental training**

- **Evidence:** [DatasetProfileService.java:27](/D:/project/scrapping-999/backend/src/main/java/com/project/scrapping999/data/DatasetProfileService.java:27) — active SALE predicates; [строка 81](/D:/project/scrapping-999/backend/src/main/java/com/project/scrapping999/data/DatasetProfileService.java:81) — historicalReplayAvailable=false; `generate()` → `captureExamples()` → INSERT с TRAINING_WHERE, строки 105/109/218.
- **Вывод:** новые frozen examples исключают suspected/inactive независимо от возраста; этот path не доказывает daily/monthly datasets, historical replay или leakage safety.
- **Correction:** после решения OP-03 отдельно проверить historical admission/boundaries, rental coverage, frozen composition и leakage. До этого OWN-002/015/018 остаются неподтверждёнными.
- **Блокирует:** соответствующую продуктовую приёмку; работающая модель не требуется для подтверждения самого документального переноса AR-002.

**EV-004 — LOW, coverage gap: OSM fixture test пропущен**

- **Evidence:** [test_import_osm_pois.py:15](/D:/project/scrapping-999/ml/geo/test_import_osm_pois.py:15); текущий результат — 1 PASS / 1 SKIP, причина `osmium` unavailable.
- **Вывод:** exit 0 всего test process не означает прохождение OSM parser fixture или целого REQ-010.
- **Correction:** при отдельно разрешённой проверке выполнить существующий fixture test в подходящем окружении и сохранить его identity/result. До этого учитывать SKIP; статус REQ-010 не повышать.

**EV-005 — LOW, новая документальная неоднозначность: численный HTTP budget одновременно OPEN и установлен**

- **Evidence:** [requirements.md:158](/D:/project/scrapping-999/requirements.md:158) в поле Source сохраняет «численный budget OPEN D01», тогда как [строка 162](/D:/project/scrapping-999/requirements.md:162) и OWN-025 устанавливают ceiling 200/min по U18.
- **Вывод:** Acceptance сформулирован правильно; историческая пометка Source недостаточно явно отделена от текущего решения.
- **Correction:** квалифицировать OPEN как историческое состояние исходной assessment-таблицы до U18. Не менять immutable assessment, установленный ceiling или требование runtime evidence.

Исправления в этой сессии не выполнялись.

**8. Blockers и границы передачи**

Остаются:

1. **MGOV-6:** отсутствует executed isolated smoke; cleanup isolation не доказана.
2. **MGOV-4 / OP-10:** формальный product milestone и порядок не приняты. P-* не разрешены к старту.
3. **MGOV-9:** требуется новый независимый migration_reviewer; этот отчёт его verdict не заменяет.
4. **Product acceptance:** свежего полного Java/PostgreSQL/UI/API/model evidence нет; все 47 статусов остаются неподтверждёнными.
5. EV-005 требует небольшой документальной коррекции с последующей проверкой изменённого snapshot.

Ослабления обязательных gates в проверенных документах не обнаружено. `READY_FOR_INDEPENDENT_REVIEW` используется как статус передачи артефактов; baseline остаётся непринятой.

Проверяемые файлы, summary и manifests не изменены. Backend, БД, live HTTP, training и deployment не запускались. Commit/push/hooks не выполнялись. Отчёт возвращён только в чат; файлы evidence-review.md и migration-review.md не создавались.