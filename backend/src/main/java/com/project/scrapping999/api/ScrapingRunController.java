package com.project.scrapping999.api;

import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import com.project.scrapping999.discovery.DiscoveryObservationService;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/v1/scraping-runs")
@Tag(name = "Запуски", description = "Метрики discovery и detail запусков")
public class ScrapingRunController {
    private final JdbcTemplate jdbc;
    private final DiscoveryObservationService observations;
    public ScrapingRunController(JdbcTemplate jdbc, DiscoveryObservationService observations) {
        this.jdbc = jdbc;
        this.observations = observations;
    }
    @GetMapping
    @Operation(summary = "Получить подробные метрики сегментов Discovery/Detail")
    public List<Map<String, Object>> list(@RequestParam(required = false) String runType,
                                          @RequestParam(required = false) UUID jobId,
                                          @RequestParam(defaultValue = "100") int limit) {
        String normalizedRunType = null;
        if (runType != null && !runType.isBlank()) {
            normalizedRunType = runType.trim().toUpperCase(java.util.Locale.ROOT);
            if (!"DISCOVERY".equals(normalizedRunType) && !"DETAIL".equals(normalizedRunType)) {
                throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "runType must be DISCOVERY or DETAIL");
            }
        }
        StringBuilder sql = new StringBuilder("""
                SELECT id, job_id, run_type, source, catalog_segment, pass_number, discovery_mode, status,
                       started_at, finished_at, discovered_count, listing_cards_observed,
                       unique_ids_observed, duplicate_id_count, inserted_count, rediscovered_count,
                       updated_count, unchanged_count, failed_count, http_failure_count,
                       parsing_failure_count, graphql_error_count, pages_processed, batch_size,
                       final_page_reached, error_information
                  FROM scraping_run
                 WHERE TRUE
                """);
        java.util.List<Object> parameters = new java.util.ArrayList<>();
        if (normalizedRunType != null) {
            sql.append(" AND run_type=?");
            parameters.add(normalizedRunType);
        }
        if (jobId != null) {
            sql.append(" AND job_id=?");
            parameters.add(jobId);
        }
        sql.append(" ORDER BY started_at DESC LIMIT ?");
        parameters.add(Math.max(1, Math.min(500, limit)));
        return jdbc.queryForList(sql.toString(), parameters.toArray());
    }

    @GetMapping("/{runId}/observations")
    @Operation(summary = "Получить список ID, обнаруженных в конкретном Discovery-проходе")
    public DiscoveryObservationService.ObservationPage observations(
            @PathVariable UUID runId,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "50") int size,
            @RequestParam(defaultValue = "pageAsc") String sort) {
        return observations.page(runId, page, size, sort);
    }
}
