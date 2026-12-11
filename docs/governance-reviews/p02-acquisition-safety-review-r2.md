**VERDICT: BLOCK** — остаётся ограниченный finding EV-003 по disk budget.

Проверен `scripts/p02_acquire_snapshot.py`, SHA-256 `0ae6eb00e30135e6dbd32d8157d1864dddf4199750cf905361d1f3d4e1424dbd`. HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`; working tree dirty, скрипт untracked. Это статический acquisition safety review, не acceptance P-02.

- **EV-001 — RESOLVED в проверенном коде.** Обе команды явно используют `/var/run/postgresql:5432`; connection defaults очищены, database фиксирована. Проверяются точные container/image ID, running и Compose labels. Фактическая runtime identity независимо мной не проверялась: **UNVERIFIED**.
- **EV-002 — RESOLVED в проверенном коде.** Добавлены container-side `timeout -s KILL`: probe 25 секунд, dump 890 секунд, archive list 25 секунд, full-read validation 290 секунд. Host timeouts больше соответствующих container limits. Проверка наличия `timeout` предшествует probe. Фактическое завершение процессов: **NOT RUN**.
- **EV-003 — FAIL, частично исправлен.** Основной архив теперь записывается ограниченными chunks с проверкой перед записью и итоговой проверкой размера; прежний oversized-success путь закрыт. Однако строки 86–95 допускают архив больше проверенного свободного места. При `database_bytes=805306368` required free составляет `2415919104`, а разрешённый архив — `2684354560` байт. Следовательно, проверка может пропустить запуск, которому разрешено заполнить диск до достижения byte limit. Кроме того, `.dump.stderr` и `.dump.validate.stderr` на строках 98 и 129 записываются без byte cap. При заполнении диска запись FAILED metadata в `finally` также не гарантирована. Нужен согласованный общий budget архива и sidecars, покрытый проверкой свободного места.

Положительные статические наблюдения: probe читает только metadata внутри `BEGIN READ ONLY`; dump задаёт read-only transaction default. Credentials явно не выводятся, environment контейнера не запрашивается. Runtime secret handling остаётся **UNVERIFIED**. Архив передаётся бинарным потоком в уникальный файл через `xb`. `pg_restore --list` и `pg_restore --file=/dev/null` не задают целевую БД; restore в PostgreSQL отсутствует.

Grant проверяет точный script hash, container/image/action/status и review hash; exclusive marker расходует разрешение до Docker-вызовов. Оба файла `acquisition-grant.json` и `acquisition-grant.used` отсутствовали. Coordinator должен выдавать grant только после **APPROVE** нового точного snapshot; совпадение review hash само по себе не проверяет verdict.

Выполнены только чтение файлов, `rg`, `git rev-parse HEAD`, `git status --short`, `Get-FileHash`, `Test-Path` и локальный арифметический расчёт budget. Все shell-вызовы завершились с **exit 0**. Повторная проверка hash совпала с заданным snapshot.

Docker, PostgreSQL, acquisition script, restore/profile и runtime tests: **NOT RUN**. Файлы не изменялись. Disposable source для разрешённого владельцем acquisition не требуется; restore/profile остаются вне разрешения.
