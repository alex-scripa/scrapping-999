package com.project.scrapping999.api;

import com.project.scrapping999.scraping.ScrapingJobService;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/v1/scraping-jobs")
@Tag(name = "Scraping jobs", description = "Единый мониторинг discovery/detail запусков")
public class ScrapingJobController {
    private final ScrapingJobService jobs;
    public ScrapingJobController(ScrapingJobService jobs) { this.jobs = jobs; }

    @GetMapping
    @Operation(summary = "Получить последние discovery/detail задания")
    public List<Map<String, Object>> list(@RequestParam(defaultValue = "50") int limit,
                                          @RequestParam(required = false) String runType) {
        return jobs.list(limit, runType);
    }

    @GetMapping("/overview")
    @Operation(summary = "Получить сводку очереди и активных заданий для UI")
    public Map<String, Object> overview() { return jobs.overview(); }

    @GetMapping("/{runId}")
    @Operation(summary = "Получить запуск по runId независимо от фазы")
    public Map<String, Object> status(@PathVariable UUID runId) { return jobs.get(runId); }

    @GetMapping("/{runId}/events")
    @Operation(summary = "Получить журнал событий запуска")
    public List<Map<String, Object>> events(@PathVariable UUID runId, @RequestParam(defaultValue = "0") long afterId,
                                            @RequestParam(defaultValue = "100") int limit) { return jobs.events(runId, afterId, limit); }

    @PostMapping("/{runId}/cancel")
    @Operation(summary = "Отменить запуск")
    public Map<String, Object> cancel(@PathVariable UUID runId) { return jobs.cancel(runId); }
}
