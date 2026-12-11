package com.project.scrapping999.api;

import com.project.scrapping999.domain.OfferType;
import com.project.scrapping999.domain.PropertyCategory;
import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

/** РЎРµСЂРІРµСЂРЅС‹Рµ Р°РіСЂРµРіР°С†РёРё РґР»СЏ РёРЅС‚РµСЂР°РєС‚РёРІРЅРѕРіРѕ EDA Р±РµР· РІС‹РіСЂСѓР·РєРё РІСЃРµР№ С‚Р°Р±Р»РёС†С‹ РІ Р±СЂР°СѓР·РµСЂ. */
@Service
public class EdaQueryService {
    private static final int HISTOGRAM_BINS = 12;
    private static final int SCATTER_LIMIT = 600;
    private static final int GEO_LIMIT = 900;
    private static final BigDecimal DEFAULT_MINIMUM_AREA_M2 = new BigDecimal("5");
    private static final BigDecimal DEFAULT_MAXIMUM_AREA_M2 = new BigDecimal("5000");
    private static final int MINIMUM_CORRELATION_SAMPLE = 30;

    private static final List<NumericFeature> CORRELATION_FEATURES = List.of(
            new NumericFeature("priceMdl", "Р¦РµРЅР° MDL", "pl.current_price_mdl"),
            new NumericFeature("pricePerM2Mdl", "Р¦РµРЅР° Р·Р° РјВІ", "pl.current_price_mdl / NULLIF(pl.total_area_m2, 0)"),
            new NumericFeature("totalAreaM2", "РћР±С‰Р°СЏ РїР»РѕС‰Р°РґСЊ", "pl.total_area_m2"),
            new NumericFeature("rooms", "РљРѕРјРЅР°С‚С‹", "pl.rooms"),
            new NumericFeature("bathrooms", "РЎР°РЅСѓР·Р»С‹", "pl.bathrooms"),
            new NumericFeature("floor", "Р­С‚Р°Р¶", "pl.floor"),
            new NumericFeature("floorsTotal", "Р­С‚Р°Р¶РµР№ РІ РґРѕРјРµ", "pl.floors_total"),
            new NumericFeature("livingAreaM2", "Р–РёР»Р°СЏ РїР»РѕС‰Р°РґСЊ", "pl.living_area_m2"),
            new NumericFeature("landAreaM2", "РџР»РѕС‰Р°РґСЊ СѓС‡Р°СЃС‚РєР°", "pl.land_area_m2")
    );

    private final JdbcTemplate jdbc;

    public EdaQueryService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public EdaOverview overview(EdaCriteria criteria) {
        validate(criteria);
        QueryParts source = where(criteria, false);
        QueryParts analysis = where(criteria, true);
        long sourceListings = count(source);
        EdaSummary summary = summary(analysis);
        return new EdaOverview(
                cleaning(source, criteria, sourceListings, summary.totalListings()),
                summary,
                histogram(analysis, "current_price_mdl", summary.minimumPriceMdl(), summary.priceP99Mdl()),
                histogram(analysis, "total_area_m2", summary.minimumAreaM2(), summary.areaP99M2()),
                grouped(analysis, "offer_type", 1, 10),
                grouped(analysis, "property_type", 1, 10),
                grouped(analysis, "region", 5, 12),
                groupedByRooms(analysis),
                completeness(source, sourceListings),
                scatter(analysis, summary.priceP99Mdl(), summary.areaP99M2()),
                outliers(analysis),
                timeSeries(analysis),
                priceChanges(analysis),
                boxPlots(analysis, "rooms"),
                boxPlots(analysis, "region"),
                correlations(analysis),
                geoPoints(analysis));
    }

    private void validate(EdaCriteria criteria) {
        BigDecimal minimum = minimumArea(criteria);
        BigDecimal maximum = maximumArea(criteria);
        if (minimum.signum() <= 0) {
            throw new IllegalArgumentException("РњРёРЅРёРјР°Р»СЊРЅР°СЏ РїР»РѕС‰Р°РґСЊ РґРѕР»Р¶РЅР° Р±С‹С‚СЊ Р±РѕР»СЊС€Рµ РЅСѓР»СЏ");
        }
        if (maximum.compareTo(minimum) <= 0) {
            throw new IllegalArgumentException("РњР°РєСЃРёРјР°Р»СЊРЅР°СЏ РїР»РѕС‰Р°РґСЊ РґРѕР»Р¶РЅР° Р±С‹С‚СЊ Р±РѕР»СЊС€Рµ РјРёРЅРёРјР°Р»СЊРЅРѕР№");
        }
    }

    private long count(QueryParts query) {
        Long value = jdbc.queryForObject("SELECT count(*) FROM property_listing pl" + query.where(),
                Long.class, query.parameters().toArray());
        return value == null ? 0 : value;
    }

    private DataCleaningSummary cleaning(QueryParts source, EdaCriteria criteria, long sourceListings, long includedListings) {
        BigDecimal minimum = minimumArea(criteria);
        BigDecimal maximum = maximumArea(criteria);
        List<Object> parameters = new ArrayList<>();
        parameters.add(minimum);
        parameters.add(maximum);
        parameters.addAll(source.parameters());
        Map<String, Object> row = jdbc.queryForMap("""
                SELECT count(*) FILTER (WHERE pl.current_price_mdl IS NULL) AS missing_price,
                       count(*) FILTER (WHERE pl.current_price_mdl <= 0) AS non_positive_price,
                       count(*) FILTER (WHERE pl.total_area_m2 IS NULL) AS missing_area,
                       count(*) FILTER (WHERE pl.total_area_m2 < ?) AS area_below_minimum,
                       count(*) FILTER (WHERE pl.total_area_m2 > ?) AS area_above_maximum,
                       count(*) FILTER (WHERE pl.rooms IS NOT NULL AND (pl.rooms < 1 OR pl.rooms > 50)) AS invalid_rooms
                  FROM property_listing pl
                """ + source.where(), parameters.toArray());
        List<ExclusionReason> reasons = List.of(
                reason("MISSING_PRICE", "РќРµ СѓРєР°Р·Р°РЅР° С†РµРЅР°", row),
                reason("NON_POSITIVE_PRICE", "Р¦РµРЅР° РјРµРЅСЊС€Рµ РёР»Рё СЂР°РІРЅР° РЅСѓР»СЋ", row),
                reason("MISSING_AREA", "РќРµ СѓРєР°Р·Р°РЅР° РѕР±С‰Р°СЏ РїР»РѕС‰Р°РґСЊ", row),
                reason("AREA_BELOW_MINIMUM", "РџР»РѕС‰Р°РґСЊ РјРµРЅСЊС€Рµ РІС‹Р±СЂР°РЅРЅРѕРіРѕ РјРёРЅРёРјСѓРјР°", row),
                reason("AREA_ABOVE_MAXIMUM", "РџР»РѕС‰Р°РґСЊ Р±РѕР»СЊС€Рµ РІС‹Р±СЂР°РЅРЅРѕРіРѕ РјР°РєСЃРёРјСѓРјР°", row),
                reason("INVALID_ROOMS", "РќРµРєРѕСЂСЂРµРєС‚РЅРѕРµ РєРѕР»РёС‡РµСЃС‚РІРѕ РєРѕРјРЅР°С‚", row));
        boolean applied = cleaningApplied(criteria);
        return new DataCleaningSummary(applied, sourceListings, includedListings,
                applied ? Math.max(0, sourceListings - includedListings) : 0,
                minimum, maximum, reasons);
    }

    private ExclusionReason reason(String code, String label, Map<String, Object> row) {
        String key = code.toLowerCase();
        return new ExclusionReason(code, label, ((Number) row.get(key)).longValue());
    }

    private EdaSummary summary(QueryParts query) {
        return jdbc.queryForObject("""
                SELECT count(*) AS total_listings,
                       count(current_price_mdl) FILTER (WHERE current_price_mdl > 0) AS priced_listings,
                       count(total_area_m2) FILTER (WHERE total_area_m2 > 0) AS listings_with_area,
                       avg(current_price_mdl) FILTER (WHERE current_price_mdl > 0) AS average_price_mdl,
                       (percentile_cont(0.25) WITHIN GROUP (ORDER BY current_price_mdl)
                           FILTER (WHERE current_price_mdl > 0))::numeric AS price_q1_mdl,
                       (percentile_cont(0.5) WITHIN GROUP (ORDER BY current_price_mdl)
                           FILTER (WHERE current_price_mdl > 0))::numeric AS median_price_mdl,
                       (percentile_cont(0.75) WITHIN GROUP (ORDER BY current_price_mdl)
                           FILTER (WHERE current_price_mdl > 0))::numeric AS price_q3_mdl,
                       (percentile_cont(0.99) WITHIN GROUP (ORDER BY current_price_mdl)
                           FILTER (WHERE current_price_mdl > 0))::numeric AS price_p99_mdl,
                       min(current_price_mdl) FILTER (WHERE current_price_mdl > 0) AS minimum_price_mdl,
                       max(current_price_mdl) FILTER (WHERE current_price_mdl > 0) AS maximum_price_mdl,
                       avg(total_area_m2) FILTER (WHERE total_area_m2 > 0) AS average_area_m2,
                       (percentile_cont(0.5) WITHIN GROUP (ORDER BY total_area_m2)
                           FILTER (WHERE total_area_m2 > 0))::numeric AS median_area_m2,
                       (percentile_cont(0.99) WITHIN GROUP (ORDER BY total_area_m2)
                           FILTER (WHERE total_area_m2 > 0))::numeric AS area_p99_m2,
                       min(total_area_m2) FILTER (WHERE total_area_m2 > 0) AS minimum_area_m2,
                       avg(current_price_mdl / NULLIF(total_area_m2, 0))
                           FILTER (WHERE current_price_mdl > 0 AND total_area_m2 > 0) AS average_price_per_m2_mdl,
                       (percentile_cont(0.5) WITHIN GROUP (ORDER BY current_price_mdl / NULLIF(total_area_m2, 0))
                           FILTER (WHERE current_price_mdl > 0 AND total_area_m2 > 0))::numeric AS median_price_per_m2_mdl
                  FROM property_listing pl
                """ + query.where(), (rs, rowNum) -> new EdaSummary(
                rs.getLong("total_listings"), rs.getLong("priced_listings"), rs.getLong("listings_with_area"),
                rs.getBigDecimal("average_price_mdl"), rs.getBigDecimal("median_price_mdl"),
                rs.getBigDecimal("price_q1_mdl"), rs.getBigDecimal("price_q3_mdl"),
                rs.getBigDecimal("price_p99_mdl"), rs.getBigDecimal("minimum_price_mdl"),
                rs.getBigDecimal("maximum_price_mdl"), rs.getBigDecimal("average_area_m2"),
                rs.getBigDecimal("median_area_m2"), rs.getBigDecimal("area_p99_m2"),
                rs.getBigDecimal("minimum_area_m2"), rs.getBigDecimal("average_price_per_m2_mdl"),
                rs.getBigDecimal("median_price_per_m2_mdl")), query.parameters().toArray());
    }

    private List<HistogramBin> histogram(QueryParts query, String column, BigDecimal lower, BigDecimal upper) {
        String safeColumn = switch (column) {
            case "current_price_mdl", "total_area_m2" -> column;
            default -> throw new IllegalArgumentException("Unsupported histogram column");
        };
        if (lower == null || upper == null) return List.of();
        if (lower.compareTo(upper) >= 0) {
            long count = jdbc.queryForObject("SELECT count(*) FROM property_listing pl" + query.where()
                    + " AND pl." + safeColumn + "=?", Long.class, append(query.parameters(), lower).toArray());
            return List.of(new HistogramBin(1, lower, upper, count));
        }
        List<Object> parameters = new ArrayList<>();
        parameters.add(lower);
        parameters.add(upper);
        parameters.add(HISTOGRAM_BINS);
        parameters.addAll(query.parameters());
        parameters.add(lower);
        parameters.add(upper);
        Map<Integer, Long> counts = new LinkedHashMap<>();
        jdbc.query("""
                SELECT LEAST(width_bucket(pl.%s, ?, ?, ?), %d) AS bucket, count(*) AS count
                  FROM property_listing pl%s
                   AND pl.%s >= ? AND pl.%s <= ?
                 GROUP BY 1 ORDER BY 1
                """.formatted(safeColumn, HISTOGRAM_BINS, query.where(), safeColumn, safeColumn),
                (org.springframework.jdbc.core.RowCallbackHandler) rs -> counts.put(rs.getInt("bucket"), rs.getLong("count")),
                parameters.toArray());
        BigDecimal step = upper.subtract(lower).divide(BigDecimal.valueOf(HISTOGRAM_BINS), MathContext.DECIMAL64);
        List<HistogramBin> bins = new ArrayList<>();
        for (int index = 1; index <= HISTOGRAM_BINS; index++) {
            BigDecimal from = lower.add(step.multiply(BigDecimal.valueOf(index - 1))).setScale(2, RoundingMode.HALF_UP);
            BigDecimal to = index == HISTOGRAM_BINS ? upper : lower.add(step.multiply(BigDecimal.valueOf(index))).setScale(2, RoundingMode.HALF_UP);
            bins.add(new HistogramBin(index, from, to, counts.getOrDefault(index, 0L)));
        }
        return bins;
    }

    private List<GroupStatistics> grouped(QueryParts query, String column, int minimumCount, int limit) {
        String safeColumn = switch (column) {
            case "offer_type", "property_type", "region" -> column;
            default -> throw new IllegalArgumentException("Unsupported EDA grouping");
        };
        List<Object> parameters = new ArrayList<>(query.parameters());
        parameters.add(minimumCount);
        parameters.add(limit);
        return jdbc.query("""
                SELECT COALESCE(NULLIF(TRIM(pl.%s), ''), 'UNKNOWN') AS group_key,
                       count(*) AS listing_count,
                       avg(pl.current_price_mdl) FILTER (WHERE pl.current_price_mdl > 0) AS average_price_mdl,
                       (percentile_cont(0.5) WITHIN GROUP (ORDER BY pl.current_price_mdl)
                           FILTER (WHERE pl.current_price_mdl > 0))::numeric AS median_price_mdl,
                       avg(pl.total_area_m2) FILTER (WHERE pl.total_area_m2 > 0) AS average_area_m2,
                       (percentile_cont(0.5) WITHIN GROUP (ORDER BY pl.current_price_mdl / NULLIF(pl.total_area_m2, 0))
                           FILTER (WHERE pl.current_price_mdl > 0 AND pl.total_area_m2 > 0))::numeric AS median_price_per_m2_mdl
                  FROM property_listing pl%s
                 GROUP BY 1 HAVING count(*) >= ?
                 ORDER BY listing_count DESC, group_key ASC
                 LIMIT ?
                """.formatted(safeColumn, query.where()), (rs, rowNum) -> group(rs), parameters.toArray());
    }

    private List<GroupStatistics> groupedByRooms(QueryParts query) {
        return jdbc.query("""
                SELECT CASE WHEN pl.rooms >= 6 THEN '6+' ELSE pl.rooms::text END AS group_key,
                       count(*) AS listing_count,
                       avg(pl.current_price_mdl) AS average_price_mdl,
                       (percentile_cont(0.5) WITHIN GROUP (ORDER BY pl.current_price_mdl))::numeric AS median_price_mdl,
                       avg(pl.total_area_m2) AS average_area_m2,
                       (percentile_cont(0.5) WITHIN GROUP (ORDER BY pl.current_price_mdl / NULLIF(pl.total_area_m2, 0)))::numeric AS median_price_per_m2_mdl
                  FROM property_listing pl%s
                   AND pl.rooms BETWEEN 1 AND 50
                 GROUP BY 1
                 ORDER BY CASE WHEN CASE WHEN pl.rooms >= 6 THEN '6+' ELSE pl.rooms::text END = '6+' THEN 99
                               ELSE (CASE WHEN pl.rooms >= 6 THEN '6+' ELSE pl.rooms::text END)::integer END
                """.formatted(query.where()), (rs, rowNum) -> group(rs), query.parameters().toArray());
    }

    private GroupStatistics group(java.sql.ResultSet rs) throws java.sql.SQLException {
        return new GroupStatistics(rs.getString("group_key"), rs.getLong("listing_count"),
                rs.getBigDecimal("average_price_mdl"), rs.getBigDecimal("median_price_mdl"),
                rs.getBigDecimal("average_area_m2"), rs.getBigDecimal("median_price_per_m2_mdl"));
    }

    private List<FieldCompleteness> completeness(QueryParts query, long total) {
        Map<String, Object> row = jdbc.queryForMap("""
                SELECT count(current_price_mdl) AS current_price_mdl,
                       count(total_area_m2) AS total_area_m2,
                       count(rooms) AS rooms,
                       count(NULLIF(TRIM(region), '')) AS region,
                       count(NULLIF(TRIM(city), '')) AS city,
                       count(NULLIF(TRIM(district), '')) AS district,
                       count(NULLIF(TRIM(renovation_level), '')) AS renovation_level,
                       count(floor) AS floor,
                       count(NULLIF(TRIM(seller_category), '')) AS seller_category,
                       count(latitude) FILTER (WHERE longitude IS NOT NULL) AS coordinates
                  FROM property_listing pl
                """ + query.where(), query.parameters().toArray());
        List<FieldCompleteness> result = new ArrayList<>();
        for (String field : List.of("current_price_mdl", "total_area_m2", "rooms", "region", "city", "district",
                "renovation_level", "floor", "seller_category", "coordinates")) {
            long present = ((Number) row.get(field)).longValue();
            BigDecimal percent = total == 0 ? BigDecimal.ZERO : BigDecimal.valueOf(present)
                    .multiply(BigDecimal.valueOf(100)).divide(BigDecimal.valueOf(total), 1, RoundingMode.HALF_UP);
            result.add(new FieldCompleteness(field, present, percent));
        }
        return result;
    }

    private List<ScatterPoint> scatter(QueryParts query, BigDecimal maximumPrice, BigDecimal maximumArea) {
        if (maximumPrice == null || maximumArea == null) return List.of();
        List<Object> parameters = new ArrayList<>(query.parameters());
        parameters.add(maximumPrice);
        parameters.add(maximumArea);
        parameters.add(SCATTER_LIMIT);
        return jdbc.query("""
                SELECT pl.id, pl.source_listing_id, pl.property_type, pl.offer_type, pl.region, pl.city,
                       pl.rooms, pl.total_area_m2, pl.current_price_mdl,
                       pl.current_price_mdl / NULLIF(pl.total_area_m2, 0) AS price_per_m2_mdl
                  FROM property_listing pl%s
                   AND pl.current_price_mdl > 0 AND pl.total_area_m2 > 0
                   AND pl.current_price_mdl <= ? AND pl.total_area_m2 <= ?
                 ORDER BY mod(pl.id, 997), pl.id
                 LIMIT ?
                """.formatted(query.where()), (rs, rowNum) -> new ScatterPoint(
                rs.getLong("id"), rs.getString("source_listing_id"), rs.getString("property_type"),
                rs.getString("offer_type"), rs.getString("region"), rs.getString("city"),
                rs.getObject("rooms", Integer.class), rs.getBigDecimal("total_area_m2"),
                rs.getBigDecimal("current_price_mdl"), rs.getBigDecimal("price_per_m2_mdl")), parameters.toArray());
    }

    private List<OutlierPoint> outliers(QueryParts query) {
        return jdbc.query("""
                WITH values AS (
                    SELECT pl.id, pl.source_listing_id, pl.title, pl.property_type, pl.offer_type,
                           pl.region, pl.city, pl.total_area_m2, pl.current_price_mdl,
                           pl.current_price_mdl / NULLIF(pl.total_area_m2, 0) AS price_per_m2_mdl
                      FROM property_listing pl%s
                       AND pl.current_price_mdl > 0 AND pl.total_area_m2 > 0
                ), bounds AS (
                    SELECT percentile_cont(0.25) WITHIN GROUP (ORDER BY price_per_m2_mdl) AS q1,
                           percentile_cont(0.5) WITHIN GROUP (ORDER BY price_per_m2_mdl) AS median,
                           percentile_cont(0.75) WITHIN GROUP (ORDER BY price_per_m2_mdl) AS q3
                      FROM values
                )
                SELECT values.*, abs(values.price_per_m2_mdl - bounds.median) AS deviation_mdl
                  FROM values CROSS JOIN bounds
                 WHERE values.price_per_m2_mdl < bounds.q1 - 1.5 * (bounds.q3 - bounds.q1)
                    OR values.price_per_m2_mdl > bounds.q3 + 1.5 * (bounds.q3 - bounds.q1)
                 ORDER BY deviation_mdl DESC, id
                 LIMIT 20
                """.formatted(query.where()), (rs, rowNum) -> new OutlierPoint(
                rs.getLong("id"), rs.getString("source_listing_id"), rs.getString("title"),
                rs.getString("property_type"), rs.getString("offer_type"), rs.getString("region"),
                rs.getString("city"), rs.getBigDecimal("total_area_m2"), rs.getBigDecimal("current_price_mdl"),
                rs.getBigDecimal("price_per_m2_mdl"), rs.getBigDecimal("deviation_mdl")), query.parameters().toArray());
    }

    private List<TimeSeriesPoint> timeSeries(QueryParts query) {
        return jdbc.query("""
                WITH daily AS (
                    SELECT pl.first_seen_at::date AS bucket_date,
                           count(*) AS new_listings,
                           (percentile_cont(0.5) WITHIN GROUP (ORDER BY pl.current_price_mdl))::numeric AS median_price_mdl,
                           (percentile_cont(0.5) WITHIN GROUP (ORDER BY pl.current_price_mdl / NULLIF(pl.total_area_m2, 0)))::numeric AS median_price_per_m2_mdl
                      FROM property_listing pl%s
                       AND pl.first_seen_at IS NOT NULL
                       AND pl.first_seen_at >= CURRENT_DATE - INTERVAL '89 days'
                     GROUP BY 1
                )
                SELECT bucket_date, new_listings,
                       sum(new_listings) OVER (ORDER BY bucket_date) AS cumulative_listings,
                       median_price_mdl, median_price_per_m2_mdl
                  FROM daily ORDER BY bucket_date
                """.formatted(query.where()), (rs, rowNum) -> new TimeSeriesPoint(
                rs.getObject("bucket_date", LocalDate.class), rs.getLong("new_listings"),
                rs.getLong("cumulative_listings"), rs.getBigDecimal("median_price_mdl"),
                rs.getBigDecimal("median_price_per_m2_mdl")), query.parameters().toArray());
    }

    private PriceChangeSummary priceChanges(QueryParts query) {
        return jdbc.queryForObject("""
                WITH histories AS (
                    SELECT ph.listing_id,
                           (array_agg(ph.amount_mdl ORDER BY ph.valid_from ASC))[1] AS first_price_mdl,
                           (array_agg(ph.amount_mdl ORDER BY ph.valid_from DESC))[1] AS last_price_mdl,
                           count(DISTINCT ph.amount_mdl) AS distinct_prices
                      FROM property_price_history ph
                      JOIN property_listing pl ON pl.id = ph.listing_id
                      JOIN property_listing_version v ON v.id=ph.listing_version_id
                      JOIN property_listing_version current ON current.id=pl.current_version_id%s
                       AND v.lineage_key=current.lineage_key AND v.review_status IN ('CLEAR','SAME','DIFFERENT')
                     GROUP BY ph.listing_id
                ), changes AS (
                    SELECT *, ((last_price_mdl - first_price_mdl) / NULLIF(first_price_mdl, 0) * 100) AS change_percent
                      FROM histories
                )
                SELECT count(*) AS listings_with_history,
                       count(*) FILTER (WHERE distinct_prices > 1) AS changed_listings,
                       count(*) FILTER (WHERE last_price_mdl < first_price_mdl) AS decreased_listings,
                       count(*) FILTER (WHERE last_price_mdl > first_price_mdl) AS increased_listings,
                       count(*) FILTER (WHERE last_price_mdl = first_price_mdl) AS unchanged_listings,
                       (percentile_cont(0.5) WITHIN GROUP (ORDER BY change_percent)
                           FILTER (WHERE distinct_prices > 1))::numeric AS median_change_percent,
                       min(change_percent) FILTER (WHERE distinct_prices > 1) AS largest_decrease_percent,
                       max(change_percent) FILTER (WHERE distinct_prices > 1) AS largest_increase_percent
                  FROM changes
                """.formatted(query.where()), (rs, rowNum) -> new PriceChangeSummary(
                rs.getLong("listings_with_history"), rs.getLong("changed_listings"),
                rs.getLong("decreased_listings"), rs.getLong("increased_listings"),
                rs.getLong("unchanged_listings"), rs.getBigDecimal("median_change_percent"),
                rs.getBigDecimal("largest_decrease_percent"), rs.getBigDecimal("largest_increase_percent")),
                query.parameters().toArray());
    }

    private List<BoxPlotStatistics> boxPlots(QueryParts query, String dimension) {
        String groupExpression;
        String groupCondition;
        String orderExpression;
        int limit;
        if ("rooms".equals(dimension)) {
            groupExpression = "CASE WHEN pl.rooms >= 6 THEN '6+' ELSE pl.rooms::text END";
            groupCondition = "pl.rooms BETWEEN 1 AND 50";
            orderExpression = "CASE WHEN group_key = '6+' THEN 99 ELSE group_key::integer END";
            limit = 10;
        } else if ("region".equals(dimension)) {
            groupExpression = "TRIM(pl.region)";
            groupCondition = "NULLIF(TRIM(pl.region), '') IS NOT NULL";
            orderExpression = "sample_size DESC, group_key";
            limit = 12;
        } else {
            throw new IllegalArgumentException("Unsupported box plot dimension");
        }
        List<Object> parameters = new ArrayList<>(query.parameters());
        parameters.add(limit);
        return jdbc.query("""
                WITH source AS (
                    SELECT %s AS group_key,
                           pl.current_price_mdl / NULLIF(pl.total_area_m2, 0) AS metric_value
                      FROM property_listing pl%s
                       AND %s
                       AND pl.current_price_mdl > 0 AND pl.total_area_m2 > 0
                ), stats AS (
                    SELECT group_key, count(*) AS sample_size,
                           min(metric_value) AS minimum,
                           (percentile_cont(0.25) WITHIN GROUP (ORDER BY metric_value))::numeric AS q1,
                           (percentile_cont(0.5) WITHIN GROUP (ORDER BY metric_value))::numeric AS median,
                           (percentile_cont(0.75) WITHIN GROUP (ORDER BY metric_value))::numeric AS q3,
                           max(metric_value) AS maximum
                      FROM source GROUP BY group_key HAVING count(*) >= 5
                )
                SELECT group_key, sample_size,
                       greatest(minimum, q1 - 1.5 * (q3 - q1)) AS lower_whisker,
                       q1, median, q3,
                       least(maximum, q3 + 1.5 * (q3 - q1)) AS upper_whisker
                  FROM stats ORDER BY %s LIMIT ?
                """.formatted(groupExpression, query.where(), groupCondition, orderExpression),
                (rs, rowNum) -> new BoxPlotStatistics(rs.getString("group_key"), rs.getLong("sample_size"),
                        rs.getBigDecimal("lower_whisker"), rs.getBigDecimal("q1"), rs.getBigDecimal("median"),
                        rs.getBigDecimal("q3"), rs.getBigDecimal("upper_whisker")), parameters.toArray());
    }

    private CorrelationMatrix correlations(QueryParts query) {
        StringBuilder select = new StringBuilder("SELECT ");
        for (int index = 0; index < CORRELATION_FEATURES.size(); index++) {
            if (index > 0) select.append(", ");
            select.append("count(f").append(index).append(") AS coverage_").append(index);
        }
        int pairIndex = 0;
        for (int x = 0; x < CORRELATION_FEATURES.size(); x++) {
            for (int y = x + 1; y < CORRELATION_FEATURES.size(); y++) {
                select.append(", corr(f").append(x).append("::double precision, f").append(y)
                        .append("::double precision) AS correlation_").append(pairIndex)
                        .append(", count(*) FILTER (WHERE f").append(x).append(" IS NOT NULL AND f")
                        .append(y).append(" IS NOT NULL) AS sample_").append(pairIndex);
                pairIndex++;
            }
        }
        StringBuilder dataset = new StringBuilder(" WITH dataset AS (SELECT ");
        for (int index = 0; index < CORRELATION_FEATURES.size(); index++) {
            if (index > 0) dataset.append(", ");
            dataset.append(CORRELATION_FEATURES.get(index).expression()).append(" AS f").append(index);
        }
        dataset.append(" FROM property_listing pl").append(query.where()).append(") ");
        Map<String, Object> row = jdbc.queryForMap(dataset + select.toString() + " FROM dataset", query.parameters().toArray());

        List<CorrelationFeature> features = new ArrayList<>();
        for (int index = 0; index < CORRELATION_FEATURES.size(); index++) {
            NumericFeature definition = CORRELATION_FEATURES.get(index);
            features.add(new CorrelationFeature(definition.code(), definition.label(),
                    ((Number) row.get("coverage_" + index)).longValue()));
        }
        List<CorrelationCell> cells = new ArrayList<>();
        for (int index = 0; index < features.size(); index++) {
            long coverage = features.get(index).present();
            cells.add(new CorrelationCell(features.get(index).code(), features.get(index).code(),
                    coverage >= 2 ? BigDecimal.ONE : null, coverage));
        }
        pairIndex = 0;
        for (int x = 0; x < features.size(); x++) {
            for (int y = x + 1; y < features.size(); y++) {
                long sampleSize = ((Number) row.get("sample_" + pairIndex)).longValue();
                Object rawValue = row.get("correlation_" + pairIndex);
                BigDecimal value = rawValue == null || sampleSize < MINIMUM_CORRELATION_SAMPLE ? null
                        : BigDecimal.valueOf(((Number) rawValue).doubleValue()).setScale(4, RoundingMode.HALF_UP);
                cells.add(new CorrelationCell(features.get(x).code(), features.get(y).code(), value, sampleSize));
                cells.add(new CorrelationCell(features.get(y).code(), features.get(x).code(), value, sampleSize));
                pairIndex++;
            }
        }
        return new CorrelationMatrix(features, cells, MINIMUM_CORRELATION_SAMPLE);
    }

    private List<GeoPoint> geoPoints(QueryParts query) {
        List<Object> parameters = new ArrayList<>(query.parameters());
        parameters.add(GEO_LIMIT);
        return jdbc.query("""
                SELECT pl.id, pl.source_listing_id, pl.property_type, pl.region, pl.city,
                       pl.latitude, pl.longitude, pl.current_price_mdl,
                       pl.current_price_mdl / NULLIF(pl.total_area_m2, 0) AS price_per_m2_mdl
                  FROM property_listing pl%s
                   AND pl.latitude BETWEEN 45 AND 49 AND pl.longitude BETWEEN 26 AND 31
                 ORDER BY mod(pl.id, 991), pl.id
                 LIMIT ?
                """.formatted(query.where()), (rs, rowNum) -> new GeoPoint(
                rs.getLong("id"), rs.getString("source_listing_id"), rs.getString("property_type"),
                rs.getString("region"), rs.getString("city"), rs.getBigDecimal("latitude"),
                rs.getBigDecimal("longitude"), rs.getBigDecimal("current_price_mdl"),
                rs.getBigDecimal("price_per_m2_mdl")), parameters.toArray());
    }

    private QueryParts where(EdaCriteria criteria, boolean withCleaning) {
        List<Object> parameters = new ArrayList<>();
        StringBuilder sql = new StringBuilder(" WHERE pl.reuse_review_pending=FALSE");
        if (criteria.propertyType() != null && !criteria.propertyType().isBlank()) {
            sql.append(" AND pl.property_type=?");
            parameters.add(PropertyCategory.valueOf(criteria.propertyType().trim().toUpperCase()).name());
        }
        if (criteria.offerType() != null && !criteria.offerType().isBlank()) {
            sql.append(" AND pl.offer_type=?");
            parameters.add(OfferType.valueOf(criteria.offerType().trim().toUpperCase()).name());
        }
        if (criteria.region() != null && !criteria.region().isBlank()) {
            sql.append(" AND pl.region ILIKE ?");
            parameters.add("%" + criteria.region().trim() + "%");
        }
        if (criteria.city() != null && !criteria.city().isBlank()) {
            sql.append(" AND pl.city ILIKE ?");
            parameters.add("%" + criteria.city().trim() + "%");
        }
        if (criteria.isActive() != null) {
            sql.append(" AND pl.is_active=?");
            parameters.add(criteria.isActive());
        }
        if (withCleaning && cleaningApplied(criteria)) {
            sql.append(" AND pl.current_price_mdl > 0")
                    .append(" AND pl.total_area_m2 BETWEEN ? AND ?")
                    .append(" AND (pl.rooms IS NULL OR pl.rooms BETWEEN 1 AND 50)");
            parameters.add(minimumArea(criteria));
            parameters.add(maximumArea(criteria));
        }
        return new QueryParts(sql.toString(), parameters);
    }

    private boolean cleaningApplied(EdaCriteria criteria) {
        return !Boolean.FALSE.equals(criteria.cleanDataset());
    }

    private BigDecimal minimumArea(EdaCriteria criteria) {
        return criteria.minimumAreaM2() == null ? DEFAULT_MINIMUM_AREA_M2 : criteria.minimumAreaM2();
    }

    private BigDecimal maximumArea(EdaCriteria criteria) {
        return criteria.maximumAreaM2() == null ? DEFAULT_MAXIMUM_AREA_M2 : criteria.maximumAreaM2();
    }

    private List<Object> append(List<Object> source, Object value) {
        List<Object> result = new ArrayList<>(source);
        result.add(value);
        return result;
    }

    private record NumericFeature(String code, String label, String expression) { }
    private record QueryParts(String where, List<Object> parameters) { }

    public record EdaCriteria(String propertyType, String offerType, String region, String city, Boolean isActive,
                              Boolean cleanDataset, BigDecimal minimumAreaM2, BigDecimal maximumAreaM2) { }

    public record EdaOverview(DataCleaningSummary cleaning, EdaSummary summary,
                              List<HistogramBin> priceHistogram, List<HistogramBin> areaHistogram,
                              List<GroupStatistics> byOfferType, List<GroupStatistics> byPropertyType,
                              List<GroupStatistics> byRegion, List<GroupStatistics> byRooms,
                              List<FieldCompleteness> completeness, List<ScatterPoint> scatter,
                              List<OutlierPoint> outliers, List<TimeSeriesPoint> timeSeries,
                              PriceChangeSummary priceChanges, List<BoxPlotStatistics> pricePerM2ByRooms,
                              List<BoxPlotStatistics> pricePerM2ByRegion, CorrelationMatrix correlations,
                              List<GeoPoint> geoPoints) { }

    public record DataCleaningSummary(boolean applied, long sourceListings, long includedListings,
                                      long excludedListings, BigDecimal minimumAreaM2, BigDecimal maximumAreaM2,
                                      List<ExclusionReason> reasons) { }
    public record ExclusionReason(String code, String label, long count) { }
    public record EdaSummary(long totalListings, long pricedListings, long listingsWithArea,
                             BigDecimal averagePriceMdl, BigDecimal medianPriceMdl, BigDecimal priceQ1Mdl,
                             BigDecimal priceQ3Mdl, BigDecimal priceP99Mdl, BigDecimal minimumPriceMdl,
                             BigDecimal maximumPriceMdl, BigDecimal averageAreaM2, BigDecimal medianAreaM2,
                             BigDecimal areaP99M2, BigDecimal minimumAreaM2, BigDecimal averagePricePerM2Mdl,
                             BigDecimal medianPricePerM2Mdl) { }
    public record HistogramBin(int index, BigDecimal from, BigDecimal to, long count) { }
    public record GroupStatistics(String key, long count, BigDecimal averagePriceMdl, BigDecimal medianPriceMdl,
                                  BigDecimal averageAreaM2, BigDecimal medianPricePerM2Mdl) { }
    public record FieldCompleteness(String field, long present, BigDecimal coveragePercent) { }
    public record ScatterPoint(long id, String sourceListingId, String propertyType, String offerType,
                               String region, String city, Integer rooms, BigDecimal areaM2,
                               BigDecimal priceMdl, BigDecimal pricePerM2Mdl) { }
    public record OutlierPoint(long id, String sourceListingId, String title, String propertyType,
                               String offerType, String region, String city, BigDecimal areaM2,
                               BigDecimal priceMdl, BigDecimal pricePerM2Mdl, BigDecimal deviationMdl) { }
    public record TimeSeriesPoint(LocalDate date, long newListings, long cumulativeListings,
                                  BigDecimal medianPriceMdl, BigDecimal medianPricePerM2Mdl) { }
    public record PriceChangeSummary(long listingsWithHistory, long changedListings, long decreasedListings,
                                     long increasedListings, long unchangedListings, BigDecimal medianChangePercent,
                                     BigDecimal largestDecreasePercent, BigDecimal largestIncreasePercent) { }
    public record BoxPlotStatistics(String key, long count, BigDecimal lowerWhisker, BigDecimal q1,
                                    BigDecimal median, BigDecimal q3, BigDecimal upperWhisker) { }
    public record CorrelationFeature(String code, String label, long present) { }
    public record CorrelationCell(String x, String y, BigDecimal value, long sampleSize) { }
    public record CorrelationMatrix(List<CorrelationFeature> features, List<CorrelationCell> cells,
                                    int minimumSampleSize) { }
    public record GeoPoint(long id, String sourceListingId, String propertyType, String region, String city,
                           BigDecimal latitude, BigDecimal longitude, BigDecimal priceMdl,
                           BigDecimal pricePerM2Mdl) { }
}
