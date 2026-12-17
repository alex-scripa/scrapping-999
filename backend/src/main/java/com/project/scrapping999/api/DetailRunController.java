package com.project.scrapping999.api;

import com.project.scrapping999.scraping.ScrapingJobService;
import com.project.scrapping999.detail.DetailQueueControlService;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/v1/detail-runs")
@Tag(name = "Detail processing", description = "Асинхронный разбор страниц, sale/rent и история цен")
public class DetailRunController {
    private final ScrapingJobService jobs;
    private final DetailQueueControlService queueControl;
    public DetailRunController(ScrapingJobService jobs, DetailQueueControlService queueControl) {
        this.jobs = jobs;
        this.queueControl = queueControl;
    }

    @PostMapping("/requeue-skipped")
    @Operation(summary = "Повторно поставить пропущенные объявления для проверки поддерживаемых типов")
    public Map<String, Object> requeueSkipped(
            @RequestParam(defaultValue = "100000") int limit,
            @RequestParam(required = false) String propertyCategory) {
        int count = queueControl.requeueSkipped(limit, propertyCategory);
        return Map.of("requeued", count, "propertyCategory", propertyCategory == null ? "ALL" : propertyCategory.toUpperCase());
    }

    @PostMapping
    @ResponseStatus(HttpStatus.ACCEPTED)
    @Operation(summary = "Запустить обработку очереди объявлений")
    public ScrapingJobService.JobRef start(@RequestParam(defaultValue = "400") int limit) { return jobs.startDetail(limit); }

    @PostMapping("/all")
    @ResponseStatus(HttpStatus.ACCEPTED)
    @Operation(summary = "Запустить обработку всех ожидающих объявлений")
    public ScrapingJobService.JobRef startAll() { return jobs.startDetailAll(); }

    @PostMapping("/refresh")
    @ResponseStatus(HttpStatus.ACCEPTED)
    @Operation(summary = "Повторно проверить старые обработанные объявления, не стирая историю цен")
    public ScrapingJobService.JobRef refresh(@RequestParam(defaultValue = "400") int limit,
                                             @RequestParam(defaultValue = "24") int minimumAgeHours) {
        return jobs.startRefresh(limit, minimumAgeHours);
    }

    @PostMapping("/review-errors")
    @ResponseStatus(HttpStatus.ACCEPTED)
    @Operation(summary = "Однократно повторно проверить RETRY и FAILED после исправления парсера")
    public ScrapingJobService.JobRef reviewErrors(@RequestParam(defaultValue = "400") int limit) {
        return jobs.startErrorReview(limit);
    }

    @GetMapping("/{runId}")
    @Operation(summary = "Получить текущий прогресс detail processing")
    public Map<String, Object> status(@PathVariable UUID runId) { return jobs.get(runId); }

    @GetMapping("/{runId}/events")
    @Operation(summary = "Получить события detail processing")
    public List<Map<String, Object>> events(@PathVariable UUID runId, @RequestParam(defaultValue = "0") long afterId,
                                            @RequestParam(defaultValue = "100") int limit) { return jobs.events(runId, afterId, limit); }

    @PostMapping("/{runId}/cancel")
    @Operation(summary = "Запросить остановку detail processing")
    public Map<String, Object> cancel(@PathVariable UUID runId) { return jobs.cancel(runId); }
}
