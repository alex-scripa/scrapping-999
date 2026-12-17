**VERDICT: APPROVE.** Разрешён один изолированный запуск P-02 legacy restore и aggregate profile по указанному снимку после выдачи нового одноразового Coordinator grant. Прежний grant использован.

HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`. Рабочее дерево dirty, проверенный пакет untracked.

| Артефакт | Проверенный SHA-256 |
|---|---|
| Frozen checkpoint | `fca6c99355a35e5cefd1134d00cc69f9af36f30459391a29363334dad50cf98e` |
| Profile contract | `6d188e2f1ba2ad47c91edf7d1aaf6d680e37c6b960186fea737124850449a6f0` |
| Runner | `b152ac8fef1dcbea5a4c7809989ae18f67b75003b20e35df34b77c033ae62c84` |
| SQL | `27e81308b3c8f8a2e748e5aa87a94bab67b23a49707cbf84133a2971e348a402` |

**EV-001 — RESOLVED.** Независимый вызов `create_args()` с фактическим контрактом сформировал `shared_buffers=384MB`, `work_mem=32MB` и `maintenance_work_mem=256MB`. Единственный SQL override задаёт `SET LOCAL work_mem = '32MB'`. Все четыре значения совпадают с бюджетом. Сравнение с архивом r3 показало, что runner изменился только в трёх аргументах PostgreSQL, SQL — только в override, а контракт — только в хешах runner и SQL. Изоляция, read-only bind, точечное удаление по проверенному ID и восстановление после неоднозначного create сохранены. [Runner](../../scripts/p02_legacy_audit.py#L350), [SQL](../../scripts/p02_legacy_profile.sql#L6), [Capacity plan](../evidence/p02/legacy-audit/capacity-plan.json)

| Проверка | Exit | Результат |
|---|---:|---|
| `git rev-parse HEAD` и `git status --short` | 0 | Revision и состояние выше |
| Read-only Python SHA-256, вызов `create_args()` и сверка бюджета | 0 | Совпали 38 активных pins, 35 файлов archive-r2 и 36 файлов archive-r3. Аргументы и SQL соответствуют бюджету |
| `D:/Miniconda3/python.exe -B -m unittest scripts.tests.test_p02_legacy_audit -v` | 0 | 23 теста, `OK` |
| `D:/Miniconda3/python.exe -B scripts/p02_legacy_audit.py --preflight-only` | 0 | `READY_FOR_ISOLATION_REVIEW_ONLY`, `runtime_started=false`, `container_created=false` |

Исторически измеренные 15.5304 GiB RAM Docker engine превышают порог 14 GiB. При лимите cgroup 12 GiB без swap и одновременном заполнении всех tmpfs до пределов PostgreSQL и накладным расходам остаётся 1.1875 GiB. Достаточность RAM и места в PGDATA для завершения restore остаётся **UNVERIFIED**. Docker, PostgreSQL, restore/profile, фактический cleanup и полный PostgreSQL grammar parse — **NOT RUN**. Acceptance P-02 остаётся неподтверждённым.
