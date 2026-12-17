**Recovery verdict: APPROVE, условно для точной очистки двух никогда не запускавшихся контейнеров. Runtime retry: BLOCK до исправлений и нового независимого review.**

Проверен HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`; workspace dirty. Источники: текущий R8 controller, worker, topology tests, execution review R2 и сохранённые receipt/container metadata для token `2eeb9a3913888c1e183bd19d`. `ml/p02/` не проверялся. Reviewer ничего не изменял.

**Разрешённая recovery-последовательность**

Coordinator должен заново проверить metadata через pinned engine `npipe:////./pipe/dockerDesktopLinuxEngine`:

| Ресурс | Exact ID | Exact image |
|---|---|---|
| Worker | `3305609c4ef65e208ab64607382643f9fde9c1e6fff57dc25dd1cd5f6d32aec0` | `sha256:184d2290ea0cec6fcd7bfc27a54643dd9b8010646dc04e13ea6137d9088f44a5` |
| PostgreSQL | `a2482bf2c8bad4e2fff10105c5312348c3173e7aec29888fdb7e8e8b59da5296` | `sha256:b0f9560a2de083e2cc7382e75f808c7381a32852a7ec49117deedb300e552b24` |

Обязательные условия fresh inspection:

- `Status=created`, `Running=false`, `Pid=0`, нулевые `StartedAt` и `FinishedAt`.
- Четыре exact ownership labels: token выше; contract `bf599622a2480b17735d953b5fc87e80d8ad144098e9299e378dd6911908e7f9`; input `77056b0a4e148ef9ba78ad3131ecfa7c9907924d9f9af56b7632abafb0c029dc`; purpose `p02-r8-export`.
- Нет опубликованных портов; PG `NetworkMode=none`; worker `NetworkMode=container:<exact PG ID>`.
- Дополнительные три `com.docker.compose.*` worker labels совпадают с сохранёнными metadata; они не заменяют ownership labels.

После проверки выполнить `docker rm <exact worker ID>`, затем `docker rm <exact PG ID>`, **без `--force` и без `--volumes`**. Проверить отсутствие каждого exact ID. Production `remove_container()` применять нельзя: он использует `--force`.

Только после подтверждённого отсутствия обоих контейнеров разрешена точная очистка:

- `D:/project/scrapping-999/runtime/exports/p02-r8/2eeb9a3913888c1e183bd19d`
- `D:/project/scrapping-999/runtime/exports/p02-r8/.control-2eeb9a3913888c1e183bd19d`

Применимы production `cleanup_output(..., remove_export=True)` и `cleanup_control()` с exact token/contract: они проверяют reparse paths, exact owner receipt, allowlist файлов, затем unlink файлов и `rmdir`; рекурсивное удаление не разрешено. При несовпадении receipt или неожиданном содержимом — остановиться.

Ключ вне workspace, backup, working DB/container `cb5e08bf74615e5069315a9d8d6116cb50d638014c2757805a2437a155d8e5d7` не являются целью. Чтение содержимого credentials не требуется. Запуск контейнеров для получения namespace не разрешён.

**EV-001.12 — FAIL / BLOCKING: prestart mount guard противоречит actual Docker metadata.**

В controller строки 486–495 требуют tmpfs destinations в `Mounts` даже для `expected_status="created"`. Сохранённый inspect показывает только bind mounts; tmpfs корректно перечислены отдельно:

- PG: `/tmp`, `/var/lib/postgresql/data`, `/var/run/postgresql` находятся в `Tmpfs`, отсутствуют в `Mounts`.
- Worker: `/tmp` находится в `Tmpfs`, отсутствует в `Mounts`.

Первый PG check вызывается до `start_postgres()` на строке 323. Это объясняет `POSTGRES_MOUNT_ALLOWLIST_MISMATCH`. После исправления PG та же проблема затронет worker.

Коррекция должна отдельно проверять exact bind mounts и `HostConfig.Tmpfs` в созданном контейнере; runtime-проверки фактических mounts нельзя ослаблять автоматически.

**EV-001.13 — FAIL / BLOCKING: strict label equality отвергает actual worker.**

Строки 472 и 970 сравнивают весь `Config.Labels` с четырьмя ownership labels. Actual worker дополнительно содержит:

```text
com.docker.compose.project=scrapping-999
com.docker.compose.service=geo-importer
com.docker.compose.version=5.1.4
```

Поэтому после устранения PG mount failure worker получит `WORKER_R5_CONTAINER_CONTRACT_MISMATCH`. Даже после исправления полного guard оставленный strict equality в `verify_owned_container()` заблокирует cleanup worker.

Нужна единая exact policy для ownership labels и измеренных image-inherited labels во всех соответствующих guards; произвольное разрешение дополнительных ownership labels не требуется.

**EV-001.14 — FAIL: cleanup повторяет неисполнимый execution guard и теряет первопричину в persisted receipt.**

Cleanup на строках 368–386 снова вызывает `_check_r5_container_view()`, включая ошибочные prestart mount/label проверки. Поэтому known owned neverstarted containers получают `NOT_REMOVED_NAMESPACE_UNVERIFIED`. Это не доказательство обнаруженной опасной namespace: guard падает раньше её проверки.

Затем строки 432–435 заменяют persisted `failure_code` на `CLEANUP_OR_RECEIPT_FAILED`. Исходная причина сохраняется лишь в локальном `phase_error` и восстанавливается после `persist_receipt()`. Сохранённый receipt действительно содержит generic cleanup failure, а не `POSTGRES_MOUNT_ALLOWLIST_MISMATCH`.

Рекомендация: отдельные поля первичной/runtime и cleanup ошибок; для exact neverstarted resources — отдельная строгая identity/state/no-ports/network-mode cleanup branch.

**Проверенная гипотеза, не finding**

Worker `expected_sources` содержит `/runner/pg_hba.conf` и `/runner/create_reader.sql`, но `create_worker()` их не монтирует. Это само по себе не создаёт текущего guard failure: worker `expected_mounts` их не требует, проверка проходит по actual mounts, worker runtime эти файлы не читает. Не следует добавлять mounts только из-за избыточных entries в словаре.

**Текущие проверки и пределы evidence**

- `git rev-parse HEAD`: exit **0**, revision выше.
- `git status --short`: exit **0**, dirty tracked и untracked workspace.
- `Get-Content`, целевые `rg`, `Get-FileHash`: exit **0**.
- Read-only `D:/Miniconda3/python.exe -B -`: exit **0**. Из AST извлечён текущий guard; actual saved labels/mounts поданы с синтетическими нейтральными недостающими config fields. Результаты: PG `POSTGRES_MOUNT_ALLOWLIST_MISMATCH`, worker `WORKER_R5_CONTAINER_CONTRACT_MISMATCH`. Это локальное воспроизведение guards, не полный Docker inspect или runtime test.
- Одна discovery-команда `rg` с Windows wildcard в explicit filename: exit **1 / ERROR**, затем заменена успешным поиском по точному пути.
- Первый shell вызвал profile error от conda при итоговом exit **0**; дальнейшие команды выполнялись с `login=false`.
- Unit suites, fresh Docker inspection, removal, DB, restore, export и cleanup reviewer **NOT RUN**. Исторические 54/12 tests не являются текущим PASS этого review.

Текущие pins совпадают с execution review R2:

```text
controller 58faa9f9f872db592b212d6fda4bc5a0a2c75a62a77f6711c4c4419ddb972711
worker     8792b1c595112485caf41ad44068389f11dea8ddc4de215d9158dd7481a8fc43
ACL tests  046cab90f07f8ce8cb4b031e4a3631e58ead4f0ffb28b4ff05cc7292d38ce836
contract   bf599622a2480b17735d953b5fc87e80d8ad144098e9299e378dd6911908e7f9
metadata   57df873d1e0e8dd8004a26dd9709b7a2aa4422edf0628c0a579b816c0a7a9d3a
receipt    3b4d1259c894b766ac3469d49f2c93a3e15e64008ebfd579a785e2d1391ed6fe
consumed   b4025ab73a6614b2491a61ca479f6d2a1bd013b3a0e81b0345443a7de5b492f0
```

Перед новым runtime нужны regression cases для observed created-inspect shape, inherited worker labels в обоих guards, neverstarted cleanup и сохранения первопричины receipt; затем fresh exact source pins, независимый review, новый token и one-use grant. Текущий token consumed.

Recovery verdict передан Coordinator отдельно. `migration_reviewer` в текущем дереве отсутствует. Acceptance этим review не изменяется.
