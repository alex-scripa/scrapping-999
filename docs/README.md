# Documentation

This directory contains the design, operations, data-contract, and research notes for the Moldova Real Estate Research Platform.

## Start here

- [Project overview](PROJECT_OVERVIEW.md) — purpose, scope, architecture, data model, ML boundary, and implementation status.
- [Operations guide](OPERATIONS.md) — Docker startup, discovery/detail jobs, monitoring, rate limits, recovery, and test commands.
- [API reference](API.md) — collection, listings, EDA, quality, and research-layer endpoints.

## Technical references

- [Architecture](architecture.md) — ingestion boundaries, queue identity, state transitions, and phase design.
- [Data intelligence](data-intelligence.md) — EDA, snapshots, derived features, geographic enrichment, duplicate candidates, and drift.
- [ML roadmap and dataset requirements](ML_ROADMAP.ru.md) — Russian plan for target definition, model benchmark, leakage-safe validation, metrics, retraining, A/B, and infrastructure.
- [Collection quality and dataset contract](DATA_QUALITY.ru.md) — Russian definitions of Discovery/Detail metrics, 404 confirmation policy, immutable asking-price dataset examples, and future model validation.
- [Geographic ML features](GEO_ML_FEATURES.ru.md) — Russian feature definitions, temporal constraints, OSM sourcing, and rebuild procedure.
- [UI](ui.md) — dashboard workflows and API contracts.
- [Scraping jobs API](scraping-jobs-api.md) — observable asynchronous job endpoints.
- [Property field validation](property-field-validation.md) — raw-to-typed validation and backfill.
- [Catalog investigation](999-md-catalog-investigation.md) — source behavior and approved public access boundaries.

The two English documents above are the canonical onboarding and operations references. The remaining phase notes preserve historical decisions and may contain Russian explanations from the original project discussions.

## Governance baseline — 2026-10-30

[Baseline / snapshot](migration-baseline.md) · [Goals](../PROJECT_GOALS.md) · [Requirements](../requirements.md) · [Current vs target](../specification.md) · [Proposed milestones](../implementation-plan.md) · [Acceptance](acceptance.md) · [Testing](testing.md) · [State](../PROJECT_STATE.md) · [Collaboration](codex-collaboration.md). Governance baseline ACCEPTED / MGOV COMPLETE after [independent PASS](governance-reviews/migration-boundary-rereview.md), 2026-10-30; all 47 product statuses remain unconfirmed and product stages have not started. Owner U/F takes precedence over historical research-only target text.
