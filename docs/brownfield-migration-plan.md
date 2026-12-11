# Brownfield migration plan — проект плана, не исполнение

> Дополнение 2026-10-29: [решения владельца](owner-requirements.ru.md) и [черновик матрицы](owner-requirements-matrix.md) уточняют целевой продукт. Основной план ниже сохранён как версия 2026-10-28; текущие поправки к MGOV и OPEN приведены в конце. Это подготовка к assessment review, не выполненная миграция.

Дата: 2026-10-28, Europe/Bucharest. Роль: ASSESSOR, BROWNFIELD.
Основание: [assessment](brownfield-assessment.md). Branch `master`, HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5` + входное dirty tree (51 modified / 45 untracked entries).

**Статус всех MGOV-0…MGOV-9: PROPOSED / NOT STARTED.** Создание этого плана не утверждает goal, scope, product requirements или migration baseline. Разрешены сейчас только assessment и этот план. Следующий шаг — независимый assessment review в новом контексте по [Session B](../governance-migration-kit/prompts/SESSIONS/02_ASSESSMENT_REVIEWER.md).

## Общие ограничения и порядок

1. Не начинать миграцию до независимого `APPROVE`. `APPROVE_WITH_CORRECTIONS`, `REJECT` и `INSUFFICIENT_EVIDENCE` не разрешают переход. Исправления — отдельный writer по findings и новый reviewer.
2. Reviewer возвращает вердикт в чат; уполномоченный writer сохраняет его дословно в `docs/governance-reviews/assessment-review.md`. ASSESSOR сейчас этот файл не создаёт.
3. Owner decisions O01–O08 приведены в assessment. Независимый APPROVE не заменяет утверждение владельцем неясных goal/scope. Разногласия не превращать в принятое решение.
4. Разделять происхождение: HEAD intent, WT реализация, исторические reports и будущие гипотезы. Новые документы заполнять реальными источниками, не placeholder kit.
5. Сохранить все пользовательские изменения и AGENTS sorting rules. Ни reset/stash/commit/push, ни перенос dirty changes, ни перезапись файлов без отдельного основания. Git commit не является требованием этой миграции.
6. Во время миграции менять только согласованный governance набор. D01–D06 фиксировать как divergences; изменения production кода/конфигов — отдельно разрешённая продуктовая работа.
7. Никаких live source jobs, production migrations/deployments, OSM import/rebuild, full training или долгих сборов в проверках governance. Миграция не исправляет приложение автоматически.
8. Стабильная цепочка: Goal → SC → REQ/NFR → milestone → implementation → executed test → run evidence → independent verdict. Статический валидатор не подтверждает семантическое выполнение.

Предлагаемые governance paths ниже — будущие назначения, не существующие/принятые документы. Kit хранить как источник до завершения baseline; его удаление не входит в план.

## MGOV-0 — Сохранить и идентифицировать baseline

**Зачем:** HEAD не включает новые V12–V19 и значительную часть фактической реализации; review по одному SHA будет неверным.

**Affected files (позже):** `docs/governance-reviews/assessment-review.md` (дословный ответ reviewer), `docs/governance-baseline.md` (новый manifest/решения). Existing product files — только чтение. Assessment/plan менять лишь по конкретным review findings.

**Работа:**

- Повторить branch/HEAD/status; сопоставить с приложениями A/B assessment.
- Сохранить manifest с точными путями/хешами tracked и untracked файлов, diff и условиями чтения ignored evidence в согласованном месте. Не копировать .env, контакты, БД dump или сырой HTML в Git.
- Определить, какой snapshot проверяется: исходный dirty baseline плюс разрешённые governance additions; последующие изменения продукта инвалидируют затронутые claims.
- Задокументировать факт существующей установки 11 .codex ролей до assessment. Не считать их появление результатом новой миграции.
- Сохранить исторические reports как historical; для будущих результатов использовать отдельные run IDs/manifest без перезаписи старых.

**Safe checks:** read-only Git/status/hash checks; проверка путей/объёма без restore БД, без старта backend. Сверить review snapshot и дату.
**Exit Gate:** независимый assessment APPROVE записан дословно, baseline однозначно воспроизводим/доступен reviewer; перечень unresolved owner decisions сохранён; никаких утраченных пользовательских изменений.
**Риски:** ignored reports не переносятся с Git; полный snapshot может содержать секреты; новые изменения во время review. При несовпадении — новый audit затронутой области, не старый PASS.

## MGOV-1 — Восстановить и принять goals

**Affected files:** новый `PROJECT_GOALS.md`, ссылки в `docs/governance-baseline.md`; исходные README/PROJECT_OVERVIEW/phase-3 не заменять.

**Работа:** перенести только подтверждаемые intent и ограничения S01/S02; отделить реконструкцию от исходного авторского ТЗ. Зафиксировать SC-001…SC-005 как кандидаты до owner acceptance. Отразить отсутствие автора/approval chain, дополнить при получении исходного brief. Сохранить Moldova apartments/houses research scope; Estate Pulse, serving и extension оставить предложениями. Количественные quality/SLA/ML показатели не придумывать.

**Safe checks:** source links + `git show HEAD:README.md`; review provenance каждого goal/SC/out-of-scope; сверка с owner decisions O01/O02/O05.
**Exit Gate:** владелец подтвердил исходную/эффективную цель и границы либо предоставлены подлинные ранее принятые основания; нерешённые пункты явно OPEN и не записаны в обязательства. Reviewer не подменяет владельца.
**Риски:** реализация становится «ТЗ» задним числом; гипотезы S07 превращаются в product commitments.

## MGOV-2 — Requirements inventory с provenance

**Affected files:** новый `requirements.md`; `PROJECT_GOALS.md` при разрешённых уточнениях; реальное решение владельца — отдельная ссылка/запись, не вымышленный approval.

**Работа:** разобрать candidate REQ-001…012/NFR-001…004 из assessment, проверить полноту по исходным документам и API. Каждому ID дать origin/source/revision, SC, наблюдаемую acceptance, исключения и неизвестные. Окончательно согласовать HTTP budget (O03), rental/UNKNOWN/404 policy (O04), scope WT и quality gates (O02/O06). Значения 40/100/200 не выбирать молча; as-of replay не обозначать выполненным.

**Safe checks:** уникальность IDs, source links, отсутствие TODO/example requirements, двусторонняя трассировка SC↔REQ. Статический поиск route/API/enum/schema; не вызывать endpoints.
**Exit Gate:** инвентарь проверен и принят в пределах authority; каждый unresolved пункт явно OPEN, не «Выполнено»; scope не расширен шаблоном.
**Риски:** неполный инвентарь при отсутствии авторского ТЗ, смешение фичей и ограничений; denominator готовности пока не надёжен.

## MGOV-3 — Current vs Target specification

**Affected files:** новый `specification.md`; ссылки в существующих `docs/README.md`, `docs/architecture.md` только аккуратным дополнением при необходимости. Несогласованные product docs пока сохранить с divergence notice, а не переписывать под догадку.

**Работа:** описать фактические entrypoints, queue/job ownership/transactions, migrations V1–V19, external boundaries, price/availability/dataset contracts и versioning. Применённую DB schema отделить от найденных SQL. Отдельно записать target по утверждённым requirements; исторический as-of, benchmark и production serving не смешивать с текущим state. Внести D01–D06 и их решения/статусы.

**Safe checks:** read-only cross-check controller→service→SQL→migration→fixtures; сравнить defaults application.yml/Compose/constructor. Указать сетевые и записывающие операции; backend не запускать.
**Exit Gate:** для каждого current claim есть путь/revision; target связан с REQ; ограничения, ошибки и destructive/rebuild operations видны; неразрешённый drift не спрятан.
**Риски:** схема в runtime отличается от файлов; static inspection не доказывает безопасность/эксплуатацию.

## MGOV-4 — Historical/current/future milestone map

**Affected files:** новый `implementation-plan.md`.

**Работа:** сохранить H-CATALOG/H-DETAIL/H-RESEARCH как историческую реконструкцию без ретроспективного COMPLETE. Владелец определяет текущий product milestone (O05); при недостатке данных — OPEN, а governance baseline описывается отдельно. Future as-of→dataset validation→benchmark→shadow/serving — только из S06 и принятых решений. S07 не становится автоматической roadmap.

Для каждого нового controlled milestone записать цель, REQ/SC, in/out scope, deliverables, acceptance, safe/expensive verification, required evidence, Exit Gate, независимый review и условия остановки.

**Safe checks:** каждый обязательный REQ связан с этапом; нет fictional historical gates; baseline MGOV не выдан за завершение продукта.
**Exit Gate:** owner подтвердил границу текущего milestone; исторические evidence gaps сохранены; future stages не запущены. Нельзя закрывать новый product milestone без реальных тестов и независимого PASS.
**Риски:** названия H/C/F из assessment могут ошибочно принять за старые официальные IDs; явно отметить, что это предложенные labels.

## MGOV-5 — Evidence-based acceptance

**Affected files:** новый `docs/acceptance.md`; при необходимости `docs/evidence/README.md` как формат run manifest, без лишнего копирования чувствительных артефактов.

**Работа:** связать каждый принятый REQ/NFR с milestone, implementation, тестом, run ID, snapshot hash, командой, окружением, executed/skipped, result и reviewer. Статусы: «Выполнено» только при достаточном свежем evidence и gate; «Частично» — с доказанной выполненной частью; «Неподтверждено» — при недостатке evidence; «Не выполнено» — если отсутствие установлено; «Неприменимо» — с согласованным основанием.

Старые 70 тестов/1 failure — mixed artifacts, не PASS текущего дерева. Python 1 PASS/1 SKIP — узкое evidence classifier, не OSM pipeline. Для неподтверждённого статуса указывать конкретный пробел.

**Safe checks:** ссылочная целостность ID/evidence, раздельный учёт skips, отсутствие двойного счёта/фиктивного N/A; не вычислять процент до принятого inventory.
**Exit Gate:** ни один fulfilled claim не опирается только на README/код/старый отчёт; summary механически соответствует матрице, семантика остаётся предметом независимого review.
**Риски:** проценты создают ложную уверенность, старые reports не связаны с текущим snapshot.

## MGOV-6 — Testing policy, validator и безопасный smoke

**Affected files:** новые `docs/testing.md`, `scripts/update_progress_artifacts.py`, `scripts/smoke.sh` и/или `scripts/smoke.ps1` для Windows; локальные тесты валидатора под `scripts/tests/`; sanitized run manifests под `docs/evidence/` по необходимости. Backend/frontend test sources здесь не менять.

**Работа:**

- Адаптировать kit validator к реальным принятому inventory/status/milestone форматам. Не выдавать синтаксические проверки за semantic PASS.
- Разделить offline Java unit/fixture, Docker/PostgreSQL integration, frontend typecheck/build, UI/API smoke и manual live tests. Составить точный список запуска, проверить зависимости и отсутствие внешних вызовов.
- Изолированный smoke — disposable DB, fixture HTTP, выключены schedule/startup, ограниченные ресурсы. Нельзя по умолчанию использовать локальную исследовательскую БД или credentials .env.
- Обязательно покрыть ingestion idempotency, sale/rental transitions, 404 spaced confirmations/restoration, source-vs-FX price events, frozen dataset, recovery ownership, checkpoint handling, server sort/pagination/NULL и keyboard table controls. Если существующего теста нет, зафиксировать gap в acceptance; создание продуктовых regression tests — отдельная продуктовая задача.
- Manual smoke profile включает SampleAudit/live обращения: не использовать его в универсальном безопасном smoke.
- Пока smoke не адаптирован, явный NOT CONFIGURED с nonzero code (например 2); отсутствие JDK/Docker/osmium — SKIP/UNAVAILABLE, не PASS.

**Предлагаемые safe checks после реализации и проверки скриптов:**

```text
python scripts/update_progress_artifacts.py --write-summary
python scripts/update_progress_artifacts.py --check
python -B -m unittest discover governance-migration-kit/tests -v
python -B -m unittest discover -s ml/geo -p test_import_osm_pois.py -v
bash scripts/smoke.sh  # либо проверенный PowerShell adapter
```

В Windows использовать рабочий interpreter `D:\Miniconda3\python.exe`, если `python` остаётся Store alias. Первые команды выше сейчас не запускались: project validator/smoke отсутствуют. Проверка kit не является product validation. Перед запуском smoke сначала прочитать его фактический код/конфигурацию.

**Exit Gate:** validator PASS на реальных docs; адаптированный smoke реально выполнен в изолированной среде с записанным результатом и без внешнего сбора. Обязательные проверки не пропущены; неисполненные остаются blocking/OPEN, кроме явно принятого N/A. Независимый verifier видит run snapshot и skip totals.
**Риски:** Testcontainers disabledWithoutDocker скрывает интеграционные gaps; build пишет артефакты, может скачать зависимости; startup применяет Flyway. Нельзя объявить baseline READY только потому, что validator прошёл.

## MGOV-7 — State и changelog из фактов

**Affected files:** новые `PROJECT_STATE.md`, `CHANGELOG.md`; точечные ссылки в README/docs index после согласованной миграции.

**Работа:** отразить original/current goal, baseline snapshot, current milestone/OPEN, подтверждённые части реализации, blockers, решения, latest verification, next action/do-not-start. В CHANGELOG записать действительные governance additions и даты, отдельно от реконструкции исторических фаз; не датировать прежние работы выдуманными релизами. D01–D06 и непринятые требования должны быть видны.

**Safe checks:** state↔plan↔acceptance согласованы; timestamp/revision/result не перенесены из старого run; CHANGELOG не приписывает этой миграции production features.
**Exit Gate:** state не утверждает полный исходный goal, принятую baseline или завершённые milestones без evidence; next step соответствует реальному gate.
**Риски:** PROJECT_STATE становится пересказом README с неподтверждённым «implemented».

## MGOV-8 — Skills и automation без перезаписи

**Affected files:** `AGENTS.md` (только merge addendum), новая `docs/codex-collaboration.md`, `.agents/skills/*` только после dry-run/conflict review; `.codex/agents/*.toml` — сохранить текущие; `.codex/config.toml` — только при реальной необходимости и отдельном обосновании; hooks необязательны.

**Работа:** сохранить оригинальные table rules; скопировать реальную collaboration policy с manual fallback; сверить уже установленные роли, не устанавливать заново без необходимости. Проверить `install_skills.py` и выполнить dry-run до apply в разрешённой migration сессии. При конфликте не затирать файл, подготовить merge. Manual sessions остаются корректными; нельзя имитировать loaded named runtime. Автоматизация проверяет IDs/status consistency, но не закрывает milestone.

**Safe checks (позже):** `python governance-migration-kit/scripts/install_skills.py --repo .` без apply; сравнение existing/new files, TOML parsing, обязательный просмотр installer/skill инструкций и diff. После согласованной установки — повтор dry-run/idempotency.
**Exit Gate:** исходные AGENTS правила сохранены; установки conflict-free; роли writers/reviewers разведены; skills не объявлены reviewer identity. core.hooksPath не изменён автоматически.
**Риски:** существующие TOML/будущие skills могут конфликтовать; hook блокирует работу; ограничение sandbox не повод обходить approvals. Опциональный pre-commit — только отдельное согласие после accepted baseline; его отсутствие не следует считать product failure.

## MGOV-9 — Independent verification, review и handoff

**Affected files:** `docs/governance-reviews/evidence-review.md`, `docs/governance-reviews/migration-review.md` (writer сохраняет ответы дословно); финальные state/acceptance/baseline ссылки и согласованные corrections. Не менять код под видом fixes.

**Работа:** остановить writer; предоставить verifier/reviewer тот же точный snapshot, исходные требования и пути, а не только вывод автора. Новые независимые Codex-чаты по [Session D](../governance-migration-kit/prompts/SESSIONS/04_EVIDENCE_VERIFIER.md) и [Session E](../governance-migration-kit/prompts/SESSIONS/05_MIGRATION_REVIEWER.md), по возможности read-only sandbox. Verifier проверяет результаты и claims; reviewer сам читает источники и даёт verdict. После corrections — новый reviewer; изменение reviewed product snapshot требует перепроверки затронутых conclusions.

**Safe checks:** final status/hash comparison, scope diff, ссылки reviewer findings→corrections→new review; фактические test/validator/smoke результаты.
**Exit Gate:** evidence соответствует snapshot; независимый migration PASS и обязательные gates исполнены; unresolved blocking findings отсутствуют; goals/scope имеют реальное owner основание. PASS_WITH_FINDINGS не равен чистому PASS: только явно принятые nonblocking findings с follow-up и основаниями координатора допускаются политикой; иначе остановка. FAIL/INSUFFICIENT_EVIDENCE не продвигают baseline.
**Риски:** самоодобрение, stale review, fabricated verdict, замена product approval процедурным PASS.

Результат стадии — принятая governance baseline, а не разрешение на deploy/push, массовый сбор или следующий product milestone. Следующий milestone требует отдельного разрешённого scope и независимого milestone review.

## Owner decisions / последовательность разблокировки

- До утверждения целей и inventory: O01 исходный intent, O02 scope WT, O03 budget, O04 rental/availability.
- До controlled product plan: O05 текущий milestone и приоритет, O06 критерии успеха.
- До доказательства baseline: O07 стабильный snapshot, переносимость sanitized evidence, изолированная тестовая среда.
- O08 commercial/public scope остаётся за границей research baseline, пока владелец не изменит scope.

Отсутствие авторского ТЗ не мешает создать и независимо проверить этот assessment. Оно мешает выдавать реконструированный goal за принятое владельцем первоначальное ТЗ. Неизвестные показатели и старые milestones сохранять как OPEN/historical, а не восстанавливать догадкой.

## Handoff из текущей Session A

Созданы только [assessment](brownfield-assessment.md) и этот план. Review, skills/hooks, production изменения, validator/smoke установка и все MGOV стадии **не выполнялись**. Требуется новый независимый review; ASSESSOR на этом останавливается.

**ASSESSMENT READY FOR REVIEW**

## Дополнение 2026-10-29 — входы плана после интервью владельца

Сначала независимый [ASSESSMENT review](assessment-reviewer-prompt.ru.md) проверяет исходники, owner source, draft matrix и оба дополненных документа. Никакой из пунктов MGOV-0…9 ниже этим не признаётся выполненным.

| Стадия | Уточнение к исходному плану |
|---|---|
| MGOV-0 | Review snapshot теперь включает 8 ранее отдельно установленных skills и новые owner/handoff docs. Проверять актуальный dirty tree, не выдавать manifest 2026-10-28 за текущий. Сохранить полную идентификацию snapshot до review |
| MGOV-1 | Текущий goal берётся из owner U/F: публичный ML-оценщик, не только research foundation. Historical Original Goal остаётся отдельно; не требовать повторного подтверждения уже явно отвеченных scope вопросов |
| MGOV-2 | Трассировать OWN-* к принятым SC/REQ/NFR, сохраняя старые IDs и provenance. Все 26 draft OWN имеют Неподтверждено по реализации; TECH-* DERIVED и OP-* OPEN не утверждать от имени владельца |
| MGOV-3 | Текущий research code отделить от target prediction/training/admin/i18n/аналогов. Public web/admin теперь нужны MVP; commercial billing/CRM/plugin не добавлять |
| MGOV-4 | Построить контролируемые product milestones для достижения целевого MVP, включая ML validation и safe public serving, но не начинать их. Их названия/порядок/gates ещё не приняты. Не требовать рабочую модель как условие APPROVE самого assessment |
| MGOV-5 | Покрыть все OWN, включая UX boundaries, language, admin publication и retired-listing exclusion. Fixed ±5% не становится metric threshold. Финальная docs/acceptance.md создаётся только при разрешённой миграции |
| MGOV-6 | Специфицировать ML evaluation/retraining gates: источник labels — asking prices, temporal/group/spatial/leakage checks, independent evidence, confidence validation. Конкретная стратегия/пороги OPEN. Ухудшение→накопление→расписание; publication вручную после тестов |
| MGOV-7 | PROJECT_STATE должен различать реализованный foundation, новый желаемый MVP и непринятую готовность. Отразить F13: месячный retention заменён хранением истории; training age window всё ещё OPEN |
| MGOV-8 | Skills уже установлены отдельной командой владельца; dry-run/сравнение при дальнейшей миграции, не повторный безусловный apply. AGENTS sorting rules и отсутствие автоматического hooksPath сохраняются |
| MGOV-9 | Verifier/reviewer проверяют именно новые target claims и действительный snapshot; reports writer сохраняет дословно, без fabricated approval и старого PASS |

Набор нерешённых решений теперь точно описан OP-01…OP-10 в owner source. O03 численно закрыт, O01/current desired goal и часть scope/404/rental/access вопросов уточнены; старые таблицы O* исторические и не означают, что надо заново спрашивать эти же ответы.

Важные границы: history хранить без выбранного expiry; train window снятых пока не определён, 3 месяца — кандидат; снятые/first404 не пользовательские аналоги; low coverage даёт прогноз с low confidence; final features и confidence calibration ещё надо доказать. Ни один из этих ответов не утверждает фактическую корректность V12–V19.

Владелец разрешил в этой сессии только подготовить запись ответов/матрицу и reviewer handoff. Изменения production code, тестов продукта, deployment, PROJECT_GOALS/requirements/specification/acceptance baseline, валидатора, hooks или migrations не выполняются. После нового независимого APPROVE возможен следующий разрешённый workflow; этот writer не выдаёт собственный verdict.

## Дополнение 2026-10-30 — corrections AR-001/AR-002 к будущим gates

Основание: [assessment review](governance-reviews/assessment-review.md) и статическая сверка источников в [дополнении assessment](brownfield-assessment.md). Уточнения ниже относятся к будущей спецификации; все MGOV остаются PROPOSED / NOT STARTED. Независимый повторный review необходим до перехода к миграции.

**AR-001 → MGOV-3/5/6/7, OWN-023 (F13).** Отразить самостоятельный scheduled cleanup discovery observations в инвентаре фоновых writes: `scraping.schedule.enabled=false` отключает ScrapingSchedule, но не `DiscoveryObservationService.purgeExpiredObservations()`, поскольку scheduling включён на уровне приложения. Текущий default 30 дней ограничивает и API-видимость (`page()`/`retentionCutoff()`), и хранение (DELETE по cutoff). Это установленное расхождение с F13; соответствие или исключение из сохраняемой истории не утверждены. Не превращать default в принятую retention policy.

Будущий smoke — только disposable DB и fixture HTTP; выключенных schedule/startup недостаточно, cleanup нужно учитывать отдельно. До старта backend спецификация smoke должна определить и проверить способ предотвращения непреднамеренной очистки; если cleanup проверяется намеренно, только на disposable fixture data с учётом фактических DELETE. Отдельно проверить API cutoff до физической очистки и результат cleanup. Пока изоляция cleanup не доказана, запуск smoke остаётся blocked; текущая сессия backend/БД не запускает и конфигурацию не меняет. Применение retention к действующей БД остаётся непроверенным.

**AR-002 → MGOV-3/5/6, OWN-002/015/018 (F03/OP-03).** В current→target спецификации явно сохранить факт: SOURCE_WHERE/CLEAN_WHERE/TRAINING_WHERE и metadata DatasetProfileService описывают active-only SALE; `generate()` → `captureExamples()` применяет TRAINING_WHERE при создании frozen rows. Suspected/inactive исключены независимо от возраста; historicalReplayAvailable=false. Хранение истории в БД не доказывает её включение в train; frozen SALE examples не доказывают daily/monthly coverage.

Будущая спецификация dataset gates должна предусмотреть:

- После решения OP-03 — отдельный контракт исторических training examples снятых, начало отсчёта и fixture-проверки внутри/на границе/вне принятого окна. До решения не выбирать окно и не утверждать готовность этого path.
- Раздельные fixture-проверки состава dataset для sale/daily/monthly и подтверждение coverage по OWN-002; наличие rental enums/ingestion недостаточно. Метрики/численные пороги не выбирать в этой коррекции.
- Раздельные правила пользовательских аналогов и train: исключение снятых/first404 из аналогов по OWN-012/016 не означает общий запрет на historical training examples. Допуск suspected в train требует явного контракта, а не вывода из аналогов.
- В связи с OWN-018 — проверяемый состав frozen rows и metadata, воспроизводимость и leakage checks из существующего MGOV-6; сохранение строк в БД и historicalReplayAvailable=false не считать доказательством historical replay или training gate.

Оставшиеся зависимости: OP-03 и связанные OP-01/05/07/08 для соответствующих dataset/model gates; решение о соответствии retention F13/OWN-023 и проверенная изоляция cleanup для будущего smoke. Эти зависимости не требуют выбирать новые числа для повторного ASSESSMENT review. Исправления ограничены документацией; SQL, service/config и product tests не изменяются.



## Owner override 2026-10-30 после MR-001/MR-002 — текущие migration gates

Новое явное [решение владельца](decisions/2026-10-30-governance-boundary.md) принято в root-чате после [migration FAIL](governance-reviews/migration-review.md): «Утверждаю оба пункта: завершаем governance отдельно, оставшиеся продуктовые проверки переносим в первый этап стабилизации». Это последующее изменение authority/gates, не правка исторической версии/assessment как будто решение существовало раньше. Весь предыдущий текст сохранён; для текущего acceptance применимы следующие уточнения.

- **MGOV-4:** owner-confirmed current boundary — только MGOV governance. Формальный product milestone/OP-10 выбирается после accepted baseline; его OPEN больше не блокирует migration acceptance. H-* не становятся COMPLETE; P-* не начаты, полный product scope отдельно разрешается позже.
- **MGOV-6:** migration verification — governance validator/traceability плюс реально выполненный isolated narrow smoke и independent evidence: [actual result](evidence/smoke-20261030T102452Z-49e20c3e/result.json),15safety+2main/0failures/errors/skips, teardown_errors=[], [VERIFIED_NARROW_SMOKE](governance-reviews/fixture-runtime-evidence-review.md). Обязательные sale/rental transitions,404spaced/restoration/network,source-vs-FX,frozen dataset,queue recovery ownership/checkpoints,server sorting/pagination/NULL и keyboard/default/direction controls **перенесены владельцем в первый этап стабилизации**, учёт [P-01](../implementation-plan.md#p-01--первый-этап-стабилизации--data-contracts--reliable-evidence), exact [mapping](testing.md#перенесённый-обязательный-regression--первый-этап-стабилизации). Полный regression не отменён, не N/A, не DONE; он блокирует product release/«Выполнено» соответствующих требований до executed evidence и независимого product gate.
- **MGOV-9:** fresh independent review проверяет owner authority, exact correction snapshot, сохранность requirements/47unconfirmed acceptance, narrow executed evidence и полный перенос обязательств. Writer не закрывает MR-001/MR-002, не ставит migration PASS/COMPLETE. До нового вердикта baseline BLOCKED/pendingreview; старый FAIL неизменён.

ML/confidence thresholds,train age «3месяца»,availability3/24h и OP-01…10 не разрешены этим решением. EV-002retention/F13,EV-003historical/rental,EV-004OSM остаются product gaps. Новые runtime/tests/product implementation/deploy/commit/hooks не входят в этот documentary correction. Текущий executable gate и будущая release dependency описаны в [implementation-plan](../implementation-plan.md) и [testing](testing.md).
