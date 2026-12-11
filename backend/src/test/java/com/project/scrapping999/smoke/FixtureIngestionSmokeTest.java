package com.project.scrapping999.smoke;

import com.project.scrapping999.data.DatasetProfileService;
import com.project.scrapping999.data.DuplicateDetectionService;
import static org.assertj.core.api.Assertions.*;
import com.project.scrapping999.discovery.DiscoveryUpsertCommand;
import com.project.scrapping999.discovery.DiscoveryUpsertService;
import com.project.scrapping999.domain.ListingSource;
import com.project.scrapping999.domain.OfferType;
import com.project.scrapping999.domain.PropertyCategory;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.ArrayList;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Timeout;
import org.junit.jupiter.api.condition.EnabledIfSystemProperty;
import org.springframework.jdbc.core.JdbcTemplate;

@EnabledIfSystemProperty(named = "fixture.smoke.enabled", matches = "true")
class FixtureIngestionSmokeTest {
    private FixtureSmokeSupport prepared;
    @BeforeEach @Timeout(120) void start() throws Exception { prepared = new FixtureSmokeSupport("ingest"); }
    @AfterEach void stop() { if (prepared != null) prepared.close(); }
    @Test @Timeout(30)
    void upsertHttpsDetailBnmPersistenceAndGetApi() throws Exception {
        var fixture = prepared;
        {
            fixture.proveProductionTlsClient();
            var jdbc = fixture.context.getBean(JdbcTemplate.class);
            var discovery = fixture.context.getBean(DiscoveryUpsertService.class);
            var command = new DiscoveryUpsertCommand(ListingSource.SOURCE_999_MD, "fixture-sale-1",
                    fixture.base + "/detail/fixture-sale-1", "Fixture apartment privacy-canary@example.invalid", new BigDecimal("119000"),
                    "EUR", PropertyCategory.APARTMENT, OfferType.SALE, "FIXTURE");
            discovery.upsert(command);
            discovery.upsert(command);
            assertThat(jdbc.queryForObject("SELECT count(*) FROM listing_discovery_queue WHERE source='SOURCE_999_MD' AND source_listing_id='fixture-sale-1'", Long.class)).isEqualTo(1);
            assertThat(jdbc.queryForObject("SELECT status FROM listing_discovery_queue", String.class)).isEqualTo("PENDING");
            verifyAsyncDetailJob(fixture, jdbc);
            assertThat(fixture.https.count("/detail/fixture-sale-1")).isEqualTo(1);
            assertThat(fixture.https.count("/bnm")).isEqualTo(1);
            assertThat(fixture.https.requests()).hasSize(2);
            assertThat(fixture.https.unmatched()).isEmpty();
            assertThat(jdbc.queryForObject("SELECT status FROM listing_discovery_queue", String.class)).isEqualTo("COMPLETED");
            for (String table : new String[]{"property_listing", "property_sale_listing", "property_price_history", "property_listing_snapshot"})
                assertThat(jdbc.queryForObject("SELECT count(*) FROM " + table, Long.class)).as(table).isEqualTo(1);
            assertThat(jdbc.queryForObject("SELECT count(*) FROM property_rental_listing", Long.class)).isZero();
            assertThat(jdbc.queryForObject("SELECT count(*) FROM property_listing_lifecycle_event WHERE event_type='FIRST_SEEN'", Long.class)).isEqualTo(1);
            assertThat(jdbc.queryForObject("SELECT source_price_amount FROM property_listing", BigDecimal.class)).isEqualByComparingTo("119000");
            assertThat(jdbc.queryForObject("SELECT source_currency FROM property_listing", String.class)).isEqualTo("EUR");
            assertThat(jdbc.queryForObject("SELECT current_price_mdl FROM property_listing", BigDecimal.class)).isEqualByComparingTo("2380000");
            assertThat(jdbc.queryForObject("SELECT bnm_exchange_rate FROM property_listing", BigDecimal.class)).isEqualByComparingTo("20");
            assertThat(jdbc.queryForObject("SELECT total_area_m2 FROM property_listing", BigDecimal.class)).isEqualByComparingTo("57");
            assertThat(jdbc.queryForObject("SELECT bnm_rate_date FROM property_listing", LocalDate.class))
                    .isEqualTo(LocalDate.of(2026, 11, 3));
            Long id = jdbc.queryForObject("SELECT id FROM property_listing WHERE source='SOURCE_999_MD' AND source_listing_id='fixture-sale-1'", Long.class);
            var page = fixture.get("/api/v1/listings?page=0&size=1&sort=firstSeenAtAsc");
            assertThat(page.get("totalElements").asLong()).isEqualTo(1);
            assertThat(page.get("items").size()).isEqualTo(1);
            assertThat(page.get("items").get(0).get("sourceListingId").asText()).isEqualTo("fixture-sale-1");
            var detail = fixture.get("/api/v1/listings/" + id);
            assertThat(detail.get("source_listing_id").asText()).isEqualTo("fixture-sale-1");
            assertThat(detail.get("offer_type").asText()).isEqualTo("SALE");
            assertThat(detail.get("source_currency").asText()).isEqualTo("EUR");
            assertThat(detail.get("source_price_amount").decimalValue()).isEqualByComparingTo("119000");
            assertThat(detail.toString()).doesNotContain("privacy-canary").contains("[removed-contact]");
            assertThat(page.toString()).doesNotContain("privacy-canary");
            assertThat(jdbc.queryForObject("SELECT preview_title FROM listing_discovery_queue", String.class))
                    .isEqualTo("Fixture apartment [removed-contact]");
            assertThat(jdbc.queryForObject("SELECT raw_listing_snapshot::text FROM property_listing", String.class))
                    .doesNotContain("privacy-canary").contains("[removed-contact-url]");
            assertThat(jdbc.queryForObject("SELECT raw_listing_snapshot::text FROM property_listing_snapshot", String.class))
                    .doesNotContain("privacy-canary");
            assertThat(jdbc.queryForObject("SELECT payload::text FROM property_listing_version", String.class))
                    .doesNotContain("privacy-canary");
            verifyResearchReadApi(fixture);
            assertThat(fixture.get("/api/v1/listings/" + id + "/price-history").size()).isEqualTo(1);
            assertThat(fixture.audit().automatic.get()).isZero();
            assertThat(fixture.audit().explicit.get()).isZero();
            FixtureAsyncFailureScenario.verify(fixture);
            FixtureHttpRestorationScenario.verify(fixture, id);
            FixtureVersionHistoryScenario.verify(fixture, id);
            FixtureAvailabilityScenario.verify(fixture, id);
            FixtureQueueSchedulerScenario.verify(fixture);
            FixtureExperimentalDatasetScenario.verify(fixture);
            FixtureAnalyticalRebuildScenario.verify(fixture);
            FixtureMixedResearchScenario.verify(fixture);
            FixtureGeoModelScenario.verify(fixture);
            var originalListings = jdbc.queryForList(
                    "SELECT to_jsonb(p)::text FROM property_listing p ORDER BY p.id", String.class);
            var duplicates = fixture.context.getBean(DuplicateDetectionService.class).rebuild();
            assertThat(duplicates.analyzedListings()).isPositive();
            assertThat(jdbc.queryForObject("SELECT count(*) FROM property_object_listing_link", Long.class))
                    .isEqualTo(duplicates.analyzedListings());
            assertThat(fixture.context.getBean(DatasetProfileService.class).generate().id()).isPositive();
            assertThat(jdbc.queryForList("SELECT to_jsonb(p)::text FROM property_listing p ORDER BY p.id", String.class))
                    .containsExactlyElementsOf(originalListings);
            System.out.println("FIXTURE_INGESTION assertions satisfied; automaticCleanup=0 explicitCleanup=0");
        }
    }

    private static void verifyAsyncDetailJob(FixtureSmokeSupport fixture, JdbcTemplate jdbc) throws Exception {
        var response = fixture.post("/api/v1/detail-runs?limit=1", 202);
        var jobId = java.util.UUID.fromString(response.path("runId").asText());
        assertThat(response.path("status").asText()).isEqualTo("RUNNING");
        assertThat(response.path("phase").asText()).isEqualTo("DETAIL");
        long deadline = System.nanoTime() + java.time.Duration.ofSeconds(4).toNanos();
        while (jdbc.queryForObject(
                "SELECT count(*) FROM scraping_job_event WHERE job_id=? AND event_type='JOB_FINISHED'",
                Long.class, jobId) == 0 && System.nanoTime() < deadline) {
            Thread.sleep(20);
        }
        String endpoint = "/api/v1/scraping-jobs/" + jobId;
        var status = fixture.get(endpoint);
        assertThat(status.path("status").asText()).isEqualTo("SUCCESS");
        assertThat(status.path("items_attempted").asLong(-1)).isEqualTo(1);
        assertThat(status.path("completed_count").asLong(-1)).isEqualTo(1);
        assertThat(status.path("failed_count").asLong(-1)).isZero();
        assertThat(status.path("retry_count").asLong(-1)).isZero();
        assertThat(jdbc.queryForObject("SELECT count(*) FROM scraping_run WHERE job_id=?", Long.class, jobId))
                .isEqualTo(1);
        assertThat(jdbc.queryForObject("""
                SELECT counters->>'completed' FROM scraping_job_event
                 WHERE job_id=? AND event_type='ITEM_COMPLETED'
                """, String.class, jobId)).isEqualTo("1");
        var events = fixture.get(endpoint + "/events");
        var types = new ArrayList<String>();
        var ids = new ArrayList<Long>();
        for (var event : events) {
            types.add(event.path("event_type").asText());
            ids.add(event.path("id").asLong());
        }
        assertThat(types).containsExactly("JOB_QUEUED", "JOB_STARTED", "ITEM_COMPLETED", "JOB_FINISHED");
        assertThat(ids).doesNotHaveDuplicates().isSorted();
        var after = fixture.get(endpoint + "/events?afterId=" + ids.get(1) + "&limit=1");
        assertThat(after.size()).isEqualTo(1);
        assertThat(after.get(0).path("id").asLong()).isEqualTo(ids.get(2));
        var overview = fixture.get("/api/v1/scraping-jobs/overview");
        assertThat(overview.path("queueTotal").asLong(-1)).isEqualTo(1);
        assertThat(overview.path("queueActionable").asLong(-1)).isZero();
        assertThat(overview.path("activeJobs").size()).isZero();
    }

    private static void verifyResearchReadApi(FixtureSmokeSupport fixture) throws Exception {
        String selection = "propertyType=APARTMENT&offerType=SALE&isActive=true";
        var matched = fixture.get("/api/v1/listings?" + selection + "&q=fixture&minAreaM2=50");
        assertThat(matched.path("totalElements").asLong(-1)).isEqualTo(1);
        var excluded = fixture.get("/api/v1/listings?" + selection + "&q=fixture&minAreaM2=60");
        assertThat(excluded.path("totalElements").asLong(-1)).isZero();
        var facets = fixture.get("/api/v1/listings/facets?" + selection);
        assertThat(facets.path("totalElements").asLong(-1)).isEqualTo(1);
        var overview = fixture.get("/api/v1/eda/overview?" + selection);
        assertThat(overview.path("summary").path("totalListings").asLong(-1)).isEqualTo(1);
        var excludedEda = fixture.get("/api/v1/eda/overview?" + selection + "&maximumAreaM2=50");
        assertThat(excludedEda.path("cleaning").path("excludedListings").asLong(-1)).isEqualTo(1);
        var report = fixture.get("/api/v1/data-quality/summary?issueLimit=10");
        assertThat(report.path("applied").asBoolean(true)).isFalse();
        assertThat(report.path("listingsScanned").asInt(-1)).isEqualTo(1);
        assertThat(report.path("mismatchedFieldValues").asInt(-1)).isZero();
    }
}
