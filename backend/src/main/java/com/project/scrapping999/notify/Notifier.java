package com.project.scrapping999.notify;

import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Map;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import tools.jackson.databind.ObjectMapper;

/**
 * Sends short operator messages to Telegram and/or a webhook. Without NOTIFY_* settings it only logs, so nothing
 * leaves the machine unless the owner configures a channel. A failed delivery is logged and never breaks the caller.
 */
@Component
public class Notifier {

    private static final Logger log = LoggerFactory.getLogger(Notifier.class);

    private final HttpClient http = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(5)).build();
    private final ObjectMapper json;
    private final String telegramToken;
    private final String telegramChat;
    private final String webhookUrl;

    public Notifier(ObjectMapper json,
                    @Value("${notify.telegram.token:}") String telegramToken,
                    @Value("${notify.telegram.chat:}") String telegramChat,
                    @Value("${notify.webhook-url:}") String webhookUrl) {
        this.json = json;
        this.telegramToken = telegramToken.strip();
        this.telegramChat = telegramChat.strip();
        this.webhookUrl = webhookUrl.strip();
    }

    public boolean enabled() {
        return telegramEnabled() || !webhookUrl.isEmpty();
    }

    private boolean telegramEnabled() {
        return !telegramToken.isEmpty() && !telegramChat.isEmpty();
    }

    public void send(String kind, String text) {
        log.info("Notification {}: {}", kind, text);
        if (telegramEnabled()) {
            String body = "chat_id=" + encode(telegramChat) + "&disable_web_page_preview=true&text=" + encode(text);
            post("https://api.telegram.org/bot" + telegramToken + "/sendMessage", "application/x-www-form-urlencoded", body, "Telegram");
        }
        if (!webhookUrl.isEmpty()) {
            post(webhookUrl, "application/json", json.writeValueAsString(Map.of("kind", kind, "text", text)), "webhook");
        }
    }

    private void post(String url, String contentType, String body, String channel) {
        try {
            HttpRequest request = HttpRequest.newBuilder(URI.create(url)).timeout(Duration.ofSeconds(10))
                    .header("Content-Type", contentType).POST(HttpRequest.BodyPublishers.ofString(body)).build();
            HttpResponse<Void> response = http.send(request, HttpResponse.BodyHandlers.discarding());
            if (response.statusCode() >= 300) log.warn("Notification via {} answered HTTP {}", channel, response.statusCode());
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        } catch (Exception exception) {
            // The token is part of the Telegram URL, so the exception message is not logged as is.
            log.warn("Notification via {} failed: {}", channel, exception.getClass().getSimpleName());
        }
    }

    private static String encode(String value) {
        return URLEncoder.encode(value, StandardCharsets.UTF_8);
    }
}
