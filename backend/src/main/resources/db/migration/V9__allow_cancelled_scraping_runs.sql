ALTER TABLE scraping_run
    DROP CONSTRAINT scraping_run_status_check;

ALTER TABLE scraping_run
    ADD CONSTRAINT scraping_run_status_check
        CHECK (status IN ('RUNNING', 'SUCCESS', 'PARTIAL_SUCCESS', 'FAILED', 'CANCELLED'));
