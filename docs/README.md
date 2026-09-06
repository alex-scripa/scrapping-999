# Documentation

This directory contains the design, operations, data-contract, and research notes for the Moldova Real Estate Research Platform.

## Start here

- [Project overview](PROJECT_OVERVIEW.md) — purpose, scope, architecture, data model, ML boundary, and implementation status.
- [Operations guide](OPERATIONS.md) — Docker startup, discovery/detail jobs, monitoring, rate limits, recovery, and test commands.
- [API reference](API.md) — collection, listings, EDA, quality, and research-layer endpoints.

## Technical references

- [Architecture](architecture.md) — ingestion boundaries, queue identity, state transitions, and phase design.
- [Data intelligence](data-intelligence.md) — EDA, snapshots, derived features, geographic enrichment, duplicate candidates, and drift.
- [UI](ui.md) — dashboard workflows and API contracts.
- [Scraping jobs API](scraping-jobs-api.md) — observable asynchronous job endpoints.
- [Property field validation](property-field-validation.md) — raw-to-typed validation and backfill.
- [Catalog investigation](999-md-catalog-investigation.md) — source behavior and approved public access boundaries.

The two English documents above are the canonical onboarding and operations references. The remaining phase notes preserve historical decisions and may contain Russian explanations from the original project discussions.
