# P-02 acquisition result

Дата: 2026-11-04. Coordinator выполнил owner-authorized schema-only probe и fresh backup после [independent safety APPROVE](../../governance-reviews/p02-acquisition-safety-review-r3.md). Предыдущие BLOCK reports сохранены без изменений; EV-001/002/003 исправлены до запуска. [Exact grant](acquisition-grant.json) consumed, повторный запуск этим grant запрещён.

## Фактический результат

- Запуск: `D:/Miniconda3/python.exe -B scripts/p02_acquire_snapshot.py`, exit 0, 2026-11-04 10:04:05–10:05:48 UTC. Docker metadata первоначально недоступны в sandbox; разрешённое повышение прав позволило read-only identity check и точный runtime. Отказ Docker до запуска не являлся SQL/backup run.
- [Schema probe](source-schema-probe.json): PostgreSQL 17.11, `scrapping999`, database size 7,425,439,411 bytes. Из шести проверенных таблиц существуют `property_listing` и `flyway_schema_history`. Это metadata-only query; данные объявлений не профилировались.
- Новая копия: `runtime/backups/scrapping999-p02-20261104T100405Z-fb37d0e4.dump`, 524,134,159 bytes.
- SHA-256: `77056b0a4e148ef9ba78ad3131ecfa7c9907924d9f9af56b7632abafb0c029dc`. Дополнительный host rehash совпал.
- pg_dump exit 0; pg_restore --list exit 0; полный archive read с SQL output в `/dev/null` exit 0. Это проверка чтения архива, не тест восстановления.
- [Execution metadata](acquisition-result.json) содержат source container/image, script hash, resource limits и времена. Рядом с dump сохранены metadata, TOC и SHA sidecars. Dump не sanitized, не restored и не profile-approved.

## Suitability и следующий scope

В новой TOC также отсутствуют `property_listing_version`, `property_listing_review_event`, `experimental_dataset` и `experimental_dataset_row`. Более свежая копия не устранила source-schema gap. Статус P-02: **BLOCKED_VERSIONED_SOURCE_UNAVAILABLE**; все шесть сегментов остаются не измерены. Нет claims о качестве, обучении, независимом holdout или product completion.

Для продолжения требуется отдельно рассмотреть legacy data-quality audit на sanitized disposable копии, а также способ накопления реальных versioned observations. Legacy rows нельзя автоматически объявлять историческими observations; наличие current данных не доказывает доступную временную глубину. Применение schema migrations к копии само по себе не создаёт историю.

Текущий grant не разрешает restore, sanitization runtime, profile, migrations/deployment или training. Исполнитель может готовить точный контракт legacy-аудита offline; перед новым runtime Coordinator получает необходимое owner scope, independent isolation review и новый exact grant. Исходники, schema и данные действующей БД не изменялись этим acquisition script; приложение не запускалось. Все 47 acceptance остаются неподтверждёнными.
