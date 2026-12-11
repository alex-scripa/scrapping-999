Проверен HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`, dirty workspace. SHA-256 контроллера: `669e320c0b819e2b5b84273a02f74db91e0c35f8c8f9e02d96a597ef8e2e20de`.

**EV-001.8 — FAIL: создание ACL использует строковые SID и продолжает работу после ошибки.**

В `_run_acl()` (`scripts/p02_r8_research_export_controller_r7.py:789`) строки `$sid`/`$sys` передаются конструктору `FileSystemAccessRule`. Независимое воспроизведение исключительно в памяти под Windows PowerShell показало:

- Строковый SID: `AddAccessRule` выдаёт `IdentityNotMappedException`, `Some or all identity references could not be translated`.
- Без `$ErrorActionPreference='Stop'` выполнение продолжается; получены `{"sddl":"D:","reached_after_add":true}`.
- Явные объекты `SecurityIdentifier` для пользователя и SYSTEM: exit **0**, два ожидаемых правила FullControl с OICI.

Метаданные фактического каталога `runtime/exports/p02-r8/6e1eb2cd948ccf784c4c52a8`: владелец — текущий пользователь `SCRIPAPC\alexc`, DACL protected, правил нет, SDDL заканчивается `D:PAI`. Гипотеза о владельце Administrators **не подтверждается**. Наблюдения согласуются с записью пустого DACL после неуспешных `AddAccessRule`.

Минимальная коррекция:

1. Начинать PowerShell-скрипт с `$ErrorActionPreference='Stop'`; использовать `-ErrorAction Stop` для `Get-Acl`/`Set-Acl`.
2. Создавать `$userSid=[Security.Principal.WindowsIdentity]::GetCurrent().User` и `$systemSid=[Security.Principal.SecurityIdentifier]::new('S-1-5-18')`. Передавать эти объекты в `FileSystemAccessRule`; для JSON использовать `.Value`.
3. До `Set-Acl` проверить подготовленные правила через `GetAccessRules($true,$true,[Security.Principal.SecurityIdentifier])`: ровно два ожидаемых SID, права и inheritance. После записи повторить текущую строгую проверку.
4. Передавать отдельный `env` дочернему `powershell.exe`, задавая стандартный Windows PowerShell `PSModulePath` только для этого процесса. Не менять окружение родителя или машины. Сохранённый `acl-environment-check.json` подтверждает **исторический PASS** такого metadata-check; это не успешный runtime.
5. Не менять владельца автоматически: фактическая причина этого не требует. Чужого владельца продолжать отвергать.

**EV-001.9 — FAIL: частично созданные каталоги выпадают из учёта очистки.**

`prepare_protected_output()` создаёт каталог и `.ownership.json` до ACL-проверок, а `output_owned=True` устанавливается только после возврата метода (`:297–298`). Поэтому оба receipt сообщают `ownership=NOT_CREATED`, `cleanup={}`, хотя каталог существует. Аналогичная граница есть у `create_runtime_credentials()` и `control_owned`.

Рекомендуется регистрировать стадии создания в момент успешного exclusive `mkdir` и записи receipt, до последующих операций, которые могут завершиться ошибкой. Очистка должна сохранять проверку точного пути, token/hash, reparse и allowlist содержимого. Отсутствующий/нечитаемый receipt нельзя превращать в разрешение на рекурсивное удаление: фиксировать частичный остаток и отказ очистки явно. Уже оставшиеся каталоги требуют отдельного ограниченного восстановления; этот аудит их не изменял.

Необходимые регрессии:

- Ошибка добавления ACE прекращает выполнение до `Set-Acl`.
- Реальный Windows ACL lifecycle на синтетическом временном каталоге: typed SID, readback, оба правила; без Docker и реального ключа.
- Исключения после `mkdir`, записи receipt, ACL каталога/receipt и проверки ключа.
- Аналогичные отказы при создании control-каталога и credentials.
- Чужой каталог, подменённый receipt, неожиданный файл и reparse остаются нетронутыми; результат очистки отражается правдиво.

**EV-001.10 — FAIL: текущая тестовая команда не проходит после появления runtime receipts.**

Команда:

`D:/Miniconda3/python.exe -B -m unittest scripts.tests.test_p02_r8_r7_corrections`

Фактический exit **1**, **27 tests**, **1 failure**: `test_main_refuses_tampered_executing_controller_pin_before_docker`, строка 424. Тест использует настоящий `PACKAGE`, затем требует отсутствия существующего `run-state-r7`. Предшествующие assertions об отказе подменённого grant и отсутствии вызова Docker прошли. Исправление — изолированный package/state fixture либо сравнение состояния до/после; реальные receipts удалять нельзя. Исторический результат 27/27 сейчас не является current PASS.

Docker, restore/export, working DB и runtime cleanup — **NOT RUN**. Ключ и строки данных не читались. Файлы и ACL аудитом не изменялись. Приёмка не повышается. Coordinator получает этот ответ; `migration_reviewer` в дереве отсутствует.
