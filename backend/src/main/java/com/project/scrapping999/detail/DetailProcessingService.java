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
    private final ListingAvailabilityService availability;
    private final DetailQueueLeaseService leases;
    private final ScrapingRunRepository runRepository;

    public DetailProcessingService(ListingDiscoveryQueueRepository queue, CatalogHttpClient http, DetailPageParser parser, BnmExchangeRateClient bnmRates,
                                   PropertyNormalizer normalizer, ListingValidator validator, ListingPersistenceService persistence,
                                   ListingAvailabilityService availability, DetailQueueLeaseService leases, ScrapingRunRepository runRepository) {
        this.queue = queue; this.http = http; this.parser = parser; this.bnmRates = bnmRates; this.normalizer = normalizer;
        this.validator = validator; this.persistence = persistence; this.availability = availability;
        this.leases = leases; this.runRepository = runRepository;
    }

    public DetailRunResult process(int requestedLimit) {
        return process(requestedLimit, null, progress -> {}, () -> false);
    }

    public DetailRunResult process(int requestedLimit, UUID jobId, Consumer<DetailProgress> progress, BooleanSupplier cancelled) {
        int attempted = 0, completed = 0, notFound = 0, skipped = 0, retried = 0, failed = 0;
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
        try {
            for (var record : records) {
                String lease = UUID.randomUUID().toString();
                if (cancelled.getAsBoolean()) throw new RunCancelledException();
                if (!leases.claim(record.getId(), jobId, lease)) continue;
                attempted++;
                try {
                    var page = parser.parse(http.get(URI.create(record.getCanonicalUrl())).body());
                    if (page.offerType() == com.project.scrapping999.domain.OfferType.UNKNOWN) {
                        throw new CatalogContractException("Listing offer type could not be classified authoritatively");
                    }
                    if (!isSupplyOffer(page.offerType())) {
                        leases.complete(record.getId(), jobId, lease, DiscoveryQueueStatus.SKIPPED_UNSUPPORTED_OFFER_TYPE,
                                "unsupported_offer_type=" + page.offerType().name(), () -> {}); skipped++;
                        progress.accept(new DetailProgress(completed + notFound + skipped + retried + failed, completed, skipped, notFound, retried, failed));
                        runRepository.save(run);
                        continue;
                    }
                    var normalized = normalizer.normalize(page, record.getPropertyCategory());
                    var warnings = validator.validate(record.getCanonicalUrl(), page, normalized);
                    var exchangeRate = rates.computeIfAbsent(page.price().currency(), bnmRates::rateForToday);
                    var eurRate = "EUR".equals(page.price().currency()) ? exchangeRate : rates.computeIfAbsent("EUR", bnmRates::rateForToday);
                    if (cancelled.getAsBoolean()) throw new RunCancelledException();
                    leases.complete(record.getId(), jobId, lease, DiscoveryQueueStatus.COMPLETED, null,
                            () -> persistence.persist(record, page, normalized, warnings, exchangeRate, eurRate)); completed++; run.recordUpsert(true);
                } catch (CatalogHttpException exception) {
                    if (exception.statusCode() == 404) {
                        leases.complete(record.getId(), jobId, lease, DiscoveryQueueStatus.NOT_FOUND, null,
                                () -> availability.recordHttp404(record.getSource().name(),
                                        record.getSourceListingId(), Instant.now()));
                        notFound++;
                    }
                    else { leases.complete(record.getId(), jobId, lease, DiscoveryQueueStatus.RETRY, exception.getMessage(), () -> {}); retried++; }
                    run.recordHttpFailure();
                } catch (RunCancelledException exception) {
                    throw exception;
                } catch (CatalogContractException exception) {
                    // A valid HTTP response with an unsupported/missing source field
                    // cannot be fixed by retrying the same page on every pass.
                    log.warn("Detail contract failure for queue record {}: {}", record.getId(), exception.getMessage());
                    leases.complete(record.getId(), jobId, lease, DiscoveryQueueStatus.FAILED, exception.getMessage(), () -> {});
                    failed++;
                    run.recordHttpFailure();
                } catch (RuntimeException exception) {
                    String errorType = exception.getClass().getSimpleName();
                    // Driver and parser exception messages may echo input values.
                    log.warn("Detail processing failed for queue record {} ({})", record.getId(), errorType);
                    leases.complete(record.getId(), jobId, lease, DiscoveryQueueStatus.RETRY,
                            "Detail processing failed (" + errorType + ")", () -> {}); retried++; run.recordHttpFailure();
                } finally {
                    leases.release(record.getId(), jobId, lease);
                }
                progress.accept(new DetailProgress(completed + notFound + skipped + retried + failed, completed, skipped, notFound, retried, failed));
                runRepository.save(run);
            }
        } catch (RunCancelledException exception) {
            run.cancel();
            runRepository.save(run);
            throw exception;
        }
        run.complete(true);
        runRepository.save(run);
        return new DetailRunResult(attempted, completed, notFound, skipped, retried, failed);
    }
    /**
     * Fetches and stores one queued listing right away, outside any scraping job: used when someone checks the price
     * of a listing that collection has not reached yet. Same parser, validation, exchange rates and persistence as
     * {@link #process}; the shared request limiter still applies.
     */
    public DiscoveryQueueStatus processOne(com.project.scrapping999.domain.ListingDiscoveryQueue record) {
        String lease = UUID.randomUUID().toString();
        if (!leases.claim(record.getId(), null, lease)) return DiscoveryQueueStatus.PROCESSING;
        try {
            var page = parser.parse(http.get(URI.create(record.getCanonicalUrl())).body());
            if (page.offerType() == com.project.scrapping999.domain.OfferType.UNKNOWN || !isSupplyOffer(page.offerType())) {
                leases.complete(record.getId(), null, lease, DiscoveryQueueStatus.SKIPPED_UNSUPPORTED_OFFER_TYPE,
                        "unsupported_offer_type=" + page.offerType().name(), () -> {});
                return DiscoveryQueueStatus.SKIPPED_UNSUPPORTED_OFFER_TYPE;
            }
            var normalized = normalizer.normalize(page, record.getPropertyCategory());
            var warnings = validator.validate(record.getCanonicalUrl(), page, normalized);
            var exchangeRate = bnmRates.rateForToday(page.price().currency());
            var eurRate = "EUR".equals(page.price().currency()) ? exchangeRate : bnmRates.rateForToday("EUR");
            leases.complete(record.getId(), null, lease, DiscoveryQueueStatus.COMPLETED, null,
                    () -> persistence.persist(record, page, normalized, warnings, exchangeRate, eurRate));
            return DiscoveryQueueStatus.COMPLETED;
        } catch (CatalogHttpException exception) {
            if (exception.statusCode() == 404) {
                leases.complete(record.getId(), null, lease, DiscoveryQueueStatus.NOT_FOUND, null,
                        () -> availability.recordHttp404(record.getSource().name(), record.getSourceListingId(), Instant.now()));
                return DiscoveryQueueStatus.NOT_FOUND;
            }
            leases.complete(record.getId(), null, lease, DiscoveryQueueStatus.RETRY, exception.getMessage(), () -> {});
            return DiscoveryQueueStatus.RETRY;
        } catch (CatalogContractException exception) {
            log.warn("On-demand detail contract failure for queue record {}: {}", record.getId(), exception.getMessage());
            leases.complete(record.getId(), null, lease, DiscoveryQueueStatus.FAILED, exception.getMessage(), () -> {});
            return DiscoveryQueueStatus.FAILED;
        } catch (RuntimeException exception) {
            log.warn("On-demand detail processing failed for queue record {} ({})", record.getId(), exception.getClass().getSimpleName());
            leases.complete(record.getId(), null, lease, DiscoveryQueueStatus.RETRY,
                    "Detail processing failed (" + exception.getClass().getSimpleName() + ")", () -> {});
            return DiscoveryQueueStatus.RETRY;
        } finally {
            leases.release(record.getId(), null, lease);
        }
    }

    private boolean isSupplyOffer(com.project.scrapping999.domain.OfferType type) {
        return type == com.project.scrapping999.domain.OfferType.SALE
                || type == com.project.scrapping999.domain.OfferType.RENT_DAILY
                || type == com.project.scrapping999.domain.OfferType.RENT_MONTHLY;
    }
    public record DetailRunResult(int attempted, int completed, int notFound, int skipped, int retried, int failed) { }
}
