package com.project.scrapping999.detail;

import static org.assertj.core.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;
import com.project.scrapping999.domain.DiscoveryQueueStatus;
import com.project.scrapping999.scraping.RunCancelledException;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.jdbc.core.JdbcTemplate;

class DetailQueueLeaseServiceTest {
    private final JdbcTemplate jdbc = mock(JdbcTemplate.class);
    private final DetailQueueLeaseService service = new DetailQueueLeaseService(jdbc);
    private final UUID job = UUID.randomUUID();

    @ParameterizedTest
    @ValueSource(strings={"FAILED", "CANCELLED", "CANCELLING", "SUCCESS", "PARTIAL_SUCCESS", "QUEUED"})
    void nonRunningJobCannotClaimOrPersist(String status) {
        when(jdbc.queryForList(anyString(), eq(String.class), eq(job))).thenReturn(List.of(status));
        Runnable write = mock(Runnable.class);
        assertThatThrownBy(() -> service.claim(1, job, "old")).isInstanceOf(RunCancelledException.class);
        assertThatThrownBy(() -> service.complete(1, job, "old", DiscoveryQueueStatus.COMPLETED, null, write))
                .isInstanceOf(RunCancelledException.class);
        verifyNoInteractions(write);
        verify(jdbc, never()).update(anyString(), any(Object[].class));
    }

    @Test
    void lostQueueLeaseCannotWriteEvenIfJobIsRunning() {
        when(jdbc.queryForList(anyString(), eq(String.class), eq(job))).thenReturn(List.of("RUNNING"));
        Runnable write = mock(Runnable.class);
        assertThatThrownBy(() -> service.complete(1, job, "old", DiscoveryQueueStatus.COMPLETED, null, write))
                .isInstanceOf(RunCancelledException.class);
        verifyNoInteractions(write);
        verify(jdbc, never()).update(anyString(), any(Object[].class));
    }

    @Test
    void locksJobThenQueueBeforePersistence() {
        when(jdbc.queryForList(anyString(), eq(String.class), eq(job))).thenReturn(List.of("RUNNING"));
        when(jdbc.queryForList(anyString(), eq(Long.class), eq(1L), eq(job), eq("lease"))).thenReturn(List.of(1L));
        Runnable write = mock(Runnable.class);
        when(jdbc.update(anyString(), any(Object[].class))).thenReturn(1);
        service.complete(1, job, "lease", DiscoveryQueueStatus.COMPLETED, null, write);
        var order = inOrder(jdbc, write);
        order.verify(jdbc).queryForList(contains("scraping_job"), eq(String.class), eq(job));
        order.verify(jdbc).queryForList(contains("FOR UPDATE"), eq(Long.class), eq(1L), eq(job), eq("lease"));
        order.verify(write).run();
        order.verify(jdbc).update(contains("UPDATE listing_discovery_queue"), eq("COMPLETED"), isNull(), eq(0), eq(1L));
    }
}
