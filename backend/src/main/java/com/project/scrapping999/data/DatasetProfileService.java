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
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.ObjectMapper;

/** Версионируемый паспорт основной ML-выборки и сравнение с предыдущим паспортом. */
@Service
public class DatasetProfileService {
    private static final BigDecimal MINIMUM_AREA = new BigDecimal("5");
    private static final BigDecimal MAXIMUM_AREA = new BigDecimal("5000");
    private static final String SOURCE_WHERE = " WHERE is_active=TRUE AND offer_type='SALE'";
    private static final String CLEAN_WHERE = SOURCE_WHERE
            + " AND reuse_review_pending=FALSE AND availability_status='ACTIVE' AND current_price_mdl>0 AND total_area_m2 BETWEEN 5 AND 5000"
            + " AND (rooms IS NULL OR rooms BETWEEN 1 AND 50)";
    private static final String TRAINING_WHERE = "p.is_active=TRUE AND p.offer_type='SALE'"
            + " AND p.reuse_review_pending=FALSE AND p.availability_status='ACTIVE' AND p.current_price_mdl>0"
            + " AND p.source_price_amount>0 AND p.source_currency IS NOT NULL"
            + " AND p.total_area_m2 BETWEEN 5 AND 5000"
            + " AND (p.rooms IS NULL OR p.rooms BETWEEN 1 AND 50)";

    private final JdbcTemplate jdbc;
    private final ContentFingerprintService json;
    private final ObjectMapper objectMapper;

    public DatasetProfileService(JdbcTemplate jdbc, ContentFingerprintService json, ObjectMapper objectMapper) {
        this.jdbc = jdbc;
        this.json = json;
        this.objectMapper = objectMapper;
    }

    @Transactional(isolation = Isolation.REPEATABLE_READ)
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

        Map<String, Object> criteria = new LinkedHashMap<>();
        criteria.put("offerType", "SALE");
        criteria.put("isActive", true);
        criteria.put("availabilityStatus", "ACTIVE");
        criteria.put("excludePendingReuseReview", true);
        criteria.put("target", "ASKING_PRICE_MDL");
        criteria.put("targetSemantics", "Advertised seller asking price; not a transaction price");
        criteria.put("datasetAsOf", generatedAt.toString());
        criteria.put("snapshotSemantics", "Frozen feature and asking-price rows captured when this profile was generated");
        criteria.put("duplicateHandling", "Freeze confident physical-object group keys so later train/test splits can keep each group together; do not silently drop listings");
        Map<String, Object> cleaning = new LinkedHashMap<>();
        cleaning.put("positivePriceRequired", true);
        cleaning.put("minimumAreaM2", MINIMUM_AREA);
        cleaning.put("maximumAreaM2", MAXIMUM_AREA);
        cleaning.put("minimumRooms", 1);
        cleaning.put("maximumRooms", 50);
        cleaning.put("excludeSuspectedUnavailable", true);
        cleaning.put("excludeConfirmedInactive", true);
        cleaning.put("historicalReplayAvailable", false);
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

        Long profileId = jdbc.queryForObject("""
                INSERT INTO dataset_profile (
                    dataset_version, generated_at, criteria, cleaning_rules, source_listings,
                    included_listings, excluded_listings, temporal_from, temporal_to,
                    parser_versions, completeness, distributions, summary, drift, drift_status
                ) VALUES (?, ?, ?::jsonb, ?::jsonb, ?, ?, ?, ?, ?, ?::jsonb, ?::jsonb, ?::jsonb,
                          ?::jsonb, ?::jsonb, ?)
                RETURNING id
                """, Long.class, version, Timestamp.from(generatedAt), json.json(criteria), json.json(cleaning), source,
                included, Math.max(0, source - included), summaryRow.get("temporal_from"), summaryRow.get("temporal_to"),
                json.json(parserVersions), json.json(completeness), json.json(distributions), json.json(summary),
                json.json(drift.details()), drift.status());
        captureExamples(profileId, generatedAt);
        return latest();
    }

    private void captureExamples(long profileId, Instant asOf) {
        jdbc.update("""
                INSERT INTO dataset_profile_listing (
                    dataset_profile_id, listing_id, listing_version_id, source_listing_id, title, physical_object_group_key,
                    target_price_source_amount, target_price_currency, target_asking_price_mdl,
                    exchange_rate_date, observed_at, features, parser_version, normalization_version
                )
                SELECT ?, p.id, p.current_version_id, p.source_listing_id,
                       p.title,
                       CASE WHEN l.object_id IS NOT NULL AND l.match_score >= 0.90 AND o.listing_count > 1
                            THEN 'OBJECT:' || o.object_key
                            WHEN v.lineage_key IS NOT NULL THEN 'LINEAGE:' || v.lineage_key
                            ELSE 'LEGACY_UNKNOWN:' || p.id END,
                       p.source_price_amount, p.source_currency, p.current_price_mdl,
                       p.bnm_rate_date, COALESCE(p.last_scraped_at, p.last_seen_at, ?),
                       jsonb_build_object(
                           'listingVersionId', p.current_version_id, 'lineageKey', v.lineage_key, 'versionOrigin', v.origin,
                           'propertyType', p.property_type, 'propertySubtype', p.property_subtype,
                           'offerType', p.offer_type, 'region', p.region, 'city', p.city,
                           'locality', p.locality, 'district', p.district, 'subdistrict', p.subdistrict,
                           'street', p.street, 'latitude', p.latitude, 'longitude', p.longitude,
                           'locationPrecision', p.location_precision, 'rooms', p.rooms,
                           'bedrooms', p.bedrooms, 'bathrooms', p.bathrooms,
                           'totalAreaM2', p.total_area_m2, 'livingAreaM2', p.living_area_m2,
                           'kitchenAreaM2', p.kitchen_area_m2, 'landAreaM2', p.land_area_m2,
                           'floor', p.floor, 'floorsTotal', p.floors_total,
                           'constructionYear', p.construction_year, 'ceilingHeightM', p.ceiling_height_m,
                           'buildingType', p.building_type, 'housingStock', p.housing_stock,
                           'condition', p.condition_normalized, 'renovationLevel', p.renovation_level,
                           'constructionStage', p.construction_stage, 'moveInReady', p.move_in_ready,
                           'balconyCount', p.balcony_count, 'loggiaCount', p.loggia_count,
                           'waterSupplyType', p.water_supply_type, 'sewerageType', p.sewerage_type,
                           'gasSupply', p.gas_supply, 'heatingType', p.heating_type,
                           'sellerCategory', p.seller_category,
                           'amenityCount', (SELECT count(*) FROM property_listing_amenity a WHERE a.listing_id=p.id),
                           'attributeCount', (SELECT count(*) FROM property_listing_attribute a WHERE a.listing_id=p.id),
                           'derivedFeatures', COALESCE(f.features, '{}'::jsonb),
                           'geoFeatures', COALESCE(g.features, '{}'::jsonb),
                           'geoFeaturesAsOf', g.feature_as_of,
                           'geoMethodVersion', g.method_version,
                           'geoOsmDatasetSha256', g.osm_dataset_sha256,
                           'featuresAsOf', COALESCE(p.last_scraped_at, p.last_seen_at, ?)
                       ), p.parser_version, p.normalization_version
                  FROM property_listing p
                  LEFT JOIN property_listing_version v ON v.id=p.current_version_id
                  LEFT JOIN property_object_listing_link l ON l.listing_id=p.id AND l.match_score >= 0.90
                  LEFT JOIN property_object o ON o.id=l.object_id
                  LEFT JOIN LATERAL (
                      SELECT jsonb_build_object(
                          'observationAgeDays', pf.observation_age_days, 'floorRatio', pf.floor_ratio,
                          'isFirstFloor', pf.is_first_floor, 'isTopFloor', pf.is_top_floor,
                          'areaPerRoom', pf.area_per_room, 'livingAreaShare', pf.living_area_share,
                          'kitchenAreaShare', pf.kitchen_area_share, 'amenityCount', pf.amenity_count,
                          'attributeCount', pf.attribute_count, 'qualityScore', pf.quality_score,
                          'qualityFlags', pf.quality_flags) AS features
                        FROM property_listing_feature pf WHERE pf.listing_id=p.id AND pf.computed_at >= v.observed_at
                       ORDER BY pf.computed_at DESC, pf.feature_version DESC LIMIT 1
                  ) f ON TRUE
                  LEFT JOIN LATERAL (
                      SELECT jsonb_build_object(
                          'comparableCount500m', ge.comparable_count_500m,
                          'comparableCount1km', ge.comparable_count_1km,
                          'comparableCount3km', ge.comparable_count_3km,
                          'medianPricePerM2Mdl500m', ge.median_price_per_m2_500m_mdl,
                          'medianPricePerM2Mdl1km', ge.median_price_per_m2_1km_mdl,
                          'medianPricePerM2Mdl3km', ge.median_price_per_m2_3km_mdl,
                          'comparableCount1km30d', ge.comparable_count_1km_30d,
                          'medianPricePerM2Mdl1km30d', ge.median_price_per_m2_1km_30d_mdl,
                          'comparableCount1km60d', ge.comparable_count_1km_60d,
                          'medianPricePerM2Mdl1km60d', ge.median_price_per_m2_1km_60d_mdl,
                          'comparableCount1km90d', ge.comparable_count_1km_90d,
                          'medianPricePerM2Mdl1km90d', ge.median_price_per_m2_1km_90d_mdl,
                          'weightedMedianPricePerM2Mdl1km', ge.weighted_median_price_per_m2_1km_mdl,
                          'medianComparableAgeDays1km', ge.median_comparable_price_age_days_1km,
                          'similarComparableCount1km', ge.similar_comparable_count_1km,
                          'medianSimilarPricePerM2Mdl1km', ge.median_similar_price_per_m2_1km_mdl,
                          'nearestSchoolM', ge.nearest_school_m,
                          'nearestKindergartenM', ge.nearest_kindergarten_m,
                          'nearestTransportM', ge.nearest_transport_m,
                          'nearestSupermarketM', ge.nearest_supermarket_m,
                          'nearestPharmacyM', ge.nearest_pharmacy_m,
                          'nearestParkM', ge.nearest_park_m,
                          'nearestHealthcareM', ge.nearest_healthcare_m,
                          'schoolCount0To250m', ge.school_count_0_250m,
                          'schoolCount250To500m', ge.school_count_250_500m,
                          'schoolCount500mTo1km', ge.school_count_500m_1km,
                          'kindergartenCount0To250m', ge.kindergarten_count_0_250m,
                          'kindergartenCount250To500m', ge.kindergarten_count_250_500m,
                          'kindergartenCount500mTo1km', ge.kindergarten_count_500m_1km,
                          'transportCount0To250m', ge.transport_count_0_250m,
                          'transportCount250To500m', ge.transport_count_250_500m,
                          'transportCount500mTo1km', ge.transport_count_500m_1km,
                          'supermarketCount0To250m', ge.supermarket_count_0_250m,
                          'supermarketCount250To500m', ge.supermarket_count_250_500m,
                          'supermarketCount500mTo1km', ge.supermarket_count_500m_1km,
                          'pharmacyCount0To250m', ge.pharmacy_count_0_250m,
                          'pharmacyCount250To500m', ge.pharmacy_count_250_500m,
                          'pharmacyCount500mTo1km', ge.pharmacy_count_500m_1km,
                          'parkCount0To250m', ge.park_count_0_250m,
                          'parkCount250To500m', ge.park_count_250_500m,
                          'parkCount500mTo1km', ge.park_count_500m_1km,
                          'healthcareCount0To250m', ge.healthcare_count_0_250m,
                          'healthcareCount250To500m', ge.healthcare_count_250_500m,
                          'healthcareCount500mTo1km', ge.healthcare_count_500m_1km
                      ) AS features, ge.feature_as_of, ge.method_version, ge.osm_dataset_sha256
                        FROM property_model_geo_feature ge
                       WHERE ge.listing_id=p.id AND ge.feature_as_of >= v.observed_at
                         AND ge.feature_as_of <= COALESCE(p.last_scraped_at, p.last_seen_at, ?)
                       ORDER BY ge.feature_as_of DESC LIMIT 1
                  ) g ON TRUE
                 WHERE %s
                ON CONFLICT (dataset_profile_id, listing_id) DO NOTHING
                """.formatted(TRAINING_WHERE), profileId, Timestamp.from(asOf), Timestamp.from(asOf), Timestamp.from(asOf));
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

    public DatasetExamplesPage examples(long profileId, int page, int size, String sort, String direction) {
        if (page < 0) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "page must be zero or greater");
        int boundedSize = Math.max(1, Math.min(size, 200));
        String requestedSort = sort == null || sort.isBlank() ? "observedAt" : sort;
        String sortColumn = switch (requestedSort) {
            case "sourceListingId" -> "source_listing_id";
            case "askingPriceMdl" -> "target_asking_price_mdl";
            case "observedAt" -> "observed_at";
            case "listingId" -> "listing_id";
            default -> throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                    "sort must be sourceListingId, askingPriceMdl, observedAt, or listingId");
        };
        String sortDirection;
        if (direction == null || direction.isBlank() || "desc".equalsIgnoreCase(direction)) sortDirection = "DESC";
        else if ("asc".equalsIgnoreCase(direction)) sortDirection = "ASC";
        else throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "direction must be asc or desc");
        Integer profileExists = jdbc.queryForObject("SELECT count(*) FROM dataset_profile WHERE id=?", Integer.class, profileId);
        if (profileExists == null || profileExists == 0) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Dataset profile not found: " + profileId);
        }
        Long totalValue = jdbc.queryForObject("SELECT count(*) FROM dataset_profile_listing WHERE dataset_profile_id=?",
                Long.class, profileId);
        long total = totalValue == null ? 0L : totalValue;
        long offset = (long) page * boundedSize;
        List<Map<String, Object>> items = jdbc.queryForList("""
                SELECT id, listing_id, listing_version_id, source_listing_id, title, physical_object_group_key,
                       target_price_source_amount, target_price_currency, target_asking_price_mdl,
                       exchange_rate_date, observed_at, features::text AS features,
                       parser_version, normalization_version
                  FROM dataset_profile_listing
                 WHERE dataset_profile_id=?
                """ + " ORDER BY " + sortColumn + " " + sortDirection + " NULLS LAST, id ASC LIMIT ? OFFSET ?",
                profileId, boundedSize, offset);
        for (Map<String, Object> item : items) item.put("features", read((String) item.get("features")));
        return new DatasetExamplesPage(items, page, boundedSize, total,
                (int) Math.ceil((double) total / boundedSize), requestedSort + ":" + sortDirection.toLowerCase());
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
    public record DatasetExamplesPage(List<Map<String, Object>> items, int page, int size,
                                      long totalElements, int totalPages, String sort) { }
    public record DatasetProfile(long id, String datasetVersion, Instant generatedAt, JsonNode criteria,
                                 JsonNode cleaningRules, long sourceListings, long includedListings,
                                 long excludedListings, Instant temporalFrom, Instant temporalTo,
                                 JsonNode parserVersions, JsonNode completeness, JsonNode distributions,
                                 JsonNode summary, JsonNode drift, String driftStatus) { }
}
