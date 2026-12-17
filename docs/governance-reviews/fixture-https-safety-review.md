**SAFETY_VERDICT=CHANGES_REQUIRED**

Независимый reviewer: `/root/fixture_https_safety_review`. Read-only проверка frozen snapshot; применён `smoke-verification`. Product/docs/evidence не изменялись. Docker, Maven, backend/БД, сеть, listeners и TLS generation reviewer не запускал.

Branch `master`, HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`; workspace dirty, staged changes отсутствуют.

| Snapshot | Файлов | Независимо вычисленный SHA256 |
|---|---:|---|
| before | 462 | `e637670449c5687bef2321d3a278d3b45152318a53fb437ae8eb5dcdee537b8f` |
| after | 473 | `7cba8d007d80af87c7b8678d9a9baedafc23b8a2f73df82f6ce67bb971dfdaa8` |
| actual | 474 | `12332b14ca1183707d77611c6b17fca8344d0f9dc9cca679e370ffda8ddb5762` |

Все after hashes совпали. Дополнительный actual path — только `docs/evidence/fixture-https-2026-10-30/after-snapshot.json`. Повторная проверка после checks дала тот же actual digest.

Contract SHA256: `5d1080a3914bdfd84420b52ea9c63765841fb219c3affb8dd7e699fc16831ed0`; **177 pinned inputs совпали**. Изменения соответствуют заявленным девяти существующим путям и новому `FixtureHttpsServer`; добавлены текущие handoff/evidence. Удалений нет. Production/POM/SQL/Compose/requirements/acceptance и **99 прежних review/evidence файлов** сохранены. Прежние bytes `PROJECT_STATE.md` и `docs/testing.md` сохранены как prefixes.

**SH-002 — BLOCKING: partial artifact copy обходит sanitization.**

В [scripts/run_fixture_smoke.py:187](/D:/project/scrapping-999/scripts/run_fixture_smoke.py:187) redaction выполняется только после успешного `self.command(['cp', …])`. Если copy записывает часть report files и затем возвращает ошибку либо timeout, управление сразу переходит в `except`: уже записанные файлы остаются с исходным fixture password. Затем они могут попасть в `output-manifest.json`.

Безопасная pure reproduction выполнена через `D:/Miniconda3/python.exe -B -`, с временным fixture под workspace TEMP, без Docker/network. Смоделированный `cp` записал `TEST-partial.xml` с синтетическим паролем и бросил `DockerOperationError`. Фактический exit **0**, наблюдение:

```text
original_failure_preserved True
partial_report_exists True
raw_fixture_secret_remains True
capture_error_recorded True
```

Временный fixture удалён. Это воспроизводимый дефект failure path, а не подтверждение утечки реального секрета.

Минимальная коррекция: обеспечить sanitization либо fail-closed removal частично скопированных artifacts при copy/redaction failure, сохраняя первоначальную Maven ошибку и отдельную capture error. Добавить negative test «partial file written → copy raises», проверяющий отсутствие raw password в оставшихся artifacts. После коррекции repin contract и fresh независимый review; остальные изменения не требуются этим finding.

HTTPS часть проверена: JDK server связывается только с `127.0.0.1`, ephemeral port; три exact PKCS12 store names; фиксированные responses, exact raw routes/methods/query shape, bounded journal/executor. Standard JSSE chain/IP SAN verification и SH-001 transport guards сохранены. Wrong-SAN/untrusted handshake rejection, request count zero и redirect target zero проверяются до upsert. Реальные CatalogHttpClient/parser/normalizer/validator/persistence и содержательные DB/API assertions сохранены.

Pure stage остаётся обязательным до PostgreSQL. Network-none, immutable images, offline/cache verification, PG tmpfs/shared owned namespace, pre-DataSource sentinel, scheduling suppression, cleanup observer и exact-ID/label teardown сохранены.

Фактически повторены из repository root команды `D:/Miniconda3/python.exe -B`:

| Аргументы | Результат |
|---|---|
| `-m unittest discover -s scripts/tests -p test_smoke_preflight.py -v` | exit **0**, **11 tests**, OK |
| `scripts/smoke_preflight.py --spec scripts/smoke/fixture-contract.json --offline` | exit **0**, READY_FOR_SAFETY_REVIEW, runtime=false |
| `scripts/smoke.py` | exit **2**, NOT_RUN, runtime=false |
| `scripts/update_progress_artifacts.py --check` | exit **0**, consistency PASS:47 requirements |

Сохранённые Java14 PASS/28 compiled sources — **предыдущее offline evidence**, reviewer Java не повторял. Прежний actual run остаётся **FAIL/exit1**: pure13 passed, main2 errors, оба owned containers removed, `teardown_errors=[]`.

**Новый grant для указанного contract hash не разрешён.** Entrypoint остаётся прежним, но выполнять его можно только после закрытия SH-002 fresh review и grant на новый exact hash:

```powershell
& D:/Miniconda3/python.exe -B scripts/run_fixture_smoke.py --spec scripts/smoke/fixture-contract.json --execute --approval docs/governance-reviews/fixture-smoke-execution-grant.json
```

Новый runtime **NOT RUN**, TLS/ingestion behavior **UNVERIFIED**. EV-001/MGOV-6 и baseline остаются BLOCKED; acceptance не изменяется.
