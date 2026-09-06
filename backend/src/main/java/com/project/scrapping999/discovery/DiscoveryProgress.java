package com.project.scrapping999.discovery;

public record DiscoveryProgress(String segment, int page, int pagesProcessed, long itemsObserved,
                                long itemsInserted, long itemsRediscovered) { }
