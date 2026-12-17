package com.project.scrapping999.discovery;

import com.project.scrapping999.catalog.CatalogBatch;
import com.project.scrapping999.catalog.CatalogClient;
import com.project.scrapping999.catalog.CatalogContractException;
import com.project.scrapping999.catalog.CatalogListing;
import com.project.scrapping999.catalog.CatalogRequest;
import com.project.scrapping999.config.ScrapingProperties;
import com.project.scrapping999.detail.DescriptionSanitizer;
import com.project.scrapping999.domain.OfferType;
import com.project.scrapping999.domain.ScrapingRun;
import com.project.scrapping999.domain.ScrapingRunType;
import com.project.scrapping999.http.CatalogHttpException;
import com.project.scrapping999.http.CatalogAccessBlockedException;
import com.project.scrapping999.scraping.RunCancelledException;
import java.time.Instant;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.UUID;
import java.util.function.BooleanSupplier;
import java.util.function.Consumer;
import org.springframework.stereotype.Service;
import org.springframework.web.client.ResourceAccessException;

/** Coordinates bounded, repeatable discovery passes without fetching listing detail pages. */
@Service
public class CatalogDiscoveryService {

    private final CatalogClient catalogClient;
    private final DiscoveryUpsertService upsertService;
    private final DiscoveryObservationService observationService;
    private final ScrapingRunRepository runRepository;
    private final DiscoverySegmentCheckpointService checkpointService;
    private final ScrapingProperties properties;
    private final DiscoveryScanPlanner scanPlanner = new DiscoveryScanPlanner();

    public CatalogDiscoveryService(
            CatalogClient catalogClient,
            DiscoveryUpsertService upsertService,
            DiscoveryObservationService observationService,
            ScrapingRunRepository runRepository,
            DiscoverySegmentCheckpointService checkpointService,
            ScrapingProperties properties) {
        this.catalogClient = catalogClient;
        this.upsertService = upsertService;
        this.observationService = observationService;
        this.runRepository = runRepository;
        this.checkpointService = checkpointService;
        this.properties = properties;
    }

    public void discoverConfiguredSegments() {
        discoverConfiguredSegments(null, progress -> {}, () -> false);
    }

    public void discoverConfiguredSegments(UUID jobId, Consumer<DiscoveryProgress> progress, BooleanSupplier cancelled) {
        for (int pass = 1; pass <= properties.discovery().passes(); pass++) {
            for (ScrapingProperties.CatalogSegment segment : properties.discovery().catalogSegments()) {
                if (segment.enabled()) {
                    discoverSegment(segment, pass, jobId, progress, cancelled);
                }
            }
        }
    }

    public void discoverSegment(ScrapingProperties.CatalogSegment segment, int passNumber) {
        discoverSegment(segment, passNumber, null, progress -> {}, () -> false);
    }

    private void discoverSegment(ScrapingProperties.CatalogSegment segment, int passNumber, UUID jobId,
                                 Consumer<DiscoveryProgress> progress, BooleanSupplier cancelled) {
        requireGraphQlSegment(segment);
        ScrapingRun run = runRepository.save(new ScrapingRun(
                ScrapingRunType.DISCOVERY, segment.source(), segment.id(), passNumber, Instant.now()));
        run.setJobId(jobId);
        runRepository.save(run);
        try {
            executePass(segment, run, progress, cancelled);
        } catch (RunCancelledException exception) {
            run.cancel();
            throw exception;
        } catch (CatalogContractException exception) {
            run.recordGraphQlFailure();
            run.fail(DescriptionSanitizer.removeContacts(exception.getMessage()));
            throw exception;
        } catch (CatalogHttpException | CatalogAccessBlockedException | ResourceAccessException exception) {
            run.recordHttpFailure();
            run.fail(DescriptionSanitizer.removeContacts(exception.getMessage()));
            throw exception;
        } catch (RuntimeException exception) {
            run.fail(DescriptionSanitizer.removeContacts(exception.getMessage()));
            throw exception;
        } finally {
            runRepository.save(run);
        }
    }

    private void executePass(ScrapingProperties.CatalogSegment segment, ScrapingRun run,
                             Consumer<DiscoveryProgress> progress, BooleanSupplier cancelled) {
        checkCancelled(cancelled);
        int limit = properties.discovery().batchSize();
        int maximumBatches = segment.maximumPageLimit() == null
                ? properties.discovery().maximumPageLimit()
                : Math.min(properties.discovery().maximumPageLimit(), segment.maximumPageLimit());
        int maximumRecords = properties.discovery().maximumRecords();
        Instant plannedAt = Instant.now();
        DiscoverySegmentCheckpointService.Checkpoint checkpoint = checkpointService.find(segment.id()).orElse(null);
        CatalogBatch firstBatch = null;
        long currentTotalCount;
        boolean fullSweepScheduled = checkpoint == null || checkpoint.lastFullSweepAt() == null
                || !checkpoint.lastFullSweepAt().plus(properties.discovery().fullSweepInterval()).isAfter(plannedAt);
        if (fullSweepScheduled) {
            firstBatch = catalogClient.discover(request(segment, 0, Math.min(limit, maximumRecords)));
            currentTotalCount = firstBatch.totalCount();
        } else {
            CatalogBatch countProbe = catalogClient.discover(request(segment, 0, 1));
            currentTotalCount = countProbe.totalCount();
        }
        checkCancelled(cancelled);
        DiscoveryScanPlanner.Plan plan = scanPlanner.plan(checkpoint, currentTotalCount, plannedAt,
                properties.discovery().fullSweepInterval(), limit,
                properties.discovery().incrementalOverlapPages());
        if (firstBatch != null && currentTotalCount > 0 && firstBatch.listings().isEmpty()) {
            throw new CatalogContractException("The catalog reported listings but returned an empty first batch");
        }
        run.setDiscoveryMode(plan.mode());
        int skip = plan.startSkip();
        Set<String> seenListingIds = new HashSet<>();
        Set<String> seenBatchFingerprints = new HashSet<>();
        long itemsObserved = 0;
        long itemsInserted = 0;
        long itemsRediscovered = 0;
        int batchesProcessed = 0;

        if (plan.targetTotalCount() == 0) {
            if (firstBatch == null) firstBatch = catalogClient.discover(request(segment, 0, Math.min(limit, maximumRecords)));
            checkCancelled(cancelled);
            if (!firstBatch.listings().isEmpty()) {
                throw new CatalogContractException("Catalog returned listings while its reported count was zero");
            }
            run.recordBatch(limit, 0, 0, 0);
            progress.accept(new DiscoveryProgress(segment.id(), 1, 1, 0, 0, 0));
            checkCancelled(cancelled);
            run.complete(true);
            checkpointService.recordSuccessfulScan(segment.id(), 0, plan.fullSweep(), Instant.now(), run.getJobId());
            return;
        }

        while (batchesProcessed < maximumBatches && skip < plan.targetTotalCount()
                && itemsObserved < maximumRecords) {
            if (cancelled.getAsBoolean()) throw new RunCancelledException();
            int requestLimit = (int) Math.min(limit,
                    Math.min(plan.targetTotalCount() - skip, maximumRecords - itemsObserved));
            CatalogBatch batch;
            if (firstBatch != null && skip == 0) {
                batch = firstBatch;
                firstBatch = null;
            } else {
                batch = catalogClient.discover(request(segment, skip, requestLimit));
            }
            checkCancelled(cancelled);
            List<CatalogListing> listings = batch.listings();
            if (listings.isEmpty()) {
                finishAtCatalogEnd(segment.id(), run, checkpoint, plan, skip);
                return;
            }
            if (listings.size() > requestLimit) {
                throw new CatalogContractException("GraphQL returned more listings than the requested batch size");
            }

            String fingerprint = listings.stream().map(CatalogListing::sourceListingId).reduce((a, b) -> a + ":" + b).orElseThrow();
            if (!seenBatchFingerprints.add(fingerprint)) {
                throw new CatalogContractException("Repeated GraphQL batch detected; stopping to prevent a pagination cycle");
            }

            int duplicateIds = 0;
            int uniqueIds = 0;
            int positionInPage = 0;
            int pageNumber = skip / limit + 1;
            for (CatalogListing listing : listings) {
                positionInPage++;
                String canonicalUrl = "https://999.md/ru/" + listing.sourceListingId();
                observationService.record(run.getId(), listing.sourceListingId(), pageNumber,
                        positionInPage, listing.previewTitle());
                if (!seenListingIds.add(listing.sourceListingId())) {
                    duplicateIds++;
                    continue;
                }
                uniqueIds++;
                DiscoveryUpsertOutcome outcome = upsertService.upsert(new DiscoveryUpsertCommand(
                        segment.source(),
                        listing.sourceListingId(),
                        canonicalUrl,
                        listing.previewTitle(),
                        null,
                        null,
                        segment.propertyCategory(),
                        OfferType.UNKNOWN,
                        segment.id()));
                run.recordUpsert(outcome == DiscoveryUpsertOutcome.INSERTED);
                if (outcome == DiscoveryUpsertOutcome.INSERTED) itemsInserted++; else itemsRediscovered++;
            }
            run.recordBatch(limit, listings.size(), uniqueIds, duplicateIds);
            itemsObserved += listings.size();
            batchesProcessed++;
            runRepository.save(run);
            progress.accept(new DiscoveryProgress(segment.id(), pageNumber, batchesProcessed,
                    itemsObserved, itemsInserted, itemsRediscovered));

            skip += listings.size();
            if (listings.size() < requestLimit && skip < plan.targetTotalCount()) {
                CatalogBatch endProbe = catalogClient.discover(request(segment, skip, 1));
                checkCancelled(cancelled);
                if (endProbe.listings().isEmpty()) {
                    finishAtCatalogEnd(segment.id(), run, checkpoint, plan, skip);
                    return;
                }
            }
        }
        checkCancelled(cancelled);
        boolean reachedTargetEnd = skip >= plan.targetTotalCount();
        run.complete(reachedTargetEnd);
        if (reachedTargetEnd) {
            checkpointService.recordSuccessfulScan(segment.id(), plan.targetTotalCount(), plan.fullSweep(), Instant.now(), run.getJobId());
        }
    }

    private void finishAtCatalogEnd(String segmentId, ScrapingRun run,
                                    DiscoverySegmentCheckpointService.Checkpoint checkpoint,
                                    DiscoveryScanPlanner.Plan plan, int observedEnd) {
        boolean endIsConsistent = plan.fullSweep()
                || checkpoint != null && observedEnd >= checkpoint.lastSuccessfulTotalCount();
        if (!endIsConsistent) {
            run.complete(false);
            checkpointService.requireFullSweep(segmentId, run.getJobId());
            return;
        }
        run.complete(true);
        checkpointService.recordSuccessfulScan(segmentId, observedEnd, plan.fullSweep(), Instant.now(), run.getJobId());
    }

    private void checkCancelled(BooleanSupplier cancelled) {
        if (cancelled.getAsBoolean()) throw new RunCancelledException();
    }

    private CatalogRequest request(ScrapingProperties.CatalogSegment segment, int skip, int limit) {
        return new CatalogRequest(segment.id(), segment.source(), segment.propertyCategory(),
                segment.graphQlSubCategoryId(), segment.graphQlSort(), skip, limit);
    }

    private void requireGraphQlSegment(ScrapingProperties.CatalogSegment segment) {
        if (segment.graphQlSubCategoryId() == null || segment.graphQlSubCategoryId() <= 0) {
            throw new IllegalArgumentException("A GraphQL subcategory id is required for segment " + segment.id());
        }
        if (segment.graphQlSort() == null || segment.graphQlSort().isBlank()) {
            throw new IllegalArgumentException("A GraphQL sort is required for segment " + segment.id());
        }
    }
}
