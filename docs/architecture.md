# Ingestion Architecture

## System boundary

The platform is a three-service local stack: a Java/Spring backend, a Vue frontend, and PostgreSQL. The backend owns collection, schema migrations, parsing, normalization, jobs, and APIs. The frontend is an operations and research client. The `ml/` directory is a read-only consumer boundary for future notebooks and model training.

```text
public 999.md catalogs
        |
        | public GraphQL discovery request
        v
listing_discovery_queue <---- repeated discovery / idempotent upsert
        |
        | public detail-page HTTP request
        v
parser -> offer classification -> normalization -> validation
        |
        +--> property_listing
        +--> property_sale_listing / property_rental_listing
        +--> property_price_history
        +--> snapshots and lifecycle events
        v
derived features, EDA and ML read models
```

## Identity and idempotency

The natural source identity is `(source, source_listing_id)`. A canonical URL is stored and validated as a secondary identifier. Discovery uses PostgreSQL upsert semantics: existing records receive refreshed preview fields and `last_discovered_at`; a second copy is not created.

Discovery state rules:

- `PENDING` remains `PENDING`;
- `RETRY` may be requeued for a new discovery/detail cycle;
- `PROCESSING` is not overwritten by discovery;
- `COMPLETED`, `FAILED`, `NOT_FOUND`, and `SKIPPED_UNSUPPORTED_OFFER_TYPE` are terminal until an explicit administrative policy changes them.

Detail processing uses a stable ID order and a 400-record fetch window. The `/detail-runs/all` endpoint repeats those windows sequentially while eligible records remain; it does not create parallel workers.

## Jobs and observability

`scraping_job` is the UI-facing asynchronous job record. `scraping_job_event` stores progress events. `scraping_run` stores run-level counters such as pages, cards, unique IDs, rediscoveries, parse failures, HTTP failures, and completion state. A partial or cancelled run remains visible for audit.

Only one active discovery job and one active detail job are allowed. Both phases use a shared HTTP limiter and update heartbeat timestamps. Jobs can be inspected and cancelled through REST or Swagger.

## HTTP and source-access boundary

The implementation uses the approved public `POST /graphql` catalog request and normal public detail pages. It does not use internal `/api/` endpoints, browser cookies, browser automation, JavaScript execution, proxy evasion, or CAPTCHA bypass.

The global defaults are 100 request starts per minute, a 600 ms minimum interval, one concurrent request, and up to three transient retries with exponential delays. `Retry-After` is honored. 403/CAPTCHA/anti-bot responses stop the affected run.

## Storage ownership

Flyway migrations under `backend/src/main/resources/db/migration` are the source of truth for PostgreSQL. JPA entities model the operational tables, while the service layer performs transactional writes for the current listing, offer-specific projection, price history, raw attributes, snapshots, and lifecycle events.

## Evolution rules

- Add a new parser/normalization version when the meaning of a field changes.
- Add a new feature version when a derived ML formula changes.
- Keep source payloads sanitized and limited to public non-personal listing data.
- Never merge or delete source listings automatically during duplicate detection; store candidates and scores for review.
- Keep analytical cleaning in EDA queries, not destructive database deletes.
