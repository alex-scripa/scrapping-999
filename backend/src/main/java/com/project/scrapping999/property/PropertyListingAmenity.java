package com.project.scrapping999.property;

import jakarta.persistence.*;
import java.time.Instant;

@Entity
@Table(name = "property_listing_amenity", uniqueConstraints = @UniqueConstraint(name = "uk_property_listing_amenity", columnNames = {"listing_id", "amenity_code"}))
public class PropertyListingAmenity {
    @Id @GeneratedValue(strategy = GenerationType.IDENTITY) private Long id;
    @ManyToOne(fetch = FetchType.LAZY) @JoinColumn(name = "listing_id", nullable = false) private PropertyListing listing;
    @Column(name = "amenity_code", nullable = false) private String amenityCode;
    @Column(name = "raw_label", nullable = false, columnDefinition = "text") private String rawLabel;
    @Column(name = "first_seen_at", nullable = false) private Instant firstSeenAt;
    @Column(name = "last_seen_at", nullable = false) private Instant lastSeenAt;
    protected PropertyListingAmenity() { }
}
