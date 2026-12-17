**APPROVE — условный допуск к одному ограниченному R7 runtime**, после явного принятия owner policies и свежего exact one-use Coordinator grant. Это review безопасности планируемого запуска, а не только исправлений; запуск сейчас не разрешён.

Проверенный HEAD: `623f3d494d864e529a3f032c93646ecfe3ef37e5`, dirty workspace. R7 manifest SHA-256 `4efe0cde54513c70b4c71e857ac5fd7e37a5de72992c21c3470f4ae4870b8171`: **19/19 совпадают**. Handoff SHA-256 `375e0cdac4aa21c8ac8eddb3c6cb3b04c3c1e49369fd23ae6827cc581cf66ebd` совпадает; frozen R6 — **14/14**.

Свежие проверки через `D:/Miniconda3/python.exe -B`:

| Команда | Результат |
|---|---|
| `-m unittest scripts.tests.test_p02_r8_r7_corrections` | Exit **0**, **27 tests**, OK |
| `-m unittest scripts.tests.test_p02_r8_r5_topology scripts.tests.test_p02_r8_r4_topology scripts.tests.test_p02_r8_research_export_worker scripts.tests.test_p02_r8_research_export` | Exit **0**, **54 tests**, OK |
| `scripts/verify_p02_r8_r4_preservation.py` | Exit **0**; **31/31**, **36/36**, **7/7**, mismatches отсутствуют |
| R7 controller `--preflight-only` | Exit **0**, `READY_FOR_RE-REVIEW`, runtime authorization **false** |

**EV-001.5/.6 закрыты на уровне production source и offline regressions:** настоящий `main()` использует pins исполняемого R7 controller; grant отвергает подменённый hash до Docker. Cleanup сохраняет проверенный PostgreSQL namespace до restore и использует его при ранних отказах; чужой ID, изменённый namespace и конфликт canary сохраняют отказ от удаления.

Проверены также наследуемые ограничения: PostgreSQL `network=none`, worker в namespace точного PostgreSQL ID, loopback-only routes/listen, отсутствие опубликованных портов, точные mounts/images/resources, отдельный bootstrap secret, ограниченный reader, read-only SELECT, ACL/ownership checks, сохранение успешного output и общий cleanup deadline. EV-001.1–4 не восстановились.

**EV-001.7 — FAIL, неблокирующая диагностика:** exception handler `main()` проверяет глобальный класс через `"DockerRuntime" not in locals()`, поэтому поле `docker_started` может ошибочно сообщать `false` после начала runtime. Для фактического состояния использовать receipt и exact container inspection; это поле не является evidence отсутствия контейнеров.

Допуск охватывает только описанный local export pinned snapshot с существующими caps и canaries, без working DB, внешней сети, downloads, training или upload. **Ещё один полный safety review после принятия владельцем неизменённых proposals не нужен.** Допустимы запись решения/status и соответствующие обновлённые hashes в grant; изменения executable source, SQL, topology, mounts или caps требуют повторного review.

Docker/DB, реальные ACL/bind permissions, restore/export и runtime cleanup — **NOT RUN / UNVERIFIED**. Никаких реальных ключей, backup-body reads или persistent edits не выполнялось. Product acceptance не повышается. Coordinator уведомлён; `migration_reviewer` в дереве агентов отсутствует.
