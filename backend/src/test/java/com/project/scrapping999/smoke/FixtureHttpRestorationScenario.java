package com.project.scrapping999.smoke;

import static org.assertj.core.api.Assertions.assertThat;

import com.project.scrapping999.detail.DetailProcessingService;
import com.project.scrapping999.detail.ListingAvailabilityService;
import java.time.Instant;
import java.util.List;
import org.springframework.jdbc.core.JdbcTemplate;

/** Production refresh of confirmed inactive rows, followed by real guarded HTTPS processing. */
final class FixtureHttpRestorationScenario {
    static void verify(FixtureSmokeSupport fixture, long id) throws Exception {
        var jdbc = fixture.context.getBean(JdbcTemplate.class);
        long version = FixtureVersionHistoryScenario.version(jdbc, id);
        String lineage = FixtureVersionHistoryScenario.lineage(jdbc, version);
        String payload = jdbc.queryForObject("SELECT payload::text FROM property_listing_version WHERE id=?", String.class, version);
        var prices = jdbc.queryForList("""
                SELECT id,listing_version_id,amount,currency,amount_mdl,amount_eur,price_basis,
                       exchange_rate,exchange_rate_date,exchange_rate_source,valid_from
                  FROM property_price_history WHERE listing_id=? ORDER BY id
                """, id);
        var oldEvents = jdbc.queryForList("SELECT row_to_json(e)::text FROM property_listing_lifecycle_event e WHERE listing_id=? ORDER BY id", String.class, id);
        long lastEvent = jdbc.queryForObject("SELECT max(id) FROM property_listing_lifecycle_event WHERE listing_id=?", Long.class, id);
        var availability = fixture.context.getBean(ListingAvailabilityService.class);
        Instant first = Instant.parse("2026-10-01T00:00:00Z");
        assertThat(availability.recordHttp404("SOURCE_999_MD", "fixture-sale-1", first).confirmationCount()).isEqualTo(1);
        assertThat(availability.recordHttp404("SOURCE_999_MD", "fixture-sale-1", first.plusSeconds(86400)).confirmationCount()).isEqualTo(2);
        assertThat(availability.recordHttp404("SOURCE_999_MD", "fixture-sale-1", first.plusSeconds(172800)).deactivated()).isTrue();
        assertThat(jdbc.queryForObject("SELECT availability_status FROM property_listing WHERE id=?", String.class, id)).isEqualTo("INACTIVE_CONFIRMED");
        assertActiveApi(fixture, 0);
        var queue = fixture.context.getBean(com.project.scrapping999.discovery.ListingDiscoveryQueueRepository.class);
        assertThat(queue.requeueCompletedForRefresh(1, 100000)).isZero();
        var jobs = fixture.context.getBean(com.project.scrapping999.scraping.ScrapingJobService.class);
        try {
            var job = jobs.startScheduledDetail(1, 1); // Controlled one-shot production dispatch, never a timer loop.
            long deadline = System.nanoTime() + java.util.concurrent.TimeUnit.SECONDS.toNanos(5);
            java.util.Map<String, Object> finished;
            do {
                finished = jobs.get(job.runId());
                if (!List.of("QUEUED", "RUNNING", "CANCELLING").contains(finished.get("status"))) break;
                Thread.sleep(20);
            } while (System.nanoTime() < deadline);
            assertThat(finished.get("status")).isEqualTo("SUCCESS");
            assertThat(((Number) finished.get("items_attempted")).intValue()).isEqualTo(1);
            assertThat(((Number) finished.get("completed_count")).intValue()).isEqualTo(1);
        } finally {
            jobs.shutdown();
            var executor = (java.util.concurrent.ExecutorService) org.springframework.test.util.ReflectionTestUtils.getField(jobs, "executor");
            assertThat(executor.awaitTermination(2, java.util.concurrent.TimeUnit.SECONDS)).isTrue();
        }
        assertThat(queue.requeueCompletedForRefresh(1, 1)).isZero();
        assertThat(jdbc.queryForObject("SELECT status FROM listing_discovery_queue WHERE source_listing_id='fixture-sale-1'", String.class)).isEqualTo("COMPLETED");
        assertThat(jdbc.queryForObject("""
                SELECT is_active AND availability_status='ACTIVE' AND http_404_confirmation_count=0
                       AND last_http_404_at IS NULL AND inactive_at IS NULL AND reuse_review_pending=FALSE
                  FROM property_listing WHERE id=?
                """, Boolean.class, id)).isTrue();
        assertThat(FixtureVersionHistoryScenario.version(jdbc, id)).isEqualTo(version);
        assertThat(FixtureVersionHistoryScenario.lineage(jdbc, version)).isEqualTo(lineage);
        assertThat(jdbc.queryForObject("SELECT count(*) FROM property_listing_version WHERE listing_id=?", Integer.class, id)).isEqualTo(1);
        assertThat(jdbc.queryForObject("SELECT payload::text FROM property_listing_version WHERE id=?", String.class, version)).isEqualTo(payload);
        assertThat(jdbc.queryForList("""
                SELECT id,listing_version_id,amount,currency,amount_mdl,amount_eur,price_basis,
                       exchange_rate,exchange_rate_date,exchange_rate_source,valid_from
                  FROM property_price_history WHERE listing_id=? ORDER BY id
                """, id)).isEqualTo(prices);
        assertThat(jdbc.queryForList("SELECT row_to_json(e)::text FROM property_listing_lifecycle_event e WHERE listing_id=? AND id<=? ORDER BY id", String.class, id, lastEvent)).isEqualTo(oldEvents);
        assertThat(jdbc.queryForList("SELECT event_type FROM property_listing_lifecycle_event WHERE listing_id=? AND id>? ORDER BY id", String.class, id, lastEvent))
                .containsExactly("HTTP_404_OBSERVED", "HTTP_404_OBSERVED", "HTTP_404_OBSERVED", "DEACTIVATED", "REACTIVATED");
        assertThat(fixture.https.count("/detail/fixture-sale-1")).isEqualTo(2);
        // DetailProcessingService's currency cache is per process() call; both successful passes fetch EUR.
        assertThat(fixture.https.count("/bnm")).isEqualTo(2);
        assertThat(fixture.https.requests()).hasSize(4);
        assertThat(fixture.https.unmatched()).isEmpty();
        assertActiveApi(fixture, 1);
        System.out.println("FIXTURE_HTTP_RESTORATION confirmed404=true productionScheduledDetailRefreshRequeue=true realHttpParserValidatorPersistence=true activeReset=true sameVersionLineage=true immutablePayloadAndPriceFacts=true activeApiRestored=true detailRequests=2 bnmRequests=2");
    }

    private static void assertActiveApi(FixtureSmokeSupport fixture, long expected) throws Exception {
        assertThat(fixture.get("/api/v1/listings?isActive=true").get("totalElements").asLong()).isEqualTo(expected);
        assertThat(fixture.get("/api/v1/listings/map?activeOnly=true").get("totalListings").asLong()).isEqualTo(expected);
    }
}
