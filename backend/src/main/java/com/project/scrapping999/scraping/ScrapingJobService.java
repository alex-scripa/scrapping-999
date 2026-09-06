package com.project.scrapping999.scraping;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.project.scrapping999.detail.DetailProcessingService;
import com.project.scrapping999.detail.DetailProgress;
import com.project.scrapping999.config.ScrapingProperties;
import com.project.scrapping999.discovery.CatalogDiscoveryService;
import com.project.scrapping999.discovery.DiscoveryProgress;
import java.time.Instant;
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

/** DB-backed asynchronous orchestration for observable discovery and detail runs. */
@Service
public class ScrapingJobService {
    private final int maxDetailJobRecords;
    private final JdbcTemplate jdbc;
    private final ExecutorService executor = Executors.newSingleThreadExecutor(task -> {
        Thread thread = new Thread(task, "scraping-job-worker");
        thread.setDaemon(false);
        return thread;
    });
    private final CatalogDiscoveryService discovery;
    private final DetailProcessingService detail;
    private final ObjectMapper objectMapper = new ObjectMapper();
    private final ConcurrentMap<UUID, Boolean> cancellationSignals = new ConcurrentHashMap<>();

    public ScrapingJobService(JdbcTemplate jdbc,
                              CatalogDiscoveryService discovery, DetailProcessingService detail,
                              ScrapingProperties properties) {
        this.jdbc = jdbc;
        this.discovery = discovery;
        this.detail = detail;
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

    @PreDestroy
    public void shutdown() {
        executor.shutdownNow();
    }

    public Map<String, Object> get(UUID id) {
        try {
            return jdbc.queryForMap("SELECT id, run_type, status, started_at, finished_at, last_heartbeat_at, current_segment, current_page, current_batch, pages_processed, items_observed, items_inserted, items_rediscovered, items_attempted, completed_count, skipped_count, not_found_count, retry_count, error_message, created_at FROM scraping_job WHERE id=?", id);
        } catch (org.springframework.dao.EmptyResultDataAccessException exception) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Scraping job not found: " + id);
        }
    }

    public List<Map<String, Object>> list(int limit) {
        return jdbc.queryForList("""
                SELECT id, run_type, status, started_at, finished_at, last_heartbeat_at,
                       current_segment, current_page, current_batch, pages_processed,
                       items_observed, items_inserted, items_rediscovered, items_attempted,
                       completed_count, skipped_count, not_found_count, retry_count,
                       error_message, created_at
                  FROM scraping_job
                 ORDER BY created_at DESC
                 LIMIT ?
                """, Math.max(1, Math.min(200, limit)));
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
        List<Map<String, Object>> activeJobs = jdbc.queryForList("""
                SELECT id, run_type, status, started_at, last_heartbeat_at, current_segment,
                       current_page, pages_processed, items_observed, items_attempted,
                       completed_count, skipped_count, not_found_count, retry_count
                  FROM scraping_job
                 WHERE status IN ('QUEUED','RUNNING','CANCELLING')
                 ORDER BY created_at DESC
                """);
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("queueTotal", total);
        result.put("queueActionable", actionable);
        result.put("queueStatuses", queueStatuses);
        result.put("activeJobs", activeJobs);
        result.put("recentJobs", list(20));
        return result;
    }

    public List<Map<String, Object>> events(UUID id, long afterId, int limit) {
        get(id);
        return jdbc.queryForList("SELECT id, event_type, phase, segment, page_number, counters, message, created_at FROM scraping_job_event WHERE job_id=? AND id>? ORDER BY id LIMIT ?", id, Math.max(0, afterId), Math.min(500, Math.max(1, limit)));
    }

    public Map<String, Object> cancel(UUID id) {
        get(id);
        cancellationSignals.put(id, Boolean.TRUE);
        jdbc.update("UPDATE scraping_job SET status='CANCELLING', last_heartbeat_at=? WHERE id=? AND status IN ('QUEUED','RUNNING')", now(), id);
        event(id, "CANCELLATION_REQUESTED", "CONTROL", null, null, Map.of(), "Cancellation requested");
        return get(id);
    }

    private UUID createJob(String runType) {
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
            jdbc.update("UPDATE scraping_job SET status='FAILED', finished_at=?, last_heartbeat_at=?, error_message=? WHERE id=? AND status='QUEUED'", now(), now(), safeMessage(exception), id);
        } catch (RuntimeException ignored) { }
    }

    private void runDiscovery(UUID id) {
        try {
            discovery.discoverConfiguredSegments(id, progress -> updateDiscovery(id, progress), () -> isCancelled(id));
            finish(id, isCancelled(id) ? "CANCELLED" : "SUCCESS", isCancelled(id) ? "Cancelled by API request" : null);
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
                // DetailProcessingService intentionally caps a single fetch at
                // 400 records. Use that as the per-batch request while the
                // outer limit remains the total for this job (100000 for ALL).
                int batchLimit = Math.min(400, limit - attempted);
                var result = detail.process(batchLimit, id, progress -> updateDetail(id, new DetailProgress(
                        baseAttempted + progress.attempted(),
                        baseCompleted + progress.completed(),
                        baseSkipped + progress.skipped(),
                        baseNotFound + progress.notFound(),
                        baseRetried + progress.retried())), () -> isCancelled(id));
                attempted += result.attempted();
                completed += result.completed();
                skipped += result.skipped();
                notFound += result.notFound();
                retried += result.retried();
                if (result.attempted() < batchLimit) {
                    break;
                }
            }
            finish(id, isCancelled(id) ? "CANCELLED" : "SUCCESS", isCancelled(id) ? "Cancelled by API request" : null);
        } catch (RunCancelledException exception) {
            finish(id, "CANCELLED", exception.getMessage());
        } catch (Exception exception) {
            finish(id, "FAILED", safeMessage(exception));
        } finally {
            cancellationSignals.remove(id);
        }
    }

    private void markRunning(UUID id) {
        jdbc.update("UPDATE scraping_job SET status='RUNNING', started_at=COALESCE(started_at, ?), last_heartbeat_at=? WHERE id=? AND status='QUEUED'", now(), now(), id);
        try { event(id, "JOB_STARTED", "CONTROL", null, null, Map.of(), "Job started"); } catch (RuntimeException ignored) { }
    }

    private void updateDiscovery(UUID id, DiscoveryProgress progress) {
        jdbc.update("UPDATE scraping_job SET current_segment=?, current_page=?, current_batch=?, pages_processed=?, items_observed=?, items_inserted=?, items_rediscovered=?, last_heartbeat_at=? WHERE id=?", progress.segment(), progress.page(), progress.page(), progress.pagesProcessed(), progress.itemsObserved(), progress.itemsInserted(), progress.itemsRediscovered(), now(), id);
        event(id, "PAGE_COMPLETED", "DISCOVERY", progress.segment(), progress.page(), Map.of("itemsObserved", progress.itemsObserved(), "itemsInserted", progress.itemsInserted(), "itemsRediscovered", progress.itemsRediscovered()), null);
    }

    private void updateDetail(UUID id, DetailProgress progress) {
        jdbc.update("UPDATE scraping_job SET items_attempted=?, completed_count=?, skipped_count=?, not_found_count=?, retry_count=?, last_heartbeat_at=? WHERE id=?", progress.attempted(), progress.completed(), progress.skipped(), progress.notFound(), progress.retried(), now(), id);
        event(id, "ITEM_COMPLETED", "DETAIL", "DETAIL_QUEUE", progress.attempted(), Map.of("attempted", progress.attempted(), "completed", progress.completed(), "skipped", progress.skipped(), "notFound", progress.notFound(), "retried", progress.retried()), null);
    }

    private boolean isCancelled(UUID id) {
        if (cancellationSignals.containsKey(id)) return true;
        String status = jdbc.queryForObject("SELECT status FROM scraping_job WHERE id=?", String.class, id);
        return "CANCELLING".equals(status) || "CANCELLED".equals(status);
    }

    private void finish(UUID id, String status, String message) {
        jdbc.update("UPDATE scraping_job SET status=?, finished_at=?, last_heartbeat_at=?, error_message=? WHERE id=?", status, now(), now(), message, id);
        try { event(id, "JOB_FINISHED", "CONTROL", null, null, Map.of("status", status), message); } catch (RuntimeException ignored) { }
    }

    private void event(UUID id, String type, String phase, String segment, Integer page, Map<String, ?> counters, String message) {
        jdbc.update("INSERT INTO scraping_job_event (job_id, event_type, phase, segment, page_number, counters, message) VALUES (?, ?, ?, ?, ?, ?::jsonb, ?)", id, type, phase, segment, page, json(counters), message);
    }

    private String json(Map<String, ?> value) {
        try { return objectMapper.writeValueAsString(value); }
        catch (JsonProcessingException exception) { return "{}"; }
    }

    private String safeMessage(Exception exception) { return exception.getMessage() == null ? exception.getClass().getSimpleName() : exception.getMessage(); }

    private Timestamp now() { return Timestamp.from(Instant.now()); }

    public record JobRef(UUID runId, String status, String phase) { }
}
