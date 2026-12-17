package com.project.scrapping999.scraping;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.project.scrapping999.detail.DetailProcessingService;
import com.project.scrapping999.detail.DetailProgress;
import com.project.scrapping999.config.ScrapingProperties;
import com.project.scrapping999.discovery.CatalogDiscoveryService;
import com.project.scrapping999.discovery.DiscoveryProgress;
import com.project.scrapping999.discovery.ListingDiscoveryQueueRepository;
import java.time.Instant;
import java.time.Duration;
import java.sql.Timestamp;
import java.util.List;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import jakarta.annotation.PreDestroy;
import org.springframework.http.HttpStatus;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.beans.factory.annotation.Value;

/** DB-backed asynchronous orchestration for observable discovery and detail runs. */
@Service
public class ScrapingJobService {
    private static final String JOB_COLUMNS = """
            j.id, j.run_type, j.status, j.started_at, j.finished_at, j.last_heartbeat_at,
            j.current_segment, j.current_page, j.current_batch,
            COALESCE((SELECT sum(r.pages_processed) FROM scraping_run r
                       WHERE r.job_id=j.id AND r.run_type='DISCOVERY'), j.pages_processed) AS pages_processed,
            COALESCE((SELECT sum(r.listing_cards_observed) FROM scraping_run r
                       WHERE r.job_id=j.id AND r.run_type='DISCOVERY'), j.items_observed) AS items_observed,
            COALESCE((SELECT sum(r.inserted_count) FROM scraping_run r
                       WHERE r.job_id=j.id AND r.run_type='DISCOVERY'), j.items_inserted) AS items_inserted,
            COALESCE((SELECT sum(r.rediscovered_count) FROM scraping_run r
                       WHERE r.job_id=j.id AND r.run_type='DISCOVERY'), j.items_rediscovered) AS items_rediscovered,
            j.items_attempted, j.completed_count, j.skipped_count, j.not_found_count,
            j.retry_count, j.failed_count, j.error_message, j.created_at,
            COALESCE((SELECT sum(r.unique_ids_observed) FROM scraping_run r
                       WHERE r.job_id=j.id AND r.run_type='DISCOVERY'), 0) AS unique_ids_observed,
            COALESCE((SELECT sum(r.duplicate_id_count) FROM scraping_run r
                       WHERE r.job_id=j.id AND r.run_type='DISCOVERY'), 0) AS duplicate_id_count,
            (SELECT count(*) FROM scraping_run r
              WHERE r.job_id=j.id AND r.run_type='DISCOVERY') AS discovery_segment_count,
            COALESCE((SELECT sum(CASE WHEN r.final_page_reached THEN 1 ELSE 0 END) FROM scraping_run r
                       WHERE r.job_id=j.id AND r.run_type='DISCOVERY'), 0) AS discovery_final_segments,
            COALESCE((SELECT count(*) FROM scraping_run r
                       WHERE r.job_id=j.id AND r.run_type='DISCOVERY' AND r.status='PARTIAL_SUCCESS'), 0) AS discovery_partial_segments,
            COALESCE((SELECT count(*) FROM scraping_run r
                       WHERE r.job_id=j.id AND r.run_type='DISCOVERY' AND r.status='FAILED'), 0) AS discovery_failed_segments
            """;
    private final int maxDetailJobRecords;
    private final JdbcTemplate jdbc;
    private final ExecutorService executor = Executors.newSingleThreadExecutor(task -> {
        Thread thread = new Thread(task, "scraping-job-worker");
        thread.setDaemon(false);
        return thread;
    });
    private final CatalogDiscoveryService discovery;
    private final DetailProcessingService detail;
    private final ListingDiscoveryQueueRepository queue;
    private final ScheduledWorkQueueService scheduledWorkQueue;
    private final StaleJobRecoveryService staleJobRecovery;
    private final Duration staleHeartbeatTimeout;
    private final ObjectMapper objectMapper = new ObjectMapper();
    private final ConcurrentMap<UUID, Boolean> cancellationSignals = new ConcurrentHashMap<>();

    public ScrapingJobService(JdbcTemplate jdbc,
                              CatalogDiscoveryService discovery, DetailProcessingService detail,
                              ScrapingProperties properties, ListingDiscoveryQueueRepository queue,
                              ScheduledWorkQueueService scheduledWorkQueue,
                              StaleJobRecoveryService staleJobRecovery,
                              @Value("${scraping.jobs.stale-heartbeat-timeout:10m}") Duration staleHeartbeatTimeout) {
        this.jdbc = jdbc;
        this.discovery = discovery;
        this.detail = detail;
        this.queue = queue;
        this.scheduledWorkQueue = scheduledWorkQueue;
        this.staleJobRecovery = staleJobRecovery;
        this.staleHeartbeatTimeout = staleHeartbeatTimeout;
        this.maxDetailJobRecords = Math.max(400, properties.detail().maximumRecords());
    }

    public JobRef startDiscovery() {
        UUID id = null;
        try {
            id = createJob("DISCOVERY");
            markRunning(id);
            UUID jobId = id;
            executor.execute(() -> runDiscovery(jobId));
            return new JobRef(id, "RUNNING", "DISCOVERY");
        } catch (RuntimeException exception) {
            abortStart(id, exception);
            throw exception;
        }
    }

    public JobRef startDetail(int limit) {
        // limit=0 is the explicit "all actionable records" mode. The worker
        // still reads the queue in 400-record batches and stops when empty.
        int boundedLimit = limit <= 0
                ? maxDetailJobRecords
                : Math.min(maxDetailJobRecords, Math.max(1, limit));
        UUID id = null;
        try {
            id = createJob("DETAIL");
            markRunning(id);
            UUID jobId = id;
            executor.execute(() -> runDetail(jobId, boundedLimit));
            return new JobRef(id, "RUNNING", "DETAIL");
        } catch (RuntimeException exception) {
            abortStart(id, exception);
            throw exception;
        }
    }

    public JobRef startDetailAll() {
        return startDetail(0);
    }

    /** Queue only stale, successfully parsed listings; preserve prices and snapshots. */
    public JobRef startRefresh(int requestedLimit, int minimumAgeHours) {
        int limit = Math.max(1, Math.min(2000, requestedLimit));
        int ageHours = Math.max(1, minimumAgeHours);
        UUID id = null;
        try {
            id = createJob("DETAIL");
            int requeued = queue.requeueCompletedForRefresh(limit, ageHours);
            event(id, "REFRESH_QUEUED", "DETAIL", "STALE_COMPLETED", null,
                    Map.of("requeued", requeued, "minimumAgeHours", ageHours), null);
            markRunning(id);
            UUID jobId = id;
            executor.execute(() -> runDetail(jobId, requeued));
            return new JobRef(id, "RUNNING", "DETAIL");
        } catch (RuntimeException exception) {
            abortStart(id, exception);
            throw exception;
        }
    }

    /** Explicit one-off review of existing error rows after a parser correction. */
    public JobRef startErrorReview(int requestedLimit) {
        int limit = Math.max(1, Math.min(1000, requestedLimit));
        UUID id = null;
        try {
            id = createJob("DETAIL");
            int requeued = queue.requeueErrorsForReview(limit);
            event(id, "ERROR_REVIEW_QUEUED", "DETAIL", "RETRY_FAILED", null,
                    Map.of("requeued", requeued), null);
            markRunning(id);
            UUID jobId = id;
            executor.execute(() -> runDetail(jobId, requeued));
            return new JobRef(id, "RUNNING", "DETAIL");
        } catch (RuntimeException exception) {
            abortStart(id, exception);
            throw exception;
        }
    }

    public boolean hasActiveJob() {
        staleJobRecovery.recover(staleHeartbeatTimeout);
        Integer count = jdbc.queryForObject("SELECT count(*) FROM scraping_job WHERE status IN ('QUEUED','RUNNING','CANCELLING')", Integer.class);
        return count != null && count > 0;
    }

    /** Process newly discovered work first, then use any remaining capacity for stale listings. */
    public JobRef startScheduledDetail(int limit, int minimumAgeHours) {
        int boundedLimit = Math.max(1, Math.min(2000, limit));
        long actionable = queue.countActionableRecords();
        if (actionable == 0) return startRefresh(boundedLimit, minimumAgeHours);
        if (actionable >= boundedLimit) return startDetail(boundedLimit);

        UUID id = null;
        try {
            id = createJob("DETAIL");
            int refreshCapacity = boundedLimit - (int) actionable;
            int requeued = queue.requeueCompletedForRefresh(refreshCapacity, Math.max(1, minimumAgeHours));
            event(id, "SCHEDULED_REFRESH_QUEUED", "DETAIL", "STALE_COMPLETED", null,
                    Map.of("newActionable", actionable, "staleRefreshQueued", requeued, "jobLimit", boundedLimit), null);
            markRunning(id);
            UUID jobId = id;
            executor.execute(() -> runDetail(jobId, boundedLimit));
            return new JobRef(id, "RUNNING", "DETAIL");
        } catch (RuntimeException exception) {
            abortStart(id, exception);
            throw exception;
        }
    }

    @PreDestroy
    public void shutdown() {
        executor.shutdownNow();
    }

    public Map<String, Object> get(UUID id) {
        try {
            return jdbc.queryForMap("SELECT " + JOB_COLUMNS + " FROM scraping_job j WHERE j.id=?", id);
        } catch (org.springframework.dao.EmptyResultDataAccessException exception) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Scraping job not found: " + id);
        }
    }

    public List<Map<String, Object>> list(int limit, String requestedRunType) {
        String runType = normalizeRunType(requestedRunType);
        String sql = "SELECT " + JOB_COLUMNS + " FROM scraping_job j ";
        if (runType != null) sql += "WHERE j.run_type=? ";
        sql += "ORDER BY j.created_at DESC LIMIT ?";
        int boundedLimit = Math.max(1, Math.min(200, limit));
        return runType == null
                ? jdbc.queryForList(sql, boundedLimit)
                : jdbc.queryForList(sql, runType, boundedLimit);
    }

    public Map<String, Object> overview() {
        Map<String, Long> queueStatuses = new LinkedHashMap<>();
        jdbc.query("SELECT status, count(*) AS count FROM listing_discovery_queue GROUP BY status ORDER BY status",
                (org.springframework.jdbc.core.RowCallbackHandler) rs -> queueStatuses.put(rs.getString("status"), rs.getLong("count")));
        long total = queueStatuses.values().stream().mapToLong(Long::longValue).sum();
        // RETRY rows attempted in this queue cycle are intentionally held for
        // a later discovery/requeue pass. Keep the UI's actionable count in
        // sync with the same eligibility rule used by detail processing.
        Long actionableValue = jdbc.queryForObject("""
                SELECT count(*)
                  FROM listing_discovery_queue
                 WHERE status = 'PENDING'
                    OR (status = 'RETRY' AND attempt_count = 0)
                """, Long.class);
        long actionable = actionableValue == null ? 0L : actionableValue;
        List<Map<String, Object>> activeJobs = jdbc.queryForList("SELECT " + JOB_COLUMNS + " FROM scraping_job j "
                + "WHERE j.status IN ('QUEUED','RUNNING','CANCELLING') ORDER BY j.created_at DESC");
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("queueTotal", total);
        result.put("queueActionable", actionable);
        result.put("queueStatuses", queueStatuses);
        result.put("activeJobs", activeJobs);
        result.put("scheduledWork", scheduledWorkQueue.snapshot());
        result.put("recentJobs", list(20, null));
        return result;
    }

    public List<Map<String, Object>> events(UUID id, long afterId, int limit) {
        get(id);
        return jdbc.queryForList("SELECT id, event_type, phase, segment, page_number, counters, message, created_at FROM scraping_job_event WHERE job_id=? AND id>? ORDER BY id LIMIT ?", id, Math.max(0, afterId), Math.min(500, Math.max(1, limit)));
    }

    public Map<String, Object> cancel(UUID id) {
        get(id);
        int changed = jdbc.update("UPDATE scraping_job SET status='CANCELLING', last_heartbeat_at=? WHERE id=? AND status IN ('QUEUED','RUNNING')", now(), id);
        if (changed == 1) {
            cancellationSignals.put(id, Boolean.TRUE);
            event(id, "CANCELLATION_REQUESTED", "CONTROL", null, null, Map.of(), "Cancellation requested");
        }
        return get(id);
    }

    private UUID createJob(String runType) {
        // Clear jobs abandoned by a prior backend process before relying on the
        // partial unique index that allows only one active job per run type.
        staleJobRecovery.recover(staleHeartbeatTimeout);
        UUID id = UUID.randomUUID();
        try {
            jdbc.update("INSERT INTO scraping_job (id, run_type, status) VALUES (?, ?, 'QUEUED')", id, runType);
        } catch (DuplicateKeyException exception) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "An active " + runType + " scraping job already exists", exception);
        }
        try { event(id, "JOB_QUEUED", runType, null, null, Map.of(), "Job queued"); } catch (RuntimeException ignored) { }
        return id;
    }

    private void abortStart(UUID id, RuntimeException exception) {
        if (id == null) return;
        try {
            jdbc.update("UPDATE scraping_job SET status='FAILED', finished_at=?, last_heartbeat_at=?, error_message=? WHERE id=? AND status IN ('QUEUED','RUNNING')", now(), now(), safeMessage(exception), id);
        } catch (RuntimeException ignored) { }
    }

    private void runDiscovery(UUID id) {
        try {
            discovery.discoverConfiguredSegments(id, progress -> updateDiscovery(id, progress), () -> isCancelled(id));
            if (isCancelled(id)) {
                finish(id, "CANCELLED", "Cancelled by API request");
                return;
            }
            Long incompleteSegments = jdbc.queryForObject("""
                    SELECT count(*) FROM scraping_run
                     WHERE job_id=? AND run_type='DISCOVERY' AND status <> 'SUCCESS'
                    """, Long.class, id);
            boolean partial = incompleteSegments != null && incompleteSegments > 0;
            finish(id, partial ? "PARTIAL_SUCCESS" : "SUCCESS",
                    partial ? "One or more catalog segments did not reach the final page" : null);
        } catch (RunCancelledException exception) {
            finish(id, "CANCELLED", exception.getMessage());
        } catch (Exception exception) {
            finish(id, "FAILED", safeMessage(exception));
        } finally {
            cancellationSignals.remove(id);
        }
    }

    private void runDetail(UUID id, int limit) {
        try {
            int attempted = 0;
            int completed = 0;
            int skipped = 0;
            int notFound = 0;
            int retried = 0;
            int failed = 0;
            // The API limit is a total per job, not merely a page/batch size.
            // This keeps a smoke test with limit=1 from draining the whole queue.
            while (attempted < limit) {
                if (isCancelled(id)) {
                    throw new RunCancelledException();
                }
                int baseAttempted = attempted;
                int baseCompleted = completed;
                int baseSkipped = skipped;
                int baseNotFound = notFound;
                int baseRetried = retried;
                int baseFailed = failed;
                // DetailProcessingService intentionally caps a single fetch at
                // 400 records. Use that as the per-batch request while the
                // outer limit remains the total for this job (100000 for ALL).
                int batchLimit = Math.min(400, limit - attempted);
                var result = detail.process(batchLimit, id, progress -> updateDetail(id, new DetailProgress(
                        baseAttempted + progress.attempted(),
                        baseCompleted + progress.completed(),
                        baseSkipped + progress.skipped(),
                        baseNotFound + progress.notFound(),
                        baseRetried + progress.retried(),
                        baseFailed + progress.failed())), () -> isCancelled(id));
                attempted += result.attempted();
                completed += result.completed();
                skipped += result.skipped();
                notFound += result.notFound();
                retried += result.retried();
                failed += result.failed();
                if (result.attempted() < batchLimit) {
                    break;
                }
            }
            finish(id, isCancelled(id) ? "CANCELLED" : (retried + failed > 0 ? "PARTIAL_SUCCESS" : "SUCCESS"),
                    isCancelled(id) ? "Cancelled by API request" : null);
        } catch (RunCancelledException exception) {
            finish(id, "CANCELLED", exception.getMessage());
        } catch (Exception exception) {
            finish(id, "FAILED", safeMessage(exception));
        } finally {
            cancellationSignals.remove(id);
        }
    }

    private void markRunning(UUID id) {
        if (jdbc.update("UPDATE scraping_job SET status='RUNNING', started_at=COALESCE(started_at, ?), last_heartbeat_at=? WHERE id=? AND status='QUEUED'", now(), now(), id) != 1) throw new RunCancelledException();
        try { event(id, "JOB_STARTED", "CONTROL", null, null, Map.of(), "Job started"); } catch (RuntimeException ignored) { }
    }

    private void updateDiscovery(UUID id, DiscoveryProgress progress) {
        int updated = jdbc.update("""
                UPDATE scraping_job j
                   SET current_segment=?, current_page=?, current_batch=?,
                       pages_processed=COALESCE((SELECT sum(r.pages_processed) FROM scraping_run r
                                                  WHERE r.job_id=j.id AND r.run_type='DISCOVERY'), 0),
                       items_observed=COALESCE((SELECT sum(r.listing_cards_observed) FROM scraping_run r
                                                 WHERE r.job_id=j.id AND r.run_type='DISCOVERY'), 0),
                       items_inserted=COALESCE((SELECT sum(r.inserted_count) FROM scraping_run r
                                                 WHERE r.job_id=j.id AND r.run_type='DISCOVERY'), 0),
                       items_rediscovered=COALESCE((SELECT sum(r.rediscovered_count) FROM scraping_run r
                                                    WHERE r.job_id=j.id AND r.run_type='DISCOVERY'), 0),
                       last_heartbeat_at=?
                 WHERE j.id=? AND j.status IN ('RUNNING', 'CANCELLING')
                """, progress.segment(), progress.page(), progress.page(), now(), id);
        if (updated == 0) return;
        Map<String, Object> counters = new LinkedHashMap<>();
        counters.put("cardsObservedInSegment", progress.itemsObserved());
        counters.put("newIdsInSegment", progress.itemsInserted());
        counters.put("knownIdsInSegment", progress.itemsRediscovered());
        Map<String, Object> aggregate = jdbc.queryForMap(
                "SELECT items_observed, items_inserted, items_rediscovered FROM scraping_job WHERE id=?", id);
        counters.put("cardsObservedInJob", aggregate.get("items_observed"));
        counters.put("newIdsInJob", aggregate.get("items_inserted"));
        counters.put("knownIdsInJob", aggregate.get("items_rediscovered"));
        event(id, "PAGE_COMPLETED", "DISCOVERY", progress.segment(), progress.page(), counters, null);
    }

    private void updateDetail(UUID id, DetailProgress progress) {
        int updated = jdbc.update("UPDATE scraping_job SET items_attempted=?, completed_count=?, skipped_count=?, not_found_count=?, retry_count=?, failed_count=?, last_heartbeat_at=? WHERE id=? AND status IN ('RUNNING', 'CANCELLING')", progress.attempted(), progress.completed(), progress.skipped(), progress.notFound(), progress.retried(), progress.failed(), now(), id);
        if (updated == 0) return;
        event(id, "ITEM_COMPLETED", "DETAIL", "DETAIL_QUEUE", progress.attempted(), Map.of("attempted", progress.attempted(), "completed", progress.completed(), "skipped", progress.skipped(), "notFound", progress.notFound(), "retried", progress.retried(), "failed", progress.failed()), null);
    }

    private boolean isCancelled(UUID id) {
        if (cancellationSignals.containsKey(id)) return true;
        String status = jdbc.queryForObject("SELECT status FROM scraping_job WHERE id=?", String.class, id);
        // FAILED also stops a worker whose lease was recovered after its
        // heartbeat expired. A late worker must never revive that job.
        return !"RUNNING".equals(status);
    }

    private void finish(UUID id, String status, String message) {
        int updated = jdbc.update("UPDATE scraping_job SET status=CASE WHEN status='CANCELLING' THEN 'CANCELLED' ELSE ? END, finished_at=?, last_heartbeat_at=?, error_message=? WHERE id=? AND status IN ('RUNNING', 'CANCELLING')", status, now(), now(), message, id);
        if (updated == 1) {
            try { event(id, "JOB_FINISHED", "CONTROL", null, null, Map.of("status", jdbc.queryForObject("SELECT status FROM scraping_job WHERE id=?", String.class, id)), message); } catch (RuntimeException ignored) { }
        }
    }

    private void event(UUID id, String type, String phase, String segment, Integer page, Map<String, ?> counters, String message) {
        jdbc.update("INSERT INTO scraping_job_event (job_id, event_type, phase, segment, page_number, counters, message) VALUES (?, ?, ?, ?, ?, ?::jsonb, ?)", id, type, phase, segment, page, json(counters), message);
    }

    private String json(Map<String, ?> value) {
        try { return objectMapper.writeValueAsString(value); }
        catch (JsonProcessingException exception) { return "{}"; }
    }

    private String safeMessage(Exception exception) {
        return exception.getMessage() == null ? exception.getClass().getSimpleName()
                : com.project.scrapping999.detail.DescriptionSanitizer.removeContacts(exception.getMessage());
    }

    private String normalizeRunType(String requestedRunType) {
        if (requestedRunType == null || requestedRunType.isBlank()) return null;
        String runType = requestedRunType.trim().toUpperCase(java.util.Locale.ROOT);
        if (!"DISCOVERY".equals(runType) && !"DETAIL".equals(runType)) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "runType must be DISCOVERY or DETAIL");
        }
        return runType;
    }

    private Timestamp now() { return Timestamp.from(Instant.now()); }

    public record JobRef(UUID runId, String status, String phase) { }
}
