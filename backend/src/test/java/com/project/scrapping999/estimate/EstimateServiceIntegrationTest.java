package com.project.scrapping999.estimate;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.util.Map;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.web.server.ResponseStatusException;
import com.project.scrapping999.detail.OnDemandListingService;
import com.project.scrapping999.domain.DiscoveryQueueStatus;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import tools.jackson.databind.ObjectMapper;

@SpringBootTest
@Testcontainers(disabledWithoutDocker = true)
class EstimateServiceIntegrationTest {
    @Container static final PostgreSQLContainer<?> POSTGRES = new PostgreSQLContainer<>("postgres:17-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
        registry.add("model.retrain.schedule-enabled", () -> "false");
    }

    @Autowired private JdbcTemplate jdbc;
    @Autowired private EstimateService estimates;
    @Autowired private ObjectMapper json;
    @MockitoBean private PredictorClient predictor;
    @MockitoBean private OnDemandListingService onDemand;

    @BeforeEach
    void setUp() {
        jdbc.update("TRUNCATE property_listing CASCADE");
    }

    @Test
    @SuppressWarnings("unchecked")
    void checksAListingByItsLinkWithVerdictComparablesAndObjectHistory() {
        long older = listing("105963789", "APARTMENT", "SALE", false, "2026-10-01 10:00:00+00");
        sale(older, "106900");
        long checked = listing("106151048", "APARTMENT", "SALE", true, "2026-12-01 10:00:00+00");
        sale(checked, "130000");
        long neighbour = listing("106000001", "APARTMENT", "SALE", true, "2026-11-20 10:00:00+00");
        sale(neighbour, "100000");
        jdbc.update("""
                INSERT INTO property_object (id, object_key, property_type, listing_count, confidence, algorithm_version,
                    created_at, updated_at)
                OVERRIDING SYSTEM VALUE VALUES (77, 'obj-77', 'APARTMENT', 2, 0.95, 'fixture', now(), now())
                """);
        jdbc.update("""
                INSERT INTO property_object_listing_link (object_id, listing_id, match_score, match_method, linked_at)
                VALUES (77, ?, 0.95, 'FIXTURE', now()), (77, ?, 0.95, 'FIXTURE', now())
                """, older, checked);
        when(predictor.predict(any())).thenReturn(json.readTree("""
                {"run_id": 3, "estimate_eur": 100000, "low_eur": 80000, "high_eur": 125000, "estimate_per_m2_eur": 1754,
                 "confidence": "HIGH", "typical_error_pct": 8.5, "neighbour_support": 15, "has_coordinates": true,
                 "above_top_band": false, "comparables_widened": false, "share_cheaper_pct": 92.0,
                 "comparables_median_eur_m2": 1700,
                 "comparables": [{"listing_id": %d, "price_eur": 100000, "total_area_m2": 57, "price_per_m2_eur": 1754.4,
                   "rooms": 2, "floor": 4, "floors_total": 9, "land_area_m2": null, "condition": "евроремонт",
                   "distance_km": 0.2, "unit_listings": 1, "first_seen_at": "2026-11-20T10:00:00+00:00"}]}
                """.formatted(neighbour)));

        var result = estimates.byUrl("https://999.md/ru/106151048?utm_source=x");

        assertThat(result.listing().askingPriceEur()).isEqualByComparingTo("130000");
        assertThat(result.verdict().level()).isEqualTo(PriceVerdict.Level.MUCH_ABOVE);
        assertThat(result.comparables()).singleElement().satisfies(c -> {
            assertThat(c.url()).isEqualTo("https://999.md/ru/106000001");
            assertThat(c.title()).isEqualTo("Объявление 106000001");
        });
        assertThat(result.objectHistory()).extracting(EstimateService.ObjectListing::id).containsExactly(older, checked);
        assertThat(result.objectHistory().getLast().current()).isTrue();

        ArgumentCaptor<Map<String, Object>> body = ArgumentCaptor.forClass(Map.class);
        verify(predictor).predict(body.capture());
        assertThat(body.getValue()).containsEntry("segment", "P02_APARTMENT_SALE").containsEntry("listing_id", checked);
        assertThat((Map<String, Object>) body.getValue().get("features")).containsEntry("district", "Ботаника");
    }

    @Test
    void explainsWhatCannotBeChecked() {
        assertThatThrownBy(() -> estimates.byUrl("https://999.md/ru/999999999")).isInstanceOf(ResponseStatusException.class)
                .hasMessageContaining("нет в нашей базе");
        long daily = listing("107000001", "APARTMENT", "RENT_DAILY", true, "2026-12-01 10:00:00+00");
        rent(daily);
        assertThatThrownBy(() -> estimates.byUrl("107000001")).isInstanceOf(ResponseStatusException.class)
                .hasMessageContaining("модели пока нет");
        assertThatThrownBy(() -> estimates.byUrl("https://999.md/ru/")).isInstanceOf(IllegalArgumentException.class);
        assertThatThrownBy(() -> estimates.manual(new EstimateService.ManualRequest(null, Map.of("rooms", 2), null)))
                .isInstanceOf(IllegalArgumentException.class).hasMessageContaining("площадь");
    }

    @Test
    void aListingMissingFromTheDatabaseIsLoadedFrom999md() {
        when(onDemand.enabled()).thenReturn(true);
        when(onDemand.fetch("106200001")).thenAnswer(call -> {
            sale(listing("106200001", "APARTMENT", "SALE", true, "2026-12-16 10:00:00+00"), "90000");
            return DiscoveryQueueStatus.COMPLETED;
        });
        when(predictor.predict(any())).thenReturn(json.readTree("""
                {"run_id": 3, "estimate_eur": 100000, "low_eur": 80000, "high_eur": 125000, "estimate_per_m2_eur": 1754,
                 "confidence": "MEDIUM", "typical_error_pct": 8.5, "neighbour_support": 5, "has_coordinates": true,
                 "above_top_band": false, "comparables_widened": false, "share_cheaper_pct": null,
                 "comparables_median_eur_m2": null, "comparables": []}
                """));

        assertThat(estimates.byUrl("https://999.md/ru/106200001").listing().askingPriceEur()).isEqualByComparingTo("90000");

        when(onDemand.fetch("106200002")).thenReturn(DiscoveryQueueStatus.NOT_FOUND);
        assertThatThrownBy(() -> estimates.byUrl("106200002")).hasMessageContaining("не найдено на 999.md");
        when(onDemand.fetch("106200003")).thenReturn(DiscoveryQueueStatus.SKIPPED_UNSUPPORTED_OFFER_TYPE);
        assertThatThrownBy(() -> estimates.byUrl("106200003")).hasMessageContaining("оценить его нельзя");
        when(onDemand.fetch("106200004")).thenReturn(DiscoveryQueueStatus.RETRY);
        assertThatThrownBy(() -> estimates.byUrl("106200004")).hasMessageContaining("Не удалось загрузить");
    }

    @Test
    void manualEstimateSendsOnlyKnownFeaturesAndGivesNoVerdictWithoutPrice() {
        when(predictor.predict(any())).thenReturn(json.readTree("""
                {"run_id": 3, "estimate_eur": 650, "low_eur": 500, "high_eur": 850, "estimate_per_m2_eur": 11,
                 "confidence": "MEDIUM", "neighbour_support": 5, "has_coordinates": true, "comparables": []}
                """));
        var result = estimates.manual(new EstimateService.ManualRequest("P02_APARTMENT_RENT_MONTHLY",
                Map.of("total_area_m2", 57, "rooms", 2, "password", "x"), null));
        assertThat(result.segment().priceUnit()).isEqualTo("€/мес");
        assertThat(result.verdict()).isNull();
        assertThat(result.estimate().typicalErrorPct()).isNull();
    }

    @Test
    void optionsListPlacesWithEnoughListings() {
        for (int i = 0; i < 5; i++) sale(listing("10800000" + i, "APARTMENT", "SALE", true, "2026-12-01 10:00:00+00"), "90000");
        var options = estimates.options(null);
        assertThat(options.locations()).singleElement().satisfies(l -> {
            assertThat(l.district()).isEqualTo("Ботаника");
            assertThat(l.listings()).isEqualTo(5);
        });
        assertThat(options.segments()).hasSize(3);
    }

    @Test
    void listingNumbersAreTakenFromLinksAndPlainNumbers() {
        assertThat(EstimateService.listingNumber("https://999.md/ro/106151048")).isEqualTo("106151048");
        assertThat(EstimateService.listingNumber(" 106151048 ")).isEqualTo("106151048");
        assertThat(EstimateService.listingNumber("https://m.999.md/ru/106151048#photo-2")).isEqualTo("106151048");
    }

    private long listing(String sourceId, String type, String offer, boolean active, String firstSeen) {
        return jdbc.queryForObject("""
                INSERT INTO property_listing (source, source_listing_id, canonical_url, property_type, property_subtype,
                    offer_type, title, total_area_m2, rooms, floor, floors_total, is_active, first_seen_at, last_seen_at,
                    parse_status, region, city, district, latitude, longitude)
                VALUES ('SOURCE_999_MD', ?, ?, ?, 'UNKNOWN', ?, ?, 57, 2, 9, 10, ?, ?::timestamptz, ?::timestamptz,
                        'PARSED', 'Кишинёв мун.', 'Кишинёв', 'Ботаника', 46.99, 28.86)
                RETURNING id
                """, Long.class, sourceId, "https://999.md/ru/" + sourceId, type, offer, "Объявление " + sourceId,
                active, firstSeen, firstSeen);
    }

    private void sale(long listingId, String price) {
        jdbc.update("""
                INSERT INTO property_sale_listing (listing_id, sale_price, currency, price_mdl, price_eur, exchange_rate,
                    exchange_rate_date, exchange_rate_source, created_at, updated_at)
                VALUES (?, ?, 'EUR', ? * 20, ?, 20, DATE '2026-11-01', 'FIXTURE', now(), now())
                """, listingId, new BigDecimal(price), new BigDecimal(price), new BigDecimal(price));
    }

    private void rent(long listingId) {
        jdbc.update("""
                INSERT INTO property_rental_listing (listing_id, rent_amount, currency, rent_amount_mdl, rent_amount_eur,
                    rental_period_type, exchange_rate, exchange_rate_date, exchange_rate_source, created_at, updated_at)
                VALUES (?, 40, 'EUR', 800, 40, 'PER_DAY', 20, DATE '2026-11-01', 'FIXTURE', now(), now())
                """, listingId);
    }
}
