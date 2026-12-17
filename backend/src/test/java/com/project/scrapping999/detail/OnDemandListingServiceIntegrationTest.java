package com.project.scrapping999.detail;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import com.project.scrapping999.domain.DiscoveryQueueStatus;
import com.project.scrapping999.domain.ListingDiscoveryQueue;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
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
class OnDemandListingServiceIntegrationTest {
    @Container static final PostgreSQLContainer<?> POSTGRES = new PostgreSQLContainer<>("postgres:17-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
        registry.add("model.retrain.schedule-enabled", () -> "false");
    }

    @Autowired private JdbcTemplate jdbc;
    @Autowired private OnDemandListingService onDemand;
    @MockitoBean private DetailProcessingService detail;

    @Test
    void queuesTheListingAndProcessesItAtOnce() {
        when(detail.processOne(any())).thenReturn(DiscoveryQueueStatus.COMPLETED);

        assertThat(onDemand.fetch("106300001")).isEqualTo(DiscoveryQueueStatus.COMPLETED);

        ArgumentCaptor<ListingDiscoveryQueue> record = ArgumentCaptor.forClass(ListingDiscoveryQueue.class);
        verify(detail).processOne(record.capture());
        assertThat(record.getValue().getCanonicalUrl()).isEqualTo("https://999.md/ru/106300001");
        assertThat(jdbc.queryForObject("SELECT catalog_segment FROM listing_discovery_queue WHERE source_listing_id='106300001'",
                String.class)).isEqualTo("ON_DEMAND");
    }

    @Test
    void anEarlierOutcomeIsRetriedButAJobsRowIsLeftAlone() {
        jdbc.update("""
                INSERT INTO listing_discovery_queue (source, source_listing_id, canonical_url, first_discovered_at,
                    last_discovered_at, status, attempt_count, last_error)
                VALUES ('SOURCE_999_MD', '106300002', 'https://999.md/ru/106300002', now(), now(), 'FAILED', 3, 'old'),
                       ('SOURCE_999_MD', '106300003', 'https://999.md/ru/106300003', now(), now(), 'PROCESSING', 0, NULL)
                """);
        when(detail.processOne(any())).thenReturn(DiscoveryQueueStatus.NOT_FOUND);

        assertThat(onDemand.fetch("106300002")).isEqualTo(DiscoveryQueueStatus.NOT_FOUND);
        assertThat(jdbc.queryForMap("SELECT status, attempt_count, last_error FROM listing_discovery_queue WHERE source_listing_id='106300002'"))
                .containsEntry("status", "PENDING").containsEntry("attempt_count", 0).containsEntry("last_error", null);

        assertThat(onDemand.fetch("106300003")).isEqualTo(DiscoveryQueueStatus.PROCESSING);
        verify(detail, never()).processOne(org.mockito.ArgumentMatchers.argThat(r -> "106300003".equals(r.getSourceListingId())));
    }
}
