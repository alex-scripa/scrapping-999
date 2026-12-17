package com.project.scrapping999.api;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.mock;

import java.util.List;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.jdbc.core.JdbcTemplate;
import tools.jackson.databind.ObjectMapper;

class ActiveAvailabilityQueryTest {
    @ParameterizedTest @ValueSource(booleans={true,false})
    void activeListAndMapExcludeSuspectedWhileResearchRemainsAccessible(boolean active) {
        var sql=new java.util.ArrayList<String>();
        var jdbc=mock(JdbcTemplate.class, invocation -> {
            if (invocation.getMethod().getName().equals("queryForObject")) {
                sql.add(invocation.getArgument(0));
                throw new IllegalStateException("stop before DB");
            }
            return org.mockito.Answers.RETURNS_DEFAULTS.answer(invocation);
        });
        var listing=new PropertyListingQueryService(jdbc,new ObjectMapper());
        var criteria=new PropertyListingQueryService.SearchCriteria(null,null,null,null,null,List.of(),
                null,null,null,null,null,active,null,0,25,"firstSeenAtAsc");
        assertThatThrownBy(()->listing.search(criteria)).hasMessage("stop before DB");
        assertThatThrownBy(()->new ListingMapQueryService(jdbc).overview(null,null,active,7)).hasMessage("stop before DB");
        assertThat(sql).hasSize(2);
        for(var query:sql) {
            assertThat(query).contains("reuse_review_pending=FALSE");
            if(active) assertThat(query).contains("availability_status='ACTIVE'");
            else assertThat(query).doesNotContain("availability_status");
        }
    }
}
