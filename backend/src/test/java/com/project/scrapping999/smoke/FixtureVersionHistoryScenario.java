package com.project.scrapping999.smoke;

import static org.assertj.core.api.Assertions.*;
import com.project.scrapping999.detail.*;
import com.project.scrapping999.api.*;
import com.project.scrapping999.data.DatasetProfileService;
import com.project.scrapping999.discovery.ListingDiscoveryQueueRepository;
import com.project.scrapping999.domain.*;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.*;
import java.net.URI;
import java.net.http.*;
import java.time.Duration;
import java.util.concurrent.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.server.ResponseStatusException;

/** Runs only inside the existing guarded ingestion fixture; no extra runtime lifecycle or external requests. */
final class FixtureVersionHistoryScenario {
 static void verify(FixtureSmokeSupport fixture, long id) throws Exception {
  var jdbc=fixture.context.getBean(JdbcTemplate.class);
  var profiles=fixture.context.getBean(DatasetProfileService.class);
  var reviews=fixture.context.getBean(ListingReuseReviewService.class);
  var raw=fixture.context.getBean(DetailPageParser.class).parse(FixtureSmokeSupport.resource("smoke/sale.html"));
  var normal=fixture.context.getBean(PropertyNormalizer.class).normalize(raw,PropertyCategory.APARTMENT);
  long initial=version(jdbc,id);
  String initialPayload=jdbc.queryForObject("SELECT payload::text FROM property_listing_version WHERE id=?",String.class,initial);
  String initialLineage=lineage(jdbc,initial);
  profiles.generate();
  String frozen=jdbc.queryForObject("SELECT features::text FROM dataset_profile_listing ORDER BY id LIMIT 1",String.class);
  int frozenCount=jdbc.queryForObject("SELECT count(*) FROM dataset_profile_listing",Integer.class);
  assertThat(status(fixture,"GET","/api/v1/admin/listing-reviews",null,null)).isEqualTo(401);
  assertThat(status(fixture,"POST","/api/v1/admin/listing-reviews/"+id+"/decision","{\"versionId\":"+initial+",\"decision\":\"DIFFERENT\"}",null)).isEqualTo(401);
  persist(fixture,raw,normal,"57","120000");
  long priceOnly=version(jdbc,id);
  assertThat(priceOnly).isNotEqualTo(initial);
  assertThat(lineage(jdbc,priceOnly)).isEqualTo(initialLineage);
  assertThat(jdbc.queryForObject("SELECT reuse_review_pending FROM property_listing WHERE id=?",Boolean.class,id)).isFalse();
  persist(fixture,raw,normal,"58","120000");
  long pending=version(jdbc,id);
  assertThat(fixture.get("/api/v1/listings?page=0&size=10").get("totalElements").asLong()).isZero();
  assertThat(jdbc.queryForObject("SELECT count(*) FROM ml_sale_properties",Integer.class)).isZero();
  profiles.generate();
  assertThat(jdbc.queryForObject("SELECT count(*) FROM dataset_profile_listing",Integer.class)).isEqualTo(frozenCount);
  assertThat(reviews.list(0,20,"observedAt","desc").get("totalElements")).isEqualTo(1L);
  reviews.decide(id,pending,"UNSURE");
  persist(fixture,raw,normal,"58","120000");
  assertThat(version(jdbc,id)).isEqualTo(pending);
  assertThat(jdbc.queryForObject("SELECT review_status FROM property_listing_version WHERE id=?",String.class,pending)).isEqualTo("PENDING");
  persist(fixture,raw,normal,"59","120000");
  long newer=version(jdbc,id);
  assertThat(jdbc.queryForObject("SELECT baseline_version_id FROM property_listing_version WHERE id=?",Long.class,newer)).isEqualTo(priceOnly);
  assertThatThrownBy(()->reviews.decide(id,pending,"DIFFERENT")).isInstanceOf(ResponseStatusException.class);
  assertThat(status(fixture,"POST","/api/v1/admin/listing-reviews/"+id+"/decision","{\"versionId\":"+pending+",\"decision\":\"SAME\"}","0123456789abcdef".repeat(4))).isEqualTo(409);
  reviews.decide(id,newer,"SAME");
  assertThat(lineage(jdbc,newer)).isEqualTo(initialLineage);
  assertThat(fixture.get("/api/v1/listings?page=0&size=10").get("totalElements").asLong()).isEqualTo(1);
  profiles.generate();
  assertThat(jdbc.queryForObject("SELECT listing_version_id FROM dataset_profile_listing ORDER BY id DESC LIMIT 1",Long.class)).isEqualTo(newer);
  persist(fixture,raw,normal,"70","130000");
  long replaced=version(jdbc,id);
  try(var executor=Executors.newFixedThreadPool(2)) {
   Callable<Boolean> decision=()-> { try { reviews.decide(id,replaced,"DIFFERENT"); return true; } catch(ResponseStatusException conflict) { assertThat(conflict.getStatusCode().value()).isEqualTo(409); return false; } };
   var a=executor.submit(decision); var b=executor.submit(decision);
   assertThat(List.of(a.get(5,TimeUnit.SECONDS),b.get(5,TimeUnit.SECONDS))).containsExactlyInAnyOrder(true,false);
  }
  assertThat(lineage(jdbc,replaced)).isNotEqualTo(initialLineage);
  assertThat(fixture.get("/api/v1/listings/"+id+"/price-history").size()).isEqualTo(1);
  assertThat(jdbc.queryForObject("SELECT count(*) FROM property_listing_version WHERE listing_id=?",Integer.class,id)).isEqualTo(5);
  assertThat(jdbc.queryForObject("SELECT payload::text FROM property_listing_version WHERE id=?",String.class,initial)).isEqualTo(initialPayload);
  assertThat(jdbc.queryForObject("SELECT features::text FROM dataset_profile_listing ORDER BY id LIMIT 1",String.class)).isEqualTo(frozen);
  assertThat(jdbc.queryForObject("SELECT (payload->>'total_area_m2')::numeric FROM property_listing_version WHERE id=?",BigDecimal.class,initial)).isEqualByComparingTo("57");
  assertThat(jdbc.queryForObject("SELECT count(*) FROM property_price_history WHERE listing_version_id IS NULL",Integer.class)).isZero();
  assertThatThrownBy(()->jdbc.update("UPDATE property_listing_version SET payload='{}'::jsonb WHERE id=?",initial)).isInstanceOf(org.springframework.dao.DataAccessException.class);
  assertThat(fixture.https.count("/detail/fixture-sale-1")).isEqualTo(2);
  assertThat(fixture.https.count("/bnm")).isEqualTo(2);
  // Simulate only a legacy row with explicitly unknown old price association, inside this disposable DB.
  jdbc.update("UPDATE property_price_history SET listing_version_id=NULL WHERE listing_version_id=?",replaced);
  jdbc.update("UPDATE property_listing SET current_version_id=NULL WHERE id=?",id);
  persist(fixture,raw,normal,"71","131000");
  assertThat((List<?>)reviews.historyPage(id,true,0,20,"observedAt","desc").get("items")).hasSize(1);
  assertThat(jdbc.queryForObject("SELECT count(*) FROM property_listing_version WHERE listing_id=? AND origin='LEGACY_CURRENT'",Integer.class,id)).isEqualTo(1);
  assertThat(status(fixture,"GET","/api/v1/admin/listing-reviews/"+id+"/versions",null,"0123456789abcdef".repeat(4))).isEqualTo(200);
  assertThat(fixture.get("/api/v1/listings/"+id+"/price-history").size()).isZero();
  assertThat(jdbc.queryForObject("SELECT payload->'conversion' FROM property_listing_version WHERE listing_id=? AND origin='LEGACY_CURRENT'",String.class,id)).isEqualTo("null");
  reviews.decide(id,version(jdbc,id),"SAME");
  verifyExactFxProvenance(fixture,id,raw,normal);
  System.out.println("FIXTURE_VERSION_HISTORY immutable=true priceOnlyClear=true pendingExcluded=true unsurePending=true staleConflict=true concurrentOneWinner=true differentLineage=true frozenUnchanged=true");
 }
 static long version(JdbcTemplate jdbc,long id) { return jdbc.queryForObject("SELECT current_version_id FROM property_listing WHERE id=?",Long.class,id); }
 static String lineage(JdbcTemplate jdbc,long version) { return jdbc.queryForObject("SELECT lineage_key FROM property_listing_version WHERE id=?",String.class,version); }
 static void persist(FixtureSmokeSupport fixture,RawPropertyListing original,NormalizedProperty normal,String area,String price) {
  var rate=new BnmExchangeRateClient.ExchangeRate(new BigDecimal("20"),LocalDate.now());
  persist(fixture,original,normal,area,price,"EUR",rate,rate);
 }
 static void persist(FixtureSmokeSupport fixture,RawPropertyListing original,NormalizedProperty normal,String area,String price,
                     String currency,BnmExchangeRateClient.ExchangeRate sourceRate,BnmExchangeRateClient.ExchangeRate eurRate) {
  var raw=new RawPropertyListing(original.title(),original.description(),new RawPropertyPrice(new BigDecimal(price),currency,false),original.offerType(),original.propertyType(),original.propertySubtype(),original.location(),original.attributes(),original.amenities(),original.sourceUpdatedAt(),original.publishedAt());
  var fields=new LinkedHashMap<>(normal.fields()); fields.put("total_area_m2",new BigDecimal(area));
  var changed=new NormalizedProperty(normal.propertyType(),normal.propertySubtype(),normal.descriptionSanitized(),normal.descriptionLanguage(),fields,normal.rawAttributes(),normal.dynamicAttributes(),normal.amenities(),normal.location());
  var queue=fixture.context.getBean(ListingDiscoveryQueueRepository.class).findBySourceAndSourceListingId(ListingSource.SOURCE_999_MD,"fixture-sale-1").orElseThrow();
  fixture.context.getBean(ListingPersistenceService.class).persist(queue,raw,changed,List.of(),sourceRate,eurRate);
 }
 static void verifyExactFxProvenance(FixtureSmokeSupport fixture,long id,RawPropertyListing raw,NormalizedProperty normal) {
  var jdbc=fixture.context.getBean(JdbcTemplate.class);
  var profiles=fixture.context.getBean(DatasetProfileService.class);
  var date=LocalDate.of(2026,10,20);
  var source=new BnmExchangeRateClient.ExchangeRate(BigDecimal.ONE,date);
  var eurA=new BnmExchangeRateClient.ExchangeRate(new BigDecimal("20.00001"),date);
  var eurB=new BnmExchangeRateClient.ExchangeRate(new BigDecimal("20.00002"),date);
  persist(fixture,raw,normal,"71","1000","MDL",source,eurA);
  long a=version(jdbc,id);
  String oldPayload=jdbc.queryForObject("SELECT payload::text FROM property_listing_version WHERE id=?",String.class,a);
  assertConversion(jdbc,a,source,eurA);
  long frozenProfile=profiles.generate().id();
  String frozenRow=jdbc.queryForObject("SELECT row_to_json(d)::text FROM dataset_profile_listing d WHERE dataset_profile_id=? AND listing_id=?",String.class,frozenProfile,id);
  int sourceEvents=sourcePriceEvents(jdbc,id);
  persist(fixture,raw,normal,"71","1000","MDL",source,eurB);
  long b=version(jdbc,id);
  assertThat(b).isNotEqualTo(a);
  assertConversion(jdbc,b,source,eurB);
  var eurDated=new BnmExchangeRateClient.ExchangeRate(eurB.value(),date.plusDays(1));
  persist(fixture,raw,normal,"71","1000","MDL",source,eurDated);
  long c=version(jdbc,id);
  assertThat(c).isNotIn(a,b);
  assertConversion(jdbc,c,source,eurDated);
  var sourceDated=new BnmExchangeRateClient.ExchangeRate(BigDecimal.ONE,date.plusDays(2));
  persist(fixture,raw,normal,"71","1000","MDL",sourceDated,eurDated);
  long d=version(jdbc,id);
  assertThat(d).isNotIn(a,b,c);
  assertConversion(jdbc,d,sourceDated,eurDated);
  assertThat(sourcePriceEvents(jdbc,id)).isEqualTo(sourceEvents);
  assertThat(jdbc.queryForObject("SELECT reuse_review_pending FROM property_listing WHERE id=?",Boolean.class,id)).isFalse();
  assertThat(jdbc.queryForObject("SELECT payload::text FROM property_listing_version WHERE id=?",String.class,a)).isEqualTo(oldPayload);
  assertThat(jdbc.queryForObject("SELECT row_to_json(d)::text FROM dataset_profile_listing d WHERE dataset_profile_id=? AND listing_id=?",String.class,frozenProfile,id)).isEqualTo(frozenRow);
  long latestProfile=profiles.generate().id();
  assertThat(jdbc.queryForObject("SELECT listing_version_id FROM dataset_profile_listing WHERE dataset_profile_id=? AND listing_id=?",Long.class,latestProfile,id)).isEqualTo(d);
  assertThat(jdbc.queryForObject("SELECT target_asking_price_mdl FROM dataset_profile_listing WHERE dataset_profile_id=? AND listing_id=?",BigDecimal.class,latestProfile,id)).isEqualByComparingTo("1000");
  assertThat(jdbc.queryForObject("SELECT (features->>'totalAreaM2')::numeric FROM dataset_profile_listing WHERE dataset_profile_id=? AND listing_id=?",BigDecimal.class,latestProfile,id)).isEqualByComparingTo("71");
  // Protected history uses the unchanged payload; the full exact conversion section is retrievable, not only a hash.
  var reviews=fixture.context.getBean(ListingReuseReviewService.class);
  var page=reviews.historyPage(id,false,0,20,"observedAt","desc");
  assertThat((List<?>)page.get("items")).anySatisfy(item->{
    var row=(Map<?,?>)item;
    assertThat(((Number)row.get("id")).longValue()).isEqualTo(d);
    var payload=(tools.jackson.databind.JsonNode)row.get("payload");
    assertThat(payload.get("conversion").get("eurRate").decimalValue()).isEqualByComparingTo(eurDated.value());
    assertThat(payload.get("conversion").get("sourceRateDate").asText()).isEqualTo(sourceDated.date().toString());
  });
  System.out.println("FIXTURE_FX_PROVENANCE nonEur=true sameRoundedEurDistinctExactRates=true eurDateOnly=true sourceDateOnly=true oldPayloadImmutable=true frozenAssociation=true sourcePriceEventsUnchanged=true");
 }
 static int sourcePriceEvents(JdbcTemplate jdbc,long id) {
  return jdbc.queryForObject("SELECT count(*) FROM property_listing_lifecycle_event WHERE listing_id=? AND event_type IN ('PRICE_INCREASED','PRICE_DECREASED','SOURCE_PRICE_CHANGED')",Integer.class,id);
 }
 static void assertConversion(JdbcTemplate jdbc,long version,BnmExchangeRateClient.ExchangeRate source,BnmExchangeRateClient.ExchangeRate eur) {
  var payload=new tools.jackson.databind.ObjectMapper().readTree(jdbc.queryForObject("SELECT payload::text FROM property_listing_version WHERE id=?",String.class,version));
  var conversion=payload.get("conversion");
  assertThat(conversion.get("sourceRate").decimalValue()).isEqualByComparingTo(source.value());
  assertThat(conversion.get("sourceRateDate").asText()).isEqualTo(source.date().toString());
  assertThat(conversion.get("eurRate").decimalValue()).isEqualByComparingTo(eur.value());
  assertThat(conversion.get("eurRateDate").asText()).isEqualTo(eur.date().toString());
  BigDecimal replayMdl=payload.get("source_price_amount").decimalValue().multiply(conversion.get("sourceRate").decimalValue()).setScale(2,java.math.RoundingMode.HALF_UP);
  BigDecimal replayEur=replayMdl.divide(conversion.get("eurRate").decimalValue(),2,java.math.RoundingMode.HALF_UP);
  assertThat(replayMdl).isEqualByComparingTo(payload.get("current_price_mdl").decimalValue());
  assertThat(replayEur).isEqualByComparingTo("50.00");
  assertThat(replayEur).isEqualByComparingTo(payload.get("sale").get("price_eur").decimalValue());
  assertThat(jdbc.queryForObject("SELECT amount_eur FROM property_price_history WHERE listing_version_id=?",BigDecimal.class,version)).isEqualByComparingTo(replayEur);
 }
 static int status(FixtureSmokeSupport fixture,String method,String path,String body,String token) throws Exception {
  int port=fixture.context.getEnvironment().getRequiredProperty("local.server.port",Integer.class);
  try(var client=HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(2)).followRedirects(HttpClient.Redirect.NEVER).build()) {
   var request=HttpRequest.newBuilder(URI.create("http://127.0.0.1:"+port+path)).timeout(Duration.ofSeconds(5));
   if(token!=null)request.header("Authorization","Bearer "+token);
   if(body!=null)request.header("Content-Type","application/json");
   request.method(method,body==null?HttpRequest.BodyPublishers.noBody():HttpRequest.BodyPublishers.ofString(body));
   return client.send(request.build(),HttpResponse.BodyHandlers.discarding()).statusCode();
  }
 }
}
