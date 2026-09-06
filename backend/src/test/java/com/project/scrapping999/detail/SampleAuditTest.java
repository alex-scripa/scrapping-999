package com.project.scrapping999.detail;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.project.scrapping999.domain.OfferType;
import com.project.scrapping999.domain.PropertyCategory;
import java.math.BigDecimal;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;
import java.util.concurrent.TimeUnit;
import java.util.regex.Pattern;
import org.jsoup.Jsoup;
import org.jsoup.nodes.Document;
import org.jsoup.nodes.Element;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

/** One-off live audit used to compare 50 current public detail pages with persisted records. */
@Tag("manual-smoke")
class SampleAuditTest {
    private static final String UA = "MoldovaRealEstateResearchBot/0.1 (+https://github.com/<username>/<repository>)";
    private static final String JDBC = "jdbc:postgresql://localhost:15432/scrapping999";
    private static final String DB_USER = "postgres";
    private static final String DB_PASSWORD = "postgres";
    private static final Path OUTPUT = Path.of("D:/project/scrapping-999/runtime/sample-audit.json");
    private static final Pattern SPACE = Pattern.compile("\\s+");
    private static final List<String> TYPED_FIELDS = List.of(
            "rooms", "bedrooms", "bathrooms", "total_area_m2", "living_area_m2", "kitchen_area_m2",
            "land_area_m2", "land_area_are", "floor", "floors_total", "construction_year", "ceiling_height_m",
            "attic_area_m2", "housing_stock", "building_type", "developer", "layout_type", "condition_raw",
            "condition_normalized", "renovation_level", "construction_stage", "move_in_ready", "balcony_count",
            "loggia_count", "water_supply_type", "sewerage_type", "gas_supply", "heating_type", "seller_category");
    private static final List<String> LOCATION_FIELDS = List.of(
            "country", "region", "city", "locality", "district", "subdistrict", "street", "street_number",
            "address_raw", "latitude", "longitude");

    @Test
    void runLiveSampleAudit() throws Exception {
        ObjectMapper mapper = new ObjectMapper();
        DescriptionSanitizer sanitizer = new DescriptionSanitizer();
        DetailPageParser parser = new DetailPageParser(new OfferTypeClassifier());
        PropertyNormalizer normalizer = new PropertyNormalizer(sanitizer);
        HttpClient http = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(10))
                .followRedirects(HttpClient.Redirect.NORMAL)
                .build();

        List<ListingRow> rows = loadRows();
        List<Map<String, Object>> records = new ArrayList<>();
        Map<String, FieldStats> fieldStats = new TreeMap<>();
        long nextStartNanos = System.nanoTime();
        for (ListingRow row : rows) {
            long waitNanos = nextStartNanos - System.nanoTime();
            if (waitNanos > 0) TimeUnit.NANOSECONDS.sleep(waitNanos);
            nextStartNanos = System.nanoTime() + TimeUnit.MILLISECONDS.toNanos(600);
            records.add(auditOne(row, http, parser, normalizer, mapper, fieldStats));
        }

        Map<String, Object> summary = new LinkedHashMap<>();
        summary.put("sample_size", rows.size());
        summary.put("fetched_successfully", records.stream().filter(r -> "OK".equals(r.get("audit_status"))).count());
        summary.put("http_404", records.stream().filter(r -> "HTTP_404".equals(r.get("audit_status"))).count());
        summary.put("fetch_or_parse_errors", records.stream().filter(r -> "OK".equals(r.get("audit_status")) == false
                && "HTTP_404".equals(r.get("audit_status")) == false).count());
        summary.put("site_feature_rows", records.stream().mapToLong(r -> number(r.get("site_feature_count"))).sum());
        summary.put("parser_attributes", records.stream().mapToLong(r -> number(r.get("site_parser_attribute_count"))).sum());
        summary.put("db_raw_attributes", records.stream().mapToLong(r -> number(r.get("db_raw_attribute_count"))).sum());
        summary.put("records_with_attribute_mismatch", records.stream().filter(r -> number(r.get("attribute_mismatch_count")) > 0).count());
        summary.put("records_with_typed_mismatch", records.stream().filter(r -> number(r.get("typed_mismatch_count")) > 0).count());
        summary.put("records_with_missing_db_attributes", records.stream().filter(r -> number(r.get("missing_in_db_count")) > 0).count());
        summary.put("records_with_raw_attributes", records.stream().filter(r -> Boolean.TRUE.equals(r.get("raw_attributes_saved"))).count());
        summary.put("records_with_raw_snapshot", records.stream().filter(r -> Boolean.TRUE.equals(r.get("raw_snapshot_saved"))).count());
        summary.put("records_with_raw_amenities", records.stream().filter(r -> Boolean.TRUE.equals(r.get("raw_amenities_saved"))).count());

        List<Map<String, Object>> fields = fieldStats.entrySet().stream().map(entry -> {
            Map<String, Object> value = new LinkedHashMap<>();
            value.put("field", entry.getKey());
            value.putAll(entry.getValue().asMap());
            return value;
        }).toList();
        Map<String, Object> output = new LinkedHashMap<>();
        output.put("generated_at", Instant.now().toString());
        output.put("source", "https://999.md");
        output.put("sample_method", "50 random active property_listing rows; one sequential public detail GET per row");
        output.put("summary", summary);
        output.put("field_summary", fields);
        output.put("records", records);
        Files.createDirectories(OUTPUT.getParent());
        mapper.writerWithDefaultPrettyPrinter().writeValue(OUTPUT.toFile(), output);
    }

    private List<ListingRow> loadRows() throws Exception {
        String sql = """
                SELECT id, source_listing_id, canonical_url, property_category, offer_type, title,
                       source_price_amount, source_currency, current_price_mdl, property_type, property_subtype,
                       description_sanitized, published_at, source_updated_at,
                       country, region, city, locality, district, subdistrict, street, street_number, address_raw,
                       latitude, longitude, parser_version, normalization_version, parse_status,
                       raw_attributes::text, raw_amenities::text, raw_listing_snapshot::text,
                       (SELECT count(*) FROM property_listing_attribute a WHERE a.listing_id=p.id) AS attr_table_count,
                       (SELECT count(*) FROM property_listing_amenity a WHERE a.listing_id=p.id) AS amenity_table_count,
                       rooms, bedrooms, bathrooms, total_area_m2, living_area_m2, kitchen_area_m2, land_area_m2,
                       land_area_are, floor, floors_total, construction_year, ceiling_height_m, attic_area_m2,
                       housing_stock, building_type, developer, layout_type, condition_raw, condition_normalized,
                       renovation_level, construction_stage, move_in_ready, balcony_count, loggia_count,
                       water_supply_type, sewerage_type, gas_supply, heating_type, seller_category
                FROM property_listing p
                WHERE is_active = TRUE AND canonical_url LIKE 'https://999.md/%'
                ORDER BY random()
                LIMIT 50
                """;
        List<ListingRow> rows = new ArrayList<>();
        try (Connection connection = DriverManager.getConnection(JDBC, DB_USER, DB_PASSWORD);
             PreparedStatement statement = connection.prepareStatement(sql);
             ResultSet rs = statement.executeQuery()) {
            while (rs.next()) rows.add(ListingRow.from(rs));
        }
        return rows;
    }

    private Map<String, Object> auditOne(ListingRow row, HttpClient http, DetailPageParser parser,
                                         PropertyNormalizer normalizer, ObjectMapper mapper,
                                         Map<String, FieldStats> fieldStats) {
        Map<String, Object> out = new LinkedHashMap<>();
        out.put("listing_id", row.id);
        out.put("source_listing_id", row.sourceListingId);
        out.put("url", row.url);
        out.put("db_offer_type", row.offerType);
        out.put("db_property_type", row.propertyType);
        out.put("db_property_subtype", row.propertySubtype);
        out.put("db_title", row.title);
        out.put("db_description_length", row.descriptionSanitized == null ? 0 : row.descriptionSanitized.length());
        out.put("db_price_amount", row.priceAmount);
        out.put("db_currency", row.currency);
        out.put("db_current_price_mdl", row.currentPriceMdl);
        out.put("db_city", row.city);
        out.put("db_region", row.region);
        out.put("db_district", row.district);
        out.put("db_address_raw", row.addressRaw);
        out.put("db_latitude", row.latitude);
        out.put("db_longitude", row.longitude);
        out.put("db_parser_version", row.parserVersion);
        out.put("db_normalization_version", row.normalizationVersion);
        out.put("db_parse_status", row.parseStatus);
        out.put("db_raw_attribute_count", arraySize(row.rawAttributes));
        out.put("db_raw_amenity_count", arraySize(row.rawAmenities));
        out.put("db_attribute_table_count", row.attributeTableCount);
        out.put("db_amenity_table_count", row.amenityTableCount);
        out.put("raw_attributes_saved", arraySize(row.rawAttributes) > 0);
        out.put("raw_amenities_saved", row.rawAmenities != null && !row.rawAmenities.isBlank());
        out.put("raw_snapshot_saved", row.rawSnapshot != null && !row.rawSnapshot.equals("{}") && !row.rawSnapshot.equals("null"));

        try {
            HttpRequest request = HttpRequest.newBuilder(URI.create(row.url)).timeout(Duration.ofSeconds(20))
                    .header("User-Agent", UA).header("Accept", "text/html,application/xhtml+xml").GET().build();
            HttpResponse<String> response = http.send(request, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
            out.put("http_status", response.statusCode());
            if (response.statusCode() == 404) {
                out.put("audit_status", "HTTP_404");
                return out;
            }
            if (response.statusCode() != 200) {
                out.put("audit_status", "HTTP_" + response.statusCode());
                return out;
            }
            Document document = Jsoup.parse(response.body());
            RawPropertyListing raw = parser.parse(response.body());
            PropertyCategory queuedType = PropertyCategory.valueOf(row.propertyType);
            NormalizedProperty normalized = normalizer.normalize(raw, queuedType);
            Map<String, String> currentAttributes = raw.attributes().stream()
                    .collect(LinkedHashMap::new, (m, a) -> m.putIfAbsent(key(a.label()), clean(a.value())), Map::putAll);
            Map<String, String> dbAttributes = readAttributes(row.rawAttributes, mapper);
            Set<String> missing = new LinkedHashSet<>(currentAttributes.keySet());
            missing.removeAll(dbAttributes.keySet());
            Set<String> extra = new LinkedHashSet<>(dbAttributes.keySet());
            extra.removeAll(currentAttributes.keySet());
            List<String> mismatches = new ArrayList<>();
            List<String> mismatchDetails = new ArrayList<>();
            for (String key : currentAttributes.keySet()) {
                if (dbAttributes.containsKey(key) && !same(currentAttributes.get(key), dbAttributes.get(key))) {
                    mismatches.add(key);
                    mismatchDetails.add(key + " | site=" + currentAttributes.get(key) + " | db=" + dbAttributes.get(key));
                }
            }
            out.put("audit_status", "OK");
            out.put("site_title", raw.title());
            out.put("site_description_length", raw.description() == null ? 0 : raw.description().length());
            out.put("site_offer_type", raw.offerType().name());
            out.put("site_property_type", raw.propertyType() == null ? null : raw.propertyType().name());
            out.put("site_property_subtype", raw.propertySubtype() == null ? null : raw.propertySubtype().name());
            out.put("site_price_amount", raw.price() == null ? null : raw.price().amount());
            out.put("site_currency", raw.price() == null ? null : raw.price().currency());
            out.put("site_parser_attribute_count", raw.attributes().size());
            out.put("site_feature_count", featureRows(document).size());
            out.put("site_amenity_count", raw.amenities().size());
            out.put("missing_in_db_count", missing.size());
            out.put("missing_in_db", missing.stream().sorted().toList());
            out.put("extra_in_db_count", extra.size());
            out.put("extra_in_db", extra.stream().sorted().toList());
            out.put("attribute_mismatch_count", mismatches.size());
            out.put("attribute_mismatches", mismatches.stream().sorted().toList());
            out.put("attribute_mismatch_details", mismatchDetails.stream().sorted().toList());
            out.put("typed_mismatch_count", compareTyped(row, normalized, fieldStats, out));
            compareCore(row, raw, normalized, fieldStats, out);
            out.put("raw_attributes_match_current_page", missing.isEmpty() && extra.isEmpty() && mismatches.isEmpty());
            out.put("raw_attribute_table_matches_json", row.attributeTableCount == arraySize(row.rawAttributes));
            out.put("raw_amenity_table_matches_json", row.amenityTableCount == arraySize(row.rawAmenities));
        } catch (Exception exception) {
            out.put("audit_status", "ERROR");
            out.put("error", exception.getClass().getSimpleName() + ": " + exception.getMessage());
        }
        return out;
    }

    private int compareTyped(ListingRow row, NormalizedProperty normalized, Map<String, FieldStats> stats, Map<String, Object> out) {
        List<String> mismatches = new ArrayList<>();
        for (String field : TYPED_FIELDS) {
            Object site = normalized.fields().get(field);
            Object db = row.column(field);
            String status = compareValue(site, db);
            update(stats, field, site != null, db != null, "EQUAL".equals(status), !"EQUAL".equals(status) && !"BOTH_NULL".equals(status));
            if (!"EQUAL".equals(status) && !"BOTH_NULL".equals(status)) mismatches.add(field + ":" + status);
        }
        out.put("typed_mismatch_fields", mismatches.stream().sorted().toList());
        return mismatches.size();
    }

    private void compareCore(ListingRow row, RawPropertyListing raw, NormalizedProperty normalized,
                             Map<String, FieldStats> stats, Map<String, Object> out) {
        Map<String, Object> expected = new LinkedHashMap<>();
        expected.put("offer_type", raw.offerType().name());
        // If the detail page does not state a category in its title/features,
        // the queue's explicit APARTMENT/HOUSE category remains the valid fallback.
        expected.put("property_type", raw.propertyType() == null ? row.propertyType : raw.propertyType().name());
        expected.put("property_subtype", raw.propertySubtype() == null ? null : raw.propertySubtype().name());
        expected.put("title", raw.title());
        expected.put("description_sanitized", normalized.descriptionSanitized());
        expected.put("source_price_amount", raw.price() == null ? null : raw.price().amount());
        expected.put("source_currency", raw.price() == null ? null : raw.price().currency());
        RawPropertyLocation location = raw.location();
        expected.put("country", location.country());
        expected.put("region", location.region());
        expected.put("city", location.city());
        expected.put("locality", location.locality());
        expected.put("district", location.district());
        expected.put("subdistrict", location.subdistrict());
        expected.put("street", location.street());
        expected.put("street_number", location.streetNumber());
        expected.put("address_raw", location.addressRaw());
        expected.put("latitude", location.latitude());
        expected.put("longitude", location.longitude());
        Map<String, Object> db = new LinkedHashMap<>();
        db.put("offer_type", row.offerType);
        db.put("property_type", row.propertyType);
        db.put("property_subtype", row.propertySubtype);
        db.put("title", row.title);
        db.put("description_sanitized", row.descriptionSanitized);
        db.put("source_price_amount", row.priceAmount);
        db.put("source_currency", row.currency);
        for (String field : LOCATION_FIELDS) db.put(field, row.column(field));
        List<String> mismatches = new ArrayList<>();
        for (String field : expected.keySet()) {
            String status = compareValue(expected.get(field), db.get(field));
            update(stats, field, expected.get(field) != null, db.get(field) != null, "EQUAL".equals(status), !"EQUAL".equals(status) && !"BOTH_NULL".equals(status));
            if (!"EQUAL".equals(status) && !"BOTH_NULL".equals(status)) mismatches.add(field + ":" + status);
        }
        out.put("core_mismatch_count", mismatches.size());
        out.put("core_mismatch_fields", mismatches.stream().sorted().toList());
    }

    private void update(Map<String, FieldStats> stats, String field, boolean sitePresent, boolean dbPresent, boolean equal, boolean mismatch) {
        stats.computeIfAbsent(field, ignored -> new FieldStats()).add(sitePresent, dbPresent, equal, mismatch);
    }

    private static String compareValue(Object site, Object db) {
        if (site == null && db == null) return "BOTH_NULL";
        if (site == null) return "DB_ONLY";
        if (db == null) return "SITE_ONLY";
        if (site instanceof BigDecimal s && db instanceof BigDecimal d) return s.compareTo(d) == 0 ? "EQUAL" : "MISMATCH";
        if (site instanceof Number || db instanceof Number) {
            try { return new BigDecimal(site.toString()).compareTo(new BigDecimal(db.toString())) == 0 ? "EQUAL" : "MISMATCH"; }
            catch (NumberFormatException ignored) { }
        }
        return same(site.toString(), db.toString()) ? "EQUAL" : "MISMATCH";
    }

    private static boolean same(String left, String right) { return clean(left).equalsIgnoreCase(clean(right)); }
    private static String clean(String value) { return value == null ? "" : SPACE.matcher(value).replaceAll(" ").trim(); }
    private static String key(String value) { return clean(value).toLowerCase(Locale.ROOT); }
    private static long number(Object value) { return value instanceof Number n ? n.longValue() : 0L; }

    private static int arraySize(String json) {
        if (json == null || json.isBlank()) return 0;
        try { return new ObjectMapper().readTree(json).size(); } catch (Exception ignored) { return 0; }
    }

    private static Map<String, String> readAttributes(String json, ObjectMapper mapper) throws Exception {
        Map<String, String> values = new LinkedHashMap<>();
        if (json == null || json.isBlank()) return values;
        for (JsonNode node : mapper.readTree(json)) values.putIfAbsent(key(node.path("label").asText()), clean(node.path("value").asText()));
        return values;
    }

    private static List<String> featureRows(Document document) {
        List<String> values = new ArrayList<>();
        for (Element row : document.select("[data-block='features'] li")) values.add(clean(row.text()));
        return values;
    }

    private static final class FieldStats {
        long sitePresent;
        long dbPresent;
        long equal;
        long mismatch;

        void add(boolean site, boolean db, boolean same, boolean different) {
            if (site) sitePresent++;
            if (db) dbPresent++;
            if (same) equal++;
            if (different) mismatch++;
        }

        Map<String, Object> asMap() {
            Map<String, Object> map = new LinkedHashMap<>();
            map.put("site_present", sitePresent);
            map.put("db_present", dbPresent);
            map.put("equal", equal);
            map.put("mismatch", mismatch);
            return map;
        }
    }

    private record ListingRow(String id, String sourceListingId, String url, String propertyCategory, String offerType,
                              String title, BigDecimal priceAmount, String currency, String currentPriceMdl,
                              String propertyType, String propertySubtype, String descriptionSanitized,
                              String publishedAt, String sourceUpdatedAt, String country, String region, String city,
                              String locality, String district, String subdistrict, String street, String streetNumber,
                              String addressRaw, String latitude, String longitude, String parserVersion,
                              String normalizationVersion, String parseStatus, String rawAttributes, String rawAmenities,
                              String rawSnapshot, long attributeTableCount, long amenityTableCount, Map<String, Object> typed) {

        static ListingRow from(ResultSet rs) throws Exception {
            Map<String, Object> typed = new HashMap<>();
            for (String field : TYPED_FIELDS) typed.put(field, rs.getObject(field));
            return new ListingRow(
                    rs.getString("id"), rs.getString("source_listing_id"), rs.getString("canonical_url"), rs.getString("property_category"),
                    rs.getString("offer_type"), rs.getString("title"), rs.getBigDecimal("source_price_amount"), rs.getString("source_currency"),
                    text(rs.getObject("current_price_mdl")), rs.getString("property_type"), rs.getString("property_subtype"),
                    rs.getString("description_sanitized"), text(rs.getObject("published_at")), text(rs.getObject("source_updated_at")),
                    rs.getString("country"), rs.getString("region"), rs.getString("city"), rs.getString("locality"), rs.getString("district"),
                    rs.getString("subdistrict"), rs.getString("street"), rs.getString("street_number"), rs.getString("address_raw"),
                    text(rs.getObject("latitude")), text(rs.getObject("longitude")), rs.getString("parser_version"), rs.getString("normalization_version"),
                    rs.getString("parse_status"), rs.getString("raw_attributes"), rs.getString("raw_amenities"), rs.getString("raw_listing_snapshot"),
                    rs.getLong("attr_table_count"), rs.getLong("amenity_table_count"), typed);
        }

        Object column(String name) {
            if (typed.containsKey(name)) return typed.get(name);
            return switch (name) {
                case "country" -> country;
                case "region" -> region;
                case "city" -> city;
                case "locality" -> locality;
                case "district" -> district;
                case "subdistrict" -> subdistrict;
                case "street" -> street;
                case "street_number" -> streetNumber;
                case "address_raw" -> addressRaw;
                case "latitude" -> latitude;
                case "longitude" -> longitude;
                default -> null;
            };
        }
        private static String text(Object value) { return value == null ? null : value.toString(); }
    }
}
