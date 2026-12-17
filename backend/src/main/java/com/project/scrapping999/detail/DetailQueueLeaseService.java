package com.project.scrapping999.detail;

import com.project.scrapping999.domain.DiscoveryQueueStatus;
import com.project.scrapping999.scraping.RunCancelledException;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** Serializes durable writes with recovery: always lock job before queue, never across HTTP. */
@Service
public class DetailQueueLeaseService {
    private final JdbcTemplate jdbc;

    public DetailQueueLeaseService(JdbcTemplate jdbc) { this.jdbc = jdbc; }

    @Transactional
    public boolean claim(long id, UUID job, String lease) {
        requireRunning(job);
        return jdbc.update("""
                UPDATE listing_discovery_queue
                   SET status='PROCESSING', processing_job_id=?, worker_id=?, locked_at=now(), last_error=NULL
                 WHERE id=? AND (status='PENDING' OR (status='RETRY' AND attempt_count=0))
                """, job, lease, id) == 1;
    }

    @Transactional
    public void complete(long id, UUID job, String lease, DiscoveryQueueStatus status, String error, Runnable write) {
        requireRunning(job);
        var owned = jdbc.queryForList("""
                SELECT id FROM listing_discovery_queue
                 WHERE id=? AND status='PROCESSING' AND processing_job_id IS NOT DISTINCT FROM ?
                   AND worker_id=? FOR UPDATE
                """, Long.class, id, job, lease);
        if (owned.isEmpty()) throw new RunCancelledException();
        write.run();
        int changed = jdbc.update("""
                UPDATE listing_discovery_queue
                   SET status=?, last_error=?, processing_job_id=NULL, locked_at=NULL, worker_id=NULL,
                       attempt_count=attempt_count+?, next_retry_at=NULL
                 WHERE id=?
                """, status.name(), error, status == DiscoveryQueueStatus.RETRY ? 1 : 0, id);
        if (changed != 1) throw new IllegalStateException("Owned detail row disappeared during completion");
    }

    @Transactional
    public void release(long id, UUID job, String lease) {
        jdbc.update("""
                UPDATE listing_discovery_queue
                   SET status='PENDING', processing_job_id=NULL, worker_id=NULL, locked_at=NULL
                 WHERE id=? AND status='PROCESSING' AND processing_job_id IS NOT DISTINCT FROM ? AND worker_id=?
                """, id, job, lease);
    }

    private void requireRunning(UUID job) {
        if (job == null) return;
        var rows = jdbc.queryForList("SELECT status FROM scraping_job WHERE id=? AND run_type='DETAIL' FOR UPDATE", String.class, job);
        if (rows.size() != 1 || !"RUNNING".equals(rows.getFirst())) throw new RunCancelledException();
    }
}
