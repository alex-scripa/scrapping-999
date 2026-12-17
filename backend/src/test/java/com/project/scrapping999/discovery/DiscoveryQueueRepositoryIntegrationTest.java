package com.project.scrapping999.discovery;

import static org.assertj.core.api.Assertions.assertThat;

import com.project.scrapping999.domain.DiscoveryQueueStatus;
import com.project.scrapping999.domain.ListingDiscoveryQueue;
import com.project.scrapping999.domain.ListingSource;
import com.project.scrapping999.domain.OfferType;
import com.project.scrapping999.domain.PropertyCategory;
import com.project.scrapping999.domain.ScrapingRun;
import com.project.scrapping999.domain.ScrapingRunType;
import com.project.scrapping999.scraping.ScrapingJobService;
import com.project.scrapping999.scraping.ScheduledWorkQueueService;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Map;
import java.util.UUID;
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
class DiscoveryQueueRepositoryIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> POSTGRES = new PostgreSQLContainer<>("postgres:17-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
    }

    @Autowired
    private DiscoveryUpsertService upsertService;

    @Autowired
    private ListingDiscoveryQueueRepository repository;

    @Autowired
    private JdbcTemplate jdbcTemplate;

    @Autowired
    private ScrapingRunRepository runRepository;

    @Autowired
    private ScrapingJobService jobService;

    @Autowired
    private DiscoveryObservationService observationService;

    @Autowired
    private ScheduledWorkQueueService scheduledWorkQueue;

    @Test
    void staleDetailJobIsFailedAndItsProcessingRowIsRequeued() {
        upsertService.upsert(command("Interrupted listing", "100000.00"));
        UUID jobId = UUID.randomUUID();
        jdbcTemplate.update("""
                INSERT INTO scraping_job (id, run_type, status, started_at, last_heartbeat_at)
                VALUES (?, 'DETAIL', 'RUNNING', now() - INTERVAL '1 hour', now() - INTERVAL '11 minutes')
                """, jobId);
        jdbcTemplate.update("""
                UPDATE listing_discovery_queue
                   SET status='PROCESSING', processing_job_id=?, locked_at=now() - INTERVAL '11 minutes', worker_id=?
                 WHERE source_listing_id='12345'
                """, jobId, jobId.toString());

        assertThat(jobService.hasActiveJob()).isFalse();

        Map<String, Object> recoveredJob = jobService.get(jobId);
        assertThat(recoveredJob.get("status")).isEqualTo("FAILED");
        assertThat(recoveredJob.get("error_message").toString()).contains("heartbeat expired");
        assertThat(findListing().getStatus()).isEqualTo(DiscoveryQueueStatus.PENDING);
        assertThat(jdbcTemplate.queryForObject("""
                SELECT processing_job_id IS NULL
                  FROM listing_discovery_queue
                 WHERE source_listing_id='12345'
                """, Boolean.class)).isTrue();
        assertThat(jdbcTemplate.queryForObject("""
                SELECT count(*) FROM scraping_job_event
                 WHERE job_id=? AND event_type='STALE_JOB_RECOVERED'
                """, Integer.class, jobId)).isEqualTo(1);
    }

    @Test
    void recentHeartbeatDoesNotInterruptActiveJob() {
        UUID jobId = UUID.randomUUID();
        jdbcTemplate.update("""
                INSERT INTO scraping_job (id, run_type, status, started_at, last_heartbeat_at)
                VALUES (?, 'DETAIL', 'RUNNING', now() - INTERVAL '1 hour', now())
                """, jobId);

        assertThat(jobService.hasActiveJob()).isTrue();
        assertThat(jobService.get(jobId).get("status")).isEqualTo("RUNNING");

        jdbcTemplate.update("UPDATE scraping_job SET status='SUCCESS', finished_at=now() WHERE id=?", jobId);
    }

    @BeforeEach
    void clearQueue() {
        repository.deleteAll();
        jdbcTemplate.update("DELETE FROM property_listing");
        jdbcTemplate.update("UPDATE scraping_schedule_request SET pending_since=NULL, pending_tick_count=0, last_requested_at=NULL, last_dispatched_at=NULL, last_dispatched_job_id=NULL");
    }

    @Test
    void scheduledTicksArePersistedAndCoalescedUntilDispatch() {
        scheduledWorkQueue.request("DISCOVERY");
        var first = scheduledWorkQueue.nextPending().orElseThrow();
        scheduledWorkQueue.request("DISCOVERY");
        var coalesced = scheduledWorkQueue.nextPending().orElseThrow();

        assertThat(coalesced.pendingSince()).isEqualTo(first.pendingSince());
        assertThat(coalesced.pendingTickCount()).isEqualTo(2);

        UUID jobId = UUID.randomUUID();
        jdbcTemplate.update("INSERT INTO scraping_job (id, run_type, status) VALUES (?, 'DISCOVERY', 'SUCCESS')", jobId);
        assertThat(scheduledWorkQueue.markDispatched(coalesced, jobId)).isTrue();
        assertThat(scheduledWorkQueue.nextPending()).isEmpty();
        assertThat(scheduledWorkQueue.snapshot()).filteredOn(row -> "DISCOVERY".equals(row.get("task_type")))
                .singleElement().satisfies(row -> {
                    assertThat(row.get("pending_since")).isNull();
                    assertThat(((Number) row.get("pending_tick_count")).longValue()).isZero();
                    assertThat(row.get("last_dispatched_job_id").toString()).isEqualTo(jobId.toString());
                });
    }

    @Test
    void tickArrivingDuringDispatchRemainsPendingForANextPass() {
        scheduledWorkQueue.request("DETAIL_REFRESH");
        var dispatching = scheduledWorkQueue.nextPending().orElseThrow();
        scheduledWorkQueue.request("DETAIL_REFRESH");

        UUID jobId = UUID.randomUUID();
        jdbcTemplate.update("INSERT INTO scraping_job (id, run_type, status) VALUES (?, 'DETAIL', 'SUCCESS')", jobId);
        assertThat(scheduledWorkQueue.markDispatched(dispatching, jobId)).isTrue();

        var next = scheduledWorkQueue.nextPending().orElseThrow();
        assertThat(next.taskType()).isEqualTo("DETAIL_REFRESH");
        assertThat(next.pendingSince()).isEqualTo(dispatching.pendingSince());
        assertThat(next.pendingTickCount()).isEqualTo(2);
    }

    @Test
    void repeatedDiscoveryUpdatesTheSameQueueRecord() {
        upsertService.upsert(command("First title", "100000.00"));
        ListingDiscoveryQueue first = findListing();

        upsertService.upsert(command("Updated title", "101500.00"));
        ListingDiscoveryQueue updated = findListing();

        assertThat(repository.count()).isEqualTo(1);
        assertThat(updated.getId()).isEqualTo(first.getId());
        assertThat(updated.getPreviewTitle()).isEqualTo("Updated title");
        assertThat(updated.getPreviewPrice()).isEqualByComparingTo("101500.00");
        assertThat(updated.getStatus()).isEqualTo(DiscoveryQueueStatus.PENDING);
        assertThat(updated.getLastDiscoveredAt()).isAfterOrEqualTo(first.getFirstDiscoveredAt());
    }

    @Test
    void rediscoveryDoesNotResetCompletedRecordToPending() {
        upsertService.upsert(command("Initial title", "100000.00"));
        jdbcTemplate.update(
                "UPDATE listing_discovery_queue SET status = ? WHERE source = ? AND source_listing_id = ?",
                DiscoveryQueueStatus.COMPLETED.name(), ListingSource.SOURCE_999_MD.name(), "12345");

        upsertService.upsert(command("Updated preview", "101500.00"));
        ListingDiscoveryQueue rediscovered = findListing();

        assertThat(rediscovered.getStatus()).isEqualTo(DiscoveryQueueStatus.COMPLETED);
        assertThat(rediscovered.getPreviewTitle()).isEqualTo("Updated preview");
    }

    @Test
    void explicitRefreshOnlyRequeuesOldCompletedListings() {
        upsertService.upsert(command("Old listing", "100000.00"));
        jdbcTemplate.update("UPDATE listing_discovery_queue SET status='COMPLETED' WHERE source_listing_id='12345'");
        jdbcTemplate.update("""
                INSERT INTO property_listing (source, source_listing_id, canonical_url,
                    offer_type, property_type, last_scraped_at, is_active)
                VALUES ('SOURCE_999_MD', '12345', 'https://999.md/ru/12345',
                    'SALE', 'APARTMENT', CURRENT_TIMESTAMP - INTERVAL '2 days', TRUE)
                """);

        assertThat(repository.requeueCompletedForRefresh(1, 24)).isEqualTo(1);
        assertThat(findListing().getStatus()).isEqualTo(DiscoveryQueueStatus.PENDING);
        assertThat(repository.requeueCompletedForRefresh(1, 24)).isZero();
    }

    @Test
    void explicitRefreshRequeuesSuspected404OnlyAfterTwentyFourHours() {
        upsertService.upsert(command("Suspected unavailable", "100000.00"));
        jdbcTemplate.update("""
                INSERT INTO property_listing (source, source_listing_id, canonical_url,
                    offer_type, property_type, last_scraped_at, is_active, availability_status,
                    http_404_confirmation_count, last_http_404_at)
                VALUES ('SOURCE_999_MD', '12345', 'https://999.md/ru/12345',
                    'SALE', 'APARTMENT', CURRENT_TIMESTAMP, TRUE, 'SUSPECTED_UNAVAILABLE',
                    1, CURRENT_TIMESTAMP - INTERVAL '25 hours')
                """);
        jdbcTemplate.update("UPDATE listing_discovery_queue SET status='NOT_FOUND' WHERE source_listing_id='12345'");

        assertThat(repository.requeueCompletedForRefresh(1, 24)).isEqualTo(1);
        assertThat(findListing().getStatus()).isEqualTo(DiscoveryQueueStatus.PENDING);
    }

    @Test
    void suspected404IsNotRequeuedBeforeTwentyFourHours() {
        upsertService.upsert(command("Suspected unavailable", "100000.00"));
        jdbcTemplate.update("""
                INSERT INTO property_listing (source, source_listing_id, canonical_url,
                    offer_type, property_type, last_scraped_at, is_active, availability_status,
                    http_404_confirmation_count, last_http_404_at)
                VALUES ('SOURCE_999_MD', '12345', 'https://999.md/ru/12345',
                    'SALE', 'APARTMENT', CURRENT_TIMESTAMP, TRUE, 'SUSPECTED_UNAVAILABLE',
                    1, CURRENT_TIMESTAMP - INTERVAL '23 hours')
                """);
        jdbcTemplate.update("UPDATE listing_discovery_queue SET status='NOT_FOUND' WHERE source_listing_id='12345'");

        assertThat(repository.requeueCompletedForRefresh(1, 24)).isZero();
        assertThat(findListing().getStatus()).isEqualTo(DiscoveryQueueStatus.NOT_FOUND);
    }

    @Test
    void discoveryJobHistoryAggregatesSegmentMetricsInsteadOfShowingLastSegmentOnly() {
        UUID jobId = UUID.randomUUID();
        jdbcTemplate.update("""
                INSERT INTO scraping_job (id, run_type, status, pages_processed, items_observed,
                    items_inserted, items_rediscovered)
                VALUES (?, 'DISCOVERY', 'SUCCESS', 1, 5, 1, 4)
                """, jobId);

        saveDiscoverySegment(jobId, "apartments", 4, 3, 1, 1);
        saveDiscoverySegment(jobId, "houses", 6, 5, 1, 1);

        Map<String, Object> history = jobService.get(jobId);
        assertThat(((Number) history.get("pages_processed")).longValue()).isEqualTo(2);
        assertThat(((Number) history.get("items_observed")).longValue()).isEqualTo(10);
        assertThat(((Number) history.get("items_inserted")).longValue()).isEqualTo(2);
        assertThat(((Number) history.get("items_rediscovered")).longValue()).isEqualTo(6);
        assertThat(((Number) history.get("unique_ids_observed")).longValue()).isEqualTo(8);
        assertThat(((Number) history.get("duplicate_id_count")).longValue()).isEqualTo(2);
        assertThat(((Number) history.get("discovery_segment_count")).longValue()).isEqualTo(2);
        assertThat(((Number) history.get("discovery_final_segments")).longValue()).isEqualTo(2);
    }

    @Test
    void discoveryObservationsDeduplicateWithinPassAndAreRetainedWithoutExpiry() {
        ScrapingRun run = runRepository.save(new ScrapingRun(ScrapingRunType.DISCOVERY,
                ListingSource.SOURCE_999_MD, "apartments", 1, Instant.now()));
        observationService.record(run.getId(), "111", 1, 1, "First title");
        observationService.record(run.getId(), "111", 3, 4, "Updated title");
        observationService.record(run.getId(), "222", 2, 1, "Another listing");

        var page = observationService.page(run.getId(), 0, 50, "pageAsc");
        assertThat(page.totalElements()).isEqualTo(2);
        assertThat(page.items().getFirst().get("source_listing_id")).isEqualTo("111");
        assertThat(((Number) page.items().getFirst().get("occurrence_count")).intValue()).isEqualTo(2);
        assertThat(((Number) page.items().getFirst().get("first_page_number")).intValue()).isEqualTo(1);
        assertThat(((Number) page.items().getFirst().get("last_page_number")).intValue()).isEqualTo(3);

        jdbcTemplate.update("""
                UPDATE discovery_listing_observation
                   SET last_observed_at=now() - INTERVAL '31 days'
                 WHERE scraping_run_id=? AND source_listing_id='111'
                """, run.getId());
        observationService.purgeExpiredObservations();

        // Owner decision (P-01 retention): observations are kept without an age expiry,
        // so the legacy purge entry point must not delete anything.
        var retained = observationService.page(run.getId(), 0, 50, "pageAsc");
        assertThat(retained.totalElements()).isEqualTo(2);
    }

    private void saveDiscoverySegment(UUID jobId, String segment, int cards, int uniqueIds,
                                      int duplicates, int pages) {
        ScrapingRun run = new ScrapingRun(ScrapingRunType.DISCOVERY, ListingSource.SOURCE_999_MD,
                segment, 1, Instant.now());
        run.setJobId(jobId);
        for (int page = 0; page < pages; page++) {
            run.recordBatch(50, cards / pages, uniqueIds / pages, duplicates / pages);
        }
        for (int id = 0; id < uniqueIds; id++) run.recordUpsert(id == 0);
        run.complete(true);
        runRepository.save(run);
    }

    private ListingDiscoveryQueue findListing() {
        return repository.findBySourceAndSourceListingId(ListingSource.SOURCE_999_MD, "12345")
                .orElseThrow();
    }

    private DiscoveryUpsertCommand command(String title, String price) {
        return new DiscoveryUpsertCommand(
                ListingSource.SOURCE_999_MD,
                "12345",
                "https://999.md/listing/12345",
                title,
                new BigDecimal(price),
                "eur",
                PropertyCategory.APARTMENT,
                OfferType.SALE,
                "apartments-sale");
    }
}
