package com.project.scrapping999.data;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** Дозаполняет исторический слой для строк, созданных до внедрения снимков. */
@Service
public class DataHistoryBackfillService {
    private final JdbcTemplate jdbc;

    public DataHistoryBackfillService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public HistoryBackfillResult ensureCoverage() {
        int snapshots = jdbc.update("""
                INSERT INTO property_listing_snapshot (
                    listing_id, content_fingerprint, captured_at, last_observed_at, change_types,
                    title, description_sanitized, offer_type, source_price_amount, source_currency,
                    current_price_mdl, is_active, typed_features, raw_attributes, raw_amenities,
                    raw_location, raw_listing_snapshot, parser_version, normalization_version
                )
                SELECT pl.id,
                       COALESCE(pl.content_fingerprint, md5(pl.id::text || COALESCE(pl.updated_at::text, ''))),
                       COALESCE(pl.last_scraped_at, pl.last_seen_at, pl.first_seen_at, CURRENT_TIMESTAMP),
                       COALESCE(pl.last_seen_at, pl.last_scraped_at, pl.first_seen_at, CURRENT_TIMESTAMP),
                       '["BACKFILLED"]'::jsonb,
                       pl.title, pl.description_sanitized, pl.offer_type, pl.source_price_amount,
                       pl.source_currency, pl.current_price_mdl, pl.is_active,
                       jsonb_build_object(
                           'propertyType', pl.property_type, 'propertySubtype', pl.property_subtype,
                           'rooms', pl.rooms, 'bathrooms', pl.bathrooms, 'totalAreaM2', pl.total_area_m2,
                           'livingAreaM2', pl.living_area_m2, 'kitchenAreaM2', pl.kitchen_area_m2,
                           'landAreaM2', pl.land_area_m2, 'floor', pl.floor, 'floorsTotal', pl.floors_total,
                           'renovationLevel', pl.renovation_level, 'condition', pl.condition_normalized,
                           'sellerCategory', pl.seller_category
                       ),
                       pl.raw_attributes, pl.raw_amenities, pl.raw_location, pl.raw_listing_snapshot,
                       pl.parser_version, pl.normalization_version
                  FROM property_listing pl
                 WHERE NOT EXISTS (SELECT 1 FROM property_listing_snapshot s WHERE s.listing_id=pl.id)
                ON CONFLICT (listing_id, content_fingerprint) DO NOTHING
                """);
        int events = jdbc.update("""
                INSERT INTO property_listing_lifecycle_event (
                    listing_id, event_type, occurred_at, new_state, details
                )
                SELECT pl.id, 'FIRST_SEEN', COALESCE(pl.first_seen_at, pl.created_at, CURRENT_TIMESTAMP),
                       jsonb_build_object('active', TRUE, 'priceMdl', pl.current_price_mdl),
                       '{"origin":"maintenance_backfill"}'::jsonb
                  FROM property_listing pl
                 WHERE NOT EXISTS (
                     SELECT 1 FROM property_listing_lifecycle_event event
                      WHERE event.listing_id=pl.id AND event.event_type='FIRST_SEEN'
                 )
                """);
        return new HistoryBackfillResult(snapshots, events);
    }

    public record HistoryBackfillResult(long snapshotsInserted, long lifecycleEventsInserted) { }
}
