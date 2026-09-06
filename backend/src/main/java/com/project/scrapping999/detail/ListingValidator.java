package com.project.scrapping999.detail;

import com.project.scrapping999.catalog.CatalogContractException;
import com.project.scrapping999.domain.OfferType;
import java.net.URI;
import java.util.ArrayList;
import java.util.List;
import org.springframework.stereotype.Component;

/** Rejects invalid facts and returns non-fatal structured warnings for incomplete valid listings. */
@Component
public class ListingValidator {
    public List<String> validate(String canonicalUrl, RawPropertyListing raw, NormalizedProperty normalized) {
        try {
            URI uri = URI.create(canonicalUrl);
            if (!"https".equals(uri.getScheme()) || uri.getHost() == null) throw new IllegalArgumentException();
        } catch (IllegalArgumentException exception) {
            throw new CatalogContractException("Listing canonical URL is invalid", exception);
        }
        if (normalized.propertyType() == null) throw new CatalogContractException("Listing property type is unsupported");
        if (raw.offerType() == OfferType.UNKNOWN) throw new CatalogContractException("Listing offer type cannot be classified authoritatively");
        if (raw.price().amount() == null || raw.price().amount().signum() <= 0) throw new CatalogContractException("Listing price must be positive");
        if (!List.of("MDL", "EUR", "USD").contains(raw.price().currency())) throw new CatalogContractException("Listing currency is unsupported");
        if (normalized.location().latitude() != null && (normalized.location().latitude().doubleValue() < -90 || normalized.location().latitude().doubleValue() > 90)) throw new CatalogContractException("Listing latitude is invalid");
        if (normalized.location().longitude() != null && (normalized.location().longitude().doubleValue() < -180 || normalized.location().longitude().doubleValue() > 180)) throw new CatalogContractException("Listing longitude is invalid");
        List<String> warnings = new ArrayList<>();
        Integer floor = (Integer) normalized.fields().get("floor");
        Integer totalFloors = (Integer) normalized.fields().get("floors_total");
        if (floor != null && totalFloors != null && floor > totalFloors) warnings.add("FLOOR_EXCEEDS_TOTAL_FLOORS");
        return warnings;
    }
}
