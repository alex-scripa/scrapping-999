package com.project.scrapping999.config;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Duration;
import java.util.List;
import org.junit.jupiter.api.Test;

class ScrapingHttpRateConfigTest {
    @Test
    void enforcesTheStricterOfRequestsPerMinuteAndMinimumInterval() {
        var approved = new ScrapingProperties.Http("ua", Duration.ofSeconds(1), Duration.ofSeconds(1),
                200, Duration.ofMillis(10), 1, 3, List.of());
        var conservative = new ScrapingProperties.Http("ua", Duration.ofSeconds(1), Duration.ofSeconds(1),
                100, Duration.ofMillis(600), 1, 3, List.of());

        assertEquals(Duration.ofMillis(300), approved.effectiveMinimumRequestInterval());
        assertEquals(Duration.ofMillis(600), conservative.effectiveMinimumRequestInterval());
    }
}
