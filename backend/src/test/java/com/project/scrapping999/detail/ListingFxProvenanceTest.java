package com.project.scrapping999.detail;

import static org.assertj.core.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;
import com.project.scrapping999.domain.*;
import java.math.BigDecimal;
import java.sql.Timestamp;
import java.time.*;
import java.util.*;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.jdbc.core.JdbcTemplate;
import tools.jackson.databind.ObjectMapper;

/** Pure regression: exercise production persistence through the version SQL boundary without a DB/context. */
class ListingFxProvenanceTest {
 @Test void nonEurExactRatesAndDatesAreBoundIntoImmutablePayloadRatherThanOnlyHashed() {
  var jdbc=mock(JdbcTemplate.class);
  when(jdbc.queryForObject(anyString(),eq(Long.class),any(Object[].class))).thenReturn(7L);
  var versions=new ListingVersionService(jdbc);
  var persistence=new ListingPersistenceService(jdbc,new ContentFingerprintService(),versions);
  var queue=mock(ListingDiscoveryQueue.class); when(queue.getSource()).thenReturn(ListingSource.SOURCE_999_MD);
  when(queue.getSourceListingId()).thenReturn("pure-mdl"); when(queue.getCanonicalUrl()).thenReturn("https://fixture.invalid/pure-mdl");
  var raw=new RawPropertyListing("fixture","fixture",new RawPropertyPrice(new BigDecimal("1000"),"MDL",false),
      OfferType.SALE,PropertyCategory.APARTMENT,PropertySubtype.APARTMENT,location(),List.of(),List.of());
  var date=LocalDate.of(2026,10,20);
  var source=new BnmExchangeRateClient.ExchangeRate(BigDecimal.ONE,date);
  var eurRates=List.of(new BnmExchangeRateClient.ExchangeRate(new BigDecimal("20.00001"),date),
      new BnmExchangeRateClient.ExchangeRate(new BigDecimal("20.00002"),date),
      new BnmExchangeRateClient.ExchangeRate(new BigDecimal("20.00002"),date.plusDays(1)));
  for(var eur:eurRates) persistence.persist(queue,raw,normalized(),List.of(),source,eur);
  var args=ArgumentCaptor.forClass(Object[].class);
  verify(jdbc,times(3)).queryForObject(contains("INSERT INTO property_listing_version"),eq(Long.class),args.capture());
  var fingerprints=new HashSet<String>();
  for(int i=0;i<eurRates.size();i++) {
   var bound=args.getAllValues().get(i);
   var conversion=new ObjectMapper().readTree((String)bound[2]);
   assertThat(conversion.get("sourceRate").decimalValue()).isEqualByComparingTo(BigDecimal.ONE);
   assertThat(conversion.get("sourceRateDate").asText()).isEqualTo(date.toString());
   assertThat(conversion.get("eurRate").decimalValue()).isEqualByComparingTo(eurRates.get(i).value());
   assertThat(conversion.get("eurRateDate").asText()).isEqualTo(eurRates.get(i).date().toString());
   assertThat(new BigDecimal("1000").divide(conversion.get("eurRate").decimalValue(),2,java.math.RoundingMode.HALF_UP)).isEqualByComparingTo("50.00");
   fingerprints.add((String)bound[1]);
  }
  assertThat(fingerprints).hasSize(3);

 }
 @Test void legacyArchiveDoesNotInventMissingConversionInputs() {
  var jdbc=mock(JdbcTemplate.class);
  var row=new HashMap<String,Object>(); row.put("id",7L);row.put("content_fingerprint","legacy");
  row.put("property_type","APARTMENT");row.put("total_area_m2",new BigDecimal("71"));
  when(jdbc.queryForList(contains("FROM property_listing WHERE"),any(Object[].class))).thenReturn(List.of(row));
  when(jdbc.queryForObject(anyString(),eq(Long.class),any(Object[].class))).thenReturn(8L);
  when(jdbc.queryForMap(anyString(),any(Object[].class))).thenReturn(Map.of("lineage_key","legacy-unknown","fingerprint","legacy"));
  new ListingVersionService(jdbc).prepare("SOURCE_999_MD","legacy",normalized(),Timestamp.from(Instant.parse("2026-10-20T12:00:00Z")));
  var args=ArgumentCaptor.forClass(Object[].class);
  verify(jdbc).queryForObject(contains("INSERT INTO property_listing_version"),eq(Long.class),args.capture());
  assertThat(args.getValue()[2]).isNull();
  assertThat(args.getValue()[3]).isEqualTo("LEGACY_CURRENT");
 }
 private static RawPropertyLocation location() { return new RawPropertyLocation(null,null,null,null,null,null,null,null,null,null,null); }
 private static NormalizedProperty normalized() { return new NormalizedProperty(PropertyCategory.APARTMENT,PropertySubtype.APARTMENT,"fixture","en",Map.of("total_area_m2",new BigDecimal("71")),List.of(),List.of(),location()); }
}
