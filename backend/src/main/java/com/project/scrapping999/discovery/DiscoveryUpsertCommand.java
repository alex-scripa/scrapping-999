package com.project.scrapping999.discovery;

import com.project.scrapping999.domain.ListingSource;
import com.project.scrapping999.domain.OfferType;
import com.project.scrapping999.domain.PropertyCategory;
import java.math.BigDecimal;
import java.util.Locale;
import java.util.Objects;

public record DiscoveryUpsertCommand(
        ListingSource source,
        String sourceListingId,
        String canonicalUrl,
        String previewTitle,
        BigDecimal previewPrice,
        String previewCurrency,
        PropertyCategory propertyCategory,
        OfferType previewOfferType,
        String catalogSegment) {

    public DiscoveryUpsertCommand {
        Objects.requireNonNull(source, "source is required");
        sourceListingId = requireText(sourceListingId, "sourceListingId");
        canonicalUrl = requireText(canonicalUrl, "canonicalUrl");
        if (previewPrice != null && previewPrice.signum() <= 0) {
            throw new IllegalArgumentException("previewPrice must be positive");
        }
        if (previewCurrency != null) {
            previewCurrency = previewCurrency.trim().toUpperCase(Locale.ROOT);
        }
    }

    private static String requireText(String value, String name) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(name + " is required");
        }
        return value.trim();
    }
}
