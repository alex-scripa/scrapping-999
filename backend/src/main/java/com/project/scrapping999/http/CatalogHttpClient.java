package com.project.scrapping999.http;

import com.project.scrapping999.config.ScrapingProperties;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import java.net.URI;
import java.time.Duration;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.Locale;
import java.util.concurrent.ThreadLocalRandom;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.HttpHeaders;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.stereotype.Component;

@Component
public class CatalogHttpClient {

    private final RestClient restClient;
    private final GlobalRequestLimiter rateLimiter;
    private final ScrapingProperties.Http properties;
    private final MeterRegistry meterRegistry;
    private final RetrySleeper retrySleeper;

    @Autowired
    public CatalogHttpClient(
            RestClient catalogRestClient,
            GlobalRequestLimiter globalRequestLimiter,
            ScrapingProperties properties,
            MeterRegistry meterRegistry) {
        this(catalogRestClient, globalRequestLimiter, properties, meterRegistry, Thread::sleep);
    }

    CatalogHttpClient(
            RestClient catalogRestClient,
            GlobalRequestLimiter globalRequestLimiter,
            ScrapingProperties properties,
            MeterRegistry meterRegistry,
            RetrySleeper retrySleeper) {
        this.restClient = catalogRestClient;
        this.rateLimiter = globalRequestLimiter;
        this.properties = properties.http();
        this.meterRegistry = meterRegistry;
        this.retrySleeper = retrySleeper;
    }

    public CatalogHttpResponse get(URI uri) {
        return execute(uri, null);
    }

    public CatalogHttpResponse postJson(URI uri, String body) {
        return execute(uri, body);
    }

    private CatalogHttpResponse execute(URI uri, String requestBody) {
        int retriesUsed = 0;
        while (true) {
            try (GlobalRequestLimiter.Permit ignored = rateLimiter.acquire()) {
                CatalogHttpResponse response = (requestBody == null
                        ? restClient.get().uri(uri)
                        : restClient.post().uri(uri).contentType(org.springframework.http.MediaType.APPLICATION_JSON).body(requestBody))
                        .exchange((request, clientResponse) ->
                        new CatalogHttpResponse(
                                clientResponse.getStatusCode().value(),
                                HttpHeaders.readOnlyHttpHeaders(clientResponse.getHeaders()),
                                new String(clientResponse.getBody().readAllBytes())));
                recordStatus(response.statusCode());
                rejectBlockedResponse(uri, response);
                if (!isRetryable(response.statusCode())) {
                    if (response.statusCode() >= 400) {
                        throw new CatalogHttpException(uri, response.statusCode());
                    }
                    return response;
                }
                if (retriesUsed == properties.maximumRetryAttempts()) {
                    throw new CatalogHttpException(uri, response.statusCode());
                }
                sleepBeforeRetry(retriesUsed++, response.headers().getFirst(HttpHeaders.RETRY_AFTER));
            } catch (ResourceAccessException exception) {
                if (retriesUsed == properties.maximumRetryAttempts()) {
                    throw exception;
                }
                sleepBeforeRetry(retriesUsed++, null);
            }
        }
    }

    private void rejectBlockedResponse(URI uri, CatalogHttpResponse response) {
        String body = response.body().toLowerCase(Locale.ROOT);
        if (response.statusCode() == 401 || response.statusCode() == 403 || body.contains("captcha") || body.contains("anti-bot")) {
            throw new CatalogAccessBlockedException(uri, "HTTP " + response.statusCode());
        }
    }

    private boolean isRetryable(int statusCode) {
        return statusCode == 429 || statusCode == 500 || statusCode == 502 || statusCode == 503 || statusCode == 504;
    }

    private void recordStatus(int statusCode) {
        Counter.builder("scraping.http.responses")
                .tag("status", Integer.toString(statusCode))
                .register(meterRegistry)
                .increment();
    }

    private void sleepBeforeRetry(int retryNumber, String retryAfter) {
        Counter.builder("scraping.http.retries").register(meterRegistry).increment();
        Duration delay = retryAfterDelay(retryAfter);
        if (delay == null) {
            Duration configuredDelay = properties.retryDelays().get(Math.min(retryNumber, properties.retryDelays().size() - 1));
            double multiplier = ThreadLocalRandom.current().nextDouble(0.8, 1.2);
            delay = Duration.ofMillis((long) (configuredDelay.toMillis() * multiplier));
        }
        try {
            retrySleeper.sleep(delay);
        } catch (InterruptedException exception) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Interrupted while waiting to retry HTTP request", exception);
        }
    }

    @FunctionalInterface
    interface RetrySleeper {
        void sleep(Duration duration) throws InterruptedException;
    }

    private Duration retryAfterDelay(String retryAfter) {
        if (retryAfter == null || retryAfter.isBlank()) {
            return null;
        }
        try {
            return Duration.ofSeconds(Long.parseLong(retryAfter));
        } catch (NumberFormatException ignored) {
            try {
                Duration delay = Duration.between(java.time.Instant.now(),
                        ZonedDateTime.parse(retryAfter, DateTimeFormatter.RFC_1123_DATE_TIME).toInstant());
                return delay.isNegative() ? Duration.ZERO : delay;
            } catch (DateTimeParseException ignoredAgain) {
                return null;
            }
        }
    }
}
