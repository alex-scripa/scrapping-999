package com.project.scrapping999.detail;

import java.sql.Timestamp;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** Applies the conservative availability policy for transient source-side 404s. */
@Service
public class ListingAvailabilityService {
    private static final Duration MINIMUM_CONFIRMATION_INTERVAL = Duration.ofHours(24);
    private final JdbcTemplate jdbc;

    public ListingAvailabilityService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public Result recordHttp404(String source, String sourceListingId, Instant observedAt) {
        List<AvailabilityState> rows = jdbc.query("""
                SELECT id, is_active, availability_status, http_404_confirmation_count, last_http_404_at
                  FROM property_listing
                 WHERE source=? AND source_listing_id=?
                 FOR UPDATE
                """, (rs, row) -> new AvailabilityState(rs.getLong("id"), rs.getBoolean("is_active"),
                rs.getString("availability_status"), rs.getInt("http_404_confirmation_count"),
                rs.getTimestamp("last_http_404_at") == null ? null : rs.getTimestamp("last_http_404_at").toInstant()),
                source, sourceListingId);
        if (rows.isEmpty()) return new Result(false, false, 0, "NO_PERSISTED_LISTING");

        AvailabilityState previous = rows.getFirst();
        boolean eligible = previous.active() && !"INACTIVE_CONFIRMED".equals(previous.status())
                && !"INACTIVE_LEGACY_UNCONFIRMED".equals(previous.status());
        boolean accepted = eligible && (previous.lastHttp404At() == null
                || !observedAt.isBefore(previous.lastHttp404At().plus(MINIMUM_CONFIRMATION_INTERVAL)));
        int count = accepted ? Math.min(3, previous.confirmationCount() + 1) : previous.confirmationCount();
        String status = eligible
                ? (accepted && count >= 3 ? "INACTIVE_CONFIRMED" : "SUSPECTED_UNAVAILABLE")
                : previous.status();
        boolean active = previous.active() && !(accepted && count >= 3);
        String reason = !eligible ? "ALREADY_INACTIVE_OR_CONFIRMED"
                : accepted ? null : "MINIMUM_24_HOUR_INTERVAL_NOT_MET";

        jdbc.update("""
                UPDATE property_listing
                   SET availability_status=?, http_404_confirmation_count=?,
                       last_http_404_at=CASE WHEN ? THEN ? ELSE last_http_404_at END,
                       is_active=?, inactive_at=CASE WHEN ? THEN COALESCE(inactive_at, ?) ELSE inactive_at END,
                       last_scraped_at=?,
                       missed_successful_runs=missed_successful_runs + CASE WHEN ? THEN 1 ELSE 0 END,
                       updated_at=?
                 WHERE id=?
                """, status, count, accepted, Timestamp.from(observedAt), active,
                accepted && count >= 3, Timestamp.from(observedAt), Timestamp.from(observedAt), accepted,
                Timestamp.from(observedAt), previous.id());

        jdbc.update("""
                INSERT INTO property_listing_lifecycle_event (
                    listing_id, event_type, occurred_at, previous_state, new_state, details
                ) VALUES (?, 'HTTP_404_OBSERVED', ?,
                    jsonb_build_object('isActive', ?, 'availabilityStatus', ?, 'confirmationCount', ?),
                    jsonb_build_object('isActive', ?, 'availabilityStatus', ?, 'confirmationCount', ?),
                    jsonb_build_object('acceptedConfirmation', ?, 'minimumIntervalHours', 24,
                                       'reason', ?::text, 'source', 'DETAIL_HTTP_404'))
                """, previous.id(), Timestamp.from(observedAt), previous.active(), previous.status(),
                previous.confirmationCount(), active, status, count, accepted, reason);

        if (accepted && count >= 3 && previous.active()) {
            jdbc.update("""
                    INSERT INTO property_listing_lifecycle_event (
                        listing_id, event_type, occurred_at, previous_state, new_state, details
                    ) VALUES (?, 'DEACTIVATED', ?,
                        jsonb_build_object('isActive', true, 'availabilityStatus', 'SUSPECTED_UNAVAILABLE'),
                        jsonb_build_object('isActive', false, 'availabilityStatus', 'INACTIVE_CONFIRMED'),
                        jsonb_build_object('origin', 'DETAIL_HTTP_404', 'confirmationCount', 3,
                                           'minimumIntervalHours', 24))
                    """, previous.id(), Timestamp.from(observedAt));
        }
        return new Result(true, accepted && count >= 3, count, reason);
    }

    private record AvailabilityState(long id, boolean active, String status, int confirmationCount,
                                     Instant lastHttp404At) { }

    public record Result(boolean listingFound, boolean deactivated, int confirmationCount, String reason) { }
}
