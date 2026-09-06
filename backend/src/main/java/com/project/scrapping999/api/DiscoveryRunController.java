package com.project.scrapping999.api;

import com.project.scrapping999.scraping.ScrapingJobService;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/v1/discovery-runs")
@Tag(name = "Discovery", description = "Асинхронный поиск карточек и прямых ссылок 999.md")
public class DiscoveryRunController {
    private final ScrapingJobService jobs;
    public DiscoveryRunController(ScrapingJobService jobs) { this.jobs = jobs; }

    @PostMapping
    @ResponseStatus(HttpStatus.ACCEPTED)
    @Operation(summary = "Запустить discovery и сразу получить runId")
    public ScrapingJobService.JobRef start() { return jobs.startDiscovery(); }

    @GetMapping("/{runId}")
    @Operation(summary = "Получить текущий прогресс discovery")
    public Map<String, Object> status(@PathVariable UUID runId) { return jobs.get(runId); }

    @GetMapping("/{runId}/events")
    @Operation(summary = "Получить события discovery после указанного eventId")
    public List<Map<String, Object>> events(@PathVariable UUID runId, @RequestParam(defaultValue = "0") long afterId,
                                            @RequestParam(defaultValue = "100") int limit) { return jobs.events(runId, afterId, limit); }

    @PostMapping("/{runId}/cancel")
    @Operation(summary = "Запросить остановку discovery на границе текущего batch")
    public Map<String, Object> cancel(@PathVariable UUID runId) { return jobs.cancel(runId); }
}
