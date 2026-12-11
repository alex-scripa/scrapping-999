package com.project.scrapping999.data;

import static org.assertj.core.api.Assertions.*;
import static org.mockito.Mockito.*;
import java.time.Instant;
import java.util.*;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.jdbc.core.JdbcTemplate;
import tools.jackson.databind.ObjectMapper;

class ExperimentalDatasetServiceTest {
    @Test void storedExportRetainsExactDecimalPrecisionWhenPaged() {
        var jdbc=mock(JdbcTemplate.class); var service=new ExperimentalDatasetService(jdbc,new ObjectMapper());
        when(jdbc.queryForList(contains("FROM experimental_dataset WHERE"),eq(7L)))
                .thenReturn(List.of(Map.of("row_count",1L,"content_sha256","a".repeat(64),"metadata","{}")));
        when(jdbc.queryForList(contains("FROM experimental_dataset_row"),eq(7L),eq(2),eq(0L)))
                .thenReturn(List.of(Map.of("canonical_row","{\"rate\":1234567890.123456789}")));
        var items=(List<?>)service.examples(7,0,2,"observedAt","desc").get("items");
        assertThat(((tools.jackson.databind.JsonNode)items.getFirst()).get("rate").decimalValue())
                .isEqualByComparingTo("1234567890.123456789");
    }
    @Test void oversizedCandidateSetRejectsWholeFreezeWithoutAnyWrite() {
        var jdbc=mock(JdbcTemplate.class);
        when(jdbc.queryForList(anyString(),any(Object[].class))).thenReturn(Collections.nCopies(ExperimentalDatasetService.MAX_CANDIDATES+1,Map.of()));
        var service=new ExperimentalDatasetService(jdbc,new ObjectMapper());
        assertThatThrownBy(()->service.freeze(new ExperimentalDatasetService.Criteria(Instant.EPOCH,Instant.EPOCH,"ALL_OBSERVATIONS")))
                .isInstanceOf(org.springframework.web.server.ResponseStatusException.class)
                .hasMessageContaining("413");
        verify(jdbc,never()).update(anyString(),any(Object[].class));
        verify(jdbc,never()).queryForObject(anyString(),eq(Long.class),any(Object[].class));
        var sql=ArgumentCaptor.forClass(String.class);
        verify(jdbc).queryForList(sql.capture(),any(Object[].class));
        assertThat(sql.getValue()).contains("property_listing_version","property_listing_review_event","occurred_at<=?","LIMIT ?")
                .doesNotContain("JOIN property_listing ","property_listing_feature","property_model_geo_feature","property_price_history");
    }
    @Test void invalidSortAndPageAreRejectedBeforeSql() {
        var jdbc=mock(JdbcTemplate.class); var service=new ExperimentalDatasetService(jdbc,new ObjectMapper());
        assertThatThrownBy(()->service.examples(1,-1,20,"observedAt","desc")).isInstanceOf(org.springframework.web.server.ResponseStatusException.class);
        assertThatThrownBy(()->service.examples(1,0,201,"observedAt","desc")).isInstanceOf(org.springframework.web.server.ResponseStatusException.class);
        assertThatThrownBy(()->service.examples(1,0,20,"id;DELETE","desc")).isInstanceOf(org.springframework.web.server.ResponseStatusException.class);
        assertThatThrownBy(()->service.examples(1,0,20,"observedAt","DESC NULLS FIRST")).isInstanceOf(org.springframework.web.server.ResponseStatusException.class);
        verifyNoInteractions(jdbc);
    }
    @Test void paginationIsStableServerSideAndNullLastInBothDirections() {
        for(String direction:List.of("asc","desc")) {
            var jdbc=mock(JdbcTemplate.class); var service=new ExperimentalDatasetService(jdbc,new ObjectMapper());
            when(jdbc.queryForList(contains("FROM experimental_dataset WHERE"),eq(7L)))
                    .thenReturn(List.of(Map.of("row_count",0L,"content_sha256","a".repeat(64),"metadata","{}")));
            when(jdbc.queryForList(contains("FROM experimental_dataset_row"),eq(7L),eq(2),eq(6L))).thenReturn(List.of());
            assertThat(service.examples(7,3,2,"askingPriceMdl",direction).get("items")).isEqualTo(List.of());
            verify(jdbc).queryForList(contains("ORDER BY asking_price_mdl "+direction.toUpperCase(Locale.ROOT)+" NULLS LAST, version_id ASC LIMIT ? OFFSET ?"),eq(7L),eq(2),eq(6L));
        }
    }
}
