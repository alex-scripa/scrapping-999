package com.project.scrapping999.api;

import com.project.scrapping999.property.PropertyFieldValidationService;
import com.project.scrapping999.data.CollectionQualityMetricsService;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/** Read-only data quality projection for the UI. */
@RestController
@RequestMapping("/api/v1/data-quality")
@Tag(name = "Data quality", description = "Сводка качества типизированных полей")
public class DataQualityController {
    private final PropertyFieldValidationService validation;
    private final CollectionQualityMetricsService collectionMetrics;

    public DataQualityController(PropertyFieldValidationService validation,
                                 CollectionQualityMetricsService collectionMetrics) {
        this.validation = validation;
        this.collectionMetrics = collectionMetrics;
    }

    @GetMapping("/summary")
    @Operation(summary = "Проверить пропуски и расхождения typed-полей без изменения БД")
    public PropertyFieldValidationService.ValidationReport summary(
            @RequestParam(defaultValue = "0") int issueLimit) {
        return validation.validate(issueLimit);
    }

    @GetMapping("/collection-metrics")
    @Operation(summary = "Ежедневные метрики discovery/detail, фактических изменений цены и доступности")
    public CollectionQualityMetricsService.CollectionMetrics collectionMetrics(
            @RequestParam(defaultValue = "30") int days) {
        return collectionMetrics.get(days);
    }
}
