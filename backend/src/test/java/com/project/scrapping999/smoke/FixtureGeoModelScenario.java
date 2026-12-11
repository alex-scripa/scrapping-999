package com.project.scrapping999.smoke;

import static org.assertj.core.api.Assertions.assertThat;

import com.project.scrapping999.data.GeoModelFeatureService;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.InputStream;
import java.security.MessageDigest;
import java.util.HexFormat;
import org.springframework.jdbc.core.JdbcTemplate;

/** Imported local POIs and versioned historical observations in the guarded ingestion database. */
final class FixtureGeoModelScenario {
    static void verify(FixtureSmokeSupport fixture) throws Exception {
        var jdbc = fixture.context.getBean(JdbcTemplate.class);
        JsonNode imported;
        try (InputStream input = FixtureGeoModelScenario.class.getResourceAsStream("/smoke/osm-import-output.json")) {
            assertThat(input).as("actual OSM importer output fixture").isNotNull();
            imported = new ObjectMapper().readTree(input);
        }
        String datasetSha = imported.path("sha256").asText();
        String sourceFile = imported.path("source_file").asText();
        int poiCount = imported.path("poi_count").asInt(-1);
        assertThat(sourceFile).isEqualTo("sample.osm");
        assertThat(imported.path("rows").size()).isEqualTo(poiCount);
        try (InputStream sample = FixtureGeoModelScenario.class.getResourceAsStream("/smoke/osm-sample.osm")) {
            assertThat(sample).as("source file used by the production importer").isNotNull();
            String sourceSha = HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(sample.readAllBytes()));
            assertThat(datasetSha).isEqualTo(sourceSha);
        }
        jdbc.update("INSERT INTO osm_poi_dataset (sha256,source_file,imported_at,poi_count) VALUES (?,?,now(),?)",
                datasetSha, sourceFile, poiCount);
        for (JsonNode poi : imported.path("rows")) {
            jdbc.update("""
                    INSERT INTO osm_poi (osm_type,osm_id,category,latitude,longitude)
                    VALUES (?,?,?,?,?)
                    """, poi.path("osm_type").asText(), poi.path("osm_id").asLong(), poi.path("category").asText(),
                    poi.path("latitude").decimalValue(), poi.path("longitude").decimalValue());
        }
        long target = 0;
        for (int index = 0; index < 4; index++) {
            String id = "geo-fixture-" + index;
            long listing = jdbc.queryForObject("""
                    INSERT INTO property_listing(source,source_listing_id,canonical_url,property_type,offer_type,title,
                        current_price_mdl,total_area_m2,rooms,latitude,longitude,location_precision,
                        is_active,availability_status,first_seen_at,last_seen_at)
                    VALUES ('SOURCE_999_MD',?,?,'APARTMENT','SALE','Geo fixture',?,100,2,?,28,'EXACT',
                        TRUE,'ACTIVE',TIMESTAMPTZ '2026-09-01 00:00:00Z',TIMESTAMPTZ '2026-09-10 00:00:00Z')
                    RETURNING id
                    """, Long.class, id, "https://fixture.invalid/" + id, 100000 * (index + 2),
                    new java.math.BigDecimal("47.000").add(new java.math.BigDecimal("0.001").multiply(java.math.BigDecimal.valueOf(index))));
            String at = index == 0 ? "2026-09-10T00:00:00Z" : "2026-09-01T00:00:00Z";
            long version = jdbc.queryForObject("""
                    INSERT INTO property_listing_version(listing_id,observed_at,fingerprint,payload,origin,lineage_key,review_status)
                    SELECT id,?::timestamptz,?,to_jsonb(p) || jsonb_build_object('raw_location',
                        jsonb_build_object('latitude',p.latitude,'longitude',p.longitude)), 'DETAIL',?,'CLEAR'
                    FROM property_listing p WHERE id=? RETURNING id
                    """, Long.class, at, id, id, listing);
            jdbc.update("UPDATE property_listing SET current_version_id=? WHERE id=?", version, listing);
            if (index == 0) target = listing;
        }
        var service = fixture.context.getBean(GeoModelFeatureService.class);
        var result = service.rebuild();
        assertThat(result.poiRows()).isEqualTo(poiCount);
        assertThat(result.osmDatasetSha256()).isEqualTo(datasetSha);
        var feature = jdbc.queryForMap("SELECT * FROM property_model_geo_feature WHERE listing_id=?", target);
        assertThat(feature.get("comparable_count_500m")).isEqualTo(3);
        assertThat(feature.get("median_price_per_m2_500m_mdl")).isEqualTo(new java.math.BigDecimal("4000.00"));
        assertThat(feature.get("nearest_school_m")).isEqualTo(0);
        assertThat(feature.get("nearest_park_m")).isEqualTo(188);
        assertThat(feature.get("nearest_transport_m")).isEqualTo(404);
        assertThat(feature.get("osm_dataset_sha256")).isEqualTo(datasetSha);
        assertThat(fixture.get("/api/v1/listings?isActive=true&q=geo-fixture").path("totalElements").asLong()).isEqualTo(4);
        var map = fixture.get("/api/v1/listings/map?zoom=16&propertyType=APARTMENT&offerType=SALE&activeOnly=true");
        long expectedMapped = jdbc.queryForObject("""
                SELECT count(*) FROM property_listing WHERE property_type='APARTMENT' AND offer_type='SALE'
                 AND is_active=TRUE AND availability_status='ACTIVE' AND reuse_review_pending=FALSE
                 AND latitude BETWEEN 45.35 AND 48.55 AND longitude BETWEEN 26.55 AND 30.25
                """, Long.class);
        assertThat(map.path("mappedListings").asLong()).isEqualTo(expectedMapped);
        long cellTotal = 0;
        for (var cell : map.path("cells")) cellTotal += cell.path("listingCount").asLong();
        assertThat(cellTotal).isEqualTo(expectedMapped);
        var before = jdbc.queryForList("""
                SELECT (to_jsonb(f)-'computed_at')::text FROM property_model_geo_feature f ORDER BY listing_id
                """, String.class);
        assertThat(service.rebuild().featureRows()).isEqualTo(result.featureRows());
        assertThat(jdbc.queryForList("""
                SELECT (to_jsonb(f)-'computed_at')::text FROM property_model_geo_feature f ORDER BY listing_id
                """, String.class)).containsExactlyElementsOf(before);
        System.out.println("FIXTURE_GEO_MODEL actualImporterRows=true importedDatasetSha=" + datasetSha
                + " versionedComparables=true temporalNeighbors=true repeatedRebuild=true");
    }
}
