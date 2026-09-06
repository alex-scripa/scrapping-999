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
Invoke-RestMethod -Method Post 'http://localhost:18080/api/v1/detail-runs?limit=400'
```

Process all currently eligible records in sequential 400-record batches:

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

- `PENDING` — eligible for detail processing;
- `RETRY` — transient or parsing failure retained for a later pass;
- `COMPLETED` — detail page persisted successfully;
- `NOT_FOUND` — source returned 404 and the listing is marked inactive when applicable;
- `SKIPPED_UNSUPPORTED_OFFER_TYPE` — terminal non-error policy skip;
- `FAILED` — terminal/manual-review condition.

The UI's actionable count follows the same eligibility rule as the worker. A retryable record already attempted in the current queue cycle is not repeatedly retried inside the same “all” job.

## Rate limits and retries

Defaults are configured in `backend/src/main/resources/application.yml`:

```yaml
maximum-requests-per-minute: 100
minimum-request-interval: 600ms
maximum-concurrent-requests: 1
maximum-retry-attempts: 3
retry-delays: [10s, 30s, 90s]
```

The limiter is global and includes BNM requests and retries. Do not increase concurrency to compensate for slow responses. Respect `Retry-After`; repeated 429 responses pause the affected work. A 403, CAPTCHA or anti-bot challenge must stop the run and be investigated rather than bypassed.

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
