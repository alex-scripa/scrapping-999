package com.project.scrapping999.data;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.ObjectMapper;

/** Read-модель снимков, событий, feature-витрины и физических объектов. */
@Service
public class DataIntelligenceQueryService {
    private final JdbcTemplate jdbc;
    private final ObjectMapper objectMapper;
    private final DatasetProfileService profiles;

    public DataIntelligenceQueryService(JdbcTemplate jdbc, ObjectMapper objectMapper, DatasetProfileService profiles) {
        this.jdbc = jdbc;
        this.objectMapper = objectMapper;
        this.profiles = profiles;
    }

    public IntelligenceOverview overview() {
        Map<String, Object> row = jdbc.queryForMap("""
                SELECT (SELECT count(*) FROM property_listing_snapshot) AS snapshots,
                       (SELECT count(*) FROM property_listing_lifecycle_event) AS lifecycle_events,
                       (SELECT count(*) FROM property_object) AS physical_objects,
                       (SELECT count(*) FROM property_object WHERE listing_count > 1) AS duplicate_groups,
                       (SELECT count(*) FROM property_object_listing_link link
                         JOIN property_object object ON object.id=link.object_id
                        WHERE object.listing_count > 1) AS listings_in_duplicate_groups,
                       (SELECT count(*) FROM property_listing_feature WHERE feature_version=?) AS feature_rows,
                       (SELECT avg(quality_score) FROM property_listing_feature WHERE feature_version=?) AS average_quality_score,
                       (SELECT count(*) FROM property_geo_enrichment) AS geo_rows,
                       (SELECT count(*) FROM property_geo_enrichment WHERE spatial_cluster_id IS NOT NULL) AS clustered_geo_rows
                """, DerivedFeatureService.FEATURE_VERSION, DerivedFeatureService.FEATURE_VERSION);
        return new IntelligenceOverview(number(row, "snapshots"), number(row, "lifecycle_events"),
                number(row, "physical_objects"), number(row, "duplicate_groups"),
                number(row, "listings_in_duplicate_groups"), number(row, "feature_rows"),
                decimal(row.get("average_quality_score")), number(row, "geo_rows"),
                number(row, "clustered_geo_rows"), profiles.latest());
    }

    public List<ListingSnapshot> snapshots(long listingId) {
        return jdbc.query("""
                SELECT id, content_fingerprint, captured_at, last_observed_at, change_types::text,
                       title, offer_type, current_price_mdl, is_active, typed_features::text,
                       raw_attributes::text, raw_amenities::text, raw_location::text,
                       parser_version, normalization_version
                  FROM property_listing_snapshot WHERE listing_id=? ORDER BY captured_at, id
                """, (rs, rowNum) -> new ListingSnapshot(rs.getLong("id"), rs.getString("content_fingerprint"),
                rs.getTimestamp("captured_at").toInstant(), rs.getTimestamp("last_observed_at").toInstant(),
                read(rs.getString("change_types")), rs.getString("title"), rs.getString("offer_type"),
                rs.getBigDecimal("current_price_mdl"), rs.getBoolean("is_active"),
                read(rs.getString("typed_features")), read(rs.getString("raw_attributes")),
                read(rs.getString("raw_amenities")), read(rs.getString("raw_location")),
                rs.getString("parser_version"), rs.getString("normalization_version")), listingId);
    }

    public List<LifecycleEvent> lifecycle(long listingId) {
        return jdbc.query("""
                SELECT id, event_type, occurred_at, previous_state::text, new_state::text, details::text
                  FROM property_listing_lifecycle_event WHERE listing_id=? ORDER BY occurred_at, id
                """, (rs, rowNum) -> new LifecycleEvent(rs.getLong("id"), rs.getString("event_type"),
                rs.getTimestamp("occurred_at").toInstant(), read(rs.getString("previous_state")),
                read(rs.getString("new_state")), read(rs.getString("details"))), listingId);
    }

    public Map<String, Object> objectForListing(long listingId) {
        List<Map<String, Object>> rows = jdbc.queryForList("""
                SELECT object.id, object.object_key, object.property_type, object.representative_listing_id,
                       object.centroid_latitude, object.centroid_longitude, object.listing_count,
                       object.confidence, object.algorithm_version, link.match_score, link.match_method,
                       link.match_reasons::text
                  FROM property_object_listing_link link
                  JOIN property_object object ON object.id=link.object_id
                 WHERE link.listing_id=? AND EXISTS (SELECT 1 FROM property_listing p WHERE p.id=link.listing_id AND p.reuse_review_pending=FALSE)
                """, listingId);
        if (rows.isEmpty()) return Map.of();
        Map<String, Object> result = new LinkedHashMap<>(rows.get(0));
        long objectId = ((Number) result.get("id")).longValue();
        result.put("match_reasons", read(String.valueOf(result.get("match_reasons"))));
        result.put("listings", jdbc.queryForList("""
                SELECT pl.id, pl.source_listing_id, pl.title, pl.current_price_mdl, pl.total_area_m2,
                       pl.is_active, link.match_score, link.match_method
                  FROM property_object_listing_link link
                  JOIN property_listing pl ON pl.id=link.listing_id
                 WHERE link.object_id=? AND pl.reuse_review_pending=FALSE ORDER BY pl.id
                """, objectId));
        return result;
    }

    public List<Map<String, Object>> duplicateGroups(int limit) {
        return jdbc.query("""
                SELECT object.id, object.object_key, object.property_type, object.listing_count,
                       object.confidence, object.centroid_latitude, object.centroid_longitude,
                       jsonb_agg(jsonb_build_object(
                           'id', pl.id, 'sourceListingId', pl.source_listing_id, 'title', pl.title,
                           'priceMdl', pl.current_price_mdl, 'areaM2', pl.total_area_m2,
                           'matchScore', link.match_score
                       ) ORDER BY pl.id)::text AS listings
                  FROM property_object object
                  JOIN property_object_listing_link link ON link.object_id=object.id
                  JOIN property_listing pl ON pl.id=link.listing_id
                 WHERE object.listing_count > 1
                 GROUP BY object.id
                 ORDER BY object.listing_count DESC, object.confidence DESC
                 LIMIT ?
                """, (rs, rowNum) -> {
            Map<String, Object> row = new LinkedHashMap<>();
            row.put("id", rs.getLong("id"));
            row.put("objectKey", rs.getString("object_key"));
            row.put("propertyType", rs.getString("property_type"));
            row.put("listingCount", rs.getLong("listing_count"));
            row.put("confidence", rs.getBigDecimal("confidence"));
            row.put("centroidLatitude", rs.getBigDecimal("centroid_latitude"));
            row.put("centroidLongitude", rs.getBigDecimal("centroid_longitude"));
            row.put("listings", read(rs.getString("listings")));
            return row;
        }, Math.max(1, Math.min(limit, 200)));
    }

    private long number(Map<String, Object> row, String key) { return ((Number) row.get(key)).longValue(); }
    private BigDecimal decimal(Object value) { return value == null ? null : new BigDecimal(value.toString()); }
    private JsonNode read(String value) {
        if (value == null || "null".equals(value)) return null;
        try { return objectMapper.readTree(value); }
        catch (Exception exception) { throw new IllegalStateException("Invalid data intelligence JSON", exception); }
    }

    public record IntelligenceOverview(long snapshots, long lifecycleEvents, long physicalObjects,
                                       long duplicateGroups, long listingsInDuplicateGroups,
                                       long featureRows, BigDecimal averageQualityScore, long geoRows,
                                       long clusteredGeoRows, DatasetProfileService.DatasetProfile latestDatasetProfile) { }
    public record ListingSnapshot(long id, String contentFingerprint, Instant capturedAt, Instant lastObservedAt,
                                  JsonNode changeTypes, String title, String offerType, BigDecimal currentPriceMdl,
                                  boolean active, JsonNode typedFeatures, JsonNode rawAttributes,
                                  JsonNode rawAmenities, JsonNode rawLocation, String parserVersion,
                                  String normalizationVersion) { }
    public record LifecycleEvent(long id, String eventType, Instant occurredAt, JsonNode previousState,
                                 JsonNode newState, JsonNode details) { }
}
