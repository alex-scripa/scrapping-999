# API Reference

The backend exposes OpenAPI at `/v3/api-docs` and Swagger UI at `/swagger-ui.html` when running locally on port 18080.

## Collection and job control

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `POST` | `/api/v1/discovery-runs` | Start catalog discovery. |
| `GET` | `/api/v1/discovery-runs/{runId}` | Read discovery progress. |
| `GET` | `/api/v1/discovery-runs/{runId}/events` | Read discovery events after an event ID. |
| `POST` | `/api/v1/discovery-runs/{runId}/cancel` | Request safe discovery cancellation. |
| `POST` | `/api/v1/detail-runs?limit=400` | Process a bounded detail batch. |
| `POST` | `/api/v1/detail-runs/all` | Process all eligible records in sequential 400-record batches. |
| `POST` | `/api/v1/detail-runs/requeue-skipped` | Requeue terminal skips after an explicit policy change. |
| `GET` | `/api/v1/detail-runs/{runId}` | Read detail progress. |
| `GET` | `/api/v1/detail-runs/{runId}/events` | Read detail events. |
| `POST` | `/api/v1/detail-runs/{runId}/cancel` | Request safe detail cancellation. |
| `GET` | `/api/v1/scraping-jobs/overview` | Queue counts, active jobs, and recent history. |
| `GET` | `/api/v1/scraping-jobs` | List recent jobs. |
| `GET` | `/api/v1/scraping-jobs/{runId}` | Read a unified job record. |
| `GET` | `/api/v1/scraping-jobs/{runId}/events` | Read the unified event stream. |
| `POST` | `/api/v1/scraping-jobs/{runId}/cancel` | Cancel an active job. |

## Listings and history

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/listings` | Search listings with filters, pagination, and sorting. |
| `GET` | `/api/v1/listings/facets` | Get filter values and ranges. |
| `GET` | `/api/v1/listings/dashboard/summary` | Get market and collection summary. |
| `GET` | `/api/v1/listings/{id}` | Read the current normalized listing. |
| `GET` | `/api/v1/listings/{id}/price-history` | Read price observations for the listing ID. |
| `GET` | `/api/v1/listings/{id}/snapshots` | Read content versions and raw snapshot data. |
| `GET` | `/api/v1/listings/{id}/lifecycle` | Read lifecycle events. |
| `GET` | `/api/v1/listings/{id}/attributes?includeRaw=true` | Read normalized and raw attributes/amenities. |
| `GET` | `/api/v1/listings/{id}/physical-object` | Read duplicate/physical-object candidates. |

## EDA, quality, and derived data

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/eda/overview` | Get the filtered EDA slice and charts' data. |
| `GET` | `/api/v1/eda/associations` | Get Pearson, Spearman, Cramér's V, and mutual information. |
| `GET` | `/api/v1/data-quality/summary` | Inspect missing and mismatched typed/raw fields. |
| `POST` | `/api/v1/property-listings/field-validation/backfill` | Safely backfill recoverable typed fields. |
| `GET` | `/api/v1/data-intelligence/overview` | Read derived-layer coverage and latest profile. |
| `POST` | `/api/v1/data-intelligence/rebuild` | Rebuild features, snapshots, geo data, duplicate candidates, and profiles. |
| `GET` | `/api/v1/data-intelligence/duplicate-groups` | List duplicate candidates. |
| `GET` | `/api/v1/data-intelligence/dataset-profiles` | List dataset profiles. |
| `POST` | `/api/v1/data-intelligence/dataset-profiles` | Generate a new dataset profile. |

## Example job monitoring

```powershell
$job = Invoke-RestMethod -Method Post http://localhost:18080/api/v1/discovery-runs
do {
  Start-Sleep -Seconds 5
  $state = Invoke-RestMethod "http://localhost:18080/api/v1/scraping-jobs/$($job.runId)"
  $state | Select-Object status,current_segment,current_page,pages_processed,items_observed,items_inserted,last_heartbeat_at
} while ($state.status -in @('QUEUED','RUNNING','CANCELLING'))
```

The API is intended for local research operations. Add authentication, authorization, and production network controls before exposing it outside a trusted environment.
