package com.project.scrapping999.infrastructure.graphql;

import tools.jackson.core.JacksonException;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.ObjectMapper;
import com.project.scrapping999.catalog.CatalogBatch;
import com.project.scrapping999.catalog.CatalogClient;
import com.project.scrapping999.catalog.CatalogContractException;
import com.project.scrapping999.catalog.CatalogListing;
import com.project.scrapping999.catalog.CatalogRequest;
import com.project.scrapping999.config.ScrapingProperties;
import com.project.scrapping999.http.CatalogHttpClient;
import java.net.URI;
import java.util.ArrayList;
import java.util.List;
import org.springframework.stereotype.Component;

/** Isolated adapter for the public, but undocumented, 999.md GraphQL contract. */
@Component
public class GraphQlCatalogClient implements CatalogClient {

    private static final String DISCOVERY_QUERY = """
            query CatalogDiscovery($input: Ads_SearchInput) {
              searchAds(input: $input) {
                count
                ads { id title }
              }
            }
            """;

    private final CatalogHttpClient httpClient;
    private final ObjectMapper objectMapper;
    private final ScrapingProperties.GraphQl properties;

    public GraphQlCatalogClient(
            CatalogHttpClient httpClient, ObjectMapper objectMapper, ScrapingProperties properties) {
        this.httpClient = httpClient;
        this.objectMapper = objectMapper;
        this.properties = properties.graphQl();
    }

    @Override
    public CatalogBatch discover(CatalogRequest request) {
        if (!properties.enabled()) {
            throw new IllegalStateException("GraphQL catalog adapter is disabled");
        }
        try {
            String requestBody = objectMapper.writeValueAsString(new GraphQlRequest(
                    "CatalogDiscovery",
                    DISCOVERY_QUERY,
                    new Variables(new SearchInput(
                            request.subCategoryId(), request.sort(), new Pagination(request.skip(), request.limit())))));
            String responseBody = httpClient.postJson(URI.create(properties.endpointUrl()), requestBody).body();
            return parse(responseBody);
        } catch (JacksonException exception) {
            throw new CatalogContractException("Unable to serialize or parse the GraphQL catalog contract: " + exception.getMessage());
        }
    }

    private CatalogBatch parse(String responseBody) throws JacksonException {
        JsonNode root = objectMapper.readTree(responseBody);
        if (root == null || !root.isObject()) {
            throw new CatalogContractException("GraphQL response must be an object");
        }
        if (root.has("errors") && root.path("errors").isArray() && !root.path("errors").isEmpty()) {
            throw new CatalogContractException("GraphQL response contains errors");
        }
        JsonNode searchAds = root.path("data").path("searchAds");
        if (!searchAds.isObject()) {
            throw new CatalogContractException("GraphQL response is missing data.searchAds");
        }
        JsonNode count = searchAds.path("count");
        JsonNode ads = searchAds.path("ads");
        if (!count.canConvertToLong() || !ads.isArray()) {
            throw new CatalogContractException("GraphQL response has an incompatible data.searchAds shape");
        }
        List<CatalogListing> listings = new ArrayList<>();
        for (JsonNode ad : ads) {
            JsonNode id = ad.path("id");
            if (!id.isTextual() || id.asText().isBlank()) {
                throw new CatalogContractException("GraphQL response contains an ad without a required id");
            }
            JsonNode title = ad.path("title");
            listings.add(new CatalogListing(id.asText(), title.isTextual() ? title.asText() : null));
        }
        return new CatalogBatch(count.asLong(), listings);
    }

    private record GraphQlRequest(String operationName, String query, Variables variables) {
    }

    private record Variables(SearchInput input) {
    }

    private record SearchInput(int subCategoryId, String sort, Pagination pagination) {
    }

    private record Pagination(int skip, int limit) {
    }
}
