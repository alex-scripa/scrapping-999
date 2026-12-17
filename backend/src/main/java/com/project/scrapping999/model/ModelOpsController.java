package com.project.scrapping999.model;

import com.project.scrapping999.api.ApiExceptionHandler.ApiError;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/v1/model")
@Tag(name = "Model operations", description = "Мониторинг модели цены P-02 и переобучение")
public class ModelOpsController {
    private final ModelOpsService ops;

    public ModelOpsController(ModelOpsService ops) {
        this.ops = ops;
    }

    public record RunRequest(String kind, String modelKey) { }

    /** The reason ("a run is already queued", …) is what the page shows; Spring drops it from the default body. */
    @ExceptionHandler(ResponseStatusException.class)
    public ResponseEntity<ApiError> rejected(ResponseStatusException exception) {
        HttpStatus status = HttpStatus.valueOf(exception.getStatusCode().value());
        return ResponseEntity.status(status).body(new ApiError(status.name(), exception.getReason()));
    }

    @GetMapping("/overview")
    @Operation(summary = "Активная модель, новые данные с её обучения, очередь, воркеры и история запусков")
    public ModelOpsService.Overview overview(@RequestParam(name = "model", required = false) String model) {
        return ops.overview(model);
    }

    @GetMapping("/runs/{id}")
    @Operation(summary = "Запуск с хвостом лога")
    public ModelOpsService.Run run(@PathVariable long id) {
        return ops.run(id);
    }

    @PostMapping("/runs")
    @ResponseStatus(HttpStatus.CREATED)
    @Operation(summary = "Поставить в очередь переобучение (TRAIN) или проверку активной модели на новых данных (EVALUATE)")
    public ModelOpsService.Run request(@RequestBody RunRequest request) {
        return ops.request(request.modelKey(), request.kind(), "MANUAL");
    }

    @PostMapping("/runs/{id}/cancel")
    @Operation(summary = "Отменить запуск, который ещё в очереди")
    public ModelOpsService.Run cancel(@PathVariable long id) {
        return ops.cancel(id);
    }

    @PostMapping("/runs/{id}/promote")
    @Operation(summary = "Сделать обученную модель активной вручную")
    public ModelOpsService.Run promote(@PathVariable long id) {
        return ops.promote(id);
    }

    @PutMapping("/settings")
    @Operation(summary = "Автопереобучение, порог новых объявлений и правила замены модели")
    public ModelOpsService.Settings settings(@RequestBody ModelOpsService.SettingsUpdate update) {
        return ops.updateSettings(update);
    }
}
