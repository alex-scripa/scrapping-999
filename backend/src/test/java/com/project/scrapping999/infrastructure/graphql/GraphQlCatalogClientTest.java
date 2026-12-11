package com.project.scrapping999.infrastructure.graphql;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.when;

import tools.jackson.databind.ObjectMapper;
import com.project.scrapping999.catalog.CatalogBatch;
import com.project.scrapping999.catalog.CatalogContractException;
import com.project.scrapping999.catalog.CatalogRequest;
import com.project.scrapping999.config.ScrapingProperties;
import com.project.scrapping999.domain.ListingSource;
import com.project.scrapping999.domain.PropertyCategory;
import com.project.scrapping999.http.CatalogHttpClient;
import com.project.scrapping999.http.CatalogHttpResponse;
import java.io.IOException;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;

class GraphQlCatalogClientTest {

    private final CatalogHttpClient httpClient = org.mockito.Mockito.mock(CatalogHttpClient.class);
    private final GraphQlCatalogClient client = new GraphQlCatalogClient(
            httpClient,
            new ObjectMapper(),
            new ScrapingProperties(null, new ScrapingProperties.GraphQl("https://999.md/graphql", true), null, null));

    @Test
    void parsesSanitizedApartmentFixtureAndSendsOldestFirstSort() throws IOException {
        stub("graphql/apartments-page-0.json");

        CatalogBatch batch = client.discover(request(0));

        assertThat(batch.totalCount()).isEqualTo(3);
        assertThat(batch.listings()).extracting(item -> item.sourceListingId()).containsExactly("100", "101");
        org.mockito.Mockito.verify(httpClient).postJson(any(URI.class), org.mockito.ArgumentMatchers.contains("SORT_ADS_DATE_ASC"));
    }

    @Test
    void parsesSubsequentAndHouseFixtures() throws IOException {
        stub("graphql/apartments-page-1.json");
        assertThat(client.discover(request(100)).listings()).extracting(item -> item.sourceListingId()).containsExactly("102");

        stub("graphql/houses-page-0.json");
        assertThat(client.discover(new CatalogRequest("HOUSE", ListingSource.SOURCE_999_MD, PropertyCategory.HOUSE, 1406,
                "SORT_ADS_DATE_ASC", 0, 100)).listings()).extracting(item -> item.sourceListingId()).containsExactly("200");
    }

    @Test
    void rejectsGraphQlErrorsAndMissingRequiredIds() throws IOException {
        stub("graphql/graphql-errors.json");
        assertThatThrownBy(() -> client.discover(request(0))).isInstanceOf(CatalogContractException.class)
                .hasMessageContaining("contains errors");

        stub("graphql/missing-id.json");
        assertThatThrownBy(() -> client.discover(request(0))).isInstanceOf(CatalogContractException.class)
                .hasMessageContaining("without a required id");
    }

    @Test
    void rejectsMalformedResponsesWithoutExposingTheirContent() {
        when(httpClient.postJson(any(URI.class), anyString())).thenReturn(
                new CatalogHttpResponse(200, HttpHeaders.EMPTY, "{\"data\": private-canary@example.invalid}"));

        assertThatThrownBy(() -> client.discover(request(0)))
                .isInstanceOf(CatalogContractException.class)
                .hasMessage("Unable to serialize or parse the GraphQL catalog contract")
                .hasNoCause();
    }

    private CatalogRequest request(int skip) {
        return new CatalogRequest("APARTMENT", ListingSource.SOURCE_999_MD, PropertyCategory.APARTMENT, 1404,
                "SORT_ADS_DATE_ASC", skip, 100);
    }

    private void stub(String fixture) throws IOException {
        when(httpClient.postJson(any(URI.class), anyString())).thenReturn(
                new CatalogHttpResponse(200, HttpHeaders.EMPTY, readFixture(fixture)));
    }

    private String readFixture(String fixture) throws IOException {
        try (var input = getClass().getClassLoader().getResourceAsStream(fixture)) {
            return new String(input.readAllBytes(), StandardCharsets.UTF_8);
        }
    }
}
