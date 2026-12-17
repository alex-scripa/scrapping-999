package com.project.scrapping999.model;

import java.math.BigDecimal;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Timestamp;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.Set;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.ObjectMapper;

/**
 * Operations around the P-02 price model: retraining settings, the job queue served by the Python trainer
 * (scripts/p02_trainer.py), the active (promoted) model and the amount of new data since it was trained.
 */
@Service
public class ModelOpsService {
    public static final String MODEL_KEY = ModelSegment.DEFAULT_KEY;
    private static final Logger log = LoggerFactory.getLogger(ModelOpsService.class);
    private static final Set<String> REQUESTABLE = Set.of("TRAIN", "EVALUATE");
    private static final int HISTORY_LIMIT = 60;

    private final JdbcTemplate jdbc;
    private final ObjectMapper json;
    private final Duration workerTimeout;

    public ModelOpsService(JdbcTemplate jdbc, ObjectMapper json,
                           @Value("${model.worker-timeout:PT10M}") Duration workerTimeout) {
        this.jdbc = jdbc;
        this.json = json;
        this.workerTimeout = workerTimeout;
    }

    public record Settings(boolean autoRetrain, int newListingsThreshold, BigDecimal maxMaeRegressionPct,
                           BigDecimal minIntervalCoveragePct, Instant updatedAt) { }

    public record SettingsUpdate(Boolean autoRetrain, Integer newListingsThreshold, BigDecimal maxMaeRegressionPct,
                                 BigDecimal minIntervalCoveragePct) { }

    public record Run(long id, String modelKey, String kind, String status, String trigger, Instant requestedAt, Instant startedAt,
                      Instant heartbeatAt, Instant finishedAt, String worker, Integer newListingsAtRequest,
                      Instant dataCutoff, Integer datasetRows, Long championRunId, JsonNode metrics, String decision,
                      String decisionReason, boolean promoted, Instant promotedAt, String error, String logTail,
                      boolean hasModelFiles) { }

    public record Worker(String name, String state, Instant seenAt, boolean online) { }

    public record WeekCount(LocalDate week, long listings) { }

    public record NewData(Instant since, long listings, int threshold, double progressPct, List<WeekCount> weekly) { }

    public record SegmentInfo(String key, String label, String priceUnit, Long championRunId, Double testMaeEur,
                              boolean busy) { }

    public record Overview(String modelKey, String label, String priceUnit, List<SegmentInfo> segments,
                           Settings settings, Run champion, Run activeJob, Run latestEvaluation,
                           List<Worker> workers, NewData newData, List<Run> runs) { }

    public Overview overview() {
        return overview(MODEL_KEY);
    }

    public Overview overview(String modelKey) {
        ModelSegment segment = ModelSegment.of(modelKey);
        String key = segment.key();
        Settings settings = settings();
        Run champion = champion(key);
        Run activeJob = one(key, "status IN ('QUEUED', 'RUNNING')", false);
        // Only a check of the current champion describes it; an older model's check would be shown as this one's.
        Run evaluation = champion == null ? null
                : one(key, "kind = 'EVALUATE' AND status = 'SUCCEEDED' AND champion_run_id = " + champion.id(), false);
        List<Worker> workers = jdbc.query("SELECT worker, state, seen_at FROM model_worker_heartbeat ORDER BY seen_at DESC",
                (rs, i) -> {
                    Instant seen = rs.getTimestamp("seen_at").toInstant();
                    return new Worker(rs.getString("worker"), rs.getString("state"), seen,
                            seen.isAfter(Instant.now().minus(Duration.ofMinutes(2))));
                });
        List<Run> runs = jdbc.query(select(false) + " WHERE model_key = ? ORDER BY requested_at DESC, id DESC LIMIT ?",
                this::mapRun, key, HISTORY_LIMIT);
        return new Overview(key, segment.label(), segment.priceUnit(), segments(), settings, champion, activeJob,
                evaluation, workers, newData(segment, champion, settings), runs);
    }

    public List<SegmentInfo> segments() {
        return ModelSegment.ALL.stream().map(s -> {
            Run champion = champion(s.key());
            JsonNode mae = champion == null || champion.metrics() == null ? null
                    : champion.metrics().at("/summary/test/mae_eur");
            boolean busy = one(s.key(), "status IN ('QUEUED', 'RUNNING')", false) != null;
            return new SegmentInfo(s.key(), s.label(), s.priceUnit(), champion == null ? null : champion.id(),
                    mae == null || mae.isMissingNode() || mae.isNull() ? null : mae.asDouble(), busy);
        }).toList();
    }

    public Run run(long id) {
        List<Run> found = jdbc.query(select(true) + " WHERE id = ?", this::mapRun, id);
        if (found.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Запуск не найден: " + id);
        return found.getFirst();
    }

    public Settings settings() {
        return jdbc.queryForObject("""
                SELECT auto_retrain, new_listings_threshold, max_mae_regression_pct, min_interval_coverage_pct, updated_at
                  FROM model_training_settings WHERE id = 1
                """, (rs, i) -> new Settings(rs.getBoolean(1), rs.getInt(2), rs.getBigDecimal(3), rs.getBigDecimal(4),
                rs.getTimestamp(5).toInstant()));
    }

    @Transactional
    public Settings updateSettings(SettingsUpdate update) {
        Settings current = settings();
        int threshold = update.newListingsThreshold() == null ? current.newListingsThreshold() : update.newListingsThreshold();
        BigDecimal regression = update.maxMaeRegressionPct() == null ? current.maxMaeRegressionPct() : update.maxMaeRegressionPct();
        BigDecimal coverage = update.minIntervalCoveragePct() == null ? current.minIntervalCoveragePct() : update.minIntervalCoveragePct();
        if (threshold < 200 || threshold > 200_000) throw new IllegalArgumentException("Порог новых объявлений: от 200 до 200 000");
        if (regression.signum() < 0 || regression.compareTo(BigDecimal.valueOf(50)) > 0)
            throw new IllegalArgumentException("Допустимое ухудшение MAE: от 0 до 50%");
        if (coverage.compareTo(BigDecimal.valueOf(50)) < 0 || coverage.compareTo(BigDecimal.valueOf(99)) > 0)
            throw new IllegalArgumentException("Минимальное покрытие интервала: от 50 до 99%");
        jdbc.update("""
                UPDATE model_training_settings
                   SET auto_retrain = ?, new_listings_threshold = ?, max_mae_regression_pct = ?,
                       min_interval_coverage_pct = ?, updated_at = now()
                 WHERE id = 1
                """, update.autoRetrain() == null ? current.autoRetrain() : update.autoRetrain(), threshold, regression, coverage);
        return settings();
    }

    public Run request(String kind, String trigger) {
        return request(MODEL_KEY, kind, trigger);
    }

    /** Queues a job for the trainer; only one job per segment may be queued or running at a time. */
    public Run request(String modelKey, String kind, String trigger) {
        ModelSegment segment = ModelSegment.of(modelKey);
        String normalized = kind == null ? "" : kind.trim().toUpperCase();
        if (!REQUESTABLE.contains(normalized)) throw new IllegalArgumentException("Тип запуска: TRAIN или EVALUATE");
        Run champion = champion(segment.key());
        if ("EVALUATE".equals(normalized) && champion == null)
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Нет активной модели для проверки");
        long newListings = newData(segment, champion, settings()).listings();
        try {
            Long id = jdbc.queryForObject("""
                    INSERT INTO model_training_run (model_key, kind, status, trigger, new_listings_at_request)
                    VALUES (?, ?, 'QUEUED', ?, ?) RETURNING id
                    """, Long.class, segment.key(), normalized, trigger, (int) Math.min(Integer.MAX_VALUE, newListings));
            return run(id);
        } catch (DuplicateKeyException e) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Уже есть запуск в очереди или в работе", e);
        }
    }

    public Run cancel(long id) {
        int updated = jdbc.update("""
                UPDATE model_training_run SET status = 'CANCELLED', finished_at = now()
                 WHERE id = ? AND status = 'QUEUED'
                """, id);
        if (updated == 0) throw new ResponseStatusException(HttpStatus.CONFLICT, "Отменить можно только запуск в очереди");
        return run(id);
    }

    /** Manual override: makes a finished training run the active model even if the automatic rule kept the champion. */
    @Transactional
    public Run promote(long id) {
        Run target = run(id);
        if (!"SUCCEEDED".equals(target.status()) || "EVALUATE".equals(target.kind()) || target.metrics() == null)
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Активной можно сделать только успешно обученную модель");
        if (target.promoted()) return target;
        if (!target.hasModelFiles())
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Файлы этой модели уже удалены при чистке старых запусков");
        jdbc.update("UPDATE model_training_run SET promoted = false WHERE model_key = ? AND promoted", target.modelKey());
        jdbc.update("""
                UPDATE model_training_run
                   SET promoted = true, promoted_at = now(), decision = 'MANUAL_PROMOTION',
                       decision_reason = 'Сделана активной вручную. ' || COALESCE(decision_reason, '')
                 WHERE id = ?
                """, id);
        return run(id);
    }

    /**
     * Called by the schedule: fail jobs whose worker went silent, then queue a retrain of every segment whose active
     * model has seen enough new data since. Segments without an active model are trained by hand first.
     * Returns the first queued run, or null.
     */
    public Run checkAutoRetrain() {
        int stale = jdbc.update("""
                UPDATE model_training_run
                   SET status = 'FAILED', finished_at = now(), error = 'Воркер перестал отвечать во время работы'
                 WHERE status = 'RUNNING' AND COALESCE(heartbeat_at, started_at) < ?
                """, Timestamp.from(Instant.now().minus(workerTimeout)));
        if (stale > 0) log.warn("Marked {} silent model training job(s) as failed", stale);
        Settings settings = settings();
        if (!settings.autoRetrain()) return null;
        Run first = null;
        for (ModelSegment segment : ModelSegment.ALL) {
            Run queued = checkAutoRetrain(segment, settings);
            if (first == null) first = queued;
        }
        return first;
    }

    private Run checkAutoRetrain(ModelSegment segment, Settings settings) {
        String key = segment.key();
        Run champion = champion(key);
        if (champion == null || one(key, "status IN ('QUEUED', 'RUNNING')", false) != null) return null;
        // Any previous training counts (manual too): a run that just failed or kept the champion must not be
        // repeated on the same data at every check.
        Run lastTrain = one(key, "kind = 'TRAIN' AND status IN ('SUCCEEDED', 'FAILED')", false);
        NewData data = newData(segment, champion, settings);
        if (data.listings() < settings.newListingsThreshold()) return null;
        if (lastTrain != null && "FAILED".equals(lastTrain.status())
                && lastTrain.finishedAt() != null && lastTrain.finishedAt().isAfter(Instant.now().minus(Duration.ofHours(6)))) {
            return null;
        }
        // The champion stayed (new model was not better): wait for another full threshold of data after that attempt.
        if (lastTrain != null && "SUCCEEDED".equals(lastTrain.status()) && !lastTrain.promoted()
                && lastTrain.newListingsAtRequest() != null
                && data.listings() < lastTrain.newListingsAtRequest() + settings.newListingsThreshold()) {
            return null;
        }
        try {
            Run queued = request(key, "TRAIN", "THRESHOLD");
            log.info("Queued {} retraining #{}: {} new listings >= threshold {}", key, queued.id(), data.listings(),
                    settings.newListingsThreshold());
            return queued;
        } catch (ResponseStatusException e) {
            return null;
        }
    }

    private NewData newData(ModelSegment segment, Run champion, Settings settings) {
        Instant since = champion == null ? null : champion.dataCutoff();
        Timestamp from = since == null ? new Timestamp(0) : Timestamp.from(since);
        String eligible = "FROM property_listing p " + ModelSegment.PRICE_JOINS + """
                WHERE p.source = 'SOURCE_999_MD' AND p.property_type = '%s' AND p.offer_type = '%s'
                  AND p.parse_status = 'PARSED' AND %s IS NOT NULL AND p.first_seen_at > ?
                """.formatted(segment.propertyType(), segment.offerType(), ModelSegment.PRICE_EUR);
        long count = jdbc.queryForObject("SELECT count(*) " + eligible, Long.class, from);
        List<WeekCount> weekly = since == null ? List.of() : jdbc.query("""
                SELECT date_trunc('week', p.first_seen_at AT TIME ZONE 'Europe/Chisinau')::date AS week, count(*) AS n
                """ + eligible + " GROUP BY 1 ORDER BY 1",
                (rs, i) -> new WeekCount(rs.getObject("week", LocalDate.class), rs.getLong("n")), from);
        double progress = Math.min(100, count * 100.0 / settings.newListingsThreshold());
        return new NewData(since, count, settings.newListingsThreshold(), Math.round(progress * 10) / 10.0, weekly);
    }

    private Run champion(String key) {
        return one(key, "promoted", false);
    }

    private Run one(String key, String condition, boolean withLog) {
        List<Run> found = jdbc.query(select(withLog) + " WHERE model_key = ? AND " + condition
                + " ORDER BY requested_at DESC, id DESC LIMIT 1", this::mapRun, key);
        return found.isEmpty() ? null : found.getFirst();
    }

    private static String select(boolean withLog) {
        return """
                SELECT id, model_key, kind, status, trigger, artifact_path IS NOT NULL AS has_files, requested_at, started_at, heartbeat_at, finished_at, worker,
                       new_listings_at_request, data_cutoff, dataset_rows, champion_run_id, metrics::text AS metrics,
                       decision, decision_reason, promoted, promoted_at, error, %s AS log_tail
                  FROM model_training_run
                """.formatted(withLog ? "log_tail" : "NULL::text");
    }

    private Run mapRun(ResultSet rs, int i) throws SQLException {
        String metrics = rs.getString("metrics");
        return new Run(rs.getLong("id"), rs.getString("model_key"), rs.getString("kind"), rs.getString("status"), rs.getString("trigger"),
                instant(rs, "requested_at"), instant(rs, "started_at"), instant(rs, "heartbeat_at"),
                instant(rs, "finished_at"), rs.getString("worker"), rs.getObject("new_listings_at_request", Integer.class),
                instant(rs, "data_cutoff"), rs.getObject("dataset_rows", Integer.class),
                rs.getObject("champion_run_id", Long.class), metrics == null ? null : json.readTree(metrics),
                rs.getString("decision"), rs.getString("decision_reason"), rs.getBoolean("promoted"),
                instant(rs, "promoted_at"), rs.getString("error"), rs.getString("log_tail"), rs.getBoolean("has_files"));
    }

    private static Instant instant(ResultSet rs, String column) throws SQLException {
        Timestamp value = rs.getTimestamp(column);
        return value == null ? null : value.toInstant();
    }
}
