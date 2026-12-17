package com.project.scrapping999.notify;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.contains;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.clearInvocations;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@Testcontainers(disabledWithoutDocker = true)
class OperationsWatcherIntegrationTest {
    @Container static final PostgreSQLContainer<?> POSTGRES = new PostgreSQLContainer<>("postgres:17-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
        registry.add("model.retrain.schedule-enabled", () -> "false");
        registry.add("notify.initial-delay", () -> "PT1H");
    }

    @Autowired private JdbcTemplate jdbc;
    @Autowired private OperationsWatcher watcher;
    @MockitoBean private Notifier notifier;

    @Test
    void eachEventIsReportedOnceAndWorkerRecoveryIsReported() {
        watcher.check(); // everything before now is history
        clearInvocations(notifier);

        jdbc.update("INSERT INTO scraping_job (id, run_type, status, started_at, finished_at, error_message) VALUES (?, 'DETAIL', 'FAILED', now(), now(), ?)",
                UUID.randomUUID(), "Connection reset\nstack trace");
        jdbc.update("""
                INSERT INTO model_training_run (model_key, kind, status, trigger, started_at, finished_at, promoted, decision, metrics)
                VALUES ('P02_HOUSE_SALE', 'TRAIN', 'SUCCEEDED', 'MANUAL', now(), now(), true, 'PROMOTED', '{"summary":{"test":{"mae_eur":24567.4}}}')
                """);
        jdbc.update("INSERT INTO model_training_run (model_key, kind, status, trigger, started_at, finished_at, error) VALUES ('P02_APARTMENT_SALE', 'TRAIN', 'FAILED', 'MANUAL', now(), now(), 'catboost crashed')");
        jdbc.update("INSERT INTO model_worker_heartbeat (worker, state, seen_at) VALUES ('trainer-1', 'IDLE', now() - interval '1 hour')");

        watcher.check();
        verify(notifier).send(eq("SCRAPING_FAILED"), contains("DETAIL завершилась ошибкой. Connection reset"));
        verify(notifier).send(eq("MODEL_PROMOTED"), contains("стал активной моделью. MAE на тесте 24567 €"));
        verify(notifier).send(eq("MODEL_RUN_FAILED"), contains("catboost crashed"));
        verify(notifier).send(eq("WORKER_OFFLINE"), contains("trainer-1"));

        clearInvocations(notifier);
        watcher.check();
        verify(notifier, never()).send(anyString(), anyString());

        jdbc.update("UPDATE model_worker_heartbeat SET seen_at = now()");
        watcher.check();
        verify(notifier).send(eq("WORKER_ONLINE"), contains("снова на связи"));
    }

    @Test
    void notifierIsSilentWithoutChannels() {
        assertThat(new Notifier(new tools.jackson.databind.ObjectMapper(), "", "", " ").enabled()).isFalse();
        assertThat(new Notifier(new tools.jackson.databind.ObjectMapper(), "token", "", "").enabled()).isFalse();
        assertThat(new Notifier(new tools.jackson.databind.ObjectMapper(), "token", "42", "").enabled()).isTrue();
    }
}
