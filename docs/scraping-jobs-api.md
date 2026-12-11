# Управляемые запуски discovery и detail

Обе фазы запускаются асинхронно. `POST` сразу возвращает `runId`; обработка выполняется одним worker-потоком и продолжает использовать общий limiter: настроенный максимум 200 запросов в минуту, интервал не короче 300 мс и один параллельный HTTP-запрос.

## Discovery

```text
POST /api/v1/discovery-runs
GET  /api/v1/discovery-runs/{runId}
GET  /api/v1/discovery-runs/{runId}/events?afterId=0&limit=100
POST /api/v1/discovery-runs/{runId}/cancel
```

## Detail

```text
POST /api/v1/detail-runs?limit=1000
GET  /api/v1/detail-runs/{runId}
GET  /api/v1/detail-runs/{runId}/events?afterId=0&limit=100
POST /api/v1/detail-runs/{runId}/cancel
```

Управление через общий маршрут также доступно:

```text
GET  /api/v1/scraping-jobs?limit=50&runType=DISCOVERY
GET  /api/v1/scraping-jobs/{runId}
GET  /api/v1/scraping-jobs/{runId}/events
POST /api/v1/scraping-jobs/{runId}/cancel
GET  /api/v1/scraping-runs?runType=DISCOVERY&jobId={runId}&limit=100
GET  /api/v1/scraping-runs/{segmentRunId}/observations?page=0&size=50&sort=pageAsc
```

События сохраняются в `scraping_job_event`, поэтому их можно запрашивать после переподключения. Отмена кооперативная: текущий HTTP-запрос завершается, затем worker останавливается на границе batch. Уже сохранённые записи очереди и объектов не откатываются.

Параметр `limit` — это общий максимум объявлений для одного detail-job (от 1 до
400), а не размер внутреннего пакета. Поэтому `limit=1` безопасен для smoke-теста
и не продолжает обработку следующих записей.

Статусы запуска: `QUEUED`, `RUNNING`, `CANCELLING`, `CANCELLED`, `SUCCESS`, `PARTIAL_SUCCESS`, `FAILED`. В интерфейсе история разделена: Discovery jobs, метрики сегментов Discovery и Detail jobs.

Для Discovery счётчики имеют разные смыслы:

- `listing_cards_observed` — карточки, просмотренные в страницах каталога, включая повторяющиеся ID в пределах обхода;
- `unique_ids_observed` — уникальные ID внутри одного сегмента каталога;
- `duplicate_id_count` — повтор ID, встретившийся повторно в страницах этого сегмента;
- `inserted_count` — ID, впервые добавленные в очередь;
- `rediscovered_count` — ID, которые уже существовали в очереди к моменту upsert;
- `pages_processed` — страницы сегмента, успешно обработанные до сохранения прогресса;
- `final_page_reached` — подтверждено ли достижение конца сегмента. Если нет, запуск сегмента и Discovery job считаются `PARTIAL_SUCCESS` (либо `FAILED` при ошибке), а не полным обходом.

Счётчики Discovery job — суммы сегментных записей `scraping_run`. Это также исправляет отображение старых запусков, где ранее верхнеуровневая строка перезаписывалась прогрессом очередного сегмента. Для подробностей используйте фильтры `runType` и `jobId` в `/api/v1/scraping-runs`. Detail хранится отдельными job-запусками; endpoint `scraping-runs?runType=DETAIL&jobId=...` даёт метрики отдельных batch.

Для каждого Discovery-прохода подробные наблюдения сохраняются в `discovery_listing_observation` без возрастного срока удаления до отдельного решения владельца: source ID, заголовок карточки, первая/последняя страница и позиция, число повторных встреч и времена наблюдения. Одна строка соответствует одному уникальному ID в одном проходе; повтор карточки увеличивает `occurrence_count`. `GET /api/v1/scraping-runs/{segmentRunId}/observations` возвращает сортируемую сервером страницу всех сохранённых данных, включая старые (по умолчанию — порядок обхода, первая страница и позиция сначала). Legacy retention-days игнорируется, ежедневный scheduled cleanup удалён, совместимый прежний метод очистки не выполняет SQL. Очередь и агрегаты `scraping_run` сохраняются. Проходы до установки этой схемы не имеют восстанавливаемого списка ID. [Изолированная проверка и независимый review](governance-reviews/p01-retention-result-review.md) относятся к обновлённому коду; работающий сервис при этом не перезапускался.

Новые сегментные запуски также содержат `discovery_mode`: `FULL` — полный контрольный обход; `INCREMENTAL` — сканирование хвоста с перекрытием двух страниц. По умолчанию полный обход выполняется не реже одного раза в 24 часа (`SCRAPING_DISCOVERY_FULL_SWEEP_INTERVAL`), размер перекрытия задаётся `SCRAPING_DISCOVERY_INCREMENTAL_OVERLAP_PAGES`. Для инкрементального решения выполняется короткий запрос с одной карточкой для получения актуального общего счётчика; эта карточка не записывается в очередь. ID сохраняются только из страниц выбранного прохода. Первый запуск сегмента, истёкший интервал полного сканирования или уменьшение каталога включает полный обход. Если число результатов не совпало со счётчиком, короткий запрос на следующем offset подтверждает конец каталога; в checkpoint записывается фактически подтверждённый размер. Если incremental неожиданно закончился раньше прошлого контрольного размера, checkpoint помечается для полного прохода при следующем запуске. Checkpoint обновляется лишь после успешного достижения конца, не при частичном/ошибочном запуске. Старые строки без `discovery_mode` помечаются в интерфейсе как исторические.

При неизвестном общем количестве страниц процент прогресса не вычисляется; клиент должен показывать indeterminate progress. `scraping_run` привязывается к job через `job_id` и обновляется после каждого batch.


## P-01: ownership, отмена и контрольные точки

В обновлённом коде каждый захват detail очереди получает отдельный token/processing_job_id; поздний worker после recovery/reclaim не сохраняет результат. Подтверждение результата и business persistence выполняются под проверкой job→queue в одной транзакции. Terminal/cancel status не возрождается поздним finish. Explicit refresh возвращает достаточно старые confirmed-inactive записи по текущему параметру minimumAgeHours, обычный discovery terminal state не сбрасывает.

Checkpoint фиксирует успешную segment watermark, сохраняет время full sweep и не регрессирует от старого результата. Отмена/ошибка, включая отмену из callback пустого результата, не продвигает checkpoint. Это segment restart с overlap, не заявление per-page resume. [Независимый result review](governance-reviews/p01-queue-scheduler-result-review.md) подтвердил bounded scenario; real-clock recurring scheduler и working deployment этим запуском не проверены/не обновлены.
