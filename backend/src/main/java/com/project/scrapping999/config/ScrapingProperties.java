package com.project.scrapping999.config;

import com.project.scrapping999.domain.ListingSource;
import com.project.scrapping999.domain.OfferType;
import com.project.scrapping999.domain.PropertyCategory;
import java.time.Duration;
import java.util.List;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties("scraping")
public record ScrapingProperties(Http http, GraphQl graphQl, Discovery discovery, Detail detail) {

    public record Http(
            String userAgent,
            Duration connectTimeout,
            Duration responseTimeout,
            int maximumRequestsPerMinute,
            Duration minimumRequestInterval,
            int maximumConcurrentRequests,
            int maximumRetryAttempts,
            List<Duration> retryDelays) {
    }

    public record Discovery(
            int passes,
            Duration delayBetweenPasses,
            int maximumPageLimit,
            int maximumRecords,
            int batchSize,
            List<CatalogSegment> catalogSegments) {
    }

    public record GraphQl(String endpointUrl, boolean enabled) {
    }

    public record Detail(boolean runOnStartup, int maximumRecords, String bnmRatesUrl) {
    }

    public record CatalogSegment(
            String id,
            ListingSource source,
            PropertyCategory propertyCategory,
            OfferType offerType,
            String startUrl,
            Integer graphQlSubCategoryId,
            String graphQlSort,
            boolean enabled,
            Integer maximumPageLimit) {
    }
}
