package com.project.scrapping999.estimate;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Map;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ResponseStatusException;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.ObjectMapper;

/** HTTP client of the internal price estimation service (scripts/p02_predictor.py). */
@Component
public class PredictorClient {
    private final HttpClient http = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(3)).build();
    private final ObjectMapper json;
    private final URI base;

    public PredictorClient(ObjectMapper json, @Value("${estimate.predictor-url:http://predictor:8091}") String baseUrl) {
        this.json = json;
        this.base = URI.create(baseUrl.endsWith("/") ? baseUrl : baseUrl + "/");
    }

    /** Body: segment, features, listing_id, asking_price_eur. */
    public JsonNode predict(Map<String, Object> body) {
        HttpRequest request = HttpRequest.newBuilder(base.resolve("predict")).timeout(Duration.ofSeconds(20))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(json.writeValueAsString(body))).build();
        HttpResponse<String> response;
        try {
            response = http.send(request, HttpResponse.BodyHandlers.ofString());
        } catch (IOException e) {
            throw unavailable();
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw unavailable();
        }
        JsonNode result = json.readTree(response.body());
        if (response.statusCode() == 200) return result;
        String message = result.path("message").asText("Сервис оценки вернул ошибку");
        HttpStatus status = switch (response.statusCode()) {
            case 400 -> HttpStatus.BAD_REQUEST;
            case 503 -> HttpStatus.SERVICE_UNAVAILABLE;
            default -> HttpStatus.BAD_GATEWAY;
        };
        throw new ResponseStatusException(status, message);
    }

    private static ResponseStatusException unavailable() {
        return new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE,
                "Сервис оценки не запущен. Запустите его: docker compose --profile ml up -d predictor");
    }
}
