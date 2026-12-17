# Operations Guide

## Start and stop

From the repository root:

```powershell
docker compose up --build -d
docker compose ps
```

Health and UI checks:

```powershell
Invoke-RestMethod http://localhost:18080/actuator/health
Invoke-WebRequest -UseBasicParsing http://localhost:5173/collection
```

Stop containers while keeping the PostgreSQL volume:

```powershell
docker compose stop
```

Do not use `docker compose down -v` unless deleting the local research database is intentional.

## Run discovery

```powershell
$job = Invoke-RestMethod -Method Post http://localhost:18080/api/v1/discovery-runs
$job
```

Monitor the returned `runId`:

```powershell
Invoke-RestMethod "http://localhost:18080/api/v1/discovery-runs/$($job.runId)"
```

Discovery is idempotent. It can add new queue records and update preview data for existing records. It does not download detail pages.

## Run detail processing

Process a bounded batch:

```powershell
Invoke-RestMethod -Method Post 'http://localhost:18080/api/v1/detail-runs?limit=1000'
```

Process all currently eligible records in sequential bounded batches:

```powershell
Invoke-RestMethod -Method Post http://localhost:18080/api/v1/detail-runs/all
```

Only one discovery or detail job of each type may be active at a time. The job is cancellable and writes heartbeats and counters to PostgreSQL.

## Monitor a run

```powershell
Invoke-RestMethod http://localhost:18080/api/v1/scraping-jobs/overview
Invoke-RestMethod 'http://localhost:18080/api/v1/scraping-jobs?limit=20'
Invoke-RestMethod "http://localhost:18080/api/v1/scraping-jobs/$runId/events?afterId=0&limit=100"
```

Important counters:

- queue total — all unique IDs ever inserted into the discovery queue, including records already processed, not found, skipped, failed, and active;
- `queueActionable` / UI button “Загрузить все доступные” — only records eligible now: `PENDING` plus `RETRY` records with `attempt_count=0`. It is not the total queue size;
- `PENDING` — waiting for the detail page to be read;
- `RETRY` — transient or parsing failure retained for a later pass;
- `COMPLETED` — detail page persisted successfully;
- `NOT_FOUND` — source returned 404 and the listing is marked inactive when applicable;
- `SKIPPED_UNSUPPORTED_OFFER_TYPE` — terminal non-error policy skip;
- `FAILED` — terminal/manual-review condition.
- `PROCESSING` — currently claimed by an active detail worker; it is not included in “all eligible” until its state changes.

The UI's actionable count follows the same eligibility rule as the worker. A retryable record already attempted in the current queue cycle is not repeatedly retried inside the same “all” job.

Discovery's segment table links to the exact listing IDs found during that catalog pass. Detailed observations (including card title and source page) are retained without an age expiry until a separate owner decision permits deletion. The API exposes retained records through server pagination/sorting. Legacy retention-days values are ignored with a warning; the cleanup method performs no SQL and has no scheduled trigger, so a legacy cleanup-cron value cannot reactivate deletion. Run aggregates and queue data remain intact. See the [P-01 package review](governance-reviews/p01-retention-result-review.md). Existing running services were not restarted or deployed as part of this isolated verification; source changes take effect only when that deployment is updated.

## Rate limits and retries

Defaults are configured in `backend/src/main/resources/application.yml`:

```yaml
maximum-requests-per-minute: 200
minimum-request-interval: 300ms
maximum-concurrent-requests: 1
maximum-retry-attempts: 3
retry-delays: [10s, 30s, 90s]
```

The limiter is global and includes BNM requests and retries. Do not increase concurrency to compensate for slow responses. Respect `Retry-After`; repeated 429 responses pause the affected work. A 403, CAPTCHA or anti-bot challenge must stop the run and be investigated rather than bypassed.

The 200 requests/minute value is a hard ceiling, not a target rate. Keep `maximum-concurrent-requests: 1`. Discovery, detail pages, exchange-rate requests, and retries share the same limiter. Stop and investigate repeated 429s, 403s, CAPTCHA, or anti-bot challenges; do not bypass them.

Periodic discovery and refresh ticks are persisted in `scraping_schedule_request`. If the worker is busy, same-type ticks coalesce instead of disappearing; the oldest pending type is dispatched after the worker becomes idle. Pending schedule state and coalesced tick counts are included in `/api/v1/scraping-jobs/overview`.

## Recovery procedure

1. Inspect `/api/v1/scraping-jobs/overview` and backend logs.
2. Check whether the error is transient, a source-schema change, or a policy skip.
3. If the source structure changed, keep the affected records in `RETRY` and update the parser/tests before re-running.
4. Re-run discovery to refresh queue previews and requeue retryable records when appropriate.
5. Use `POST /api/v1/detail-runs/requeue-skipped` only after intentionally changing the supported-offer policy.
6. Rebuild derived data only after detail processing has settled:

```powershell
Invoke-RestMethod -Method Post http://localhost:18080/api/v1/data-intelligence/rebuild
```

## Development checks

Backend Docker build and tests:

```powershell
docker build --target build -t scrapping-999-backend-build ./backend
docker run --rm scrapping-999-backend-build ./mvnw test
```

Frontend:

```powershell
Push-Location frontend
pnpm install --frozen-lockfile
pnpm build
Pop-Location
```

Before a public push, verify that `.env`, database dumps, runtime logs, generated reports, `node_modules`, and build directories are not staged.


## P-01 queue ownership and recovery update

The updated source uses a distinct random token for each detail claim in worker_id and records processing_job_id. Completion locks a RUNNING DETAIL job before the exact PROCESSING queue/job/token, then persists the result and terminal state in one transaction; HTTP runs outside that transaction. A recovered or reclaimed lease cannot commit late data. Callback errors roll back writes; cancellation/late finish cannot revive terminal jobs.

Explicit production refresh also considers confirmed-inactive COMPLETED/NOT_FOUND rows aged by the caller-supplied minimumAgeHours from last404. Ordinary discovery preserves terminal/PROCESSING states. No new cadence is selected. Successful segment checkpoints are job-fenced and nonregressing; cancelled/failed scans do not advance their watermark, including cancellation after an empty-page progress callback.

[Independent bounded package review](governance-reviews/p01-queue-scheduler-result-review.md) and [disposable run](evidence/smoke-20261030T175435Z-072130e9/result.json) verify these controlled service/repository paths. They do not establish real-clock recurring operation or per-page resume offsets. Working deployments were not restarted/updated; changes apply only after an explicit deployment update.

## Models, price check, backups, notifications, CI

See [MODEL_AND_BACKUP_OPERATIONS.ru.md](MODEL_AND_BACKUP_OPERATIONS.ru.md): per-segment models, the `predictor` service, daily `pg_dump` with rotation and restore check, Telegram/webhook notifications and the GitHub Actions workflow.
