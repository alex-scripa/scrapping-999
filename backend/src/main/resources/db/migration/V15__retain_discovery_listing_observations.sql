CREATE TABLE discovery_listing_observation (
    scraping_run_id UUID NOT NULL REFERENCES scraping_run(id) ON DELETE CASCADE,
    source_listing_id VARCHAR(100) NOT NULL,
    first_page_number INTEGER NOT NULL CHECK (first_page_number > 0),
    last_page_number INTEGER NOT NULL CHECK (last_page_number > 0),
    first_position_in_page INTEGER NOT NULL CHECK (first_position_in_page > 0),
    last_position_in_page INTEGER NOT NULL CHECK (last_position_in_page > 0),
    occurrence_count INTEGER NOT NULL DEFAULT 1 CHECK (occurrence_count > 0),
    preview_title TEXT,
    first_observed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_observed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (scraping_run_id, source_listing_id)
);

CREATE INDEX idx_discovery_observation_run_page
    ON discovery_listing_observation (scraping_run_id, first_page_number, first_position_in_page);
CREATE INDEX idx_discovery_observation_retention
    ON discovery_listing_observation (last_observed_at);
