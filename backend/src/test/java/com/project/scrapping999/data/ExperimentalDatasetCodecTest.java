package com.project.scrapping999.data;

import static org.assertj.core.api.Assertions.*;
import java.time.Instant;
import org.junit.jupiter.api.Test;
import tools.jackson.databind.ObjectMapper;

class ExperimentalDatasetCodecTest {
    final ObjectMapper json=new ObjectMapper();
    static final Instant AT=Instant.parse("2026-10-20T12:00:00Z");
    @Test void canonicalObjectsNumbersAndArraysHaveStableUtf8Hash() {
        String a=ExperimentalDatasetCodec.canonical(json.readTree("{\"я\": [1.00, null],\"a\":{\"z\":2e2,\"b\":0.00}}"),json);
        String b=ExperimentalDatasetCodec.canonical(json.readTree("{\"a\":{\"b\":0,\"z\":200},\"я\":[1,null]}"),json);
        assertThat(a).isEqualTo(b).isEqualTo("{\"a\":{\"b\":0,\"z\":200},\"я\":[1,null]}");
        assertThat(ExperimentalDatasetCodec.hash(a)).isEqualTo(ExperimentalDatasetCodec.hash(b)).hasSize(64);
        assertThat(ExperimentalDatasetCodec.hash("[]")).isEqualTo("4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945");
    }
    @Test void futureDecisionNeverRetroactivelyAdmitsManualObservation() {
        assertThat(ExperimentalDatasetCodec.resolved("SAME",1L,"SAME",AT.plusNanos(1),AT)).isFalse();
        assertThat(ExperimentalDatasetCodec.resolved("SAME",1L,null,null,AT)).isFalse();
        assertThat(ExperimentalDatasetCodec.resolved("SAME",1L,"SAME",AT,AT)).isTrue();
        assertThat(ExperimentalDatasetCodec.resolved("DIFFERENT",1L,"DIFFERENT",AT.minusSeconds(1),AT)).isTrue();
        for(String status:new String[]{"PENDING","SUPERSEDED","UNSURE"})
            assertThat(ExperimentalDatasetCodec.resolved(status,1L,"UNSURE",AT,AT)).isFalse();
        assertThat(ExperimentalDatasetCodec.resolved("CLEAR",null,null,null,AT)).isTrue();
        assertThat(ExperimentalDatasetCodec.resolved("CLEAR",1L,null,null,AT)).isFalse();
    }
    static String payload(String type,String offer) {
        String subtype="SALE".equals(offer)?"\"sale\":{\"sale_price\":100,\"currency\":\"MDL\",\"price_mdl\":100,\"price_eur\":5}"
                : "\"rental\":{\"rent_amount\":100,\"currency\":\"MDL\",\"rent_amount_mdl\":100,\"rent_amount_eur\":5,\"rental_period_type\":\""
                +("RENT_MONTHLY".equals(offer)?"PER_MONTH":"PER_DAY")+"\"}";
        return "{\"source\":\"SOURCE_999_MD\",\"source_listing_id\":\"fixture\",\"property_type\":\""+type+"\",\"offer_type\":\""+offer+"\","
                +"\"source_currency\":\"MDL\",\"source_price_amount\":100,\"current_price_mdl\":100,\"total_area_m2\":1,"
                +"\"conversion\":{\"sourceRate\":1,\"eurRate\":20,\"sourceRateDate\":\"2026-10-20\",\"eurRateDate\":\"2026-10-20\"},"+subtype+"}";
    }
    @Test void allSixSegmentsUseTheirOwnRecordedSubtypeAndNoLegacyAreaThresholds() {
        for(String type:new String[]{"APARTMENT","HOUSE"}) for(String offer:new String[]{"SALE","RENT_MONTHLY","RENT_DAILY"})
            assertThat(ExperimentalDatasetCodec.technicalAdmission(json.readTree(payload(type,offer)),AT)).as(type+offer).isTrue();
    }
    @Test void malformedUnknownConversionNonpositiveAreaAndMismatchedPricesFailClosed() {
        String p=payload("HOUSE","SALE");
        for(String invalid:new String[]{p.replace("\"sourceRate\":1","\"sourceRate\":null"),
                p.replace("\"total_area_m2\":1","\"total_area_m2\":0"),p.replace("\"current_price_mdl\":100","\"current_price_mdl\":101"),
                p.replace("\"price_eur\":5","\"price_eur\":6"),p.replace("2026-10-20","2026-10-21"),"{}"})
            assertThat(ExperimentalDatasetCodec.technicalAdmission(json.readTree(invalid),AT)).isFalse();
    }
    @Test void explicitBoundsAndSamplingModeAreRequiredWithoutDefaultWindow() {
        assertThatThrownBy(()->ExperimentalDatasetService.validate(null)).isInstanceOf(org.springframework.web.server.ResponseStatusException.class);
        assertThatThrownBy(()->ExperimentalDatasetService.validate(new ExperimentalDatasetService.Criteria(AT,AT.minusNanos(1),"ALL_OBSERVATIONS")))
                .isInstanceOf(org.springframework.web.server.ResponseStatusException.class);
        assertThatThrownBy(()->ExperimentalDatasetService.validate(new ExperimentalDatasetService.Criteria(AT,AT,"LATEST")))
                .isInstanceOf(org.springframework.web.server.ResponseStatusException.class);
        ExperimentalDatasetService.validate(new ExperimentalDatasetService.Criteria(AT,AT,"ALL_OBSERVATIONS"));
    }
}
