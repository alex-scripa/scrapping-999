package com.project.scrapping999.data;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** Пересчёт пространственных признаков для ML из локальной OSM-выгрузки и исторических снимков. */
@Service
public class GeoModelFeatureService {
    private static final String[] RADIUS_LABELS = {"500m", "1km", "3km"};
    private static final String[] POI_LABELS = {
            "school", "kindergarten", "transport", "supermarket", "pharmacy", "park", "healthcare"};
    private final JdbcTemplate jdbc;
    private final DataHistoryBackfillService history;
    private final GeoModelFeatureCalculator calculator = new GeoModelFeatureCalculator();

    public GeoModelFeatureService(JdbcTemplate jdbc, DataHistoryBackfillService history) {
        this.jdbc = jdbc;
        this.history = history;
    }

    @Transactional
    public RebuildResult rebuild() {
        history.ensureCoverage();
        List<Dataset> datasets = jdbc.query("""
                SELECT sha256, poi_count FROM osm_poi_dataset ORDER BY imported_at DESC LIMIT 1
                """, (rs, row) -> new Dataset(rs.getString("sha256"), rs.getInt("poi_count")));
        if (datasets.isEmpty() || datasets.getFirst().poiCount() == 0) {
            throw new IllegalStateException("Сначала импортируйте локальную выгрузку OSM в osm_poi");
        }
        Dataset dataset = datasets.getFirst();
        List<GeoModelFeatureCalculator.Listing> listings = jdbc.query("""
                SELECT p.id, p.property_type, p.total_area_m2, p.latitude, p.longitude, l.object_id
                 FROM property_listing p
                  LEFT JOIN property_object_listing_link l ON l.listing_id = p.id
                 WHERE p.reuse_review_pending=FALSE AND p.latitude BETWEEN 45 AND 49 AND p.longitude BETWEEN 26 AND 31
                   AND p.location_precision = 'EXACT'
                """, (rs, row) -> new GeoModelFeatureCalculator.Listing(
                rs.getLong("id"), rs.getString("property_type"),
                rs.getBigDecimal("total_area_m2") == null ? Double.NaN
                        : rs.getBigDecimal("total_area_m2").doubleValue(),
                rs.getDouble("latitude"), rs.getDouble("longitude"),
                rs.getObject("object_id", Long.class)));
        List<GeoModelFeatureCalculator.Observation> observations = jdbc.query("""
                SELECT event.id, event.listing_id, event.captured_at, event.offer_type,
                       event.current_price_mdl, event.is_active, event.sample,
                       event.area_m2, event.latitude, event.longitude, event.price_as_of,
                       event.rooms, event.building_type, event.condition
                  FROM (
                    SELECT s.id, s.listing_id, s.captured_at, s.offer_type,
                           s.current_price_mdl, s.is_active, TRUE AS sample,
                           COALESCE((s.typed_features->>'total_area_m2')::double precision,
                                    (s.typed_features->>'totalAreaM2')::double precision) AS area_m2,
                           (s.raw_location->>'latitude')::double precision AS latitude,
                           (s.raw_location->>'longitude')::double precision AS longitude,
                           COALESCE(price_period.valid_from, s.captured_at) AS price_as_of,
                           CASE WHEN s.typed_features->>'rooms' ~ '^[0-9]{1,2}$'
                                THEN (s.typed_features->>'rooms')::integer END AS rooms,
                           COALESCE(NULLIF(s.typed_features->>'building_type', ''),
                                    NULLIF(s.typed_features->>'buildingType', '')) AS building_type,
                           COALESCE(NULLIF(s.typed_features->>'condition_normalized', ''),
                                    NULLIF(s.typed_features->>'condition', '')) AS condition
                      FROM (
                        SELECT id, id AS listing_version_id, listing_id, observed_at AS captured_at,
                               payload->>'offer_type' AS offer_type,
                               (payload->>'current_price_mdl')::numeric AS current_price_mdl,
                               (payload->>'is_active')::boolean AS is_active,
                               jsonb_build_object('total_area_m2',payload->'total_area_m2',
                                 'rooms',payload->'rooms','building_type',payload->'building_type',
                                 'condition_normalized',payload->'condition_normalized') AS typed_features,
                               payload->'raw_location' AS raw_location
                          FROM property_listing_version WHERE origin='DETAIL'
                      ) s
                      JOIN property_listing_version v ON v.id=s.listing_version_id AND v.review_status IN ('CLEAR','SAME','DIFFERENT')
                      JOIN property_listing current_listing ON current_listing.id=s.listing_id AND current_listing.reuse_review_pending=FALSE
                      JOIN property_listing_version current_version ON current_version.id=current_listing.current_version_id AND current_version.lineage_key=v.lineage_key
                      LEFT JOIN LATERAL (
                          SELECT history.valid_from
                            FROM property_price_history history
                           WHERE history.listing_id = s.listing_id AND history.listing_version_id=s.listing_version_id
                             AND history.amount_mdl = s.current_price_mdl
                             AND history.price_basis = CASE s.offer_type
                                 WHEN 'SALE' THEN 'TOTAL_SALE'
                                 WHEN 'RENT_MONTHLY' THEN 'RENT_PER_MONTH'
                                 WHEN 'RENT_DAILY' THEN 'RENT_PER_DAY'
                                 ELSE 'UNKNOWN'
                             END
                             AND history.valid_from <= s.captured_at
                             AND history.valid_to >= s.captured_at
                           ORDER BY history.valid_from DESC, history.id DESC
                           LIMIT 1
                      ) price_period ON TRUE
                    UNION ALL
                    SELECT -e.id, e.listing_id, e.occurred_at,
                           'UNKNOWN'::varchar AS offer_type, NULL::numeric AS current_price_mdl,
                           FALSE AS is_active, FALSE AS sample,
                           NULL::double precision AS area_m2,
                           NULL::double precision AS latitude,
                           NULL::double precision AS longitude,
                           NULL::timestamptz AS price_as_of,
                           NULL::integer AS rooms,
                           NULL::text AS building_type,
                           NULL::text AS condition
                      FROM property_listing_lifecycle_event e
                     WHERE e.event_type = 'DEACTIVATED'
                  ) event
                 ORDER BY event.captured_at, event.id
                """, (rs, row) -> new GeoModelFeatureCalculator.Observation(
                rs.getLong("id"), rs.getLong("listing_id"),
                rs.getTimestamp("captured_at").toInstant(), rs.getString("offer_type"),
                rs.getBigDecimal("current_price_mdl") == null ? null
                        : rs.getBigDecimal("current_price_mdl").doubleValue(), rs.getBoolean("is_active"),
                rs.getBoolean("sample"), rs.getObject("area_m2", Double.class),
                rs.getObject("latitude", Double.class), rs.getObject("longitude", Double.class),
                rs.getTimestamp("price_as_of") == null ? null : rs.getTimestamp("price_as_of").toInstant(),
                rs.getObject("rooms", Integer.class), rs.getString("building_type"), rs.getString("condition")));
        List<GeoModelFeatureCalculator.Poi> pois = jdbc.query("""
                SELECT category, latitude, longitude FROM osm_poi
                """, (rs, row) -> new GeoModelFeatureCalculator.Poi(
                GeoModelFeatureCalculator.Category.valueOf(rs.getString("category")),
                rs.getDouble("latitude"), rs.getDouble("longitude")));
        if (pois.size() != dataset.poiCount()) {
            throw new IllegalStateException("Число OSM POI не совпадает с метаданными импорта");
        }
        List<GeoModelFeatureCalculator.Feature> features = calculator.calculate(listings, observations, pois);
        Timestamp now = Timestamp.from(Instant.now());
        List<Object[]> rows = new ArrayList<>(features.size());
        for (GeoModelFeatureCalculator.Feature feature : features) {
            rows.add(featureValues(feature, dataset.sha256(), now));
        }
        jdbc.update("DELETE FROM property_model_geo_feature");
        List<String> columns = featureColumns();
        String placeholders = String.join(", ", Collections.nCopies(columns.size(), "?"));
        String insert = "INSERT INTO property_model_geo_feature (" + String.join(", ", columns)
                + ") VALUES (" + placeholders + ")";
        for (int start = 0; start < rows.size(); start += 1_000) {
            jdbc.batchUpdate(insert, rows.subList(start, Math.min(start + 1_000, rows.size())));
        }
        return new RebuildResult(features.size(), pois.size(), dataset.sha256(), now.toInstant());
    }

    public Map<String, Object> overview() {
        return jdbc.queryForMap("""
                SELECT (SELECT count(*) FROM osm_poi) AS poi_rows,
                       (SELECT count(*) FROM property_model_geo_feature) AS feature_rows,
                       (SELECT count(*) FROM property_model_geo_feature
                         WHERE median_price_per_m2_3km_mdl IS NOT NULL) AS with_comparables,
                       (SELECT count(*) FROM property_model_geo_feature
                         WHERE nearest_transport_m IS NOT NULL) AS with_transport,
                       (SELECT max(computed_at) FROM property_model_geo_feature) AS last_computed_at,
                       (SELECT sha256 FROM osm_poi_dataset ORDER BY imported_at DESC LIMIT 1) AS latest_osm_sha256
                """);
    }

    private BigDecimal decimal(Double value) {
        return value == null ? null : BigDecimal.valueOf(value).setScale(2, RoundingMode.HALF_UP);
    }

    private Integer nearest(GeoModelFeatureCalculator.Feature feature, GeoModelFeatureCalculator.Category category) {
        return feature.nearestMeters().get(category);
    }

    private int count(GeoModelFeatureCalculator.Feature feature, GeoModelFeatureCalculator.Category category) {
        return feature.poiCounts1km().getOrDefault(category, 0);
    }

    private Object[] featureValues(GeoModelFeatureCalculator.Feature feature, String osmSha, Timestamp now) {
        List<Object> values = new ArrayList<>();
        values.add(feature.listingId());
        values.add(GeoModelFeatureCalculator.METHOD_VERSION);
        values.add(Timestamp.from(feature.asOf()));
        values.add(osmSha);
        for (int radius = 0; radius < RADIUS_LABELS.length; radius++) values.add(feature.comparableCounts()[radius]);
        for (int radius = 0; radius < RADIUS_LABELS.length; radius++) values.add(decimal(feature.medianPrices()[radius]));
        for (int window = 0; window < GeoModelFeatureCalculator.PRICE_AGE_WINDOWS_DAYS.length; window++) {
            for (int radius = 0; radius < RADIUS_LABELS.length; radius++) {
                values.add(feature.windowComparableCounts()[window][radius]);
            }
            for (int radius = 0; radius < RADIUS_LABELS.length; radius++) {
                values.add(decimal(feature.windowMedianPrices()[window][radius]));
            }
        }
        for (int radius = 0; radius < RADIUS_LABELS.length; radius++) values.add(decimal(feature.weightedMedianPrices()[radius]));
        for (int radius = 0; radius < RADIUS_LABELS.length; radius++) values.add(feature.youngestComparableAges()[radius]);
        for (int radius = 0; radius < RADIUS_LABELS.length; radius++) values.add(feature.medianComparableAges()[radius]);
        for (int radius = 0; radius < RADIUS_LABELS.length; radius++) values.add(feature.similarComparableCounts()[radius]);
        for (int radius = 0; radius < RADIUS_LABELS.length; radius++) values.add(decimal(feature.similarMedianPrices()[radius]));
        for (String category : POI_LABELS) values.add(nearest(feature, category(category)));
        for (String category : POI_LABELS) values.add(count(feature, category(category)));
        for (String category : POI_LABELS) {
            int[] bands = feature.poiCountBands().get(category(category));
            values.add(bands[0]);
            values.add(bands[1]);
            values.add(bands[2]);
        }
        values.add(now);
        return values.toArray();
    }

    private List<String> featureColumns() {
        List<String> columns = new ArrayList<>(List.of("listing_id", "method_version", "feature_as_of", "osm_dataset_sha256"));
        for (String radius : RADIUS_LABELS) columns.add("comparable_count_" + radius);
        for (String radius : RADIUS_LABELS) columns.add("median_price_per_m2_" + radius + "_mdl");
        for (int days : GeoModelFeatureCalculator.PRICE_AGE_WINDOWS_DAYS) {
            for (String radius : RADIUS_LABELS) columns.add("comparable_count_" + radius + "_" + days + "d");
            for (String radius : RADIUS_LABELS) columns.add("median_price_per_m2_" + radius + "_" + days + "d_mdl");
        }
        for (String radius : RADIUS_LABELS) columns.add("weighted_median_price_per_m2_" + radius + "_mdl");
        for (String radius : RADIUS_LABELS) columns.add("youngest_comparable_price_age_days_" + radius);
        for (String radius : RADIUS_LABELS) columns.add("median_comparable_price_age_days_" + radius);
        for (String radius : RADIUS_LABELS) columns.add("similar_comparable_count_" + radius);
        for (String radius : RADIUS_LABELS) columns.add("median_similar_price_per_m2_" + radius + "_mdl");
        for (String category : POI_LABELS) columns.add("nearest_" + category + "_m");
        for (String category : POI_LABELS) columns.add(category + "_count_1km");
        for (String category : POI_LABELS) {
            columns.add(category + "_count_0_250m");
            columns.add(category + "_count_250_500m");
            columns.add(category + "_count_500m_1km");
        }
        columns.add("computed_at");
        return columns;
    }

    private GeoModelFeatureCalculator.Category category(String label) {
        return GeoModelFeatureCalculator.Category.valueOf(label.toUpperCase(java.util.Locale.ROOT));
    }

    private record Dataset(String sha256, int poiCount) { }
    public record RebuildResult(long featureRows, long poiRows, String osmDatasetSha256, Instant completedAt) { }
}
