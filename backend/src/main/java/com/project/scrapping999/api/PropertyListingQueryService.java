package com.project.scrapping999.api;

import com.project.scrapping999.domain.OfferType;
import com.project.scrapping999.domain.PropertyCategory;
import java.math.BigDecimal;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.ObjectMapper;

/** Read-only query facade used by the future UI. All SQL columns and sort expressions are allow-listed. */
@Service
public class PropertyListingQueryService {
    private static final int MAX_PAGE_SIZE = 100;
    private static final String CHISINAU_MUNICIPALITY = "Кишинёв мун.";
    private static final String CHISINAU_CITY = "Кишинёв";
    private static final String SUMMARY_COLUMNS = """
            pl.id, pl.source, pl.source_listing_id, pl.canonical_url, pl.property_type, pl.property_subtype,
            pl.offer_type, pl.title, pl.source_price_amount, pl.source_currency, pl.current_price_mdl,
            pl.region, pl.city, pl.district, pl.rooms, pl.total_area_m2, pl.floor, pl.floors_total,
            pl.renovation_level, pl.condition_normalized, pl.is_active, pl.first_seen_at, pl.last_seen_at,
            pl.last_scraped_at
            """;
    private static final String DETAIL_COLUMNS = """
            pl.id, pl.source, pl.source_listing_id, pl.canonical_url, pl.property_type, pl.property_subtype,
            pl.offer_type, pl.title, pl.source_price_amount, pl.source_currency, pl.current_price_mdl,
            pl.bnm_exchange_rate, pl.bnm_rate_date, pl.description_sanitized, pl.description_language,
            pl.published_at, pl.source_updated_at, pl.first_seen_at, pl.last_seen_at, pl.last_scraped_at,
            pl.is_active, pl.inactive_at, pl.missed_successful_runs, pl.content_fingerprint,
            pl.parser_version, pl.normalization_version, pl.parse_status, pl.validation_errors,
            pl.country, pl.region, pl.city, pl.locality, pl.district, pl.subdistrict, pl.street,
            pl.street_number, pl.address_raw, pl.latitude, pl.longitude, pl.location_precision,
            pl.location_source, pl.address_normalization_confidence, pl.location_confidence,
            pl.rooms, pl.bedrooms, pl.bathrooms, pl.total_area_m2, pl.living_area_m2, pl.kitchen_area_m2,
            pl.land_area_m2, pl.land_area_are, pl.floor, pl.floors_total, pl.construction_year,
            pl.ceiling_height_m, pl.attic_area_m2, pl.housing_stock, pl.building_type, pl.developer,
            pl.layout_type, pl.condition_raw, pl.condition_normalized, pl.renovation_level,
            pl.construction_stage, pl.move_in_ready, pl.balcony_count, pl.loggia_count,
            pl.water_supply_type, pl.sewerage_type, pl.gas_supply, pl.heating_type, pl.seller_category,
            pl.created_at, pl.updated_at, pl.current_version_id, pl.reuse_review_pending, pl.current_version_id, pl.reuse_review_pending,
            psl.sale_price, psl.currency AS sale_currency, psl.price_mdl AS sale_price_mdl,
            psl.price_eur AS sale_price_eur, psl.price_per_m2 AS sale_price_per_m2,
            prl.rent_amount, prl.currency AS rent_currency, prl.rent_amount_mdl,
            prl.rent_amount_eur, prl.rent_per_m2, prl.rental_period_type
            """;

    private final JdbcTemplate jdbc;
    private final ObjectMapper objectMapper;

    public PropertyListingQueryService(JdbcTemplate jdbc, ObjectMapper objectMapper) {
        this.jdbc = jdbc;
        this.objectMapper = objectMapper;
    }

    public SearchPage search(SearchCriteria criteria) {
        validate(criteria);
        QueryParts parts = where(criteria);
        long total = jdbc.queryForObject("SELECT count(*) FROM property_listing pl" + parts.where(), Long.class,
                parts.parameters().toArray());
        String sql = "SELECT " + SUMMARY_COLUMNS + " FROM property_listing pl" + parts.where()
                + " ORDER BY " + sortExpression(criteria.sort()) + " LIMIT ? OFFSET ?";
        List<Object> pageParameters = new ArrayList<>(parts.parameters());
        pageParameters.add(criteria.size());
        pageParameters.add((long) criteria.page() * criteria.size());
        List<ListingSummary> items = jdbc.query(sql, pageParameters.toArray(), (rs, rowNum) -> summary(rs));
        int totalPages = total == 0 ? 0 : (int) ((total + criteria.size() - 1) / criteria.size());
        return new SearchPage(items, criteria.page(), criteria.size(), total, totalPages, criteria.sort());
    }

    public Map<String, Object> detail(long id) {
        List<Map<String, Object>> rows = jdbc.queryForList("SELECT " + DETAIL_COLUMNS
                + " FROM property_listing pl LEFT JOIN property_sale_listing psl ON psl.listing_id=pl.id"
                + " LEFT JOIN property_rental_listing prl ON prl.listing_id=pl.id WHERE pl.id=?", id);
        if (rows.isEmpty()) throw new ListingNotFoundException(id);
        return rows.get(0);
    }

    public List<PriceHistoryPoint> priceHistory(long id) {
        ensureExists(id);
        return jdbc.query("""
                SELECT id, amount, currency, amount_mdl, amount_eur, price_basis, exchange_rate,
                       exchange_rate_date, exchange_rate_source, valid_from, valid_to, observed_at
                  FROM property_price_history
                 WHERE listing_id=? AND listing_version_id IN (
                     SELECT v.id FROM property_listing_version v JOIN property_listing p ON p.id=v.listing_id
                     JOIN property_listing_version current ON current.id=p.current_version_id
                     WHERE v.lineage_key=current.lineage_key AND v.review_status IN ('CLEAR','SAME','DIFFERENT')
                       AND p.reuse_review_pending=FALSE)
                 ORDER BY valid_from ASC, id ASC
                """, (rs, rowNum) -> new PriceHistoryPoint(
                rs.getLong("id"), rs.getBigDecimal("amount"), rs.getString("currency"), rs.getBigDecimal("amount_mdl"),
                rs.getBigDecimal("amount_eur"), rs.getString("price_basis"), rs.getBigDecimal("exchange_rate"),
                rs.getObject("exchange_rate_date", java.time.LocalDate.class), instant(rs.getObject("valid_from")),
                instant(rs.getObject("valid_to")), instant(rs.getObject("observed_at"))), id);
    }

    public AttributesResponse attributes(long id, boolean includeRaw) {
        String rawAttributes = jdbc.queryForObject("SELECT raw_attributes::text FROM property_listing WHERE id=?", String.class, id);
        String rawAmenities = jdbc.queryForObject("SELECT raw_amenities::text FROM property_listing WHERE id=?", String.class, id);
        List<RawAttribute> attributes = jdbc.query("""
                SELECT attribute_code, raw_label, raw_value, normalized_text, normalized_number,
                       normalized_boolean, normalized_date, unit, value_type, first_seen_at, last_seen_at
                  FROM property_listing_attribute WHERE listing_id=? ORDER BY raw_label, raw_value
                """, (rs, rowNum) -> new RawAttribute(rs.getString("attribute_code"), rs.getString("raw_label"),
                rs.getString("raw_value"), rs.getString("normalized_text"), rs.getBigDecimal("normalized_number"),
                (Boolean) rs.getObject("normalized_boolean"), rs.getObject("normalized_date", java.time.LocalDate.class),
                rs.getString("unit"), rs.getString("value_type"), instant(rs.getObject("first_seen_at")),
                instant(rs.getObject("last_seen_at"))), id);
        List<RawAmenity> amenities = jdbc.query("""
                SELECT amenity_code, raw_label, raw_value, normalized_boolean, first_seen_at, last_seen_at
                  FROM property_listing_amenity WHERE listing_id=? ORDER BY raw_label
                """, (rs, rowNum) -> new RawAmenity(rs.getString("amenity_code"), rs.getString("raw_label"),
                rs.getString("raw_value"), (Boolean) rs.getObject("normalized_boolean"),
                instant(rs.getObject("first_seen_at")), instant(rs.getObject("last_seen_at"))), id);
        JsonNode rawAttributeJson = includeRaw ? readJson(rawAttributes) : null;
        JsonNode rawAmenityJson = includeRaw ? readJson(rawAmenities) : null;
        return new AttributesResponse(attributes, amenities, rawAttributeJson, rawAmenityJson);
    }

    public FacetsResponse facets(FacetCriteria criteria) {
        QueryParts parts = where(criteria);
        long total = jdbc.queryForObject("SELECT count(*) FROM property_listing pl" + parts.where(), Long.class,
                parts.parameters().toArray());
        Map<String, List<FacetValue>> values = new LinkedHashMap<>();
        values.put("propertyType", grouped("property_type", parts));
        values.put("offerType", grouped("offer_type", parts));
        values.put("region", grouped("region", parts));
        values.put("city", grouped("city", parts));
        values.put("district", isChisinauScope(criteria.region(), criteria.city())
                ? groupedChisinauDistricts(parts) : List.of());
        Map<String, BigDecimal> ranges = jdbc.queryForObject("""
                SELECT min(current_price_mdl) AS min_price_mdl, max(current_price_mdl) AS max_price_mdl,
                       min(total_area_m2) AS min_area_m2, max(total_area_m2) AS max_area_m2
                  FROM property_listing pl
                """ + parts.where(), (rs, rowNum) -> {
            Map<String, BigDecimal> result = new LinkedHashMap<>();
            result.put("minPriceMdl", rs.getBigDecimal("min_price_mdl"));
            result.put("maxPriceMdl", rs.getBigDecimal("max_price_mdl"));
            result.put("minAreaM2", rs.getBigDecimal("min_area_m2"));
            result.put("maxAreaM2", rs.getBigDecimal("max_area_m2"));
            return result;
        }, parts.parameters().toArray());
        return new FacetsResponse(total, values, ranges);
    }

    public DashboardSummary dashboard() {
        long total = count("SELECT count(*) FROM property_listing");
        long active = count("SELECT count(*) FROM property_listing WHERE is_active=TRUE");
        long history = count("SELECT count(*) FROM property_price_history");
        Instant lastSeen = jdbc.queryForObject("SELECT max(last_seen_at) FROM property_listing", (rs, rowNum) -> instant(rs.getObject(1)));
        Map<String, Long> propertyTypes = groupedCounts("property_type");
        Map<String, Long> offerTypes = groupedCounts("offer_type");
        return new DashboardSummary(total, active, total - active, history, lastSeen, propertyTypes, offerTypes);
    }

    private List<FacetValue> grouped(String column, QueryParts parts) {
        String safeColumn = switch (column) {
            case "property_type", "offer_type", "region", "city" -> column;
            default -> throw new IllegalArgumentException("Unsupported facet column");
        };
        String sql = "SELECT COALESCE(NULLIF(TRIM(pl." + safeColumn + "), ''), 'UNKNOWN') AS value, count(*) AS count"
                + " FROM property_listing pl" + parts.where() + " GROUP BY 1 ORDER BY count DESC, value ASC LIMIT 100";
        return jdbc.query(sql, parts.parameters().toArray(), (rs, rowNum) -> new FacetValue(rs.getString("value"), rs.getLong("count")));
    }

    private List<FacetValue> groupedChisinauDistricts(QueryParts parts) {
        String sql = "SELECT TRIM(pl.district) AS value, count(*) AS count FROM property_listing pl" + parts.where()
                + " AND LOWER(TRIM(pl.region))=LOWER(?) AND LOWER(TRIM(pl.city))=LOWER(?)"
                + " AND NULLIF(TRIM(pl.district), '') IS NOT NULL"
                + " GROUP BY TRIM(pl.district) ORDER BY count DESC, value ASC LIMIT 100";
        List<Object> parameters = new ArrayList<>(parts.parameters());
        parameters.add(CHISINAU_MUNICIPALITY);
        parameters.add(CHISINAU_CITY);
        return jdbc.query(sql, parameters.toArray(),
                (rs, rowNum) -> new FacetValue(rs.getString("value"), rs.getLong("count")));
    }

    private Map<String, Long> groupedCounts(String column) {
        String safeColumn = switch (column) {
            case "property_type", "offer_type" -> column;
            default -> throw new IllegalArgumentException("Unsupported summary column");
        };
        Map<String, Long> result = new LinkedHashMap<>();
        jdbc.query("SELECT " + safeColumn + ", count(*) AS count FROM property_listing GROUP BY " + safeColumn + " ORDER BY " + safeColumn,
                (org.springframework.jdbc.core.RowCallbackHandler) rs -> result.put(Objects.toString(rs.getString(1), "UNKNOWN"), rs.getLong("count")));
        return result;
    }

    private QueryParts where(FacetCriteria criteria) {
        List<Object> parameters = new ArrayList<>();
        StringBuilder sql = new StringBuilder(" WHERE pl.reuse_review_pending=FALSE");
        if (criteria.propertyType() != null) { sql.append(" AND pl.property_type=?"); parameters.add(parsePropertyType(criteria.propertyType()).name()); }
        if (criteria.offerType() != null) { sql.append(" AND pl.offer_type=?"); parameters.add(parseOfferType(criteria.offerType()).name()); }
        if (criteria.region() != null && !criteria.region().isBlank()) { sql.append(" AND pl.region ILIKE ?"); parameters.add("%" + criteria.region().trim() + "%"); }
        if (criteria.city() != null && !criteria.city().isBlank()) { sql.append(" AND pl.city ILIKE ?"); parameters.add("%" + criteria.city().trim() + "%"); }
        if (criteria.district() != null && !criteria.district().isBlank()) {
            if (!isChisinauScope(criteria.region(), criteria.city())) {
                throw new IllegalArgumentException("Районы/зоны доступны только для региона Кишинёв мун. и города Кишинёв");
            }
            sql.append(" AND LOWER(TRIM(pl.region))=LOWER(?) AND LOWER(TRIM(pl.city))=LOWER(?) AND LOWER(TRIM(pl.district))=LOWER(?)");
            parameters.add(CHISINAU_MUNICIPALITY);
            parameters.add(CHISINAU_CITY);
            parameters.add(criteria.district().trim());
        }
        if (criteria.isActive() != null) { sql.append(" AND pl.is_active=?"); parameters.add(criteria.isActive()); }
        if (Boolean.TRUE.equals(criteria.isActive())) { sql.append(" AND pl.availability_status='ACTIVE'"); }
        return new QueryParts(sql.toString(), parameters);
    }

    private QueryParts where(SearchCriteria criteria) {
        QueryParts base = where(new FacetCriteria(criteria.propertyType(), criteria.offerType(), criteria.region(),
                criteria.city(), criteria.district(), criteria.isActive()));
        StringBuilder sql = new StringBuilder(base.where());
        List<Object> parameters = new ArrayList<>(base.parameters());
        if (criteria.query() != null && !criteria.query().isBlank()) {
            sql.append(" AND (pl.title ILIKE ? OR pl.description_sanitized ILIKE ? OR pl.source_listing_id ILIKE ?)");
            String query = "%" + criteria.query().trim() + "%";
            parameters.add(query); parameters.add(query); parameters.add(query);
        }
        if (criteria.minPriceMdl() != null) { sql.append(" AND pl.current_price_mdl>=?"); parameters.add(criteria.minPriceMdl()); }
        if (criteria.maxPriceMdl() != null) { sql.append(" AND pl.current_price_mdl<=?"); parameters.add(criteria.maxPriceMdl()); }
        if (criteria.minAreaM2() != null) { sql.append(" AND pl.total_area_m2>=?"); parameters.add(criteria.minAreaM2()); }
        if (criteria.maxAreaM2() != null) { sql.append(" AND pl.total_area_m2<=?"); parameters.add(criteria.maxAreaM2()); }
        if (criteria.rooms() != null) { sql.append(" AND pl.rooms=?"); parameters.add(criteria.rooms()); }
        if (criteria.districts() != null && !criteria.districts().isEmpty()) {
            sql.append(" AND LOWER(TRIM(pl.region))=LOWER(?) AND LOWER(TRIM(pl.city))=LOWER(?) AND TRIM(pl.district) IN (");
            parameters.add(CHISINAU_MUNICIPALITY);
            parameters.add(CHISINAU_CITY);
            for (int i = 0; i < criteria.districts().size(); i++) {
                if (i > 0) sql.append(",");
                sql.append("?");
                parameters.add(criteria.districts().get(i).trim());
            }
            sql.append(")");
        }
        return new QueryParts(sql.toString(), parameters);
    }

    private void validate(SearchCriteria criteria) {
        if (criteria.page() < 0) throw new IllegalArgumentException("page must be >= 0");
        if (criteria.size() < 1 || criteria.size() > MAX_PAGE_SIZE) throw new IllegalArgumentException("size must be between 1 and 100");
        if (criteria.minPriceMdl() != null && criteria.minPriceMdl().signum() < 0) throw new IllegalArgumentException("minPriceMdl must be >= 0");
        if (criteria.maxPriceMdl() != null && criteria.maxPriceMdl().signum() < 0) throw new IllegalArgumentException("maxPriceMdl must be >= 0");
        if (criteria.minPriceMdl() != null && criteria.maxPriceMdl() != null && criteria.minPriceMdl().compareTo(criteria.maxPriceMdl()) > 0) throw new IllegalArgumentException("minPriceMdl must be <= maxPriceMdl");
        if (criteria.minAreaM2() != null && criteria.maxAreaM2() != null && criteria.minAreaM2().compareTo(criteria.maxAreaM2()) > 0) throw new IllegalArgumentException("minAreaM2 must be <= maxAreaM2");
        sortExpression(criteria.sort());
        parsePropertyType(criteria.propertyType());
        parseOfferType(criteria.offerType());
        if (criteria.districts() != null && !criteria.districts().isEmpty()
                && !isChisinauScope(criteria.region(), criteria.city())) {
            throw new IllegalArgumentException("Районы/зоны доступны только для региона Кишинёв мун. и города Кишинёв");
        }
        if (criteria.districts() != null && (criteria.districts().size() > 50
                || criteria.districts().stream().anyMatch(value -> value == null || value.isBlank()))) {
            throw new IllegalArgumentException("districts must contain between 1 and 50 non-empty values");
        }
    }

    private boolean isChisinauScope(String region, String city) {
        return normalizeLocation(region).equals(normalizeLocation(CHISINAU_MUNICIPALITY))
                && normalizeLocation(city).equals(normalizeLocation(CHISINAU_CITY));
    }

    private String normalizeLocation(String value) {
        return value == null ? "" : value.trim().replace('ё', 'е').replace('Ё', 'Е').toLowerCase(java.util.Locale.ROOT);
    }

    private String sortExpression(String sort) {
        return switch (sort == null || sort.isBlank() ? "firstSeenAtAsc" : sort) {
            case "firstSeenAtAsc" -> "pl.first_seen_at ASC NULLS LAST, pl.id ASC";
            case "firstSeenAtDesc" -> "pl.first_seen_at DESC NULLS LAST, pl.id DESC";
            case "lastSeenAtAsc" -> "pl.last_seen_at ASC NULLS LAST, pl.id ASC";
            case "lastSeenAtDesc" -> "pl.last_seen_at DESC NULLS LAST, pl.id DESC";
            case "priceMdlAsc" -> "pl.current_price_mdl ASC NULLS LAST, pl.id ASC";
            case "priceMdlDesc" -> "pl.current_price_mdl DESC NULLS LAST, pl.id DESC";
            case "areaAsc" -> "pl.total_area_m2 ASC NULLS LAST, pl.id ASC";
            case "areaDesc" -> "pl.total_area_m2 DESC NULLS LAST, pl.id DESC";
            case "titleAsc" -> "lower(pl.title) ASC NULLS LAST, pl.id ASC";
            case "titleDesc" -> "lower(pl.title) DESC NULLS LAST, pl.id DESC";
            case "propertyTypeAsc" -> "pl.property_type ASC, pl.offer_type ASC, pl.id ASC";
            case "propertyTypeDesc" -> "pl.property_type DESC, pl.offer_type DESC, pl.id DESC";
            case "locationAsc" -> "COALESCE(NULLIF(lower(pl.city), ''), NULLIF(lower(pl.district), ''), NULLIF(lower(pl.region), '')) ASC NULLS LAST, pl.id ASC";
            case "locationDesc" -> "COALESCE(NULLIF(lower(pl.city), ''), NULLIF(lower(pl.district), ''), NULLIF(lower(pl.region), '')) DESC NULLS LAST, pl.id DESC";
            case "roomsAsc" -> "pl.rooms ASC NULLS LAST, pl.id ASC";
            case "roomsDesc" -> "pl.rooms DESC NULLS LAST, pl.id DESC";
            default -> throw new IllegalArgumentException("Unsupported sort: " + sort);
        };
    }

    private PropertyCategory parsePropertyType(String value) {
        if (value == null || value.isBlank()) return null;
        try { return PropertyCategory.valueOf(value.trim().toUpperCase()); }
        catch (IllegalArgumentException exception) { throw new IllegalArgumentException("Unsupported propertyType: " + value); }
    }

    private OfferType parseOfferType(String value) {
        if (value == null || value.isBlank()) return null;
        try { return OfferType.valueOf(value.trim().toUpperCase()); }
        catch (IllegalArgumentException exception) { throw new IllegalArgumentException("Unsupported offerType: " + value); }
    }

    private ListingSummary summary(java.sql.ResultSet rs) throws java.sql.SQLException {
        return new ListingSummary(rs.getLong("id"), rs.getString("source"), rs.getString("source_listing_id"),
                rs.getString("canonical_url"), rs.getString("property_type"), rs.getString("property_subtype"),
                rs.getString("offer_type"), rs.getString("title"), rs.getBigDecimal("source_price_amount"),
                rs.getString("source_currency"), rs.getBigDecimal("current_price_mdl"), rs.getString("region"),
                rs.getString("city"), rs.getString("district"), rs.getObject("rooms", Integer.class),
                rs.getBigDecimal("total_area_m2"), rs.getObject("floor", Integer.class), rs.getObject("floors_total", Integer.class),
                rs.getString("renovation_level"), rs.getString("condition_normalized"), rs.getObject("is_active", Boolean.class),
                instant(rs.getObject("first_seen_at")), instant(rs.getObject("last_seen_at")), instant(rs.getObject("last_scraped_at")));
    }

    private long count(String sql) { return jdbc.queryForObject(sql, Long.class); }

    private void ensureExists(long id) {
        Long count = jdbc.queryForObject("SELECT count(*) FROM property_listing WHERE id=?", Long.class, id);
        if (count == null || count == 0) throw new ListingNotFoundException(id);
    }

    private JsonNode readJson(String value) {
        if (value == null || value.isBlank()) return null;
        try { return objectMapper.readTree(value); }
        catch (Exception exception) { throw new IllegalStateException("Invalid persisted raw JSON", exception); }
    }

    private Instant instant(Object value) {
        if (value instanceof Instant instantValue) return instantValue;
        if (value instanceof Timestamp timestamp) return timestamp.toInstant();
        if (value instanceof java.time.OffsetDateTime dateTime) return dateTime.toInstant();
        return null;
    }

    public record SearchCriteria(String propertyType, String offerType, String region, String city, String district,
                                 List<String> districts,
                                 BigDecimal minPriceMdl, BigDecimal maxPriceMdl, BigDecimal minAreaM2,
                                 BigDecimal maxAreaM2, Integer rooms, Boolean isActive, String query,
                                 int page, int size, String sort) { }

    public record FacetCriteria(String propertyType, String offerType, String region, String city, String district,
                                Boolean isActive) { }

    private record QueryParts(String where, List<Object> parameters) { }

    public record SearchPage(List<ListingSummary> items, int page, int size, long totalElements, int totalPages,
                             String sort) { }

    public record ListingSummary(long id, String source, String sourceListingId, String canonicalUrl,
                                 String propertyType, String propertySubtype, String offerType, String title,
                                 BigDecimal sourcePriceAmount, String sourceCurrency, BigDecimal currentPriceMdl,
                                 String region, String city, String district, Integer rooms, BigDecimal totalAreaM2,
                                 Integer floor, Integer floorsTotal, String renovationLevel, String conditionNormalized,
                                 Boolean active, Instant firstSeenAt, Instant lastSeenAt, Instant lastScrapedAt) { }

    public record PriceHistoryPoint(long id, BigDecimal amount, String currency, BigDecimal amountMdl,
                                   BigDecimal amountEur, String priceBasis, BigDecimal exchangeRate,
                                   java.time.LocalDate exchangeRateDate, Instant validFrom, Instant validTo,
                                   Instant observedAt) { }

    public record RawAttribute(String attributeCode, String rawLabel, String rawValue, String normalizedText,
                               BigDecimal normalizedNumber, Boolean normalizedBoolean, java.time.LocalDate normalizedDate,
                               String unit, String valueType, Instant firstSeenAt, Instant lastSeenAt) { }

    public record RawAmenity(String amenityCode, String rawLabel, String rawValue, Boolean normalizedBoolean,
                             Instant firstSeenAt, Instant lastSeenAt) { }

    public record AttributesResponse(List<RawAttribute> attributes, List<RawAmenity> amenities,
                                     JsonNode rawAttributes, JsonNode rawAmenities) { }

    public record FacetValue(String value, long count) { }

    public record FacetsResponse(long totalElements, Map<String, List<FacetValue>> values,
                                 Map<String, BigDecimal> ranges) { }

    public record DashboardSummary(long totalListings, long activeListings, long inactiveListings,
                                   long priceHistoryPoints, Instant lastSeenAt, Map<String, Long> propertyTypes,
                                   Map<String, Long> offerTypes) { }

    public static class ListingNotFoundException extends RuntimeException {
        public ListingNotFoundException(long id) { super("Property listing not found: " + id); }
    }
}
