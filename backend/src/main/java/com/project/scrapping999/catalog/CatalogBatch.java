package com.project.scrapping999.catalog;

import java.util.List;

public record CatalogBatch(long totalCount, List<CatalogListing> listings) {

    public CatalogBatch {
        listings = List.copyOf(listings);
    }
}
