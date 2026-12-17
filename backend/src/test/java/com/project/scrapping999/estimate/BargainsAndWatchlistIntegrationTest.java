package com.project.scrapping999.estimate;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.contains;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.clearInvocations;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import com.project.scrapping999.notify.BargainDigestService;
import com.project.scrapping999.notify.Notifier;
import com.project.scrapping999.watch.WatchlistService;
import java.math.BigDecimal;
import java.time.Instant;
import org.junit.jupiter.api.BeforeEach;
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
import tools.jackson.databind.ObjectMapper;

@SpringBootTest
@Testcontainers(disabledWithoutDocker = true)
class BargainsAndWatchlistIntegrationTest {
    @Container static final PostgreSQLContainer<?> POSTGRES = new PostgreSQLContainer<>("postgres:17-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
        registry.add("model.retrain.schedule-enabled", () -> "false");
        registry.add("estimate.assess.enabled", () -> "false");
        registry.add("watchlist.initial-delay", () -> "PT1H");
    }

    @Autowired private JdbcTemplate jdbc;
    @Autowired private PriceAssessmentService assessments;
    @Autowired private WatchlistService watchlist;
    @Autowired private BargainDigestService digest;
    @Autowired private ObjectMapper json;
    @MockitoBean private PredictorClient predictor;
    @MockitoBean private Notifier notifier;

    @BeforeEach
    void setUp() {
        jdbc.update("TRUNCATE property_listing, model_training_run, notification_digest_state CASCADE");
        jdbc.update("""
                INSERT INTO model_training_run (model_key, kind, status, trigger, finished_at, promoted, decision)
                VALUES ('P02_APARTMENT_SALE', 'TRAIN', 'SUCCEEDED', 'MANUAL', now(), true, 'PROMOTED')
                """);
        // The model values every listing at 100 000 € with neighbours agreeing it is cheap.
        when(predictor.predict(any())).thenAnswer(call -> json.readTree("""
                {"run_id": %d, "estimate_eur": 100000, "low_eur": 80000, "high_eur": 125000, "estimate_per_m2_eur": 1754,
                 "confidence": "HIGH", "typical_error_pct": 8, "neighbour_support": 12, "has_coordinates": true,
                 "above_top_band": false, "share_cheaper_pct": 5.0, "comparables": [{}, {}, {}]}
                """.formatted(championId())));
    }

    @Test
    void listingsAreAssessedOnceAndBargainsAreListedWithServerSorting() {
        long cheap = listing("106400001", "2026-12-10 10:00:00+00", "70000");
        long cheaper = listing("106400002", "2026-12-11 10:00:00+00", "60000");
        long fair = listing("106400003", "2026-12-12 10:00:00+00", "100000");
        listing("106400004", "2026-12-13 10:00:00+00", "149"); // a typing error, not a bargain

        assertThat(assessments.assessPending(100)).isEqualTo(3);
        assertThat(assessments.assessPending(100)).isZero(); // nothing changed

        var page = assessments.bargains("P02_APARTMENT_SALE", null, "diff", "asc", 0, 25);
        assertThat(page.items()).extracting(PriceAssessmentService.Bargain::listingId).containsExactly(cheaper, cheap);
        assertThat(page.total()).isEqualTo(2);
        assertThat(page.coverage()).containsEntry("assessed", 3L);
        assertThat(assessments.bargains(null, null, "firstSeen", "desc", 0, 25).items())
                .extracting(PriceAssessmentService.Bargain::listingId).containsExactly(cheaper, cheap);
        assertThat(assessments.bargains(null, null, "nonsense; DROP", "asc", 0, 25).sort()).isEqualTo("diff");

        // A new price is assessed again.
        jdbc.update("UPDATE property_sale_listing SET price_eur = 100000 WHERE listing_id = ?", cheap);
        assertThat(assessments.assessPending(100)).isEqualTo(1);
        assertThat(jdbc.queryForObject("SELECT verdict FROM listing_price_assessment WHERE listing_id = ?", String.class, cheap))
                .isEqualTo("FAIR");
        assertThat(fair).isPositive();

        // A price that turns implausible drops the listing from the assessments.
        jdbc.update("UPDATE property_sale_listing SET price_eur = 150 WHERE listing_id = ?", cheaper);
        assessments.assessPending(100);
        assertThat(assessments.bargains(null, null, "diff", "asc", 0, 25).items()).isEmpty();
    }

    @Test
    void dailyDigestListsNewBargainsOnce() {
        listing("106400011", "2026-12-16 08:00:00+00", "60000");
        assessments.assessPending(100);

        String text = digest.send(Instant.parse("2026-12-16T09:00:00Z"));
        assertThat(text).contains("Продажа квартир").contains("106400011").contains("-40%");
        verify(notifier).send(eq("BARGAIN_DIGEST"), anyString());

        clearInvocations(notifier);
        assertThat(digest.send(Instant.parse("2026-12-17T09:00:00Z"))).isNull();
        verify(notifier, never()).send(anyString(), anyString());
    }

    @Test
    void followedListingsReportPriceChangesAndRemoval() {
        long id = listing("106400021", "2026-12-10 10:00:00+00", "90000");
        var item = watchlist.add(null, "https://999.md/ru/106400021");
        assertThat(item.listingId()).isEqualTo(id);
        assertThat(watchlist.add(id, null).priceAtAdd()).isEqualByComparingTo("90000"); // adding twice keeps the first
        assertThat(watchlist.check()).isZero();

        jdbc.update("UPDATE property_sale_listing SET price_eur = 81000 WHERE listing_id = ?", id);
        assertThat(watchlist.check()).isEqualTo(1);
        verify(notifier).send(eq("WATCH_PRICE_DROP"), contains("90000 € → 81000 € (-10.0%)"));
        assertThat(watchlist.list().getFirst().changePct()).isEqualByComparingTo("-10.0");

        jdbc.update("UPDATE property_listing SET is_active = false WHERE id = ?", id);
        watchlist.check();
        verify(notifier).send(eq("WATCH_REMOVED"), contains("106400021"));

        watchlist.remove(id);
        assertThat(watchlist.list()).isEmpty();
        assertThatThrownBy(() -> watchlist.add(null, "https://999.md/ru/106499999")).hasMessageContaining("нет в базе");
    }

    private long championId() {
        return jdbc.queryForObject("SELECT id FROM model_training_run WHERE promoted", Long.class);
    }

    private long listing(String sourceId, String firstSeen, String price) {
        long id = jdbc.queryForObject("""
                INSERT INTO property_listing (source, source_listing_id, canonical_url, property_type, property_subtype,
                    offer_type, title, total_area_m2, rooms, floor, floors_total, is_active, first_seen_at, last_seen_at,
                    parse_status, region, city, district, latitude, longitude)
                VALUES ('SOURCE_999_MD', ?, ?, 'APARTMENT', 'UNKNOWN', 'SALE', ?, 57, 2, 4, 9, true, ?::timestamptz,
                        ?::timestamptz, 'PARSED', 'Кишинёв мун.', 'Кишинёв', 'Ботаника', 46.99, 28.86)
                RETURNING id
                """, Long.class, sourceId, "https://999.md/ru/" + sourceId, "Квартира " + sourceId, firstSeen, firstSeen);
        jdbc.update("""
                INSERT INTO property_sale_listing (listing_id, sale_price, currency, price_mdl, price_eur, exchange_rate,
                    exchange_rate_date, exchange_rate_source, created_at, updated_at)
                VALUES (?, ?, 'EUR', ? * 20, ?, 20, DATE '2026-11-01', 'FIXTURE', now(), now())
                """, id, new BigDecimal(price), new BigDecimal(price), new BigDecimal(price));
        return id;
    }
}
