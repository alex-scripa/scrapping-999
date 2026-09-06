package com.project.scrapping999.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.math.BigDecimal;
import java.time.Instant;

@Entity
@Table(name = "listing_discovery_queue")
public class ListingDiscoveryQueue {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 30)
    private ListingSource source;

    @Column(name = "source_listing_id", nullable = false, length = 100)
    private String sourceListingId;

    @Column(name = "canonical_url", nullable = false, columnDefinition = "text")
    private String canonicalUrl;

    @Column(name = "preview_title", columnDefinition = "text")
    private String previewTitle;

    @Column(name = "preview_price", precision = 14, scale = 2)
    private BigDecimal previewPrice;

    @Column(name = "preview_currency", length = 3)
    private String previewCurrency;

    @Enumerated(EnumType.STRING)
    @Column(name = "property_category", length = 20)
    private PropertyCategory propertyCategory;

    @Enumerated(EnumType.STRING)
    @Column(name = "preview_offer_type", length = 20)
    private OfferType previewOfferType;

    @Column(name = "catalog_segment", length = 200)
    private String catalogSegment;

    @Column(name = "first_discovered_at", nullable = false)
    private Instant firstDiscoveredAt;

    @Column(name = "last_discovered_at", nullable = false)
    private Instant lastDiscoveredAt;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 20)
    private DiscoveryQueueStatus status;

    @Column(name = "attempt_count", nullable = false)
    private int attemptCount;

    @Column(name = "next_retry_at")
    private Instant nextRetryAt;

    @Column(name = "last_error", columnDefinition = "text")
    private String lastError;

    @Column(name = "locked_at")
    private Instant lockedAt;

    @Column(name = "worker_id", length = 100)
    private String workerId;

    protected ListingDiscoveryQueue() {
    }

    public Long getId() {
        return id;
    }

    public String getSourceListingId() {
        return sourceListingId;
    }

    public String getCanonicalUrl() {
        return canonicalUrl;
    }

    public ListingSource getSource() { return source; }

    public PropertyCategory getPropertyCategory() { return propertyCategory; }

    public String getPreviewTitle() {
        return previewTitle;
    }

    public BigDecimal getPreviewPrice() {
        return previewPrice;
    }

    public DiscoveryQueueStatus getStatus() {
        return status;
    }

    public Instant getFirstDiscoveredAt() {
        return firstDiscoveredAt;
    }

    public Instant getLastDiscoveredAt() {
        return lastDiscoveredAt;
    }
}
