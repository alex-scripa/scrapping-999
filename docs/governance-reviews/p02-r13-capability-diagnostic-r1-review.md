**BLOCK — однократный синтетический запуск R13 `capability-diagnostic-r1`.** Проверены runner SHA-256 `938e0e4376e17aea1c373057685001edd31e92bddb7533cf10a34c79b3e229bf` и digest плана `4593bdc7ca4ea25d58d5a17dd138b8f6634af6b8a83e96478b20eee3248cf919`.

- **EV-001 — FAIL, обработка `CapAdd` до диагностического отчёта.** `_inspect` вызывает `check_inspect` до ограниченного форматирования. В независимой офлайн-пробе `CapAdd=7` и `CapAdd=["CAP_CHOWN",7]` вызвали `TypeError`, оставив `inspect_checks` пустым. Словарь с ключами из allowlist и значениями `false` дал `issues=[]` на валидной фикстуре PostgreSQL. Таким образом, некорректная форма может пройти проверку и допустить переход к запуску PostgreSQL. Тест форматирования вызывает helper напрямую и пропускает этот путь. [Проверка capability](/D:/project/scrapping-999/scripts/p02_r8_runtime_canary_r13.py:379) · [Формирование отчёта](/D:/project/scrapping-999/scripts/p02_r8_runtime_canary_r13.py:636)
- **EV-001 — FAIL, очистка диагностических значений.** Новый блок ограничен двумя полями, 64 элементами и 128 символами на строку. Проба с `CapAdd=["synthetic-non-capability\ntext"]` показала, что значение попадает в отчёт целиком. JSON экранирует перевод строки, содержимое при этом сохраняется. [Форматирование capability](/D:/project/scrapping-999/scripts/p02_r8_runtime_canary_r13.py:343)

Проверен HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5` с изменённым рабочим деревом. Runner, тест и пакет присутствуют как untracked. Хеши пакета и сохранённого отчёта совпали. Обратное преобразование двух диагностических фрагментов runner воспроизвело SHA-256 ранее одобренного runner `13763b1ad9b5aaca7d7554774725801800dc638a501503f4c2334044c944b176`. В JSON плана изменились только SHA runner и производный digest. Побайтовый diff теста относительно прежней версии **UNVERIFIED**.

- `D:/Miniconda3/python.exe -B -m unittest scripts.tests.test_p02_r13_synthetic_canary -v` — exit **0**, **28/28 PASS**, 0,814 с.
- `D:/Miniconda3/python.exe -B -m scripts.p02_r8_runtime_canary_r13 --plan-only` — exit **0**, `PLAN_ONLY_NOT_EXECUTED`, `docker_calls=false`, JSON совпал с закреплённым планом.
- `D:/Miniconda3/python.exe -B -` для сверки хешей, компиляции в памяти и офлайн-проб — exit **0**. Первая проба завершилась exit **1** из-за отсутствующей инициализации фикстуры. Повтор с инициализированной фикстурой воспроизвёл находку. Отдельный `py_compile` — **NOT RUN**.

Сохранённый запуск `4f1bc85d2e607a931cf05b64` имеет статус `SYNTHETIC_CANARY_FAILED`. Отчёт фиксирует `capability_allowlist` на созданном PostgreSQL и `cleanup.postgres=ABSENT`. Фактические `CapAdd`/`CapDrop` — **UNVERIFIED**. Маркер потребления присутствует, а старая выдача для текущих pins отклоняется с `INDEPENDENT_CANARY_AUTHORIZATION_MISMATCH`.

Заблокированная команда из `D:/project/scrapping-999` с проверенным свободным кандидатом run ID:

```powershell
& D:/Miniconda3/python.exe -B -m scripts.p02_r8_runtime_canary_r13 --run --run-id 4cf5fcd35593453e854cf19d
```

После исправления и нового независимого APPROVE grant в `r13-authorizations/synthetic-canary-approved.json` должен содержать ровно `verdict="APPROVE"`, `scope="R13_SYNTHETIC_ONLY_DOCKER_CANARY"`, `script_sha256` и `plan_sha256` нового проверенного снимка, `run_id` из команды, `issued_by_coordinator=true` и `docker_canary_authorized=true`. Кандидат не зарезервирован, grant не выдан.

Docker, сеть, БД, ключи и реальные данные в ходе ревью — **NOT RUN**. Постоянные файлы не изменялись. Acceptance P‑02 остаётся неподтверждённым.
