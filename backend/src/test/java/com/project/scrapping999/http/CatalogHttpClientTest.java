package com.project.scrapping999.http;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withStatus;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

import com.project.scrapping999.config.ScrapingProperties;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import java.net.URI;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import org.junit.jupiter.api.Test;
import org.springframework.context.annotation.AnnotationConfigApplicationContext;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.test.web.client.RequestMatcher;
import org.springframework.web.client.RestClient;

class CatalogHttpClientTest {

    private static final URI URI_A = URI.create("https://fixture.invalid/a");
    private static final URI URI_B = URI.create("https://fixture.invalid/b");

    @Test
    void springCreatesClientWithProductionConstructorAndSharedConfiguration() {
        var settings = new ScrapingProperties.Http("fixture", Duration.ofSeconds(1),
                Duration.ofSeconds(1), 200, Duration.ZERO, 1, 0, List.of());
        try (var context = new AnnotationConfigApplicationContext()) {
            context.registerBean(ScrapingProperties.class, () -> new ScrapingProperties(settings, null, null, null));
            context.registerBean(MeterRegistry.class, SimpleMeterRegistry::new);
            context.register(CatalogHttpClient.class, CatalogHttpClientConfiguration.class);
            context.refresh();
            assertEquals(1, context.getBeansOfType(CatalogHttpClient.class).size());
            assertEquals(1, context.getBeansOfType(GlobalRequestLimiter.class).size());
        }
    }

    @Test
    void retriesAreBoundedAndRetryCounterTracksEachRetry() {
        RestClient.Builder builder = RestClient.builder();
        MockRestServiceServer server = MockRestServiceServer.bindTo(builder).build();
        server.expect(requestTo(URI_A)).andExpect(method(HttpMethod.GET)).andRespond(withStatus(HttpStatus.SERVICE_UNAVAILABLE));
        server.expect(requestTo(URI_A)).andExpect(method(HttpMethod.GET)).andRespond(withStatus(HttpStatus.SERVICE_UNAVAILABLE));
        server.expect(requestTo(URI_A)).andExpect(method(HttpMethod.GET)).andRespond(withStatus(HttpStatus.SERVICE_UNAVAILABLE));
        SimpleMeterRegistry meters = new SimpleMeterRegistry();
        CatalogHttpClient client = client(builder, new GlobalRequestLimiter(1, Duration.ZERO), meters,
                List.of(Duration.ZERO), duration -> { });

        CatalogHttpException failure = assertThrows(CatalogHttpException.class, () -> client.get(URI_A));

        assertEquals(503, failure.statusCode());
        assertEquals(3.0, meters.counter("scraping.http.responses", "status", "503").count());
        assertEquals(2.0, meters.counter("scraping.http.retries").count());
        server.verify();
    }

    @Test
    void honorsRetryAfterDeltaSeconds() {
        RestClient.Builder builder = RestClient.builder();
        MockRestServiceServer server = MockRestServiceServer.bindTo(builder).build();
        server.expect(requestTo(URI_A)).andRespond(request -> withStatus(HttpStatus.TOO_MANY_REQUESTS)
                .header(HttpHeaders.RETRY_AFTER, "7").createResponse(request));
        server.expect(requestTo(URI_A)).andRespond(withSuccess("ok", MediaType.TEXT_PLAIN));
        List<Duration> sleeps = new ArrayList<>();
        CatalogHttpClient client = client(builder, new GlobalRequestLimiter(1, Duration.ZERO), new SimpleMeterRegistry(),
                List.of(Duration.ZERO), sleeps::add);

        assertEquals(200, client.get(URI_A).statusCode());
        assertEquals(List.of(Duration.ofSeconds(7)), sleeps);
        server.verify();
    }

    @Test
    void honorsRetryAfterHttpDate() {
        RestClient.Builder builder = RestClient.builder();
        MockRestServiceServer server = MockRestServiceServer.bindTo(builder).build();
        String retryAt = DateTimeFormatter.RFC_1123_DATE_TIME.format(Instant.now().plusSeconds(60).atZone(ZoneOffset.UTC));
        server.expect(requestTo(URI_A)).andRespond(request -> withStatus(HttpStatus.TOO_MANY_REQUESTS)
                .header(HttpHeaders.RETRY_AFTER, retryAt).createResponse(request));
        server.expect(requestTo(URI_A)).andRespond(withSuccess("ok", MediaType.TEXT_PLAIN));
        List<Duration> sleeps = new ArrayList<>();
        CatalogHttpClient client = client(builder, new GlobalRequestLimiter(1, Duration.ZERO), new SimpleMeterRegistry(),
                List.of(Duration.ZERO), sleeps::add);

        assertEquals(200, client.get(URI_A).statusCode());
        assertEquals(1, sleeps.size());
        assertTrue(sleeps.get(0).compareTo(Duration.ofSeconds(58)) >= 0);
        assertTrue(sleeps.get(0).compareTo(Duration.ofSeconds(60)) <= 0);
        server.verify();
    }

    @Test
    void antiBotResponsesStopWithoutRetry() {
        RestClient.Builder builder = RestClient.builder();
        MockRestServiceServer server = MockRestServiceServer.bindTo(builder).build();
        server.expect(requestTo(URI_A)).andRespond(withStatus(HttpStatus.FORBIDDEN).body("captcha required"));
        SimpleMeterRegistry meters = new SimpleMeterRegistry();
        CatalogHttpClient client = client(builder, new GlobalRequestLimiter(1, Duration.ZERO), meters,
                List.of(Duration.ZERO), duration -> { });

        assertThrows(CatalogAccessBlockedException.class, () -> client.get(URI_A));
        assertEquals(0.0, meters.counter("scraping.http.retries").count());
        server.verify();
    }

    @Test
    void retriesAndSecondConsumerShareOneAggregateRequestInterval() {
        RestClient.Builder builder = RestClient.builder();
        MockRestServiceServer server = MockRestServiceServer.bindTo(builder).build();
        List<Long> starts = new CopyOnWriteArrayList<>();
        RequestMatcher clock = request -> starts.add(System.nanoTime());
        server.expect(requestTo(URI_A)).andExpect(clock).andRespond(withStatus(HttpStatus.SERVICE_UNAVAILABLE));
        server.expect(requestTo(URI_A)).andExpect(clock).andRespond(withSuccess("ok", MediaType.TEXT_PLAIN));
        server.expect(requestTo(URI_B)).andExpect(clock).andRespond(withSuccess("ok", MediaType.TEXT_PLAIN));
        SimpleMeterRegistry meters = new SimpleMeterRegistry();
        GlobalRequestLimiter sharedLimiter = new GlobalRequestLimiter(1, Duration.ofMillis(300));
        CatalogHttpClient discoveryConsumer = client(builder, sharedLimiter, meters, List.of(Duration.ZERO), duration -> { });
        CatalogHttpClient detailConsumer = client(builder, sharedLimiter, meters, List.of(Duration.ZERO), duration -> { });

        assertEquals(200, discoveryConsumer.get(URI_A).statusCode());
        assertEquals(200, detailConsumer.get(URI_B).statusCode());

        assertEquals(3, starts.size());
        for (int i = 1; i < starts.size(); i++) {
            assertTrue(Duration.ofNanos(starts.get(i) - starts.get(i - 1)).compareTo(Duration.ofMillis(250)) >= 0,
                    "all physical requests, including retry attempts, share the limiter");
        }
        server.verify();
    }

    private CatalogHttpClient client(RestClient.Builder builder, GlobalRequestLimiter limiter, SimpleMeterRegistry meters,
            List<Duration> retryDelays, CatalogHttpClient.RetrySleeper sleeper) {
        ScrapingProperties.Http http = new ScrapingProperties.Http("test", Duration.ofSeconds(1), Duration.ofSeconds(1),
                200, Duration.ofMillis(10), 1, 2, retryDelays);
        ScrapingProperties properties = new ScrapingProperties(http, null, null, null);
        return new CatalogHttpClient(builder.build(), limiter, properties, meters, sleeper);
    }
}
