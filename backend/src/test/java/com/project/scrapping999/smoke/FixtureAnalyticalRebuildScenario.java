package com.project.scrapping999.smoke;

import static org.assertj.core.api.Assertions.assertThat;

import com.project.scrapping999.data.DatasetProfileService;
import com.project.scrapping999.data.DerivedFeatureService;
import com.project.scrapping999.data.DuplicateDetectionService;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.springframework.jdbc.core.JdbcTemplate;

/** Tests analytical rebuilds inside the already guarded disposable ingestion lifecycle. */
final class FixtureAnalyticalRebuildScenario {
    static void verify(FixtureSmokeSupport fixture) throws Exception {
        var jdbc = fixture.context.getBean(JdbcTemplate.class);
        for (String id : List.of("candidate-a", "candidate-b", "different-house", "pending")) {
            jdbc.update("""
                    INSERT INTO property_listing(source, source_listing_id, canonical_url, property_type,
                        offer_type, title, description_sanitized, address_raw, city, street, street_number,
                        total_area_m2, rooms, floor, current_price_mdl, reuse_review_pending,
                        latitude, longitude, is_active, availability_status, first_seen_at, last_seen_at)
                    VALUES ('SOURCE_999_MD', ?, ?, ?, 'SALE', 'Synthetic identical apartment',
                        'Identical public features', 'Fixture street 10', 'Chisinau', 'Fixture street', '10',
                        60, 2, 3, 1000000, ?, 47.01, 28.86, TRUE, 'ACTIVE', now(), now())
                    """, id, "https://fixture.invalid/" + id,
                    id.equals("different-house") ? "HOUSE" : "APARTMENT", id.equals("pending"));
        }
        var sources = rows(jdbc, "property_listing");
        Map<String, List<String>> history = new LinkedHashMap<>();
        for (String table : List.of("property_listing_version", "property_listing_snapshot",
                "property_price_history", "property_listing_lifecycle_event")) {
            history.put(table, rows(jdbc, table));
        }
        var duplicates = fixture.context.getBean(DuplicateDetectionService.class);
        var first = duplicates.rebuild();
        assertThat(first.duplicateGroups()).isGreaterThanOrEqualTo(1);
        var groups = grouping(jdbc);
        String pair = jdbc.queryForObject("""
                SELECT a.object_id::text FROM property_object_listing_link a
                JOIN property_listing p ON p.id=a.listing_id WHERE p.source_listing_id='candidate-a'
                """, String.class);
        assertThat(jdbc.queryForObject("""
                SELECT object_id::text FROM property_object_listing_link l JOIN property_listing p ON p.id=l.listing_id
                 WHERE p.source_listing_id='candidate-b'
                """, String.class)).isEqualTo(pair);
        assertThat(jdbc.queryForObject("""
                SELECT count(*) FROM property_object_listing_link l JOIN property_listing p ON p.id=l.listing_id
                 WHERE p.source_listing_id='pending'
                """, Long.class)).isZero();
        assertThat(duplicates.rebuild()).isEqualTo(first);
        assertThat(grouping(jdbc)).containsExactlyElementsOf(groups);
        var features = fixture.context.getBean(DerivedFeatureService.class);
        assertThat(features.rebuild()).isPositive();
        var firstFeatures = jdbc.queryForList("""
                SELECT (to_jsonb(f) - 'computed_at')::text FROM property_listing_feature f ORDER BY listing_id
                """, String.class);
        features.rebuild();
        assertThat(jdbc.queryForList("""
                SELECT (to_jsonb(f) - 'computed_at')::text FROM property_listing_feature f ORDER BY listing_id
                """, String.class)).containsExactlyElementsOf(firstFeatures);
        assertThat(jdbc.queryForObject("""
                SELECT price_per_m2_mdl FROM property_listing_feature f JOIN property_listing p ON p.id=f.listing_id
                 WHERE p.source_listing_id='candidate-a'
                """, java.math.BigDecimal.class)).isEqualByComparingTo("16666.67");
        fixture.context.getBean(DatasetProfileService.class).generate();
        assertThat(rows(jdbc, "property_listing")).containsExactlyElementsOf(sources);
        history.forEach((table, before) -> assertThat(rows(jdbc, table)).as(table).containsExactlyElementsOf(before));
        System.out.println("FIXTURE_ANALYTICAL_REBUILD stableGroups=true pendingExcluded=true featureParity=true sourceAndHistoryPreserved=true");
    }

    private static List<String> rows(JdbcTemplate jdbc, String table) {
        return jdbc.queryForList("SELECT to_jsonb(t)::text FROM " + table + " t ORDER BY t.id", String.class);
    }

    private static List<String> grouping(JdbcTemplate jdbc) {
        return jdbc.queryForList("""
                SELECT p.source_listing_id || ':' || o.object_key FROM property_object_listing_link l
                 JOIN property_listing p ON p.id=l.listing_id JOIN property_object o ON o.id=l.object_id
                 ORDER BY p.source_listing_id
                """, String.class);
    }
}
