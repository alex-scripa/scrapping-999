# P-02: получение пригодного источника

Дата: 2026-11-04. Статус: OWNER_AUTHORIZED: владелец ответил «разрешаю» на запрос schema-only проверки действующей БД и создания свежего backup после independent review. Точный script SHA получил [APPROVE](governance-reviews/p02-acquisition-safety-review-r3.md) и [одноразовый grant](evidence/p02/acquisition-grant.json). Реальные результаты: [schema probe](evidence/p02/source-schema-probe.json) и `docs/evidence/p02/acquisition-result.json` после завершения backup. Это новый acquisition scope, а не повторная заявка на восстановление отвергнутого архива.

Основание: [handoff](evidence/p02/handoff.md), [checkpoint review](governance-reviews/p02-snapshot-safety-review.md). GR-001/002 сохраняются. Архив `604a37ba…62143` не получает restore/profile grant. P-01 изменения на disposable fixtures не доказывают их применение к действующей БД.

## Предлагаемое действие владельцу

Разрешить Coordinator подготовить и провести ограниченную read-only проверку **только схемы** существующей локальной PostgreSQL и затем, если источник идентифицирован и доступен, создать новую согласованную резервную копию без изменения данных/схемы. Перед фактическим запуском Coordinator получает independent safety review точных скриптов/команд, source identity и ограничений. Это отдельное разрешение source acquisition; оно не разрешает backend startup, миграции, очистку, сбор данных, восстановление или обучение.

Источник-кандидат: `scrapping-999-postgres-1` по старым backup metadata. Имя само по себе недостаточно: проверить точный container ID, PostgreSQL image ID, состояние и локальную привязку к проекту, не выводя environment/credentials. Если источник не соответствует — STOP, не искать произвольную БД и не запускать остановленный сервис.

## Шаг A: bounded schema probe

Запуск только psql в уже работающей идентифицированной PostgreSQL, без приложения. Database/user выбираются из существующей конфигурации внутри контейнера без вывода секретов. Использовать `-X -v ON_ERROR_STOP=1`; таймаут команды не более 30 секунд, SQL statement_timeout 5 секунд и lock_timeout 1 секунда. Нужны только метаданные, никакие payload/адреса/контакты/строки объявлений не читать.

Точный SQL для последующего скрипта:

```sql
BEGIN READ ONLY;
SET LOCAL statement_timeout = '5s';
SET LOCAL lock_timeout = '1s';
SELECT current_database() AS database_name,
       current_setting('server_version') AS server_version,
       pg_database_size(current_database()) AS database_bytes;
SELECT table_schema, table_name, column_name, data_type
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name IN ('property_listing', 'property_listing_version',
                    'property_listing_review_event', 'experimental_dataset',
                    'experimental_dataset_row', 'flyway_schema_history')
ORDER BY table_name, ordinal_position;
COMMIT;
```

Не запускать Flyway и не создавать отсутствующие таблицы. Сохранить результат, exit code, source identity и UTC timestamp. Отсутствие versioned таблиц — фактический результат, не ошибка для исправления миграциями на источнике.

## Шаг B: fresh backup

После probe выбрать конкретную команду pg_dump совместимой версии, ограничить lock wait, wall time и проверить свободное место. Старый архив не перезаписывать. Предварительный предел wall time — 15 минут; фактический disk budget определить по database_bytes и доступному месту до запуска. Нельзя предполагать, что 1 GiB достаточно для dump, восстановления и индексов.

Новая копия сохраняется с уникальным именем в `runtime/backups/`, SHA-256, TOC, provenance/size/version/start/end/exit metadata. Не включать credentials в manifest/logs. Backup считается чувствительной локальной копией, а не автоматически sanitized ML dataset. Никакое внешнее размещение не разрешено. Неполный dump пометить FAILED, не использовать и не выдавать за подходящий snapshot.

## Развилка после получения metadata

1. **Есть versioned schema.** Проверить точную TOC копии; подготовить отдельный restore/sanitization contract и independent isolation review. В disposable копии измерить наличие и provenance реальных versioned observations. Наличие таблицы не доказывает наличие данных. Создание `experimental_dataset` не обязательно уже происходило на источнике; отсутствие frozen наборов само по себе не означает отсутствие пригодных observations. Возможность сформировать их отдельно требует нового рассмотрения contract, не отменяет checkpoint review.
2. **Есть только legacy schema/data.** Зафиксировать отсутствие подтверждённой временной истории для текущего протокола. Предложить отдельно ограниченный legacy data-quality audit на disposable копии и план дальнейшего накопления реальных версий. Нельзя превратить current rows в исторические observations с вымышленными датами или принять модель по synthetic fixtures. Решение о deployment collection/version migrations на рабочую БД — отдельный scope с backup, review и rollback plan; этим документом не разрешено.

## Deliverables и остановки

Исполнитель готовит source-probe script/contract, точный snapshot скрипта и запрос Coordinator на safety review. Coordinator организует новый независимый review и выдаёт только соответствующий разрешённому действию grant. После acquisition — source metadata, новый manifest/TOC/hash и обновлённая оценка suitability. Старый report сохраняется дословно; он не переписывается под новый источник.

STOP: неизвестный источник, несовместимый runtime, требование запуска приложения/миграций, секреты в выводе, отсутствие места, превышение лимита, попытка записи в источник. Никакого restore/profile/training автоматически после backup. Отдельный точный contract/grant обязателен для каждого следующего runtime scope.
