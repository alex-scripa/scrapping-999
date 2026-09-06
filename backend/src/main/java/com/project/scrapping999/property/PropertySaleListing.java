package com.project.scrapping999.property;

import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "property_sale_listing")
public class PropertySaleListing {
    @Id @Column(name = "listing_id") private Long listingId;
    @OneToOne(fetch = FetchType.LAZY) @MapsId @JoinColumn(name = "listing_id") private PropertyListing listing;
    @Column(name = "sale_price", nullable = false) private BigDecimal salePrice;
    @Column(nullable = false, length = 3) private String currency;
    @Column(name = "price_mdl", nullable = false) private BigDecimal priceMdl;
    protected PropertySaleListing() { }
}
