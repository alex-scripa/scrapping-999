# P-01: сортировка и доступность таблиц интерфейса

Status: scoped package verification complete, 2026-11-03. [Independent result review](governance-reviews/p01-ui-table-gr001-result-review.md) verdict PASS_WITH_FINDINGS; its sole postcheck-evidence finding was resolved by [supplemental recheck](governance-reviews/p01-ui-table-gr001-postcheck-rereview.md). P-01 remains IN_PROGRESS and NFR-004 remains unconfirmed. Decision: IN_SCOPE. Основание: P-01 в [implementation plan](../implementation-plan.md), NFR-004 / SC-005 в [requirements](../requirements.md), правила таблиц в корневом `AGENTS.md` и ранее выданное владельцем разрешение продолжать P-01 пакетами.

## Цель и границы

Провести полный аудит существующих data tables в frontend, подтвердить для каждой явные default sort и направление, сортировку по содержательным столбцам, keyboard controls и видимый/доступный индикатор направления. Для серверно-пагинируемых данных подтвердить allowlist и сортировку всего результата на сервере, стабильный tie-break и NULL-last в обоих направлениях. Исправлять только несоответствия этому контракту.

Включить таблицы основных экранов и вложенные таблицы, в том числе объявления, map-cell, collection/jobs/observations, quality, EDA/data intelligence, карточку объявления и admin review; найденные tables без общего `<table>` компонента тоже учитывать. Сортировка уже загруженного полного bounded результата допустима; текущую страницу серверного результата сортировать в браузере нельзя.

Связь требований: NFR-004 / SC-005; проверка также может подтвердить только ограниченные UI/API критерии REQ-007, не всё REQ-007. Не менять продуктовый scope, данные/retention, модель/ML, auth, бизнес-правила, API без необходимой связи с дефектом таблицы. Не обновлять `docs/acceptance.md` и не присваивать acceptance PASS.

## Deliverables

- Инвентаризация каждой data table с экраном, данными/endpoint, пагинацией (локальная/серверная), полями сортировки, default/direction, NULL/tie behavior и keyboard/accessibility.
- Минимальные исправления кода и focused checks для подтверждённых нарушений.
- Сохранённые команды и результаты в `docs/evidence/`, manifest точного исходного и итогового snapshot; никаких working backend/DB или live source checks.
- Замороженный handoff независимому milestone reviewer; результат review хранить дословно. Это scoped package gate, не полный P-01 Exit Gate и не подтверждение всех acceptance.

## Проверка и ограничения

Проверить production code и API allowlists/defaults; выполнить доступные frontend offline checks без установки/загрузки зависимостей. Для поведения браузера использовать только локальную страницу с синтетическими данными, если требуется; не проксировать/подключать рабочий backend. Покрыть sort directions, NULL-last при обоих направлениях, повторяющиеся значения/stable tie, смену страницы на серверной сортировке, естественный default/направление и управление заголовком с клавиатуры/ARIA. Если текущее окружение не позволяет безопасно подтвердить какой-либо пункт, записать его как OPEN, не расширять runtime scope молча.

Исполнитель подготавливает доказательства и останавливается до независимой проверки. Backend/DB smoke, migrations, training, deployment, live 999, downloads, commit/push вне scope.

## Итог scoped package

- [Инвентаризация](evidence/p01-ui-tables-2026-11-03/table-inventory.md): 14 таблиц в 8 views; 3 точечных UI исправления; frontend unit 3/3, production build и synthetic keyboard/ARIA browser checks прошли.
- [Dynamic disposable run](evidence/smoke-20261103T193154Z-66eb0745/result.json): exit0,15 safety+3 suites,51.885s; четыре paginated endpoint families проверены по всем страницам/направлениям/NULL/ties; output hashes совпали, teardown errors пусты, owned-label postcheck сохранён отдельно.
- Сохранены исходный FAIL, первая safety REJECT и три неуспешных fixture runs; их не заменяли и не считали PASS.
- Не менялись `docs/acceptance.md` statuses. Полное NFR-004, REQ-007 и P-01 не приняты; следующий шаг — аудит остальных P-01 Exit Gate условий.
