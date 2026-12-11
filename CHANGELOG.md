# Changelog

## Unreleased

### 2026-11-04 — P-02 snapshot suitability checkpoint

- Выполнена offline-инвентаризация существующего PostgreSQL custom dump: metadata/sidecar и SHA-256 совпали, полный archive read ранее завершился с exit 0. Сохранённый TOC не содержит V20/V21 versioned-observation и experimental-dataset таблиц; архив отклонён для P-02 profiling. Все шесть сегментных профилей остаются NOT MEASURED; synthetic fixtures не подменяли population data.
- Подготовлены [inventory, manifest, safety checkpoint и criterion handoff](docs/evidence/p02/handoff.md). Restore, backend/DB, live HTTP, training и model experiments не запускались; runtime grant не запрашивался для неподходящего hash. Нужен suitable authorized sanitized snapshot и fresh exact-snapshot review/grant. Acceptance statuses unchanged.

### 2026-11-03 — shared HTTP limiter verification

- Исправлен over-release semaphore permit при прерывании ожидания; добавлены focused HTTP limiter/retry tests. Offline Maven run: 7/7; [independent scoped review](docs/governance-reviews/p01-http-limiter-result-review-2.md) PASS.
- Подтверждён только scoped code/test package для общего budget 200/min, bounded retries, Retry-After и anti-bot stop. NFR-001, OWN-025, REQ-004 и P-01 acceptance не повышены; backend app, DB, live HTTP и deployment не запускались.

### 2026-11-03 — UI table sorting and pagination verification

- Инвентаризированы 14 data tables в 8 frontend views; исправлены видимое направление первого клика по активной сортировке, default `issues DESC` в Quality и сортировка data-столбца `Контроль` в Collection. Focused `pnpm test` 3/3, `pnpm build` и synthetic keyboard/ARIA browser checks прошли.
- Отдельный synthetic disposable-DB fixture динамически проверил defaults, asc/desc, межстраничный порядок, NULL-last, ties, invalid sort и page boundary для Listings, Map cell, Discovery observations и admin pending reviews. [Успешный isolated run](docs/evidence/smoke-20261103T193154Z-66eb0745/result.json): exit0,51.885s,15 safety+3 suites без failures/errors/skips; [independent re-review](docs/governance-reviews/p01-ui-table-gr001-result-review.md) и [postcheck supplement](docs/governance-reviews/p01-ui-table-gr001-postcheck-rereview.md) подтвердили scoped GR-001 closure. Три ранних test-fixture failures сохранены.
- Рабочая БД/deployment/training не менялись. NFR-004 и все47 acceptance остаются «Неподтверждено»; P-01 IN_PROGRESS.

### 2026-10-30 — experimental historical/rental datasets и воспроизводимость

- Добавлены отдельные V21 append-only experimental datasets/rows с explicit observedFrom/asOf, dated review admission, six segments, immutable price/features/FX provenance и canonical export/hash. Старый DatasetProfileService/frozen profiles не изменены; окно3months не выбрано.
- 34 Java tests/13 Python guards прошли. [Изолированный run](docs/evidence/smoke-20261030T182355Z-58f9c873/result.json) прошёл15safety+2main без failures/errors/skips; [независимый result review](docs/governance-reviews/p01-datasets-result-review.md) подтвердил experimental scope. Первый FAIL и минимальное fixture-only исправление сохранены.
- WorkingDB/deployment/training не запускались; AR-002/OWN-002/015/018 final admission/coverage/ML gates не объявлены полностью закрытыми. P-01 IN_PROGRESS, acceptance не повышена.

### 2026-10-30 — очереди, production refresh и checkpoints

- Refresh включает aged confirmed-inactive через существующий параметр возраста; detail completion проверяет конкретный lease/job в транзакции до сохранения. Добавлены fences отмены/terminal job и checkpoint, включая отмену после progress callback пустого каталога.
- [Изолированный run](docs/evidence/smoke-20261030T175435Z-072130e9/result.json) прошёл15safety+2main без failures/errors/skips; [независимый review](docs/governance-reviews/p01-queue-scheduler-result-review.md) подтвердил bounded package. GR-001 и EV-001-P01-QS-01 закрыты в своём scope. Real-clock recurring scheduler и полный milestone не объявлены проверенными.
- Working deployment/БД не обновлялись; P-01 IN_PROGRESS, acceptance статусы не повышены.

### 2026-10-30 — availability, HTTP restoration и sale/rental transitions

- Исправлены active list/facet/map фильтры: suspected-unavailable после first404 больше не выдаётся активным. Исторический research-доступ сохранён.
- 48 Java tests и13 Python guards прошли; bounded runs подтвердили24/48h,reset404/HTTP-restoration,сохранность version/price/frozen history и apartment/house SALE→monthlyUSD→daily→SALE. [Независимый review](docs/governance-reviews/p01-availability-result-review.md) подтвердил пакет; EV-001-P01-AV-01 CLOSED. GR-001 переносится в scheduler/queue пакет: реальная автоматическая requeue снятых ещё не проверена.
- Рабочая БД/deployment не менялись; P-01 IN_PROGRESS, requirement acceptance не повышена.

### 2026-10-30 — версия объявления, переиспользование URL и ручная проверка

- Добавлены V20 immutable observations/lineage, сохранение прежних данных и защищённый экран ручной проверки SAME/DIFFERENT/UNSURE. Pending версии сохраняются, но исключены из аналогов и новых datasets; stale решения отклоняются, frozen/legacy история не переписывается.
- Исправлен независимый finding EV-001-P01-FX: точные source/EUR rates и ISO-даты сохраняются в immutable payload. [Run](docs/evidence/smoke-20261030T145357Z-5c9ffdb5/result.json) прошёл 15 safety + 2 main tests без failures/errors/skips; [независимый result review](docs/governance-reviews/p01-version-history-result-review.md) подтвердил bounded package. Frontend type/build и synthetic UI checks прошли отдельно.
- Рабочие БД/сервис не обновлялись; V20 проверена только на disposable PostgreSQL. P-01 IN_PROGRESS, acceptance статусы не повышены.

### 2026-10-30 — реализован и независимо проверен retain-all для observations

- Удалены возрастные фильтры API и scheduled destructive cleanup; legacy age/cron не возвращают удаление, прежний public purge оставлен совместимым no-op. Сохранены server pagination/sort allowlist/default/NULL-last.
- 22 Java unit/safety + 13 Python guard tests прошли; новый [изолированный smoke](docs/evidence/smoke-20261030T135806Z-313a47ed/result.json) прошёл 15 safety + 2 main tests без errors/failures/skips, owned teardown успешен. [Независимый reviewer](docs/governance-reviews/p01-retention-result-review.md) подтвердил только этот пакет. Рабочая БД/сервис не обновлялись; P-01 и полная product acceptance не закрыты.

### 2026-10-30 — начало выполнения P-01

- [Владелец разрешил исполнение P-01](docs/decisions/2026-10-30-p01-execution.md), с решением рутинных деталей по ходу. Первый пакет — исправление удаления технической истории по возрасту и безопасные проверки. После определённого ручного решения снимается только ручная блокировка; остальные критерии допуска сохраняются.
- P-01 IN_PROGRESS, independent gates и неподтверждённые acceptance сохранены.

### 2026-10-30 — три исхода ручной проверки переиспользования

- Владелец утвердил [«Тот же объект» / «Другой объект» / «Недостаточно данных»](docs/decisions/2026-10-30-reused-listing-history.md#последующее-решение-три-результата-ручной-проверки): продолжение истории, отделение новой с сохранением старой либо продолжение проверки с исключением спорной версии из аналогов/train. Допуск после первых двух решений ещё уточняется; код/runtime и acceptance статусы не изменены.

### 2026-10-30 — спорная новая версия исключается из аналогов и обучения

- [Владелец утвердил](docs/decisions/2026-10-30-reused-listing-history.md#последующее-решение-исключение-спорной-версии-до-ручного-решения) сохранение спорной новой версии в БД без допуска в пользовательские аналоги и новые обучающие выборки до решения администратора. История прежних версий сохраняется; виды/последствия решений ещё OPEN. Product code/runtime и acceptance статусы не изменены.

### 2026-10-30 — подозрения на замену объекта передаются администратору

- [Владелец утвердил ручную проверку](docs/decisions/2026-10-30-reused-listing-history.md#последующее-решение-ручная-проверка-замены-объекта) подозрений при изменении адреса, площади или типа недвижимости. Изменение цены само по себе не означает замену; история сохраняется. Допуск спорной версии в аналоги/train до решения остаётся OPEN; реализация не начата.

### 2026-10-30 — сохранение данных при переиспользовании объявления

- [Владелец уточнил](docs/decisions/2026-10-30-reused-listing-history.md): агентства могут полностью обновлять старое объявление; прежние данные сохраняются в БД для модели, текущие обновляются. P-01 учитывает версионную историю и сценарий переиспользования source URL; механизм определения замены/возврата ещё OPEN, автоматическое отождествление объектов по URL не утверждено.
- Product code/schema/runtime не изменены, выполнение требований не объявлено.

### 2026-10-30 — численная политика подтверждений 404 утверждена для P-01

- [Владелец утвердил](docs/decisions/2026-10-30-404-confirmation-policy.md) три засчитанных ответа 404 с интервалом не менее 24 часов между подтверждениями (минимум 48 часов от первого до третьего). Ранее это было только фактом кода; теперь число/интервал OP-04 согласованы для P-01.
- Восстановление/свежесть аналогов требуют конкретизации; прохождение product tests и acceptance этим решением не подтверждены.

### 2026-10-30 — подтверждены временное исключение и возврат аналогов

- [Владелец подтвердил](docs/decisions/2026-10-30-availability-restoration.md) first404 → временное исключение из аналогов, повторное подтверждение → снятие, восстановление → возврат в аналоги; история сохраняется. OP-04 остаётся OPEN по числу/интервалам и техническим деталям. Product code/runtime и acceptance статусы не изменены.

### 2026-10-30 — окно исторических данных выбирается экспериментально

- [Владелец выбрал сравнение возрастных окон по модели](docs/decisions/2026-10-30-training-window-evaluation.md) с анализом закономерностей до принятия срока. Три месяца не утверждены; OP-03 остаётся OPEN по значению/началу отсчёта.
- P-01 подготавливает историю и воспроизводимые выборки, сравнение моделей остаётся в P-02. Данные пока сохраняются полностью, эксперимент не запускался; автоматическое удаление по результату эксперимента не разрешено.

### 2026-10-30 — хранение технической истории подтверждено владельцем

- [Решение](docs/decisions/2026-10-30-retention-all-data.md) уточняет F13/OWN-023: все данные, включая discovery observations, сохраняются до отдельного решения об очистке. Retention policy согласована; исправление и проверка автоматического cleanup остаются в P-01, AR-001 не объявлен закрытым по реализации.
- Код, конфиги и рабочая БД не изменены; окно отбора снятых для обучения OP-03 этим решением не выбрано.

### 2026-10-30 — состав P-01 утверждён владельцем

- Зафиксировано [решение о составе стабилизации](docs/decisions/2026-10-30-p01-scope.md): проверки существующих сценариев, исправление выявленных ошибок, изолированные тесты и независимый review. Перед зависимым исполнением согласуются открытые правила данных; unknown параметры не приняты автоматически.
- P-01 PLANNED / SCOPE APPROVED; acceptance статусы не изменены. Обучение ML, новый интерфейс оценки и публичный запуск остаются следующими этапами.

### 2026-10-30 — governance baseline принята после независимого PASS

- Дословно сохранён [fresh migration boundary re-review](docs/governance-reviews/migration-boundary-rereview.md), PASS только для MGOV; исторический FAIL сохранён. MR-001/MR-002 закрыты для migration по новому решению владельца.
- Coordinator зафиксировал MGOV COMPLETE / baseline ACCEPTED. Это administrative intake после проверенного snapshot, без product acceptance: все 47 статусов «Неподтверждено», OP открыты, P-* не начаты; обязательный regression первой стабилизации блокирует product release.

### 2026-10-30 — owner boundary decision, MR-001/MR-002 pending re-review

- Зафиксировано новое явное [owner decision](docs/decisions/2026-10-30-governance-boundary.md): migration только MGOV; формальный product milestone после принятия baseline. Сохранён прежний migration-review FAIL дословно.
- Оставшийся полный regression перенесён как обязательный release blocker первого этапа стабилизации (учёт в proposed P-01); проверки не объявлены DONE/N/A, 47 acceptance остаются «Неподтверждено».
- Учтён уже исполненный narrow smoke (15 safety + 2 main,0failures/errors/skips) и независимый VERIFIED_NARROW_SMOKE; новый runtime не выполнялся. Governance correction READY_FOR_RE_REVIEW, baseline pending independent acceptance, product scope/start остаются OPEN.

### 2026-10-30 — governance migration, pending independent review

- Сохранён исходный dirty snapshot и проверена связь с assessment APPROVE.
- Добавлены goals, source-based requirements, current/target specification, proposed controlled milestones, conservative acceptance и OPEN dependencies.
- Добавлены testing policy, адаптированный deterministic validator с tests и smoke placeholders (exit 2, NOT CONFIGURED).
- Добавлены project state, collaboration copy и additive AGENTS/docs navigation.
- Проверены ранее установленные 8 skills / 11 roles без переустановки; hooks не активировались.
- Production code/config/tests/schema не менялись, product stages не начинались. Baseline не принята; независимые evidence/migration gates и isolated smoke ещё нужны.
