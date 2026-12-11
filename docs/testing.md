# Testing / evidence policy

Текущий интегрированный P-01 результат: [R6](evidence/smoke-20261104T070940Z-768605d8/result.json) прошёл 15 safety + 3 main tests без failures/errors/skips и независимо сверил [bounded claims/residuals](governance-reviews/p01-integrated-r6-result-review.md). Actual OSM parser прошёл 2/2 без пропусков в локальном pinned image; отдельная [временная importer/PostgreSQL транзакция](evidence/p01-integrated-stabilization/p01-geo-db-3ab3cae15e4c4f45ae459b1538f16a0f/events.json) прошла. [Crosswalk](evidence/p01-integrated-stabilization/criterion-crosswalk.md) остаётся источником критериального остатка, P-01 exit acceptance ещё не присвоен.

Актуальный P-01 пакет HTTP limiter: [исполнение и границы](evidence/p01-http-limiter-2026-11-03/execution.md), [offline focused Maven output](evidence/p01-http-limiter-2026-11-03/maven-focused-tests.txt), [independent PASS review](governance-reviews/p01-http-limiter-result-review-2.md): 7/7 tests. Проверены общий limiter между клиентами/retries, 200/min→300ms spacing, bounded retries, Retry-After seconds/date, anti-bot stop и interruption concurrency regression. Изменение production исправляет permit over-release. Только code/test scope: NFR-001/OWN-025/REQ-004 и P-01 остаются unaccepted; backend app/DB/live HTTP/deployment не запускались.

Актуальный UI tables package: [14-table inventory](evidence/p01-ui-tables-2026-11-03/table-inventory.md); [initial FAIL and corrected scoped result](governance-reviews/p01-ui-tables-result-review.md); [supplemental GR-001 recheck](governance-reviews/p01-ui-table-gr001-postcheck-rereview.md). Run `evidence/smoke-20261103T193154Z-66eb0745/result.json` dynamically verifies sorting/pagination/NULL/ties across four server-paginated API tables on disposable DB (exit0,15 safety+3 suites/0 failures/errors/skips); exact owned-label postcheck sidecar is `evidence/p01-ui-table-gr001-result-review/docker-owned-label-postcheck.json`. Three earlier failed fixture attempts remain preserved and are not current PASS evidence. Scoped GR-001 is CLOSED; NFR-004 and P-01 acceptance stay unconfirmed/in progress.

Актуальный P-01 результат: [VERIFIED_DATASETS_REPRODUCIBILITY_PACKAGE](governance-reviews/p01-datasets-result-review.md) по [изолированному run](evidence/smoke-20261030T182355Z-58f9c873/result.json):15safety+2main/0failures/errors/skips, V21 onlydisposable. Подтверждён experimental historical/rental selection/replay, не final train admission/MLquality/OP-03. Старые NOT RUN/UNVERIFIED ниже описывают подготовку до исполнения; workingDB/deployment/training не обновлялись. P-01 IN_PROGRESS.

Актуальный P-01 result: [VERIFIED_QUEUE_SCHEDULER_PACKAGE](governance-reviews/p01-queue-scheduler-result-review.md), [actual run](evidence/smoke-20261030T175435Z-072130e9/result.json):15safety+2main/0failures/errors/skips. GR-001 production requeue и EV-001-P01-QS-01 закрыты. Проверены controlled production methods и segment watermark restart/overlap, не real-clock recurring cron/per-page offsets. P-01 IN_PROGRESS; старые NOT RUN/OPEN GR-001 ниже исторические.

Актуальный результат P-01: [availability/transitions + HTTP restoration independently verified](governance-reviews/p01-availability-result-review.md), [final run](evidence/smoke-20261030T164858Z-4e22b13b/result.json):15safety+2main/0failures/errors/skips. EV-001-P01-AV-01 CLOSED. GR-001 остаётся в следующем scheduler/queue пакете: explicit fixture requeue не доказывает автоматический повторный обход снятых. P-01 IN_PROGRESS, acceptance не повышена. Старые NOT RUN ниже — исторические.

Актуальная P-01 evidence: [retain-all package independently verified](governance-reviews/p01-retention-result-review.md), [run](evidence/smoke-20261030T135806Z-313a47ed/result.json): 15 safety + 2 main tests,0failures/errors/skips,rows2→2/API2 и owned teardown. Historical cutoff/cleanup2→1 ниже описывает прежний migration smoke, не текущую retention policy. Это не весь carried regression и не P-01 Exit Gate.

> Текущая migration boundary по [owner decision 2026-10-30](decisions/2026-10-30-governance-boundary.md): governance-only MGOV, actual narrow smoke + independent evidence, fresh migration review. Полный оставшийся product regression **перенесён, обязателен и блокирует product release**, а не выполнен/отменён/N/A; [mapping в первую стабилизацию](#перенесённый-обязательный-regression--первый-этап-стабилизации). Прежние MGOV-6 statements ниже описывают historical gate до нового owner decision; соответствующие requirements/acceptance не менялись.

> Актуальный результат ограниченного harness 2026-10-30: [smoke-20261030T102452Z-49e20c3e/result.json](evidence/smoke-20261030T102452Z-49e20c3e/result.json) — exit 0, Linux offline safety 15/0/0/0, main 2/0/0/0; isolated ingestion→persistence→GET API и explicit cleanup/cutoff. [Независимая проверка](governance-reviews/fixture-runtime-evidence-review.md) — VERIFIED_NARROW_SMOKE, не baseline/product PASS. Прежние NOT CONFIGURED/NOT RUN ниже относятся к Session C; текущие wrappers по умолчанию остаются NOT_RUN, а выполнение требует exact safety grant. Failed/UNAVAILABLE предыдущих попыток сохранены отдельно, не заменены. Полный состав MGOV-6/regression/UI/ML здесь не объявляется пройденным.

Дата 2026-10-30, [baseline](migration-baseline.md). Текущий результат: [writer-checks](evidence/migration-2026-10-30/writer-checks.json). Команды ниже различают реально выполненные и будущие; документ не свидетельствует о PASS. Canonical Python этого Windows workspace: `D:\Miniconda3\python.exe`; shell calls с `login=false` избегают сломанного conda startup profile. `python` Store alias не используется.

## Governance / safe offline checks

В root:

```powershell
$env:PYTHONIOENCODING='utf-8'
$env:TEMP='D:\project\scrapping-999\runtime\governance-test-tmp'
$env:TMP=$env:TEMP
# Создать этот пустой disposable temp directory перед tests, если отсутствует.
& D:\Miniconda3\python.exe -B scripts/update_progress_artifacts.py --write-summary
& D:\Miniconda3\python.exe -B scripts/update_progress_artifacts.py --check
& D:\Miniconda3\python.exe -B -m unittest discover -s scripts/tests -v
& D:\Miniconda3\python.exe -X utf8 -B -m unittest discover -s governance-migration-kit/tests -v
& D:\Miniconda3\python.exe -B governance-migration-kit/scripts/install_skills.py --repo .
& D:\Miniconda3\python.exe -B governance-migration-kit/scripts/install_agents.py --repo .
& D:\Miniconda3\python.exe -B scripts/check_migration_scope.py
```

Начальные tests без workspace TEMP завершились WinError 5; повтор kit без -X utf8 выявил locale-dependent fixture reads/writes. После явного workspace TEMP и UTF-8 kit прошёл без изменения исходников. Это process environment только текущей команды, не изменение sandbox. Installer tests вызывают apply только внутри TemporaryDirectory fixture, не в настоящей .codex. Полные попытки сохранены в writer-checks; первые длинные error outputs были усечены инструментом.

Validator адаптирован из kit: поддерживает стабильные OWN-/TECH- без alias/переименования, проверяет exact membership и duplicates в details/table, statuses и stale summary; процент product readiness не вычисляет. Он **не** доказывает behavioral completion, provenance truth или полноту product scope. Local tests проверяют пропущенный OWN/TECH, duplicate/unknown/status/evidence и write-on-error. Kit tests проверяют kit, не установленный validator; поэтому запускаются оба набора.

Scope checker проверяет input manifest → текущий content, HEAD/branch/index/hooksPath, existing skills/roles/source immutability и ID/SC/milestone/link integrity. Только AGENTS.md/README.md/docs/README.md допускают additive изменения существующих файлов; новые paths строго перечислены. Финальный manifest создаётся отдельным `--write-manifest` после завершения writer docs, без записи самого себя в digest.

## Product checks / команды и пределы

| Команда / cwd | Что проверяет / side effects | Статус Session C |
|---|---|---|
| `& D:\Miniconda3\python.exe -B -m unittest discover -s ml/geo -p test_import_osm_pois.py -v` / root | Offline categories и маленький OSM fixture; test_reads_nodes_and_area_from_osm_fixture SKIP если osmium отсутствует; не вызывает import_pois/БД | Реальный результат writer-checks; не весь REQ-010 |
| `.\mvnw.cmd test` / backend | Java 25; Maven deps/build writes; default исключает manual-smoke; integration @Testcontainers(disabledWithoutDocker=true) может SKIP | NOT RUN; до запуска проверить каждый selected test и изоляцию |
| `pnpm build` / frontend | package script vue-tsc -b && vite build; пишет build artifacts, требует deps | NOT RUN; нет test script, build не UX smoke |
| `pnpm install --frozen-lockfile` / frontend | network/dependency installation | NOT RUN |
| `.\mvnw.cmd -Pmanual-smoke test` / backend | ManualCatalogSmokeTest/SampleAuditTest имеют live 999.md/БД side effects | NOT RUN, не safe smoke |
| `docker compose up --build -d` / root | Persistent postgres_data, Flyway, background jobs/cleanup | NOT RUN, не isolated test harness |
| OSM import / geo rebuild / API backfill / training / deployment | DB writes, TRUNCATE/import, network/resources/изменение продукта | NOT RUN |

Исторические XML: reviewed mixed directory 21 XML/70 tests/1 failure/0 errors/0 skipped; это не один run и не current PASS. Старые sample audit/PBF/dump не переносились и не использованы как актуальное acceptance. В новом run всегда отдельно executed/skipped, environment/image/schema identity и sanitized artifacts; skip ≠ PASS.

## Historical Session C smoke — NOT CONFIGURED / BLOCKED at that snapshot

Adapters `scripts/smoke.sh`, `scripts/smoke.ps1`, `scripts/smoke.py` содержат только NOT CONFIGURED и exit **2**. В этой среде Windows PowerShell отказал в запуске .ps1 (execution policy), Git bash завершился NtCreateDirectoryObject access denied до исполнения .sh. Политики/sandbox не менялись. Portable invocation `& D:\Miniconda3\python.exe -B scripts/smoke.py` исполнил placeholder с exit 2. Это не backend и не end-to-end smoke. Backend/DB не запускаются.

Этот абзац и numbered MGOV-6 scope ниже — историческая запись Session C. Текущие adapters/harness подготовлены отдельным разрешением владельца; фактические проверки и пределы приведены в следующем разделе. Старые результаты не переобозначены новым run.

Будущий короткий vertical critical path (до реализации harness — спецификация):
1. До backend старта доказать disposable DB/volume, новые fixture credentials без .env, fixture HTTP routes только loopback и запрет egress; выключены startup и scraping schedule.
2. Отдельно доказать предотвращение независимого DiscoveryObservationService cleanup; scraping.schedule.enabled=false недостаточно. Для **намеренной** проверки cleanup использовать только disposable fixture observations, проверить API cutoff до физической очистки и exact DELETE result. Default 30 дней конфликтует F13; не настраивать на действующей БД.
3. Малые catalog/detail/currency fixtures для apartments/houses, sale/daily/monthly; повторный discovery не создаёт дубль source identity; detail→listing/history→GET API; sale/rental transition и source-vs-FX события.
4. First404/confirmed/restored/network error, ownership recovery/checkpoints/frozen rows; server sort/pagination/NULL, затем UI keyboard/default/direction smoke. Нет существующего полного harness — gap, не добавить product tests в migration.
5. Deterministic expected outputs, timeout, cleanup **только конкретного disposable test namespace** даже при failure; artefacts с schema/image/fixture/version/hash/exit/skips; не удалять общие volumes.
6. После безопасной реализации — фактический запуск с независимым evidence_verifier. До этого MGOV-6 exit gate не выполнен; baseline acceptance BLOCKED.

## Fixture harness preparation 2026-10-30 — READY_FOR_SAFETY_REVIEW / smoke NOT RUN

Владелец отдельно разрешил подготовку harness и ограниченный запуск после независимого подтверждения изоляции. Writer выполнил только подготовку и offline checks. [Handoff](governance-reviews/fixture-harness-handoff.md), [проверки](evidence/fixture-harness-2026-10-30/preparation-checks.json), [exact contract](../scripts/smoke/fixture-contract.json). Baseline, EV-001/MGOV-6 остаются BLOCKED; 47 acceptance statuses не менялись.

В root, без Docker daemon/DB/HTTP/TLS listeners:

```powershell
& D:/Miniconda3/python.exe -B scripts/smoke_preflight.py --spec scripts/smoke/fixture-contract.json --offline
& D:/Miniconda3/python.exe -B -m unittest discover -s scripts/tests -p test_smoke_preflight.py -v
& D:/Miniconda3/python.exe -B scripts/smoke.py
```

Preflight проверяет exact source/fixture и cached-image metadata hashes. Exit 0 означает только готовность к safety review; missing prerequisite — UNAVAILABLE/2, изменённый input — FAIL/1. Adapter без `--execute` даёт NOT_RUN/2. `.ps1` и `.sh` передают аргументы/exit Python; политики запуска не меняются. `--offline` никогда не обращается к Docker. При отсутствующем runtime grant `--execute` даёт UNAVAILABLE/2 до daemon operations.

Host pure Java safety (cwd `backend`, cached Maven executable, explicit JDK25; без Boot application, DB, таймеров и listeners):

```powershell
$env:JAVA_HOME='C:/Program Files/Microsoft/jdk-25.0.4.7-hotspot'
& 'C:/Users/alexc/.m2/wrapper/dists/apache-maven-3.9.16-bin/5grr65jo27hi51sujmtcldfovl/apache-maven-3.9.16/bin/mvn.cmd' -o -B -Dtest=SmokeSafetyConfigurationTest -DfailIfNoTests=true '-DargLine=-javaagent:C:/Users/alexc/.m2/repository/org/mockito/mockito-core/5.23.0/mockito-core-5.23.0.jar' test
```

Реально: 9 Java safety tests и 7 Python guard tests, failures/errors/skips=0; governance --check=0/47 requirements. Все новые smoke sources скомпилированы, но два runtime tests не исполнены. Неудачные первые попытки (inherited old JAVA_HOME, исправленная test-only компиляция, прерванный Mockito self-attach) сохранены отдельно. Explicit Mockito agent использует уже cached jar, POM не менялся. Это не backend runtime PASS.

Следующая команда разрешена только Coordinator **после fresh independent safety APPROVE** на подготовленный snapshot; writer её не исполнял:

```powershell
& D:/Miniconda3/python.exe -B scripts/run_fixture_smoke.py --spec scripts/smoke/fixture-contract.json --execute --approval docs/governance-reviews/fixture-smoke-execution-grant.json
```

Этот будущий grant JSON создаёт Coordinator из реального review: `verdict=APPROVE`, `runtime_authorized=true`, `independent_reviewer=<actual reviewer identity/report>`, `spec_sha256=<SHA256 exact contract>`. Сейчас grant не создан. Роль writer не принимает собственную изоляцию.

Launcher использует только explicit local Docker named pipe, pinned already-cached image IDs, `--pull never`, `--network none` runner, override entrypoint/healthcheck, без host mounts/ports/socket. Source копируется по manifest в `/smoke/work`, cached image source не используется. До PG он сверяет source/cache bytes и выполняет тот же pure safety stage offline. PG17-alpine использует проверенный UID:GID 70:70, tmpfs с uid/gid 70 и `--network container:<exact runner ID>`, listen 127.0.0.1. Перед Spring guards сверяют effective properties, DB/user/адрес/порт/run sentinel и пустую public schema. Scheduling processor удаляется до обычных beans, а real cleanup перехвачен test-only observer, запрещающим неявный SQL. Global scheduling нельзя включить одним `schedule=false` утверждением.

TLS artifacts генерируются keytool только внутри approved owned runner. Отдельный PKCS12 truststore содержит fixture CA; Surefire получает truststore и Mockito agent через argLine до JVM TLS initialization. Standard chain/IP SAN validation сохраняется; real production client должен пройти positive HTTPS probe и отвергнуть wrong-SAN/untrusted issuer. Private keys/stores остаются в container; экспортируются public certificates и hashes.

Ровно два selected smoke tests: real upsert twice→HTTPS detail/BNM→parser/normalizer/validator/persistence→fixture PostgreSQL→GET API; отдельно cutoff до deliberate DELETE и real explicit purge. Outcomes перечислены в contract. Отдельные DB `fixture_<token>_ingest` и `fixture_<token>_cleanup` пусты перед Flyway. Main tests включаются только explicit system property; skip/extra suite/failure не PASS. Limits: общий 300s, readiness 120s, context 120s, test 30s, teardown 30s. Только точные IDs+ownership labels удаляются; prune/общий volume cleanup нет.

Cached image filesystem evidence получено Coordinator из **stopped, never-started containers**, сохранено с provenance. Доступность executable/cache установлена по bytes, успешное исполнение внутри image, совместимость PG tmpfs, JSSE/WireMock probes и вертикаль пока **NOT RUN**. Runtime несовместимость/нехватка deps останавливает запуск, без host DB fallback/pull/build. Narrow успех будущих двух tests не закрывает все перечисленные выше MGOV-6 cases, EV-002 retention, OP-* или product P-*.

## Dataset/model/evaluation gates (будущие, не команды существующей реализации)

- Labels — asking price (source 999.md), не transaction price; date/source FX и observation time в metadata.
- После OP-03 — отдельный historical training contract снятых, начало age, fixtures inside/boundary/outside; suspected training admission решить явно. Не выбирать 3 месяца автоматически.
- Раздельно sale/daily/monthly dataset coverage OWN-002; active-only SALE captureExamples не доказывает rental/historical coverage. Проверить frozen rows/metadata/versioned reproducibility OWN-018.
- Temporal/group/spatial splits и independent holdout; no target/source leakage, as-of feature availability, duplicate groups, no repeated tuning on final holdout. Стратегии/числа OP-01/05/07/08.
- Confidence calibration/sparse policy отдельно от display ±5% (OP-02); geo ablation по сегментам.
- Новые версии проходят согласованные тесты, затем ждут admin publish. Triggers quality→new data→schedule, thresholds/cooldown OP-06; rollback/audit OP-08. Нет auto publish.
- Перед закрытием P-* нужны принятый scope и exact executed commands выбранного стека; сейчас training runner/model registry не существуют в подтверждённом контуре.

## Evidence format / review

Run: timestamp (UTC + user date Europe/Bucharest), cwd, exact command, environment/version, branch/HEAD+full dirty input hash, fixture/data/schema/image IDs, exit, test totals/skips и sanitized stdout/stderr. Writer result не independent review. Следующий gate — отдельные [Session D](../governance-migration-kit/prompts/SESSIONS/04_EVIDENCE_VERIFIER.md) и [Session E](../governance-migration-kit/prompts/SESSIONS/05_MIGRATION_REVIEWER.md); не создавать вымышленные evidence-review/migration-review verdicts.


## SH-001 correction 2026-10-30 — pending fresh safety review

[Safety review 1](governance-reviews/fixture-harness-safety-review-1.md) requested actual per-request enforcement: the production SimpleClientHttpRequestFactory enables GET redirects. [Correction handoff](governance-reviews/fixture-harness-sh001-handoff.md) supersedes the original preparation snapshot only for this finding. New test-only `FixtureHttpTransport` replaces `catalogRestClient` before ordinary bean creation; CatalogHttpClient/parser/normalizer/validator/persistence remain real. Every outgoing request must match an exact allowed HTTPS GET authority/port/path/query before URLConnection opens. The factory explicitly sets instanceFollowRedirects=false after Spring preparation; an interceptor closes and rejects every3xx response. Only exact owned negative-TLS `/probe` URIs are temporarily allowed and revoked afterwards. Standard JSSE chain/hostname validation remains.

The same pure Maven command above now executes13tests,0failures/errors/skips, including invalid request tuples before connection, actual GETredirect flag override, all1003xx statuses, and early guarded-bean replacement. It remains the launcher pure stage before PG; launcher/isolation code is unchanged. The runtime ingestion test now probes302 before upsert and requires redirect-target requests=0, then resets request journal. This listener probe and both main smoke tests remain NOT RUN.

New [SH-001 evidence](evidence/fixture-harness-sh001-2026-10-30/checks.json) and manifests preserve all earlier evidence/reports. The contract now pins173inputs and has a new SHA; the previous contract hash cannot authorize corrected execution. Commands and grant schema stay as above, with the NEW actual contract SHA after fresh reviewer approval. No grant was created. Baseline/EV-001/MGOV-6 and all47acceptance statuses remain BLOCKED/unconfirmed.


## Local cache supplement 2026-10-30 — READY_FOR_SAFETY_REVIEW

Coordinator после [review2](governance-reviews/fixture-harness-safety-review-2.md) реально запустил первый bounded run. [Result/events](evidence/smoke-20261030T095441Z-39d9d979/result.json): exit2 UNAVAILABLE, absent `surefire-junit-platform:3.5.6`; copied source compiled, pure suite не исполнилась, PG не создавался, owned runner удалён, teardown_errors пуст. Это не smoke PASS.

[Cache handoff](governance-reviews/fixture-cache-handoff.md) описывает17files/689609bytes из уже существующего hostcache: Surefire3.5.6 provider/common-java5/providers-parent и JUnitPlatform1.12.2 engine/launcher/commons JAR/POM/repository metadata, только отсутствовавшие в pinned image. Binaries находятся только в ignored `runtime/smoke-cache-supplement/<owned-id>/repository`; [manifest](evidence/fixture-cache-2026-10-30/supplement-manifest.json) фиксирует relative paths/hashes/source provenance. Hostcache не менялся, downloads/install/imagebuild/pull отсутствуют.

Offline preflight проверяет pinned manifest, exact owned root, coordinate/filename allowlist, traversal, symlink/junction/reparse, все hashes и отсутствие unlisted files или overwrite pinned basecache. Launcher tar-stream копирует только проверенные regular-file bytes в owned runner `/root/.m2/repository` после исходной cache hash verification и до pure Maven test, затем проверяет copied hashes. Нет hostmount/изменения isolation. Runtime resolution supplement ещё NOT RUN; другой cache miss остаётся UNAVAILABLE без fallback.

Текущие команды preflight/Python/default adapter/governance прежние; Python guard suite теперь9tests. Java sources не менялись, прежние13puretests не выдаются за новыйrun. Contract repinned; старый execution grant недействителен. Coordinator обновит grant только после fresh safety review с новым exact SHA из [checks](evidence/fixture-cache-2026-10-30/checks.json). Main smoke и PG/TLS stages по-прежнему NOT RUN.


## JDK fixture HTTPS correction 2026-10-30 — pending fresh review

Третий approved [run](evidence/smoke-20261030T100653Z-8507b76c/result.json) прошёл Linux pureJava13tests, PGreadiness и TLSgeneration, затем main2tests дали0failures/2errors/0skips до Spring из-за WireMock3.13.2/Jetty11 factory incompatibility с Boot-managed Jetty. Result exit1, ownedPG/runner удалены, teardown_errors=[], ingestion не стартовал. Старыйrun/evidence неизменён.

[HTTPS handoff](governance-reviews/fixture-https-handoff.md): test-only `FixtureHttpsServer` использует встроенный JDK25 `com.sun.net.httpserver.HttpsServer`, loopback127.0.0.1, ephemeralport, тот же PKCS12/CA/IP SAN и standardJSSE client verification. Exact synthetic GET routes, bounded single-thread executor/queue/backlog и журнал max32requests; unmatched отказ. Нет новой dependency/POM/main edits. Исторический WireMock план сохранён как прежнее implementation proposal; совместимость runtime заменила только test server/journal. SH-001 transportallowlist/redirectrejection и реальные CatalogHttpClient/parser/normalizer/persistence неизменны. WrongSAN/untrusted TLS и302target0 probes остаются обязательными перед upsert; их новыйserverruntime NOT RUN.

Host same offline Maven command теперь14puretests/0failures/errors/skips, все28test sources compiled; добавлена pure exact-route проверка без listener/keyloading. Python11tests включают failure-artifact collection: исходный Mavennonzero сохраняется, XML/text sanitization идёт только после exactID+label ownership check до teardown; captureerror отдельно фиксируется, не скрывает originalerror. Только конкретный offlinecache/executable miss даёт UNAVAILABLE2;2testerrors дают FAIL1. Новыйruntime пока NOT RUN; прежнийexecutiongrant намеренно mismatches repinnedcontract.


## Перенесённый обязательный regression — первый этап стабилизации

Источник переноса: [явное owner decision](decisions/2026-10-30-governance-boundary.md) после MR-001/MR-002. Перечень из прежнего MGOV-6 сохранён полностью как **обязательный** для первого этапа стабилизации, учёт [P-01](../implementation-plan.md#p-01--первый-этап-стабилизации--data-contracts--reliable-evidence). Владелец затем разрешил выполнение P-01. Таблица ниже показывает текущие ограниченные package evidence; ни одна строка сама по себе не принимает requirement или весь P-01.

| Обязательная проверка первой стабилизации | Traceability | Текущая ограниченная evidence и остающийся предел | Gate |
|---|---|---|---|
| Sale/rental transitions, sale/daily/monthly coverage | REQ-003/004/011,OWN-002;SC-002 | [Independent availability review](governance-reviews/p01-availability-result-review.md) проверил APARTMENT/HOUSE SALE→monthly USD→daily→SALE; [dataset review](governance-reviews/p01-datasets-result-review.md) проверил 6 experimental segments. Это synthetic segment evidence, не production-wide data coverage или ML quality. | Пакеты проверены; full P-01/REQ acceptance остаются BLOCKED |
| First404, spaced confirmations/restoration, network failures | REQ-011,OWN-017,NFR-002;SC-002/008 | [Availability result review](governance-reviews/p01-availability-result-review.md) подтвердил 3 accepted 404 с интервалом ≥24h, restore через HTTPS/parser/validator/persistence и exclusions. Ограничения — bounded synthetic lifecycle, не full product acceptance. | Пакет проверен; full P-01/REQ acceptance остаются BLOCKED |
| Source-vs-FX price/history events | REQ-004/005,NFR-002;SC-002 | [Version-history result review](governance-reviews/p01-version-history-result-review.md) подтвердил сохранение точных source/EUR rates/dates и раздельные FX-only/source-price события в disposable fixtures. | Пакет проверен; full P-01/REQ acceptance остаются BLOCKED |
| Frozen dataset и воспроизводимость | REQ-008/012,NFR-002/003,OWN-015/018;SC-003/009 | [Dataset review](governance-reviews/p01-datasets-result-review.md) проверил version-based experimental historical/rental freeze/replay, metadata/hash и exclusions. Final train admission, leakage/splits/quality и OP-03 model-based window remain OPEN. | Experimental package проверен; full P-01/P-02 dependencies остаются BLOCKED |
| Queue recovery ownership и terminal-state/idempotency contract | REQ-002/006/009,NFR-002;SC-001/004 | [Queue/scheduler result review](governance-reviews/p01-queue-scheduler-result-review.md) проверил lease ownership/ABA/rollback/recovery, cancel/terminal fences и controlled production requeue. Real-clock recurring scheduler/per-page offsets не заявляются. | Bounded package проверен; full P-01 остаётся BLOCKED |
| Discovery checkpoints | REQ-001/002/009,NFR-002;SC-001/004 | [Queue/scheduler result review](governance-reviews/p01-queue-scheduler-result-review.md) проверил full/incremental segment watermark restart/overlap/failure/cancel и non-regressing progress на disposable fixture. | Bounded package проверен; full P-01 остаётся BLOCKED |
| Server sorting, pagination, NULL | REQ-007,NFR-004;SC-003/005 | [14-table inventory](evidence/p01-ui-tables-2026-11-03/table-inventory.md) и [dynamic result review](governance-reviews/p01-ui-table-gr001-result-review.md) подтверждают allowlists/server ordering, pages 0–2, оба направления, NULL-last/ties/invalid sort для четырёх paginated endpoints. [Supplemental postcheck review](governance-reviews/p01-ui-table-gr001-postcheck-rereview.md) закрывает только evidence sidecar finding. | GR-001 server-page check CLOSED scoped; full REQ-007/P-01 остаются BLOCKED |
| Keyboard/default/direction table controls | NFR-004;SC-005 | [14-table inventory](evidence/p01-ui-tables-2026-11-03/table-inventory.md), `pnpm test` 3/3, frontend build, synthetic keyboard/ARIA browser evidence и [independent result review](governance-reviews/p01-ui-table-gr001-result-review.md) подтверждают scoped UX; three localized fixes recorded. | Scoped package проверен; NFR-004/P-01 acceptance остаются unconfirmed/BLOCKED |

Mapping — operational crosswalk, а не изменение primary milestone/acceptance/requirement text. P-03 будущие UI flows сохраняют свои собственные gates; обязательные проверки существующих таблиц из migration MGOV-6 выполняются отдельными P-01 package gates. New product tests/commands and costly/full/runtime checks require the owner-approved product scope, verified disposable isolation and an exact selected suite. Если решений OP не хватает, product gate остаётся BLOCKED, обязательство не исчезает. До успешного полного P-01 carried set и независимого milestone_reviewer verdict соответствующие REQ не «Выполнено», product release запрещён.

**Уже выполнено только narrow evidence:** [run](evidence/smoke-20261030T102452Z-49e20c3e/result.json),15safety+2main,0failures/errors/skips, teardown_errors=[]; real upsert→HTTPS detail/BNM→parser/normalizer/validator/persistence→disposable PostgreSQL→GET API и отдельный cutoff/explicit cleanup2→1. [Independent evidence verifier](governance-reviews/fixture-runtime-evidence-review.md) подтвердил VERIFIED_NARROW_SMOKE. Это migration smoke evidence, не выполнение всех REQ и не replacement этой таблицы.

**Текущий MGOV gate:** read-only governance --check/preflight/hash/link/traceability checks; owner-confirmed MGOV-only boundary; independently verified narrow smoke; fresh migration review exact correction snapshot. Baseline pending independent review, не writer PASS/COMPLETE. Requirements/acceptance неизменны,47statuses «Неподтверждено».
