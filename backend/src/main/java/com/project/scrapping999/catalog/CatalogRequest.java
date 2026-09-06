package com.project.scrapping999.catalog;

import com.project.scrapping999.domain.ListingSource;
import com.project.scrapping999.domain.PropertyCategory;

public record CatalogRequest(
        String segmentId,
        ListingSource source,
        PropertyCategory propertyCategory,
        int subCategoryId,
        String sort,
        int skip,
        int limit) {

    public CatalogRequest {
        if (segmentId == null || segmentId.isBlank()) {
            throw new IllegalArgumentException("segmentId is required");
        }
        if (subCategoryId <= 0 || skip < 0 || limit <= 0) {
            throw new IllegalArgumentException("subCategoryId, skip and limit must be positive where applicable");
        }
    }
}
