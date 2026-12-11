**APPROVE — один синтетический запуск R13 `capability-inspect-correction-r1` после выдачи точного grant координатором. Блокирующих EV-001 нет.**

- **EV-001, расхождение в представлении capabilities — PASS офлайн.** Сохранённый отчёт R2 `5809e4fda4b436ec4e66041c` фиксирует `CapAdd=[CAP_CHOWN,CAP_DAC_OVERRIDE,CAP_FOWNER,CAP_SETGID,CAP_SETUID]` и `CapDrop=[ALL]` на стадии `created`. Исторический запуск завершился `SYNTHETIC_CANARY_FAILED` до `start`, с `cleanup.postgres=ABSENT` и `cleanup_complete=true`. Маркер потребления R2 существует.
- Побайтовый diff с одобренным runner R2 показывает два изменения: добавлен отдельный список из пяти измеренных `CAP_`-имён и подключён к PostgreSQL inspect. Тесты через фактический `_inspect` принимают измеренный набор и отклоняют лишнюю capability и смешанные формы с `capability_allowlist`. Аргументы `--cap-add`, пустой `CapAdd` для worker, `CapDrop=[ALL]`, сетевые и mount-ограничения, лимиты и правила очистки совпадают с одобренным runner.
- Проверен `master` на HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5` с изменённым рабочим деревом. Runner, тест, helper и пакет присутствуют как untracked. Сверка `D:/Miniconda3/python.exe -B -` завершилась exit **0**. Все 11 записей manifest, байтовое совпадение с рабочими и архивными источниками и SHA-256 обоих исполняемых файлов подтверждены. SHA-256 manifest `dd9c870a74102d366022b3c303747119227b7d4d7f0328fe8bdcb43c8e8113f5`. В плане относительно R2 изменились только SHA runner и digest плана.
- `D:/Miniconda3/python.exe -B -m unittest scripts.tests.test_p02_r13_synthetic_canary -q` — exit **0**, **31/31 PASS**. `.tmp-p02-catboost-venv/Scripts/python.exe -B -m unittest scripts.tests.test_p02_legacy_audit -q` — exit **0**, **39/39 PASS**. `D:/Miniconda3/python.exe -B -m scripts.p02_r8_runtime_canary_r13 --plan-only` — exit **0**, `PLAN_ONLY_NOT_EXECUTED`, `docker_calls=false`, stdout совпал с замороженным JSON после удаления завершающего перевода строки. Компиляция в памяти прошла. Отдельный `py_compile` — **NOT RUN**.

Точный grant для `docs/evidence/p02/r8-export/runtime-package/r13-runtime-corrections/r13-authorizations/synthetic-canary-approved.json`. Для нового ID отчёт и маркер резервации отсутствовали в момент проверки.

```json
{
  "verdict": "APPROVE",
  "scope": "R13_SYNTHETIC_ONLY_DOCKER_CANARY",
  "script_sha256": "a5d5d59b2b68f5a171d86d992935bedbbd3136045ffa0fe1c93c322ac755cf11",
  "plan_sha256": "66b368d9ecaf9e6642ba3e948ba094b0a64da9f2283edbd323f57af18934bac7",
  "run_id": "63100c44df9c4d89bd09bb4c",
  "issued_by_coordinator": true,
  "docker_canary_authorized": true
}
```

Команда из `D:/project/scrapping-999` после выдачи grant:

```powershell
& D:/Miniconda3/python.exe -B -m scripts.p02_r8_runtime_canary_r13 --run --run-id 63100c44df9c4d89bd09bb4c
```

Docker, сеть, БД и доступ к ключам в ходе ревью — **NOT RUN**. Runtime-изоляция и очистка нового запуска — **UNVERIFIED**. Grant и постоянные записи в ходе ревью не создавались. Acceptance P‑02 остаётся неподтверждённым.
