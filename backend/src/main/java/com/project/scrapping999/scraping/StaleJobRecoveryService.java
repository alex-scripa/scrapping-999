package com.project.scrapping999.scraping;

import java.sql.Timestamp;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** Fails abandoned jobs and returns their claimed detail rows to the durable queue. */
@Service
public class StaleJobRecoveryService {
    private static final Logger log = LoggerFactory.getLogger(StaleJobRecoveryService.class);
    private final JdbcTemplate jdbc;

    public StaleJobRecoveryService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public int recover(Duration heartbeatTimeout) {
        if (heartbeatTimeout == null || heartbeatTimeout.isZero() || heartbeatTimeout.isNegative()) {
            throw new IllegalArgumentException("Stale-job heartbeat timeout must be positive");
        }

        Instant now = Instant.now();
        Instant cutoff = now.minus(heartbeatTimeout);
        List<StaleJob> staleJobs = jdbc.query("""
                SELECT id, run_type
                  FROM scraping_job
                 WHERE status IN ('QUEUED', 'RUNNING', 'CANCELLING')
                   AND COALESCE(last_heartbeat_at, started_at, created_at) < ?
                 ORDER BY COALESCE(last_heartbeat_at, started_at, created_at)
                 FOR UPDATE SKIP LOCKED
                """, (rs, rowNum) -> new StaleJob(
                rs.getObject("id", UUID.class), rs.getString("run_type")), Timestamp.from(cutoff));

        int recovered = 0;
        for (StaleJob staleJob : staleJobs) {
            String message = "Worker heartbeat expired after " + heartbeatTimeout
                    + "; job marked FAILED and unfinished detail rows returned to PENDING";
            int failed = jdbc.update("""
                    UPDATE scraping_job
                       SET status='FAILED', finished_at=?, last_heartbeat_at=?, error_message=?
                     WHERE id=?
                       AND status IN ('QUEUED', 'RUNNING', 'CANCELLING')
                       AND COALESCE(last_heartbeat_at, started_at, created_at) < ?
                    """, Timestamp.from(now), Timestamp.from(now), message,
                    staleJob.id(), Timestamp.from(cutoff));
            if (failed == 0) continue;

            int requeued = 0;
            if ("DETAIL".equals(staleJob.runType())) {
                requeued = jdbc.update("""
                        UPDATE listing_discovery_queue
                           SET status='PENDING', processing_job_id=NULL, locked_at=NULL,
                               worker_id=NULL,
                               last_error=COALESCE(last_error, 'Recovered after detail worker heartbeat expired')
                         WHERE status='PROCESSING' AND processing_job_id=?
                        """, staleJob.id());
            }
            jdbc.update("""
                    INSERT INTO scraping_job_event (job_id, event_type, phase, counters, message)
                    VALUES (?, 'STALE_JOB_RECOVERED', 'CONTROL',
                            jsonb_build_object('requeuedQueueItems', ?, 'heartbeatTimeoutSeconds', ?), ?)
                    """, staleJob.id(), requeued, heartbeatTimeout.toSeconds(), message);
            log.warn("Recovered stale {} job {} and returned {} queue item(s) to PENDING",
                    staleJob.runType(), staleJob.id(), requeued);
            recovered++;
        }
        return recovered;
    }

    private record StaleJob(UUID id, String runType) { }
}
