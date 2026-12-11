**VERDICT: BLOCK.** Для проверенного снимка P-02 legacy audit не выдавать новый одноразовый grant.

**EV-001 — FAIL.** Ресурсный бюджет рассчитан для `shared_buffers=384MB`, `work_mem=32MB` и `maintenance_work_mem=256MB`. Фактический `create_args()` передаёт `512MB`, `64MB` и `512MB` соответственно. SQL дополнительно задаёт `SET LOCAL work_mem = '64MB'`. Независимая проверка сформированной команды и SQL завершилась с кодом **1** и подтвердила все четыре расхождения. Согласовать параметры запуска и SQL с бюджетом, проверить фактические аргументы тестом и представить новый замороженный снимок на независимый review. [Runner](../../scripts/p02_legacy_audit.py#L374), [SQL](../../scripts/p02_legacy_profile.sql#L6), [Capacity plan](../evidence/p02/legacy-audit/capacity-plan.json)

HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`, рабочее дерево dirty, пакет untracked. Read-only SHA-256 сверка завершилась с кодом **0**, все **35 активных pins** и **35 файлов archive-r2** совпали.

| Артефакт | Проверенный SHA-256 |
|---|---|
| Frozen checkpoint | `d89e50ef81f692946e0a39fd11abd29690c3b645d087e608d751a83b497bef88` |
| Profile contract | `176ffd13f6bc42aaf7191a0c2ef07b0ad21f99e46f5fa33ffd31a01b1a7a84d1` |
| Capacity plan | `1ded0214c84ffd2de400344f4379e78a5d4afb2096c1870611cc6a2b5594e02c` |
| Archive-r2 manifest | `48279a167094eb000a922bb875435fa85440cbaf52e7838764c5c004df20b` |
| Runner | `31c5d9290d28c87395d6cbd6aeec2e25e9f9e8b76f412cf182587bb2ad86796f` |
| SQL | `84d9fe2eebc7d318e06eb541e118ed5dc0b8c0dfd3a980d4bc9a8f108018bbeb` |

`D:/Miniconda3/python.exe -B -m unittest scripts.tests.test_p02_legacy_audit -v` завершился с кодом **0**, 22 теста прошли. Тест бюджета проверяет числа контракта, а расхождение аргументов PostgreSQL и SQL override остаётся вне его покрытия. `D:/Miniconda3/python.exe -B scripts/p02_legacy_audit.py --preflight-only` завершился с кодом **0**, `READY_FOR_ISOLATION_REVIEW_ONLY`, `runtime_started=false`, `container_created=false`.

Историческое измерение engine RAM **15.5304 GiB** превышает новый минимум **14 GiB**. Проверена арифметика **12 GiB** cgroup без swap, **10 GiB** PGDATA, **6.9155 GiB** исходной БД и **1.1875 GiB** остатка cgroup при одновременном заполнении tmpfs до пределов. Этот остаток делят PostgreSQL и накладные расходы. Возможность завершить restore в пределах RAM и PGDATA остаётся **UNVERIFIED**.

Runner и SQL побайтно совпадают с архивом r2. Изменения контракта касаются ресурсов, ограничения изоляции и логика failure/cleanup сохранены. Прежний grant использован, прежний запуск `FAILED_BEFORE_CREATE`, container ID `null`. Docker, PostgreSQL, restore/profile, фактический cleanup и полный PostgreSQL grammar parse в этой проверке **NOT RUN**. Файлы не редактировались.
