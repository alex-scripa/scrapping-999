package com.project.scrapping999.detail;

import java.math.BigDecimal;
import java.sql.Timestamp;
import java.text.Normalizer;
import java.util.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

/** Called inside the persistence transaction. Versions preserve observations, never infer legacy identity. */
@Service
public class ListingVersionService {
    private final JdbcTemplate jdbc;
    public ListingVersionService(JdbcTemplate jdbc) { this.jdbc = jdbc; }

    public Prior prepare(String source, String sourceId, NormalizedProperty next, Timestamp now) {
        // Also serializes the first insert when no listing row exists yet.
        jdbc.queryForList("SELECT pg_advisory_xact_lock(hashtextextended(?, 0))", source + ":" + sourceId);
        var rows = jdbc.queryForList("SELECT * FROM property_listing WHERE source=? AND source_listing_id=? FOR UPDATE", source, sourceId);
        if (rows.isEmpty()) return null;
        var row = rows.getFirst();
        long id = ((Number) row.get("id")).longValue();
        Long version = (Long) row.get("current_version_id");
        if (version == null) {
            version = capture(id, Objects.toString(row.get("content_fingerprint"), "LEGACY"), "LEGACY_CURRENT",
                    UUID.randomUUID().toString(), "CLEAR", null,
                    row.get("last_scraped_at") instanceof Timestamp t ? t : now, null);
            jdbc.update("UPDATE property_listing SET current_version_id=? WHERE id=?", version, id);
        }
        var v = jdbc.queryForMap("SELECT * FROM property_listing_version WHERE id=?", version);
        var loc = next.location();
        Map<String,Object> incoming = new HashMap<>();
        incoming.put("property_type", next.propertyType().name());
        incoming.put("total_area_m2", next.fields().get("total_area_m2"));
        incoming.put("land_area_m2", next.fields().get("land_area_m2"));
        incoming.put("region", loc.region()); incoming.put("city", loc.city());
        incoming.put("locality", loc.locality()); incoming.put("district", loc.district());
        incoming.put("street", loc.street()); incoming.put("street_number", loc.streetNumber());
        incoming.put("address_raw", loc.addressRaw());
        boolean pending = Boolean.TRUE.equals(row.get("reuse_review_pending"));
        boolean changed = identityChanged(row, incoming);
        Long baseline = pending ? (Long)v.get("baseline_version_id") : version;
        return new Prior(version, (String)v.get("lineage_key"), baseline, pending || changed,
                (String)v.get("fingerprint"), (BigDecimal)row.get("current_price_mdl"));
    }

    public long captureCurrent(long id, String fingerprint, BigDecimal mdl, Timestamp now, Prior prior, String conversionJson) {
        if (prior != null && Objects.equals(prior.fingerprint(), fingerprint)
                && prior.mdl() != null && prior.mdl().compareTo(mdl) == 0) return prior.version();
        String lineage = prior == null ? UUID.randomUUID().toString() : prior.lineage();
        if (prior != null && prior.pending()) {
            jdbc.update("UPDATE property_listing_version SET review_status='SUPERSEDED' WHERE id=? AND review_status='PENDING'", prior.version());
        }
        long version = capture(id, fingerprint, "DETAIL", lineage,
                prior != null && prior.pending() ? "PENDING" : "CLEAR",
                prior != null && prior.pending() ? prior.baseline() : null, now, conversionJson);
        jdbc.update("UPDATE property_listing SET current_version_id=?, reuse_review_pending=? WHERE id=?",
                version, prior != null && prior.pending(), id);
        // Current enrichment/object matching belongs to the former feature set and must be recomputed.
        jdbc.update("DELETE FROM property_object_listing_link WHERE listing_id=?", id);
        jdbc.update("DELETE FROM property_listing_feature WHERE listing_id=?", id);
        jdbc.update("DELETE FROM property_model_geo_feature WHERE listing_id=?", id);
        return version;
    }

    private long capture(long id, String fingerprint, String origin, String lineage, String status, Long baseline, Timestamp time, String conversionJson) {
        return jdbc.queryForObject("""
            INSERT INTO property_listing_version(listing_id, observed_at, fingerprint, payload, origin, lineage_key, review_status, baseline_version_id)
            SELECT p.id, ?, ?, (to_jsonb(p) - 'current_version_id' - 'reuse_review_pending') || jsonb_build_object(
                'conversion', ?::jsonb,
                'sale', (SELECT to_jsonb(s) FROM property_sale_listing s WHERE s.listing_id=p.id),
                'rental', (SELECT to_jsonb(r) FROM property_rental_listing r WHERE r.listing_id=p.id)), ?, ?, ?, ?
            FROM property_listing p WHERE p.id=? RETURNING id
            """, Long.class, time, fingerprint, conversionJson, origin, lineage, status, baseline, id);
    }

    public static boolean identityChanged(Map<String,Object> before, Map<String,Object> after) {
        for (String field : List.of("property_type", "total_area_m2", "land_area_m2", "region", "city", "locality", "district", "street", "street_number", "address_raw")) {
            if (!canonical(before.get(field)).equals(canonical(after.get(field)))) return true;
        }
        return false;
    }
    static String canonical(Object value) {
        if (value == null) return "";
        if (value instanceof Number) return new BigDecimal(value.toString()).stripTrailingZeros().toPlainString();
        return Normalizer.normalize(value.toString(), Normalizer.Form.NFKC).toLowerCase(Locale.ROOT)
                .replace('ё', 'е').replaceAll("[^\\p{L}\\p{N}]+", " ").trim();
    }
    public record Prior(long version, String lineage, Long baseline, boolean pending, String fingerprint, BigDecimal mdl) { }
}
