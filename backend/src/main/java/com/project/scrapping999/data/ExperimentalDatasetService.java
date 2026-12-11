package com.project.scrapping999.data;

import java.sql.Timestamp;
import java.time.Instant;
import java.util.*;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;
import tools.jackson.databind.ObjectMapper;

@Service
public class ExperimentalDatasetService {
    public static final int MAX_CANDIDATES = 10000;
    private final JdbcTemplate jdbc;
    private final ObjectMapper json;
    public ExperimentalDatasetService(JdbcTemplate jdbc, ObjectMapper json) {
        this.jdbc=jdbc;
        this.json=json.rebuild().enable(tools.jackson.databind.cfg.JsonNodeFeature.USE_BIG_DECIMAL_FOR_FLOATS).build();
    }

    public record Criteria(Instant observedFrom, Instant asOf, String samplingMode) { }
    public static void validate(Criteria c) {
        if (c == null || c.observedFrom()==null || c.asOf()==null || c.observedFrom().isAfter(c.asOf())
                || !"ALL_OBSERVATIONS".equals(c.samplingMode()) || c.asOf().isAfter(Instant.now()))
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Explicit observedFrom <= asOf <= now and ALL_OBSERVATIONS required");
    }

    @Transactional(isolation=Isolation.REPEATABLE_READ,timeout=30)
    public Map<String,Object> freeze(Criteria c) {
        validate(c);
        jdbc.execute("SET LOCAL statement_timeout='10s'");
        var metadata = new TreeMap<String,Object>();
        metadata.put("algorithmVersion", ExperimentalDatasetCodec.VERSION);
        metadata.put("schemaVersion", "V21");
        metadata.put("encoding", "sorted-object-keys/plain-normalized-decimals/UTF-8/v1");
        metadata.put("status", "EXPERIMENTAL");
        metadata.put("criteria", Map.of("observedFrom", c.observedFrom().toString(), "asOf", c.asOf().toString(),
                "boundaries", "inclusive", "temporalField", "OBSERVED_AT", "samplingMode", c.samplingMode()));
        metadata.put("queryId", ExperimentalDatasetCodec.hash(encode(metadata.get("criteria"))));
        metadata.put("admissionVersion", "positive-price-area/replayable-FX/dated-identity-v1");
        metadata.put("resourceLimit", Map.of("maxCandidateObservations",MAX_CANDIDATES,"statementTimeoutSeconds",10,"transactionTimeoutSeconds",30,"onExcess","REJECT_ENTIRE_FREEZE"));
        metadata.put("limitations", List.of("Experimental observation bounds are not final OP-03 age origin or owner ML thresholds",
                "ALL_OBSERVATIONS applies no last/best selection or ML weights",
                "Source lineage only; cross-source physical duplicate split/calibration gates OPEN",
                "No mutable current features, geo enrichment or availability join; historical observations can outlive public analog eligibility",
                "Separate segment and priceBasis targets; no pooled sale/rental target"));
        var rows = new ArrayList<Map<String,Object>>();
        var candidates=jdbc.queryForList("""
            SELECT v.id, v.listing_id, v.observed_at, v.payload::text AS payload, v.lineage_key,
                   v.origin, v.review_status, v.baseline_version_id, e.decision, e.occurred_at
              FROM property_listing_version v
              LEFT JOIN LATERAL (SELECT decision, occurred_at FROM property_listing_review_event
                 WHERE version_id=v.id AND occurred_at<=? ORDER BY occurred_at DESC,id DESC LIMIT 1) e ON TRUE
             WHERE v.observed_at>=? AND v.observed_at<=? ORDER BY v.id LIMIT ?
            """, Timestamp.from(c.asOf()),Timestamp.from(c.observedFrom()),Timestamp.from(c.asOf()),MAX_CANDIDATES+1);
        if(candidates.size()>MAX_CANDIDATES) throw new ResponseStatusException(HttpStatus.PAYLOAD_TOO_LARGE,
                "Experimental freeze candidate limit exceeded; choose explicit narrower observation bounds");
        var segments=new TreeMap<String,Long>();
        for(var candidate:candidates) {
            String status=(String)candidate.get("review_status");
            var decisionAt=(Timestamp)candidate.get("occurred_at");
            if(!"DETAIL".equals(candidate.get("origin")) || !ExperimentalDatasetCodec.resolved(status,
                    (Long)candidate.get("baseline_version_id"),(String)candidate.get("decision"),
                    decisionAt==null?null:decisionAt.toInstant(),c.asOf())) continue;
            var observed=((Timestamp)candidate.get("observed_at")).toInstant();
            var payload=json.readTree((String)candidate.get("payload"));
            String lineage=(String)candidate.get("lineage_key");
            if(lineage==null || lineage.isBlank() || !ExperimentalDatasetCodec.technicalAdmission(payload,observed)) continue;
            String offer=payload.get("offer_type").asText(), type=payload.get("property_type").asText();
            var row=new TreeMap<String,Object>();
            row.put("exampleId","listing-version:"+candidate.get("id"));
            row.put("versionId",candidate.get("id")); row.put("listingId",candidate.get("listing_id"));
            row.put("sourceListingId",payload.get("source_listing_id").asText());
            row.put("groupId",payload.get("source").asText()+":"+lineage);
            row.put("observedAt",observed.toString()); row.put("propertyType",type); row.put("offerType",offer);
            row.put("priceBasis",switch(offer) {case "SALE" -> "TOTAL_SALE"; case "RENT_MONTHLY" -> "RENT_PER_MONTH"; default -> "RENT_PER_DAY";});
            row.put("askingPriceMdl",payload.get("current_price_mdl").decimalValue());
            row.put("observation",payload); row.put("identityDecision",status);
            row.put("identityDecisionAt",decisionAt==null?null:decisionAt.toInstant().toString());
            rows.add(row); segments.merge(type+":"+offer,1L,Long::sum);
        }
        metadata.put("candidateCount",candidates.size()); metadata.put("rowCount",rows.size()); metadata.put("segmentCounts",segments);
        String encodedMetadata=encode(metadata), export=encode(Map.of("metadata",metadata,"rows",rows));
        String hash=ExperimentalDatasetCodec.hash(export);
        long id=jdbc.queryForObject("""
            INSERT INTO experimental_dataset(observed_from,as_of,metadata,row_count,content_sha256,canonical_export)
            VALUES (?,?,?,?,?,?) RETURNING id
            """,Long.class,Timestamp.from(c.observedFrom()),Timestamp.from(c.asOf()),encodedMetadata,rows.size(),hash,export);
        for(var row:rows) jdbc.update("""
            INSERT INTO experimental_dataset_row(dataset_id,version_id,observed_at,source_listing_id,property_type,offer_type,asking_price_mdl,canonical_row)
            VALUES (?,?,?,?,?,?,?,?)
            """,id,row.get("versionId"),Timestamp.from(Instant.parse((String)row.get("observedAt"))),row.get("sourceListingId"),
                row.get("propertyType"),row.get("offerType"),row.get("askingPriceMdl"),encode(row));
        return Map.of("id",id,"contentSha256",hash,"metadata",json.readTree(encodedMetadata));
    }

    public String export(long id) {
        var rows=jdbc.queryForList("SELECT canonical_export FROM experimental_dataset WHERE id=?",id);
        if(rows.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND,"Dataset not found");
        return (String)rows.getFirst().get("canonical_export");
    }

    public Map<String,Object> examples(long id,int page,int size,String sort,String direction) {
        if(page<0 || size<1 || size>200) throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"Invalid page/size");
        String column=switch(sort) {
            case "observedAt" -> "observed_at"; case "versionId" -> "version_id";
            case "sourceListingId" -> "source_listing_id"; case "propertyType" -> "property_type";
            case "offerType" -> "offer_type"; case "askingPriceMdl" -> "asking_price_mdl";
            default -> throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"Invalid sort");
        };
        String order=switch(direction) { case "asc" -> "ASC"; case "desc" -> "DESC";
            default -> throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"Invalid direction"); };
        var datasets=jdbc.queryForList("SELECT row_count,content_sha256,metadata FROM experimental_dataset WHERE id=?",id);
        if(datasets.isEmpty()) throw new ResponseStatusException(HttpStatus.NOT_FOUND,"Dataset not found");
        var dataset=datasets.getFirst();
        var items=jdbc.queryForList("SELECT canonical_row FROM experimental_dataset_row WHERE dataset_id=? ORDER BY "+column+" "+order
                +" NULLS LAST, version_id ASC LIMIT ? OFFSET ?",id,size,(long)page*size).stream()
                .map(r->json.readTree((String)r.get("canonical_row"))).toList();
        return Map.of("id",id,"items",items,"page",page,"size",size,"totalElements",dataset.get("row_count"),
                "contentSha256",dataset.get("content_sha256"),"metadata",json.readTree((String)dataset.get("metadata")),"sort",sort,"direction",direction);
    }
    private String encode(Object value) { return ExperimentalDatasetCodec.canonical(json.valueToTree(value),json); }
}
