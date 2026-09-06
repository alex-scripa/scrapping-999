# Управляемые запуски discovery и detail

Обе фазы запускаются асинхронно. `POST` сразу возвращает `runId`; обработка выполняется одним worker-потоком и продолжает использовать общий limiter: не более 100 запросов в минуту, минимальный интервал 600 мс и один параллельный HTTP-запрос.

## Discovery

```text
POST /api/v1/discovery-runs
GET  /api/v1/discovery-runs/{runId}
GET  /api/v1/discovery-runs/{runId}/events?afterId=0&limit=100
POST /api/v1/discovery-runs/{runId}/cancel
```

## Detail

```text
POST /api/v1/detail-runs?limit=400
GET  /api/v1/detail-runs/{runId}
GET  /api/v1/detail-runs/{runId}/events?afterId=0&limit=100
POST /api/v1/detail-runs/{runId}/cancel
```

Управление через общий маршрут также доступно:

```text
GET  /api/v1/scraping-jobs/{runId}
GET  /api/v1/scraping-jobs/{runId}/events
POST /api/v1/scraping-jobs/{runId}/cancel
```

События сохраняются в `scraping_job_event`, поэтому их можно запрашивать после переподключения. Отмена кооперативная: текущий HTTP-запрос завершается, затем worker останавливается на границе batch. Уже сохранённые записи очереди и объектов не откатываются.

Параметр `limit` — это общий максимум объявлений для одного detail-job (от 1 до
400), а не размер внутреннего пакета. Поэтому `limit=1` безопасен для smoke-теста
и не продолжает обработку следующих записей.

Статусы запуска: `QUEUED`, `RUNNING`, `CANCELLING`, `CANCELLED`, `SUCCESS`, `PARTIAL_SUCCESS`, `FAILED`. Для discovery доступны текущий сегмент, страница, количество карточек, вставленных и повторно обнаруженных ID. Для detail доступны обработанные, завершённые, пропущенные, не найденные и повторяемые записи.

При неизвестном общем количестве страниц процент прогресса не вычисляется; клиент должен показывать indeterminate progress. `scraping_run` привязывается к job через `job_id` и обновляется после каждого batch.
