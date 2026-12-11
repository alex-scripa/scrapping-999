package com.project.scrapping999.smoke;

import static org.assertj.core.api.Assertions.*;
import com.project.scrapping999.detail.DetailQueueLeaseService;
import com.project.scrapping999.discovery.*;
import com.project.scrapping999.catalog.*;
import com.project.scrapping999.config.ScrapingProperties;
import com.project.scrapping999.domain.*;
import com.project.scrapping999.scraping.*;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicBoolean;
import org.springframework.jdbc.core.JdbcTemplate;

/** Existing owned ingestion lifecycle only; no new transport, background schedule or DB identity. */
final class FixtureQueueSchedulerScenario {
    static void verify(FixtureSmokeSupport fixture) throws Exception {
        var jdbc = fixture.context.getBean(JdbcTemplate.class);
        var upsert = fixture.context.getBean(DiscoveryUpsertService.class);
        var leases = fixture.context.getBean(DetailQueueLeaseService.class);
        var recovery = fixture.context.getBean(StaleJobRecoveryService.class);
        for (var terminal : List.of(DiscoveryQueueStatus.COMPLETED, DiscoveryQueueStatus.NOT_FOUND,
                DiscoveryQueueStatus.FAILED, DiscoveryQueueStatus.SKIPPED_UNSUPPORTED_OFFER_TYPE)) {
            var command = command("queue-" + terminal);
            upsert.upsert(command);
            long id = queueId(jdbc, command.sourceListingId());
            assertThat(leases.claim(id, null, "terminal-" + terminal)).isTrue();
            leases.complete(id, null, "terminal-" + terminal, terminal, null, () -> {});
            upsert.upsert(command);
            upsert.upsert(command);
            assertThat(status(jdbc, id)).isEqualTo(terminal.name());
            assertThat(jdbc.queryForObject("SELECT count(*) FROM listing_discovery_queue WHERE source_listing_id=?", Integer.class, command.sourceListingId())).isEqualTo(1);
        }

        UUID abandoned = job(jdbc, "DETAIL", true);
        upsert.upsert(command("queue-owned"));
        upsert.upsert(command("queue-direct"));
        long owned = queueId(jdbc, "queue-owned"), direct = queueId(jdbc, "queue-direct");
        assertThat(leases.claim(owned, abandoned, "old-generation")).isTrue();
        assertThat(leases.claim(owned, abandoned, "competitor")).isFalse();
        assertThat(leases.claim(direct, null, "direct-generation")).isTrue();
        upsert.upsert(command("queue-owned"));
        assertThat(status(jdbc, owned)).isEqualTo("PROCESSING");
        // Completion and recovery contend on the same real job lock; recovery skips a live transaction.
        upsert.upsert(command("queue-race"));
        long race = queueId(jdbc, "queue-race");
        assertThat(leases.claim(race, abandoned, "race-generation")).isTrue();
        var executor = java.util.concurrent.Executors.newFixedThreadPool(2);
        var entered = new java.util.concurrent.CountDownLatch(1);
        var finish = new java.util.concurrent.CountDownLatch(1);
        try {
            var completed = executor.submit(() -> leases.complete(race, abandoned, "race-generation", DiscoveryQueueStatus.COMPLETED, null, () -> {
                entered.countDown();
                try {
                    if (!finish.await(2, java.util.concurrent.TimeUnit.SECONDS)) throw new IllegalStateException("bounded race timed out");
                } catch (InterruptedException e) { Thread.currentThread().interrupt(); throw new IllegalStateException(e); }
            }));
            assertThat(entered.await(2, java.util.concurrent.TimeUnit.SECONDS)).isTrue();
            assertThat(recovery.recover(Duration.ofMinutes(10))).isZero();
            finish.countDown();
            completed.get(2, java.util.concurrent.TimeUnit.SECONDS);
            assertThat(status(jdbc, race)).isEqualTo("COMPLETED");
            upsert.upsert(command("queue-concurrent"));
            long concurrent = queueId(jdbc, "queue-concurrent");
            var start = new java.util.concurrent.CountDownLatch(1);
            var one = executor.submit(() -> { start.await(); return leases.claim(concurrent, null, "one"); });
            var two = executor.submit(() -> { start.await(); return leases.claim(concurrent, null, "two"); });
            start.countDown();
            assertThat(List.of(one.get(2, java.util.concurrent.TimeUnit.SECONDS), two.get(2, java.util.concurrent.TimeUnit.SECONDS)))
                    .containsExactlyInAnyOrder(true, false);
            leases.release(concurrent, null, "one");
            leases.release(concurrent, null, "two");
        } finally {
            finish.countDown();
            executor.shutdownNow();
            assertThat(executor.awaitTermination(2, java.util.concurrent.TimeUnit.SECONDS)).isTrue();
        }
        assertThat(recovery.recover(Duration.ofMinutes(10))).isEqualTo(1);
        assertThat(recovery.recover(Duration.ofMinutes(10))).isZero();
        assertThat(status(jdbc, owned)).isEqualTo("PENDING");
        assertThat(status(jdbc, direct)).isEqualTo("PROCESSING");
        assertThat(jdbc.queryForObject("SELECT status FROM scraping_job WHERE id=?", String.class, abandoned)).isEqualTo("FAILED");
        assertThat(jdbc.queryForObject("SELECT count(*) FROM scraping_job_event WHERE job_id=? AND event_type='STALE_JOB_RECOVERED'", Integer.class, abandoned)).isEqualTo(1);

        UUID live = job(jdbc, "DETAIL", false);
        assertThat(leases.claim(owned, live, "new-generation")).isTrue();
        AtomicBoolean wrongWrite = new AtomicBoolean();
        assertThatThrownBy(() -> leases.complete(owned, abandoned, "old-generation", DiscoveryQueueStatus.COMPLETED,
                null, () -> wrongWrite.set(true))).isInstanceOf(RunCancelledException.class);
        assertThatThrownBy(() -> leases.complete(owned, live, "wrong-generation", DiscoveryQueueStatus.COMPLETED,
                null, () -> wrongWrite.set(true))).isInstanceOf(RunCancelledException.class);
        leases.release(owned, abandoned, "old-generation");
        assertThat(status(jdbc, owned)).isEqualTo("PROCESSING");
        assertThat(recovery.recover(Duration.ofMinutes(10))).isZero();
        assertThat(wrongWrite).isFalse();
        // Transaction rolls back both durable payload and terminal state if persistence fails.
        long before = jdbc.queryForObject("SELECT count(*) FROM scraping_job_event WHERE job_id=?", Long.class, live);
        assertThatThrownBy(() -> leases.complete(owned, live, "new-generation", DiscoveryQueueStatus.COMPLETED, null, () -> {
            jdbc.update("INSERT INTO scraping_job_event(job_id,event_type,phase,counters) VALUES (?,'ROLLBACK_PROBE','CONTROL','{}')", live);
            throw new IllegalStateException("synthetic persistence failure");
        })).isInstanceOf(IllegalStateException.class);
        assertThat(jdbc.queryForObject("SELECT count(*) FROM scraping_job_event WHERE job_id=?", Long.class, live)).isEqualTo(before);
        assertThat(status(jdbc, owned)).isEqualTo("PROCESSING");
        leases.complete(owned, live, "new-generation", DiscoveryQueueStatus.COMPLETED, null, () -> {});
        assertThat(status(jdbc, owned)).isEqualTo("COMPLETED");
        assertThatThrownBy(() -> leases.complete(owned, live, "new-generation", DiscoveryQueueStatus.RETRY, null,
                () -> wrongWrite.set(true))).isInstanceOf(RunCancelledException.class);
        leases.release(direct, null, "direct-generation");
        assertThat(leases.claim(direct, null, "direct-new")).isTrue();
        assertThatThrownBy(() -> leases.complete(direct, null, "direct-generation", DiscoveryQueueStatus.COMPLETED, null,
                () -> wrongWrite.set(true))).isInstanceOf(RunCancelledException.class);
        leases.release(direct, null, "direct-new");
        var cancelResponse = fixture.post("/api/v1/scraping-jobs/" + live + "/cancel", 200);
        assertThat(cancelResponse.path("status").asText()).isEqualTo("CANCELLING");
        assertThatThrownBy(() -> leases.claim(direct, live, "cancelled")).isInstanceOf(RunCancelledException.class);
        assertThat(jdbc.queryForObject("SELECT status FROM scraping_job WHERE id=?", String.class, live)).isEqualTo("CANCELLING");
        assertThat(wrongWrite).isFalse();
        // Terminal cancel is idempotent and never creates a fresh event or signal.
        var jobs = fixture.context.getBean(ScrapingJobService.class);
        jobs.cancel(abandoned);
        jobs.cancel(abandoned);
        assertThat(jdbc.queryForObject("SELECT count(*) FROM scraping_job_event WHERE job_id=?", Long.class, abandoned)).isEqualTo(1);
        org.springframework.test.util.ReflectionTestUtils.invokeMethod(jobs, "runDetail", abandoned, 0);
        assertThat(jdbc.queryForObject("SELECT status FROM scraping_job WHERE id=?", String.class, abandoned)).isEqualTo("FAILED");
        org.springframework.test.util.ReflectionTestUtils.invokeMethod(jobs, "runDetail", live, 0);
        assertThat(jdbc.queryForObject("SELECT status FROM scraping_job WHERE id=?", String.class, live)).isEqualTo("CANCELLED");
        checkpoint(fixture, jdbc);
        System.out.println("FIXTURE_QUEUE_SCHEDULER terminalNaturalKey=true conditionalClaim=true recoveryOwnedOnly=true recoveryIdempotent=true liveLeaseProtected=true oldGenerationRejected=true directABARejected=true transactionalRollback=true cancelFenced=true checkpoints=true extraLifecycles=0");
    }

    private static void checkpoint(FixtureSmokeSupport fixture, JdbcTemplate jdbc) {
        var checkpoints = fixture.context.getBean(DiscoverySegmentCheckpointService.class);
        var segment = new ScrapingProperties.CatalogSegment("FIXTURE_CHECKPOINT", ListingSource.SOURCE_999_MD,
                PropertyCategory.APARTMENT, OfferType.UNKNOWN, "https://synthetic.invalid/disabled", 1404, "SORT_ADS_DATE_ASC", true, null);
        var settings = new ScrapingProperties(null, null, new ScrapingProperties.Discovery(
                1, Duration.ZERO, 10, 100, 2, Duration.ofHours(24), 1, List.of(segment)), null);
        var data = List.of(new CatalogListing("checkpoint-1", "one"), new CatalogListing("checkpoint-2", "two"), new CatalogListing("checkpoint-3", "three"));
        CatalogClient transport = request -> new CatalogBatch(data.size(), data.subList(Math.min(request.skip(), data.size()), Math.min(request.skip()+request.limit(), data.size())));
        var service = discovery(fixture, settings, transport);
        service.discoverConfiguredSegments();
        var full = checkpoints.find(segment.id()).orElseThrow();
        assertThat(full.lastSuccessfulTotalCount()).isEqualTo(3);
        assertThat(full.lastFullSweepAt()).isNotNull();
        service.discoverConfiguredSegments();
        var incremental = checkpoints.find(segment.id()).orElseThrow();
        assertThat(incremental.lastFullSweepAt()).isEqualTo(full.lastFullSweepAt());
        assertThat(incremental.lastSuccessfulTotalCount()).isEqualTo(3);
        var cancelled = new AtomicBoolean();
        CatalogClient cancellingTransport = request -> { cancelled.set(true); return transport.discover(request); };
        assertThatThrownBy(() -> discovery(fixture, settings, cancellingTransport).discoverConfiguredSegments(null, p -> {}, cancelled::get))
                .isInstanceOf(RunCancelledException.class);
        assertThat(checkpoints.find(segment.id()).orElseThrow()).isEqualTo(incremental);
        CatalogClient failingTransport = request -> { throw new CatalogContractException("synthetic transport failure"); };
        assertThatThrownBy(() -> discovery(fixture, settings, failingTransport).discoverConfiguredSegments()).isInstanceOf(CatalogContractException.class);
        assertThat(checkpoints.find(segment.id()).orElseThrow()).isEqualTo(incremental);
        // A reconstructed service resumes persisted overlap after failure/restart without losing the range.
        discovery(fixture, settings, transport).discoverConfiguredSegments();
        var resumed = checkpoints.find(segment.id()).orElseThrow();
        assertThat(resumed.lastSuccessfulTotalCount()).isEqualTo(3);
        assertThat(resumed.lastFullSweepAt()).isEqualTo(full.lastFullSweepAt());
        checkpoints.recordSuccessfulScan(segment.id(), 99, true, full.lastSuccessfulAt().minusSeconds(1));
        assertThat(checkpoints.find(segment.id()).orElseThrow()).isEqualTo(resumed);
        UUID dead = job(jdbc, "DISCOVERY", true);
        assertThat(fixture.context.getBean(StaleJobRecoveryService.class).recover(Duration.ofMinutes(10))).isEqualTo(1);
        assertThatThrownBy(() -> checkpoints.recordSuccessfulScan(segment.id(), 99, true, Instant.now(), dead)).isInstanceOf(RunCancelledException.class);
        assertThat(checkpoints.find(segment.id()).orElseThrow()).isEqualTo(resumed);
    }

    private static CatalogDiscoveryService discovery(FixtureSmokeSupport f, ScrapingProperties p, CatalogClient transport) {
        return new CatalogDiscoveryService(transport, f.context.getBean(DiscoveryUpsertService.class),
                f.context.getBean(DiscoveryObservationService.class), f.context.getBean(ScrapingRunRepository.class),
                f.context.getBean(DiscoverySegmentCheckpointService.class), p);
    }

    private static UUID job(JdbcTemplate jdbc, String type, boolean stale) {
        UUID id = UUID.randomUUID();
        jdbc.update("INSERT INTO scraping_job(id,run_type,status,last_heartbeat_at) VALUES (?,?,'RUNNING',now() - (? * interval '1 hour'))", id, type, stale ? 1 : 0);
        return id;
    }

    private static DiscoveryUpsertCommand command(String id) {
        return new DiscoveryUpsertCommand(ListingSource.SOURCE_999_MD, id, "https://synthetic.invalid/" + id,
                "Synthetic queue fixture", null, null, PropertyCategory.APARTMENT, OfferType.SALE, "FIXTURE_QUEUE");
    }
    private static long queueId(JdbcTemplate jdbc, String id) {
        return jdbc.queryForObject("SELECT id FROM listing_discovery_queue WHERE source_listing_id=?", Long.class, id);
    }
    private static String status(JdbcTemplate jdbc, long id) {
        return jdbc.queryForObject("SELECT status FROM listing_discovery_queue WHERE id=?", String.class, id);
    }
}
