**VERDICT: APPROVE — условный допуск точного полного R8 snapshot к одному ограниченному реальному export**, с существующим защищённым ключом, новым уникальным token и **новым exact one-use Coordinator grant**. Это независимое execution safety review, не продуктовый acceptance и не разрешение запускать без grant.

Проверен HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`, dirty workspace с untracked R8 files. Финальная сверка pins: `2026-11-05T18:46:42Z`.

| Артефакт | SHA-256 |
|---|---|
| `scripts/p02_r8_research_export_controller_r8.py` | `58faa9f9f872db592b212d6fda4bc5a0a2c75a62a77f6711c4c4419ddb972711` |
| `scripts/tests/test_p02_r8_acl_corrections.py` | `046cab90f07f8ce8cb4b031e4a3631e58ead4f0ffb28b4ff05cc7292d38ce836` |
| R8 `topology-contract.json` | `bf599622a2480b17735d953b5fc87e80d8ad144098e9299e378dd6911908e7f9` |
| R8 `handoff.md` | `67229003d70392e69e97002e096069fc8ed1ccbf147f03add59ec80a5a7f0a8d` |
| R8 `offline-checks.json` | `0ba4b8f19c4b7a5a505ce316e4d80a3aa61db9b2d808350a653b24866bef62ee` |
| R1 archive `MANIFEST.sha256` | `6f5a815bde83608d69016d47649f24a20ab848601bc7f8947d75b1bf32efe8c0` |

**EV-001.11 — correction verified; blocking discrepancy устранено.**

Независимый R1→current diff показывает единственное изменение production source: `OUTPUT_ROOT_REL = Path("runtime/exports/p02-r8")`, общий `runtime_output_root()` и использование helper в обоих местах derivation/validation. Путь согласован с неизменённым contract и решением владельца. Exclusive mkdir, отказ при существующем token и receipt-based cleanup сохранены. Два новых regression tests проверяют согласование пути и сохранность существующего synthetic marker.

Все **68/68** файлов R1 archive совпадают с manifest. Среди соответствующих current originals изменены ровно controller, tests, handoff и offline-checks. SQL, HBA, bootstrap script, reader SQL, contract, accepted packet и recovery plan byte-identical R1.

Прочитаны полный R1 safety report, R7 full execution approval, решение владельца и production R7→R8 diff. Помимо уже проверенных ACL/stage-ledger corrections и разделения package/run-state не выявлено изменения export algorithm, Docker endpoint, images, network modes, container mounts или caps.

**Текущие воспроизведённые проверки**

| Команда / проверка | Actual result |
|---|---|
| `D:/Miniconda3/python.exe -B -m unittest scripts.tests.test_p02_r8_acl_corrections -v` | Exit **0**; **12 tests: 11 PASS, 1 SKIP** — Windows symlink privilege unavailable; 8.402 s |
| `D:/Miniconda3/python.exe -B -m scripts.p02_r8_research_export_controller_r8 --preflight-only` | Exit **0**; `READY_FOR_RE-REVIEW`, `runtime_authorized=false`; Docker/DB/real_rows/export=false |
| `D:/Miniconda3/python.exe -B -m unittest scripts.tests.test_p02_r8_r5_topology scripts.tests.test_p02_r8_r4_topology scripts.tests.test_p02_r8_research_export_worker scripts.tests.test_p02_r8_research_export` | Exit **0**; **54 tests, OK**; 13.347 s |
| Read-only hash/diff checks через `D:/Miniconda3/python.exe -B -` | Exit **0**; R1 archive **68/68**; final current metadata pins **4/4** |
| Historical manifest comparison, runtime paths explicitly excluded | R5 **33/33**, offline package **7/7**; R4 **27/28**, historical `PROJECT_STATE.md` differs; 3 runtime entries skipped per R4/R5 manifest |

Real Windows ACL set/readback на новых synthetic directory/file прошёл в текущем R8 suite. Старый R7 correction suite **NOT RUN**; его исторический failure не переклассифицирован. Историческое несовпадение `PROJECT_STATE.md` неблокирующее: mutable status не executable pin.

Одна вспомогательная discovery-команда завершилась **exit 1 / ERROR** из-за моего неверного имени `snapshot-sha256-r5.txt` и Windows glob. Затем прочитан actual `snapshot-sha256.txt`; результаты hash checks выше получены отдельной успешной командой.

**Условия нового grant**

Grant должен связать сохранённый полный текст этого APPROVE и его hash, точный R8 controller, весь actual `runtime_artifact_pins`, unchanged contract, текущий accepted R8 policy packet и решение владельца:

- Packet: `docs/evidence/p02/r8-export/runtime-package/r8-acl-corrections/owner-policy-decisions.md`, SHA-256 `223d73b3204d934bbf785cfb5f2b227bebb86044e9b8ab3152fc15f63d14f6eb`.
- Decision: `docs/decisions/2026-11-05-p02-catboost-execution.md`, SHA-256 `305b08f4a1e6bea9d76566e42bc16c214689a8c4c6cb1ed062b6906d4fb1b57d`.
- Exporter: `d6920dc30c9894d9875905c5b502b146ba2cd4a2a86e4b512fa3ba97f8dcfca3`.
- Worker: `8792b1c595112485caf41ad44068389f11dea8ddc4de215d9158dd7481a8fc43`.
- Audit helper: `2015e6ffd14b3dc1bbe8d120463b8a1ebaba9ea199b072c0baa1c49d7af8f532`.

Обязательны Coordinator provenance, срок действия, новый token и exclusive consumed marker R8. Старые R7 grants неприменимы. Повторное owner approval уже принятой политики не требуется.

Inherited stale metadata (`owner_policy_packet_path` на R5, `key_policy=OPEN`) остаётся неблокирующим только при явной привязке **actual accepted packet и позднего решения** в новом grant. EV-001.7 остаётся известным неблокирующим дефектом `docker_started`; authoritative runtime evidence — receipt и exact resource inspection.

Сохранены loopback-only shared namespace, reader-only SQL, exact mount/config canaries, 11+3 GiB memory, 2 CPUs, 74 698 rows, 250 000 pairs, 64 MiB output и 6 000 s с 120 s cleanup reserve.

**NOT RUN / UNVERIFIED:** Docker, DB, restore, backup body, реальные строки/export, существующий ключ, runtime paths, container bind permissions и настоящий cleanup. Runtime pins под `runtime/` здесь не читались; их exact verification остаётся обязательной перед исполнением. Старый partial output не читался и не изменялся. ML/training этим review не разрешается.

Persistent files reviewer не изменял; synthetic fixtures удалены тестами. Отчёт передан Coordinator; `migration_reviewer` в текущем дереве отсутствует.
