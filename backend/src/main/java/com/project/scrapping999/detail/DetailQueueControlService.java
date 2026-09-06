package com.project.scrapping999.detail;

import com.project.scrapping999.discovery.ListingDiscoveryQueueRepository;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** Operational controls for re-running records after a supported offer-type policy changes. */
@Service
public class DetailQueueControlService {
    private final ListingDiscoveryQueueRepository queue;

    public DetailQueueControlService(ListingDiscoveryQueueRepository queue) {
        this.queue = queue;
    }

    @Transactional
    public int requeueSkipped(int limit, String propertyCategory) {
        int boundedLimit = Math.max(1, Math.min(100_000, limit));
        String category = propertyCategory == null || propertyCategory.isBlank()
                ? null : propertyCategory.trim().toUpperCase();
        if (category != null && !category.equals("APARTMENT") && !category.equals("HOUSE")) {
            throw new IllegalArgumentException("propertyCategory must be APARTMENT or HOUSE");
        }
        return queue.requeueSkipped(boundedLimit, category);
    }
}
