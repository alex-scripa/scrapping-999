**APPROVE** для одной ограниченной попытки восстановления и агрегированного профилирования P-02 после выдачи нового одноразового Coordinator grant. Grant R5 использован.

HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`. Рабочее дерево dirty. Проверены 54 файла, закреплённые в снимке.

| Артефакт | Проверенный SHA-256 |
|---|---|
| Снимок | `a5fb37acf79d4c3f3819ee6246141cb593c3ee7056e794393ce3df69d64f9fca` |
| Runner | `d066697eead3eb02f74e823f8ad99aa5eaf8fed64f8dc0ca53eda37f6bad0cec` |
| Контракт | `52cb063986147308941889caf78d326442fb9b88acb5b6160dbd343cec242005` |
| SQL | `27e81308b3c8f8a2e748e5aa87a94bab67b23a49707cbf84133a2971e348a402` |
| Входной backup | `77056b0a4e148ef9ba78ad3131ecfa7c9907924d9f9af56b7632abafb0c029dc` |

Перед стартом runner проверяет точное объявление read-only bind, наблюдаемое `RW=false`, декларации ограниченных tmpfs и allowlist capabilities. Перед `pg_restore` повторяет inspect и проверяет фактические точки монтирования через `/proc/self/mountinfo` с лимитом 64 КиБ. Несовпадение блокирует восстановление. Удаление ограничено точным ID с проверкой образа и меток владения. Изменение контракта относительно R5 сводится к хешу runner. [Runner](/D:/project/scrapping-999/scripts/p02_legacy_audit.py:647)

- `D:/Miniconda3/python.exe -B -m unittest discover -s scripts/tests -p test_p02_legacy_audit.py` — exit 0, 33 теста, `OK`.
- `D:/Miniconda3/python.exe -B scripts/p02_legacy_audit.py --preflight-only` — exit 0, `READY_FOR_ISOLATION_REVIEW_ONLY`. TOC содержит восемь обязательных legacy-таблиц, versioned-таблицы отсутствуют.
- **EV-001, неблокирующее расхождение.** Handoff указывает 31 тест, снимок и независимый повтор подтверждают 33. [Handoff](/D:/project/scrapping-999/docs/evidence/p02/legacy-audit/handoff.md)

Docker, PostgreSQL, restore/profile и фактический cleanup в этом review — **NOT RUN**. Представление точки монтирования сокета остаётся **UNVERIFIED**. Если ядро покажет `/run/postgresql` вместо `/var/run/postgresql`, проверка остановит попытку до восстановления. Acceptance P-02 остаётся неподтверждённым.
