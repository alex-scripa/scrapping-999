package com.project.scrapping999.model;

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
import org.springframework.web.server.ResponseStatusException;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@Testcontainers(disabledWithoutDocker = true)
class ModelOpsServiceIntegrationTest {
    @Container static final PostgreSQLContainer<?> POSTGRES = new PostgreSQLContainer<>("postgres:17-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
        registry.add("model.retrain.schedule-enabled", () -> "false");
    }

    @Autowired private JdbcTemplate jdbc;
    @Autowired private ModelOpsService ops;

    @BeforeEach
    void setUp() {
        jdbc.update("TRUNCATE property_listing CASCADE");
        jdbc.update("TRUNCATE model_training_run, model_worker_heartbeat");
        jdbc.update("UPDATE model_training_settings SET auto_retrain = false, new_listings_threshold = 3000");
    }

    @Test
    void onlyOneJobMayBeQueuedAndQueuedJobsCanBeCancelled() {
        var queued = ops.request("train", "MANUAL");
        assertThat(queued.status()).isEqualTo("QUEUED");
        assertThat(queued.kind()).isEqualTo("TRAIN");

        assertThatThrownBy(() -> ops.request("TRAIN", "MANUAL")).isInstanceOf(ResponseStatusException.class);
        assertThat(ops.overview().activeJob().id()).isEqualTo(queued.id());

        assertThat(ops.cancel(queued.id()).status()).isEqualTo("CANCELLED");
        assertThatThrownBy(() -> ops.cancel(queued.id())).isInstanceOf(ResponseStatusException.class);
        assertThatThrownBy(() -> ops.request("BOAT", "MANUAL")).isInstanceOf(IllegalArgumentException.class);
        // Evaluation needs an active model.
        assertThatThrownBy(() -> ops.request("EVALUATE", "MANUAL")).isInstanceOf(ResponseStatusException.class);
    }

    @Test
    void settingsAreValidated() {
        var updated = ops.updateSettings(new ModelOpsService.SettingsUpdate(true, 500, BigDecimal.ONE, null));
        assertThat(updated.autoRetrain()).isTrue();
        assertThat(updated.newListingsThreshold()).isEqualTo(500);
        assertThat(updated.minIntervalCoveragePct()).isEqualByComparingTo("85");

        assertThatThrownBy(() -> ops.updateSettings(new ModelOpsService.SettingsUpdate(null, 50, null, null)))
                .isInstanceOf(IllegalArgumentException.class);
    }

    @Test
    void retrainIsQueuedWhenNewListingsSinceTheChampionReachTheThreshold() {
        long champion = finishedRun("IMPORT", true, "2026-11-30 00:00:00+00");
        for (int i = 0; i < 210; i++) sale(listing("old" + i, "2026-11-20 10:00:00+00"));
        for (int i = 0; i < 199; i++) sale(listing("new" + i, "2026-12-05 10:00:00+00"));

        assertThat(ops.checkAutoRetrain()).isNull(); // auto retrain is off
        ops.updateSettings(new ModelOpsService.SettingsUpdate(true, 200, null, null));
        assertThat(ops.checkAutoRetrain()).isNull(); // 199 < 200
        assertThat(ops.overview().newData().listings()).isEqualTo(199);

        sale(listing("new-last", "2026-12-06 10:00:00+00"));
        var queued = ops.checkAutoRetrain();
        assertThat(queued).isNotNull();
        assertThat(queued.trigger()).isEqualTo("THRESHOLD");
        assertThat(queued.newListingsAtRequest()).isEqualTo(200);
        assertThat(ops.checkAutoRetrain()).isNull(); // already queued

        // The trainer kept the champion: wait for another full threshold before trying again.
        jdbc.update("UPDATE model_training_run SET status = 'SUCCEEDED', finished_at = now(), decision = 'KEPT_CHAMPION', metrics = '{}' WHERE id = ?",
                queued.id());
        assertThat(ops.checkAutoRetrain()).isNull();
        assertThat(ops.overview().champion().id()).isEqualTo(champion);
    }

    @Test
    void manualAttemptsAlsoHoldBackAutomaticRetraining() {
        finishedRun("IMPORT", true, "2026-11-30 00:00:00+00");
        for (int i = 0; i < 250; i++) sale(listing("new" + i, "2026-12-05 10:00:00+00"));
        ops.updateSettings(new ModelOpsService.SettingsUpdate(true, 200, null, null));

        // A manual retrain just failed: no automatic retry on the same data for a while.
        jdbc.update("""
                INSERT INTO model_training_run (model_key, kind, status, trigger, finished_at, new_listings_at_request)
                VALUES ('P02_APARTMENT_SALE', 'TRAIN', 'FAILED', 'MANUAL', now(), 250)
                """);
        assertThat(ops.checkAutoRetrain()).isNull();

        // A manual retrain kept the champion at 250 new listings: the next automatic one waits for 250 + 200.
        jdbc.update("""
                INSERT INTO model_training_run (model_key, kind, status, trigger, finished_at, new_listings_at_request,
                    metrics, decision)
                VALUES ('P02_APARTMENT_SALE', 'TRAIN', 'SUCCEEDED', 'MANUAL', now(), 250, '{}', 'KEPT_CHAMPION')
                """);
        assertThat(ops.checkAutoRetrain()).isNull();
        for (int i = 0; i < 200; i++) sale(listing("more" + i, "2026-12-08 10:00:00+00"));
        assertThat(ops.checkAutoRetrain()).isNotNull();
    }

    @Test
    void silentRunningJobsFailAndManualPromotionSwapsTheChampion() {
        long champion = finishedRun("IMPORT", true, "2026-11-30 00:00:00+00");
        long candidate = finishedRun("TRAIN", false, "2026-12-10 00:00:00+00");
        long silent = jdbc.queryForObject("""
                INSERT INTO model_training_run (model_key, kind, status, trigger, started_at, heartbeat_at)
                VALUES ('P02_APARTMENT_SALE', 'TRAIN', 'RUNNING', 'MANUAL', now() - interval '2 hours', now() - interval '1 hour')
                RETURNING id
                """, Long.class);

        ops.checkAutoRetrain();
        assertThat(ops.run(silent).status()).isEqualTo("FAILED");

        var promoted = ops.promote(candidate);
        assertThat(promoted.promoted()).isTrue();
        assertThat(promoted.decision()).isEqualTo("MANUAL_PROMOTION");
        assertThat(ops.run(champion).promoted()).isFalse();
        assertThat(ops.overview().champion().id()).isEqualTo(candidate);
        assertThatThrownBy(() -> ops.promote(silent)).isInstanceOf(ResponseStatusException.class);
    }

    @Test
    void anOlderModelsCheckIsNotShownForTheNewChampion() {
        long oldChampion = finishedRun("IMPORT", true, "2026-11-30 00:00:00+00");
        long candidate = finishedRun("TRAIN", false, "2026-12-10 00:00:00+00");
        jdbc.update("""
                INSERT INTO model_training_run (model_key, kind, status, trigger, finished_at, champion_run_id, metrics, decision)
                VALUES ('P02_APARTMENT_SALE', 'EVALUATE', 'SUCCEEDED', 'MANUAL', now(), ?, '{"fresh_rows": 300}', 'NOT_APPLICABLE')
                """, oldChampion);
        assertThat(ops.overview().latestEvaluation()).isNotNull();

        ops.promote(candidate);
        assertThat(ops.overview().latestEvaluation()).isNull();
    }

    @Test
    void segmentsHaveTheirOwnQueueDataAndAutomaticRetraining() {
        finishedRun("IMPORT", true, "2026-11-30 00:00:00+00");
        for (int i = 0; i < 250; i++) rent(listing("rent" + i, "2026-12-05 10:00:00+00", "RENT_MONTHLY"));
        sale(listing("usd-sale", "2026-12-05 10:00:00+00"), "USD");

        // Rentals count only for the rental segment; a sale in USD counts (EUR price converted at NBM rate).
        assertThat(ops.overview().newData().listings()).isEqualTo(1);
        assertThat(ops.overview("P02_APARTMENT_RENT_MONTHLY").newData().listings()).isEqualTo(250);
        assertThat(ops.overview("P02_APARTMENT_RENT_MONTHLY").champion()).isNull();

        // Each segment has its own queue slot.
        var sale = ops.request("TRAIN", "MANUAL");
        var rentRun = ops.request("P02_APARTMENT_RENT_MONTHLY", "TRAIN", "MANUAL");
        assertThat(rentRun.modelKey()).isEqualTo("P02_APARTMENT_RENT_MONTHLY");
        ops.cancel(sale.id());
        ops.cancel(rentRun.id());

        // Without an active model a segment is never trained automatically, however much data it has.
        ops.updateSettings(new ModelOpsService.SettingsUpdate(true, 200, null, null));
        assertThat(ops.checkAutoRetrain()).isNull();
        assertThatThrownBy(() -> ops.overview("NOPE")).isInstanceOf(IllegalArgumentException.class);
    }

    @Test
    void runsWhoseFilesWerePrunedCannotBecomeActive() {
        finishedRun("IMPORT", true, "2026-11-30 00:00:00+00");
        long pruned = finishedRun("TRAIN", false, "2026-12-10 00:00:00+00");
        jdbc.update("UPDATE model_training_run SET artifact_path = NULL WHERE id = ?", pruned);

        assertThat(ops.run(pruned).hasModelFiles()).isFalse();
        assertThatThrownBy(() -> ops.promote(pruned)).isInstanceOf(ResponseStatusException.class)
                .hasMessageContaining("удалены");
    }

    private long finishedRun(String kind, boolean promoted, String cutoff) {
        return jdbc.queryForObject("""
                INSERT INTO model_training_run (model_key, kind, status, trigger, finished_at, data_cutoff, metrics,
                    decision, promoted, promoted_at, artifact_path)
                VALUES ('P02_APARTMENT_SALE', ?, 'SUCCEEDED', 'MANUAL', now(), ?::timestamptz,
                        '{"summary": {"test": {"mae_eur": 15000}}}', ?, ?, CASE WHEN ? THEN now() END, '/models/run')
                RETURNING id
                """, Long.class, kind, cutoff, promoted ? "PROMOTED" : "KEPT_CHAMPION", promoted, promoted);
    }

    private long listing(String sourceId, String firstSeen) {
        return listing(sourceId, firstSeen, "SALE");
    }

    private long listing(String sourceId, String firstSeen, String offerType) {
        return jdbc.queryForObject("""
                INSERT INTO property_listing (source, source_listing_id, canonical_url, property_type, property_subtype,
                    offer_type, title, total_area_m2, rooms, is_active, first_seen_at, parse_status)
                VALUES ('SOURCE_999_MD', ?, ?, 'APARTMENT', 'UNKNOWN', ?, ?, 60, 2, true, ?::timestamptz, 'PARSED')
                RETURNING id
                """, Long.class, sourceId, "https://999.md/ru/" + sourceId, offerType, "Объявление " + sourceId, firstSeen);
    }

    private void sale(long listingId) {
        sale(listingId, "EUR");
    }

    private void sale(long listingId, String currency) {
        jdbc.update("""
                INSERT INTO property_sale_listing (listing_id, sale_price, currency, price_mdl, price_eur, exchange_rate,
                    exchange_rate_date, exchange_rate_source, created_at, updated_at)
                VALUES (?, 100000, ?, 2000000, 100000, 20, DATE '2026-11-01', 'FIXTURE', now(), now())
                """, listingId, currency);
    }

    private void rent(long listingId) {
        jdbc.update("""
                INSERT INTO property_rental_listing (listing_id, rent_amount, currency, rent_amount_mdl, rent_amount_eur,
                    rental_period_type, exchange_rate, exchange_rate_date, exchange_rate_source, created_at, updated_at)
                VALUES (?, 500, 'EUR', 10000, 500, 'PER_MONTH', 20, DATE '2026-11-01', 'FIXTURE', now(), now())
                """, listingId);
    }
}
