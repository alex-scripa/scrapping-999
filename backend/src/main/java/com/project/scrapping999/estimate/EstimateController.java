package com.project.scrapping999.estimate;

import com.project.scrapping999.api.ApiExceptionHandler.ApiError;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/v1/estimate")
@Tag(name = "Price estimate", description = "Оценка цены предложения активной моделью и сравнение с похожими рядом")
public class EstimateController {
    private final EstimateService estimates;

    private final PriceAssessmentService assessments;

    public EstimateController(EstimateService estimates, PriceAssessmentService assessments) {
        this.assessments = assessments;
        this.estimates = estimates;
    }

    @GetMapping("/by-url")
    @Operation(summary = "Проверить цену объявления по ссылке 999.md или номеру")
    public EstimateService.Result byUrl(@RequestParam String url) {
        return estimates.byUrl(url);
    }

    @PostMapping
    @Operation(summary = "Оценить объект по параметрам, введённым вручную")
    public EstimateService.Result manual(@RequestBody EstimateService.ManualRequest request) {
        return estimates.manual(request);
    }

    @GetMapping("/bargains")
    @Operation(summary = "Активные объявления заметно ниже оценки модели (сортировка на сервере: diff, asking, estimate, area, share, firstSeen, district)")
    public PriceAssessmentService.BargainPage bargains(@RequestParam(required = false) String segment,
                                                       @RequestParam(required = false) String level,
                                                       @RequestParam(defaultValue = "diff") String sort,
                                                       @RequestParam(defaultValue = "asc") String direction,
                                                       @RequestParam(defaultValue = "0") int page,
                                                       @RequestParam(defaultValue = "25") int size) {
        return assessments.bargains(segment, level, sort, direction, page, size);
    }

    @GetMapping("/options")
    @Operation(summary = "Сегменты, места с координатами и значения для формы ручного ввода")
    public EstimateService.Options options(@RequestParam(required = false) String segment) {
        return estimates.options(segment);
    }

    @ExceptionHandler(ResponseStatusException.class)
    public ResponseEntity<ApiError> rejected(ResponseStatusException exception) {
        HttpStatus status = HttpStatus.valueOf(exception.getStatusCode().value());
        return ResponseEntity.status(status).body(new ApiError(status.name(), exception.getReason()));
    }
}
