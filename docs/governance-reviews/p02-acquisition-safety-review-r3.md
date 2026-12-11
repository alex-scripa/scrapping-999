**VERDICT: APPROVE** — только для однократного schema probe и fresh backup после exact Coordinator grant.

Проверен `scripts/p02_acquire_snapshot.py`, SHA-256 `981861f70e7995afde58ec8768850f0502ab4dc21b4750f72433eb5e1c5a7741`. Повторный hash совпал. HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`; working tree dirty, скрипт untracked.

- **EV-001 — RESOLVED статически.** Обе команды фиксируют Unix socket `/var/run/postgresql`, порт `5432`, database `scrapping999`; connection defaults очищаются. Проверяются точные container/image ID, running и Compose labels. Фактическая runtime identity: **UNVERIFIED**.
- **EV-002 — RESOLVED статически.** Container-side `timeout -s KILL` ограничивает probe, dump и обе archive checks; host limits больше соответствующих container limits. Фактическое завершение процессов: **NOT RUN**.
- **EV-003 — RESOLVED статически.** Chunk check перед записью и итоговая проверка ограничивают архив `2*database_bytes+1GiB`. Проверяемое свободное место `3*database_bytes+2GiB` оставляет сверх этого `database_bytes+1GiB`. Для прежнего контрпримера: required `4563402752`, archive limit `2684354560`, reserve `1879048192` байт. Неограниченные stderr disk sidecars устранены: dump/full-read validation используют `DEVNULL`; потеря диагностики явно отражена в metadata.

Probe содержит только metadata SELECT внутри read-only transaction. Archive checks не задают целевую БД. Restore в PostgreSQL, запуск приложения, миграции и cleanup отсутствуют. Backup обозначен как несанифицированный и не разрешённый для profiling.

Grant и consumed marker отсутствуют. Coordinator должен связать grant с этим точным script hash и сохранённым **APPROVE** review; проверка review hash сама по себе verdict не интерпретирует.

Выполнены чтение файлов, `git rev-parse HEAD`, `git status --short`, `Get-FileHash`, `Test-Path`, `Get-Item` и арифметический расчёт. Все shell-вызовы завершились **exit 0**. Первый вызов дополнительно сообщил ошибку conda в PowerShell profile; последующие выполнялись с `login=false`.

Docker, PostgreSQL, acquisition script и runtime tests: **NOT RUN**. Файлы не изменялись. Это safety approval acquisition, не acceptance P-02. Disposable source для разрешённого acquisition не требуется; restore/profile остаются вне разрешения.
