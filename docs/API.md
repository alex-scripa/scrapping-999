# API Reference

The backend exposes OpenAPI at `/v3/api-docs` and Swagger UI at `/swagger-ui.html` when running locally on port 18080.

## Collection and job control

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `POST` | `/api/v1/discovery-runs` | Start catalog discovery. |
| `GET` | `/api/v1/discovery-runs/{runId}` | Read discovery progress. |
| `GET` | `/api/v1/discovery-runs/{runId}/events` | Read discovery events after an event ID. |
| `POST` | `/api/v1/discovery-runs/{runId}/cancel` | Request safe discovery cancellation. |
| `POST` | `/api/v1/detail-runs?limit=2000` | Process up to 2,000 detail records in one run (up to the configured safety ceiling). |
| `POST` | `/api/v1/detail-runs/refresh?limit=2000&minimumAgeHours=24` | Refresh old, successfully parsed records without erasing price history. |
| `POST` | `/api/v1/detail-runs/all` | Process all eligible records in sequential bounded batches. |
| `POST` | `/api/v1/detail-runs/requeue-skipped` | Requeue terminal skips after an explicit policy change. |
| `GET` | `/api/v1/detail-runs/{runId}` | Read detail progress. |
| `GET` | `/api/v1/detail-runs/{runId}/events` | Read detail events. |
| `POST` | `/api/v1/detail-runs/{runId}/cancel` | Request safe detail cancellation. |
| `GET` | `/api/v1/scraping-jobs/overview` | Queue counts, active jobs, and recent history. |
| `GET` | `/api/v1/scraping-jobs?limit=50&runType=DISCOVERY` | List recent jobs; `runType` can be `DISCOVERY` or `DETAIL`. |
| `GET` | `/api/v1/scraping-jobs/{runId}` | Read a unified job record. |
| `GET` | `/api/v1/scraping-jobs/{runId}/events` | Read the unified event stream. |
| `POST` | `/api/v1/scraping-jobs/{runId}/cancel` | Cancel an active job. |
| `GET` | `/api/v1/scraping-runs?runType=DISCOVERY&jobId={runId}&limit=100` | Read per-catalog Discovery or per-batch Detail metrics. |
| `GET` | `/api/v1/scraping-runs/{segmentRunId}/observations?page=0&size=50&sort=pageAsc` | Page through listing IDs and card titles seen in one Discovery catalog pass. |

Discovery and Detail history are separate concepts. A Discovery job reports catalog cards observed, IDs inserted into the queue, IDs already known to the queue, and pagination coverage. `scraping_run` preserves its per-catalog segment counters (including cards, unique IDs within that segment, duplicate cards, pages and whether the catalog end was reached). A Detail job reports page fetch attempts and listing outcomes. Historical Discovery job totals are derived from its segment rows so older multi-catalog jobs do not show only the last segment's counters.

Per-listing Discovery observations are retained by catalog pass without an age expiry until a separately approved deletion policy exists, including source ID, card title, first/last page, occurrence count, and observation timestamps. The observations endpoint includes old records through its existing server pagination and sorting. Legacy retention-days values are ignored; the former cleanup method performs no deletion and is no longer scheduled. Run and segment aggregates remain available. See the [owner retention decision](decisions/2026-10-30-retention-all-data.md) and [verified P-01 package](governance-reviews/p01-retention-result-review.md). This describes the updated source; existing running deployments require an explicit update to acquire this behavior.

## Listings and history

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/listings` | Search listings with filters, pagination, and sorting. The repeated `districts` parameter is restricted to `region=Кишинёв мун.` and `city=Кишинёв`. |
| `GET` | `/api/v1/listings/facets` | Get filter values and ranges; district values are returned only for `region=Кишинёв мун.` and `city=Кишинёв`. |
| `GET` | `/api/v1/listings/dashboard/summary` | Get market and collection summary. |
| `GET` | `/api/v1/listings/map?zoom=7` | Get zoom-aware spatial cells for all listings (zoom 6–19), with optional `propertyType`, `offerType`, and `activeOnly` filters. |
| `GET` | `/api/v1/listings/map/cell?zoom=16&gridX=...&gridY=...&sort=activeDesc` | Get a paginated list of listings represented by a selected map cell; `page` defaults to 0, `size` defaults to 25 (maximum 50), and `sort` defaults to `activeDesc`. Allowed sort keys: `title`, `type`, `location`, `area`, `priceMdl`, and `active`, each with `Asc`/`Desc`. |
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
| `GET` | `/api/v1/data-intelligence/dataset-profiles/latest` | Read the latest profile and its declared asking-price target/criteria. |
| `GET` | `/api/v1/data-intelligence/dataset-profiles/{profileId}/examples?page=0&size=50&sort=observedAt&direction=desc` | Read frozen feature/target examples; server allowlist sorting, page size ≤200. |
| `GET` | `/api/v1/data-quality/collection-metrics?days=30` | Compare Discovery and Detail daily metrics, actual seller-price changes, 404s, confirmed deactivations, availability states, and quality signals; days 1–90. |

`NOT_FOUND` records are not immediately deactivated. Persisted active listings require three 404 confirmations spaced at least 24 hours apart; see [the Russian collection quality and dataset contract](DATA_QUALITY.ru.md). Dataset profiles target MDL-normalized **seller asking price**, not transaction prices.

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


## Internal experimental datasets (P-01)

The existing default-disabled administrative bearer capability protects all three new routes: POST `/api/v1/admin/experimental-datasets` with explicit inclusive `observedFrom`, `asOf`, `samplingMode: ALL_OBSERVATIONS`; GET `/{id}/examples` with server pagination/sort allowlist; GET `/{id}/export` with the frozen canonical JSON bytes. Responses use no-store. See [contract/limits](P01_EXPERIMENTAL_DATASETS.md) and [independent bounded result review](governance-reviews/p01-datasets-result-review.md). Six segments and historical observations are experimental data preparation; no training/production admission/window choice is implied. Existing research-profile endpoints remain unchanged. Working deployment was not updated.
