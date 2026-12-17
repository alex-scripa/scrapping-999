package com.project.scrapping999.data;

import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@Testcontainers(disabledWithoutDocker = true)
class GeoModelFeatureServiceIntegrationTest {
    @Container static final PostgreSQLContainer<?> POSTGRES = new PostgreSQLContainer<>("postgres:17-alpine");
    private static final String DATASET_SHA = "0123456789abcdef".repeat(4);

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
    }

    @Autowired private JdbcTemplate jdbc;
    @Autowired private GeoModelFeatureService service;

    @BeforeEach
    void setUp() {
        jdbc.update("DELETE FROM property_model_geo_feature");
        jdbc.update("DELETE FROM osm_poi");
        jdbc.update("DELETE FROM osm_poi_dataset");
        jdbc.update("TRUNCATE property_listing CASCADE"); // V20 versions are immutable and RESTRICT row deletes
    }

    @Test
    void persistsHistoricalComparablesAndPoiFeaturesIdempotently() {
        jdbc.update("INSERT INTO osm_poi_dataset (sha256, source_file, imported_at, poi_count) "
                + "VALUES (?, 'fixture.osm', CURRENT_TIMESTAMP, 2)", DATASET_SHA);
        jdbc.update("INSERT INTO osm_poi VALUES ('NODE', 1, 'SCHOOL', 47.005, 28.0)");
        jdbc.update("INSERT INTO osm_poi VALUES ('WAY', 2, 'PARK', 47.020, 28.0)");

        long target = listing("target", "47.000", 700_000);
        listing("first", "47.001", 200_000);
        listing("second", "47.002", 300_000);
        listing("third", "47.003", 400_000);

        var result = service.rebuild();
        assertThat(result.featureRows()).isEqualTo(4);
        assertThat(result.poiRows()).isEqualTo(2);
        assertThat(result.osmDatasetSha256()).isEqualTo(DATASET_SHA);
        var row = jdbc.queryForMap("SELECT * FROM property_model_geo_feature WHERE listing_id = ?", target);
        assertThat(row.get("comparable_count_500m")).isEqualTo(3);
        assertThat(row.get("median_price_per_m2_500m_mdl")).isEqualTo(new BigDecimal("3000.00"));
        assertThat((Integer) row.get("nearest_school_m")).isBetween(550, 560);
        assertThat(row.get("school_count_1km")).isEqualTo(1);
        assertThat(row.get("school_count_0_250m")).isEqualTo(0);
        assertThat(row.get("school_count_250_500m")).isEqualTo(0);
        assertThat(row.get("school_count_500m_1km")).isEqualTo(1);
        assertThat(row.get("park_count_1km")).isEqualTo(0);
        assertThat(row.get("comparable_count_500m_30d")).isEqualTo(3);
        assertThat(row.get("median_price_per_m2_500m_30d_mdl")).isEqualTo(new BigDecimal("3000.00"));
        assertThat(row.get("similar_comparable_count_500m")).isEqualTo(3);
        assertThat(row.get("median_similar_price_per_m2_500m_mdl")).isEqualTo(new BigDecimal("3000.00"));
        assertThat(row.get("median_comparable_price_age_days_500m")).isEqualTo(16);
        assertThat(service.overview().get("feature_rows")).isEqualTo(4L);
        assertThat(service.overview().get("latest_osm_sha256")).isEqualTo(DATASET_SHA);
        assertThat(service.rebuild().featureRows()).isEqualTo(4);
        assertThat(jdbc.queryForObject("SELECT count(*) FROM property_model_geo_feature", Integer.class)).isEqualTo(4);
    }

    private long listing(String sourceId, String latitude, int price) {
        Long id = jdbc.queryForObject("""
                INSERT INTO property_listing (
                    source, source_listing_id, canonical_url, property_type, offer_type,
                    current_price_mdl, total_area_m2, latitude, longitude, location_precision,
                    first_seen_at, last_seen_at, last_scraped_at
                ) VALUES ('SOURCE_999_MD', ?, ?, 'APARTMENT', 'SALE', ?, 100, ?, 28.0, 'EXACT',
                          TIMESTAMPTZ '2026-09-01 00:00:00+00',
                          TIMESTAMPTZ '2026-09-10 00:00:00+00',
                          TIMESTAMPTZ '2026-09-10 00:00:00+00')
                RETURNING id
                """, Long.class, sourceId, "https://999.md/ru/" + sourceId,
                BigDecimal.valueOf(price), new BigDecimal(latitude));
        String capturedAt = sourceId.equals("target") ? "2026-09-10 00:00:00+00" : "2026-09-01 00:00:00+00";
        // Since V20 the feature builder reads retained listing versions, not raw snapshots.
        Long versionId = jdbc.queryForObject("""
                INSERT INTO property_listing_version (
                    listing_id, observed_at, fingerprint, payload, origin, lineage_key, review_status
                ) VALUES (?, ?::timestamptz, ?, jsonb_build_object(
                    'offer_type', 'SALE', 'current_price_mdl', ?::numeric, 'is_active', TRUE,
                    'total_area_m2', 100, 'rooms', 2, 'building_type', 'PANEL', 'condition_normalized', 'GOOD',
                    'raw_location', jsonb_build_object('latitude', ?::numeric, 'longitude', 28.0)),
                    'DETAIL', ?, 'CLEAR')
                RETURNING id
                """, Long.class, id, capturedAt, "geo-" + sourceId, BigDecimal.valueOf(price),
                new BigDecimal(latitude), "lineage-" + sourceId);
        jdbc.update("UPDATE property_listing SET current_version_id=? WHERE id=?", versionId, id);
        jdbc.update("""
                INSERT INTO property_listing_snapshot (
                    listing_id, content_fingerprint, captured_at, last_observed_at,
                    offer_type, current_price_mdl, is_active, typed_features, listing_version_id
                ) VALUES (?, ?, ?::timestamptz, ?::timestamptz, 'SALE', ?, TRUE,
                          '{"totalAreaM2":100,"rooms":2,"buildingType":"PANEL","condition":"GOOD"}'::jsonb, ?)
                """, id, "geo-" + sourceId, capturedAt, capturedAt, BigDecimal.valueOf(price), versionId);
        String priceStartedAt = sourceId.equals("target")
                ? "2026-09-05 00:00:00+00" : "2026-08-25 00:00:00+00";
        jdbc.update("""
                INSERT INTO property_price_history (
                    listing_id, amount, currency, amount_mdl, price_basis, exchange_rate,
                    exchange_rate_date, exchange_rate_source, valid_from, valid_to, observed_at, listing_version_id
                ) VALUES (?, ?, 'MDL', ?, 'TOTAL_SALE', 1, DATE '2026-09-01', 'FIXTURE',
                          ?::timestamptz, TIMESTAMPTZ '2026-09-20 00:00:00+00', ?::timestamptz, ?)
                """, id, BigDecimal.valueOf(price), BigDecimal.valueOf(price), priceStartedAt, capturedAt, versionId);
        return id;
    }
}
