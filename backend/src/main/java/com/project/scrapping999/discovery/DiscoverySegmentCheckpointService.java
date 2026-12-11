package com.project.scrapping999.discovery;

import java.sql.Timestamp;
import java.time.Instant;
import java.util.List;
import java.util.Optional;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

/** Stores per-catalog high-water marks only after a complete, successful scan. */
@Service
public class DiscoverySegmentCheckpointService {
    private final JdbcTemplate jdbc;

    public DiscoverySegmentCheckpointService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public Optional<Checkpoint> find(String segmentId) {
        List<Checkpoint> rows = jdbc.query("""
                SELECT segment_id, last_successful_total_count, last_successful_at, last_full_sweep_at
                  FROM discovery_segment_checkpoint
                 WHERE segment_id = ?
                """, (rs, rowNum) -> new Checkpoint(
                rs.getString("segment_id"), rs.getLong("last_successful_total_count"),
                rs.getTimestamp("last_successful_at").toInstant(),
                rs.getTimestamp("last_full_sweep_at") == null ? null
                        : rs.getTimestamp("last_full_sweep_at").toInstant()), segmentId);
        return rows.stream().findFirst();
    }

    @org.springframework.transaction.annotation.Transactional
    public void recordSuccessfulScan(String segmentId, long totalCount, boolean fullSweep, Instant completedAt) {
        recordSuccessfulScan(segmentId, totalCount, fullSweep, completedAt, null);
    }

    @org.springframework.transaction.annotation.Transactional
    public void recordSuccessfulScan(String segmentId, long totalCount, boolean fullSweep, Instant completedAt,
                                     java.util.UUID jobId) {
        requireRunning(jobId);
        if (segmentId == null || segmentId.isBlank() || totalCount < 0) {
            throw new IllegalArgumentException("A segment ID and non-negative total count are required");
        }
        Timestamp lastFullSweepAt = fullSweep ? Timestamp.from(completedAt) : null;
        jdbc.update("""
                INSERT INTO discovery_segment_checkpoint (
                    segment_id, last_successful_total_count, last_successful_at, last_full_sweep_at, updated_at
                ) VALUES (?, ?, ?, ?, now())
                ON CONFLICT (segment_id) DO UPDATE SET
                    last_successful_total_count = EXCLUDED.last_successful_total_count,
                    last_successful_at = EXCLUDED.last_successful_at,
                    last_full_sweep_at = COALESCE(EXCLUDED.last_full_sweep_at, discovery_segment_checkpoint.last_full_sweep_at),
                    updated_at = now()
                WHERE discovery_segment_checkpoint.last_successful_at <= EXCLUDED.last_successful_at
                """, segmentId, totalCount, Timestamp.from(completedAt), lastFullSweepAt);
    }

    /** Forces the next pass to reconcile from offset zero after an incremental scan contradicts its checkpoint. */
    @org.springframework.transaction.annotation.Transactional
    public void requireFullSweep(String segmentId) {
        requireFullSweep(segmentId, null);
    }

    @org.springframework.transaction.annotation.Transactional
    public void requireFullSweep(String segmentId, java.util.UUID jobId) {
        requireRunning(jobId);
        jdbc.update("""
                UPDATE discovery_segment_checkpoint
                   SET last_full_sweep_at = NULL, updated_at = now()
                 WHERE segment_id = ?
                """, segmentId);
    }

    private void requireRunning(java.util.UUID jobId) {
        if (jobId != null) {
            var statuses = jdbc.queryForList("SELECT status FROM scraping_job WHERE id=? FOR UPDATE", String.class, jobId);
            if (statuses.size() != 1 || !"RUNNING".equals(statuses.getFirst()))
                throw new com.project.scrapping999.scraping.RunCancelledException();
        }
    }

    public record Checkpoint(String segmentId, long lastSuccessfulTotalCount, Instant lastSuccessfulAt,
                             Instant lastFullSweepAt) {
    }
}
