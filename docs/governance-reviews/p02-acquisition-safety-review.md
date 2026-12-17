**VERDICT: BLOCK** для запуска проверенного acquisition script.

Проверен `scripts/p02_acquire_snapshot.py`, SHA-256 `c12e4a3f241b2155364310b65c5c0971b486a223a91746925faeeb16bb07431d`. HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`, working tree dirty; скрипт untracked. Это статический safety review acquisition, не acceptance P-02.

Блокирующие findings:

- **EV-001 — UNVERIFIED: точный endpoint источника.** Строки 29–30 фиксируют user/database, но не host/port и не исключают влияние `PGHOST`, `PGHOSTADDR`, `PGSERVICE` и других libpq connection defaults. Проверка container/image/Compose labels устанавливает идентичность контейнера, но не доказывает, что psql и pg_dump подключатся именно к его локальной PostgreSQL. Проверка database name/server version не исключает другой сервер. Нужна явная фиксация локального endpoint для обеих команд.
- **EV-002 — FAIL: предел времени не обеспечивает завершение source-side процесса.** Строки 102–111 контролируют и убивают host-процесс `docker exec`. В скрипте нет container-side wall timeout, адресного завершения принадлежащего acquisition процесса или подтверждения его остановки. Поэтому после timeout нельзя гарантировать прекращение pg_dump и освобождение его snapshot/locks в установленный срок. `statement_timeout` не заменяет общий wall timeout. Аналогичный пробел касается archive validation через `docker exec` на строках 117–123. Нельзя исправлять это остановкой исходного контейнера.
- **EV-003 — FAIL: заявленный output limit допускает успешный oversized dump.** Проверка размера выполняется только внутри `while process.poll() is None` на строках 102–105. Если процесс завершился между проверками, итоговый размер на строке 113 не сверяется с лимитом, после чего возможен статус `BACKUP_CREATED_NOT_SANITIZED_NOT_PROFILE_APPROVED`. Нужна итоговая проверка; если лимит заявляется как жёсткий disk bound, текущий polling прямой записи в файл также этого не обеспечивает.

Положительные статические наблюдения: probe содержит только metadata SELECT внутри `BEGIN READ ONLY`, с psql `-X` и SQL timeouts; dump передаётся бинарным stdout непосредственно в уникальный файл с `xb`, без PTY и текстового декодирования. Команды archive validation не задают целевую БД. В коде нет restore в БД, миграций, запуска приложения или source cleanup. Credentials не выводятся явно; dump правильно обозначен как несанифицированный локальный артефакт. Runtime secret handling остаётся **UNVERIFIED**.

Exact grant проверяет script/container/image/action/status и hash review; exclusive marker расходует разрешение до Docker-вызовов. На момент проверки `acquisition-grant.json` и `acquisition-grant.used` отсутствуют. Наличие matching review hash само по себе не означает положительный verdict: Coordinator должен выдавать grant только после нового **APPROVE** для исправленного hash.

Выполнены только чтение файлов, `Get-FileHash`, `Test-Path`, `git rev-parse HEAD`, `git status --short`; команды завершились с exit 0. Первый shell-вызов дополнительно сообщил ошибку PowerShell profile при запуске conda; последующие проверки выполнялись с `login=false`. Повторная проверка hash совпала.

Docker, PostgreSQL, acquisition script и runtime tests: **NOT RUN**. Файлы и evidence не изменялись. Disposable source для разрешённого владельцем probe/backup не требуется; restore/profile остаются отдельным заблокированным scope.
