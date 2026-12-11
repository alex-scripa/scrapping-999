CREATE TABLE scraping_schedule_request (
    task_type VARCHAR(30) PRIMARY KEY,
    pending_since TIMESTAMPTZ,
    pending_tick_count BIGINT NOT NULL DEFAULT 0,
    last_requested_at TIMESTAMPTZ,
    last_dispatched_at TIMESTAMPTZ,
    last_dispatched_job_id UUID REFERENCES scraping_job(id),
    CONSTRAINT ck_scraping_schedule_request_type CHECK (task_type IN ('DISCOVERY', 'DETAIL_REFRESH')),
    CONSTRAINT ck_scraping_schedule_request_tick_count CHECK (pending_tick_count >= 0)
);

INSERT INTO scraping_schedule_request (task_type)
VALUES ('DISCOVERY'), ('DETAIL_REFRESH');
