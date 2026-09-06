package com.project.scrapping999.api;

import com.project.scrapping999.property.PropertyFieldValidationService;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/** Read-only validation and explicitly requested raw-to-typed backfill operations. */
@RestController
@RequestMapping("/api/v1/property-listings/field-validation")
@Tag(name = "Property field validation", description = "Проверка typed-полей по сохранённым raw_attributes")
public class PropertyFieldValidationController {
    private final PropertyFieldValidationService validation;

    public PropertyFieldValidationController(PropertyFieldValidationService validation) {
        this.validation = validation;
    }

    @GetMapping
    @Operation(summary = "Проверить typed-поля относительно raw_attributes без изменения БД")
    public PropertyFieldValidationService.ValidationReport validate(
            @RequestParam(defaultValue = "200") int issueLimit) {
        return validation.validate(issueLimit);
    }

    @PostMapping("/backfill")
    @Operation(summary = "Заполнить только пустые typed-поля из raw_attributes")
    public PropertyFieldValidationService.ValidationReport backfill(
            @RequestParam(defaultValue = "200") int issueLimit) {
        return validation.backfill(issueLimit);
    }
}
