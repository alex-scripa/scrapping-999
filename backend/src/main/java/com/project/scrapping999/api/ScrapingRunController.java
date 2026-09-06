package com.project.scrapping999.api;

import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import java.util.List;
import java.util.Map;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/v1/scraping-runs")
@Tag(name = "Запуски", description = "Метрики discovery и detail запусков")
public class ScrapingRunController {
    private final JdbcTemplate jdbc;
    public ScrapingRunController(JdbcTemplate jdbc) { this.jdbc = jdbc; }
    @GetMapping
    @Operation(summary = "Получить последние запуски сбора")
    public List<Map<String, Object>> list() {
        return jdbc.queryForList("SELECT id, run_type, catalog_segment, status, started_at, finished_at, inserted_count, failed_count, http_failure_count FROM scraping_run ORDER BY started_at DESC LIMIT 100");
    }
}
