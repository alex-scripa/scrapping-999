package com.project.scrapping999.api;

import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import java.math.BigDecimal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/v1/eda")
@Tag(name = "Exploratory data analysis", description = "Агрегаты и выборки для исследовательского анализа недвижимости")
public class EdaController {
    private final EdaQueryService eda;
    private final FeatureAssociationService associations;

    public EdaController(EdaQueryService eda, FeatureAssociationService associations) {
        this.eda = eda;
        this.associations = associations;
    }

    @GetMapping("/overview")
    @Operation(summary = "Получить единый EDA-срез с описательной статистикой, распределениями и выбросами")
    public EdaQueryService.EdaOverview overview(
            @RequestParam(required = false) String propertyType,
            @RequestParam(required = false) String offerType,
            @RequestParam(required = false) String region,
            @RequestParam(required = false) String city,
            @RequestParam(defaultValue = "true") Boolean isActive,
            @RequestParam(defaultValue = "true") Boolean cleanDataset,
            @RequestParam(defaultValue = "5") BigDecimal minimumAreaM2,
            @RequestParam(defaultValue = "5000") BigDecimal maximumAreaM2) {
        return eda.overview(new EdaQueryService.EdaCriteria(propertyType, offerType, region, city, isActive,
                cleanDataset, minimumAreaM2, maximumAreaM2));
    }

    @GetMapping("/associations")
    @Operation(summary = "Получить Pearson, Spearman, Cramér’s V и связь признаков с ценой за м²")
    public FeatureAssociationService.AssociationOverview associations(
            @RequestParam(required = false) String propertyType,
            @RequestParam(required = false) String offerType,
            @RequestParam(required = false) String region,
            @RequestParam(required = false) String city,
            @RequestParam(defaultValue = "true") Boolean isActive,
            @RequestParam(defaultValue = "true") Boolean cleanDataset,
            @RequestParam(defaultValue = "5") BigDecimal minimumAreaM2,
            @RequestParam(defaultValue = "5000") BigDecimal maximumAreaM2) {
        return associations.associations(new FeatureAssociationService.AssociationCriteria(propertyType,
                offerType, region, city, isActive, cleanDataset, minimumAreaM2, maximumAreaM2));
    }
}
