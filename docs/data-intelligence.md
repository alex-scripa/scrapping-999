# Data Intelligence Layer

The data-intelligence layer extends `property_listing` with rebuildable research tables. It does not replace source records or destructively clean the operational database. Rebuild it with `POST /api/v1/data-intelligence/rebuild` after a completed detail run.

## 1. Feature associations and EDA

`GET /api/v1/eda/associations` applies the same filters and cleaning profile as the main EDA page. It calculates Pearson and Spearman correlations for numeric variables, Cramér's V for categorical pairs, and normalized mutual information for ranking relationships with price per square metre. Values are suppressed when fewer than 30 paired observations are available. These are exploratory signals, not causal conclusions.

The default analytical cleaning profile requires a positive price, area between 5 and 5,000 m², and (when known) 1–50 rooms. Cleaning changes only the analytical slice; it never deletes rows from `property_listing`.

## 2. Listing snapshots

`property_listing_snapshot` stores a content version with typed fields, `raw_attributes`, `raw_amenities`, `raw_location`, and the sanitized raw listing snapshot. `(listing_id, content_fingerprint)` is unique. Re-observing unchanged content updates `last_observed_at` instead of creating a duplicate version. Historical rows can be backfilled with a `BACKFILLED` marker.

## 3. Physical-object and duplicate candidates

`property_object` and `property_object_listing_link` represent conservative hypotheses that multiple source listings describe one physical property. The `dedupe-characteristics-v1` algorithm compares nearby coordinate cells or normalized addresses and combines address, area, rooms, floor, and title/description similarity. Scores, reasons, confidence, and algorithm version are stored. Candidates are not confirmed merges: source listings remain independent and are never deleted automatically.

## 4. Derived ML features

`property_listing_feature` is versioned (`feature-v1` at the current baseline) and contains price per m², log price, observation age, floor ratios, first/last-floor flags, normalized area and room measures, building age, amenity/attribute counts, price-change indicators, completeness, quality score, and diagnostic flags. A formula change must create a new feature version.

## 5. Lifecycle and price history

`property_listing_lifecycle_event` stores `FIRST_SEEN`, `UPDATED`, `PRICE_INCREASED`, `PRICE_DECREASED`, `DEACTIVATED`, and `REACTIVATED`. `property_price_history` stores dated intervals/observations by source listing ID and price basis, including sale, daily rent, and monthly rent. Lifecycle events and price history are complementary and should not be collapsed into a single table.

## 6. Geographic enrichment

`property_geo_enrichment` uses only listings with coordinates and a reproducible grid. Current features include Haversine distance to the Chisinau centre point (`47.0105, 28.8638`), a 0.01° grid cell, listing count and local median price per m², approximate 3×3-neighbour density, and a dense-cell identifier when at least five listings are present. No external POI, routing, or map service is queried.

## 7. Dataset profiles and drift

`dataset_profile` records the active offer type, cleaning rules, observation window, parser/normalization versions, coverage, distributions, quantiles, and summary metrics. The first profile is a `BASELINE`; later profiles can be `STABLE`, `WARNING`, or `DRIFT` based on changes in sample size, median price, and completeness. Segment-level PSI/KS and model-error monitoring are future extensions.

## API surface

- `GET /api/v1/data-intelligence/overview` — coverage of derived layers and the latest profile.
- `POST /api/v1/data-intelligence/rebuild` — idempotent rebuild of the seven blocks.
- `GET /api/v1/data-intelligence/duplicate-groups` — duplicate candidates.
- `GET|POST /api/v1/data-intelligence/dataset-profiles` — profile history and creation.
- `GET /api/v1/listings/{id}/snapshots` — listing versions.
- `GET /api/v1/listings/{id}/lifecycle` — lifecycle events.
- `GET /api/v1/listings/{id}/physical-object` — physical-object candidate and linked listings.
- `GET /api/v1/eda/associations` — association matrices.

All operations are documented in Swagger. Run a rebuild only after detail ingestion has settled; the operation is synchronous and intended for an administrative/research workflow.
