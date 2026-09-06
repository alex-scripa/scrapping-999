package com.project.scrapping999.detail;

import com.project.scrapping999.discovery.ListingDiscoveryQueueRepository;
import com.project.scrapping999.domain.DiscoveryQueueStatus;
import com.project.scrapping999.domain.ScrapingRun;
import com.project.scrapping999.domain.ScrapingRunType;
import com.project.scrapping999.discovery.ScrapingRunRepository;
import com.project.scrapping999.catalog.CatalogContractException;
import com.project.scrapping999.http.CatalogHttpClient;
import com.project.scrapping999.http.CatalogHttpException;
import com.project.scrapping999.scraping.RunCancelledException;
import java.net.URI;
import java.time.Instant;
import java.util.List;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;
import java.util.function.BooleanSupplier;
import java.util.function.Consumer;
import org.springframework.data.domain.PageRequest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

/** Bounded, sequential detail processing for records already discovered in the queue. */
@Service
public class DetailProcessingService {
    private static final Logger log = LoggerFactory.getLogger(DetailProcessingService.class);
    private final ListingDiscoveryQueueRepository queue;
    private final CatalogHttpClient http;
    private final DetailPageParser parser;
    private final BnmExchangeRateClient bnmRates;
    private final PropertyNormalizer normalizer;
    private final ListingValidator validator;
    private final ListingPersistenceService persistence;
    private final JdbcTemplate jdbc;
    private final ScrapingRunRepository runRepository;

    public DetailProcessingService(ListingDiscoveryQueueRepository queue, CatalogHttpClient http, DetailPageParser parser, BnmExchangeRateClient bnmRates,
                                   PropertyNormalizer normalizer, ListingValidator validator, ListingPersistenceService persistence,
                                   JdbcTemplate jdbc, ScrapingRunRepository runRepository) {
        this.queue = queue; this.http = http; this.parser = parser; this.bnmRates = bnmRates; this.normalizer = normalizer;
        this.validator = validator; this.persistence = persistence; this.jdbc = jdbc; this.runRepository = runRepository;
    }

    public DetailRunResult process(int requestedLimit) {
        return process(requestedLimit, null, progress -> {}, () -> false);
    }

    public DetailRunResult process(int requestedLimit, UUID jobId, Consumer<DetailProgress> progress, BooleanSupplier cancelled) {
        int completed = 0, notFound = 0, skipped = 0, retried = 0;
        Map<String, BnmExchangeRateClient.ExchangeRate> rates = new HashMap<>();
        List<com.project.scrapping999.domain.ListingDiscoveryQueue> candidates = queue.findDetailCandidates(PageRequest.of(0, 400));
        // Keep the fallback for lightweight test doubles and older repository implementations.
        if (candidates == null || candidates.isEmpty()) {
            candidates = queue.findTop400ByStatusOrderById(DiscoveryQueueStatus.PENDING);
        }
        List<com.project.scrapping999.domain.ListingDiscoveryQueue> records = (candidates == null ? List.<com.project.scrapping999.domain.ListingDiscoveryQueue>of() : candidates)
                .stream().limit(Math.max(1, Math.min(400, requestedLimit))).toList();
        ScrapingRun run = new ScrapingRun(ScrapingRunType.DETAIL, com.project.scrapping999.domain.ListingSource.SOURCE_999_MD, "DETAIL_QUEUE", 1, Instant.now());
        run.setJobId(jobId);
        runRepository.save(run);
        for (var record : records) {
            if (cancelled.getAsBoolean()) {
                run.cancel();
                runRepository.save(run);
                throw new RunCancelledException();
            }
            setStatus(record.getId(), DiscoveryQueueStatus.PROCESSING, null);
            try {
                var page = parser.parse(http.get(URI.create(record.getCanonicalUrl())).body());
                if (page.offerType() == com.project.scrapping999.domain.OfferType.UNKNOWN) {
                    throw new CatalogContractException("Listing offer type could not be classified authoritatively");
                }
                if (!isSupplyOffer(page.offerType())) {
                    setStatus(record.getId(), DiscoveryQueueStatus.SKIPPED_UNSUPPORTED_OFFER_TYPE,
                            "unsupported_offer_type=" + page.offerType().name()); skipped++;
                    progress.accept(new DetailProgress(completed + notFound + skipped + retried, completed, skipped, notFound, retried));
                    runRepository.save(run);
                    continue;
                }
                var normalized = normalizer.normalize(page, record.getPropertyCategory());
                var warnings = validator.validate(record.getCanonicalUrl(), page, normalized);
                var exchangeRate = rates.computeIfAbsent(page.price().currency(), bnmRates::rateForToday);
                var eurRate = "EUR".equals(page.price().currency()) ? exchangeRate : rates.computeIfAbsent("EUR", bnmRates::rateForToday);
                persistence.persist(record, page, normalized, warnings, exchangeRate, eurRate);
                setStatus(record.getId(), DiscoveryQueueStatus.COMPLETED, null); completed++; run.recordUpsert(true);
            } catch (CatalogHttpException exception) {
                if (exception.statusCode() == 404) {
                    setStatus(record.getId(), DiscoveryQueueStatus.NOT_FOUND, null);
                    markListingInactive(record);
                    notFound++;
                }
                else { setStatus(record.getId(), DiscoveryQueueStatus.RETRY, exception.getMessage()); retried++; }
                run.recordHttpFailure();
            } catch (RunCancelledException exception) {
                run.cancel();
                runRepository.save(run);
                throw exception;
            } catch (RuntimeException exception) {
                log.warn("Detail processing failed for queue record {} ({}): {}", record.getId(),
                        exception.getClass().getSimpleName(), exception.getMessage(), exception);
                setStatus(record.getId(), DiscoveryQueueStatus.RETRY, exception.getMessage()); retried++; run.recordHttpFailure();
            }
            progress.accept(new DetailProgress(completed + notFound + skipped + retried, completed, skipped, notFound, retried));
            runRepository.save(run);
        }
        run.complete(true);
        runRepository.save(run);
        return new DetailRunResult(records.size(), completed, notFound, skipped, retried);
    }
    private void setStatus(long id, DiscoveryQueueStatus status, String error) {
        jdbc.update("UPDATE listing_discovery_queue SET status=?, last_error=? WHERE id=?", status.name(), error, id);
        if (status == DiscoveryQueueStatus.RETRY) {
            jdbc.update("UPDATE listing_discovery_queue SET attempt_count=attempt_count+1, next_retry_at=NULL WHERE id=?", id);
        }
    }

    private void markListingInactive(com.project.scrapping999.domain.ListingDiscoveryQueue record) {
        List<Long> activeListingIds = jdbc.queryForList("""
                SELECT id FROM property_listing
                 WHERE source=? AND source_listing_id=? AND is_active=TRUE
                """, Long.class, record.getSource().name(), record.getSourceListingId());
        jdbc.update("""
                UPDATE property_listing
                   SET is_active=FALSE,
                       inactive_at=COALESCE(inactive_at, CURRENT_TIMESTAMP),
                       last_scraped_at=CURRENT_TIMESTAMP,
                       missed_successful_runs=missed_successful_runs + 1,
                       updated_at=CURRENT_TIMESTAMP
                 WHERE source=? AND source_listing_id=?
                """, record.getSource().name(), record.getSourceListingId());
        for (Long listingId : activeListingIds) {
            jdbc.update("""
                    INSERT INTO property_listing_lifecycle_event (
                        listing_id, event_type, occurred_at, previous_state, new_state, details
                    ) VALUES (?, 'DEACTIVATED', CURRENT_TIMESTAMP,
                              '{"active":true}'::jsonb, '{"active":false}'::jsonb,
                              '{"origin":"DETAIL_HTTP_404"}'::jsonb)
                    """, listingId);
        }
    }

    private boolean isSupplyOffer(com.project.scrapping999.domain.OfferType type) {
        return type == com.project.scrapping999.domain.OfferType.SALE
                || type == com.project.scrapping999.domain.OfferType.RENT_DAILY
                || type == com.project.scrapping999.domain.OfferType.RENT_MONTHLY;
    }
    public record DetailRunResult(int attempted, int completed, int notFound, int skipped, int retried) { }
}
