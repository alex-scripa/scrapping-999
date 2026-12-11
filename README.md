# Moldova Real Estate Research Platform

An open, reproducible research platform for collecting public real-estate listings from [999.md](https://999.md), studying Moldova's housing market, and preparing reliable datasets for exploratory data analysis (EDA) and machine-learning experiments.

The project separates discovery from detail ingestion, keeps the source listing identity stable, preserves raw public attributes, records price history, and exposes both an operational API and a Vue-based research UI. It is designed for research and engineering experimentation, not for bypassing access controls or replacing the source marketplace.

## Why this project exists

Real-estate data is difficult to use directly: listings change, disappear, use multiple currencies, expose semi-structured attributes, and may represent the same physical property more than once. This project provides a controlled pipeline that:

- discovers apartment and house listing URLs across Moldova;
- loads public detail pages and classifies sale and rental offers;
- normalizes source attributes into ML-friendly columns while retaining safe raw values;
- converts prices to Moldovan lei using National Bank of Moldova (BNM) rates;
- tracks price changes, snapshots, lifecycle events, data quality, and duplicate candidates;
- serves reproducible EDA views and derived feature datasets;
- makes collection jobs observable and cancellable through REST and Swagger.

## Implemented functionality

### Data collection

- GraphQL-backed discovery through the approved public `POST /graphql` endpoint.
- Configured apartment and house catalog segments, sorted from oldest to newest.
- Idempotent queue upserts keyed by `(source, source_listing_id)`.
- Safe pagination, duplicate detection, rediscovery counters, and run metrics.
- Detail processing through normal public HTTP requests; no browser session emulation, Playwright, Selenium, `/api/` scraping, or JavaScript execution.
- Supported offer types: `SALE`, `RENT_DAILY`, `RENT_MONTHLY`, and `UNKNOWN`.
- Terminal handling for unsupported wanted-to-buy and wanted-to-rent offers.
- Shared configurable request limiter: 200 requests/minute, 300 ms minimum interval, one concurrent request, and bounded transient retries.
- Identifiable configurable User-Agent and explicit handling for 403, CAPTCHA, anti-bot responses, 429, and retryable 5xx responses.

### Storage and data integrity

- PostgreSQL schema managed by Flyway migrations.
- `listing_discovery_queue` for discovered URLs and operational state.
- `property_listing` for the current normalized listing.
- `property_sale_listing` and `property_rental_listing` for offer-specific values.
- `property_price_history` for price observations per 999.md listing ID.
- `property_listing_snapshot` for content versions and raw public payloads.
- `property_listing_lifecycle_event` for first-seen, update, price, activation, and deactivation events.
- Raw attributes, amenities, location, and sanitized listing snapshots are retained for auditability.
- BNM exchange-rate date and source are stored with converted values.

### Research and ML preparation

- Derived ML features with explicit feature versions.
- Coverage and validation reports for fields that are empty while raw values exist.
- Safe backfill endpoint for recoverable normalized fields.
- Candidate physical-object matching and duplicate groups; source listings are never silently merged or deleted.
- Dataset profiles with cleaning rules, quantiles, coverage, and drift indicators.
- EDA statistics, distributions, price/area relationships, box plots, outlier candidates, geographic summaries, and correlation/association matrices (Pearson, Spearman, Cramér's V, and mutual information).
- Analytical cleaning excludes implausible records such as zero/near-zero areas without deleting source data.

### User interface and API

The Vue 3 + TypeScript UI includes:

- market overview and operational health;
- searchable listing catalog with filters and pagination;
- listing details, raw attributes, snapshots, lifecycle, and price history;
- EDA workspace and correlation heatmaps;
- collection controls for discovery and detail jobs;
- live queue counters, heartbeats, job events, cancellation, and history;
- data-quality and safe-backfill controls.

The backend publishes OpenAPI documentation through Swagger UI.

## Architecture

```text
999.md public catalogs / detail pages
                 |
        discovery (public GraphQL)
                 |
      listing_discovery_queue
                 |
       detail HTTP + parsers
                 |
       property_listing + history
                 |
      derived features / EDA / ML
                 |
       REST API + Vue research UI
```

| Component | Responsibility | Technology |
| --- | --- | --- |
| `backend/` | Collection, parsing, normalization, persistence, jobs, REST/OpenAPI | Java 25, Spring Boot 4, Spring Data JPA, Flyway |
| `frontend/` | Operational dashboard, listing search, EDA and charts | Vue 3, TypeScript, Vite, Chart.js |
| PostgreSQL | Durable queue, listing, history and research-layer storage | PostgreSQL 17 |
| `ml/` | Reserved integration area for notebooks, training and evaluation | Python-facing data contracts |
| `database/` | Database ownership and migration notes | Markdown |

## Quick start with Docker

Requirements:

- Docker Desktop with Compose;
- JDK 25 only if running backend commands outside Docker;
- Node.js/pnpm only if developing the frontend outside Docker.

Start all services from the repository root:

```powershell
docker compose up --build -d
```

Open:

- UI: <http://localhost:5173>
- Swagger UI: <http://localhost:18080/swagger-ui.html>
- OpenAPI JSON: <http://localhost:18080/v3/api-docs>
- Health: <http://localhost:18080/actuator/health>

Stop services without deleting the database volume:

```powershell
docker compose stop
```

The default local database is `scrapping999` with user/password `postgres` and is configurable through `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, and `POSTGRES_PORT`.

## Running collection jobs

The UI's **Collection** page exposes the same operations as REST:

```powershell
# Discover new and rediscovered listing links
Invoke-RestMethod -Method Post http://localhost:18080/api/v1/discovery-runs

# Process one bounded batch
Invoke-RestMethod -Method Post 'http://localhost:18080/api/v1/detail-runs?limit=1000'

# Process all currently eligible queue records in sequential bounded batches
Invoke-RestMethod -Method Post http://localhost:18080/api/v1/detail-runs/all

# Recheck up to 400 old completed listings without clearing price history
Invoke-RestMethod -Method Post 'http://localhost:18080/api/v1/detail-runs/refresh?limit=400&minimumAgeHours=24'

# Monitor queue and active jobs
Invoke-RestMethod http://localhost:18080/api/v1/scraping-jobs/overview
```

`/detail-runs/all` is still subject to the global HTTP limiter and to the configured safety ceiling. It does not increase concurrency or bypass source restrictions.

Periodic discovery (every 15 minutes) and a separate bounded detail refresh are opt-in via `SCRAPING_SCHEDULE_ENABLED=true`; enable this on only one backend instance. Public 404s deactivate listings, while source pages with no usable price remain explicitly flagged for review. The local OSM import and historical geographic feature calculation are documented in [docs/GEO_ML_FEATURES.ru.md](docs/GEO_ML_FEATURES.ru.md); operational queue rules are in [docs/AUTOMATED_COLLECTION.ru.md](docs/AUTOMATED_COLLECTION.ru.md). No ML model training is started by these jobs.

## Key API groups

- `/api/v1/discovery-runs` — discover catalog links.
- `/api/v1/detail-runs` — process detail pages, requeue supported records, and cancel jobs.
- `/api/v1/scraping-jobs` — unified job status, queue overview, history, events, and cancellation.
- `/api/v1/listings` — listing search, facets, details, raw attributes, snapshots, lifecycle, physical-object links, and price history.
- `/api/v1/eda` — filtered EDA and association matrices.
- `/api/v1/data-intelligence` — derived features, duplicate candidates, geo enrichment, dataset profiles, and rebuilds.
- `/api/v1/data-quality` and `/api/v1/property-listings/field-validation` — validation and safe backfill.

See [docs/PROJECT_OVERVIEW.md](docs/PROJECT_OVERVIEW.md) for the full research and implementation description and [docs/OPERATIONS.md](docs/OPERATIONS.md) for operational procedures.

## Testing

Backend tests can be executed in the Docker build environment (which provides JDK 25):

```powershell
docker build --target build -t scrapping-999-backend-build ./backend
docker run --rm scrapping-999-backend-build ./mvnw test
```

Frontend production build:

```powershell
cd frontend
pnpm install --frozen-lockfile
pnpm build
```

Some integration tests require Testcontainers and a Docker socket. The deterministic parser, normalization, GraphQL contract, and service tests run without an external database.

## Data and legal/ethical boundaries

Only public, non-personal listing data needed for real-estate research is intended to be collected. Do not collect contacts, private account data, images unless separately approved, or personal seller profiling. Respect 999.md terms, robots/access restrictions, HTTP limits, retry-after instructions, and applicable law. A 403, CAPTCHA, or anti-bot challenge stops the affected run; the project does not implement evasion.

## Project status and next research steps

The ingestion, storage, observability, UI and EDA foundations are implemented. The `ml/` area is intentionally kept as a stable read-only consumer boundary so that model experiments can be developed independently from collection code.

Recommended next steps are feature review with domain experts, richer time-based validation, model baselines for price estimation, uncertainty reporting, and monitoring of source-schema drift.

## License and source attribution

This repository is a research/engineering project. Add the repository's chosen license before public redistribution. Source listing data belongs to its source publisher; store and use it according to applicable terms.

## Governance baseline — 2026-10-30

Current owner target is a public ML asking-price service; the research implementation described above is its foundation, not an accepted product. See [owner source](docs/owner-requirements.ru.md), [goals](PROJECT_GOALS.md), [state](PROJECT_STATE.md), [acceptance](docs/acceptance.md) and [migration baseline](docs/migration-baseline.md). Governance baseline ACCEPTED / MGOV COMPLETE after [independent PASS](docs/governance-reviews/migration-boundary-rereview.md), 2026-10-30. Product stages have not started; all 47 product acceptance statuses remain unconfirmed.
