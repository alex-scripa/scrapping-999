package com.project.scrapping999.api;

import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.jdbc.core.JdbcTemplate;
import tools.jackson.databind.ObjectMapper;

class PropertyListingQueryServiceTest {
    private final JdbcTemplate jdbc = mock(JdbcTemplate.class);
    private final PropertyListingQueryService service = new PropertyListingQueryService(jdbc, new ObjectMapper());

    @Test
    void chisinauDistrictFilterIsRejectedForDurleshti() {
        var criteria = new PropertyListingQueryService.SearchCriteria(
                null, null, "Кишинёв мун.", "Дурлешты", null, List.of("Центр"),
                null, null, null, null, null, true, null, 0, 25, "firstSeenAtAsc");

        assertThatThrownBy(() -> service.search(criteria))
                .isInstanceOf(IllegalArgumentException.class)
                .hasMessageContaining("только для региона Кишинёв мун. и города Кишинёв");
        verifyNoInteractions(jdbc);
    }

    @Test
    void chisinauDistrictFacetIsRejectedForMunicipalityWideScope() {
        var criteria = new PropertyListingQueryService.FacetCriteria(
                null, null, "Кишинёв мун.", null, "Центр", true);

        assertThatThrownBy(() -> service.facets(criteria))
                .isInstanceOf(IllegalArgumentException.class)
                .hasMessageContaining("только для региона Кишинёв мун. и города Кишинёв");
        verifyNoInteractions(jdbc);
    }
}
