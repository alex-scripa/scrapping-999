ALTER TABLE listing_discovery_queue
    ADD COLUMN processing_job_id UUID;

ALTER TABLE listing_discovery_queue
    ADD CONSTRAINT fk_listing_discovery_queue_processing_job
        FOREIGN KEY (processing_job_id) REFERENCES scraping_job(id) ON DELETE SET NULL;

CREATE INDEX idx_listing_discovery_queue_processing_job
    ON listing_discovery_queue (processing_job_id)
    WHERE status = 'PROCESSING';

-- Recover ownership for queue rows left PROCESSING by the previous application
-- version, which did not persist the owning detail-job ID.
UPDATE listing_discovery_queue q
   SET processing_job_id = (
       SELECT j.id
         FROM scraping_job j
        WHERE j.run_type = 'DETAIL'
          AND j.status IN ('QUEUED', 'RUNNING', 'CANCELLING')
        ORDER BY COALESCE(j.last_heartbeat_at, j.started_at, j.created_at) DESC
        LIMIT 1
   )
 WHERE q.status = 'PROCESSING'
   AND EXISTS (
       SELECT 1
         FROM scraping_job j
        WHERE j.run_type = 'DETAIL'
          AND j.status IN ('QUEUED', 'RUNNING', 'CANCELLING')
   );

-- An orphaned PROCESSING row cannot be resumed by the new worker; make it
-- eligible again instead of leaving it invisible to the detail queue.
UPDATE listing_discovery_queue q
   SET status = 'PENDING',
       locked_at = NULL,
       worker_id = NULL,
       last_error = COALESCE(q.last_error, 'Recovered orphaned PROCESSING row during schema migration')
 WHERE q.status = 'PROCESSING'
   AND q.processing_job_id IS NULL;
