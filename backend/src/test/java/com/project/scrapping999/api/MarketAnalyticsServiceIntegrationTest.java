package com.project.scrapping999.api;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.math.BigDecimal;
import java.time.LocalDate;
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
class MarketAnalyticsServiceIntegrationTest {
    @Container static final PostgreSQLContainer<?> POSTGRES = new PostgreSQLContainer<>("postgres:17-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
        registry.add("market.cache-min-age", () -> "PT0S");
        registry.add("market.warmup-enabled", () -> "false");
    }

    @Autowired private JdbcTemplate jdbc;
    @Autowired private MarketAnalyticsService market;

    @BeforeEach
    void setUp() {
        jdbc.update("TRUNCATE property_listing CASCADE");
        // 25 listings in Botanica first seen in the week of 2026-11-02, 100 m2, 100k..124k EUR.
        for (int i = 0; i < 25; i++) {
            long id = listing("b" + i, "Кишинёв мун.", "Кишинёв", "Ботаника", "2026-11-03 10:00:00+00", true);
            sale(id, 100_000 + i * 1_000);
        }
        // 3 listings in a small town: below the location threshold, must not be shown as a city.
        for (int i = 0; i < 3; i++) sale(listing("s" + i, "Сороки", "Сороки", null, "2026-11-03 10:00:00+00", true), 30_000);
        // Implausible price per m2 is excluded from medians.
        sale(listing("bad", "Кишинёв мун.", "Кишинёв", "Ботаника", "2026-11-03 10:00:00+00", true), 900_000_00);
        // Data horizon for partial-week detection.
        jdbc.update("UPDATE property_listing SET last_seen_at = TIMESTAMPTZ '2026-11-20 00:00:00+00'");
    }

    @Test
    void mediansByLocationRespectThresholdsAndFilters() {
        var overview = market.overview(new MarketAnalyticsService.Criteria(null, null, null));
        assertThat(overview.currency()).isEqualTo("EUR");
        var all = overview.locations().getFirst();
        assertThat(all.kind()).isEqualTo("ALL");
        assertThat(all.listings()).isEqualTo(28);
        var botanica = overview.locations().stream().filter(s -> s.kind().equals("DISTRICT")).findFirst().orElseThrow();
        assertThat(botanica.key()).isEqualTo("Ботаника");
        assertThat(botanica.listings()).isEqualTo(25);
        assertThat(botanica.medianPrice()).isEqualByComparingTo("112000");
        assertThat(botanica.medianPricePerM2()).isEqualByComparingTo("1120");
        assertThat(overview.locations()).noneMatch(s -> s.key().equals("Сороки"));
        assertThat(overview.locations()).anyMatch(s -> s.kind().equals("MUNICIPALITY") && s.listings() == 25);
    }

    @Test
    void weeklySeriesUseFirstSeenWeekAndPriceAtWeekEnd() {
        long id = jdbc.queryForObject("SELECT id FROM property_listing WHERE source_listing_id='b0'", Long.class);
        // b0 is raised to 200k during the following week: the stock series must use the later price.
        jdbc.update("""
                INSERT INTO property_price_history (listing_id, amount, currency, amount_mdl, amount_eur, price_basis,
                    exchange_rate, exchange_rate_date, exchange_rate_source, valid_from, valid_to, observed_at)
                VALUES (?, 200000, 'EUR', 4000000, 200000, 'TOTAL_SALE', 20, DATE '2026-11-10', 'FIXTURE',
                        TIMESTAMPTZ '2026-11-10 00:00:00+00', TIMESTAMPTZ '2026-11-12 00:00:00+00', TIMESTAMPTZ '2026-11-10 00:00:00+00')
                """, id);
        var overview = market.overview(new MarketAnalyticsService.Criteria("APARTMENT", "SALE", "EUR"));
        var district = overview.series().stream().filter(s -> s.kind().equals("DISTRICT")).findFirst().orElseThrow();
        assertThat(district.newListings()).singleElement().satisfies(point -> {
            assertThat(point.week()).isEqualTo(LocalDate.of(2026, 11, 2));
            assertThat(point.listings()).isEqualTo(25);
            assertThat(point.medianPrice()).isEqualByComparingTo("112000");
            assertThat(point.partial()).isFalse();
        });
        var second = district.activeListings().stream().filter(p -> p.week().equals(LocalDate.of(2026, 11, 9))).findFirst().orElseThrow();
        assertThat(second.listings()).isEqualTo(25);
        assertThat(second.medianPrice()).isEqualByComparingTo("113000");
        var last = district.activeListings().getLast();
        assertThat(last.week()).isEqualTo(LocalDate.of(2026, 11, 16));
        assertThat(last.partial()).isTrue();
    }

    @Test
    void mdlUsesConvertedPricesAndRejectsUnknownValues() {
        var overview = market.overview(new MarketAnalyticsService.Criteria("APARTMENT", "SALE", "mdl"));
        var district = overview.locations().stream().filter(s -> s.kind().equals("DISTRICT")).findFirst().orElseThrow();
        assertThat(district.medianPrice()).isEqualByComparingTo("2240000");
        assertThatThrownBy(() -> new MarketAnalyticsService.Criteria("BOAT", "SALE", "EUR"))
                .isInstanceOf(IllegalArgumentException.class);
    }

    @Test
    void seriesStartAndIndexThresholdAreReported() {
        var overview = market.overview(new MarketAnalyticsService.Criteria("APARTMENT", "SALE", "EUR"));
        assertThat(overview.seriesStart()).isEqualTo(java.time.LocalDate.of(2026, 9, 28));
        // 28 listings are below the 300-row minimum, so no quality index is published.
        assertThat(overview.series()).allSatisfy(s -> assertThat(s.qualityIndex()).isEmpty());
    }

    @Test
    void warmUpComputesTheMainCombinationsAhead() {
        var houses = new MarketAnalyticsService.Criteria("HOUSE", "SALE", "EUR");
        market.warmUp(); // disabled in this context
        assertThat(market.isComputed(houses)).isFalse();
        var service = new MarketAnalyticsService(jdbc, java.time.LocalDate.parse("2026-09-28"), java.time.Duration.ofMinutes(15), true);
        service.warmUp();
        assertThat(MarketAnalyticsService.WARM).allMatch(service::isComputed);
    }

    @Test
    void cachedResultIsReusedUntilDataChanges() {
        var criteria = new MarketAnalyticsService.Criteria("APARTMENT", "SALE", "EUR");
        var first = market.overview(criteria);
        assertThat(market.overview(criteria)).isSameAs(first);
        sale(listing("new", "Кишинёв мун.", "Кишинёв", "Ботаника", "2026-11-04 10:00:00+00", true), 120_000);
        var refreshed = market.overview(criteria);
        assertThat(refreshed).isNotSameAs(first);
        assertThat(refreshed.locations().getFirst().listings()).isEqualTo(29);
    }

    private long listing(String sourceId, String region, String city, String district, String firstSeen, boolean active) {
        return jdbc.queryForObject("""
                INSERT INTO property_listing (source, source_listing_id, canonical_url, property_type, property_subtype,
                    offer_type, title, total_area_m2, rooms, region, city, district, is_active, first_seen_at, parse_status)
                VALUES ('SOURCE_999_MD', ?, ?, 'APARTMENT', 'UNKNOWN', 'SALE', ?, 100, 3, ?, ?, ?, ?, ?::timestamptz, 'PARSED')
                RETURNING id
                """, Long.class, sourceId, "https://999.md/ru/" + sourceId, "Объявление " + sourceId,
                region, city, district, active, firstSeen);
    }

    private void sale(long listingId, long eur) {
        jdbc.update("""
                INSERT INTO property_sale_listing (listing_id, sale_price, currency, price_mdl, price_eur, exchange_rate,
                    exchange_rate_date, exchange_rate_source, created_at, updated_at)
                VALUES (?, ?, 'EUR', ?, ?, 20, DATE '2026-11-01', 'FIXTURE', now(), now())
                """, listingId, BigDecimal.valueOf(eur), BigDecimal.valueOf(eur * 20), BigDecimal.valueOf(eur));
    }
}
