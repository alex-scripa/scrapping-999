package com.project.scrapping999.api;

import java.math.BigDecimal;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Timestamp;
import java.time.Instant;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

/**
 * Медианные цены предложения по населённым пунктам и районам Кишинёва, плюс недельная динамика.
 * Две базы времени: новые объявления (неделя первого появления) и все объявления на рынке на конец недели
 * (цена берётся из истории цен на эту дату). Цены предложения, не сделки; фильтры правдоподобия считаются в EUR.
 */
@Service
public class MarketAnalyticsService {
    private static final Logger log = LoggerFactory.getLogger(MarketAnalyticsService.class);
    static final int MIN_POINT_LISTINGS = 5;
    static final int MIN_LOCATION_LISTINGS = 20;
    private static final Set<String> PROPERTY_TYPES = Set.of("APARTMENT", "HOUSE");
    private static final Set<String> OFFER_TYPES = Set.of("SALE", "RENT_MONTHLY", "RENT_DAILY");
    private static final Set<String> CURRENCIES = Set.of("EUR", "MDL");
    private static final String CHISINAU_CITY = "Кишинёв";

    private final JdbcTemplate jdbc;
    /**
     * Results change only with new collection. While a crawl runs the data version moves every few seconds, so an
     * entry is also kept for {@code minAge} regardless; weekly medians do not move noticeably within that window.
     */
    private final Map<Criteria, CacheEntry> cache = new java.util.concurrent.ConcurrentHashMap<>();
    private final java.time.Duration minAge;
    private final boolean warmupEnabled;

    private record CacheEntry(String version, Instant computedAt, MarketOverview overview) { }

    /** Weekly series start after the August first sweep and the 21–27 September catch-up backlog. */
    private final LocalDate seriesStart;

    public MarketAnalyticsService(JdbcTemplate jdbc,
                                  @Value("${market.series-start:2026-09-28}") LocalDate seriesStart,
                                  @Value("${market.cache-min-age:PT15M}") java.time.Duration minAge,
                                  @Value("${market.warmup-enabled:true}") boolean warmupEnabled) {
        this.jdbc = jdbc;
        this.warmupEnabled = warmupEnabled;
        this.seriesStart = seriesStart;
        this.minAge = minAge;
    }

    public record Criteria(String propertyType, String offerType, String currency) {
        public Criteria {
            propertyType = normalize(propertyType, "APARTMENT", PROPERTY_TYPES, "Тип недвижимости");
            offerType = normalize(offerType, "SALE", OFFER_TYPES, "Тип предложения");
            currency = normalize(currency, "EUR", CURRENCIES, "Валюта");
        }

        private static String normalize(String value, String fallback, Set<String> allowed, String label) {
            String result = value == null || value.isBlank() ? fallback : value.trim().toUpperCase(Locale.ROOT);
            if (!allowed.contains(result)) throw new IllegalArgumentException(label + ": недопустимое значение " + value);
            return result;
        }
    }

    public record LocationStat(String kind, String key, String label, long listings,
                               BigDecimal medianPrice, BigDecimal medianPricePerM2) { }

    public record Point(LocalDate week, long listings, BigDecimal medianPrice, BigDecimal medianPricePerM2,
                        boolean partial) { }

    public record IndexPoint(LocalDate week, long listings, BigDecimal index, BigDecimal low90, BigDecimal high90,
                             boolean partial) { }

    public record Series(String kind, String key, String label, List<Point> newListings, List<Point> activeListings,
                         List<IndexPoint> qualityIndex) { }

    public record MarketOverview(String propertyType, String offerType, String currency, Instant dataUntil,
                                 LocalDate seriesStart, int minimumPointListings, int minimumLocationListings,
                                 List<LocationStat> locations, List<Series> series) { }

    private record Limits(double minPrice, double maxPrice, double minPerM2, double maxPerM2, double maxArea) { }

    private static Limits limits(Criteria c) {
        double maxArea = "HOUSE".equals(c.propertyType()) ? 1000 : 350;
        return switch (c.offerType()) {
            case "SALE" -> new Limits(5_000, 1_500_000, 150, 8_000, maxArea);
            case "RENT_MONTHLY" -> new Limits(80, 5_000, 1, 60, maxArea);
            default -> new Limits(5, 500, 0.05, 10, maxArea);
        };
    }

    /** Listing price in the chosen currency plus the EUR value used for plausibility filters. */
    private static String baseCte(Criteria c) {
        boolean sale = "SALE".equals(c.offerType());
        String table = sale ? "property_sale_listing" : "property_rental_listing";
        String eur = sale ? "x.price_eur" : "x.rent_amount_eur";
        String mdl = sale ? "x.price_mdl" : "x.rent_amount_mdl";
        String basis = switch (c.offerType()) {
            case "SALE" -> "TOTAL_SALE";
            case "RENT_MONTHLY" -> "RENT_PER_MONTH";
            default -> "RENT_PER_DAY";
        };
        return """
                base AS (
                  SELECT p.id, p.first_seen_at, p.inactive_at, p.is_active, p.total_area_m2 AS area,
                         %s AS price_eur, %s AS price_out, '%s'::text AS basis,
                         p.region, p.city, p.district, p.rooms, p.floor, p.floors_total,
                         p.housing_stock, p.condition_normalized
                    FROM property_listing p
                    JOIN %s x ON x.listing_id = p.id
                   WHERE p.source = 'SOURCE_999_MD' AND p.parse_status = 'PARSED'
                     AND p.property_type = ? AND p.offer_type = ?
                     AND p.total_area_m2 BETWEEN 12 AND ?
                ),
                scoped AS (
                  SELECT b.*, s.kind, s.key
                    FROM base b
                    CROSS JOIN LATERAL (VALUES
                      ('ALL', 'all'),
                      ('MUNICIPALITY', CASE WHEN b.region LIKE 'Кишин%%' THEN 'chisinau' END),
                      ('CITY', NULLIF(b.city, '')),
                      ('DISTRICT', CASE WHEN b.region LIKE 'Кишин%%' AND b.city = '%s' THEN NULLIF(b.district, '') END)
                    ) AS s(kind, key)
                   WHERE s.key IS NOT NULL
                )
                """.formatted(eur, "MDL".equals(c.currency()) ? mdl : eur, basis, table, CHISINAU_CITY);
    }

    private Object[] baseArgs(Criteria c) {
        return new Object[] { c.propertyType(), c.offerType(), limits(c).maxArea() };
    }

    private static String plausible(String eur, String area) {
        return " " + eur + " BETWEEN ? AND ? AND " + eur + " / " + area + " BETWEEN ? AND ?\n";
    }

    private static Object[] plausibleArgs(Limits l) {
        return new Object[] { l.minPrice(), l.maxPrice(), l.minPerM2(), l.maxPerM2() };
    }

    private static Object[] concat(Object[]... parts) {
        List<Object> all = new ArrayList<>();
        for (Object[] part : parts) all.addAll(List.of(part));
        return all.toArray();
    }

    /** The combinations the «Цены и динамика» tab opens with; they are kept computed so the tab opens at once. */
    static final List<Criteria> WARM = List.of(
            new Criteria("APARTMENT", "SALE", "EUR"), new Criteria("APARTMENT", "RENT_MONTHLY", "EUR"),
            new Criteria("HOUSE", "SALE", "EUR"), new Criteria("HOUSE", "RENT_MONTHLY", "EUR"));

    /**
     * Computes the main combinations after start-up and again whenever collection changed the data, in the
     * background, so a visitor does not wait ~10 s for the first calculation. Combinations already opened by someone
     * are refreshed too.
     */
    @org.springframework.scheduling.annotation.Scheduled(
            initialDelayString = "${market.warmup-delay:PT20S}", fixedDelayString = "${market.warmup-interval:PT5M}")
    public void warmUp() {
        if (!warmupEnabled) return;
        java.util.Set<Criteria> all = new java.util.LinkedHashSet<>(WARM);
        all.addAll(cache.keySet());
        for (Criteria c : all) {
            try {
                long started = System.nanoTime();
                CacheEntry before = cache.get(c);
                refresh(c);
                if (before != cache.get(c)) log.info("Market overview {} refreshed in {} ms", c, (System.nanoTime() - started) / 1_000_000);
            } catch (RuntimeException exception) {
                log.warn("Market overview warm-up failed for {}: {}", c, exception.getClass().getSimpleName());
            }
        }
    }

    boolean isComputed(Criteria c) {
        return cache.containsKey(c);
    }

    public MarketOverview overview(Criteria c) {
        CacheEntry recent = cache.get(c);
        if (recent != null && recent.computedAt().plus(minAge).isAfter(Instant.now())) return recent.overview();
        return refresh(c);
    }

    private MarketOverview refresh(Criteria c) {
        String version = jdbc.queryForObject("""
                SELECT concat_ws('|', (SELECT max(id) FROM property_listing), (SELECT max(last_seen_at) FROM property_listing),
                                 (SELECT max(updated_at) FROM property_listing), (SELECT max(id) FROM property_price_history),
                                 (SELECT count(*) FROM property_listing))
                """, String.class);
        CacheEntry cached = cache.get(c);
        if (cached != null && cached.version().equals(version)) return cached.overview();
        Timestamp until = jdbc.queryForObject("SELECT max(last_seen_at) FROM property_listing", Timestamp.class);
        MarketOverview fresh = compute(c, until == null ? Instant.now() : until.toInstant());
        cache.put(c, new CacheEntry(version, Instant.now(), fresh));
        return fresh;
    }

    private MarketOverview compute(Criteria c, Instant dataUntil) {
        Limits l = limits(c);

        List<LocationStat> locations = jdbc.query("WITH " + baseCte(c) + """
                SELECT kind, key, count(*) AS listings,
                       percentile_cont(.5) WITHIN GROUP (ORDER BY price_out) AS median_price,
                       percentile_cont(.5) WITHIN GROUP (ORDER BY price_out / area) AS median_ppm
                  FROM scoped
                 WHERE is_active AND """ + plausible("price_eur", "area") + """
                 GROUP BY kind, key
                """, (rs, i) -> new LocationStat(rs.getString("kind"), rs.getString("key"), label(rs),
                rs.getLong("listings"), round(rs.getBigDecimal("median_price")), roundPerM2(rs.getBigDecimal("median_ppm"))),
                concat(baseArgs(c), plausibleArgs(l)));
        locations = locations.stream()
                .filter(s -> Set.of("ALL", "MUNICIPALITY").contains(s.kind()) || s.listings() >= MIN_LOCATION_LISTINGS)
                .sorted(Comparator.comparing((LocationStat s) -> kindOrder(s.kind())).thenComparing(s -> -s.listings()))
                .toList();
        Set<String> shown = new java.util.HashSet<>();
        locations.forEach(s -> shown.add(s.kind() + "|" + s.key()));

        Map<String, List<Point>> fresh = points(jdbc.query("WITH " + baseCte(c) + """
                SELECT kind, key, date_trunc('week', first_seen_at AT TIME ZONE 'Europe/Chisinau')::date AS week,
                       count(*) AS listings,
                       percentile_cont(.5) WITHIN GROUP (ORDER BY price_out) AS median_price,
                       percentile_cont(.5) WITHIN GROUP (ORDER BY price_out / area) AS median_ppm
                  FROM scoped
                 WHERE first_seen_at >= ? AND""" + plausible("price_eur", "area") + """
                 GROUP BY kind, key, week
                 ORDER BY week
                """, this::row, concat(baseArgs(c), new Object[] { startInstant() }, plausibleArgs(l))), dataUntil, shown);

        // Stock on the market at the end of each week; price = latest recorded price before that moment.
        String mdlHistory = "MDL".equals(c.currency()) ? "h.amount_mdl" : "h.amount_eur";
        Map<String, List<Point>> active = points(jdbc.query("WITH " + baseCte(c) + """
                , weeks AS (
                  SELECT w::date AS week, (w + INTERVAL '7 days') AS week_end
                    FROM generate_series(date_trunc('week', GREATEST(?::timestamptz, (SELECT min(first_seen_at) FROM base)) AT TIME ZONE 'Europe/Chisinau'),
                                         date_trunc('week', ?::timestamptz AT TIME ZONE 'Europe/Chisinau'),
                                         INTERVAL '1 week') AS w
                ),
                stock AS (
                  SELECT wk.week, s.kind, s.key, s.area,
                         COALESCE(hp.price_eur, s.price_eur) AS price_eur, COALESCE(hp.price_out, s.price_out) AS price_out
                    FROM weeks wk
                    JOIN scoped s ON s.first_seen_at < (wk.week_end AT TIME ZONE 'Europe/Chisinau')
                                 AND COALESCE(s.inactive_at, 'infinity') >= (wk.week_end AT TIME ZONE 'Europe/Chisinau')
                    LEFT JOIN LATERAL (
                      SELECT h.amount_eur AS price_eur, %s AS price_out
                        FROM property_price_history h
                       WHERE h.listing_id = s.id AND h.price_basis = s.basis
                         AND h.valid_from < (wk.week_end AT TIME ZONE 'Europe/Chisinau')
                       ORDER BY h.valid_from DESC, h.id DESC LIMIT 1
                    ) hp ON TRUE
                )
                SELECT kind, key, week, count(*) AS listings,
                       percentile_cont(.5) WITHIN GROUP (ORDER BY price_out) AS median_price,
                       percentile_cont(.5) WITHIN GROUP (ORDER BY price_out / area) AS median_ppm
                  FROM stock
                 WHERE """.formatted(mdlHistory) + plausible("price_eur", "area") + """
                 GROUP BY kind, key, week
                 ORDER BY week
                """, this::row, concat(baseArgs(c), new Object[] { startInstant(), Timestamp.from(dataUntil) }, plausibleArgs(l))),
                dataUntil, shown);

        Map<String, List<IndexPoint>> index = qualityIndex(c, l, dataUntil, shown);
        List<Series> series = locations.stream()
                .map(s -> new Series(s.kind(), s.key(), s.label(),
                        fresh.getOrDefault(s.kind() + "|" + s.key(), List.of()),
                        active.getOrDefault(s.kind() + "|" + s.key(), List.of()),
                        index.getOrDefault(s.kind() + "|" + s.key(), List.of())))
                .toList();
        return new MarketOverview(c.propertyType(), c.offerType(), c.currency(), dataUntil, seriesStart,
                MIN_POINT_LISTINGS, MIN_LOCATION_LISTINGS, locations, series);
    }

    static final int MIN_INDEX_ROWS = 300;

    private Timestamp startInstant() {
        return Timestamp.from(seriesStart.atStartOfDay(java.time.ZoneId.of("Europe/Chisinau")).toInstant());
    }

    /** Hedonic index of new listings per location with enough rows; quality controls follow the P-02 v2 study. */
    private Map<String, List<IndexPoint>> qualityIndex(Criteria c, Limits l, Instant dataUntil, Set<String> shown) {
        record Scoped(String id, HedonicIndexCalculator.Observation observation) { }
        List<Scoped> rows = jdbc.query("WITH " + baseCte(c) + """
                SELECT kind, key, date_trunc('week', first_seen_at AT TIME ZONE 'Europe/Chisinau')::date AS week,
                       ln(price_out) AS log_price, ln(area) AS log_area, rooms, floor, floors_total,
                       housing_stock, condition_normalized, region, city, district
                  FROM scoped
                 WHERE first_seen_at >= ? AND""" + plausible("price_eur", "area"),
                (rs, i) -> new Scoped(rs.getString("kind") + "|" + rs.getString("key"),
                        new HedonicIndexCalculator.Observation(rs.getObject("week", LocalDate.class),
                                rs.getDouble("log_price"), rs.getDouble("log_area"), java.util.Arrays.asList(
                                        roomBucket(rs.getObject("rooms", Integer.class)),
                                        floorPosition(rs.getObject("floor", Integer.class), rs.getObject("floors_total", Integer.class)),
                                        normalizeCategory(rs.getString("housing_stock")),
                                        normalizeCategory(rs.getString("condition_normalized")),
                                        place(rs.getString("region"), rs.getString("city"), rs.getString("district"))))),
                concat(baseArgs(c), new Object[] { startInstant() }, plausibleArgs(l)));
        Map<String, List<HedonicIndexCalculator.Observation>> byScope = new LinkedHashMap<>();
        for (Scoped row : rows) {
            if (shown.contains(row.id())) byScope.computeIfAbsent(row.id(), k -> new ArrayList<>()).add(row.observation());
        }
        LocalDate lastDay = dataUntil.atZone(java.time.ZoneId.of("Europe/Chisinau")).toLocalDate();
        Map<String, List<IndexPoint>> result = new LinkedHashMap<>();
        byScope.forEach((id, observations) -> {
            if (observations.size() < MIN_INDEX_ROWS) return;
            HedonicIndexCalculator.Result fit;
            try {
                fit = HedonicIndexCalculator.fit(observations);
            } catch (IllegalStateException e) {
                // A degenerate design for one place must not break the whole overview: that place gets no index.
                log.warn("Hedonic index skipped for {} {}: {}", c, id, e.getMessage());
                return;
            }
            result.put(id, fit.weeks().stream().map(w -> new IndexPoint(w.week(), w.listings(), scale2(w.index()),
                    scale2(w.low90()), scale2(w.high90()), w.week().plusDays(7).isAfter(lastDay))).toList());
        });
        return result;
    }

    private static BigDecimal scale2(double value) {
        return BigDecimal.valueOf(value).setScale(2, java.math.RoundingMode.HALF_UP);
    }

    private static String roomBucket(Integer rooms) {
        return rooms == null ? null : String.valueOf(Math.min(rooms, 5));
    }

    private static String floorPosition(Integer floor, Integer total) {
        if (floor == null || total == null) return null;
        return floor <= 1 ? "ground" : floor.equals(total) ? "top" : "middle";
    }

    private static String normalizeCategory(String value) {
        if (value == null || value.isBlank()) return null;
        String text = value.trim().toLowerCase(Locale.ROOT).replace('ё', 'е');
        // Latin look-alikes in Cyrillic labels (e.g. "eвроремонт").
        if (text.chars().anyMatch(ch -> ch >= 'а' && ch <= 'я')) {
            text = text.replace('a', 'а').replace('c', 'с').replace('e', 'е').replace('o', 'о').replace('p', 'р')
                    .replace('x', 'х').replace('y', 'у').replace('k', 'к').replace('m', 'м').replace('t', 'т');
        }
        return text;
    }

    private static String place(String region, String city, String district) {
        if (region != null && region.startsWith("Кишин")) return (district == null ? "" : district) + "|" + (city == null ? "" : city);
        return city;
    }

    private record Row(String kind, String key, LocalDate week, long listings, BigDecimal medianPrice, BigDecimal medianPpm) { }

    private Row row(ResultSet rs, int i) throws SQLException {
        return new Row(rs.getString("kind"), rs.getString("key"), rs.getObject("week", LocalDate.class),
                rs.getLong("listings"), rs.getBigDecimal("median_price"), rs.getBigDecimal("median_ppm"));
    }

    private static Map<String, List<Point>> points(List<Row> rows, Instant dataUntil, Set<String> shown) {
        LocalDate lastFullWeekEnd = dataUntil.atZone(java.time.ZoneId.of("Europe/Chisinau")).toLocalDate();
        Map<String, List<Point>> result = new LinkedHashMap<>();
        for (Row r : rows) {
            String id = r.kind() + "|" + r.key();
            if (!shown.contains(id)) continue;
            boolean reliable = r.listings() >= MIN_POINT_LISTINGS;
            boolean partial = !r.week().plusDays(7).isBefore(lastFullWeekEnd.plusDays(1));
            result.computeIfAbsent(id, k -> new ArrayList<>()).add(new Point(r.week(), r.listings(),
                    reliable ? round(r.medianPrice()) : null, reliable ? roundPerM2(r.medianPpm()) : null, partial));
        }
        return result;
    }

    private static String label(ResultSet rs) throws SQLException {
        String kind = rs.getString("kind");
        String key = rs.getString("key");
        return switch (kind) {
            case "ALL" -> "Вся Молдова";
            case "MUNICIPALITY" -> "Кишинёв (муниципий)";
            default -> key;
        };
    }

    private static int kindOrder(String kind) {
        return switch (kind) {
            case "ALL" -> 0;
            case "MUNICIPALITY" -> 1;
            case "CITY" -> 2;
            default -> 3;
        };
    }

    /** Rent per m2 is often a few EUR (or cents per day), so keep two decimals below 100. */
    private static BigDecimal roundPerM2(BigDecimal value) {
        if (value == null) return null;
        return value.abs().compareTo(BigDecimal.valueOf(100)) < 0
                ? value.setScale(2, java.math.RoundingMode.HALF_UP) : round(value);
    }

    private static BigDecimal round(BigDecimal value) {
        return value == null ? null : value.setScale(0, java.math.RoundingMode.HALF_UP);
    }
}
