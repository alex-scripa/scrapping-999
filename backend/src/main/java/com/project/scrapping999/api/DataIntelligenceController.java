package com.project.scrapping999.api;

import com.project.scrapping999.data.DataIntelligenceQueryService;
import com.project.scrapping999.data.DataIntelligenceService;
import com.project.scrapping999.data.DatasetProfileService;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import java.util.List;
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/v1/data-intelligence")
@Tag(name = "Data intelligence", description = "Снимки, признаки, дубликаты, география и паспорта датасета")
public class DataIntelligenceController {
    private final DataIntelligenceService intelligence;
    private final DataIntelligenceQueryService queries;
    private final DatasetProfileService profiles;

    public DataIntelligenceController(DataIntelligenceService intelligence, DataIntelligenceQueryService queries,
                                      DatasetProfileService profiles) {
        this.intelligence = intelligence;
        this.queries = queries;
        this.profiles = profiles;
    }

    @GetMapping("/overview")
    @Operation(summary = "Сводка производных слоёв данных")
    public DataIntelligenceQueryService.IntelligenceOverview overview() { return queries.overview(); }

    @PostMapping("/rebuild")
    @Operation(summary = "Идемпотентно пересчитать снимки, признаки, географию, дубликаты и паспорт")
    public DataIntelligenceService.RebuildResult rebuild() { return intelligence.rebuild(); }

    @GetMapping("/duplicate-groups")
    @Operation(summary = "Получить наиболее крупные группы возможных дубликатов")
    public List<Map<String, Object>> duplicateGroups(@RequestParam(defaultValue = "50") int limit) {
        return queries.duplicateGroups(limit);
    }

    @PostMapping("/dataset-profiles")
    @Operation(summary = "Сформировать новый паспорт основной ML-выборки")
    public DatasetProfileService.DatasetProfile generateProfile() { return profiles.generate(); }

    @GetMapping("/dataset-profiles")
    @Operation(summary = "История паспортов датасета")
    public List<DatasetProfileService.DatasetProfile> profiles(@RequestParam(defaultValue = "20") int limit) {
        return profiles.list(limit);
    }

    @GetMapping("/dataset-profiles/latest")
    @Operation(summary = "Последний паспорт датасета")
    public DatasetProfileService.DatasetProfile latestProfile() { return profiles.latest(); }
}
