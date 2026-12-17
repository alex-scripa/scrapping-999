package com.project.scrapping999.http;

import static org.assertj.core.api.Assertions.assertThat;

import com.project.scrapping999.config.ScrapingProperties;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import java.net.URI;
import java.time.Duration;
import java.util.List;
import java.util.Set;
import java.util.regex.Pattern;
import java.util.stream.Collectors;
import org.jsoup.Jsoup;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

@Tag("manual-smoke")
class ManualCatalogSmokeTest {

    private static final Pattern LISTING_PATH = Pattern.compile("^/ru/(\\d{6,})(?:$|[?/#])");

    @Test
    void publicCatalogPagesOneAndTwoAreAccessibleAndDistinct() {
        CatalogHttpClient client = new CatalogHttpClient(
                RestClient.builder()
                        .defaultHeader("User-Agent", "MoldovaRealEstateResearchBot/0.1 (+https://github.com/<username>/<repository>)")
                        .build(),
                new GlobalRequestLimiter(),
                properties(),
                new SimpleMeterRegistry());

        for (URI firstPage : List.of(
                URI.create("https://999.md/ru/list/real-estate/apartments-and-rooms"),
                URI.create("https://999.md/ru/list/real-estate/house-and-garden"))) {
            URI secondPage = URI.create(firstPage + "?page=2");
            CatalogHttpResponse firstResponse = client.get(firstPage);
            CatalogHttpResponse secondResponse = client.get(secondPage);

            assertThat(firstResponse.statusCode()).isEqualTo(200);
            assertThat(secondResponse.statusCode()).isEqualTo(200);
            Set<String> firstIds = listingIds(firstResponse.body());
            Set<String> secondIds = listingIds(secondResponse.body());
            assertThat(firstIds).isNotEmpty();
            assertThat(secondIds).isNotEmpty();
            assertThat(secondIds).isNotEqualTo(firstIds);
            assertThat(firstPage).isNotEqualTo(secondPage);
        }
    }

    private Set<String> listingIds(String html) {
        return Jsoup.parse(html).select("a[href]").stream()
                .map(link -> LISTING_PATH.matcher(link.attr("href")))
                .filter(java.util.regex.Matcher::find)
                .map(match -> match.group(1))
                .collect(Collectors.toSet());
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
