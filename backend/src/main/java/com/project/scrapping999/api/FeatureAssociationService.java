package com.project.scrapping999.api;

import com.project.scrapping999.domain.OfferType;
import com.project.scrapping999.domain.PropertyCategory;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

/** РџР°СЂРЅС‹Рµ Р·Р°РІРёСЃРёРјРѕСЃС‚Рё РїСЂРёР·РЅР°РєРѕРІ РЅР° РґРµС‚РµСЂРјРёРЅРёСЂРѕРІР°РЅРЅРѕР№ РІС‹Р±РѕСЂРєРµ Р±РµР· ML-Р·Р°РІРёСЃРёРјРѕСЃС‚РµР№ РІ backend. */
@Service
public class FeatureAssociationService {
    private static final int SAMPLE_LIMIT = 5000;
    private static final int MINIMUM_SAMPLE = 30;
    private static final int BINS = 10;
    private static final List<Feature> NUMERIC = List.of(
            new Feature("priceMdl", "Р¦РµРЅР° MDL"), new Feature("pricePerM2Mdl", "Р¦РµРЅР° Р·Р° РјВІ"),
            new Feature("totalAreaM2", "РћР±С‰Р°СЏ РїР»РѕС‰Р°РґСЊ"), new Feature("rooms", "РљРѕРјРЅР°С‚С‹"),
            new Feature("bathrooms", "РЎР°РЅСѓР·Р»С‹"), new Feature("floor", "Р­С‚Р°Р¶"),
            new Feature("floorsTotal", "Р­С‚Р°Р¶РµР№ РІ РґРѕРјРµ"), new Feature("livingAreaM2", "Р–РёР»Р°СЏ РїР»РѕС‰Р°РґСЊ"),
            new Feature("landAreaM2", "РџР»РѕС‰Р°РґСЊ СѓС‡Р°СЃС‚РєР°"), new Feature("amenityCount", "РљРѕР»РёС‡РµСЃС‚РІРѕ СѓРґРѕР±СЃС‚РІ"),
            new Feature("observationAgeDays", "Р’РѕР·СЂР°СЃС‚ РЅР°Р±Р»СЋРґРµРЅРёСЏ"),
            new Feature("distanceToCenterKm", "Р Р°СЃСЃС‚РѕСЏРЅРёРµ РґРѕ РљРёС€РёРЅС‘РІР°"),
            new Feature("nearbyListings1Km", "РћР±СЉСЏРІР»РµРЅРёР№ СЂСЏРґРѕРј")
    );
    private static final List<Feature> CATEGORICAL = List.of(
            new Feature("propertyType", "РўРёРї РЅРµРґРІРёР¶РёРјРѕСЃС‚Рё"), new Feature("region", "Р РµРіРёРѕРЅ"),
            new Feature("district", "Р Р°Р№РѕРЅ"), new Feature("renovationLevel", "Р РµРјРѕРЅС‚"),
            new Feature("buildingType", "РўРёРї Р·РґР°РЅРёСЏ"), new Feature("condition", "РЎРѕСЃС‚РѕСЏРЅРёРµ"),
            new Feature("sellerCategory", "РљР°С‚РµРіРѕСЂРёСЏ РїСЂРѕРґР°РІС†Р°"), new Feature("housingStock", "Р–РёР»РѕР№ С„РѕРЅРґ")
    );

    private final JdbcTemplate jdbc;

    public FeatureAssociationService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public AssociationOverview associations(AssociationCriteria criteria) {
        QueryParts query = where(criteria);
        List<Object> parameters = new ArrayList<>(query.parameters());
        parameters.add(SAMPLE_LIMIT);
        List<SampleRow> rows = jdbc.query("""
                SELECT pl.current_price_mdl,
                       pl.current_price_mdl / NULLIF(pl.total_area_m2, 0) AS price_per_m2_mdl,
                       pl.total_area_m2, pl.rooms, pl.bathrooms, pl.floor, pl.floors_total,
                       pl.living_area_m2, pl.land_area_m2,
                       feature.amenity_count, feature.observation_age_days,
                       geo.distance_to_chisinau_center_km, geo.nearby_listing_count_1km,
                       pl.property_type, pl.region, pl.district, pl.renovation_level,
                       pl.building_type, pl.condition_normalized, pl.seller_category, pl.housing_stock
                  FROM property_listing pl
                  LEFT JOIN property_listing_feature feature
                    ON feature.listing_id=pl.id AND feature.feature_version='feature-v1'
                  LEFT JOIN property_geo_enrichment geo ON geo.listing_id=pl.id
                """ + query.where() + " ORDER BY mod(pl.id, 9973), pl.id LIMIT ?",
                (rs, rowNum) -> new SampleRow(
                        new Double[]{number(rs.getObject("current_price_mdl")), number(rs.getObject("price_per_m2_mdl")),
                                number(rs.getObject("total_area_m2")), number(rs.getObject("rooms")),
                                number(rs.getObject("bathrooms")), number(rs.getObject("floor")),
                                number(rs.getObject("floors_total")), number(rs.getObject("living_area_m2")),
                                number(rs.getObject("land_area_m2")), number(rs.getObject("amenity_count")),
                                number(rs.getObject("observation_age_days")), number(rs.getObject("distance_to_chisinau_center_km")),
                                number(rs.getObject("nearby_listing_count_1km"))},
                        new String[]{text(rs.getString("property_type")), text(rs.getString("region")),
                                text(rs.getString("district")), text(rs.getString("renovation_level")),
                                text(rs.getString("building_type")), text(rs.getString("condition_normalized")),
                                text(rs.getString("seller_category")), text(rs.getString("housing_stock"))}),
                parameters.toArray());
        return new AssociationOverview(rows.size(), numericMatrix(rows, false), numericMatrix(rows, true),
                categoricalMatrix(rows), targetAssociations(rows));
    }

    private AssociationMatrix numericMatrix(List<SampleRow> rows, boolean spearman) {
        List<AssociationFeature> features = new ArrayList<>();
        for (int index = 0; index < NUMERIC.size(); index++) {
            int featureIndex = index;
            long present = rows.stream().filter(row -> row.numeric()[featureIndex] != null).count();
            features.add(new AssociationFeature(NUMERIC.get(index).code(), NUMERIC.get(index).label(), present));
        }
        List<AssociationCell> cells = new ArrayList<>();
        for (int x = 0; x < NUMERIC.size(); x++) {
            for (int y = 0; y < NUMERIC.size(); y++) {
                Pair pair = numericPair(rows, x, y);
                Double value = pair.size() < MINIMUM_SAMPLE ? null
                        : spearman ? pearson(ranks(pair.left()), ranks(pair.right())) : pearson(pair.left(), pair.right());
                cells.add(new AssociationCell(NUMERIC.get(x).code(), NUMERIC.get(y).code(), decimal(value), pair.size()));
            }
        }
        return new AssociationMatrix(features, cells, MINIMUM_SAMPLE, spearman ? "SPEARMAN" : "PEARSON");
    }

    private AssociationMatrix categoricalMatrix(List<SampleRow> rows) {
        List<AssociationFeature> features = new ArrayList<>();
        for (int index = 0; index < CATEGORICAL.size(); index++) {
            int featureIndex = index;
            long present = rows.stream().filter(row -> row.categorical()[featureIndex] != null).count();
            features.add(new AssociationFeature(CATEGORICAL.get(index).code(), CATEGORICAL.get(index).label(), present));
        }
        List<AssociationCell> cells = new ArrayList<>();
        for (int x = 0; x < CATEGORICAL.size(); x++) {
            for (int y = 0; y < CATEGORICAL.size(); y++) {
                CategoryPair pair = categoryPair(rows, x, y);
                Double value = pair.left().size() < MINIMUM_SAMPLE ? null : cramersV(pair.left(), pair.right());
                cells.add(new AssociationCell(CATEGORICAL.get(x).code(), CATEGORICAL.get(y).code(), decimal(value), pair.left().size()));
            }
        }
        return new AssociationMatrix(features, cells, MINIMUM_SAMPLE, "CRAMERS_V");
    }

    private List<TargetAssociation> targetAssociations(List<SampleRow> rows) {
        List<TargetAssociation> result = new ArrayList<>();
        int targetIndex = 1;
        for (int index = 0; index < NUMERIC.size(); index++) {
            if (index == targetIndex) continue;
            Pair pair = numericPair(rows, index, targetIndex);
            Double pearson = pair.size() < MINIMUM_SAMPLE ? null : pearson(pair.left(), pair.right());
            Double spearman = pair.size() < MINIMUM_SAMPLE ? null : pearson(ranks(pair.left()), ranks(pair.right()));
            Double mutualInformation = pair.size() < MINIMUM_SAMPLE ? null
                    : normalizedMutualInformation(quantileBins(pair.left()), quantileBins(pair.right()));
            Feature feature = NUMERIC.get(index);
            result.add(new TargetAssociation(feature.code(), feature.label(), "NUMERIC", decimal(pearson),
                    decimal(spearman), decimal(mutualInformation), pair.size()));
        }
        for (int index = 0; index < CATEGORICAL.size(); index++) {
            List<String> categories = new ArrayList<>();
            List<Double> target = new ArrayList<>();
            for (SampleRow row : rows) {
                if (row.categorical()[index] == null || row.numeric()[targetIndex] == null) continue;
                categories.add(row.categorical()[index]); target.add(row.numeric()[targetIndex]);
            }
            Double mutualInformation = categories.size() < MINIMUM_SAMPLE ? null
                    : normalizedMutualInformation(categoryIds(categories), quantileBins(target));
            Feature feature = CATEGORICAL.get(index);
            result.add(new TargetAssociation(feature.code(), feature.label(), "CATEGORICAL", null, null,
                    decimal(mutualInformation), categories.size()));
        }
        result.sort(Comparator.comparing((TargetAssociation value) -> value.mutualInformation() == null
                ? BigDecimal.valueOf(-1) : value.mutualInformation()).reversed());
        return result;
    }

    private Pair numericPair(List<SampleRow> rows, int leftIndex, int rightIndex) {
        List<Double> left = new ArrayList<>(), right = new ArrayList<>();
        for (SampleRow row : rows) {
            Double leftValue = row.numeric()[leftIndex], rightValue = row.numeric()[rightIndex];
            if (leftValue == null || rightValue == null || !Double.isFinite(leftValue) || !Double.isFinite(rightValue)) continue;
            left.add(leftValue); right.add(rightValue);
        }
        return new Pair(left, right);
    }

    private CategoryPair categoryPair(List<SampleRow> rows, int leftIndex, int rightIndex) {
        List<String> left = new ArrayList<>(), right = new ArrayList<>();
        for (SampleRow row : rows) {
            String leftValue = row.categorical()[leftIndex], rightValue = row.categorical()[rightIndex];
            if (leftValue == null || rightValue == null) continue;
            left.add(leftValue); right.add(rightValue);
        }
        return new CategoryPair(left, right);
    }

    private Double pearson(List<Double> left, List<Double> right) {
        if (left.size() != right.size() || left.size() < 2) return null;
        double leftMean = left.stream().mapToDouble(Double::doubleValue).average().orElse(0);
        double rightMean = right.stream().mapToDouble(Double::doubleValue).average().orElse(0);
        double numerator = 0, leftSquares = 0, rightSquares = 0;
        for (int index = 0; index < left.size(); index++) {
            double leftDelta = left.get(index) - leftMean, rightDelta = right.get(index) - rightMean;
            numerator += leftDelta * rightDelta;
            leftSquares += leftDelta * leftDelta; rightSquares += rightDelta * rightDelta;
        }
        double denominator = Math.sqrt(leftSquares * rightSquares);
        return denominator == 0 ? null : numerator / denominator;
    }

    private List<Double> ranks(List<Double> values) {
        Integer[] order = new Integer[values.size()];
        for (int index = 0; index < order.length; index++) order[index] = index;
        Arrays.sort(order, Comparator.comparingDouble(values::get));
        double[] ranks = new double[values.size()];
        int start = 0;
        while (start < order.length) {
            int end = start;
            while (end + 1 < order.length && Double.compare(values.get(order[start]), values.get(order[end + 1])) == 0) end++;
            double rank = (start + end + 2) / 2.0;
            for (int index = start; index <= end; index++) ranks[order[index]] = rank;
            start = end + 1;
        }
        List<Double> result = new ArrayList<>(values.size());
        for (double rank : ranks) result.add(rank);
        return result;
    }

    private Double cramersV(List<String> left, List<String> right) {
        Map<String, Integer> leftIds = ids(left), rightIds = ids(right);
        int[][] table = new int[leftIds.size()][rightIds.size()];
        int[] rowTotals = new int[leftIds.size()], columnTotals = new int[rightIds.size()];
        for (int index = 0; index < left.size(); index++) {
            int row = leftIds.get(left.get(index)), column = rightIds.get(right.get(index));
            table[row][column]++; rowTotals[row]++; columnTotals[column]++;
        }
        int n = left.size();
        double chiSquared = 0;
        for (int row = 0; row < table.length; row++) {
            for (int column = 0; column < table[row].length; column++) {
                double expected = (double) rowTotals[row] * columnTotals[column] / n;
                if (expected > 0) chiSquared += Math.pow(table[row][column] - expected, 2) / expected;
            }
        }
        int denominator = Math.min(leftIds.size() - 1, rightIds.size() - 1);
        return denominator <= 0 ? 1.0 : Math.sqrt((chiSquared / n) / denominator);
    }

    private List<Integer> quantileBins(List<Double> values) {
        List<Double> ranks = ranks(values);
        List<Integer> result = new ArrayList<>(ranks.size());
        for (Double rank : ranks) result.add(Math.min(BINS - 1, (int) Math.floor((rank - 1) / Math.max(1, values.size()) * BINS)));
        return result;
    }

    private List<Integer> categoryIds(List<String> values) {
        Map<String, Integer> ids = ids(values);
        return values.stream().map(ids::get).toList();
    }

    private Map<String, Integer> ids(List<String> values) {
        Map<String, Integer> result = new LinkedHashMap<>();
        for (String value : values) result.computeIfAbsent(value, ignored -> result.size());
        return result;
    }

    private Double normalizedMutualInformation(List<Integer> left, List<Integer> right) {
        if (left.size() != right.size() || left.isEmpty()) return null;
        Map<Integer, Integer> leftCounts = new HashMap<>(), rightCounts = new HashMap<>();
        Map<String, Integer> jointCounts = new HashMap<>();
        for (int index = 0; index < left.size(); index++) {
            leftCounts.merge(left.get(index), 1, Integer::sum); rightCounts.merge(right.get(index), 1, Integer::sum);
            jointCounts.merge(left.get(index) + ":" + right.get(index), 1, Integer::sum);
        }
        double n = left.size(), information = 0;
        for (Map.Entry<String, Integer> entry : jointCounts.entrySet()) {
            String[] pair = entry.getKey().split(":");
            double joint = entry.getValue() / n;
            double leftProbability = leftCounts.get(Integer.parseInt(pair[0])) / n;
            double rightProbability = rightCounts.get(Integer.parseInt(pair[1])) / n;
            information += joint * Math.log(joint / (leftProbability * rightProbability));
        }
        double denominator = Math.sqrt(entropy(leftCounts, n) * entropy(rightCounts, n));
        return denominator == 0 ? null : Math.min(1, information / denominator);
    }

    private double entropy(Map<Integer, Integer> counts, double total) {
        double result = 0;
        for (Integer count : counts.values()) { double probability = count / total; result -= probability * Math.log(probability); }
        return result;
    }

    private QueryParts where(AssociationCriteria criteria) {
        List<Object> parameters = new ArrayList<>();
        StringBuilder sql = new StringBuilder(" WHERE pl.reuse_review_pending=FALSE");
        if (criteria.propertyType() != null && !criteria.propertyType().isBlank()) {
            sql.append(" AND pl.property_type=?"); parameters.add(PropertyCategory.valueOf(criteria.propertyType().trim().toUpperCase(Locale.ROOT)).name());
        }
        if (criteria.offerType() != null && !criteria.offerType().isBlank()) {
            sql.append(" AND pl.offer_type=?"); parameters.add(OfferType.valueOf(criteria.offerType().trim().toUpperCase(Locale.ROOT)).name());
        }
        if (criteria.region() != null && !criteria.region().isBlank()) { sql.append(" AND pl.region ILIKE ?"); parameters.add("%" + criteria.region().trim() + "%"); }
        if (criteria.city() != null && !criteria.city().isBlank()) { sql.append(" AND pl.city ILIKE ?"); parameters.add("%" + criteria.city().trim() + "%"); }
        if (criteria.isActive() != null) { sql.append(" AND pl.is_active=?"); parameters.add(criteria.isActive()); }
        if (!Boolean.FALSE.equals(criteria.cleanDataset())) {
            sql.append(" AND pl.current_price_mdl>0 AND pl.total_area_m2 BETWEEN ? AND ? AND (pl.rooms IS NULL OR pl.rooms BETWEEN 1 AND 50)");
            parameters.add(criteria.minimumAreaM2() == null ? BigDecimal.valueOf(5) : criteria.minimumAreaM2());
            parameters.add(criteria.maximumAreaM2() == null ? BigDecimal.valueOf(5000) : criteria.maximumAreaM2());
        }
        return new QueryParts(sql.toString(), parameters);
    }

    private Double number(Object value) { return value instanceof Number number ? number.doubleValue() : null; }
    private String text(String value) { return value == null || value.isBlank() ? null : value.trim(); }
    private BigDecimal decimal(Double value) { return value == null || !Double.isFinite(value) ? null : BigDecimal.valueOf(value).setScale(4, RoundingMode.HALF_UP); }

    private record Feature(String code, String label) { }
    private record SampleRow(Double[] numeric, String[] categorical) { }
    private record Pair(List<Double> left, List<Double> right) { int size() { return left.size(); } }
    private record CategoryPair(List<String> left, List<String> right) { }
    private record QueryParts(String where, List<Object> parameters) { }

    public record AssociationCriteria(String propertyType, String offerType, String region, String city,
                                      Boolean isActive, Boolean cleanDataset, BigDecimal minimumAreaM2,
                                      BigDecimal maximumAreaM2) { }
    public record AssociationOverview(long sampleSize, AssociationMatrix pearson, AssociationMatrix spearman,
                                      AssociationMatrix categorical, List<TargetAssociation> targetAssociations) { }
    public record AssociationMatrix(List<AssociationFeature> features, List<AssociationCell> cells,
                                    int minimumSampleSize, String method) { }
    public record AssociationFeature(String code, String label, long present) { }
    public record AssociationCell(String x, String y, BigDecimal value, long sampleSize) { }
    public record TargetAssociation(String code, String label, String featureType, BigDecimal pearson,
                                    BigDecimal spearman, BigDecimal mutualInformation, long sampleSize) { }
}
