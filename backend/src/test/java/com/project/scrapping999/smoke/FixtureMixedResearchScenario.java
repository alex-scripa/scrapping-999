package com.project.scrapping999.smoke;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import org.springframework.jdbc.core.JdbcTemplate;

final class FixtureMixedResearchScenario {
    static void verify(FixtureSmokeSupport fixture) throws Exception {
        var jdbc = fixture.context.getBean(JdbcTemplate.class);
        int mismatchesBefore = fixture.get("/api/v1/data-quality/summary?issueLimit=100").path("mismatchedFieldValues").asInt();
        for (String offer : List.of("SALE", "RENT_MONTHLY", "RENT_DAILY")) {
            jdbc.update("""
                    INSERT INTO property_listing(source,source_listing_id,canonical_url,property_type,offer_type,
                        title,region,current_price_mdl,total_area_m2,rooms,is_active,availability_status,raw_attributes)
                    VALUES ('SOURCE_999_MD',?,?, 'APARTMENT',?, 'Mixed fixture', 'P01_FIXTURE', ?,50,2,TRUE,'ACTIVE','[]')
                    """, "mixed-" + offer, "https://fixture.invalid/mixed-" + offer, offer,
                    offer.equals("SALE") ? 1000000 : offer.equals("RENT_MONTHLY") ? 10000 : 1000);
        }
        jdbc.update("""
                INSERT INTO property_listing(source,source_listing_id,canonical_url,property_type,offer_type,
                    title,region,current_price_mdl,total_area_m2,rooms,is_active,availability_status,raw_attributes)
                VALUES ('SOURCE_999_MD','mixed-invalid','https://fixture.invalid/mixed-invalid','APARTMENT','SALE',
                    'Invalid fixture','P01_FIXTURE',0,0,2,TRUE,'ACTIVE',
                    '[{"label":"Количество комнат","value":"3"}]'::jsonb)
                """);
        jdbc.update("""
                INSERT INTO property_listing(source,source_listing_id,canonical_url,property_type,offer_type,
                    title,region,current_price_mdl,total_area_m2,rooms,is_active,availability_status)
                VALUES ('SOURCE_999_MD','mixed-house','https://fixture.invalid/mixed-house','HOUSE','SALE',
                    'House fixture','P01_FIXTURE',2000000,100,3,TRUE,'ACTIVE')
                """);
        String query = "?region=P01_FIXTURE&isActive=true";
        var all = fixture.get("/api/v1/eda/overview" + query);
        assertThat(all.path("cleaning").path("sourceListings").asLong()).isEqualTo(5);
        assertThat(all.path("cleaning").path("includedListings").asLong()).isEqualTo(4);
        assertThat(all.path("cleaning").path("excludedListings").asLong()).isEqualTo(1);
        var sale = fixture.get("/api/v1/eda/overview" + query + "&propertyType=APARTMENT&offerType=SALE");
        assertThat(sale.path("summary").path("totalListings").asLong()).isEqualTo(1);
        assertThat(sale.path("summary").path("averagePriceMdl").decimalValue()).isEqualByComparingTo("1000000");
        for (String offer : List.of("RENT_MONTHLY", "RENT_DAILY")) {
            var rental = fixture.get("/api/v1/eda/overview" + query + "&propertyType=APARTMENT&offerType=" + offer);
            assertThat(rental.path("summary").path("totalListings").asLong()).isEqualTo(1);
            assertThat(rental.path("summary").path("averagePriceMdl").decimalValue())
                    .isEqualByComparingTo(offer.equals("RENT_MONTHLY") ? "10000" : "1000");
        }
        var empty = fixture.get("/api/v1/eda/overview?region=P01_EMPTY_FIXTURE");
        assertThat(empty.path("summary").path("totalListings").asLong()).isZero();
        var quality = fixture.get("/api/v1/data-quality/summary?issueLimit=100");
        assertThat(quality.path("mismatchedFieldValues").asInt()).isEqualTo(mismatchesBefore + 1);
        boolean found = false;
        for (var issue : quality.path("issues")) {
            if (issue.path("sourceListingId").asText().equals("mixed-invalid")) {
                found = true;
                assertThat(issue.path("mismatches").has("rooms")).isTrue();
            }
        }
        assertThat(found).isTrue();
        assertThat(fixture.get("/api/v1/eda/overview?minimumAreaM2=50&maximumAreaM2=10", 400)
                .path("code").asText()).isEqualTo("INVALID_REQUEST");
        assertThat(fixture.get("/api/v1/listings?sort=unsafe", 400).path("code").asText())
                .isEqualTo("INVALID_REQUEST");
        assertThat(fixture.get("/api/v1/listings/map?zoom=999", 400).path("code").asText())
                .isEqualTo("INVALID_REQUEST");
        System.out.println("FIXTURE_MIXED_RESEARCH saleRentalSeparated=true invalidExcluded=true emptyHandled=true qualityMismatch=true");
    }
}
