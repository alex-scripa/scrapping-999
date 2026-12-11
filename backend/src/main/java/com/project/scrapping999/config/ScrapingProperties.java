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

        public Duration effectiveMinimumRequestInterval() {
            if (maximumRequestsPerMinute < 1) {
                throw new IllegalArgumentException("maximumRequestsPerMinute must be at least 1");
            }
            long minuteNanos = Duration.ofMinutes(1).toNanos();
            long rateBoundNanos = (minuteNanos + maximumRequestsPerMinute - 1L) / maximumRequestsPerMinute;
            Duration rateBound = Duration.ofNanos(rateBoundNanos);
            return minimumRequestInterval.compareTo(rateBound) >= 0 ? minimumRequestInterval : rateBound;
        }
    }

    public record Discovery(
            int passes,
            Duration delayBetweenPasses,
            int maximumPageLimit,
            int maximumRecords,
            int batchSize,
            Duration fullSweepInterval,
            int incrementalOverlapPages,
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
