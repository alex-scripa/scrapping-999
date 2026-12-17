**APPROVE — один синтетический диагностический запуск R13 `capability-diagnostic-r2` после выдачи точного grant координатором.**

- **EV-001, форма и очистка capability — PASS офлайн.** Семь независимых mock-проб через фактический `_inspect` подтвердили `POSTGRES_INSPECT_CONTRACT_MISMATCH` и `issues=["capability_allowlist"]` для числа, смешанного списка, словаря с ключами allowlist, строк с переводом строки в обоих полях, полного набора с префиксом `CAP_` и `CapDrop=null`. Диагностика содержит только `CapAdd` и `CapDrop`. Некорректные значения сведены к форме и размеру, а валидные токены сохранены без нормализации. `_inspect` проверяет созданный PostgreSQL до команды `start`.
- **Предыдущие проверки безопасности и одноразовый запуск — PASS офлайн.** В runner проверены фиксированный локальный Docker endpoint, SHA образов, `--pull=never`, `--network=none` для PostgreSQL, общий namespace worker, отсутствие bind, publish и явных volume flags. Регрессии post-stop Mounts и завершения дочернего процесса прошли. Маркер предыдущего запуска `4f1bc85d2e607a931cf05b64` существует, старый grant отклонён с `INDEPENDENT_CANARY_AUTHORIZATION_MISMATCH`. Резервация `O_EXCL` выполняется до первого Docker subprocess.
- HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`, рабочее дерево изменено. Runner, тест и пакет присутствуют как untracked. Все семь записей manifest, байтовое совпадение снимка с рабочими файлами, хеши Python и Docker executable проверены. SHA-256 manifest `2c98c7c07fe8849ead362ef7b8e36a7d925fbed23d389aa1e331508a48b77da3`. В планах относительно R1 и ранее одобренного пакета изменились только SHA runner и digest плана. Побайтовый diff исходников с R1 — **UNVERIFIED**, в сохранённом пакете R1 закреплены их хеши.

`D:/Miniconda3/python.exe -B -m unittest scripts.tests.test_p02_r13_synthetic_canary -v` — exit **0**, **29/29 PASS**. `.tmp-p02-catboost-venv/Scripts/python.exe -B -m unittest scripts.tests.test_p02_legacy_audit -q` — exit **0**, **39/39 PASS**. Независимые пробы `_inspect` через `D:/Miniconda3/python.exe -B -` — exit **0**. `D:/Miniconda3/python.exe -B -m scripts.p02_r8_runtime_canary_r13 --plan-only` — exit **0**, `PLAN_ONLY_NOT_EXECUTED`, `docker_calls=false`, JSON совпал с закреплённым планом. Первая обёртка сверки плана вышла с **1** на проверке завершающего перевода строки. Повтор подтвердил точное содержимое JSON без краевых пробелов. Компиляция в памяти прошла, отдельный `py_compile` — **NOT RUN**.

Координатор может выдать следующий grant в `docs/evidence/p02/r8-export/runtime-package/r13-runtime-corrections/r13-authorizations/synthetic-canary-approved.json`. Для нового ID маркер резервации и отчёт отсутствовали в момент проверки.

```json
{
  "verdict": "APPROVE",
  "scope": "R13_SYNTHETIC_ONLY_DOCKER_CANARY",
  "script_sha256": "6a0ce294f6b9bc96ded84cdeac4278e2af64e8c3f606e757940addf982eb5cec",
  "plan_sha256": "2bf123fb3b7173be4cdcd4ca0e46d1b4d8e2ea6de83cc8ee05d2696147d873f4",
  "run_id": "5809e4fda4b436ec4e66041c",
  "issued_by_coordinator": true,
  "docker_canary_authorized": true
}
```

Команда из `D:/project/scrapping-999` после выдачи grant

```powershell
& D:/Miniconda3/python.exe -B -m scripts.p02_r8_runtime_canary_r13 --run --run-id 5809e4fda4b436ec4e66041c
```

Docker, сеть, БД, ключи и реальные данные — **NOT RUN**. Фактические capability поля Docker, mountinfo и очистка нового запуска — **UNVERIFIED**. В ходе ревью постоянных записей не создано. Acceptance P‑02 остаётся неподтверждённым.
