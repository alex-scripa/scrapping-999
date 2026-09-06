package com.project.scrapping999.discovery;

import static org.assertj.core.api.Assertions.assertThat;

import com.project.scrapping999.domain.DiscoveryQueueStatus;
import com.project.scrapping999.domain.ListingDiscoveryQueue;
import com.project.scrapping999.domain.ListingSource;
import com.project.scrapping999.domain.OfferType;
import com.project.scrapping999.domain.PropertyCategory;
import java.math.BigDecimal;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@Testcontainers(disabledWithoutDocker = true)
class DiscoveryQueueRepositoryIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> POSTGRES = new PostgreSQLContainer<>("postgres:17-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
    }

    @Autowired
    private DiscoveryUpsertService upsertService;

    @Autowired
    private ListingDiscoveryQueueRepository repository;

    @Autowired
    private JdbcTemplate jdbcTemplate;

    @BeforeEach
    void clearQueue() {
        repository.deleteAll();
    }

    @Test
    void repeatedDiscoveryUpdatesTheSameQueueRecord() {
        upsertService.upsert(command("First title", "100000.00"));
        ListingDiscoveryQueue first = findListing();

        upsertService.upsert(command("Updated title", "101500.00"));
        ListingDiscoveryQueue updated = findListing();

        assertThat(repository.count()).isEqualTo(1);
        assertThat(updated.getId()).isEqualTo(first.getId());
        assertThat(updated.getPreviewTitle()).isEqualTo("Updated title");
        assertThat(updated.getPreviewPrice()).isEqualByComparingTo("101500.00");
        assertThat(updated.getStatus()).isEqualTo(DiscoveryQueueStatus.PENDING);
        assertThat(updated.getLastDiscoveredAt()).isAfterOrEqualTo(first.getFirstDiscoveredAt());
    }

    @Test
    void rediscoveryDoesNotResetCompletedRecordToPending() {
        upsertService.upsert(command("Initial title", "100000.00"));
        jdbcTemplate.update(
                "UPDATE listing_discovery_queue SET status = ? WHERE source = ? AND source_listing_id = ?",
                DiscoveryQueueStatus.COMPLETED.name(), ListingSource.SOURCE_999_MD.name(), "12345");

        upsertService.upsert(command("Updated preview", "101500.00"));
        ListingDiscoveryQueue rediscovered = findListing();

        assertThat(rediscovered.getStatus()).isEqualTo(DiscoveryQueueStatus.COMPLETED);
        assertThat(rediscovered.getPreviewTitle()).isEqualTo("Updated preview");
    }

    private ListingDiscoveryQueue findListing() {
        return repository.findBySourceAndSourceListingId(ListingSource.SOURCE_999_MD, "12345")
                .orElseThrow();
    }

    private DiscoveryUpsertCommand command(String title, String price) {
        return new DiscoveryUpsertCommand(
                ListingSource.SOURCE_999_MD,
                "12345",
                "https://999.md/listing/12345",
                title,
                new BigDecimal(price),
                "eur",
                PropertyCategory.APARTMENT,
                OfferType.SALE,
                "apartments-sale");
    }
}
