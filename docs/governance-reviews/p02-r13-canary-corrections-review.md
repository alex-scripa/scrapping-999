**APPROVE — один синтетический Docker canary для исправленного пакета R13.** Runtime smoke — **NOT RUN**. Фактические mountinfo, перекрытие PGDATA и очистка Docker daemon — **UNVERIFIED**.

- **EV-001.12 / EV-001.16 — PASS, post-stop Mounts.** В независимой офлайн-пробе с volume, появившимся только после `stop`, раннер выполнил `inspect → stop → inspect`, сохранил все шесть полей volume и вернул `cleanup.postgres=UNVERIFIED_UNEXPECTED_VOLUME`, `cleanup_complete=false`.
- **EV-001.16 — PASS, дочерний процесс.** Windows-регрессии подтвердили завершение и reap активного Python subprocess после ошибок peek и read. При невозможности подтвердить завершение launcher вернул `DOCKER_COMMAND_CLEANUP_UNVERIFIED`. Дополнительная интегрированная проба с этим результатом подтвердила один вызов launcher, отсутствие последующих команд очистки, `cleanup.docker_cli=UNVERIFIED_CHILD_ACTIVE` и `cleanup_complete=false`.

Проверен `master` на HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5` с изменённым рабочим деревом. Runner, тесты и пакет присутствуют как untracked. Сверены текущие хеши runner, тестов, helper и файла плана, хеши Python launcher, Docker executable, metadata и topology contract, а также байтовые хеши прежнего ревью и трёх исторических артефактов. В frozen plan семантическое отличие от предыдущего снимка ограничено SHA runner и производным digest плана. По исходникам сохранены фиксированный локальный endpoint, образы по SHA, `--pull=never`, `--network=none` для PostgreSQL и общий с ним namespace worker, отсутствие bind, publish и явных volume flags, а также одноразовая резервация `O_EXCL` до первого Docker subprocess. [Проверенный план](/D:/project/scrapping-999/docs/evidence/p02/r8-export/runtime-package/r13-runtime-corrections/post-review-corrections/canary-plan.json)

- `D:/Miniconda3/python.exe -B -m unittest scripts.tests.test_p02_r13_synthetic_canary -v` — exit **0**, **26/26 PASS**, 0,780 с. Отдельный прогон четырёх целевых регрессий через тот же `unittest` — exit **0**, **4/4 PASS**, 0,258 с.
- `.tmp-p02-catboost-venv/Scripts/python.exe -B -m unittest scripts.tests.test_p02_legacy_audit -v` — exit **0**, **39/39 PASS**, 0,979 с.
- `D:/Miniconda3/python.exe -B -m scripts.p02_r8_runtime_canary_r13 --plan-only` — exit **0**, `PLAN_ONLY_NOT_EXECUTED`, `docker_calls=false`, точное совпадение JSON с исправленным планом. `D:/Miniconda3/python.exe -B -` для сверки хешей, компиляции в памяти и дополнительных проб — exit **0**. Первая дополнительная mock-проба завершилась exit **1** из-за несовпадающего идентификатора владельца в моей фикстуре. Повтор с согласованным идентификатором завершился exit **0**. Отдельный `py_compile` — **NOT RUN**.

Для одного запуска Coordinator может выдать grant следующей формы в `docs/evidence/p02/r8-export/runtime-package/r13-runtime-corrections/r13-authorizations/synthetic-canary-approved.json`. При проверке grant и каталог consumed runs отсутствовали.

```json
{
  "verdict": "APPROVE",
  "scope": "R13_SYNTHETIC_ONLY_DOCKER_CANARY",
  "script_sha256": "13763b1ad9b5aaca7d7554774725801800dc638a501503f4c2334044c944b176",
  "plan_sha256": "1aad40f8a32ca5bee91ef53f97c95a2abc1adbc5edf07148c549510a0e4bc1d0",
  "run_id": "4f1bc85d2e607a931cf05b64",
  "issued_by_coordinator": true,
  "docker_canary_authorized": true
}
```

Команда из `D:/project/scrapping-999` после выдачи grant

```powershell
& D:/Miniconda3/python.exe -B -m scripts.p02_r8_runtime_canary_r13 --run --run-id 4f1bc85d2e607a931cf05b64
```

Docker, сеть, БД, реальные данные, экспорт и ключ — **NOT RUN**. Постоянных записей в ходе ревью не создано. Acceptance P‑02 остаётся неподтверждённым.
