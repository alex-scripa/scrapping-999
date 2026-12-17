package com.project.scrapping999.api;

import java.util.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
import tools.jackson.databind.ObjectMapper;

@Service
public class ListingReuseReviewService {
    private final JdbcTemplate jdbc;
    private final ObjectMapper json;
    public ListingReuseReviewService(JdbcTemplate jdbc, ObjectMapper json) { this.jdbc=jdbc; this.json=json; }

    public Map<String,Object> list(int page, int size, String sort, String direction) {
        if (page < 0 || size < 1 || size > 100) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Invalid page/size");
        String column = switch (sort) {
            case "observedAt" -> "v.observed_at";
            case "sourceListingId" -> "p.source_listing_id";
            case "title" -> "p.title";
            default -> throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Invalid sort");
        };
        String order = switch (direction) {
            case "asc" -> "ASC"; case "desc" -> "DESC";
            default -> throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Invalid direction");
        };
        var items = jdbc.queryForList("""
            SELECT v.id AS version_id, p.id AS listing_id, p.source_listing_id, p.title, v.observed_at,
                   b.payload::text AS previous, v.payload::text AS current
            FROM property_listing p JOIN property_listing_version v ON v.id=p.current_version_id
            LEFT JOIN property_listing_version b ON b.id=v.baseline_version_id
            WHERE p.reuse_review_pending=TRUE
            """ + " ORDER BY " + column + " " + order + " NULLS LAST, v.id DESC LIMIT ? OFFSET ?", size, (long)page*size);
        for (var item : items) {
            item.put("previous", item.get("previous") == null ? null : json.readTree((String)item.get("previous")));
            item.put("current", json.readTree((String)item.get("current")));
        }
        return Map.of("items", items, "page", page, "size", size, "totalElements",
                jdbc.queryForObject("SELECT count(*) FROM property_listing WHERE reuse_review_pending=TRUE", Long.class));
    }

    @Transactional
    public void decide(long listingId, long expectedVersionId, String decision) {
        if (decision == null || !Set.of("SAME", "DIFFERENT", "UNSURE").contains(decision))
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Invalid decision");
        var rows=jdbc.queryForList("SELECT current_version_id, reuse_review_pending FROM property_listing WHERE id=? FOR UPDATE",listingId);
        if(rows.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Listing not found");
        var row=rows.getFirst();
        if(!Boolean.TRUE.equals(row.get("reuse_review_pending")) || !Objects.equals(row.get("current_version_id"), expectedVersionId))
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Observation changed or already reviewed; reload comparison");
        if(!"UNSURE".equals(decision)) {
            String lineage = "DIFFERENT".equals(decision) ? UUID.randomUUID().toString()
                : jdbc.queryForObject("SELECT b.lineage_key FROM property_listing_version v JOIN property_listing_version b ON b.id=v.baseline_version_id WHERE v.id=?", String.class, expectedVersionId);
            jdbc.update("UPDATE property_listing_version SET lineage_key=?, review_status=?, reviewed_at=CURRENT_TIMESTAMP WHERE id=?",lineage,decision,expectedVersionId);
            jdbc.update("UPDATE property_listing SET reuse_review_pending=FALSE WHERE id=?", listingId);
            jdbc.update("DELETE FROM property_object_listing_link WHERE listing_id=?",listingId);
        }
        jdbc.update("INSERT INTO property_listing_review_event(version_id,decision) VALUES (?,?)",expectedVersionId,decision);
    }

    public Map<String,Object> historyPage(long listingId, boolean legacy, int page, int size, String sort, String direction) {
        if(page<0 || size<1 || size>100) throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"Invalid page/size");
        String column=switch(sort) {
            case "observedAt" -> "observed_at";
            case "sourcePrice" -> legacy ? "amount" : "(payload->>'source_price_amount')::numeric";
            default -> throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"Invalid history sort");
        };
        String order=switch(direction) {
            case "asc" -> "ASC"; case "desc" -> "DESC";
            default -> throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"Invalid direction");
        };
        String from=legacy ? " FROM property_price_history WHERE listing_id=? AND listing_version_id IS NULL"
            : " FROM property_listing_version WHERE listing_id=?";
        String select=legacy ? "SELECT *" : "SELECT id,observed_at,origin,lineage_key,review_status,payload::text AS payload";
        var rows=jdbc.queryForList(select+from+" ORDER BY "+column+" "+order+" NULLS LAST,id DESC LIMIT ? OFFSET ?",listingId,size,(long)page*size);
        if(!legacy) for(var row:rows) row.put("payload",json.readTree((String)row.get("payload")));
        return Map.of("items",rows,"page",page,"size",size,"sort",sort,"direction",direction,
            "totalElements",jdbc.queryForObject("SELECT count(*)"+from,Long.class,listingId));
    }

}
