package com.project.scrapping999.smoke;

import static org.assertj.core.api.Assertions.*;
import com.project.scrapping999.discovery.DiscoveryObservationService;
import java.sql.Timestamp;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Timeout;
import org.junit.jupiter.api.condition.EnabledIfSystemProperty;
import org.springframework.jdbc.core.JdbcTemplate;

@EnabledIfSystemProperty(named = "fixture.smoke.enabled", matches = "true")
class DiscoveryCleanupIsolationSmokeTest {
    private FixtureSmokeSupport prepared;
    @BeforeEach @Timeout(120) void start() throws Exception { prepared = new FixtureSmokeSupport("cleanup"); }
    @AfterEach void stop() { if (prepared != null) prepared.close(); }
    @Test @Timeout(30)
    void allHistoryRemainsVisibleAndLegacyPurgeCannotDelete() throws Exception {
        var fixture = prepared;
        {
            var jdbc = fixture.context.getBean(JdbcTemplate.class);
            var service = fixture.context.getBean(DiscoveryObservationService.class);
            UUID run = UUID.randomUUID();
            Instant now = Instant.now();
            jdbc.update("INSERT INTO scraping_run(id,run_type,source,status,started_at,catalog_segment,discovered_count,listing_cards_observed,unique_ids_observed) VALUES (?,'DISCOVERY','SOURCE_999_MD','SUCCESS',?,'FIXTURE',2,2,2)", run, Timestamp.from(now));
            for (String id : new String[]{"fixture-old", "fixture-recent"}) {
                service.record(run, id, 1, 1, id.equals("fixture-old") ? null : id);
                var observed = Timestamp.from(now.minus(id.equals("fixture-old") ? 3650 : 1, ChronoUnit.DAYS));
                jdbc.update("UPDATE discovery_listing_observation SET first_observed_at=?,last_observed_at=? WHERE scraping_run_id=? AND source_listing_id=?", observed, observed, run, id);
            }
            var aggregates = jdbc.queryForMap("SELECT * FROM scraping_run WHERE id=?", run);
            assertThat(jdbc.queryForObject("SELECT count(*) FROM discovery_listing_observation", Long.class)).isEqualTo(2);
            var before = fixture.get("/api/v1/scraping-runs/" + run + "/observations");
            assertThat(before.get("totalElements").asLong()).isEqualTo(2);
            assertThat(before.get("items").size()).isEqualTo(2);
            assertThat(before.get("sort").asText()).isEqualTo("pageAsc");
            var rows = jdbc.queryForList("SELECT * FROM discovery_listing_observation ORDER BY source_listing_id");
            String path = "/api/v1/scraping-runs/" + run + "/observations";
            var oldest = fixture.get(path + "?size=1&sort=observedAtAsc");
            var next = fixture.get(path + "?size=1&page=1&sort=observedAtAsc");
            assertThat(oldest.get("totalPages").asInt()).isEqualTo(2);
            assertThat(oldest.get("items").get(0).get("source_listing_id").asText()).isEqualTo("fixture-old");
            assertThat(next.get("items").get(0).get("source_listing_id").asText()).isEqualTo("fixture-recent");
            assertThat(fixture.get(path + "?size=1&sort=observedAtDesc").get("items").get(0)
                    .get("source_listing_id").asText()).isEqualTo("fixture-recent");
            for (String sort : new String[]{"titleAsc", "titleDesc"}) {
                var titles = fixture.get(path + "?sort=" + sort);
                assertThat(titles.get("items").get(0).get("source_listing_id").asText()).isEqualTo("fixture-recent");
                assertThat(titles.get("items").get(1).get("preview_title").isNull()).isTrue();
            }
            assertThat(fixture.audit().automatic.get()).isZero();
            assertThat(fixture.audit().explicit.get()).isZero();
            // Exercise the legacy public entry point under the existing isolation guard.
            fixture.audit().explicitPurge(service);
            assertThat(jdbc.queryForList("SELECT * FROM discovery_listing_observation ORDER BY source_listing_id")).isEqualTo(rows);
            assertThat(jdbc.queryForMap("SELECT * FROM scraping_run WHERE id=?", run)).isEqualTo(aggregates);
            assertThat(fixture.get(path)).isEqualTo(before);
            assertThat(fixture.audit().automatic.get()).isZero();
            assertThat(fixture.audit().explicit.get()).isEqualTo(1);
            assertThat(fixture.https.requests()).isEmpty();
            System.out.println("FIXTURE_RETENTION countBefore=2 countAfter=2 API=2 oldestAgeDays=3650 automaticCleanup=0 explicitLegacyPurge=1");
        }
    }
}
