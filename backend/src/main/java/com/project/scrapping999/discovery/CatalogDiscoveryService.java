package com.project.scrapping999.discovery;

import com.project.scrapping999.catalog.CatalogBatch;
import com.project.scrapping999.catalog.CatalogClient;
import com.project.scrapping999.catalog.CatalogContractException;
import com.project.scrapping999.catalog.CatalogListing;
import com.project.scrapping999.catalog.CatalogRequest;
import com.project.scrapping999.config.ScrapingProperties;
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
    private final ScrapingRunRepository runRepository;
    private final ScrapingProperties properties;

    public CatalogDiscoveryService(
            CatalogClient catalogClient,
            DiscoveryUpsertService upsertService,
            ScrapingRunRepository runRepository,
            ScrapingProperties properties) {
        this.catalogClient = catalogClient;
        this.upsertService = upsertService;
        this.runRepository = runRepository;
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
            run.fail(exception.getMessage());
            throw exception;
        } catch (CatalogHttpException | CatalogAccessBlockedException | ResourceAccessException exception) {
            run.recordHttpFailure();
            run.fail(exception.getMessage());
            throw exception;
        } catch (RuntimeException exception) {
            run.fail(exception.getMessage());
            throw exception;
        } finally {
            runRepository.save(run);
        }
    }

    private void executePass(ScrapingProperties.CatalogSegment segment, ScrapingRun run,
                             Consumer<DiscoveryProgress> progress, BooleanSupplier cancelled) {
        int limit = properties.discovery().batchSize();
        int maximumBatches = segment.maximumPageLimit() == null
                ? properties.discovery().maximumPageLimit()
                : Math.min(properties.discovery().maximumPageLimit(), segment.maximumPageLimit());
        int maximumRecords = properties.discovery().maximumRecords();
        int skip = 0;
        Set<String> seenListingIds = new HashSet<>();
        Set<String> seenBatchFingerprints = new HashSet<>();
        long itemsObserved = 0;
        long itemsInserted = 0;
        long itemsRediscovered = 0;

        for (int batchNumber = 0; batchNumber < maximumBatches && skip < maximumRecords; batchNumber++) {
            if (cancelled.getAsBoolean()) throw new RunCancelledException();
            CatalogBatch batch = catalogClient.discover(new CatalogRequest(
                    segment.id(),
                    segment.source(),
                    segment.propertyCategory(),
                    segment.graphQlSubCategoryId(),
                    segment.graphQlSort(),
                    skip,
                    limit));
            List<CatalogListing> listings = batch.listings();
            if (listings.isEmpty()) {
                if (batchNumber == 0) {
                    throw new CatalogContractException("The first GraphQL batch is unexpectedly empty");
                }
                run.complete(true);
                return;
            }

            String fingerprint = listings.stream().map(CatalogListing::sourceListingId).reduce((a, b) -> a + ":" + b).orElseThrow();
            if (!seenBatchFingerprints.add(fingerprint)) {
                throw new CatalogContractException("Repeated GraphQL batch detected; stopping to prevent a pagination cycle");
            }

            int duplicateIds = 0;
            int uniqueIds = 0;
            for (CatalogListing listing : listings) {
                if (!seenListingIds.add(listing.sourceListingId())) {
                    duplicateIds++;
                    continue;
                }
                uniqueIds++;
                DiscoveryUpsertOutcome outcome = upsertService.upsert(new DiscoveryUpsertCommand(
                        segment.source(),
                        listing.sourceListingId(),
                        "https://999.md/ru/" + listing.sourceListingId(),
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
            runRepository.save(run);
            progress.accept(new DiscoveryProgress(segment.id(), batchNumber + 1, batchNumber + 1,
                    itemsObserved, itemsInserted, itemsRediscovered));

            if (listings.size() < limit) {
                run.complete(true);
                return;
            }
            skip += limit;
        }
        run.complete(false);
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
