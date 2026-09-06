ALTER TABLE scraping_run
    ADD COLUMN batch_size INTEGER,
    ADD COLUMN duplicate_id_count BIGINT NOT NULL DEFAULT 0 CHECK (duplicate_id_count >= 0),
    ADD COLUMN graphql_error_count BIGINT NOT NULL DEFAULT 0 CHECK (graphql_error_count >= 0);
