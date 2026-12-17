# EV-001: план изолированного smoke

Дата 2026-10-30. **PLAN ONLY / READY_FOR_RE-REVIEW; SMOKE NOT CONFIGURED / NOT RUN.** Основания: [EV-001/002](governance-reviews/evidence-review.md), [MGOV-6](brownfield-migration-plan.md), [testing policy](testing.md). Backend/БД/Docker/сеть/dependency installation в этой сессии не запускались. Baseline остаётся BLOCKED.

## Минимальная вертикаль

Один synthetic APARTMENT/SALE: реальный DiscoveryUpsertService → loopback fixture detail/BNM HTTPS → реальные parser/normalizer/persistence → disposable PostgreSQL → настоящий GET API карточки/истории. Detail canonical URL строго `https://127.0.0.1:<fixture-https-port>/detail/fixture-sale-1`; BNM template использует тот же HTTPS listener. Второй короткий test отдельно проверяет подавление автоматического discovery cleanup, API cutoff до DELETE и намеренный purge только fixture rows.

[CatalogDiscoveryService](../backend/src/main/java/com/project/scrapping999/discovery/CatalogDiscoveryService.java) создаёт hardcoded `https://999.md/ru/<id>`; перенаправить только GraphQL недостаточно для безопасного detail. Поэтому минимальный path начинает с реального upsert с loopback URL, без POST discovery-runs. Полный discovery требует отдельно рассмотренного test transport seam/другого решения; production seam этим планом не разрешён.

План не заменяет обязательные проверки MGOV-6 из testing policy: transitions, 404/restoration, source-vs-FX, frozen rows, ownership/checkpoints, sort/NULL/keyboard остаются gaps. N/A/изменение gate не принимаются. ML/UI/full regression/live collection не входят; OP-03/04/10 и P-* остаются OPEN/PROPOSED. Новые owner thresholds, 3 месяца или policy 3/24h не выбираются.

## Факты и prerequisites

[pom.xml](../backend/pom.xml): Java 25, Spring Boot 4.1.0, PostgreSQL/Flyway, Spring/JUnit tests, WireMock 3.13.2 и Testcontainers уже объявлены. Доступность локальных JDK/Maven/cache/images сейчас не установлена. [Текущие integration tests](../backend/src/test/java/com/project/scrapping999/detail/ListingPersistenceIntegrationTest.java) имеют disabledWithoutDocker=true и destructive fixture DELETE; их нельзя запускать как универсальный безопасный harness.

[application entry](../backend/src/main/java/com/project/scrapping999/Scrapping999Application.java) включает scheduling глобально. [DiscoveryObservationService](../backend/src/main/java/com/project/scrapping999/discovery/DiscoveryObservationService.java) — самостоятельный @Service/@Scheduled, не под контролем scraping.schedule.enabled. Default 30 дней из [application.yml](../backend/src/main/resources/application.yml) фильтрует API и удаляет observations; конфликт F13 сохраняется. [Datasource defaults](../backend/src/main/resources/application.properties) и [Compose](../docker-compose.yml) указывают на обычную DB/persistent volume — не использовать.

## Предполагаемые будущие файлы

Ни один из перечисленных новых файлов сейчас не создан. Нужен отдельный разрешённый scope test/harness preparation; production src/main/pom/schema/root Compose/.env не меняются.

| Будущий путь | Назначение |
|---|---|
| `scripts/smoke_preflight.py` | Pure offline contract/hash/config checks без Docker daemon/БД/сети/.env |
| `scripts/smoke/fixture-contract.json` | Exact source/fixture/image hashes, два test FQCN, expected outputs и denylist |
| `scripts/run_fixture_smoke.py` | Local-only owned container lifecycle, isolation checks, deadlines, sanitized evidence |
| `backend/src/test/java/com/project/scrapping999/smoke/SmokeSafetyConfiguration.java` | Pre-DataSource guard, test-only Scheduled processor suppression, loopback WireMock |
| `backend/src/test/java/com/project/scrapping999/smoke/SmokeSafetyConfigurationTest.java` | Pure guard/scheduling probe tests без backend/DataSource/network |
| `backend/src/test/java/com/project/scrapping999/smoke/FixtureIngestionSmokeTest.java` | Один JUnit test real upsert/detail/DB/HTTP GET |
| `backend/src/test/java/com/project/scrapping999/smoke/DiscoveryCleanupIsolationSmokeTest.java` | Один JUnit test automatic suppression + API cutoff + explicit purge |
| `backend/src/test/resources/application-fixture-smoke.yml` | Explicit fixture datasource/URLs/flags/limits, loopback server, без real fallback |
| `backend/src/test/resources/smoke/sale.html`, `backend/src/test/resources/smoke/bnm-eur.xml` | Synthetic APARTMENT/SALE 119000 EUR/57m², EUR nominal=1/value=20; без contacts/assets/DTD |
| `backend/src/test/resources/smoke/tls/fixture-tls-spec.json`; owned `runtime/smoke/<run-id>/tls/{ca.pem,server.pem,server.p12,truststore.p12,wrong-san-server.p12,untrusted-server.p12}` | Будущая TLS specification и disposable generated artifacts: HTTPS identity/SAN, test-only server key store/trust store и negative variants; сейчас не создавать |
| `scripts/smoke.py`, `scripts/smoke.ps1`, `scripts/smoke.sh` | После safety review adapters к harness с точным exit code; пока placeholder сохраняется |
| `docs/evidence/smoke-<new-run-id>/...` | Новые результаты/manifests, старые evidence не переписывать |

Локальный immutable runner image с JDK25/Maven, approved source snapshot и полным offline cache, плюс pinned PostgreSQL 17 image должны быть заранее подготовлены и сверены по ID/digest. Установка/загрузка/подготовка отсутствующих dependencies/images требует отдельного scope; smoke сам не делает pull/install/build/publication и не создаёт платную инфраструктуру. Если понадобится production seam/new dependency — STOP и новый конкретный scope.

## Safety preflight и isolation до startup

1. Offline preflight сверяет файлы/hashes/selected tests; missing prerequisite → exit 2. Launcher строит allowlist environment заново, не читает .env и не наследует DATABASE_*/SPRING_*/SCRAPING_*/proxy/JAVA_TOOL_OPTIONS/MAVEN_OPTS/DOCKER_HOST/DOCKER_CONTEXT. Запрещены external config imports и fallback JDBC/HTTP. Негативные fixtures должны отвергать real URLs/JDBC/redirects до создания HTTP/SQL.
2. После отдельного разрешения local execution: host launcher проверяет local-only Docker context/socket, cached immutable image IDs без pull. Remote/TCP Docker context запрещён. В контейнерах нет Docker socket, credentials, host mounts, extra-hosts/host gateway, privileged/host networking.
3. Runner создаётся с `--network none`, без published ports, `--cap-drop ALL`, no-new-privileges, bounded CPU/RAM/PIDs. PostgreSQL использует только `--network container:<exact-runner-id>`, bind 127.0.0.1, tmpfs PGDATA, без named volumes/bind mounts/ports. Backend и WireMock работают внутри runner на loopback. У namespace нет внешнего интерфейса/default route и доступа к localhost host/research DB. Нужные DB UID/tmpfs permissions/image flags проверить до исполнения; при несовместимости STOP, не ослабление изоляции.
4. До Java startup launcher inspect сверяет IDs/labels/network/mounts/ports/extra hosts/privileges и внутри namespace — только loopback/no default route. Не проверять egress реальным запросом к 999/BNM/host DB. Несовпадение → nonzero и owned teardown.
5. Новые случайные fixture DB/user/password только для run, не печатать. До Spring отдельная loopback safety stage сверяет database/user/server/run-token sentinel и пустое application schema. JDBC разрешён ровно `jdbc:postgresql://127.0.0.1:5432/<generated-fixture-db>`, без multi-host/options/service files. Ошибка identity → STOP до Flyway, не попытка исправления DB.
6. Test initializer до refresh/DataSource создания проверяет effective explicit JDBC/profile/fixture URLs и flags. Flyway только в disposable DB. `server.address=127.0.0.1`, random API/WireMock ports; BNM template только fixture URL; GraphQL/catalog segments disabled; discovery/detail startup=false; scraping.schedule.enabled=false. Сохранить limiter 200/min/300ms/one concurrent; fixture-only retries=1 и bounded connect/read timeouts. WireMock unmatched/redirect/external request → FAIL. Async discovery/detail API не запускаются.

## EV-C001: обязательная TLS preparation до detail startup

[ListingValidator](../backend/src/main/java/com/project/scrapping999/detail/ListingValidator.java) требует scheme `https`. Реальный [CatalogHttpClientConfiguration](../backend/src/main/java/com/project/scrapping999/http/CatalogHttpClientConfiguration.java) создаёт RestClient с SimpleClientHttpRequestFactory и timeouts; TLS-specific API/config в нём нет. [CatalogHttpClient](../backend/src/main/java/com/project/scrapping999/http/CatalogHttpClient.java) использует переданный RestClient и URI, без TLS override. Поэтому plain HTTP fixture не удовлетворяет detail path; validator/client не заменять mocks и production code не редактировать.

Предлагаемый test-only trust — отдельный PKCS12 truststore только с fixture CA для отдельного disposable smoke JVM. Launcher/Surefire fork должен явно передать `javax.net.ssl.trustStore`, `javax.net.ssl.trustStoreType=PKCS12` и test-only password **до первого TLS/RestClient создания**, только этому JVM; host JVM/cacerts/system stores не менять. Не добавлять trust-all, custom permissive HostnameVerifier или отключение certificate/hostname checks. Этот подход рассчитан на стандартный JSSE trust path фактического JDK/SimpleClientHttpRequestFactory; до реализации проверить cached JDK/Spring source и propagation properties фактической Surefire версии. Точное startup/fork подключение и WireMock 3.13.2 HTTPS/keystore configuration — preparation prerequisites, API сигнатуры здесь не утверждаются; неподтверждённая совместимость → STOP до backend, не TLS bypass.

WireMock должен иметь HTTPS listener bound только 127.0.0.1 с отдельным random HTTPS port. Leaf certificate подписан fixture CA, содержит **SAN типа iPAddress=127.0.0.1** (не только CN/DNS localhost), server-auth usage и действующий validity interval; цепочка проверяется штатно. Plain HTTP listener для detail/BNM выключен; API GET listener остаётся описанным loopback HTTP. Fixture-only trust не расширяет allowlist URL: разрешены только exact HTTPS authority/port/routes этого WireMock, redirects запрещены.

Отдельная разрешённая preparation создаёт TLS spec и disposable key/certificate/PKCS12 artifacts в owned runtime directory; в этой сессии **ключи/сертификаты не генерируются**. Private keys/passwords не писать в Git/evidence и не использовать за пределами fixture. До runtime фиксировать SHA256 TLS spec, CA/leaf certificates, server/trust PKCS12 и negative variants в fixture-contract/input manifest; fingerprints/validity/SAN/chain/truststore aliases сверять offline с exact approved artifacts, private material в evidence не копировать. Нет artifact/hash/valid identity/доказанного fork trust → exit 2 до startup; unsafe/trust-all/подмена artifact → exit 1. Удалять TLS runtime files только как owned test resources по действующему lifecycle.

Обязательные future negative checks: offline guard отвергает `http://127.0.0.1:<port>/...` до detail fetch; trusted chain с неверным IP SAN и правильный SAN с недоверенным issuer должны завершать настоящий client TLS handshake ошибкой без BNM/persistence. Последние два checks требуют отдельно разрешённого loopback-only safety stage в той же доказанной network-none namespace; они не выполнялись сейчас и не относятся к pure offline tests. Positive TLS probe тем же реальным client допускает только approved CA+SAN+HTTPS tuple. Никакой внешний TLS/network test не нужен. Evidence отдельно считает safety probes и 2 основных smoke tests; G1 требует offline artifacts/guards и review TLS wiring, G2 — успешный loopback TLS safety stage до Spring ingestion.

## Independent Scheduled cleanup

Предлагается test-only static BeanFactoryPostProcessor, удаляющий definition `TaskManagementConfigUtils.SCHEDULED_ANNOTATION_PROCESSOR_BEAN_NAME` до обычных beans. Отсутствующий/уже созданный processor или неожиданный порядок → fail closed. Реальный DiscoveryObservationService остаётся bean для явного вызова. schedule=false, большой retention и непроверенная cron-disable syntax не считаются защитой.

До backend execution независимый reviewer проверяет этот код и порядок against фактически cached Spring implementation. Pure safety test без SpringBootApplication/DataSource/сети доказывает отсутствие регистрации @Scheduled probe с suppression и наличие регистрации без него на контролируемом scheduler без реального таймера. Guard fixtures отдельно отвергают небезопасные datasource/HTTP/env.

До завершения context refresh hook сверяет отсутствие ScheduledAnnotationBeanPostProcessor/registered tasks, startup runners/ScrapingSchedule. Test spy/counter наблюдает реальное тело purge: automatic calls=0 во время ingestion; cleanup test допускает ровно 1 explicit call из test thread. Основание безопасного первого старта — предварительно рассмотренная suppression и network/DB guards, а не assertion после возможного удаления.

## Exact ожидаемые outcomes

| Шаг | Будущее действие | Assertions |
|---|---|---|
| 1 | В пустой fixture DB дважды real upsert `(SOURCE_999_MD, fixture-sale-1)` с `https://127.0.0.1:<fixture-https-port>/detail/fixture-sale-1` | Natural key count=1, PENDING; canonical URL только HTTPS fixture, verified CA/IP SAN |
| 2 | Real DetailProcessingService.process(1), fixture HTML/BNM XML | attempted=completed=1; notFound/skipped/retried/failed=0; detail GET=1, BNM GET=1, unmatched=0; queue COMPLETED |
| 3 | DB по fixture identity | listing=1, sale subtype=1, rental=0; source=119000 EUR, MDL=2380000, rate=20, area=57; price_history=1, snapshot=1, FIRST_SEEN=1 |
| 4 | HTTP GET `/api/v1/listings?page=0&size=1&sort=firstSeenAtAsc`, `/{id}`, `/{id}/price-history` | 200, только fixture identity, ожидаемые цена/тип/валюта, history length=1; id извлечён по natural key |
| 5 | Отдельный context/пустая owned DB: synthetic DISCOVERY run, observations 45d/1d | До DELETE DB count=2; GET `/api/v1/scraping-runs/{runId}/observations` totalElements=1, только recent |
| 6 | Явный real purgeExpiredObservations с текущим default 30d | DB count=1, удалён только old; recent и run aggregate fields/count неизменны; API=1; automatic=0/explicit=1 |

45d/1d характеризуют текущий cutoff с большим запасом; это test data, не новый owner threshold/принятие EV-002 retention. В FX assertion использовать captured start/end Europe/Chisinau dates на случай midnight; generated timestamps/UUID не сравнивать с фиксированной строкой. Cleanup timestamps относительно одного captured instant; cutoff проверяется до физического purge.

Ожидается ровно 2 selected smoke tests, failures/errors/skips=0; pure safety tests учитываются отдельно. Harness watchdogs (не SLA): DB readiness 120s, context 120s, каждый test 30s, общий deadline 300s, teardown 30s. Timeout/extra suite/skip/unexpected request → FAIL, без бесконечных retries.

## Будущие команды и gates — NOT RUN

Все scripts/tests ниже ещё отсутствуют; интерфейс предложен для реализации/review.

```powershell
# После разрешённой подготовки: только offline validation
& D:/Miniconda3/python.exe -B scripts/smoke_preflight.py --spec scripts/smoke/fixture-contract.json --offline
# После отдельного safety review и разрешения local Docker/backend/DB execution
& D:/Miniconda3/python.exe -B scripts/run_fixture_smoke.py --spec scripts/smoke/fixture-contract.json
```

Внутри cached runner image, cwd `/work/backend`, без manual-smoke/Testcontainers/download:

```text
mvn -o -B -Dtest=FixtureIngestionSmokeTest,DiscoveryCleanupIsolationSmokeTest -DfailIfNoTests=true -Dsurefire.failIfNoSpecifiedTests=true test
```

Test classes явно включают fixture profile/safety configuration. Pure safety stage отдельно: `mvn -o -B -Dtest=SmokeSafetyConfigurationTest -DfailIfNoTests=true test`, без SpringBootApplication/DB/network. Cache miss → UNAVAILABLE/exit 2, не auto-download. Runner codes: 0 только после executed narrow assertions и owned teardown; 1 failure/unsafe config/skip/timeout; 2 NOT CONFIGURED/UNAVAILABLE до исполнения. Partial failure не переименовывать в skip; этот code 0 не baseline acceptance.

| Gate | Требование |
|---|---|
| G0 scope | Отдельно разрешены перечисленные test/harness/config preparation; OP/P-* не утверждаются |
| G1 safety | Source/fixture/dependency/image identity, executed pure negative guards, reviewed pre-DataSource suppression/order; без этого STOP до backend |
| G2 runtime | Отдельное разрешение local disposable execution, inspect/namespace/sentinel доказаны до Spring |
| G3 narrow evidence | Ровно 2 executed/0 skipped, exact assertions/commands/results и teardown; missing/failure не PASS |
| G4 independent review | Fresh evidence_verifier против exact snapshot; затем migration_reviewer. Остальные MGOV-6/4/9 gates сохраняются; достаточность решает reviewer |

## Lifecycle и evidence

Launcher хранит exact created container IDs + unique run-token labels. В finally после успеха/ошибки/deadline завершает только свой Java PID/container, затем свои DB/runner IDs после повторной ownership проверки. Tmpfs исчезает с DB. Никаких prune/compose down/shared-volume/glob deletion/DROP в произвольной DB. Если ownership не доказан — не удалять ресурс, записать sanitized ID/ошибку и выйти nonzero. Crash registry хранится в bounded local run dir; recovery сверяет IDs+labels; новый run не переиспользует остатки.

Новый run evidence: UTC/user time, branch/HEAD/full dirty input digest, source/fixture hashes, JDK/Maven/Python/OS/DB/image identity, Flyway applied/checksums V1–V19, exact commands/env allowlist без secrets, inspect/namespace/guard результаты, JUnit totals/XML/exit/duration/skips, assertion outputs, teardown IDs/result, output manifest. Truncation/errors сохранять явно; migration/assessment/owner/reviewer evidence не переписывать.

Сейчас без production edits допустимы review плана/источников, governance --check/hash/manifest и конкретизация следующего scope. Реализация тестов/harness/adapters, dependency preparation и execution требуют отдельного разрешения. Retention correction/owner policy/live collection/sandbox bypass не входят. **EV-001/MGOV-6 остаётся BLOCKED.**
