package com.project.scrapping999.notify;

import java.sql.Timestamp;
import java.time.Duration;
import java.time.Instant;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;

/**
 * Looks for operational events in the database and reports each once: failed collection jobs, finished or failed
 * model runs and model workers that stopped sending heartbeats. Events that happened before the backend started are
 * not reported, so a restart does not replay history.
 */
@Service
public class OperationsWatcher {

    private final JdbcTemplate jdbc;
    private final Notifier notifier;
    private final Duration workerTimeout;
    private Instant since = Instant.now();
    private final Set<String> offlineWorkers = new HashSet<>();

    public OperationsWatcher(JdbcTemplate jdbc, Notifier notifier,
                             @Value("${model.worker-timeout:PT10M}") Duration workerTimeout) {
        this.jdbc = jdbc;
        this.notifier = notifier;
        this.workerTimeout = workerTimeout;
    }

    @Scheduled(fixedDelayString = "${notify.check-interval:PT1M}", initialDelayString = "${notify.initial-delay:PT1M}")
    public void scheduledCheck() {
        if (notifier.enabled()) check();
    }

    public synchronized void check() {
        Instant until = Instant.now();
        Timestamp from = Timestamp.from(since);
        Timestamp to = Timestamp.from(until);

        jdbc.query("""
                SELECT run_type, error_message FROM scraping_job
                WHERE status = 'FAILED' AND finished_at > ? AND finished_at <= ? ORDER BY finished_at
                """, (rs, n) -> {
            notifier.send("SCRAPING_FAILED", "Сбор данных: задача %s завершилась ошибкой. %s"
                    .formatted(rs.getString("run_type"), shorten(rs.getString("error_message"))));
            return null;
        }, from, to);

        jdbc.query("""
                SELECT r.id, r.model_key, r.kind, r.status, r.promoted, r.decision_reason, r.error,
                       (r.metrics -> 'summary' -> 'test' ->> 'mae_eur')::numeric AS mae
                FROM model_training_run r
                WHERE r.status IN ('SUCCEEDED', 'FAILED') AND r.kind = 'TRAIN' AND r.finished_at > ? AND r.finished_at <= ?
                ORDER BY r.finished_at
                """, (rs, n) -> {
            String head = "Модель %s, запуск #%d".formatted(rs.getString("model_key"), rs.getLong("id"));
            if ("FAILED".equals(rs.getString("status"))) {
                notifier.send("MODEL_RUN_FAILED", head + " завершился ошибкой. " + shorten(rs.getString("error")));
            } else {
                String mae = rs.getBigDecimal("mae") == null ? "" : " MAE на тесте %s €.".formatted(rs.getBigDecimal("mae").setScale(0, java.math.RoundingMode.HALF_UP));
                notifier.send(rs.getBoolean("promoted") ? "MODEL_PROMOTED" : "MODEL_KEPT",
                        head + (rs.getBoolean("promoted") ? " стал активной моделью." : " не заменил активную модель.") + mae
                                + (rs.getString("decision_reason") == null ? "" : " " + rs.getString("decision_reason")));
            }
            return null;
        }, from, to);

        List<String[]> workers = jdbc.query("SELECT worker, seen_at FROM model_worker_heartbeat",
                (rs, n) -> new String[] {rs.getString("worker"), rs.getTimestamp("seen_at").toInstant().toString()});
        for (String[] worker : workers) {
            boolean offline = Instant.parse(worker[1]).isBefore(until.minus(workerTimeout));
            if (offline && offlineWorkers.add(worker[0])) {
                notifier.send("WORKER_OFFLINE", "Воркер модели %s не отвечает с %s. Переобучение и проверки не выполняются."
                        .formatted(worker[0], worker[1]));
            } else if (!offline && offlineWorkers.remove(worker[0])) {
                notifier.send("WORKER_ONLINE", "Воркер модели %s снова на связи.".formatted(worker[0]));
            }
        }
        since = until;
    }

    private static String shorten(String text) {
        if (text == null || text.isBlank()) return "";
        String line = text.strip().lines().findFirst().orElse("");
        return line.length() > 300 ? line.substring(0, 300) + "…" : line;
    }
}
