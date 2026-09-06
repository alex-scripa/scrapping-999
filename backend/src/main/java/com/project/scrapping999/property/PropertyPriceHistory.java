package com.project.scrapping999.property;

import com.project.scrapping999.domain.PriceBasis;
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;

@Entity
@Table(name = "property_price_history")
public class PropertyPriceHistory {
    @Id @GeneratedValue(strategy = GenerationType.IDENTITY) private Long id;
    @ManyToOne(fetch = FetchType.LAZY) @JoinColumn(name = "listing_id", nullable = false) private PropertyListing listing;
    @Column(nullable = false) private BigDecimal amount;
    @Column(nullable = false, length = 3) private String currency;
    @Enumerated(EnumType.STRING) @Column(name = "price_basis", nullable = false) private PriceBasis priceBasis;
    @Column(name = "valid_from", nullable = false) private Instant validFrom;
    @Column(name = "valid_to", nullable = false) private Instant validTo;
    protected PropertyPriceHistory() { }
}
