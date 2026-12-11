package com.project.scrapping999.api;
import static org.assertj.core.api.Assertions.*;
import static org.mockito.Mockito.*;
import java.util.*;
import org.junit.jupiter.api.Test;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.server.ResponseStatusException;
import tools.jackson.databind.ObjectMapper;
class ListingReuseReviewServiceTest {
 @Test void staleAndAlreadyResolvedReviewsNeverWrite() {
  for(var row:List.of(Map.<String,Object>of("current_version_id",2L,"reuse_review_pending",true),Map.<String,Object>of("current_version_id",1L,"reuse_review_pending",false))) {
   var jdbc=mock(JdbcTemplate.class);
   when(jdbc.queryForList(anyString(),eq(7L))).thenReturn(List.of(row));
   var service=new ListingReuseReviewService(jdbc,new ObjectMapper());
   assertThatThrownBy(()->service.decide(7L,1L,"DIFFERENT")).isInstanceOf(ResponseStatusException.class);
   verify(jdbc,never()).update(anyString(),any(Object[].class));
  }
 }
 @Test void paginationAndSortRejectUntrustedSqlBeforeQuery() {
  var jdbc=mock(JdbcTemplate.class); var service=new ListingReuseReviewService(jdbc,new ObjectMapper());
  assertThatThrownBy(()->service.list(0,20,"id; DROP TABLE x","desc")).isInstanceOf(ResponseStatusException.class);
  assertThatThrownBy(()->service.list(-1,20,"title","desc")).isInstanceOf(ResponseStatusException.class);
  assertThatThrownBy(()->service.list(0,20,"title","sideways")).isInstanceOf(ResponseStatusException.class);
  assertThatThrownBy(()->service.historyPage(1,true,0,20,"sourcePrice;delete","desc")).isInstanceOf(ResponseStatusException.class);
  assertThatThrownBy(()->service.historyPage(1,false,0,101,"observedAt","desc")).isInstanceOf(ResponseStatusException.class);
  verifyNoInteractions(jdbc);
 }
}
