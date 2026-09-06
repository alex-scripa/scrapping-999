package com.project.scrapping999.property;

import com.project.scrapping999.domain.ListingSource;
import com.project.scrapping999.domain.OfferType;
import com.project.scrapping999.domain.PropertyCategory;
import com.project.scrapping999.domain.PropertySubtype;
import jakarta.persistence.*;
import java.time.Instant;

/** Common listing identity and state. Dynamic fields are intentionally separate tables. */
@Entity
@Table(name = "property_listing", uniqueConstraints = @UniqueConstraint(name = "uk_property_listing_source_listing", columnNames = {"source", "source_listing_id"}))
public class PropertyListing {
    @Id @GeneratedValue(strategy = GenerationType.IDENTITY) private Long id;
    @Enumerated(EnumType.STRING) @Column(nullable = false, length = 30) private ListingSource source;
    @Column(name = "source_listing_id", nullable = false, length = 100) private String sourceListingId;
    @Column(name = "canonical_url", nullable = false, columnDefinition = "text") private String canonicalUrl;
    @Enumerated(EnumType.STRING) @Column(name = "property_type", nullable = false, length = 20) private PropertyCategory propertyType;
    @Enumerated(EnumType.STRING) @Column(name = "property_subtype", nullable = false, length = 30) private PropertySubtype propertySubtype;
    @Enumerated(EnumType.STRING) @Column(name = "offer_type", nullable = false, length = 20) private OfferType offerType;
    @Column(columnDefinition = "text") private String title;
    @Column(name = "description_sanitized", columnDefinition = "text") private String descriptionSanitized;
    @Column(name = "first_seen_at", nullable = false) private Instant firstSeenAt;
    @Column(name = "last_seen_at", nullable = false) private Instant lastSeenAt;
    @Column(name = "last_scraped_at", nullable = false) private Instant lastScrapedAt;
    @Column(name = "is_active", nullable = false) private boolean active;
    @Column(name = "content_fingerprint", length = 64) private String contentFingerprint;
    protected PropertyListing() { }
    public Long getId() { return id; }
    public ListingSource getSource() { return source; }
    public String getSourceListingId() { return sourceListingId; }
    public OfferType getOfferType() { return offerType; }
}
