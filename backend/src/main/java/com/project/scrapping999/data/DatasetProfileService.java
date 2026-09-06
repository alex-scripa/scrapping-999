package com.project.scrapping999.data;

import com.project.scrapping999.detail.ContentFingerprintService;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.springframework.dao.EmptyResultDataAccessException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.ObjectMapper;

/** Версионируемый паспорт основной ML-выборки и сравнение с предыдущим паспортом. */
@Service
public class DatasetProfileService {
    private static final BigDecimal MINIMUM_AREA = new BigDecimal("5");
    private static final BigDecimal MAXIMUM_AREA = new BigDecimal("5000");
    private static final String SOURCE_WHERE = " WHERE is_active=TRUE AND offer_type='SALE'";
    private static final String CLEAN_WHERE = SOURCE_WHERE
            + " AND current_price_mdl>0 AND total_area_m2 BETWEEN 5 AND 5000"
            + " AND (rooms IS NULL OR rooms BETWEEN 1 AND 50)";

    private final JdbcTemplate jdbc;
    private final ContentFingerprintService json;
    private final ObjectMapper objectMapper;

    public DatasetProfileService(JdbcTemplate jdbc, ContentFingerprintService json, ObjectMapper objectMapper) {
        this.jdbc = jdbc;
        this.json = json;
        this.objectMapper = objectMapper;
    }

    public DatasetProfile generate() {
        Instant generatedAt = Instant.now();
        Map<String, Object> summaryRow = jdbc.queryForMap("""
                SELECT (SELECT count(*) FROM property_listing%s) AS source_listings,
                       count(*) AS included_listings,
                       min(first_seen_at) AS temporal_from,
                       max(last_seen_at) AS temporal_to,
                       (percentile_cont(0.5) WITHIN GROUP (ORDER BY current_price_mdl))::numeric AS median_price_mdl,
                       (percentile_cont(0.5) WITHIN GROUP (ORDER BY total_area_m2))::numeric AS median_area_m2,
                       (percentile_cont(0.5) WITHIN GROUP (ORDER BY current_price_mdl / NULLIF(total_area_m2, 0)))::numeric AS median_price_per_m2_mdl,
                       avg(current_price_mdl) AS average_price_mdl
                  FROM property_listing%s
                """.formatted(SOURCE_WHERE, CLEAN_WHERE));
        long source = number(summaryRow.get("source_listings")).longValue();
        long included = number(summaryRow.get("included_listings")).longValue();

        Map<String, Object> criteria = Map.of("offerType", "SALE", "isActive", true);
        Map<String, Object> cleaning = Map.of(
                "positivePriceRequired", true, "minimumAreaM2", MINIMUM_AREA,
                "maximumAreaM2", MAXIMUM_AREA, "minimumRooms", 1, "maximumRooms", 50);
        Map<String, Object> completeness = completeness(source);
        Map<String, Object> distributions = distributions();
        Map<String, Object> summary = new LinkedHashMap<>();
        summary.put("medianPriceMdl", summaryRow.get("median_price_mdl"));
        summary.put("medianAreaM2", summaryRow.get("median_area_m2"));
        summary.put("medianPricePerM2Mdl", summaryRow.get("median_price_per_m2_mdl"));
        summary.put("averagePriceMdl", summaryRow.get("average_price_mdl"));
        Map<String, Long> parserVersions = groupedCounts("COALESCE(parser_version, 'UNKNOWN')", CLEAN_WHERE);
        DriftProjection drift = drift(included, decimal(summaryRow.get("median_price_mdl")), completeness);
        String version = "sale-active-" + generatedAt.toString().replace(':', '-');

        jdbc.update("""
                INSERT INTO dataset_profile (
                    dataset_version, generated_at, criteria, cleaning_rules, source_listings,
                    included_listings, excluded_listings, temporal_from, temporal_to,
                    parser_versions, completeness, distributions, summary, drift, drift_status
                ) VALUES (?, ?, ?::jsonb, ?::jsonb, ?, ?, ?, ?, ?, ?::jsonb, ?::jsonb, ?::jsonb,
                          ?::jsonb, ?::jsonb, ?)
                """, version, Timestamp.from(generatedAt), json.json(criteria), json.json(cleaning), source,
                included, Math.max(0, source - included), summaryRow.get("temporal_from"), summaryRow.get("temporal_to"),
                json.json(parserVersions), json.json(completeness), json.json(distributions), json.json(summary),
                json.json(drift.details()), drift.status());
        return latest();
    }

    public DatasetProfile latest() {
        try {
            return jdbc.queryForObject("""
                    SELECT id, dataset_version, generated_at, criteria::text, cleaning_rules::text,
                           source_listings, included_listings, excluded_listings, temporal_from, temporal_to,
                           parser_versions::text, completeness::text, distributions::text,
                           summary::text, drift::text, drift_status
                      FROM dataset_profile ORDER BY generated_at DESC, id DESC LIMIT 1
                    """, (rs, rowNum) -> profile(rs));
        } catch (EmptyResultDataAccessException exception) {
            return null;
        }
    }

    public List<DatasetProfile> list(int limit) {
        return jdbc.query("""
                SELECT id, dataset_version, generated_at, criteria::text, cleaning_rules::text,
                       source_listings, included_listings, excluded_listings, temporal_from, temporal_to,
                       parser_versions::text, completeness::text, distributions::text,
                       summary::text, drift::text, drift_status
                  FROM dataset_profile ORDER BY generated_at DESC, id DESC LIMIT ?
                """, (rs, rowNum) -> profile(rs), Math.max(1, Math.min(limit, 100)));
    }

    private DatasetProfile profile(java.sql.ResultSet rs) throws java.sql.SQLException {
        return new DatasetProfile(rs.getLong("id"), rs.getString("dataset_version"),
                rs.getTimestamp("generated_at").toInstant(), read(rs.getString("criteria")),
                read(rs.getString("cleaning_rules")), rs.getLong("source_listings"),
                rs.getLong("included_listings"), rs.getLong("excluded_listings"),
                instant(rs.getObject("temporal_from")), instant(rs.getObject("temporal_to")),
                read(rs.getString("parser_versions")), read(rs.getString("completeness")),
                read(rs.getString("distributions")), read(rs.getString("summary")),
                read(rs.getString("drift")), rs.getString("drift_status"));
    }

    private Map<String, Object> completeness(long total) {
        Map<String, Object> counts = jdbc.queryForMap("""
                SELECT count(current_price_mdl) AS price,
                       count(total_area_m2) AS area,
                       count(rooms) AS rooms,
                       count(bathrooms) AS bathrooms,
                       count(floor) AS floor,
                       count(NULLIF(TRIM(region), '')) AS region,
                       count(NULLIF(TRIM(city), '')) AS city,
                       count(NULLIF(TRIM(district), '')) AS district,
                       count(latitude) FILTER (WHERE longitude IS NOT NULL) AS coordinates,
                       count(NULLIF(TRIM(renovation_level), '')) AS renovation
                  FROM property_listing%s
                """.formatted(SOURCE_WHERE));
        Map<String, Object> result = new LinkedHashMap<>();
        counts.forEach((field, value) -> result.put(field, Map.of(
                "present", number(value).longValue(),
                "coveragePercent", percent(number(value).longValue(), total))));
        return result;
    }

    private Map<String, Object> distributions() {
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("propertyTypes", groupedCounts("property_type", CLEAN_WHERE));
        result.put("regions", groupedCounts("COALESCE(NULLIF(TRIM(region), ''), 'UNKNOWN')", CLEAN_WHERE));
        result.put("rooms", groupedCounts("COALESCE(rooms::text, 'UNKNOWN')", CLEAN_WHERE));
        Map<String, Object> quantileRows = jdbc.queryForMap("""
                SELECT to_jsonb(percentile_cont(ARRAY[0.1,0.25,0.5,0.75,0.9]) WITHIN GROUP (ORDER BY current_price_mdl))::text AS price,
                       to_jsonb(percentile_cont(ARRAY[0.1,0.25,0.5,0.75,0.9]) WITHIN GROUP (ORDER BY total_area_m2))::text AS area,
                       to_jsonb(percentile_cont(ARRAY[0.1,0.25,0.5,0.75,0.9]) WITHIN GROUP (ORDER BY current_price_mdl / NULLIF(total_area_m2,0)))::text AS price_per_m2
                  FROM property_listing%s
                """.formatted(CLEAN_WHERE));
        Map<String, Object> quantiles = new LinkedHashMap<>();
        quantileRows.forEach((field, value) -> quantiles.put(field, decimalArray(String.valueOf(value))));
        result.put("quantiles", quantiles);
        return result;
    }

    private Map<String, Long> groupedCounts(String expression, String where) {
        Map<String, Long> result = new LinkedHashMap<>();
        jdbc.query("SELECT " + expression + " AS key, count(*) AS count FROM property_listing" + where
                        + " GROUP BY 1 ORDER BY count DESC, key LIMIT 100",
                (org.springframework.jdbc.core.RowCallbackHandler) rs -> result.put(rs.getString("key"), rs.getLong("count")));
        return result;
    }

    private DriftProjection drift(long included, BigDecimal medianPrice, Map<String, Object> completeness) {
        Map<String, Object> details = new LinkedHashMap<>();
        try {
            Map<String, Object> previous = jdbc.queryForMap("""
                    SELECT dataset_version, included_listings,
                           (summary->>'medianPriceMdl')::numeric AS median_price_mdl,
                           completeness::text AS completeness
                      FROM dataset_profile ORDER BY generated_at DESC, id DESC LIMIT 1
                    """);
            long previousIncluded = number(previous.get("included_listings")).longValue();
            BigDecimal previousMedian = decimal(previous.get("median_price_mdl"));
            BigDecimal countChange = changePercent(BigDecimal.valueOf(included), BigDecimal.valueOf(previousIncluded));
            BigDecimal priceChange = changePercent(medianPrice, previousMedian);
            details.put("comparisonDatasetVersion", previous.get("dataset_version"));
            details.put("includedListingsChangePercent", countChange);
            details.put("medianPriceChangePercent", priceChange);
            details.put("method", "aggregate-drift-v1");
            double maximum = Math.max(abs(countChange), abs(priceChange));
            String status = maximum >= 20 ? "DRIFT" : maximum >= 10 ? "WARNING" : "STABLE";
            return new DriftProjection(status, details);
        } catch (EmptyResultDataAccessException exception) {
            details.put("method", "aggregate-drift-v1");
            details.put("message", "Первый паспорт: сравнение появится после следующего формирования");
            return new DriftProjection("BASELINE", details);
        }
    }

    private BigDecimal changePercent(BigDecimal current, BigDecimal previous) {
        if (current == null || previous == null || previous.signum() == 0) return null;
        return current.subtract(previous).divide(previous, 6, RoundingMode.HALF_UP)
                .multiply(BigDecimal.valueOf(100)).setScale(3, RoundingMode.HALF_UP);
    }

    private double abs(BigDecimal value) { return value == null ? 0 : value.abs().doubleValue(); }
    private BigDecimal percent(long value, long total) { return total == 0 ? BigDecimal.ZERO : BigDecimal.valueOf(value).multiply(BigDecimal.valueOf(100)).divide(BigDecimal.valueOf(total), 2, RoundingMode.HALF_UP); }
    private Number number(Object value) { return value instanceof Number number ? number : 0; }
    private BigDecimal decimal(Object value) { return value == null ? null : new BigDecimal(value.toString()); }
    private List<BigDecimal> decimalArray(String value) {
        if (value == null || value.isBlank() || "null".equals(value)) return List.of();
        String body = value.trim().replaceFirst("^\\[", "").replaceFirst("\\]$", "");
        if (body.isBlank()) return List.of();
        List<BigDecimal> result = new ArrayList<>();
        for (String item : body.split(",")) result.add(new BigDecimal(item.trim()));
        return result;
    }
    private Instant instant(Object value) {
        if (value instanceof Timestamp timestamp) return timestamp.toInstant();
        if (value instanceof java.time.OffsetDateTime dateTime) return dateTime.toInstant();
        if (value instanceof Instant instant) return instant;
        return null;
    }
    private JsonNode read(String value) {
        if (value == null) return null;
        try { return objectMapper.readTree(value); }
        catch (Exception exception) { throw new IllegalStateException("Invalid dataset profile JSON", exception); }
    }

    private record DriftProjection(String status, Map<String, Object> details) { }
    public record DatasetProfile(long id, String datasetVersion, Instant generatedAt, JsonNode criteria,
                                 JsonNode cleaningRules, long sourceListings, long includedListings,
                                 long excludedListings, Instant temporalFrom, Instant temporalTo,
                                 JsonNode parserVersions, JsonNode completeness, JsonNode distributions,
                                 JsonNode summary, JsonNode drift, String driftStatus) { }
}
