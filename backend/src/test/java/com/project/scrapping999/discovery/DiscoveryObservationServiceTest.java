package com.project.scrapping999.discovery;

import static org.assertj.core.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.web.server.ResponseStatusException;

class DiscoveryObservationServiceTest {
    private final JdbcTemplate jdbc = mock(JdbcTemplate.class);
    private final UUID run = UUID.randomUUID();

    @ParameterizedTest
    @ValueSource(ints = {-1, 0, 1, 30, 365})
    void legacyRetentionValuesCannotDeleteOrHideHistory(int legacyDays) {
        var service = new DiscoveryObservationService(jdbc, legacyDays);
        service.purgeExpiredObservations();
        verifyNoInteractions(jdbc);
        when(jdbc.queryForObject(contains("FROM scraping_run"), eq(Long.class), eq(run))).thenReturn(1L);
        when(jdbc.queryForObject("SELECT count(*) FROM discovery_listing_observation WHERE scraping_run_id=?", Long.class, run))
                .thenReturn(101L);
        when(jdbc.queryForList(anyString(), eq(run), eq(100), eq(100L)))
                .thenReturn(List.of(Map.of("source_listing_id", "historical-row")));

        var page = service.page(run, 1, 500, null);

        assertThat(page.totalElements()).isEqualTo(101);
        assertThat(page.totalPages()).isEqualTo(2);
        assertThat(page.sort()).isEqualTo("pageAsc");
        assertThat(page.size()).isEqualTo(100);
        assertThat(page.items()).hasSize(1);
        verify(jdbc).queryForList(argThat(sql -> sql.contains("WHERE o.scraping_run_id=?")
                && !sql.contains("last_observed_at>=")
                && sql.contains("ORDER BY o.first_page_number ASC")
                && sql.contains("LIMIT ? OFFSET ?")), eq(run), eq(100), eq(100L));
    }

    @Test void purgeIsNotScheduled() throws Exception {
        assertThat(DiscoveryObservationService.class.getMethod("purgeExpiredObservations")
                .getAnnotationsByType(Scheduled.class)).isEmpty();
    }

    @Test void sortAllowlistRejectsInjectedSql() {
        when(jdbc.queryForObject(contains("FROM scraping_run"), eq(Long.class), eq(run))).thenReturn(1L);
        assertThatThrownBy(() -> new DiscoveryObservationService(jdbc, 30)
                .page(run, 0, 10, "titleAsc; DELETE FROM discovery_listing_observation"))
                .isInstanceOf(ResponseStatusException.class).hasMessageContaining("400");
        verify(jdbc, never()).queryForList(anyString(), any(Object[].class));
    }
}
