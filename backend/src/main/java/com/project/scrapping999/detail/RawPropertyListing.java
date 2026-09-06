package com.project.scrapping999.detail;

import com.project.scrapping999.domain.OfferType;
import com.project.scrapping999.domain.PropertyCategory;
import com.project.scrapping999.domain.PropertySubtype;
import java.time.Instant;
import java.util.List;

/** Parser output only. It deliberately has no persistence dependencies and no photo/contact fields. */
public record RawPropertyListing(
        String title,
        String description,
        RawPropertyPrice price,
        OfferType offerType,
        PropertyCategory propertyType,
        PropertySubtype propertySubtype,
        RawPropertyLocation location,
        List<RawPropertyAttribute> attributes,
        List<RawPropertyAmenity> amenities,
        Instant sourceUpdatedAt,
        Instant publishedAt) {

    /** Constructor used by the parser before publication date extraction was added. */
    public RawPropertyListing(String title, String description, RawPropertyPrice price, OfferType offerType,
                              PropertyCategory propertyType, PropertySubtype propertySubtype, RawPropertyLocation location,
                              List<RawPropertyAttribute> attributes, List<RawPropertyAmenity> amenities,
                              Instant sourceUpdatedAt) {
        this(title, description, price, offerType, propertyType, propertySubtype, location, attributes, amenities,
                sourceUpdatedAt, null);
    }

    /** Backwards-compatible constructor for parser/service tests that do not provide a source update date. */
    public RawPropertyListing(String title, String description, RawPropertyPrice price, OfferType offerType,
                              PropertyCategory propertyType, PropertySubtype propertySubtype, RawPropertyLocation location,
                              List<RawPropertyAttribute> attributes, List<RawPropertyAmenity> amenities) {
        this(title, description, price, offerType, propertyType, propertySubtype, location, attributes, amenities, null, null);
    }
}
