package com.project.scrapping999.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.time.Instant;
import java.util.UUID;

@Entity
@Table(name = "scraping_run")
public class ScrapingRun {

    @Id
    private UUID id;

    @Enumerated(EnumType.STRING)
    @Column(name = "run_type", nullable = false, length = 20)
    private ScrapingRunType runType;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 30)
    private ListingSource source;

    @Column(name = "catalog_segment", nullable = false, length = 100)
    private String catalogSegment;

    @Column(name = "pass_number", nullable = false)
    private int passNumber;

    @Column(name = "discovery_mode", length = 20)
    private String discoveryMode;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 20)
    private ScrapingRunStatus status;

    @Column(name = "started_at", nullable = false)
    private Instant startedAt;

    @Column(name = "finished_at")
    private Instant finishedAt;

    @Column(name = "discovered_count", nullable = false)
    private long discoveredCount;

    @Column(name = "inserted_count", nullable = false)
    private long insertedCount;

    @Column(name = "updated_count", nullable = false)
    private long updatedCount;

    @Column(name = "unchanged_count", nullable = false)
    private long unchangedCount;

    @Column(name = "failed_count", nullable = false)
    private long failedCount;

    @Column(name = "pages_processed", nullable = false)
    private int pagesProcessed;

    @Column(name = "listing_cards_observed", nullable = false)
    private long listingCardsObserved;

    @Column(name = "unique_ids_observed", nullable = false)
    private long uniqueIdsObserved;

    @Column(name = "rediscovered_count", nullable = false)
    private long rediscoveredCount;

    @Column(name = "parsing_failure_count", nullable = false)
    private long parsingFailureCount;

    @Column(name = "http_failure_count", nullable = false)
    private long httpFailureCount;

    @Column(name = "final_page_reached", nullable = false)
    private boolean finalPageReached;

    @Column(name = "batch_size")
    private Integer batchSize;

    @Column(name = "duplicate_id_count", nullable = false)
    private long duplicateIdCount;

    @Column(name = "graphql_error_count", nullable = false)
    private long graphqlErrorCount;

    @Column(name = "error_information", columnDefinition = "text")
    private String errorInformation;

    @Column(name = "job_id")
    private UUID jobId;

    protected ScrapingRun() {
    }

    public ScrapingRun(
            ScrapingRunType runType, ListingSource source, String catalogSegment, int passNumber, Instant startedAt) {
        if (catalogSegment == null || catalogSegment.isBlank()) {
            throw new IllegalArgumentException("catalogSegment is required");
        }
        if (passNumber < 1) {
            throw new IllegalArgumentException("passNumber must be positive");
        }
        this.id = UUID.randomUUID();
        this.runType = runType;
        this.source = source;
        this.catalogSegment = catalogSegment;
        this.passNumber = passNumber;
        this.status = ScrapingRunStatus.RUNNING;
        this.startedAt = startedAt;
    }

    public UUID getId() {
        return id;
    }

    public UUID getJobId() {
        return jobId;
    }

    public String getDiscoveryMode() {
        return discoveryMode;
    }

    public void setDiscoveryMode(String discoveryMode) {
        if (discoveryMode != null && !"FULL".equals(discoveryMode) && !"INCREMENTAL".equals(discoveryMode)) {
            throw new IllegalArgumentException("discoveryMode must be FULL or INCREMENTAL");
        }
        this.discoveryMode = discoveryMode;
    }

    public void setJobId(UUID jobId) {
        this.jobId = jobId;
    }

    public void recordBatch(int configuredBatchSize, int rawIds, int uniqueIds, int duplicateIds) {
        this.batchSize = configuredBatchSize;
        this.pagesProcessed++;
        this.discoveredCount += rawIds;
        this.listingCardsObserved += rawIds;
        this.uniqueIdsObserved += uniqueIds;
        this.duplicateIdCount += duplicateIds;
    }

    public void recordUpsert(boolean inserted) {
        if (inserted) {
            this.insertedCount++;
        } else {
            this.rediscoveredCount++;
        }
    }

    public void recordGraphQlFailure() {
        this.graphqlErrorCount++;
        this.failedCount++;
    }

    public void recordHttpFailure() {
        this.httpFailureCount++;
        this.failedCount++;
    }

    public void complete(boolean finalBatchReached) {
        this.finalPageReached = finalBatchReached;
        this.status = finalBatchReached ? ScrapingRunStatus.SUCCESS : ScrapingRunStatus.PARTIAL_SUCCESS;
        this.finishedAt = java.time.Instant.now();
    }

    public void fail(String information) {
        this.status = ScrapingRunStatus.FAILED;
        this.errorInformation = information;
        this.finishedAt = java.time.Instant.now();
    }

    public void cancel() {
        this.status = ScrapingRunStatus.CANCELLED;
        this.errorInformation = "Cancelled by API request";
        this.finishedAt = java.time.Instant.now();
    }
}
