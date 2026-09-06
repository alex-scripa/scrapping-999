package com.project.scrapping999.api;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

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
class EdaQueryServiceIntegrationTest {
    @Container static final PostgreSQLContainer<?> POSTGRES = new PostgreSQLContainer<>("postgres:17-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
    }

    @Autowired private JdbcTemplate jdbc;
    @Autowired private EdaQueryService eda;

    @BeforeEach
    void setUp() {
        jdbc.update("DELETE FROM property_listing");
        insert("1", "APARTMENT", "SALE", "1000000", "50", true, "Кишинёв мун.", "Кишинёв");
        insert("2", "APARTMENT", "SALE", "2000000", "100", true, "Кишинёв мун.", "Кишинёв");
        insert("3", "HOUSE", "SALE", "3000000", "150", true, "Оргеев", "Оргеев");
        insert("4", "APARTMENT", "RENT_MONTHLY", "10000", "40", false, "Бельцы мун.", "Бельцы");
        insert("5", "APARTMENT", "SALE", "500000", "1", true, "Кишинёв мун.", "Кишинёв");
    }

    @Test
    void buildsConsistentActiveDatasetWithHistogramsAndCompleteness() {
        var result = eda.overview(criteria(null, null, true));

        assertThat(result.summary().totalListings()).isEqualTo(3);
        assertThat(result.cleaning().sourceListings()).isEqualTo(4);
        assertThat(result.cleaning().excludedListings()).isEqualTo(1);
        assertThat(result.cleaning().reasons()).filteredOn(reason -> reason.code().equals("AREA_BELOW_MINIMUM"))
                .singleElement().satisfies(reason -> assertThat(reason.count()).isEqualTo(1));
        assertThat(result.summary().medianPriceMdl()).isEqualByComparingTo(new BigDecimal("2000000"));
        assertThat(result.priceHistogram()).hasSize(12);
        assertThat(result.areaHistogram()).hasSize(12);
        // The scatter projection intentionally excludes observations above P99.
        assertThat(result.scatter()).hasSize(2);
        assertThat(result.byPropertyType()).extracting(EdaQueryService.GroupStatistics::key)
                .containsExactly("APARTMENT", "HOUSE");
        assertThat(result.completeness()).filteredOn(field -> field.field().equals("total_area_m2"))
                .singleElement().satisfies(field -> assertThat(field.coveragePercent()).isEqualByComparingTo("100.0"));
        assertThat(result.timeSeries()).singleElement().satisfies(point -> assertThat(point.newListings()).isEqualTo(3));
        assertThat(result.correlations().features()).hasSize(9);
    }

    @Test
    void appliesPropertyAndOfferFiltersToEveryAggregate() {
        var result = eda.overview(criteria("APARTMENT", "SALE", true));

        assertThat(result.summary().totalListings()).isEqualTo(2);
        assertThat(result.scatter()).allMatch(point -> point.propertyType().equals("APARTMENT") && point.offerType().equals("SALE"));
        assertThat(result.byPropertyType()).singleElement().satisfies(group -> {
            assertThat(group.key()).isEqualTo("APARTMENT");
            assertThat(group.count()).isEqualTo(2);
        });
    }

    @Test
    void canDisableCleaningWithoutDeletingSuspiciousListings() {
        var result = eda.overview(criteria(null, null, false));

        assertThat(result.cleaning().applied()).isFalse();
        assertThat(result.cleaning().excludedListings()).isZero();
        assertThat(result.summary().totalListings()).isEqualTo(4);
        assertThat(jdbc.queryForObject("SELECT count(*) FROM property_listing", Long.class)).isEqualTo(5);
    }

    @Test
    void rejectsInvalidCleaningRange() {
        var criteria = new EdaQueryService.EdaCriteria(null, "SALE", null, null, true,
                true, new BigDecimal("5000"), new BigDecimal("5"));

        assertThatThrownBy(() -> eda.overview(criteria))
                .isInstanceOf(IllegalArgumentException.class)
                .hasMessageContaining("Максимальная площадь");
    }

    private EdaQueryService.EdaCriteria criteria(String propertyType, String offerType, boolean cleanDataset) {
        return new EdaQueryService.EdaCriteria(propertyType, offerType, null, null, true,
                cleanDataset, new BigDecimal("5"), new BigDecimal("5000"));
    }

    private void insert(String sourceId, String propertyType, String offerType, String price, String area,
                        boolean active, String region, String city) {
        jdbc.update("""
                INSERT INTO property_listing (
                    source, source_listing_id, canonical_url, property_type, property_subtype, offer_type,
                    title, current_price_mdl, total_area_m2, rooms, region, city, is_active, first_seen_at
                ) VALUES ('SOURCE_999_MD', ?, ?, ?, 'UNKNOWN', ?, ?, ?, ?, 2, ?, ?, ?, CURRENT_TIMESTAMP)
                """, sourceId, "https://999.md/ru/" + sourceId, propertyType, offerType,
                "Объявление " + sourceId, new BigDecimal(price), new BigDecimal(area), region, city, active);
    }
}
