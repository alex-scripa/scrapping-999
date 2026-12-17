package com.project.scrapping999.estimate;

import com.project.scrapping999.model.ModelSegment;
import java.math.BigDecimal;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.stream.Collectors;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;
import com.project.scrapping999.detail.OnDemandListingService;
import com.project.scrapping999.domain.DiscoveryQueueStatus;
import tools.jackson.databind.JsonNode;

/**
 * Price check of a listing: the active model's estimate, the verdict on the asking price, similar active listings
 * nearby and the history of the same object. A listing that collection has not reached yet is loaded from 999.md
 * on request through the normal detail pipeline.
 */
@Service
public class EstimateService {
    private static final Pattern LISTING_NUMBER = Pattern.compile("(\\d{6,12})(?!.*\\d{6,12})");
    /** Feature columns sent to the model, formatted as in the training export (scripts/p02_v2_dataset.sql). */
    static final String FEATURES_SQL = """
            p.total_area_m2, p.rooms, p.floor, p.floors_total, p.bathrooms, p.balcony_count, p.ceiling_height_m,
            NULLIF(snap.typed_features->>'living_area_m2', '')::numeric AS living_area_m2,
            NULLIF(snap.typed_features->>'kitchen_area_m2', '')::numeric AS kitchen_area_m2,
            p.housing_stock, p.building_type, p.layout_type, p.condition_normalized, p.renovation_level,
            CASE WHEN p.move_in_ready THEN 't' WHEN NOT p.move_in_ready THEN 'f' END AS move_in_ready,
            p.seller_category, p.heating_type, NULLIF(p.region, '') AS region, NULLIF(p.city, '') AS city,
            NULLIF(p.district, '') AS district, p.land_area_m2, p.latitude, p.longitude,
            p.gas_supply, p.water_supply_type, p.sewerage_type, p.property_subtype,
            p.description_sanitized AS description
            """;
    static final List<String> FEATURE_NAMES = List.of("total_area_m2", "rooms", "floor", "floors_total",
            "bathrooms", "balcony_count", "ceiling_height_m", "living_area_m2", "kitchen_area_m2", "housing_stock",
            "building_type", "layout_type", "condition_normalized", "renovation_level", "move_in_ready",
            "seller_category", "heating_type", "region", "city", "district", "land_area_m2", "latitude", "longitude",
            "gas_supply", "water_supply_type", "sewerage_type", "property_subtype", "description");

    private final JdbcTemplate jdbc;
    private final PredictorClient predictor;
    private final OnDemandListingService onDemand;

    public EstimateService(JdbcTemplate jdbc, PredictorClient predictor, OnDemandListingService onDemand) {
        this.jdbc = jdbc;
        this.predictor = predictor;
        this.onDemand = onDemand;
    }

    public record SegmentRef(String key, String label, String priceUnit) {
        static SegmentRef of(ModelSegment s) {
            return new SegmentRef(s.key(), s.label(), s.priceUnit());
        }
    }

    public record Listing(long id, String sourceListingId, String url, String title, boolean active, Instant firstSeenAt,
                          Instant lastSeenAt, BigDecimal totalAreaM2, Integer rooms, Integer floor, Integer floorsTotal,
                          BigDecimal landAreaM2, String region, String city, String district, String condition,
                          String housingStock, String buildingType, BigDecimal askingPriceEur, BigDecimal askingPrice,
                          String currency) { }

    public record Estimate(long runId, double estimateEur, double lowEur, double highEur, double estimatePerM2Eur,
                           String confidence, Double typicalErrorPct, int neighbourSupport, boolean hasCoordinates,
                           boolean aboveTopBand) { }

    public record Comparable(long listingId, String url, String title, String district, double priceEur,
                             double totalAreaM2, double pricePerM2Eur, Double rooms, Double floor, Double floorsTotal,
                             Double landAreaM2, String condition, double distanceKm, int unitListings,
                             Instant firstSeenAt) { }

    public record ObjectListing(long id, String url, Instant firstSeenAt, Instant lastSeenAt, boolean active,
                                BigDecimal priceEur, boolean current) { }

    public record PricePoint(Instant at, BigDecimal priceEur) { }

    public record Result(SegmentRef segment, Listing listing, Estimate estimate, PriceVerdict.Result verdict,
                         Double shareCheaperPct, Double comparablesMedianEurM2, boolean comparablesWidened,
                         List<Comparable> comparables, List<ObjectListing> objectHistory, List<PricePoint> priceHistory) { }

    public record ManualRequest(String segment, Map<String, Object> features, BigDecimal askingPriceEur) { }

    public record Location(String region, String city, String district, long listings, double latitude, double longitude) { }

    public record Options(List<SegmentRef> segments, List<Location> locations, List<String> conditions,
                          List<String> buildingTypes, List<String> housingStocks) { }

    /** Checks a listing given its 999.md link or number. */
    public Result byUrl(String input) {
        String number = listingNumber(input);
        List<Map<String, Object>> rows = findListing(number);
        if (rows.isEmpty() && onDemand.enabled()) {
            DiscoveryQueueStatus outcome = onDemand.fetch(number);
            switch (outcome) {
                case COMPLETED -> rows = findListing(number);
                case NOT_FOUND -> throw new ResponseStatusException(HttpStatus.NOT_FOUND,
                        "Объявление №" + number + " не найдено на 999.md: возможно, оно снято. Можно ввести параметры вручную.");
                case SKIPPED_UNSUPPORTED_OFFER_TYPE -> throw new ResponseStatusException(HttpStatus.UNPROCESSABLE_CONTENT,
                        "Объявление №" + number + " — не продажа и не аренда жилья, оценить его нельзя.");
                case PROCESSING -> throw new ResponseStatusException(HttpStatus.CONFLICT,
                        "Объявление №" + number + " сейчас загружается сбором данных. Повторите через минуту.");
                default -> throw new ResponseStatusException(HttpStatus.BAD_GATEWAY,
                        "Не удалось загрузить объявление №" + number + " с 999.md. Повторите позже или введите параметры вручную.");
            }
        }
        if (rows.isEmpty()) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Объявления №" + number
                    + " нет в нашей базе. Введите параметры вручную — оценка будет той же моделью.");
        }
        return resultFor(rows.getFirst());
    }

    private List<Map<String, Object>> findListing(String number) {
        return jdbc.queryForList("""
                SELECT p.id, p.source_listing_id, p.canonical_url, p.title, p.property_type, p.offer_type, p.is_active,
                       p.first_seen_at, p.last_seen_at, COALESCE(s.price_eur, r.rent_amount_eur) AS price_eur,
                       COALESCE(s.sale_price, r.rent_amount) AS price_original, COALESCE(s.currency, r.currency) AS currency,
                """ + FEATURES_SQL + """
                  FROM property_listing p
                """ + ModelSegment.PRICE_JOINS + """
                  LEFT JOIN LATERAL (
                    SELECT typed_features FROM property_listing_snapshot
                     WHERE listing_id = p.id ORDER BY captured_at DESC, id DESC LIMIT 1
                  ) snap ON TRUE
                 WHERE p.source = 'SOURCE_999_MD' AND p.source_listing_id = ?
                 ORDER BY p.id DESC LIMIT 1
                """, number);
    }

    private Result resultFor(Map<String, Object> row) {
        String propertyType = (String) row.get("property_type");
        String offerType = (String) row.get("offer_type");
        ModelSegment segment = ModelSegment.forListing(propertyType, offerType).orElseThrow(() ->
                new ResponseStatusException(HttpStatus.UNPROCESSABLE_CONTENT,
                        "Для этого типа объявлений модели пока нет: есть продажа квартир и домов и помесячная аренда квартир."));
        Listing listing = listing(row);
        Map<String, Object> features = new LinkedHashMap<>();
        for (String name : FEATURE_NAMES) features.put(name, row.get(name));
        Result result = estimate(segment, features, listing.id(), listing.askingPriceEur());
        return new Result(result.segment(), listing, result.estimate(), result.verdict(), result.shareCheaperPct(),
                result.comparablesMedianEurM2(), result.comparablesWidened(), result.comparables(),
                objectHistory(listing.id()), priceHistory(listing.id()));
    }

    /** Estimate from parameters entered by hand. */
    public Result manual(ManualRequest request) {
        ModelSegment segment = ModelSegment.of(request.segment());
        Map<String, Object> features = new LinkedHashMap<>();
        if (request.features() != null) {
            request.features().forEach((name, value) -> {
                if (FEATURE_NAMES.contains(name) && value != null && !value.toString().isBlank()) features.put(name, value);
            });
        }
        Object area = features.get("total_area_m2");
        if (area == null || toDouble(area) == null || toDouble(area) <= 0)
            throw new IllegalArgumentException("Укажите общую площадь");
        BigDecimal asking = request.askingPriceEur() != null && request.askingPriceEur().signum() > 0
                ? request.askingPriceEur() : null;
        return estimate(segment, features, null, asking);
    }

    public Options options(String segmentKey) {
        ModelSegment segment = ModelSegment.of(segmentKey);
        List<Location> locations = jdbc.query("""
                SELECT NULLIF(p.region, '') AS region, NULLIF(p.city, '') AS city, NULLIF(p.district, '') AS district,
                       count(*) AS n, avg(p.latitude) AS lat, avg(p.longitude) AS lon
                  FROM property_listing p
                 WHERE p.source = 'SOURCE_999_MD' AND p.property_type = ? AND p.offer_type = ?
                   AND p.latitude IS NOT NULL AND p.longitude IS NOT NULL AND NULLIF(p.city, '') IS NOT NULL
                 GROUP BY 1, 2, 3 HAVING count(*) >= 5
                 ORDER BY count(*) DESC LIMIT 500
                """, (rs, i) -> new Location(rs.getString("region"), rs.getString("city"), rs.getString("district"),
                rs.getLong("n"), rs.getDouble("lat"), rs.getDouble("lon")), segment.propertyType(), segment.offerType());
        return new Options(ModelSegment.ALL.stream().map(SegmentRef::of).toList(), locations,
                topValues("renovation_level", segment), topValues("building_type", segment),
                topValues("housing_stock", segment));
    }

    private List<String> topValues(String column, ModelSegment segment) {
        return jdbc.queryForList("""
                SELECT %s FROM property_listing p
                 WHERE p.property_type = ? AND p.offer_type = ? AND NULLIF(%s, '') IS NOT NULL
                 GROUP BY 1 HAVING count(*) >= 20 ORDER BY count(*) DESC LIMIT 20
                """.formatted(column, column), String.class, segment.propertyType(), segment.offerType());
    }

    private Result estimate(ModelSegment segment, Map<String, Object> features, Long listingId, BigDecimal asking) {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("segment", segment.key());
        body.put("features", features);
        if (listingId != null) body.put("listing_id", listingId);
        if (asking != null) body.put("asking_price_eur", asking);
        JsonNode r = predictor.predict(body);
        Estimate estimate = new Estimate(r.path("run_id").asLong(), r.path("estimate_eur").asDouble(),
                r.path("low_eur").asDouble(), r.path("high_eur").asDouble(), r.path("estimate_per_m2_eur").asDouble(),
                r.path("confidence").asText(), nullableDouble(r, "typical_error_pct"), r.path("neighbour_support").asInt(),
                r.path("has_coordinates").asBoolean(), r.path("above_top_band").asBoolean());
        Double shareCheaper = nullableDouble(r, "share_cheaper_pct");
        PriceVerdict.Result verdict = asking == null ? null : PriceVerdict.judge(asking.doubleValue(),
                estimate.estimateEur(), shareCheaper, reliable(estimate.confidence(), estimate.aboveTopBand()));
        return new Result(SegmentRef.of(segment), null, estimate, verdict, shareCheaper,
                nullableDouble(r, "comparables_median_eur_m2"), r.path("comparables_widened").asBoolean(),
                comparables(r.path("comparables")), List.of(), List.of());
    }

    /** A strong verdict needs an estimate that is not low-confidence and not in the top price band. */
    static boolean reliable(String confidence, boolean aboveTopBand) {
        return !"LOW".equals(confidence) && !aboveTopBand;
    }

    private List<Comparable> comparables(JsonNode nodes) {
        List<JsonNode> items = new ArrayList<>();
        nodes.forEach(items::add);
        if (items.isEmpty()) return List.of();
        List<Long> ids = items.stream().map(n -> n.path("listing_id").asLong()).toList();
        record Info(String url, String title, String district) { }
        Map<Long, Info> info = jdbc.query("""
                SELECT id, canonical_url, title, NULLIF(district, '') AS district FROM property_listing
                 WHERE id = ANY(?)
                """, ps -> ps.setArray(1, ps.getConnection().createArrayOf("bigint", ids.toArray())),
                (rs, i) -> Map.entry(rs.getLong("id"), new Info(rs.getString("canonical_url"), rs.getString("title"),
                        rs.getString("district")))).stream().collect(Collectors.toMap(Map.Entry::getKey, Map.Entry::getValue));
        return items.stream().map(n -> {
            long id = n.path("listing_id").asLong();
            Info i = info.getOrDefault(id, new Info(null, null, null));
            return new Comparable(id, i.url(), i.title(), i.district(), n.path("price_eur").asDouble(),
                    n.path("total_area_m2").asDouble(), n.path("price_per_m2_eur").asDouble(), nullableDouble(n, "rooms"),
                    nullableDouble(n, "floor"), nullableDouble(n, "floors_total"), nullableDouble(n, "land_area_m2"),
                    n.path("condition").isNull() ? null : n.path("condition").asText(null), n.path("distance_km").asDouble(),
                    n.path("unit_listings").asInt(1), Instant.parse(n.path("first_seen_at").asText()));
        }).toList();
    }

    private List<ObjectListing> objectHistory(long listingId) {
        return jdbc.query("""
                SELECT DISTINCT p.id, p.canonical_url, p.first_seen_at, p.last_seen_at, p.is_active,
                       COALESCE(s.price_eur, r.rent_amount_eur) AS price_eur
                  FROM property_object_listing_link mine
                  JOIN property_object_listing_link other ON other.object_id = mine.object_id
                  JOIN property_listing p ON p.id = other.listing_id
                """ + ModelSegment.PRICE_JOINS + """
                 WHERE mine.listing_id = ?
                 ORDER BY p.first_seen_at, p.id
                """, (rs, i) -> new ObjectListing(rs.getLong("id"), rs.getString("canonical_url"),
                instant(rs, "first_seen_at"), instant(rs, "last_seen_at"), rs.getBoolean("is_active"),
                rs.getBigDecimal("price_eur"), rs.getLong("id") == listingId), listingId);
    }

    private List<PricePoint> priceHistory(long listingId) {
        List<PricePoint> points = jdbc.query("""
                SELECT valid_from, amount_eur FROM property_price_history
                 WHERE listing_id = ? AND amount_eur IS NOT NULL ORDER BY valid_from, id
                """, (rs, i) -> new PricePoint(instant(rs, "valid_from"), rs.getBigDecimal("amount_eur")), listingId);
        List<PricePoint> changes = new ArrayList<>();
        for (PricePoint point : points) {
            if (changes.isEmpty() || changes.getLast().priceEur().compareTo(point.priceEur()) != 0) changes.add(point);
        }
        return changes;
    }

    private static Listing listing(Map<String, Object> row) {
        Function<String, Integer> integer = k -> row.get(k) == null ? null : ((Number) row.get(k)).intValue();
        String condition = (String) (row.get("renovation_level") != null ? row.get("renovation_level") : row.get("condition_normalized"));
        return new Listing(((Number) row.get("id")).longValue(), (String) row.get("source_listing_id"),
                (String) row.get("canonical_url"), (String) row.get("title"), Boolean.TRUE.equals(row.get("is_active")),
                timestamp(row.get("first_seen_at")), timestamp(row.get("last_seen_at")), (BigDecimal) row.get("total_area_m2"),
                integer.apply("rooms"), integer.apply("floor"), integer.apply("floors_total"),
                (BigDecimal) row.get("land_area_m2"), (String) row.get("region"), (String) row.get("city"),
                (String) row.get("district"), condition, (String) row.get("housing_stock"),
                (String) row.get("building_type"), (BigDecimal) row.get("price_eur"), (BigDecimal) row.get("price_original"),
                (String) row.get("currency"));
    }

    static String listingNumber(String input) {
        if (input == null || input.isBlank()) throw new IllegalArgumentException("Вставьте ссылку на объявление 999.md или его номер");
        Matcher matcher = LISTING_NUMBER.matcher(input.trim());
        if (!matcher.find()) throw new IllegalArgumentException("В ссылке не найден номер объявления 999.md");
        return matcher.group(1);
    }

    private static Double nullableDouble(JsonNode node, String field) {
        JsonNode value = node.path(field);
        return value.isNumber() ? value.asDouble() : null;
    }

    private static Double toDouble(Object value) {
        try {
            return value instanceof Number n ? n.doubleValue() : Double.parseDouble(value.toString().replace(',', '.'));
        } catch (NumberFormatException e) {
            return null;
        }
    }

    private static Instant timestamp(Object value) {
        return value instanceof Timestamp t ? t.toInstant() : value instanceof java.time.OffsetDateTime o ? o.toInstant() : null;
    }

    private static Instant instant(ResultSet rs, String column) throws SQLException {
        Timestamp value = rs.getTimestamp(column);
        return value == null ? null : value.toInstant();
    }
}
