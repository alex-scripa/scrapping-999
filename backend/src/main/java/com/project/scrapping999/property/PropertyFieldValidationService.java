package com.project.scrapping999.property;

import com.project.scrapping999.detail.PropertyNormalizer;
import com.project.scrapping999.detail.RawPropertyAttribute;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.ObjectMapper;
import java.sql.ResultSet;
import java.sql.Timestamp;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** Validates and safely backfills typed fields from the already persisted raw_attributes JSON. */
@Service
public class PropertyFieldValidationService {
    private static final List<String> TYPED_FIELDS = List.of(
            "rooms", "bedrooms", "bathrooms", "total_area_m2", "living_area_m2", "kitchen_area_m2",
            "land_area_m2", "land_area_are", "floor", "floors_total", "construction_year", "ceiling_height_m",
            "attic_area_m2", "housing_stock", "building_type", "developer", "layout_type", "condition_raw",
            "condition_normalized", "renovation_level", "construction_stage", "published_at", "source_updated_at", "move_in_ready", "balcony_count",
            "loggia_count", "water_supply_type", "sewerage_type", "gas_supply", "heating_type", "seller_category");

    private final JdbcTemplate jdbc;
    private final ObjectMapper objectMapper;
    private final PropertyNormalizer normalizer;

    public PropertyFieldValidationService(JdbcTemplate jdbc, ObjectMapper objectMapper, PropertyNormalizer normalizer) {
        this.jdbc = jdbc;
        this.objectMapper = objectMapper;
        this.normalizer = normalizer;
    }

    public ValidationReport validate(int issueLimit) {
        return scan(false, Math.max(0, Math.min(issueLimit, 1000)));
    }

    @Transactional
    public ValidationReport backfill(int issueLimit) {
        return scan(true, Math.max(0, Math.min(issueLimit, 1000)));
    }

    private ValidationReport scan(boolean apply, int issueLimit) {
        Map<String, MutableFieldStats> stats = new TreeMap<>();
        TYPED_FIELDS.forEach(field -> stats.put(field, new MutableFieldStats()));
        List<ListingFieldIssue> issues = new ArrayList<>();
        int[] listingsScanned = {0};
        int[] listingsWithMissing = {0};
        int[] missingValues = {0};
        int[] mismatchValues = {0};
        String sql = "SELECT id, source_listing_id, raw_attributes::text, " + String.join(", ", TYPED_FIELDS)
                + " FROM property_listing ORDER BY id";
        jdbc.query(sql, (ResultSet rs) -> {
            listingsScanned[0]++;
            long listingId = rs.getLong("id");
            String sourceId = rs.getString("source_listing_id");
            List<RawPropertyAttribute> attributes = readAttributes(rs.getString("raw_attributes"));
            Map<String, Object> mapped = normalizer.mapFields(attributes);
            Map<String, String> missing = new LinkedHashMap<>();
            Map<String, String> mismatches = new LinkedHashMap<>();
            for (Map.Entry<String, Object> entry : mapped.entrySet()) {
                String field = entry.getKey();
                if (!TYPED_FIELDS.contains(field) || entry.getValue() == null) continue;
                MutableFieldStats fieldStats = stats.get(field);
                fieldStats.rawPresent++;
                Object existing = rs.getObject(field);
                if (existing == null) {
                    fieldStats.missing++;
                    missingValues[0]++;
                    missing.put(field, String.valueOf(entry.getValue()));
                    if (apply) {
                        int updated = jdbc.update("UPDATE property_listing SET " + field + "=? WHERE id=? AND " + field + " IS NULL",
                                jdbcValue(entry.getValue()), listingId);
                        if (updated == 1) fieldStats.backfilled++;
                    }
                } else if (same(existing, entry.getValue())) {
                    fieldStats.equal++;
                } else {
                    fieldStats.mismatches++;
                    mismatchValues[0]++;
                    mismatches.put(field, "raw=" + entry.getValue() + "; db=" + existing);
                }
                if (existing != null) fieldStats.dbPresent++;
            }
            if (!missing.isEmpty()) {
                listingsWithMissing[0]++;
                if (issues.size() < issueLimit) issues.add(new ListingFieldIssue(sourceId, missing, mismatches));
            } else if (!mismatches.isEmpty() && issues.size() < issueLimit) {
                issues.add(new ListingFieldIssue(sourceId, Map.of(), mismatches));
            }
        });
        Map<String, FieldValidation> fieldReport = new LinkedHashMap<>();
        stats.forEach((field, value) -> fieldReport.put(field, value.freeze()));
        return new ValidationReport(apply, listingsScanned[0], listingsWithMissing[0], missingValues[0], mismatchValues[0], fieldReport, issues);
    }

    private List<RawPropertyAttribute> readAttributes(String json) {
        List<RawPropertyAttribute> attributes = new ArrayList<>();
        if (json == null || json.isBlank()) return attributes;
        try {
            JsonNode root = objectMapper.readTree(json);
            if (!root.isArray()) return attributes;
            for (JsonNode node : root) {
                String label = node.path("label").asText("").trim();
                String value = node.path("value").asText("").trim();
                if (!label.isBlank() && !value.isBlank()) attributes.add(new RawPropertyAttribute(label, value));
            }
            return attributes;
        } catch (Exception exception) {
            throw new IllegalStateException("Invalid property_listing.raw_attributes JSON", exception);
        }
    }

    private boolean same(Object existing, Object mapped) {
        Instant existingInstant = toInstant(existing);
        Instant mappedInstant = toInstant(mapped);
        if (existingInstant != null || mappedInstant != null) return Objects.equals(existingInstant, mappedInstant);
        if (existing instanceof Number && mapped instanceof Number) {
            try { return new java.math.BigDecimal(existing.toString()).compareTo(new java.math.BigDecimal(mapped.toString())) == 0; }
            catch (NumberFormatException ignored) { return false; }
        }
        return Objects.equals(String.valueOf(existing).trim(), String.valueOf(mapped).trim());
    }

    private Object jdbcValue(Object value) {
        Instant instant = toInstant(value);
        return instant == null ? value : Timestamp.from(instant);
    }

    private Instant toInstant(Object value) {
        if (value instanceof Instant instant) return instant;
        if (value instanceof Timestamp timestamp) return timestamp.toInstant();
        if (value instanceof OffsetDateTime dateTime) return dateTime.toInstant();
        return null;
    }

    public record ValidationReport(boolean applied, int listingsScanned, int listingsWithMissingFields,
                                   int missingFieldValues, int mismatchedFieldValues,
                                   Map<String, FieldValidation> fields, List<ListingFieldIssue> issues) { }

    public record FieldValidation(long rawPresent, long dbPresent, long equal, long missing,
                                  long mismatches, long backfilled) { }

    public record ListingFieldIssue(String sourceListingId, Map<String, String> missing,
                                    Map<String, String> mismatches) { }

    private static final class MutableFieldStats {
        long rawPresent;
        long dbPresent;
        long equal;
        long missing;
        long mismatches;
        long backfilled;

        FieldValidation freeze() { return new FieldValidation(rawPresent, dbPresent, equal, missing, mismatches, backfilled); }
    }
}
