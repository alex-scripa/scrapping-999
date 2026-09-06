# Database

PostgreSQL is the durable store for the collection queue, normalized listings, sale/rental projections, price history, snapshots, lifecycle events, derived features, data-quality reports, and dataset profiles.

The Java backend owns the schema. Versioned Flyway migrations are located at:

```text
backend/src/main/resources/db/migration
```

Migrations are applied automatically when the backend starts. The `ml/` module must treat the database as a read-only data source and must not modify the operational schema directly.

For local Docker usage, the default database is `scrapping999`; credentials and port are configurable through Compose environment variables.
