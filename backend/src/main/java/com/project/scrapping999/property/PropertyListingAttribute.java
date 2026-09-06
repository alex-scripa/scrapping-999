package com.project.scrapping999.property;

import jakarta.persistence.*;
import java.time.Instant;

@Entity
@Table(name = "property_listing_attribute")
public class PropertyListingAttribute {
    @Id @GeneratedValue(strategy = GenerationType.IDENTITY) private Long id;
    @ManyToOne(fetch = FetchType.LAZY) @JoinColumn(name = "listing_id", nullable = false) private PropertyListing listing;
    @Column(name = "attribute_code", nullable = false) private String attributeCode;
    @Column(name = "raw_label", nullable = false, columnDefinition = "text") private String rawLabel;
    @Column(name = "raw_value", nullable = false, columnDefinition = "text") private String rawValue;
    @Column(name = "first_seen_at", nullable = false) private Instant firstSeenAt;
    @Column(name = "last_seen_at", nullable = false) private Instant lastSeenAt;
    protected PropertyListingAttribute() { }
}
