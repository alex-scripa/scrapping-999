package com.project.scrapping999.detail;
import static org.assertj.core.api.Assertions.*;
import java.math.BigDecimal;
import java.util.*;
import org.junit.jupiter.api.Test;
class ListingVersionServiceTest {
 @Test void punctuationCaseAndNumericScaleAreRoutine() {
  assertThat(ListingVersionService.identityChanged(Map.of("street", "STR. Test", "total_area_m2",new BigDecimal("57.00")),
     Map.of("street","str test", "total_area_m2",new BigDecimal("57")))).isFalse();
 }
 @Test void changedAddressAreaCategoryAndMissingInformationRequireReview() {
  for(String field:List.of("street","address_raw","region","city","locality","district","street_number","property_type","total_area_m2","land_area_m2")) {
   assertThat(ListingVersionService.identityChanged(Map.of(field,"before"),Map.of(field,"after"))).as(field).isTrue();
   assertThat(ListingVersionService.identityChanged(Map.of(field,"before"),Map.of())).as(field+" missing").isTrue();
  }
 }
 @Test void priceAndFxNeverTriggerIdentityReview() {
  assertThat(ListingVersionService.identityChanged(Map.of("source_price_amount",100,"current_price_mdl",2000,"title","old"),
     Map.of("source_price_amount",200,"current_price_mdl",3000,"title","new"))).isFalse();
 }
}
