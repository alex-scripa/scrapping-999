package com.project.scrapping999.smoke;

import static org.assertj.core.api.Assertions.*;
import com.project.scrapping999.data.*;
import java.net.URI;
import java.net.http.*;
import java.time.*;
import java.sql.Timestamp;
import java.util.*;
import org.springframework.jdbc.core.JdbcTemplate;
import tools.jackson.databind.ObjectMapper;

/** Prepared synthetic records only inside the existing owned/guarded ingest schema. No new lifecycle. */
final class FixtureExperimentalDatasetScenario {
    static final Instant FROM=Instant.parse("2020-01-01T00:00:00Z"), ASOF=Instant.parse("2020-01-10T00:00:00Z");
    static final String TOKEN="0123456789abcdef".repeat(4);
    static void verify(FixtureSmokeSupport fixture) throws Exception {
        var jdbc=fixture.context.getBean(JdbcTemplate.class);
        var service=fixture.context.getBean(ExperimentalDatasetService.class);
        var json=fixture.context.getBean(ObjectMapper.class);
        var legacy=jdbc.queryForList("SELECT row_to_json(d)::text FROM dataset_profile_listing d ORDER BY id",String.class);
        long legacyId=jdbc.queryForObject("SELECT min(id) FROM dataset_profile",Long.class);
        var legacyApi=fixture.get("/api/v1/data-intelligence/dataset-profiles/"+legacyId+"/examples");
        var ids=new ArrayList<Long>();
        for(String type:List.of("APARTMENT","HOUSE")) for(String offer:List.of("SALE","RENT_MONTHLY","RENT_DAILY")) {
            String sourceId="ds-"+type+"-"+offer;
            long listing=jdbc.queryForObject("""
                INSERT INTO property_listing(source,source_listing_id,canonical_url,property_type,offer_type,title)
                VALUES ('SOURCE_999_MD',?,?,?,?,'Dataset fixture') RETURNING id
                """,Long.class,sourceId,"https://fixture.invalid/"+sourceId,type,offer);
            long version=version(jdbc,listing,payload(json,sourceId,type,offer),ids.isEmpty()?FROM:ASOF,"DETAIL","CLEAR",null,"group-"+listing);
            jdbc.update("UPDATE property_listing SET current_version_id=? WHERE id=?",version,listing);
            ids.add(version);
        }
        long baseline=ids.getFirst();
        long listing=jdbc.queryForObject("SELECT listing_id FROM property_listing_version WHERE id=?",Long.class,baseline);
        String p=jdbc.queryForObject("SELECT payload::text FROM property_listing_version WHERE id=?",String.class,baseline);
        String group="group-"+listing;
        long same=version(jdbc,listing,p,ASOF,"DETAIL","SAME",baseline,group);
        event(jdbc,same,"SAME",ASOF);
        long different=version(jdbc,listing,p,ASOF,"DETAIL","DIFFERENT",baseline,"new-object-group");
        event(jdbc,different,"DIFFERENT",ASOF.minusSeconds(1));
        long late=version(jdbc,listing,p,ASOF,"DETAIL","SAME",baseline,group);
        event(jdbc,late,"SAME",ASOF.plusSeconds(1));
        long pending=version(jdbc,listing,p,ASOF,"DETAIL","PENDING",baseline,group);
        event(jdbc,pending,"UNSURE",ASOF.minusSeconds(1));
        version(jdbc,listing,p,ASOF,"DETAIL","SUPERSEDED",baseline,group);
        version(jdbc,listing,p,ASOF,"LEGACY_CURRENT","CLEAR",null,group);
        version(jdbc,listing,p.replace("\"conversion\":", "\"unknownConversion\":"),ASOF,"DETAIL","CLEAR",null,group);
        version(jdbc,listing,p,FROM.minusNanos(1000),"DETAIL","CLEAR",null,group);
        version(jdbc,listing,p,ASOF.plusNanos(1000),"DETAIL","CLEAR",null,group);
        // Current manual block does not erase already clear/resolved historical observations.
        jdbc.update("UPDATE property_listing SET reuse_review_pending=TRUE,current_version_id=? WHERE id=?",pending,listing);
        long removedListing=jdbc.queryForObject("SELECT listing_id FROM property_listing_version WHERE id=?",Long.class,ids.get(1));
        jdbc.update("UPDATE property_listing SET is_active=FALSE,availability_status='INACTIVE_CONFIRMED' WHERE id=?",removedListing);
        var visibleIds=new ArrayList<String>();
        for(var row:fixture.get("/api/v1/listings?isActive=true&q=ds-&page=0&size=100").get("items")) visibleIds.add(row.get("sourceListingId").asText());
        assertThat(visibleIds)
                .containsExactlyInAnyOrder("ds-APARTMENT-RENT_DAILY","ds-HOUSE-SALE","ds-HOUSE-RENT_MONTHLY","ds-HOUSE-RENT_DAILY")
                .doesNotContain("ds-APARTMENT-RENT_MONTHLY","ds-APARTMENT-SALE");
        var criteria=new ExperimentalDatasetService.Criteria(FROM,ASOF,"ALL_OBSERVATIONS");
        var frozen=service.freeze(criteria); long id=((Number)frozen.get("id")).longValue();
        String exported=service.export(id);
        var tree=json.readTree(exported);
        assertThat(tree.get("rows").size()).isEqualTo(8);
        assertThat(tree.get("metadata").get("segmentCounts").size()).isEqualTo(6);
        assertThat(tree.get("metadata").get("criteria").get("samplingMode").asText()).isEqualTo("ALL_OBSERVATIONS");
        assertThat(tree.get("metadata").get("queryId").asText()).hasSize(64);
        assertThat(ExperimentalDatasetCodec.hash(exported)).isEqualTo(frozen.get("contentSha256"));
        var byVersion=new HashMap<Long,tools.jackson.databind.JsonNode>();
        for(var row:tree.get("rows")) byVersion.put(row.get("versionId").asLong(),row);
        assertThat(byVersion.keySet()).containsAll(ids).contains(same,different).doesNotContain(late,pending);
        assertThat(byVersion.get(same).get("groupId")).isEqualTo(byVersion.get(baseline).get("groupId"));
        assertThat(byVersion.get(different).get("groupId")).isNotEqualTo(byVersion.get(baseline).get("groupId"));
        assertThat(byVersion.get(baseline).get("observedAt").asText()).isEqualTo(FROM.toString());
        assertThat(byVersion.get(ids.get(1)).get("observedAt").asText()).isEqualTo(ASOF.toString());
        assertThat(byVersion.get(ids.get(1)).get("priceBasis").asText()).isEqualTo("RENT_PER_MONTH");
        assertThat(byVersion.get(ids.get(2)).get("priceBasis").asText()).isEqualTo("RENT_PER_DAY");
        assertThat(byVersion.get(baseline).get("observation").get("conversion").get("eurRate").decimalValue()).isEqualByComparingTo("20");
        // Changes to mutable current values and a later admin resolution cannot rewrite an old freeze or backdate admission.
        jdbc.update("UPDATE property_listing SET total_area_m2=999,current_price_mdl=999,is_active=FALSE,availability_status='INACTIVE_CONFIRMED' WHERE id=?",listing);
        jdbc.update("UPDATE property_listing_version SET review_status='DIFFERENT',lineage_key='later-group',reviewed_at=? WHERE id=?",Timestamp.from(ASOF.plusSeconds(2)),pending);
        event(jdbc,pending,"DIFFERENT",ASOF.plusSeconds(2));
        assertThat(service.export(id)).isEqualTo(exported);
        var repeat=service.freeze(criteria);
        assertThat(service.export(((Number)repeat.get("id")).longValue())).isEqualTo(exported);
        assertThat(repeat.get("contentSha256")).isEqualTo(frozen.get("contentSha256"));
        assertThat(jdbc.queryForList("SELECT row_to_json(d)::text FROM dataset_profile_listing d ORDER BY id",String.class)).isEqualTo(legacy);
        assertThat(fixture.get("/api/v1/data-intelligence/dataset-profiles/"+legacyId+"/examples")).isEqualTo(legacyApi);
        assertThatThrownBy(()->jdbc.update("UPDATE experimental_dataset SET row_count=0 WHERE id=?",id)).isInstanceOf(org.springframework.dao.DataAccessException.class);
        assertThatThrownBy(()->jdbc.update("DELETE FROM experimental_dataset_row WHERE dataset_id=?",id)).isInstanceOf(org.springframework.dao.DataAccessException.class);
        assertThatThrownBy(()->jdbc.update("""
            INSERT INTO experimental_dataset_row(dataset_id,version_id,observed_at,source_listing_id,property_type,offer_type,asking_price_mdl,canonical_row)
            VALUES (?,?,?,'unexpected','HOUSE','SALE',100,'{}')
            """,id,late,Timestamp.from(ASOF))).isInstanceOf(org.springframework.dao.DataAccessException.class);
        assertThatThrownBy(()->jdbc.update("UPDATE property_listing_review_event SET decision='SAME' WHERE version_id=?",pending)).isInstanceOf(org.springframework.dao.DataAccessException.class);
        var page=service.examples(id,0,1,"observedAt","asc");
        assertThat(page.get("totalElements")).isEqualTo(8L);
        assertThat(((List<?>)page.get("items"))).hasSize(1);
        var first=(tools.jackson.databind.JsonNode)((List<?>)page.get("items")).getFirst();
        assertThat(first.get("observedAt").asText()).isEqualTo(FROM.toString());
        var newest=(tools.jackson.databind.JsonNode)((List<?>)service.examples(id,0,1,"observedAt","desc").get("items")).getFirst();
        assertThat(newest.get("observedAt").asText()).isEqualTo(ASOF.toString());
        assertThat(newest.get("versionId").asLong()).isEqualTo(ids.get(1));
        assertThat(service.examples(id,8,1,"observedAt","asc").get("items")).isEqualTo(List.of());
        var empty=service.freeze(new ExperimentalDatasetService.Criteria(FROM.minusSeconds(100),FROM.minusSeconds(100),"ALL_OBSERVATIONS"));
        assertThat(json.readTree(service.export(((Number)empty.get("id")).longValue())).get("rows").size()).isZero();
        int port=fixture.context.getEnvironment().getRequiredProperty("local.server.port",Integer.class);
        String path="/api/v1/admin/experimental-datasets";
        try(var client=HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(2)).followRedirects(HttpClient.Redirect.NEVER).build()) {
            assertThat(request(client,port,"POST",path,"{}",null).statusCode()).isEqualTo(401);
            assertThat(request(client,port,"GET",path+"/"+id+"/export",null,null).statusCode()).isEqualTo(401);
            assertThat(request(client,port,"GET",path+"/"+id+"/examples",null,null).statusCode()).isEqualTo(401);
            assertThat(request(client,port,"POST",path,"{}",TOKEN).statusCode()).isEqualTo(400);
            assertThat(request(client,port,"POST",path,"{\"observedFrom\":\""+FROM+"\",\"asOf\":\""+ASOF+"\",\"samplingMode\":\"ALL_OBSERVATIONS\"}",TOKEN).statusCode()).isEqualTo(200);
            var response=request(client,port,"GET",path+"/"+id+"/export",null,TOKEN);
            assertThat(response.statusCode()).isEqualTo(200); assertThat(response.body()).isEqualTo(exported);
            assertThat(request(client,port,"GET",path+"/"+id+"/examples?page=0&size=1&sort=askingPriceMdl&direction=asc",null,TOKEN).statusCode()).isEqualTo(200);
            assertThat(request(client,port,"GET",path+"/"+id+"/examples?sort=invalid",null,TOKEN).statusCode()).isEqualTo(400);
        }
        System.out.println("FIXTURE_EXPERIMENTAL_DATASETS sixSegments=true boundaries=true futureObservationExcluded=true futureDecisionExcluded=true pendingLegacyExcluded=true retiredHistorical=true sameDifferentGroups=true immutablePriceFx=true repeatExportHash=true legacyFrozenUnchanged=true auth=true pagination=true rows=8");
    }
    static String payload(ObjectMapper json,String sourceId,String type,String offer) {
        var p=new TreeMap<String,Object>();
        p.put("source","SOURCE_999_MD");p.put("source_listing_id",sourceId);p.put("property_type",type);p.put("offer_type",offer);
        p.put("source_currency","MDL");p.put("source_price_amount",100);p.put("current_price_mdl",100);p.put("total_area_m2",1);
        p.put("parser_version","fixture-v1");p.put("normalization_version","fixture-v1");
        p.put("conversion",Map.of("sourceRate",1,"eurRate",20,"sourceRateDate","2020-01-01","eurRateDate","2020-01-01"));
        p.put("SALE".equals(offer)?"sale":"rental","SALE".equals(offer)
                ?Map.of("sale_price",100,"currency","MDL","price_mdl",100,"price_eur",5)
                :Map.of("rent_amount",100,"currency","MDL","rent_amount_mdl",100,"rent_amount_eur",5,"rental_period_type","RENT_MONTHLY".equals(offer)?"PER_MONTH":"PER_DAY"));
        return json.writeValueAsString(p);
    }
    static long version(JdbcTemplate jdbc,long listing,String p,Instant time,String origin,String status,Long baseline,String group) {
        return jdbc.queryForObject("""
            INSERT INTO property_listing_version(listing_id,observed_at,fingerprint,payload,origin,lineage_key,review_status,baseline_version_id)
            VALUES (?,?,?,?::jsonb,?,?,?,?) RETURNING id
            """,Long.class,listing,Timestamp.from(time),ExperimentalDatasetCodec.hash(p),p,origin,group,status,baseline);
    }
    static void event(JdbcTemplate jdbc,long version,String decision,Instant time) {
        jdbc.update("INSERT INTO property_listing_review_event(version_id,decision,occurred_at) VALUES (?,?,?)",version,decision,Timestamp.from(time));
    }
    static HttpResponse<String> request(HttpClient client,int port,String method,String path,String body,String token) throws Exception {
        var b=HttpRequest.newBuilder(URI.create("http://127.0.0.1:"+port+path)).timeout(Duration.ofSeconds(5));
        if(token!=null)b.header("Authorization","Bearer "+token);
        if(body!=null)b.header("Content-Type","application/json");
        return client.send(b.method(method,body==null?HttpRequest.BodyPublishers.noBody():HttpRequest.BodyPublishers.ofString(body)).build(),HttpResponse.BodyHandlers.ofString());
    }
}
