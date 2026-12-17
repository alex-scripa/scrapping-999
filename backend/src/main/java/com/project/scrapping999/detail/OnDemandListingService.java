package com.project.scrapping999.detail;

import com.project.scrapping999.discovery.ListingDiscoveryQueueRepository;
import com.project.scrapping999.domain.DiscoveryQueueStatus;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

/**
 * Loads a single 999.md listing on request (the price check of a listing collection has not reached). The listing is
 * put into the discovery queue, as discovery would, and processed at once by the normal detail pipeline, so it ends
 * up stored exactly like a collected one. Can be switched off with {@code scraping.on-demand.enabled=false}.
 */
@Service
public class OnDemandListingService {
    private final JdbcTemplate jdbc;
    private final ListingDiscoveryQueueRepository queue;
    private final DetailProcessingService detail;
    private final boolean enabled;

    public OnDemandListingService(JdbcTemplate jdbc, ListingDiscoveryQueueRepository queue, DetailProcessingService detail,
                                  @Value("${scraping.on-demand.enabled:true}") boolean enabled) {
        this.jdbc = jdbc;
        this.queue = queue;
        this.detail = detail;
        this.enabled = enabled;
    }

    public boolean enabled() {
        return enabled;
    }

    public DiscoveryQueueStatus fetch(String sourceListingId) {
        if (!enabled) return DiscoveryQueueStatus.SKIPPED_UNSUPPORTED_OFFER_TYPE;
        // A row in another state (completed, not found, failed earlier) is made pending again, unless a job holds it.
        Long id = jdbc.query("""
                INSERT INTO listing_discovery_queue (source, source_listing_id, canonical_url, catalog_segment,
                                                     first_discovered_at, last_discovered_at, status, attempt_count)
                VALUES ('SOURCE_999_MD', ?, 'https://999.md/ru/' || ?, 'ON_DEMAND', now(), now(), 'PENDING', 0)
                ON CONFLICT (source, source_listing_id) DO UPDATE
                   SET status = 'PENDING', attempt_count = 0, last_error = NULL, next_retry_at = NULL,
                       last_discovered_at = now()
                 WHERE listing_discovery_queue.status <> 'PROCESSING'
                RETURNING id
                """, rs -> rs.next() ? rs.getLong(1) : null, sourceListingId, sourceListingId);
        if (id == null) return DiscoveryQueueStatus.PROCESSING;
        return detail.processOne(queue.findById(id).orElseThrow());
    }
}
