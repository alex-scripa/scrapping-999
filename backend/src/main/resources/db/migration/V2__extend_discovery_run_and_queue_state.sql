ALTER TABLE scraping_run
    ADD COLUMN catalog_segment VARCHAR(100) NOT NULL DEFAULT 'UNSPECIFIED',
    ADD COLUMN pass_number INTEGER NOT NULL DEFAULT 1 CHECK (pass_number > 0),
    ADD COLUMN pages_processed INTEGER NOT NULL DEFAULT 0 CHECK (pages_processed >= 0),
    ADD COLUMN listing_cards_observed BIGINT NOT NULL DEFAULT 0 CHECK (listing_cards_observed >= 0),
    ADD COLUMN unique_ids_observed BIGINT NOT NULL DEFAULT 0 CHECK (unique_ids_observed >= 0),
    ADD COLUMN rediscovered_count BIGINT NOT NULL DEFAULT 0 CHECK (rediscovered_count >= 0),
    ADD COLUMN parsing_failure_count BIGINT NOT NULL DEFAULT 0 CHECK (parsing_failure_count >= 0),
    ADD COLUMN http_failure_count BIGINT NOT NULL DEFAULT 0 CHECK (http_failure_count >= 0),
    ADD COLUMN final_page_reached BOOLEAN NOT NULL DEFAULT FALSE;

ALTER TABLE scraping_run
    ALTER COLUMN catalog_segment DROP DEFAULT;

ALTER TABLE listing_discovery_queue
    RENAME COLUMN offer_type TO preview_offer_type;

ALTER TABLE listing_discovery_queue
    DROP CONSTRAINT ck_listing_discovery_queue_offer_type,
    DROP CONSTRAINT listing_discovery_queue_status_check;

ALTER TABLE listing_discovery_queue
    ADD CONSTRAINT ck_listing_discovery_queue_preview_offer_type
        CHECK (preview_offer_type IS NULL OR preview_offer_type IN ('SALE', 'RENT', 'OTHER', 'UNKNOWN')),
    ADD CONSTRAINT ck_listing_discovery_queue_status
        CHECK (status IN (
            'PENDING', 'PROCESSING', 'COMPLETED', 'RETRY', 'FAILED', 'NOT_FOUND',
            'SKIPPED_UNSUPPORTED_OFFER_TYPE'
        ));
