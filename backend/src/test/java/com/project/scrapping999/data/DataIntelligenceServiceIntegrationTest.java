package com.project.scrapping999.data;

import static org.assertj.core.api.Assertions.assertThat;

import com.project.scrapping999.api.FeatureAssociationService;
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
class DataIntelligenceServiceIntegrationTest {
    @Container static final PostgreSQLContainer<?> POSTGRES = new PostgreSQLContainer<>("postgres:17-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
    }

    @Autowired private JdbcTemplate jdbc;
    @Autowired private DataIntelligenceService intelligence;
    @Autowired private DataIntelligenceQueryService queries;
    @Autowired private FeatureAssociationService associations;
    @Autowired private DatasetProfileService profiles;
    @Autowired private CollectionQualityMetricsService collectionMetrics;

    @BeforeEach
    void setUp() {
        jdbc.update("DELETE FROM dataset_profile_listing");
        jdbc.update("DELETE FROM dataset_profile");
        jdbc.update("DELETE FROM property_object_listing_link");
        jdbc.update("DELETE FROM property_object");
        jdbc.update("DELETE FROM property_listing");
        for (int index = 0; index < 35; index++) insert(index);
    }

    @Test
    void rebuildsAllSevenResearchLayersIdempotently() {
        var first = intelligence.rebuild();
        var second = intelligence.rebuild();

        assertThat(first.featureRows()).isEqualTo(35);
        assertThat(second.overview().snapshots()).isEqualTo(35);
        assertThat(second.overview().lifecycleEvents()).isEqualTo(35);
        assertThat(second.overview().featureRows()).isEqualTo(35);
        assertThat(second.overview().geoRows()).isEqualTo(35);
        assertThat(second.overview().physicalObjects()).isEqualTo(34);
        assertThat(second.overview().duplicateGroups()).isEqualTo(1);
        assertThat(second.overview().listingsInDuplicateGroups()).isEqualTo(2);
        assertThat(second.datasetProfile().includedListings()).isEqualTo(35);
        assertThat(jdbc.queryForObject("SELECT count(*) FROM dataset_profile_listing WHERE dataset_profile_id=?",
                Integer.class, second.datasetProfile().id())).isEqualTo(35);
        assertThat(second.datasetProfile().criteria().path("target").asText()).isEqualTo("ASKING_PRICE_MDL");
        assertThat(second.datasetProfile().criteria().path("targetSemantics").asText()).contains("not a transaction price");
        assertThat(second.datasetProfile().driftStatus()).isEqualTo("STABLE");
        assertThat(second.datasetProfile().distributions().path("quantiles").path("price").isArray()).isTrue();
        assertThat(queries.duplicateGroups(10)).singleElement().satisfies(group -> {
            assertThat(group.get("listingCount")).isEqualTo(2L);
            assertThat(group.get("listings").toString()).contains("intelligence-0", "intelligence-1");
        });

        var result = associations.associations(new FeatureAssociationService.AssociationCriteria(
                null, "SALE", null, null, true, true,
                new BigDecimal("5"), new BigDecimal("5000")));
        assertThat(result.sampleSize()).isEqualTo(35);
        assertThat(result.pearson().method()).isEqualTo("PEARSON");
        assertThat(result.spearman().method()).isEqualTo("SPEARMAN");
        assertThat(result.categorical().method()).isEqualTo("CRAMERS_V");
        assertThat(result.targetAssociations()).isNotEmpty();
        assertThat(result.targetAssociations()).filteredOn(item -> item.sampleSize() >= 30)
                .isNotEmpty().anyMatch(item -> item.mutualInformation() != null);
    }

    @Test
    void profileExamplesAreFrozenAndServerSortedByAllowlistedFields() {
        intelligence.rebuild();
        var profile = profiles.generate();

        var page = profiles.examples(profile.id(), 0, 3, "askingPriceMdl", "desc");

        assertThat(page.items()).hasSize(3);
        assertThat(page.items().getFirst().get("features").toString()).contains("propertyType", "totalAreaM2");
        assertThat(((BigDecimal) page.items().getFirst().get("target_asking_price_mdl")))
                .isGreaterThan((BigDecimal) page.items().get(1).get("target_asking_price_mdl"));
        var groups = profiles.examples(profile.id(), 0, 35, "sourceListingId", "asc");
        assertThat(groups.items()).anyMatch(item -> item.get("physical_object_group_key").toString().startsWith("OBJECT:"));
        assertThat(page.sort()).isEqualTo("askingPriceMdl:desc");
        assertThat(page.totalElements()).isEqualTo(35);
    }

    @Test
    void dailyMetricsKeepDiscoveryCountsDistinctFromDetailAndPriceChanges() {
        java.util.UUID discoveryId = java.util.UUID.randomUUID();
        java.util.UUID detailId = java.util.UUID.randomUUID();
        jdbc.update("""
                INSERT INTO scraping_job (id, run_type, status, started_at, items_observed, items_inserted, items_rediscovered)
                VALUES (?, 'DISCOVERY', 'SUCCESS', CURRENT_TIMESTAMP, 100, 4, 96)
                """, discoveryId);
        jdbc.update("""
                INSERT INTO scraping_job (id, run_type, status, started_at, items_attempted, completed_count, not_found_count, retry_count, failed_count)
                VALUES (?, 'DETAIL', 'SUCCESS', CURRENT_TIMESTAMP, 20, 15, 3, 1, 1)
                """, detailId);

        var report = collectionMetrics.get(1);
        var today = report.daily().getFirst();

        assertThat(today.catalogCardsObserved()).isEqualTo(100);
        assertThat(today.newUniqueListings()).isEqualTo(4);
        assertThat(today.rediscoveredListings()).isEqualTo(96);
        assertThat(today.detailAttempts()).isEqualTo(20);
        assertThat(today.http404Responses()).isEqualTo(3);
        assertThat(today.retries()).isEqualTo(1);
        assertThat(today.failures()).isEqualTo(1);
        assertThat(today.qualityFlags()).contains("DETAIL_RETRY_OR_FAILURE");
    }

    private void insert(int index) {
        boolean duplicate = index < 2;
        BigDecimal latitude = duplicate ? new BigDecimal("47.01050")
                : new BigDecimal("46.50000").add(new BigDecimal("0.01000").multiply(BigDecimal.valueOf(index)));
        BigDecimal longitude = duplicate ? new BigDecimal("28.86380")
                : new BigDecimal("28.00000").add(new BigDecimal("0.01000").multiply(BigDecimal.valueOf(index)));
        BigDecimal area = duplicate ? new BigDecimal("60") : BigDecimal.valueOf(50L + index);
        int rooms = duplicate ? 2 : 1 + index % 4;
        String sourceId = "intelligence-" + index;
        jdbc.update("""
                INSERT INTO property_listing (
                    source, source_listing_id, canonical_url, property_type, property_subtype, offer_type,
                    title, description_sanitized, current_price_mdl, source_price_amount, source_currency,
                    bnm_exchange_rate, bnm_rate_date, total_area_m2, rooms, bathrooms, floor, floors_total,
                    country, region, city, district, street, street_number, address_raw,
                    latitude, longitude, renovation_level, building_type, seller_category,
                    is_active, first_seen_at, last_seen_at, last_scraped_at, parser_version,
                    raw_attributes, raw_amenities, raw_location, raw_listing_snapshot
                ) VALUES (
                    'SOURCE_999_MD', ?, ?, 'APARTMENT', 'UNKNOWN', 'SALE', ?, 'Одинаковое описание квартиры', ?, ?, 'EUR', 20, CURRENT_DATE, ?, ?, 1, 3, 9,
                    'Moldova', 'Кишинёв мун.', 'Кишинёв', 'Центр', 'Тестовая', '10',
                    'Кишинёв, Тестовая 10', ?, ?, 'Евроремонт', 'Новострой', 'Владелец',
                    TRUE, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, 'test-parser',
                    '[]'::jsonb, '[]'::jsonb, '{}'::jsonb, '{}'::jsonb
                )
                """, sourceId, "https://999.md/ru/" + sourceId, "Квартира " + (duplicate ? "дубль" : index),
                BigDecimal.valueOf(1_000_000L + index * 25_000L),
                BigDecimal.valueOf(1_000_000L + index * 25_000L), area, rooms, latitude, longitude);
    }
}
