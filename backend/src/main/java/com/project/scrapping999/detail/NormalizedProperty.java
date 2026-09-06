package com.project.scrapping999.detail;

import com.project.scrapping999.domain.PropertyCategory;
import com.project.scrapping999.domain.PropertySubtype;
import java.util.List;
import java.util.Map;

/** Sanitized, typed values ready for persistence; rawAttributes preserves every safe source feature. */
public record NormalizedProperty(
        PropertyCategory propertyType,
        PropertySubtype propertySubtype,
        String descriptionSanitized,
        String descriptionLanguage,
        Map<String, Object> fields,
        List<RawPropertyAttribute> rawAttributes,
        List<RawPropertyAttribute> dynamicAttributes,
        List<RawPropertyAmenity> amenities,
        RawPropertyLocation location) {

    /** Backwards-compatible constructor for services/tests that only provide dynamic attributes. */
    public NormalizedProperty(PropertyCategory propertyType, PropertySubtype propertySubtype, String descriptionSanitized,
                              String descriptionLanguage, Map<String, Object> fields,
                              List<RawPropertyAttribute> dynamicAttributes, List<RawPropertyAmenity> amenities,
                              RawPropertyLocation location) {
        this(propertyType, propertySubtype, descriptionSanitized, descriptionLanguage, fields, dynamicAttributes, dynamicAttributes, amenities, location);
    }
}
