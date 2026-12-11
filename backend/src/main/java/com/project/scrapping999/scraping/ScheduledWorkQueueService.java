package com.project.scrapping999.scraping;

import java.sql.Timestamp;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

/** Durable, coalescing queue for periodic discovery and refresh ticks. */
@Service
public class ScheduledWorkQueueService {
    private final JdbcTemplate jdbc;

    public ScheduledWorkQueueService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public void request(String taskType) {
        validateType(taskType);
        jdbc.update("""
                INSERT INTO scraping_schedule_request (
                    task_type, pending_since, pending_tick_count, last_requested_at
                ) VALUES (?, now(), 1, now())
                ON CONFLICT (task_type) DO UPDATE SET
                    pending_since = COALESCE(scraping_schedule_request.pending_since, EXCLUDED.pending_since),
                    pending_tick_count = CASE
                        WHEN scraping_schedule_request.pending_since IS NULL THEN 1
                        ELSE scraping_schedule_request.pending_tick_count + 1
                    END,
                    last_requested_at = EXCLUDED.last_requested_at
                """, taskType);
    }

    public Optional<PendingWork> nextPending() {
        List<PendingWork> rows = jdbc.query("""
                SELECT task_type, pending_since, pending_tick_count
                  FROM scraping_schedule_request
                 WHERE pending_since IS NOT NULL
                 ORDER BY pending_since,
                          CASE task_type WHEN 'DISCOVERY' THEN 0 ELSE 1 END
                 LIMIT 1
                """, (rs, rowNum) -> new PendingWork(
                rs.getString("task_type"), rs.getTimestamp("pending_since").toInstant(),
                rs.getLong("pending_tick_count")));
        return rows.stream().findFirst();
    }

    /** A due signal is acknowledged only after the corresponding job was created. */
    public boolean markDispatched(PendingWork work, UUID jobId) {
        return jdbc.update("""
                UPDATE scraping_schedule_request
                   SET pending_since = CASE WHEN pending_tick_count = ? THEN NULL ELSE pending_since END,
                       pending_tick_count = CASE WHEN pending_tick_count = ? THEN 0 ELSE pending_tick_count END,
                       last_dispatched_at = now(),
                       last_dispatched_job_id = ?
                 WHERE task_type = ? AND pending_since = ?
                """, work.pendingTickCount(), work.pendingTickCount(), jobId, work.taskType(),
                Timestamp.from(work.pendingSince())) == 1;
    }

    public List<Map<String, Object>> snapshot() {
        return jdbc.queryForList("""
                SELECT task_type, pending_since, pending_tick_count, last_requested_at,
                       last_dispatched_at, last_dispatched_job_id
                  FROM scraping_schedule_request
                 ORDER BY task_type
                """);
    }

    private void validateType(String taskType) {
        if (!"DISCOVERY".equals(taskType) && !"DETAIL_REFRESH".equals(taskType)) {
            throw new IllegalArgumentException("Unsupported scheduled task type: " + taskType);
        }
    }

    public record PendingWork(String taskType, Instant pendingSince, long pendingTickCount) {
    }
}
