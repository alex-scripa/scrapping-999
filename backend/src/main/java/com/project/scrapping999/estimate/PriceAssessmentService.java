package com.project.scrapping999.estimate;

import com.project.scrapping999.model.ModelSegment;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;
import tools.jackson.databind.JsonNode;

/**
 * Keeps a model assessment for every active listing of a modelled segment, newest listings first, and re-assesses a
 * listing when its price or the active model changes. The stored verdicts feed the list of listings priced well
 * below the market. Work is done in bounded passes so the estimation service is never flooded.
 */
@Service
public class PriceAssessmentService {
    private static final Logger log = LoggerFactory.getLogger(PriceAssessmentService.class);

    private final JdbcTemplate jdbc;
    private final PredictorClient predictor;
    private final boolean enabled;
    private final int batchSize;

    public PriceAssessmentService(JdbcTemplate jdbc, PredictorClient predictor,
                                  @Value("${estimate.assess.enabled:true}") boolean enabled,
                                  @Value("${estimate.assess.batch-size:1500}") int batchSize) {
        this.jdbc = jdbc;
        this.predictor = predictor;
        this.enabled = enabled;
        this.batchSize = batchSize;
    }

    @Scheduled(initialDelayString = "${estimate.assess.initial-delay:PT2M}", fixedDelayString = "${estimate.assess.interval:PT1M}")
    public void scheduledPass() {
        if (!enabled) return;
        try {
            int done = assessPending(batchSize);
            if (done > 0) log.info("Assessed {} listings", done);
        } catch (RuntimeException exception) {
            log.warn("Price assessment pass stopped: {}", exception.getMessage());
        }
    }

    /** Assesses up to {@code limit} listings that have no current assessment; returns how many were stored. */
    public int assessPending(int limit) {
        int stored = 0;
        // Listings whose price became implausible (typing errors such as 149 € for a flat) are not assessed.
        for (ModelSegment segment : ModelSegment.ALL) {
            jdbc.update("""
                    DELETE FROM listing_price_assessment a USING property_listing p
                    """ + ModelSegment.PRICE_JOINS + """
                     WHERE a.listing_id = p.id AND a.model_key = ? AND NOT %s
                    """.formatted(segment.plausibleSql()), segment.key());
        }
        for (ModelSegment segment : ModelSegment.ALL) {
            List<Long> champion = jdbc.queryForList(
                    "SELECT id FROM model_training_run WHERE model_key = ? AND promoted", Long.class, segment.key());
            if (champion.isEmpty()) continue;
            List<Map<String, Object>> rows = jdbc.queryForList("""
                    SELECT p.id, %s AS asking_eur,
                    """.formatted(ModelSegment.PRICE_EUR) + EstimateService.FEATURES_SQL + """
                      FROM property_listing p
                    """ + ModelSegment.PRICE_JOINS + """
                      LEFT JOIN LATERAL (
                        SELECT typed_features FROM property_listing_snapshot
                         WHERE listing_id = p.id ORDER BY captured_at DESC, id DESC LIMIT 1
                      ) snap ON TRUE
                      LEFT JOIN listing_price_assessment a ON a.listing_id = p.id
                     WHERE p.source = 'SOURCE_999_MD' AND p.is_active AND p.parse_status = 'PARSED'
                       AND p.property_type = ? AND p.offer_type = ? AND p.total_area_m2 > 0
                       AND %s
                       AND (a.listing_id IS NULL OR a.run_id <> ? OR a.asking_eur IS DISTINCT FROM round(%s, 2))
                     ORDER BY p.first_seen_at DESC, p.id DESC
                     LIMIT ?
                    """.formatted(segment.plausibleSql(), ModelSegment.PRICE_EUR),
                    segment.propertyType(), segment.offerType(), champion.getFirst(), Math.max(0, limit - stored));
            for (Map<String, Object> row : rows) {
                if (assess(segment, row)) stored++;
            }
            if (stored >= limit) break;
        }
        return stored;
    }

    private boolean assess(ModelSegment segment, Map<String, Object> row) {
        long listingId = ((Number) row.get("id")).longValue();
        BigDecimal asking = (BigDecimal) row.get("asking_eur");
        Map<String, Object> features = new LinkedHashMap<>();
        for (String name : EstimateService.FEATURE_NAMES) features.put(name, row.get(name));
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("segment", segment.key());
        body.put("features", features);
        body.put("listing_id", listingId);
        body.put("asking_price_eur", asking);
        JsonNode r;
        try {
            r = predictor.predict(body);
        } catch (ResponseStatusException exception) {
            if (exception.getStatusCode().value() == 400) return false; // listing the model cannot read; try again on change
            throw exception; // the service is down: stop this pass
        }
        double estimate = r.path("estimate_eur").asDouble();
        if (!(estimate > 0)) return false;
        Double share = r.path("share_cheaper_pct").isNumber() ? r.path("share_cheaper_pct").asDouble() : null;
        String confidence = r.path("confidence").asText();
        PriceVerdict.Result verdict = PriceVerdict.judge(asking.doubleValue(), estimate, share,
                EstimateService.reliable(confidence, r.path("above_top_band").asBoolean()));
        jdbc.update("""
                INSERT INTO listing_price_assessment (listing_id, model_key, run_id, asking_eur, estimate_eur, low_eur, high_eur,
                    confidence, share_cheaper_pct, comparables, verdict, diff_pct, signals_agree, assessed_at)
                VALUES (?, ?, ?, round(?::numeric, 2), round(?::numeric, 2), round(?::numeric, 2), round(?::numeric, 2), ?, round(?::numeric, 2), ?, ?, round(?::numeric, 2), ?, now())
                ON CONFLICT (listing_id) DO UPDATE SET model_key = EXCLUDED.model_key, run_id = EXCLUDED.run_id,
                    asking_eur = EXCLUDED.asking_eur, estimate_eur = EXCLUDED.estimate_eur, low_eur = EXCLUDED.low_eur,
                    high_eur = EXCLUDED.high_eur, confidence = EXCLUDED.confidence,
                    share_cheaper_pct = EXCLUDED.share_cheaper_pct, comparables = EXCLUDED.comparables,
                    verdict = EXCLUDED.verdict, diff_pct = EXCLUDED.diff_pct, signals_agree = EXCLUDED.signals_agree,
                    assessed_at = now()
                """, listingId, segment.key(), r.path("run_id").asLong(), asking, estimate, r.path("low_eur").asDouble(),
                r.path("high_eur").asDouble(), confidence, share, r.path("comparables").size(), verdict.level().name(),
                Math.max(-999999, Math.min(999999, verdict.diffPct())), verdict.signalsAgree());
        return true;
    }

    // ---- the list of listings priced below the market ----

    public record Bargain(long listingId, String url, String title, String city, String district, BigDecimal totalAreaM2,
                          Integer rooms, String condition, BigDecimal askingEur, BigDecimal estimateEur, BigDecimal diffPct,
                          BigDecimal shareCheaperPct, int comparables, String confidence, String verdict,
                          Instant firstSeenAt, Instant assessedAt) { }

    public record BargainPage(String segment, String sort, String direction, int page, int size, long total,
                              Map<String, Long> coverage, List<Bargain> items) { }

    /** Sortable columns: request key → SQL expression. Empty values stay last in both directions. */
    private static final Map<String, String> SORTS = Map.of(
            "diff", "a.diff_pct", "asking", "a.asking_eur", "estimate", "a.estimate_eur", "area", "p.total_area_m2",
            "share", "a.share_cheaper_pct", "firstSeen", "p.first_seen_at", "district", "NULLIF(p.district, '')");
    private static final Set<String> LEVELS = Set.of("MUCH_BELOW", "BELOW");

    public BargainPage bargains(String segmentKey, String level, String sort, String direction, int page, int size) {
        ModelSegment segment = ModelSegment.of(segmentKey);
        String sortKey = SORTS.containsKey(sort) ? sort : "diff";
        String dir = "desc".equalsIgnoreCase(direction) ? "DESC" : "ASC";
        int pageSize = Math.max(1, Math.min(100, size));
        int pageNo = Math.max(0, page);
        List<String> levels = level == null || level.isBlank() || "MUCH_BELOW".equals(level)
                ? List.of("MUCH_BELOW") : LEVELS.contains(level) ? List.of("MUCH_BELOW", level) : List.of("MUCH_BELOW");
        String where = """
                  FROM listing_price_assessment a
                  JOIN property_listing p ON p.id = a.listing_id
                 WHERE a.model_key = ? AND p.is_active AND a.verdict IN (%s)
                """.formatted(String.join(",", levels.stream().map(l -> "'" + l + "'").toList()));
        long total = jdbc.queryForObject("SELECT count(*) " + where, Long.class, segment.key());
        List<Bargain> items = jdbc.query("""
                SELECT a.listing_id, p.canonical_url, p.title, p.city, p.district, p.total_area_m2, p.rooms,
                       COALESCE(NULLIF(p.renovation_level, ''), NULLIF(p.condition_raw, '')) AS condition,
                       a.asking_eur, a.estimate_eur, a.diff_pct, a.share_cheaper_pct, a.comparables, a.confidence,
                       a.verdict, p.first_seen_at, a.assessed_at
                """ + where + """
                 ORDER BY %s %s NULLS LAST, a.listing_id
                 LIMIT ? OFFSET ?
                """.formatted(SORTS.get(sortKey), dir), (rs, n) -> new Bargain(rs.getLong("listing_id"),
                rs.getString("canonical_url"), rs.getString("title"), rs.getString("city"), rs.getString("district"),
                rs.getBigDecimal("total_area_m2"), (Integer) rs.getObject("rooms"), rs.getString("condition"),
                rs.getBigDecimal("asking_eur"), rs.getBigDecimal("estimate_eur"), rs.getBigDecimal("diff_pct"),
                rs.getBigDecimal("share_cheaper_pct"), rs.getInt("comparables"), rs.getString("confidence"),
                rs.getString("verdict"), rs.getTimestamp("first_seen_at").toInstant(),
                rs.getTimestamp("assessed_at").toInstant()), segment.key(), pageSize, pageNo * pageSize);
        Map<String, Long> coverage = jdbc.queryForObject("""
                SELECT (SELECT count(*) FROM property_listing p WHERE p.is_active AND p.property_type = ? AND p.offer_type = ?) AS active,
                       (SELECT count(*) FROM listing_price_assessment a JOIN property_listing p ON p.id = a.listing_id
                         WHERE a.model_key = ? AND p.is_active) AS assessed
                """, (rs, n) -> Map.of("active", rs.getLong("active"), "assessed", rs.getLong("assessed")),
                segment.propertyType(), segment.offerType(), segment.key());
        return new BargainPage(segment.key(), sortKey, dir.toLowerCase(), pageNo, pageSize, total, coverage, items);
    }
}
