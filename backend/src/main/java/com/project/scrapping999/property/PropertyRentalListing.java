package com.project.scrapping999.property;

import com.project.scrapping999.domain.RentalPeriodType;
import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "property_rental_listing")
public class PropertyRentalListing {
    @Id @Column(name = "listing_id") private Long listingId;
    @OneToOne(fetch = FetchType.LAZY) @MapsId @JoinColumn(name = "listing_id") private PropertyListing listing;
    @Column(name = "rent_amount", nullable = false) private BigDecimal rentAmount;
    @Column(nullable = false, length = 3) private String currency;
    @Column(name = "rent_amount_mdl", nullable = false) private BigDecimal rentAmountMdl;
    @Enumerated(EnumType.STRING) @Column(name = "rental_period_type", nullable = false) private RentalPeriodType rentalPeriodType;
    protected PropertyRentalListing() { }
}
