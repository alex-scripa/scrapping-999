package com.project.scrapping999.detail;

import static org.assertj.core.api.Assertions.assertThat;

import com.project.scrapping999.discovery.DiscoveryUpsertCommand;
import com.project.scrapping999.discovery.DiscoveryUpsertService;
import com.project.scrapping999.discovery.ListingDiscoveryQueueRepository;
import com.project.scrapping999.domain.ListingSource;
import com.project.scrapping999.domain.OfferType;
import com.project.scrapping999.domain.PropertyCategory;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;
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
class ListingPersistenceIntegrationTest {
    @Container static final PostgreSQLContainer<?> POSTGRES = new PostgreSQLContainer<>("postgres:17-alpine");
    @DynamicPropertySource static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
    }

    @Autowired private DiscoveryUpsertService discovery;
    @Autowired private ListingDiscoveryQueueRepository queue;
    @Autowired private PropertyNormalizer normalizer;
    @Autowired private ListingValidator validator;
    @Autowired private ListingPersistenceService persistence;
    @Autowired private JdbcTemplate jdbc;

    @BeforeEach
    void clean() {
        jdbc.update("DELETE FROM property_listing");
        jdbc.update("DELETE FROM listing_discovery_queue");
    }

    @Test
    void saleIsCommonListingWithSaleSubtypeAndNormalizedFields() {
        persist("sale-1", OfferType.SALE, "119000");
        assertThat(count("property_listing")).isEqualTo(1);
        assertThat(count("property_sale_listing")).isEqualTo(1);
        assertThat(count("property_rental_listing")).isZero();
        assertThat(jdbc.queryForObject("SELECT rooms FROM property_listing", Integer.class)).isEqualTo(2);
        assertThat(jdbc.queryForObject("SELECT total_area_m2 FROM property_listing", BigDecimal.class)).isEqualByComparingTo("57");
        assertThat(jdbc.queryForObject("SELECT latitude FROM property_listing", BigDecimal.class)).isEqualByComparingTo("47.063244");
        assertThat(count("property_listing_attribute")).isEqualTo(4);
        assertThat(jdbc.queryForObject("SELECT renovation_level FROM property_listing", String.class)).isEqualTo("Евроремонт");
        assertThat(count("property_listing_amenity")).isEqualTo(1);
    }

    @Test
    void monthlyAndDailyRentalsArePersistedAsRentalSupply() {
        persist("rent-month", OfferType.RENT_MONTHLY, "750");
        persist("rent-day", OfferType.RENT_DAILY, "55");
        assertThat(count("property_listing")).isEqualTo(2);
        assertThat(count("property_rental_listing")).isEqualTo(2);
        assertThat(jdbc.queryForObject("SELECT rental_period_type FROM property_rental_listing WHERE rent_amount=750", String.class)).isEqualTo("PER_MONTH");
        assertThat(jdbc.queryForObject("SELECT rental_period_type FROM property_rental_listing WHERE rent_amount=55", String.class)).isEqualTo("PER_DAY");
        assertThat(count("property_sale_listing")).isZero();
    }

    @Test
    void reprocessingAndPriceHistoryAreIdempotentButPriceChangeCreatesNewPeriod() {
        persist("rent-history", OfferType.RENT_MONTHLY, "700");
        persist("rent-history", OfferType.RENT_MONTHLY, "700");
        assertThat(count("property_listing")).isEqualTo(1);
        assertThat(count("property_price_history")).isEqualTo(1);
        persist("rent-history", OfferType.RENT_MONTHLY, "750");
        assertThat(count("property_listing")).isEqualTo(1);
        assertThat(count("property_price_history")).isEqualTo(2);
    }

    @Test
    void saleToRentTransitionLeavesExactlyOneCurrentSubtype() {
        persist("transition", OfferType.SALE, "100000");
        persist("transition", OfferType.RENT_MONTHLY, "850");
        assertThat(count("property_listing")).isEqualTo(1);
        assertThat(count("property_sale_listing")).isZero();
        assertThat(count("property_rental_listing")).isEqualTo(1);
        assertThat(count("property_price_history")).isEqualTo(2);
        assertThat(jdbc.queryForObject("SELECT offer_type FROM property_listing", String.class)).isEqualTo("RENT_MONTHLY");
    }

    @Test
    void sanitizerAndSnapshotExcludeContactsAndPhotoData() {
        persist("privacy", OfferType.SALE, "99000");
        String description = jdbc.queryForObject("SELECT description_sanitized FROM property_listing", String.class);
        String snapshot = jdbc.queryForObject("SELECT raw_listing_snapshot::text FROM property_listing", String.class);
        assertThat(description).doesNotContain("+373", "owner@example.com");
        assertThat(snapshot).doesNotContain("image", "photo", "+373", "owner@example.com");
    }

    private void persist(String sourceId, OfferType offerType, String amount) {
        discovery.upsert(new DiscoveryUpsertCommand(ListingSource.SOURCE_999_MD, sourceId, "https://999.md/ru/" + sourceId,
                "Preview", new BigDecimal(amount), "EUR", PropertyCategory.APARTMENT, OfferType.UNKNOWN, "apartments"));
        var item = queue.findBySourceAndSourceListingId(ListingSource.SOURCE_999_MD, sourceId).orElseThrow();
        RawPropertyListing raw = new RawPropertyListing(
                "Квартира", "Контакт +373 60 123 456 owner@example.com https://example.org",
                new RawPropertyPrice(new BigDecimal(amount), "EUR", null), offerType, PropertyCategory.APARTMENT,
                com.project.scrapping999.domain.PropertySubtype.APARTMENT,
                new RawPropertyLocation("Moldova", "Chișinău", "Chișinău", "Chișinău", "Rîșcani", null,
                        "Studenţilor", "9/18", "str. Studenţilor, 9/18", new BigDecimal("47.063244"), new BigDecimal("28.868927")),
                List.of(new RawPropertyAttribute("Количество комнат", "2"), new RawPropertyAttribute("Общая площадь", "57 м²"), new RawPropertyAttribute("Редкая характеристика", "сохранить"), new RawPropertyAttribute("Ремонт", "Евроремонт")),
                List.of(new RawPropertyAmenity("Лифт", "Есть")));
        NormalizedProperty normalized = normalizer.normalize(raw, item.getPropertyCategory());
        persistence.persist(item, raw, normalized, validator.validate(item.getCanonicalUrl(), raw, normalized),
                new BnmExchangeRateClient.ExchangeRate(new BigDecimal("20"), LocalDate.of(2026, 8, 6)),
                new BnmExchangeRateClient.ExchangeRate(new BigDecimal("20"), LocalDate.of(2026, 8, 6)));
    }

    private int count(String table) { return jdbc.queryForObject("SELECT count(*) FROM " + table, Integer.class); }
}
