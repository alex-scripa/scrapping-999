# Current System Documentation

## Purpose

This repository contains a local research platform for collecting and analysing public real-estate listing data from 999.md. Its purpose is to create a reproducible market dataset for exploratory data analysis (EDA), feature engineering, and machine-learning experiments such as price estimation and market segmentation.

The platform is not a CRM, lead-generation, messaging, or sales-automation product. It does not contact listing authors, access account sessions, collect contact details, or automate conversations.

## System at a glance

```text
999.md public catalog data
        |
        v
GraphQL discovery
        |
        v
Idempotent listing queue
        |
        v
Public detail-page retrieval and parsing
        |
        v
Normalization, validation, and price conversion
        |
        v
PostgreSQL listing, history, snapshot, and lifecycle data
        |
        +--> Derived ML features and data-quality reports
        +--> EDA and duplicate-candidate analysis
        +--> REST API and Vue research UI
```

## Components

| Component | Responsibility | Technology |
| --- | --- | --- |
| `backend/` | Discovery, HTTP collection, parsing, normalization, persistence, job orchestration, REST API | Java 25, Spring Boot 4, Spring Data JPA, Flyway |
| `frontend/` | Operational dashboard, collection controls, listing search, detail pages, quality and EDA views | Vue 3, TypeScript, Vite, Chart.js |
| PostgreSQL | Operational queue, normalized listings, histories, snapshots, derived research tables | PostgreSQL 17 |
| `database/` | Database ownership and migration notes | Markdown |
| `ml/` | Reserved read-only consumer boundary for notebooks, training, and evaluation | Python-facing contracts |

The local stack is started with Docker Compose. By default, the frontend is available on port `5173` and the backend, Swagger UI, and health endpoint are available on port `18080`.

## Collection workflow

### 1. Catalog discovery

Discovery reads configured public 999.md catalog segments through GraphQL. The current configuration covers apartments and houses across Moldova and reads catalog records in oldest-first order.

For every discovered card, the system stores a stable source identity and canonical URL in `listing_discovery_queue`. The natural identity is `(source, source_listing_id)`, so a repeated discovery updates the existing queue entry instead of inserting a duplicate.

Discovery is intentionally separate from detail processing: it does not download individual listing pages.

### 2. Detail processing

The detail worker selects eligible queue records, retrieves one public detail page at a time, and parses visible structured data. The parser classifies the offer type and supports:

- `SALE`
- `RENT_DAILY`
- `RENT_MONTHLY`

Unsupported wanted-to-buy, wanted-to-rent, exchange, and similar offer types are retained as terminal policy skips. An unclassified offer is retained for follow-up rather than silently becoming a valid record.

### 3. Normalization and validation

Parsed values are normalized into typed listing fields while safe source attributes and amenities are preserved for traceability. The platform validates the normalized output, retains warnings, and supports later safe backfills when a parser improvement makes a recoverable field available.

Source prices remain available in their original currency. Values are also converted to Moldovan lei using dated National Bank of Moldova exchange rates, with the rate source and date stored alongside the derived value.

### 4. Persistence and history

The platform persists the current normalized listing and preserves historical observations. Key data structures include:

| Data | Purpose |
| --- | --- |
| `listing_discovery_queue` | Source identity, preview information, canonical URL, and processing state |
| `property_listing` | Current normalized public listing |
| `property_sale_listing` / `property_rental_listing` | Offer-specific projections |
| `property_price_history` | Price observations and intervals by source listing ID and price basis |
| `property_listing_snapshot` | Versioned content observations, keyed by a content fingerprint |
| `property_listing_lifecycle_event` | First seen, updates, price changes, activation, and deactivation events |
| attributes and amenities tables | Typed and safe raw source characteristics |

Source records are not deleted or automatically merged by analytical processing.

## Operational controls and resilience

Collection jobs are asynchronous, observable, and cancellable through the REST API and frontend.

- Only one active discovery job and one active detail job are allowed.
- Detail work is sequential and uses bounded batches of up to 400 queue records.
- Default transport limits are 100 request starts per minute, a 600 ms minimum interval, and one concurrent request.
- Only transient failures are retried, with bounded exponential delays.
- `429` responses honor `Retry-After` when supplied.
- `403`, CAPTCHA, and anti-bot responses stop the affected run for investigation; the project does not attempt to bypass them.

Job records retain status, heartbeats, counters, events, errors, and cancellation state. This makes interrupted or partial runs inspectable after the fact.

## Research and data-intelligence layer

The derived layer is rebuildable and does not destructively modify operational source records. It provides:

- versioned ML features such as price per square metre, log price, floor indicators, completeness, and quality flags;
- EDA distributions, price/area relationships, geographic summaries, outlier candidates, and association matrices;
- raw-to-typed field validation and controlled backfills;
- listing snapshots, lifecycle events, and price history for time-aware analysis;
- conservative duplicate and physical-object candidates, without automatic source-record merges;
- reproducible grid-based geographic enrichment without external map or POI calls;
- dataset profiles, coverage metrics, quantiles, and data-drift indicators.

Analytical cleaning applies only to a query or dataset profile. It does not delete source listings from the operational database.

## User interface and API

The Vue UI provides:

- market and collection overview;
- collection job controls, status, queue counts, events, and cancellation;
- searchable listing catalog with filters and pagination;
- listing details, raw attributes, snapshots, lifecycle, and price history;
- data-quality controls and safe backfill actions;
- EDA charts, distributions, and association views.

The backend publishes Swagger UI at `/swagger-ui.html` and OpenAPI JSON at `/v3/api-docs`.

Main API groups:

- `/api/v1/discovery-runs` and `/api/v1/detail-runs` for collection;
- `/api/v1/scraping-jobs` for monitoring and cancellation;
- `/api/v1/listings` for listings, attributes, snapshots, lifecycle, and history;
- `/api/v1/eda` for analytical views and associations;
- `/api/v1/data-intelligence` for derived data, duplicates, geo enrichment, and dataset profiles;
- `/api/v1/data-quality` and `/api/v1/property-listings/field-validation` for validation and recoverable backfills.

## Scope and source-access boundaries

The system is designed for public, non-personal listing data needed for real-estate research. It intentionally excludes:

- extraction or storage of listing authors' phone numbers and other personal contact data;
- browser-session automation, cookies, Playwright, Selenium, or JavaScript execution against 999.md;
- messaging through 999.md chats or any automated outreach;
- account pools, proxy rotation, human-behaviour emulation, or CAPTCHA solving;
- attempts to bypass source restrictions, access controls, or anti-bot measures.

The 999.md rules prohibit mass promotional messages and unsolicited outreach in its chat, as well as the transfer of other users' personal data without consent. Any CRM, outreach, or contact-processing product would therefore be a separate scope and would require explicit written platform authorization and an appropriate legal basis for personal-data processing.

## Not currently implemented

The following capabilities are not part of this repository:

- commercial-property discovery and normalization;
- a lead or CRM data model;
- Google Sheets, Telegram, or messaging-platform integrations;
- OpenAI-driven dialogue handling or a knowledge-base/FAQ agent;
- user-profile analysis or agent/owner classification based on private account data;
- automatic contact collection, qualification, or handoff to sales staff.

## Recommended use

Use the project to monitor public market supply, study price dynamics, build reliable research datasets, and run EDA or ML experiments. Keep collection rates conservative, monitor changes to the source schema and terms, and keep externally exposed deployments protected with authentication and network controls.

## Related documentation

- [Project overview](PROJECT_OVERVIEW.md)
- [Architecture](architecture.md)
- [Operations guide](OPERATIONS.md)
- [API reference](API.md)
- [Data-intelligence layer](data-intelligence.md)
- [ML roadmap and dataset requirements (Russian)](ML_ROADMAP.ru.md)
- [Geographic ML features (Russian)](GEO_ML_FEATURES.ru.md)
- [999.md catalog investigation](999-md-catalog-investigation.md)
