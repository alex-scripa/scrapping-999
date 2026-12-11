package com.project.scrapping999.api;

import com.project.scrapping999.data.DataIntelligenceQueryService;
import com.project.scrapping999.data.DataIntelligenceService;
import com.project.scrapping999.data.DatasetProfileService;
import com.project.scrapping999.data.GeoModelFeatureService;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import java.util.List;
import java.util.Map;
import org.springframework.web.bind.annotation.PathVariable;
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
    private final GeoModelFeatureService geoModelFeatures;

    public DataIntelligenceController(DataIntelligenceService intelligence, DataIntelligenceQueryService queries,
                                      DatasetProfileService profiles, GeoModelFeatureService geoModelFeatures) {
        this.intelligence = intelligence;
        this.queries = queries;
        this.profiles = profiles;
        this.geoModelFeatures = geoModelFeatures;
    }

    @GetMapping("/overview")
    @Operation(summary = "Сводка производных слоёв данных")
    public DataIntelligenceQueryService.IntelligenceOverview overview() { return queries.overview(); }

    @PostMapping("/rebuild")
    @Operation(summary = "Идемпотентно пересчитать снимки, признаки, географию, дубликаты и паспорт")
    public DataIntelligenceService.RebuildResult rebuild() { return intelligence.rebuild(); }

    @PostMapping("/geo-model-features/rebuild")
    @Operation(summary = "Пересчитать исторические цены соседей и признаки инфраструктуры из локальной OSM-выгрузки")
    public GeoModelFeatureService.RebuildResult rebuildGeoModelFeatures() { return geoModelFeatures.rebuild(); }

    @GetMapping("/geo-model-features/overview")
    @Operation(summary = "Проверить покрытие геопризнаков и версию локальной OSM-выгрузки")
    public Map<String, Object> geoModelFeaturesOverview() { return geoModelFeatures.overview(); }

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

    @GetMapping("/dataset-profiles/{profileId}/examples")
    @Operation(summary = "Получить зафиксированные примеры ML-выборки с сортировкой и пагинацией на сервере")
    public DatasetProfileService.DatasetExamplesPage profileExamples(
            @PathVariable long profileId,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "50") int size,
            @RequestParam(defaultValue = "observedAt") String sort,
            @RequestParam(defaultValue = "desc") String direction) {
        return profiles.examples(profileId, page, size, sort, direction);
    }
}
