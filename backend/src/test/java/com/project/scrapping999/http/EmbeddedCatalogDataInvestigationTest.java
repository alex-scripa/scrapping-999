package com.project.scrapping999.http;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.project.scrapping999.config.ScrapingProperties;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import java.net.URI;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.jsoup.Jsoup;
import org.jsoup.nodes.Element;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

@Tag("manual-smoke")
class EmbeddedCatalogDataInvestigationTest {

    private final ObjectMapper objectMapper = new ObjectMapper();
    private static final Pattern FLIGHT_SCRIPT = Pattern.compile("self\\.__next_f\\.push\\((.*)\\)", Pattern.DOTALL);
    private static final Pattern LISTING_ID = Pattern.compile("\"id\":\"?(\\d{6,})");
    private static final Pattern FIELD_NAME = Pattern.compile("\"([A-Za-z][A-Za-z0-9_]*)\":");

    @Test
    void reportsEmbeddedDataBlocksInApartmentPagesOneAndTwo() {
        CatalogHttpClient client = new CatalogHttpClient(
                RestClient.builder()
                        .defaultHeader("User-Agent", "MoldovaRealEstateResearchBot/0.1 (+https://github.com/<username>/<repository>)")
                        .build(),
                new GlobalRequestLimiter(), properties(), new SimpleMeterRegistry());

        inspect(client, URI.create("https://999.md/ru/list/real-estate/apartments-and-rooms"));
        inspect(client, URI.create("https://999.md/ru/list/real-estate/apartments-and-rooms?page=2"));
    }

    private void inspect(CatalogHttpClient client, URI page) {
        CatalogHttpResponse response = client.get(page);
        System.out.printf("CATALOG_PAGE url=%s status=%d htmlLength=%d%n",
                page, response.statusCode(), response.body().length());
        List<Element> scripts = Jsoup.parse(response.body()).select("script");
        for (int index = 0; index < scripts.size(); index++) {
            Element script = scripts.get(index);
            String data = script.data().trim();
            String type = script.attr("type");
            String identifier = script.id().isBlank() ? "-" : script.id();
            String classification = classify(data, type);
            System.out.printf("SCRIPT index=%d id=%s type=%s length=%d class=%s summary=%s%n",
                    index, identifier, type.isBlank() ? "-" : type, data.length(), classification, summary(data));
            if (classification.equals("JSON")) {
                inspectJson(data, index);
            }
            inspectFlightPayload(data, index);
        }
    }

    private String classify(String data, String type) {
        if (type.equalsIgnoreCase("application/json") || type.equalsIgnoreCase("application/ld+json")) {
            return "JSON";
        }
        return data.startsWith("{") || data.startsWith("[") ? "JSON_CANDIDATE" : "SCRIPT";
    }

    private void inspectJson(String data, int index) {
        try {
            JsonNode root = objectMapper.readTree(data);
            System.out.printf("JSON index=%d root=%s fields=%s%n", index, root.getNodeType(), root.fieldNames().toString());
        } catch (Exception exception) {
            System.out.printf("JSON index=%d parseError=%s%n", index, exception.getClass().getSimpleName());
        }
    }

    private void inspectFlightPayload(String data, int index) {
        Matcher matcher = FLIGHT_SCRIPT.matcher(data);
        if (!matcher.matches()) {
            return;
        }
        try {
            JsonNode invocationArguments = objectMapper.readTree(matcher.group(1));
            if (invocationArguments.size() < 2 || !invocationArguments.get(1).isTextual()) {
                return;
            }
            String payload = invocationArguments.get(1).asText();
            System.out.printf("FLIGHT index=%d payloadLength=%d id=%d url=%d title=%d price=%d currency=%d pagination=%d%n",
                    index, payload.length(), occurrences(payload, "\"id\":"), occurrences(payload, "\"url\":"),
                    occurrences(payload, "\"title\":"), occurrences(payload, "\"price\":"),
                    occurrences(payload, "\"currency\":"), occurrences(payload, "page"));
            for (String key : List.of("\"adverts\"", "\"items\"", "\"listings\"", "\"price\"", "\"pagination\"")) {
                int position = payload.indexOf(key);
                if (position >= 0) {
                    System.out.printf("FLIGHT_CONTEXT index=%d key=%s value=%s%n", index, key,
                            payload.substring(position, Math.min(payload.length(), position + 400)).replaceAll("\\s+", " "));
                }
            }
            Matcher listingId = LISTING_ID.matcher(payload);
            int reported = 0;
            while (listingId.find() && reported++ < 3) {
                int start = Math.max(0, listingId.start() - 160);
                int end = Math.min(payload.length(), listingId.end() + 500);
                System.out.printf("FLIGHT_ID_CONTEXT index=%d value=%s context=%s%n", index, listingId.group(1),
                        payload.substring(start, end).replaceAll("\\s+", " "));
            }
            if (payload.length() > 100_000) {
                Map<String, Integer> fieldCounts = new TreeMap<>();
                Matcher field = FIELD_NAME.matcher(payload);
                while (field.find()) {
                    fieldCounts.merge(field.group(1), 1, Integer::sum);
                }
                System.out.printf("FLIGHT_FIELDS index=%d fields=%s%n", index, fieldCounts);
            }
        } catch (Exception exception) {
            System.out.printf("FLIGHT index=%d parseError=%s%n", index, exception.getClass().getSimpleName());
        }
    }

    private int occurrences(String value, String needle) {
        int count = 0;
        int position = value.indexOf(needle);
        while (position >= 0) {
            count++;
            position = value.indexOf(needle, position + needle.length());
        }
        return count;
    }

    private String summary(String data) {
        String compact = data.replaceAll("\\s+", " ");
        return compact.substring(0, Math.min(compact.length(), 120));
    }

    private ScrapingProperties properties() {
        return new ScrapingProperties(
                new ScrapingProperties.Http(
                        "MoldovaRealEstateResearchBot/0.1 (+https://github.com/<username>/<repository>)",
                        Duration.ofSeconds(10), Duration.ofSeconds(20), 20, Duration.ofSeconds(3), 1, 3,
                        List.of(Duration.ofSeconds(10), Duration.ofSeconds(30), Duration.ofSeconds(90))),
                new ScrapingProperties.GraphQl("https://999.md/graphql", true),
                new ScrapingProperties.Discovery(1, Duration.ZERO, 2, 200, 100, Duration.ofHours(24), 2, List.of()),
                null);
    }
}
