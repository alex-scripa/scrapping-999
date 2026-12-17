package com.project.scrapping999.model;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

class ModelOpsControllerTest {

    @Test
    void rejectionsKeepTheirReasonForThePage() {
        var controller = new ModelOpsController(null);
        var response = controller.rejected(
                new ResponseStatusException(HttpStatus.CONFLICT, "Уже есть запуск в очереди или в работе"));

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CONFLICT);
        assertThat(response.getBody().message()).isEqualTo("Уже есть запуск в очереди или в работе");
        assertThat(response.getBody().code()).isEqualTo("CONFLICT");
    }
}
