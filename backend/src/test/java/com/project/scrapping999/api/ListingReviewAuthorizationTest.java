package com.project.scrapping999.api;
import static org.assertj.core.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.http.HttpStatus;
class ListingReviewAuthorizationTest {
 private static final String TOKEN="1234567890abcdef".repeat(4);
 @Test void disabledAndMissingConfigurationFailClosed() {
  for(var auth:new ListingReviewAuthorization[]{new ListingReviewAuthorization(false,TOKEN),new ListingReviewAuthorization(true,""),new ListingReviewAuthorization(true,"short")})
   assertThatThrownBy(()->auth.require("Bearer "+TOKEN)).isInstanceOfSatisfying(ResponseStatusException.class,e->assertThat(e.getStatusCode()).isEqualTo(HttpStatus.NOT_FOUND));
 }
 @Test void requiresExactBearer() {
  var auth=new ListingReviewAuthorization(true,TOKEN);
  for(String header:new String[]{"", "Basic "+TOKEN,"Bearer bad","bearer "+TOKEN})
   assertThatThrownBy(()->auth.require(header)).isInstanceOfSatisfying(ResponseStatusException.class,e->assertThat(e.getStatusCode()).isEqualTo(HttpStatus.UNAUTHORIZED));
  assertThatThrownBy(()->auth.require(null)).isInstanceOf(ResponseStatusException.class);
  assertThatCode(()->auth.require("Bearer "+TOKEN)).doesNotThrowAnyException();
 }
}
