# Project Overview

## Research objective

This project creates a reproducible research dataset for Moldova's public real-estate market. The immediate objective is to understand listing prices, property characteristics, geography, offer types, price dynamics, and data quality. The resulting data is intended for EDA, feature engineering, and machine-learning experiments such as price estimation and market segmentation.

The platform deliberately separates operational collection from analytical use. A listing can disappear from the marketplace without being deleted from research history, and a parser can evolve without changing the meaning of previously published feature versions.

## Scope

The first configured catalog segments cover apartments and houses across Moldova. Discovery uses the public apartment and house catalogs and stores direct listing URLs. Offer type is authoritative only after detail-page parsing. Current supported supply types are:

- `SALE`;
- `RENT_DAILY`;
- `RENT_MONTHLY`;
- `UNKNOWN` when the source page cannot be classified safely.

Wanted offers and other unsupported types are retained in the queue as terminal skips rather than silently entering the ML dataset.

## End-to-end flow

```text
catalog discovery
    -> idempotent URL queue
    -> detail HTTP request
    -> structured parser
    -> normalization + validation
    -> current listing and offer projection
    -> price history, snapshots and lifecycle
    -> derived features, EDA and ML read models
```

### Discovery

Discovery reads catalog pages through the approved public GraphQL request, using the configured oldest-first sort. After an initial/full sweep it probes the catalog count and scans from the recent tail with a two-page overlap; a full reconciliation runs every 24 hours by default. Checkpoints advance only after the scan reaches its intended end. It records the source ID, canonical URL, preview title/price/currency, property category, catalog segment, scan mode, and run counters. Re-discovery updates the existing queue record rather than creating a duplicate.

The natural identity is `(source, source_listing_id)`. Discovery is safe to repeat and uses stable oldest-first catalog sorting. Detail pages are not downloaded during discovery.

### Detail ingestion

The detail worker fetches one public listing page at a time, parses structured metadata and visible attributes, classifies the offer type, and persists a normalized projection. The worker writes safe raw attributes and sanitized snapshots alongside typed columns, so field mappings remain auditable.

Price values are retained in the source currency and converted to MDL with a dated National Bank of Moldova rate. `property_price_history` stores intervals/observations for a specific 999.md listing ID, including sale and rental price bases.

### Data intelligence

The research layer is derived and rebuildable. It includes:

- versioned feature rows for price-per-square-metre, log price, area/room ratios, floor indicators, age and completeness;
- duplicate/physical-object candidates based on conservative characteristic matching;
- grid-based geographic enrichment without external map or POI requests;
- immutable content snapshots keyed by listing and fingerprint;
- lifecycle events for updates, price changes, activation and deactivation;
- dataset profiles and drift signals;
- field validation and safe backfill from raw values.

## Data model at a glance

| Table | Purpose |
| --- | --- |
| `scraping_job` | Observable asynchronous discovery/detail jobs and heartbeats |
| `scraping_job_event` | Progress and operational event stream |
| `scraping_run` | Run-level counters and completion information |
| `listing_discovery_queue` | Source listing identity, URL, preview data and queue state |
| `property_listing` | Current normalized listing and safe raw payloads |
| `property_sale_listing` | Sale-specific price projection |
| `property_rental_listing` | Daily/monthly rental projection |
| `property_price_history` | Price history by listing ID and price basis |
| `property_listing_snapshot` | Content versions and observed timestamps |
| `property_listing_lifecycle_event` | State transitions and price-change events |
| `property_listing_attribute` / `property_listing_amenity` | Typed/raw source characteristics |
| `property_listing_feature` | Versioned ML features |
| `property_object` / `property_object_listing_link` | Conservative physical-object/deduplication candidates |
| `property_geo_enrichment` | Reproducible grid and density features |
| `dataset_profile` | Dataset definition, coverage, quantiles and drift |

## Operational guarantees

- global request limiter shared by discovery, detail, BNM and retries;
- configurable 200 requests/minute, 300 ms minimum interval and one concurrent request by default;
- only transient timeout, 429 and selected 5xx responses are retried;
- 403/CAPTCHA/anti-bot responses stop the affected run;
- queue upserts do not reset terminal states;
- raw data is preserved without storing unrelated tracking, account, advertising or personal data;
- analytical cleaning never deletes operational rows.

## ML usage

The ML module should consume stable SQL views or API contracts, not scrape the source independently. A typical experiment can:

1. select one offer type and observation window;
2. apply the documented EDA cleaning profile;
3. join `property_listing_feature` with the current listing or historical snapshot;
4. split by time or physical-object candidate to reduce leakage;
5. train and evaluate a baseline model;
6. record feature version, dataset profile, metrics and limitations.

Price-history intervals and lifecycle events make it possible to study temporal changes rather than treating every scrape as an independent property.

## Documentation map

- [Operations](OPERATIONS.md) — launch, monitor, stop and recover jobs.
- [Architecture](architecture.md) — phase boundaries and queue state transitions.
- [Data intelligence](data-intelligence.md) — EDA, features, snapshots, duplicates and drift.
- [UI](ui.md) — user flows and API contracts.
- [Scraping jobs API](scraping-jobs-api.md) — job endpoints and monitoring semantics.
- [Property field validation](property-field-validation.md) — raw-to-typed validation/backfill.
- [Catalog investigation](999-md-catalog-investigation.md) — source behavior and approved access boundaries.

Some historical phase notes remain in Russian because they capture the original implementation decisions. This overview is the canonical English entry point for the repository.
