package com.project.scrapping999.config;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.servlet.config.annotation.CorsRegistry;

class CorsConfigTest {

    /** Exposes the registered mappings, which CorsRegistry keeps protected. */
    private static final class InspectableRegistry extends CorsRegistry {
        Map<String, CorsConfiguration> mappings() {
            return getCorsConfigurations();
        }
    }

    @Test
    void theUiMayUseEveryMethodTheApiExposes() {
        var registry = new InspectableRegistry();
        new CorsConfig("http://localhost:5173").addCorsMappings(registry);
        CorsConfiguration api = registry.mappings().get("/api/**");

        // PUT saves the model retraining settings; without it the browser gets 403 "Invalid CORS request".
        assertThat(api.checkHttpMethod(HttpMethod.PUT)).isNotNull();
        assertThat(api.checkHttpMethod(HttpMethod.POST)).isNotNull();
        // DELETE stops following a listing.
        assertThat(api.checkHttpMethod(HttpMethod.DELETE)).isNotNull();
        assertThat(api.checkHttpMethod(HttpMethod.PATCH)).isNull();
        assertThat(api.checkOrigin("http://localhost:5173")).isEqualTo("http://localhost:5173");
        assertThat(api.checkOrigin("https://evil.example")).isNull();
    }
}
