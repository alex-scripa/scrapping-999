package com.project.scrapping999.discovery;

import com.project.scrapping999.domain.ListingDiscoveryQueue;
import com.project.scrapping999.domain.ListingSource;
import com.project.scrapping999.domain.DiscoveryQueueStatus;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Optional;
import java.util.List;
import java.util.Collection;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import org.springframework.transaction.annotation.Transactional;

public interface ListingDiscoveryQueueRepository extends JpaRepository<ListingDiscoveryQueue, Long> {

    Optional<ListingDiscoveryQueue> findBySourceAndSourceListingId(ListingSource source, String sourceListingId);

    boolean existsBySourceAndSourceListingId(ListingSource source, String sourceListingId);

    List<ListingDiscoveryQueue> findTop400ByStatusOrderById(DiscoveryQueueStatus status);

    /** Returns the next candidates, including retryable records. */
    List<ListingDiscoveryQueue> findByStatusInOrderById(Collection<DiscoveryQueueStatus> statuses, Pageable pageable);

    /**
     * Selects each pending record and each retry record that has not yet been
     * attempted in the current queue cycle. A failed attempt increments
     * attempt_count, preventing an "all" run from retrying the same record in
     * every subsequent 400-record batch.
     */
    @Query(value = """
            SELECT *
              FROM listing_discovery_queue
             WHERE status = 'PENDING'
                OR (status = 'RETRY' AND attempt_count = 0)
             ORDER BY id
            """, nativeQuery = true)
    List<ListingDiscoveryQueue> findDetailCandidates(Pageable pageable);

    @Modifying
    @Transactional
    @Query(value = """
            WITH candidates AS (
                SELECT id
                FROM listing_discovery_queue
                WHERE status = 'SKIPPED_UNSUPPORTED_OFFER_TYPE'
                  AND (:propertyCategory IS NULL OR property_category = :propertyCategory)
                ORDER BY id
                LIMIT :limit
            )
            UPDATE listing_discovery_queue q
            SET status = 'PENDING', attempt_count = 0, next_retry_at = NULL,
                locked_at = NULL, worker_id = NULL,
                last_error = 'Requeued for supported offer-type parsing'
            FROM candidates c
            WHERE q.id = c.id
            """, nativeQuery = true)
    int requeueSkipped(@Param("limit") int limit, @Param("propertyCategory") String propertyCategory);

    @Modifying
    @Transactional
    @Query(value = "UPDATE listing_discovery_queue SET status = :status, last_error = :error WHERE id = :id", nativeQuery = true)
    int updateStatus(@Param("id") long id, @Param("status") String status, @Param("error") String error);

    @Modifying
    @Query(value = """
            INSERT INTO listing_discovery_queue (
                source, source_listing_id, canonical_url, preview_title, preview_price, preview_currency,
                property_category, preview_offer_type, catalog_segment, first_discovered_at, last_discovered_at, status
            ) VALUES (
                :source, :sourceListingId, :canonicalUrl, :previewTitle, :previewPrice, :previewCurrency,
                :propertyCategory, :offerType, :catalogSegment, :discoveredAt, :discoveredAt, 'PENDING'
            )
            ON CONFLICT ON CONSTRAINT uk_listing_discovery_queue_source_listing DO UPDATE SET
                canonical_url = EXCLUDED.canonical_url,
                preview_title = EXCLUDED.preview_title,
                preview_price = EXCLUDED.preview_price,
                preview_currency = EXCLUDED.preview_currency,
                property_category = EXCLUDED.property_category,
                preview_offer_type = EXCLUDED.preview_offer_type,
                catalog_segment = EXCLUDED.catalog_segment,
                last_discovered_at = EXCLUDED.last_discovered_at,
                status = CASE
                    WHEN listing_discovery_queue.status IN ('PENDING', 'RETRY') THEN 'PENDING'
                    ELSE listing_discovery_queue.status
                END,
                attempt_count = CASE
                    WHEN listing_discovery_queue.status = 'RETRY' THEN 0
                    ELSE listing_discovery_queue.attempt_count
                END,
                next_retry_at = CASE
                    WHEN listing_discovery_queue.status = 'RETRY' THEN NULL
                    ELSE listing_discovery_queue.next_retry_at
                END,
                last_error = CASE
                    WHEN listing_discovery_queue.status = 'RETRY' THEN NULL
                    ELSE listing_discovery_queue.last_error
                END
            """, nativeQuery = true)
    int upsert(
            @Param("source") String source,
            @Param("sourceListingId") String sourceListingId,
            @Param("canonicalUrl") String canonicalUrl,
            @Param("previewTitle") String previewTitle,
            @Param("previewPrice") BigDecimal previewPrice,
            @Param("previewCurrency") String previewCurrency,
            @Param("propertyCategory") String propertyCategory,
            @Param("offerType") String offerType,
            @Param("catalogSegment") String catalogSegment,
            @Param("discoveredAt") Instant discoveredAt);
}
