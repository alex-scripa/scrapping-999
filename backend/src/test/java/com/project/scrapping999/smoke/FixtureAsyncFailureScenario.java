package com.project.scrapping999.smoke;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import org.springframework.jdbc.core.JdbcTemplate;

final class FixtureAsyncFailureScenario {
    static void verify(FixtureSmokeSupport fixture) throws Exception {
        var jdbc = fixture.context.getBean(JdbcTemplate.class);
        var requestBaseline = fixture.https.requests();
        var stored = new LinkedHashMap<String, List<String>>();
        for (String table : List.of("property_listing", "property_listing_version", "property_price_history",
                "property_listing_snapshot", "property_listing_lifecycle_event")) {
            stored.put(table, jdbc.queryForList("SELECT to_jsonb(p)::text FROM " + table + " p ORDER BY id", String.class));
        }
        jdbc.update("UPDATE listing_discovery_queue SET status='PENDING',attempt_count=0");
        fixture.https.overrideDetail("<div>Тип предложения:<span>Продам</span></div>");
        try {
            String failed = fixture.post("/api/v1/detail-runs?limit=1", 202).path("runId").asText();
            waitFinished(jdbc, failed);
            var status = fixture.get("/api/v1/scraping-jobs/" + failed);
            assertThat(status.path("status").asText()).isEqualTo("PARTIAL_SUCCESS");
            assertThat(status.path("items_attempted").asLong()).isEqualTo(1);
            assertThat(status.path("failed_count").asLong()).isEqualTo(1);
            assertThat(status.path("completed_count").asLong()).isZero();
            assertThat(jdbc.queryForObject("SELECT status FROM listing_discovery_queue", String.class)).isEqualTo("FAILED");
        } finally {
            fixture.https.resetDetail();
        }
        jdbc.update("UPDATE listing_discovery_queue SET status='PENDING',attempt_count=0");
        var entered = new CountDownLatch(1);
        var release = new CountDownLatch(1);
        fixture.https.gateDetail(entered, release);
        String cancelled;
        try {
            cancelled = fixture.post("/api/v1/detail-runs?limit=1", 202).path("runId").asText();
            assertThat(entered.await(2, TimeUnit.SECONDS)).isTrue();
            assertThat(fixture.get("/api/v1/scraping-jobs/" + cancelled).path("status").asText()).isEqualTo("RUNNING");
            assertThat(fixture.post("/api/v1/scraping-jobs/" + cancelled + "/cancel", 200).path("status").asText())
                    .isEqualTo("CANCELLING");
        } finally {
            release.countDown();
        }
        try {
            waitFinished(jdbc, cancelled);
            var status = fixture.get("/api/v1/scraping-jobs/" + cancelled);
            assertThat(status.path("status").asText()).isEqualTo("CANCELLED");
            assertThat(status.path("completed_count").asLong()).isZero();
            assertThat(jdbc.queryForObject("""
                    SELECT count(*) FROM scraping_job_event WHERE job_id=?::uuid AND event_type='CANCELLATION_REQUESTED'
                    """, Long.class, cancelled)).isEqualTo(1);
            fixture.post("/api/v1/scraping-jobs/" + cancelled + "/cancel", 200);
            assertThat(jdbc.queryForObject("""
                    SELECT count(*) FROM scraping_job_event WHERE job_id=?::uuid AND event_type='CANCELLATION_REQUESTED'
                    """, Long.class, cancelled)).isEqualTo(1);
        } finally {
            fixture.https.resetDetail();
        }
        stored.forEach((table, before) -> assertThat(jdbc.queryForList(
                "SELECT to_jsonb(p)::text FROM " + table + " p ORDER BY id", String.class)).as(table).containsExactlyElementsOf(before));
        jdbc.update("UPDATE listing_discovery_queue SET status='COMPLETED',attempt_count=0");
        var observed = fixture.https.requests();
        var scenarioRequests = observed.subList(requestBaseline.size(), observed.size());
        assertThat(scenarioRequests).filteredOn(path -> path.startsWith("/detail/")).hasSize(2);
        assertThat(scenarioRequests).filteredOn(path -> path.startsWith("/bnm?")).hasSize(1);
        assertThat(fixture.https.unmatched()).isEmpty();
        System.out.println("FIXTURE_ASYNC_FAILURE_REQUESTS " + scenarioRequests);
        fixture.https.restoreRequests(requestBaseline);
        System.out.println("FIXTURE_ASYNC_FAILURE invalidDetailFailed=true liveCancel=true terminalCancelIdempotent=true sourceHistoryPreserved=true");
    }

    private static void waitFinished(JdbcTemplate jdbc, String id) throws Exception {
        long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(4);
        while (jdbc.queryForObject("""
                SELECT count(*) FROM scraping_job_event WHERE job_id=?::uuid AND event_type='JOB_FINISHED'
                """, Long.class, id) == 0 && System.nanoTime() < deadline) Thread.sleep(20);
        assertThat(jdbc.queryForObject("""
                SELECT count(*) FROM scraping_job_event WHERE job_id=?::uuid AND event_type='JOB_FINISHED'
                """, Long.class, id)).isEqualTo(1);
    }
}
