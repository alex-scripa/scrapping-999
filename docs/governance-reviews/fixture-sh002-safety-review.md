**SAFETY_VERDICT=APPROVED_FOR_STAGED_EXECUTION**  
**SH-002=CLOSED**

Независимый reviewer: `/root/fixture_sh002_safety_review`; применён `smoke-verification`. Проверка read-only; записи только во временные test fixtures, удалённые после проверки. Docker, Maven, backend/БД, сеть, TLS generation и listeners не запускались.

Branch `master`, HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`; workspace dirty, staged changes отсутствуют.

| Snapshot | Файлов | Независимый SHA256 |
|---|---:|---|
| before | 475 | `dcae2aa151e6886971619a946b441bea0c5df2a384b2eaee72ff90912cf54f32` |
| after | 482 | `fdc63f7f69ce0ac1c2dcd943daefc1397e648635e856afd700c61b6473c12d0d` |
| actual | 483 | `0ac30889f4977272548f6edda947ae73ff46738e08057268067b5a8fdcc6f139` |

Все after hashes совпали. Единственный дополнительный actual path — `docs/evidence/fixture-sh002-2026-10-30/after-snapshot.json`. После проверок actual digest тот же.

Contract SHA256: `6c4fbf7e98034919973c0b02ce17956a9ef78c3a37ea11230cd2ee7fcfc4d217`; **177 pinned inputs совпали**.

Относительно before изменены только `scripts/run_fixture_smoke.py`, `scripts/tests/test_smoke_preflight.py`, `scripts/smoke/fixture-contract.json`; удалений нет. Java HTTPS/main, POM, SQL, Compose, прежние reports/evidence, requirements и acceptance сохранены.

В `execute_with_reports` вложенный `finally` обрабатывает partial copy при exception/timeout. Capture разрешён после exact runner ID/label проверки в новый direct child owned run directory. Sanitizer использует `lstat`, удаляет link/reparse/special/hardlink entries без записи через них; обычные файлы редактирует и проверяет, при read/write/redaction failure удаляет точный artifact. Ошибки отдельных entries агрегируются; обход других файлов продолжается. Исходная Maven exception сохраняется, capture/redaction diagnostics записываются отдельно. Capture failure после успешного Maven также завершает выполнение ошибкой. Рекурсивного удаления shared/outside targets нет.

Независимая stdin reproduction имитировала partial copy exception, timeout, read failure и write failure. Финальный exit **0**: во всех четырёх случаях `primary_preserved=True`, `raw_secret=False`, `capture_error=True`, `outside_unchanged=True`; при read/write failure artifact удалён. Временный fixture удалён.

Первая расширенная reproduction завершилась **ERROR/exit1** при создании дополнительного настоящего hardlink: WinError 5. Этот OS-level сценарий **UNVERIFIED**; четыре обязательных сценария затем повторены успешно отдельным запуском.

Фактические команды из repo root через `D:/Miniconda3/python.exe -B`:

| Аргументы | Результат |
|---|---|
| `-m unittest discover -s scripts/tests -p test_smoke_preflight.py -v` | exit **0**, 13 tests, OK |
| `scripts/smoke_preflight.py --spec scripts/smoke/fixture-contract.json --offline` | exit **0**, READY_FOR_SAFETY_REVIEW, runtime=false |
| `scripts/update_progress_artifacts.py --check` | exit **0**, consistency PASS:47 requirements |
| `-` — независимая reproduction | exit **0**, четыре сценария подтверждены |

Предварительно проверенные JDK loopback HTTPS/PKCS12, exact routes/redirect guards, real pipeline, network-none, PG в owned namespace/tmpfs, sentinel до DataSource/Flyway и cleanup interception сохранены.

Coordinator может создать новый grant: `verdict=APPROVE`, `runtime_authorized=true`, exact contract SHA выше, `independent_reviewer` — данный reviewer и путь сохранённого дословного отчёта. Старый grant не подходит. После сохранения отчёта и повторного совпадения pinned inputs разрешён один bounded staged запуск:

```powershell
& D:/Miniconda3/python.exe -B scripts/run_fixture_smoke.py --spec scripts/smoke/fixture-contract.json --execute --approval docs/governance-reviews/fixture-smoke-execution-grant.json
```

Новый runtime **NOT RUN**, TLS/ingestion behavior **UNVERIFIED**. EV-001/MGOV-6 и baseline остаются **BLOCKED pending execution and independent evidence/migration reviews**. Migration PASS и product acceptance не объявляются.
