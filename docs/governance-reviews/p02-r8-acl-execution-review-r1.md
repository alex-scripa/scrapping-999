**VERDICT: BLOCK для одного реального R8 export.** Исправления ACL и учёта частично созданных каталогов подтверждены в проверенном scope. Полный runtime-допуск этому snapshot не выдан из-за EV-001.11 ниже. Docker/DB/restore/export не запускались; acceptance не повышается.

Проверен HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`, dirty workspace, включая untracked R8 files. Финальная сверка: `2026-11-05T18:38:46Z`.

| Артефакт | SHA-256 |
|---|---|
| `scripts/p02_r8_research_export_controller_r8.py` | `f2ffb31b3f37a69a9bb276e20347171063da86232265ad0f973c5f4f4eb76c29` |
| `scripts/tests/test_p02_r8_acl_corrections.py` | `783707eb4843b8d599c0dfb9de2ae140d62f57f105499022767a3223d44e274e` |
| R8 `topology-contract.json` | `bf599622a2480b17735d953b5fc87e80d8ad144098e9299e378dd6911908e7f9` |
| R8 `offline-checks.json` | `7a5e020413297ac1e04ad485e7b75879ccd18baa3284666a9cc0527b1d9e0638` |
| Archive `MANIFEST.sha256` | `0975fd3b4a1772f4074d4974a634487870282046a517998fca9b370643fedc0b` |

**EV-001.11 — FAIL / BLOCKING: фактический output root расходится с exact contract и разрешённым путём.**

- `scripts/p02_r8_research_export_controller_r8.py:170`: `runtime_output_path()` возвращает `runtime/exports/p02-r8-r8/<token>`.
- Тот же новый root установлен в `prepare_protected_output()` на строке 793.
- R8 `topology-contract.json:195` по-прежнему указывает `runtime/exports/p02-r8/<run-token>/research-export.json`.
- Решение владельца `docs/decisions/2026-11-05-p02-catboost-execution.md` сохраняет успешный export под `runtime/exports/p02-r8`.
- Handoff перечисляет контракт как неизменённую копию R7; изменение фактического output root отдельно не согласовано.
- Offline preflight возвращает `READY_FOR_RE-REVIEW`, не выявляя этого расхождения.

Минимальная коррекция — вернуть обе source-константы к уже разрешённому `runtime/exports/p02-r8`, сохранив новый уникальный token и exclusive mkdir. Для этого не требуется повторное решение владельца. Старые каталоги нельзя переиспользовать или восстанавливать этим изменением. После коррекции нужны обновлённые source/evidence hashes и свежая проверка точного delta до выдачи grant.

**Подтверждённые проверки**

| Команда / проверка | Фактический результат |
|---|---|
| `D:/Miniconda3/python.exe -B -m unittest scripts.tests.test_p02_r8_acl_corrections -v` | Exit **0**; **10 tests**, **9 PASS**, **1 SKIP**: Windows symlink privilege unavailable |
| `D:/Miniconda3/python.exe -B -m scripts.p02_r8_research_export_controller_r8 --preflight-only` | Exit **0**; `READY_FOR_RE-REVIEW`, `runtime_authorized=false`, Docker/DB/real_rows/export=false |
| `D:/Miniconda3/python.exe -B -m unittest scripts.tests.test_p02_r8_r5_topology scripts.tests.test_p02_r8_r4_topology scripts.tests.test_p02_r8_research_export_worker scripts.tests.test_p02_r8_research_export` | Exit **0**; **54 tests**, OK |
| Read-only Python hash verification через `python.exe -B -` | Exit **0**; **11/11** текущих file pins совпадают; **54/54** архивных файлов совпадают; все 54 originals также неизменены |
| Сравнение R8 с R7 | SQL, HBA, bootstrap script, reader SQL, topology contract и accepted policy packet byte-identical |

Это текущие результаты. Исторические R7 PASS ими не подменяются.

**EV-001.8 — исправление подтверждено для R8.**

Actual source использует typed current-user SID и SYSTEM `SecurityIdentifier`, `$ErrorActionPreference='Stop'`, terminating `Get-Acl`/`Set-Acl`, exact ACL assertion перед записью и после readback. Parent environment не меняется; `PSModulePath` ограничен дочерним PowerShell.

Реальный Windows ACL lifecycle на новых синтетических directory/file прошёл: set и readback с обоими ожидаемыми правилами.

Дополнительное независимое воспроизведение через `D:/Miniconda3/python.exe -B -`, только в workspace TemporaryDirectory: во временно сформированный PowerShell script подставлен unmappable SID при создании второго ACE и marker непосредственно перед `Set-Acl`. Child PowerShell завершился **1**, controller вернул `ACL_VERIFICATION_FAILED`, marker отсутствовал. Внешняя проверка завершилась **0**: ошибка ACE прекращает выполнение до записи ACL. Production source не изменялся.

**EV-001.9 — исправление подтверждено для R8 в проверенных сценариях.**

Помимо suite выполнен независимый injected orchestration probe через `python.exe -B -`: **exit 0, 9/9 сценариев PASS**. Использовались реальные production методы создания/очистки синтетических каталогов, mock ACL failures и memory-only receipt capture; Docker/input/key verification были заменены fixture-методами, создание PostgreSQL запрещено assertion.

Проверены отказы при записи output receipt; ACL output directory/receipt/key; записи control receipt; ACL control directory/receipt/bootstrap credential/reader credential.

Наблюдения:

- Все сценарии записали `status=FAILED`.
- После exclusive mkdir без output receipt записано `PARTIAL_OUTPUT_DIRECTORY_CREATED_RECEIPT_UNAVAILABLE`; cleanup — `REFUSED_MISSING_OR_INVALID_OWNER_RECEIPT`, каталог сохранён.
- Без control receipt cleanup — `REFUSED_MISSING_OR_INVALID_CONTROL_RECEIPT`, control-каталог сохранён.
- При валидном receipt соответствующие синтетические каталоги удалялись с точным результатом cleanup.
- Подменённый receipt и неожиданное содержимое suite оставляет нетронутыми.
- Actual Windows symlink regression — **SKIP**, не PASS; inherited synthetic reparse regression входит в прошедшие 54 tests.

**EV-001.10 — подтверждена изоляция нового R8 fixture; старый R7 FAIL не переклассифицирован.**

R8 suite создаёт новый per-test package и сравнивает состояние до/после отказа `main()`. Shared `run-state-r7` не используется. Полный старый `scripts.tests.test_p02_r8_r7_corrections` повторно **NOT RUN**: его source содержит запись synthetic run-state в настоящий R7 package. Исторический failure этой команды остаётся историческим failure; R8 suite не доказывает прохождение старых 27 tests.

**Границы рассмотренной runtime-топологии**

Прочитаны original R7 full safety approval, ACL findings, owner decision, prior exact grant и production R7→R8 source diff. При сравнении не выявлено изменения reviewed SQL/export algorithm, images, Docker endpoint, network modes, mounts внутри контейнеров или caps, кроме нового host output root выше.

Сохранены:

- PostgreSQL `network=none`; worker в namespace точного PostgreSQL ID; loopback-only проверки и отсутствие host port bindings.
- Отдельный bootstrap secret, reader-only доступ worker, read-only projection, canaries и exact mount/config reinspection.
- Container memory caps 11 GiB + 3 GiB, combined CPUs 2, maximum 74 698 source rows, 250 000 candidate pairs, 64 MiB output, 6 000 s total с 120 s cleanup reserve.
- Exact executing R8 controller включён в `runtime_artifact_pins`; grant сравнивает весь словарь pins. Старые R7 grants с R7 controller/package paths не подходят R8.
- Fresh review hash, Coordinator provenance, срок действия grant и exclusive consumed marker `run-state-r8/<token>-grant-consumed.json` обязательны.

Контракт сохраняет inherited stale metadata: `owner_policy_packet_path` указывает R5, `key_policy` говорит OPEN, хотя actual run/grant проверяют accepted packet из текущего `PACKAGE`. Эти поля не следует представлять как актуальное описание R8 authorization; новая выдача grant должна явно фиксировать accepted owner decision и точный R8 packet. Отдельный новый owner approval принятой политики не требуется.

EV-001.7 остаётся **известным неблокирующим дефектом диагностики**: `docker_started` в exception handler на строке 1028 может ошибочно быть false. Для состояния runtime authoritative evidence — receipt и exact resource inspection.

Recovery plan безопасно требует независимую owner/receipt lineage и отказ при missing/unreadable receipt. Старый каталог `runtime/exports/p02-r8/6e1eb2cd948ccf784c4c52a8` этим review не читался и не изменялся.

**NOT RUN / UNVERIFIED:** Docker, working DB, backup body, restore, реальные строки, real export, реальный ключ, bind permissions внутри контейнеров и настоящий runtime cleanup. Новое создание ключа и реальный запуск допустимы только после устранения blocker, проверки точного snapshot и нового exact one-use Coordinator grant. ML/dependency execution review — отдельный scope.

Продуктовые файлы, документы, существующие receipts/grants и старые runtime-каталоги reviewer не изменял. Результат передан Coordinator; `migration_reviewer` в текущем дереве агентов отсутствует.
