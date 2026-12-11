**VERDICT: APPROVE** для однократного legacy restore/aggregate profile по проверенному пакету, после нового exact Coordinator grant. Это isolation approval; runtime success и acceptance P-02 не подтверждены.

HEAD: `623f3d494d864e529a3f032c93646ecfe3ef37e5`; working tree dirty, пакет untracked. Замороженный checkpoint SHA-256:

`001949916d77b4460197c616040f0764f8b702c4ede9662ddffe9ca1598648f1`

Проверены все **30 pins**, несовпадений нет. Все **12 файлов archive-r1** совпадают с manifest; прежний checkpoint `385babb661f7124f80e196d4808a281e3c160f1d1aa6c57f539ccd680e354098` и оригинальный BLOCK сохранены. Повторная сверка активных pins в конце review также без несовпадений.

Прежние findings:

- **EV-001 — RESOLVED, source/offline checks.** Runner использует `image_platform` и действующий ключ минимальной памяти engine. Metadata проверяется внутри `try/finally`; failure получает execution receipt.
- **EV-002 — RESOLVED, source/offline checks.** Memory/swap и размеры tmpfs формируются из числовых byte caps. Описательный текст контракта не попадает в размерные аргументы.
- **EV-003 — RESOLVED, source/offline checks.** Проверяются отдельно три tmpfs и один readonly archive bind. Source сравнивается по полному разрешённому пути; совпадения basename недостаточно.
- **EV-004 — RESOLVED, source/mock checks.** Create-attempt receipt записывается до `docker create`. Предусмотрено восстановление ambiguous outcome через полный набор ownership labels, единственный ID и имя. Recovery связан с тем же consumed grant; удаление ограничено точным проверенным ID.
- **EV-005 — RESOLVED, source/mock checks.** Добавлены ограниченный streaming capture stdout, общий monotonic deadline с резервом cleanup и проверки накопленного размера run evidence с резервом итогового receipt.

Новых блокирующих EV findings не обнаружено.

Контракт согласован с реализацией cleanup: полная isolation inspection обязательна перед start; удаление требует immutable ownership checks. Статически проверены локальный Docker endpoint, pinned image, network none, отсутствие published ports и Docker socket mount, readonly rootfs/archive, Unix socket PostgreSQL, отключённые container logs, CPU/RAM/PID/tmpfs limits и запрет удаления source container.

SQL независимо просмотрен против V4/V6/V11 и TOC. Используемые столбцы/типы присутствуют; sale/rental/object-link joins используют PK `listing_id`. Итоговый JSON содержит агрегаты, фиксированные buckets и даты; raw identifiers и source text не выбираются. Явного grammar defect при чтении не найдено. Полный PostgreSQL grammar parse — **NOT RUN**: локальные `pglast`, `pg_query`, `sqlglot` отсутствуют.

Текущие выполненные проверки:

| Команда / проверка | Exit | Результат |
|---|---:|---|
| `git rev-parse HEAD`; `git status --short` | 0 | Revision выше; dirty worktree |
| `D:/Miniconda3/python.exe -B -m unittest scripts.tests.test_p02_legacy_audit -v` | 0 | **21 tests, OK**; Docker responses mocked |
| `D:/Miniconda3/python.exe -B scripts/p02_legacy_audit.py --preflight-only` | 0 | `READY_FOR_ISOLATION_REVIEW_ONLY`; runtime/container false |
| Read-only Python SHA-256 сверка checkpoint/pins/archive | 0 | 30 active pins и 12 archive files; mismatches `[]` |
| Runner AST и повторная сверка active pins | 0 | PASS; snapshot неизменен |

Проверенные SHA-256:

- Runner: `31c5d9290d28c87395d6cbd6aeec2e25e9f9e8b76f412cf182587bb2ad86796f`
- SQL: `84d9fe2eebc7d318e06eb541e118ed5dc0b8c0dfd3a980d4bc9a8f108018bbeb`
- Contract: `4998a3592edc5d408396f3b1ad702b4a1c7696add06b0bcdcddaf374e18f2583`
- Input: `77056b0a4e148ef9ba78ad3131ecfa7c9907924d9f9af56b7632abafb0c029dc`, 524,134,159 bytes.

Реальное принятие Docker flags/mount representations, startup pinned image, daemon recovery, restore capacity, runtime privacy и фактический cleanup — **UNVERIFIED**. 16 GiB cgroup включает tmpfs и PostgreSQL совместно; OOM возможен до заполнения PGDATA. `max_wal_size` не является жёсткой квотой WAL; общий рост ограничивают cgroup/tmpfs.

Grant template остаётся **NOT_ISSUED**, runtime false. Docker, containers, PostgreSQL, restore/profile, backend/migrations, scraping и training: **NOT RUN**. Отсутствие V20/V21 не является blocker разрешённого legacy audit. Файлы review не изменялись; тесты использовали временные fixtures.
