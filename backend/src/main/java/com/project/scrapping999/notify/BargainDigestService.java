package com.project.scrapping999.notify;

import com.project.scrapping999.model.ModelSegment;
import java.math.RoundingMode;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;

/**
 * Once a day sends the listings that appeared since the previous digest and are priced well below the market with
 * both signals agreeing (verdict MUCH_BELOW). Sends nothing when no channel is configured or nothing new was found.
 */
@Service
public class BargainDigestService {
    static final String KIND = "BARGAIN_DIGEST";

    private final JdbcTemplate jdbc;
    private final Notifier notifier;
    private final String siteUrl;
    private final int limit;

    public BargainDigestService(JdbcTemplate jdbc, Notifier notifier,
                                @Value("${notify.site-url:http://localhost:5173}") String siteUrl,
                                @Value("${notify.digest.limit:10}") int limit) {
        this.jdbc = jdbc;
        this.notifier = notifier;
        this.siteUrl = siteUrl.replaceAll("/+$", "");
        this.limit = limit;
    }

    @Scheduled(cron = "${notify.digest.cron:0 0 9 * * *}", zone = "Europe/Chisinau")
    public void scheduledDigest() {
        if (notifier.enabled()) send(Instant.now());
    }

    /** Returns the message that was sent, or null when there was nothing new. */
    public synchronized String send(Instant until) {
        List<Timestamp> state = jdbc.queryForList("SELECT sent_until FROM notification_digest_state WHERE kind = ?", Timestamp.class, KIND);
        // The first digest covers the last day only.
        Instant since = state.isEmpty() ? until.minusSeconds(86_400) : state.getFirst().toInstant();
        List<String> lines = new ArrayList<>();
        long[] total = {0};
        for (ModelSegment segment : ModelSegment.ALL) {
            List<String> found = jdbc.query("""
                    SELECT p.title, p.district, p.city, a.asking_eur, a.estimate_eur, a.diff_pct, p.canonical_url,
                           count(*) OVER () AS total
                      FROM listing_price_assessment a
                      JOIN property_listing p ON p.id = a.listing_id
                     WHERE a.model_key = ? AND a.verdict = 'MUCH_BELOW' AND p.is_active
                       AND p.first_seen_at > ? AND p.first_seen_at <= ?
                     ORDER BY a.diff_pct, p.id
                     LIMIT ?
                    """, (rs, n) -> {
                total[0] += n == 0 ? rs.getLong("total") : 0;
                String place = rs.getString("district") != null ? rs.getString("district") : rs.getString("city");
                return "• %s%s — %s %s вместо ~%s (%s%%)\n  %s".formatted(rs.getString("title"),
                        place == null ? "" : ", " + place, rs.getBigDecimal("asking_eur").setScale(0, RoundingMode.HALF_UP),
                        segment.priceUnit(), rs.getBigDecimal("estimate_eur").setScale(0, RoundingMode.HALF_UP),
                        rs.getBigDecimal("diff_pct").setScale(0, RoundingMode.HALF_UP), rs.getString("canonical_url"));
            }, segment.key(), Timestamp.from(since), Timestamp.from(until), limit);
            if (!found.isEmpty()) {
                lines.add(segment.label() + ":");
                lines.addAll(found);
            }
        }
        jdbc.update("""
                INSERT INTO notification_digest_state (kind, sent_until) VALUES (?, ?)
                ON CONFLICT (kind) DO UPDATE SET sent_until = EXCLUDED.sent_until
                """, KIND, Timestamp.from(until));
        if (lines.isEmpty()) return null;
        String text = "Заметно ниже рынка, новые за сутки: %d\n\n%s\n\nВсе: %s/bargains"
                .formatted(total[0], String.join("\n", lines), siteUrl);
        notifier.send(KIND, text);
        return text;
    }
}
