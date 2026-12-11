package com.project.scrapping999.smoke;

import static org.assertj.core.api.Assertions.assertThat;

import com.project.scrapping999.api.ListingReuseReviewService;
import com.project.scrapping999.data.DatasetProfileService;
import com.project.scrapping999.detail.*;
import com.project.scrapping999.discovery.*;
import com.project.scrapping999.domain.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.util.*;
import org.springframework.jdbc.core.JdbcTemplate;

/** Synthetic assertions inside the already guarded ingestion DB/context; no listener or extra lifecycle. */
final class FixtureAvailabilityScenario {
    static void verify(FixtureSmokeSupport fixture, long id) throws Exception {
        var jdbc = fixture.context.getBean(JdbcTemplate.class);
        int priorDeactivated=events(jdbc,id,"DEACTIVATED");
        int priorReactivated=events(jdbc,id,"REACTIVATED");
        long frozenMax=jdbc.queryForObject("SELECT COALESCE(max(id),0) FROM dataset_profile_listing",Long.class);
        var previousFrozen=jdbc.queryForList("SELECT row_to_json(d)::text FROM dataset_profile_listing d WHERE id<=? ORDER BY id",String.class,frozenMax);
        var availability = fixture.context.getBean(ListingAvailabilityService.class);
        var raw = fixture.context.getBean(DetailPageParser.class).parse(FixtureSmokeSupport.resource("smoke/sale.html"));
        var normal = fixture.context.getBean(PropertyNormalizer.class).normalize(raw, PropertyCategory.APARTMENT);
        var start = Instant.parse("2026-10-01T00:00:00Z");
        long version = FixtureVersionHistoryScenario.version(jdbc,id);
        var one = availability.recordHttp404("SOURCE_999_MD","fixture-sale-1",start);
        assertThat(one.confirmationCount()).isEqualTo(1);
        assertThat(one.deactivated()).isFalse();
        assertState(jdbc,id,"SUSPECTED_UNAVAILABLE",true,1);
        assertVisible(fixture,0,1);
        assertThat(availability.recordHttp404("SOURCE_999_MD","fixture-sale-1",start.plusSeconds(86399)).confirmationCount()).isEqualTo(1);
        assertThat(availability.recordHttp404("SOURCE_999_MD","fixture-sale-1",start).confirmationCount()).isEqualTo(1);
        assertThat(availability.recordHttp404("SOURCE_999_MD","fixture-sale-1",start.minusSeconds(1)).confirmationCount()).isEqualTo(1);
        assertThat(availability.recordHttp404("SOURCE_999_MD","fixture-sale-1",start.plusSeconds(86400)).confirmationCount()).isEqualTo(2);
        assertThat(availability.recordHttp404("SOURCE_999_MD","fixture-sale-1",start.plusSeconds(172799)).confirmationCount()).isEqualTo(2);
        assertThat(availability.recordHttp404("SOURCE_999_MD","fixture-sale-1",start.plusSeconds(172800)).deactivated()).isTrue();
        assertState(jdbc,id,"INACTIVE_CONFIRMED",false,3);
        assertVisible(fixture,0,1);
        assertThat(fixture.get("/api/v1/listings?isActive=false").get("totalElements").asLong()).isEqualTo(1);
        assertThat(availability.recordHttp404("SOURCE_999_MD","fixture-sale-1",start.plusSeconds(259200)).deactivated()).isFalse();
        assertThat(events(jdbc,id,"DEACTIVATED")).isEqualTo(priorDeactivated+1);
        assertThat(FixtureVersionHistoryScenario.version(jdbc,id)).isEqualTo(version);
        FixtureVersionHistoryScenario.persist(fixture,raw,normal,"71","1000","MDL",
                rate("1",LocalDate.of(2026,10,22)),rate("20.00002",LocalDate.of(2026,10,21)));
        assertState(jdbc,id,"ACTIVE",true,0);
        assertThat(FixtureVersionHistoryScenario.version(jdbc,id)).isEqualTo(version);
        assertThat(jdbc.queryForObject("SELECT last_http_404_at IS NULL AND inactive_at IS NULL FROM property_listing WHERE id=?",Boolean.class,id)).isTrue();
        assertThat(events(jdbc,id,"REACTIVATED")).isEqualTo(priorReactivated+1);
        assertVisible(fixture,1,1);
        availability.recordHttp404("SOURCE_999_MD","fixture-sale-1",start);
        FixtureVersionHistoryScenario.persist(fixture,raw,normal,"71","1000");
        assertState(jdbc,id,"ACTIVE",true,0);
        assertThat(events(jdbc,id,"AVAILABILITY_RESTORED")).isEqualTo(1);
        // A valid success may restore source availability while identity review still blocks admission.
        FixtureVersionHistoryScenario.persist(fixture,raw,normal,"72","1000");
        availability.recordHttp404("SOURCE_999_MD","fixture-sale-1",start);
        FixtureVersionHistoryScenario.persist(fixture,raw,normal,"72","1000");
        assertState(jdbc,id,"ACTIVE",true,0);
        assertThat(jdbc.queryForObject("SELECT reuse_review_pending FROM property_listing WHERE id=?",Boolean.class,id)).isTrue();
        assertVisible(fixture,0,0);
        assertThat(jdbc.queryForObject("SELECT count(*) FROM ml_sale_properties",Integer.class)).isZero();
        var profiles=fixture.context.getBean(DatasetProfileService.class);
        long pendingProfile=profiles.generate().id();
        assertThat(jdbc.queryForObject("SELECT count(*) FROM dataset_profile_listing WHERE dataset_profile_id=?",Integer.class,pendingProfile)).isZero();
        fixture.context.getBean(ListingReuseReviewService.class).decide(id,FixtureVersionHistoryScenario.version(jdbc,id),"SAME");
        for (var category : List.of(PropertyCategory.APARTMENT,PropertyCategory.HOUSE)) verifyOffers(fixture,raw,normal,category);
        assertThat(jdbc.queryForList("SELECT row_to_json(d)::text FROM dataset_profile_listing d WHERE id<=? ORDER BY id",String.class,frozenMax)).isEqualTo(previousFrozen);
        System.out.println("FIXTURE_AVAILABILITY first404Excluded=true exact24h=true third48h=true staleIgnored=true oneDeactivated=true restoredReset=true pendingStillBlocked=true apartmentHouseSaleMonthlyDailySale=true");
    }

    private static void verifyOffers(FixtureSmokeSupport fixture, RawPropertyListing template, NormalizedProperty normal,
                                     PropertyCategory category) {
        var jdbc=fixture.context.getBean(JdbcTemplate.class);
        String sourceId="fixture-transition-"+category.name().toLowerCase(Locale.ROOT);
        fixture.context.getBean(DiscoveryUpsertService.class).upsert(new DiscoveryUpsertCommand(ListingSource.SOURCE_999_MD,
                sourceId,fixture.base+"/detail/"+sourceId,"Synthetic transition",new BigDecimal("1000"),"EUR",category,OfferType.SALE,"FIXTURE"));
        var queue=fixture.context.getBean(ListingDiscoveryQueueRepository.class).findBySourceAndSourceListingId(ListingSource.SOURCE_999_MD,sourceId).orElseThrow();
        PropertySubtype subtype=category==PropertyCategory.HOUSE ? PropertySubtype.HOUSE : PropertySubtype.APARTMENT;
        var normalized=new NormalizedProperty(category,subtype,normal.descriptionSanitized(),normal.descriptionLanguage(),
                normal.fields(),normal.rawAttributes(),normal.dynamicAttributes(),normal.amenities(),normal.location());
        var date=LocalDate.of(2026,10,20);
        long id=0, frozenProfile=0;
        String frozen=null, lineage=null;
        Map<Long,String> payloads=new LinkedHashMap<>();
        var offers=List.of(OfferType.SALE,OfferType.RENT_MONTHLY,OfferType.RENT_DAILY,OfferType.SALE);
        var bases=List.of("TOTAL_SALE","RENT_PER_MONTH","RENT_PER_DAY","TOTAL_SALE");
        for(int i=0;i<offers.size();i++) {
            var offer=offers.get(i);
            String currency=i==1 ? "USD" : "EUR";
            var sourceRate=rate(currency.equals("USD") ? "18" : "20",date.plusDays(i));
            var eurRate=rate("20",date.plusDays(i));
            var raw=new RawPropertyListing("Synthetic transition",template.description(),new RawPropertyPrice(new BigDecimal("1000"),currency,false),
                    offer,category,subtype,template.location(),template.attributes(),template.amenities(),template.sourceUpdatedAt(),template.publishedAt());
            var warnings=fixture.context.getBean(ListingValidator.class).validate(queue.getCanonicalUrl(),raw,normalized);
            fixture.context.getBean(ListingPersistenceService.class).persist(queue,raw,normalized,warnings,sourceRate,eurRate);
            id=jdbc.queryForObject("SELECT id FROM property_listing WHERE source_listing_id=?",Long.class,sourceId);
            long current=FixtureVersionHistoryScenario.version(jdbc,id);
            if(i==0) {
                lineage=FixtureVersionHistoryScenario.lineage(jdbc,current);
                frozenProfile=fixture.context.getBean(DatasetProfileService.class).generate().id();
                frozen=frozenRow(jdbc,frozenProfile,id);
            }
            assertThat(FixtureVersionHistoryScenario.lineage(jdbc,current)).isEqualTo(lineage);
            assertThat(jdbc.queryForObject("SELECT reuse_review_pending FROM property_listing WHERE id=?",Boolean.class,id)).isFalse();
            assertThat(jdbc.queryForObject("SELECT offer_type FROM property_listing WHERE id=?",String.class,id)).isEqualTo(offer.name());
            assertThat(jdbc.queryForObject("SELECT count(*) FROM property_sale_listing WHERE listing_id=?",Integer.class,id)).isEqualTo(offer==OfferType.SALE ? 1 : 0);
            assertThat(jdbc.queryForObject("SELECT count(*) FROM property_rental_listing WHERE listing_id=?",Integer.class,id)).isEqualTo(offer==OfferType.SALE ? 0 : 1);
            if(offer!=OfferType.SALE) assertThat(jdbc.queryForObject("SELECT rental_period_type FROM property_rental_listing WHERE listing_id=?",String.class,id)).isEqualTo(i==1 ? "PER_MONTH" : "PER_DAY");
            assertThat(jdbc.queryForObject("SELECT price_basis FROM property_price_history WHERE listing_id=? ORDER BY id DESC LIMIT 1",String.class,id)).isEqualTo(bases.get(i));
            assertConversion(jdbc,current,offer,sourceRate,eurRate);
            payloads.put(current,jdbc.queryForObject("SELECT payload::text FROM property_listing_version WHERE id=?",String.class,current));
            assertThat(frozenRow(jdbc,frozenProfile,id)).isEqualTo(frozen);
        }
        assertThat(jdbc.queryForObject("SELECT count(*) FROM property_listing_version WHERE listing_id=?",Integer.class,id)).isEqualTo(4);
        assertThat(jdbc.queryForObject("SELECT count(*) FROM property_price_history WHERE listing_id=?",Integer.class,id)).isEqualTo(4);
        assertThat(jdbc.queryForList("SELECT price_basis FROM property_price_history WHERE listing_id=? ORDER BY id",String.class,id)).containsExactlyElementsOf(bases);
        assertThat(jdbc.queryForObject("SELECT count(*) FROM property_listing_lifecycle_event WHERE listing_id=? AND event_type='SOURCE_PRICE_CHANGED'",Integer.class,id)).isEqualTo(3);
        for(var entry:payloads.entrySet()) assertThat(jdbc.queryForObject("SELECT payload::text FROM property_listing_version WHERE id=?",String.class,entry.getKey())).isEqualTo(entry.getValue());
    }

    private static String frozenRow(JdbcTemplate jdbc,long profile,long id) {
        return jdbc.queryForObject("SELECT row_to_json(d)::text FROM dataset_profile_listing d WHERE dataset_profile_id=? AND listing_id=?",String.class,profile,id);
    }
    private static void assertConversion(JdbcTemplate jdbc,long version,OfferType offer,
                                         BnmExchangeRateClient.ExchangeRate source,BnmExchangeRateClient.ExchangeRate eur) {
        var payload=new tools.jackson.databind.ObjectMapper().readTree(jdbc.queryForObject("SELECT payload::text FROM property_listing_version WHERE id=?",String.class,version));
        var conversion=payload.get("conversion");
        assertThat(conversion.get("sourceRate").decimalValue()).isEqualByComparingTo(source.value());
        assertThat(conversion.get("eurRate").decimalValue()).isEqualByComparingTo(eur.value());
        assertThat(conversion.get("sourceRateDate").asText()).isEqualTo(source.date().toString());
        assertThat(conversion.get("eurRateDate").asText()).isEqualTo(eur.date().toString());
        BigDecimal mdl=new BigDecimal("1000").multiply(source.value()).setScale(2);
        BigDecimal euros=mdl.divide(eur.value(),2,java.math.RoundingMode.HALF_UP);
        assertThat(payload.get("source_currency").asText()).isEqualTo(offer==OfferType.RENT_MONTHLY ? "USD" : "EUR");
        assertThat(payload.get("current_price_mdl").decimalValue()).isEqualByComparingTo(mdl);
        var subtype=payload.get(offer==OfferType.SALE ? "sale" : "rental");
        assertThat(payload.get(offer==OfferType.SALE ? "rental" : "sale").isNull()).isTrue();
        assertThat(subtype.get(offer==OfferType.SALE ? "price_eur" : "rent_amount_eur").decimalValue()).isEqualByComparingTo(euros);
        assertThat(jdbc.queryForObject("SELECT amount_eur FROM property_price_history WHERE listing_version_id=?",BigDecimal.class,version)).isEqualByComparingTo(euros);
        assertThat(jdbc.queryForObject("SELECT exchange_rate_date FROM property_price_history WHERE listing_version_id=?",LocalDate.class,version)).isEqualTo(source.date());
    }
    private static BnmExchangeRateClient.ExchangeRate rate(String value,LocalDate date) {
        return new BnmExchangeRateClient.ExchangeRate(new BigDecimal(value),date);
    }
    private static int events(JdbcTemplate jdbc,long id,String type) {
        return jdbc.queryForObject("SELECT count(*) FROM property_listing_lifecycle_event WHERE listing_id=? AND event_type=?",Integer.class,id,type);
    }
    private static void assertState(JdbcTemplate jdbc,long id,String status,boolean active,int count) {
        var row=jdbc.queryForMap("SELECT availability_status,is_active,http_404_confirmation_count FROM property_listing WHERE id=?",id);
        assertThat(row.get("availability_status")).isEqualTo(status);
        assertThat(row.get("is_active")).isEqualTo(active);
        assertThat(((Number)row.get("http_404_confirmation_count")).intValue()).isEqualTo(count);
    }
    private static void assertVisible(FixtureSmokeSupport fixture,long active,long all) throws Exception {
        assertThat(fixture.get("/api/v1/listings?isActive=true").get("totalElements").asLong()).isEqualTo(active);
        assertThat(fixture.get("/api/v1/listings/map?activeOnly=true").get("totalListings").asLong()).isEqualTo(active);
        assertThat(fixture.get("/api/v1/listings").get("totalElements").asLong()).isEqualTo(all);
        assertThat(fixture.get("/api/v1/listings/map?activeOnly=false").get("totalListings").asLong()).isEqualTo(all);
    }
}
