ALTER TABLE scraping_run
    ADD COLUMN discovery_mode VARCHAR(20)
        CHECK (discovery_mode IS NULL OR discovery_mode IN ('FULL', 'INCREMENTAL'));

CREATE TABLE discovery_segment_checkpoint (
    segment_id VARCHAR(100) PRIMARY KEY,
    last_successful_total_count BIGINT NOT NULL CHECK (last_successful_total_count >= 0),
    last_successful_at TIMESTAMPTZ NOT NULL,
    last_full_sweep_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
