package com.project.scrapping999.discovery;

import com.project.scrapping999.detail.DescriptionSanitizer;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

/** Retains all per-listing Discovery sightings until a separately approved deletion policy exists. */
@Service
public class DiscoveryObservationService {
    private static final Logger log = LoggerFactory.getLogger(DiscoveryObservationService.class);

    private final JdbcTemplate jdbc;

    public DiscoveryObservationService(
            JdbcTemplate jdbc,
            @Value("${scraping.discovery.observation-retention-days:0}") int legacyRetentionDays) {
        this.jdbc = jdbc;
        if (legacyRetentionDays != 0) {
            log.warn("Ignoring legacy discovery observation retention-days={}; all observations are retained", legacyRetentionDays);
        }
    }

    /** Upsert one unique listing sighting in a catalog pass; repeated cards increment occurrence_count. */
    public void record(UUID runId, String sourceListingId, int pageNumber,
                       int positionInPage, String previewTitle) {
        jdbc.update("""
                INSERT INTO discovery_listing_observation (
                    scraping_run_id, source_listing_id, first_page_number, last_page_number,
                    first_position_in_page, last_position_in_page,
                    occurrence_count, preview_title, first_observed_at, last_observed_at)
                VALUES (?, ?, ?, ?, ?, ?, 1, ?, now(), now())
                ON CONFLICT (scraping_run_id, source_listing_id) DO UPDATE SET
                    last_page_number=EXCLUDED.last_page_number,
                    last_position_in_page=EXCLUDED.last_position_in_page,
                    occurrence_count=discovery_listing_observation.occurrence_count + 1,
                    preview_title=COALESCE(EXCLUDED.preview_title, discovery_listing_observation.preview_title),
                    last_observed_at=now()
                """, runId, sourceListingId, pageNumber, pageNumber, positionInPage, positionInPage,
                DescriptionSanitizer.removeContacts(previewTitle));
    }

    public ObservationPage page(UUID runId, int page, int size, String requestedSort) {
        Long runCount = jdbc.queryForObject(
                "SELECT count(*) FROM scraping_run WHERE id=? AND run_type='DISCOVERY'", Long.class, runId);
        if (runCount == null || runCount == 0) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Discovery segment run not found: " + runId);
        }
        if (page < 0) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "page must be non-negative");

        int pageSize = Math.max(1, Math.min(100, size));
        String sort = requestedSort == null || requestedSort.isBlank() ? "pageAsc" : requestedSort;
        String orderBy = orderBy(sort);
        Long totalValue = jdbc.queryForObject(
                "SELECT count(*) FROM discovery_listing_observation WHERE scraping_run_id=?",
                Long.class, runId);
        long total = totalValue == null ? 0L : totalValue;
        long offset = (long) page * pageSize;
        List<Map<String, Object>> items = jdbc.queryForList("""
                SELECT r.source, o.source_listing_id,
                       'https://999.md/ru/' || o.source_listing_id AS canonical_url,
                       r.catalog_segment, o.first_page_number, o.last_page_number,
                       o.first_position_in_page, o.last_position_in_page, o.occurrence_count,
                       o.preview_title, o.first_observed_at, o.last_observed_at
                 FROM discovery_listing_observation o
                  JOIN scraping_run r ON r.id=o.scraping_run_id
                 WHERE o.scraping_run_id=?
                """ + " ORDER BY " + orderBy + " LIMIT ? OFFSET ?", runId, pageSize, offset);
        return new ObservationPage(items, page, pageSize, total,
                total == 0 ? 0 : (int) ((total + pageSize - 1) / pageSize), sort);
    }

    private String orderBy(String sort) {
        return switch (sort) {
            case "pageAsc" -> "o.first_page_number ASC, o.first_position_in_page ASC, o.source_listing_id ASC";
            case "pageDesc" -> "o.first_page_number DESC, o.first_position_in_page DESC, o.source_listing_id DESC";
            case "sourceListingIdAsc" -> "o.source_listing_id ASC";
            case "sourceListingIdDesc" -> "o.source_listing_id DESC";
            case "titleAsc" -> "o.preview_title ASC NULLS LAST, o.source_listing_id ASC";
            case "titleDesc" -> "o.preview_title DESC NULLS LAST, o.source_listing_id DESC";
            case "occurrencesAsc" -> "o.occurrence_count ASC, o.source_listing_id ASC";
            case "occurrencesDesc" -> "o.occurrence_count DESC, o.source_listing_id ASC";
            case "observedAtAsc" -> "o.first_observed_at ASC, o.source_listing_id ASC";
            case "observedAtDesc" -> "o.first_observed_at DESC, o.source_listing_id DESC";
            default -> throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                    "sort must be pageAsc, pageDesc, sourceListingIdAsc, sourceListingIdDesc, titleAsc, titleDesc, occurrencesAsc, occurrencesDesc, observedAtAsc or observedAtDesc");
        };
    }

    /**
     * Compatibility entry point for existing callers. Retain-all policy forbids age-based deletion.
     * Deliberately unscheduled and performs no SQL, irrespective of legacy retention/cron settings.
     */
    @Deprecated
    public void purgeExpiredObservations() {
        // Any future deletion requires a separate owner decision and implementation review.
    }

    public record ObservationPage(List<Map<String, Object>> items, int page, int size,
                                  long totalElements, int totalPages, String sort) { }
}
