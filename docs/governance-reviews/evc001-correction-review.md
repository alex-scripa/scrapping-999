**Независимый evidence review EV-C001 — CLOSED только как документальная коррекция.**

Дата: 2026-10-30, завершение 08:18:32 UTC / 10:18:32 Europe/Bucharest. Роль `evidence_verifier`, новый контекст `fork_turns=none`; проверяемые изменения не писал. Получатель: Coordinator для дословного сохранения и передачи fresh `migration_reviewer`.

**Revision и snapshot**

Cwd `D:/project/scrapping-999`; branch `master`; HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`. Дерево dirty: 51 modified tracked, 180 untracked files; staged paths отсутствуют.

Собственным Python через stdin (`D:/Miniconda3/python.exe -B -`) независимо пересчитаны manifests и фактические bytes. Алгоритм: sorted unique existing Git cached/others non-ignored paths; digest UTF-8 `path + NUL + lowercase SHA256 + LF`.

| Snapshot | Files | Пересчитанный digest |
|---|---:|---|
| EV-C001 before | 362 | `f4914e26908bdfab110ed0fc013bdb8871ba4ebce40645cd5073a3549908d4b8` |
| EV-C001 after, исключён только self | 365 | `c867155d583f475cab3080c3e47034447d1ed355b289c5b6f74a3098e0fda962` |
| Actual, включая after self | 366 | `0bdcf5a6264f0593d5fdecc3dfa0b7bf805050d1b0afe64f4af5c484da9e887e` |

Actual без `docs/evidence/evc001-2026-10-30/after-snapshot.json` **полностью совпадает** с after manifest. SHA256 самого after-файла: `04f8803e01dc8f3bce966691d283ac70282f18fe655205bd2911f47446609553`.

Повтор hashing перед завершением дал тот же результат. Ignored artifacts, БД и секреты manifest не охватывает.

**Actual scope**

Изменены только:

- `docs/smoke-remediation-plan.md`;
- `PROJECT_STATE.md`, независимо подтверждено append-only дополнение.

Добавлены только:

- `docs/governance-reviews/evc001-correction-handoff.md`;
- `docs/evidence/evc001-2026-10-30/{before-snapshot.json,after-snapshot.json,checks.json}`.

Удалений нет. Остальные **360 before paths неизменны**, включая **204 product files**: backend 153, frontend 45, ml 6. Requirements, acceptance, прежние reports/evidence/snapshots, skills, roles и scripts сохранены.

Previous EV-005 after → новый before: modified/deleted=0; добавлены только прежний after self и Coordinator report-intake `docs/governance-reviews/ev005-correction-review.md`. Граница предыдущего snapshot отражена корректно.

**Основания закрытия EV-C001**

Прочитаны исходники `ListingValidator`, `DetailProcessingService`, `CatalogHttpClientConfiguration`, `CatalogHttpClient`, `GlobalRequestLimiter`, BNM client; исходный finding, correction plan/state/handoff/checks.

Validator действительно требует HTTPS; detail загружается реальным client перед validation/BNM/persistence. RestClient использует `SimpleClientHttpRequestFactory` без TLS override.

План теперь конкретно задаёт:

- canonical detail URL `https://127.0.0.1:<fixture-https-port>/detail/fixture-sale-1`, тот же HTTPS listener для BNM;
- WireMock bound только на loopback, без plain HTTP detail/BNM listener;
- certificate с **iPAddress SAN=127.0.0.1**, server-auth usage, validity и проверяемой цепочкой;
- отдельный PKCS12 truststore только с fixture CA для отдельной smoke JVM, передаваемый до TLS initialization;
- сохранение hostname/certificate verification; запрет trust-all, permissive verifier и изменения production/cacerts;
- будущие TLS artifacts, hashes, offline identity/alias/chain checks и fail-closed prerequisites;
- negative cases: HTTP URL rejected offline, wrong IP SAN и untrusted issuer rejected настоящим TLS client; positive probe тем же client.

JSSE/Surefire propagation и WireMock compatibility честно остаются **UNVERIFIED preparation prerequisites**. Loopback probes явно отделены от pure offline checks. Исполненный harness для закрытия документального EV-C001 не требуется.

Сохранились network-none/owned disposable DB, pre-Flyway identity, независимая scheduled-cleanup suppression/review, bounded lifecycle и gates G0–G4. Полнота MGOV-6 не сведена к двум proposed tests. Материальных новых findings в этой ограниченной проверке нет.

**Реальные проверки и пределы**

| Собственная проверка | Exit | Результат |
|---|---:|---|
| Git branch/HEAD/status/index | 0 | Identity/status выше |
| `git config --get core.hooksPath` | 1 | stdout пустой, значение отсутствует |
| Python stdin hash/delta/assertions, включая повтор | 0 | Exact snapshot/scope подтверждены |
| Python stdin append-only/link/path checks | 0 | 14 plan links существуют; 11 предложенных новых source/config/fixture files отсутствуют |
| `D:/Miniconda3/python.exe -B scripts/update_progress_artifacts.py --check` | 0 | `Governance consistency PASS: 47 requirements` |

Первые login-shell calls вывели conda profile **ERROR** при общем exit 0; последующие выполнены с `login=false`. Это не product failure.

Writer `checks.json` прочитан; hash/scope/validator claims независимо воспроизведены, историческая последовательность запусков отдельно UNVERIFIED. Smoke placeholder прочитан, **не запускался**. Backend/БД/Docker/Maven/network/TLS generation, regression suites и scope checker — **NOT RUN здесь**.

**Сохраняемые ограничения**

EV-001/MGOV-6 и baseline остаются **BLOCKED**; smoke **NOT CONFIGURED / NOT RUN**, runtime cleanup isolation не доказана. EV-002–004 и OP-01…10 остаются unresolved; MGOV-4/9 и остальные обязательные gates сохранены. Все 47 acceptance statuses — «Неподтверждено», файл неизменён.

Migration/product PASS или COMPLETE не объявляются. Файлы мной не изменялись.
