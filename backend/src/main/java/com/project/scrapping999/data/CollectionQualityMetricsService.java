package com.project.scrapping999.data;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.sql.Date;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

/** Daily, source-grounded collection metrics; job counters are grouped by local start date. */
@Service
public class CollectionQualityMetricsService {
    private static final ZoneId LOCAL_ZONE = ZoneId.of("Europe/Chisinau");
    private final JdbcTemplate jdbc;

    public CollectionQualityMetricsService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public CollectionMetrics get(int requestedDays) {
        int days = Math.max(1, Math.min(90, requestedDays));
        LocalDate today = LocalDate.now(LOCAL_ZONE);
        LocalDate start = today.minusDays(days - 1L);
        LocalDate queryStart = start.minusDays(7);
        Map<LocalDate, DailyBuilder> rows = new TreeMap<>();

        jdbc.query("""
                SELECT (COALESCE(started_at, created_at) AT TIME ZONE 'Europe/Chisinau')::date AS metric_date,
                       count(*) FILTER (WHERE run_type='DISCOVERY') AS discovery_runs,
                       COALESCE(sum(items_observed) FILTER (WHERE run_type='DISCOVERY'),0) AS cards_observed,
                       COALESCE(sum(items_inserted) FILTER (WHERE run_type='DISCOVERY'),0) AS new_unique,
                       COALESCE(sum(items_rediscovered) FILTER (WHERE run_type='DISCOVERY'),0) AS rediscovered,
                       count(*) FILTER (WHERE run_type='DISCOVERY' AND status IN ('PARTIAL_SUCCESS','FAILED')) AS incomplete_discovery_runs,
                       count(*) FILTER (WHERE run_type='DETAIL') AS detail_runs,
                       COALESCE(sum(items_attempted) FILTER (WHERE run_type='DETAIL'),0) AS detail_attempts,
                       COALESCE(sum(completed_count) FILTER (WHERE run_type='DETAIL'),0) AS detail_parsed,
                       COALESCE(sum(skipped_count) FILTER (WHERE run_type='DETAIL'),0) AS detail_skipped,
                       COALESCE(sum(not_found_count) FILTER (WHERE run_type='DETAIL'),0) AS http_404,
                       COALESCE(sum(retry_count) FILTER (WHERE run_type='DETAIL'),0) AS retries,
                       COALESCE(sum(failed_count) FILTER (WHERE run_type='DETAIL'),0) AS failures
                  FROM scraping_job
                 WHERE COALESCE(started_at, created_at) >= (?::date::timestamp AT TIME ZONE 'Europe/Chisinau')
                 GROUP BY 1
                """, (org.springframework.jdbc.core.RowCallbackHandler) rs -> {
            DailyBuilder row = rows.computeIfAbsent(rs.getDate("metric_date").toLocalDate(), ignored -> new DailyBuilder());
            row.discoveryRuns = rs.getLong("discovery_runs");
            row.catalogCardsObserved = rs.getLong("cards_observed");
            row.newUniqueListings = rs.getLong("new_unique");
            row.rediscoveredListings = rs.getLong("rediscovered");
            row.incompleteDiscoveryRuns = rs.getLong("incomplete_discovery_runs");
            row.detailRuns = rs.getLong("detail_runs");
            row.detailAttempts = rs.getLong("detail_attempts");
            row.parsedListings = rs.getLong("detail_parsed");
            row.skippedListings = rs.getLong("detail_skipped");
            row.http404Responses = rs.getLong("http_404");
            row.retries = rs.getLong("retries");
            row.failures = rs.getLong("failures");
        }, Date.valueOf(queryStart));

        jdbc.query("""
                SELECT (occurred_at AT TIME ZONE 'Europe/Chisinau')::date AS metric_date,
                       count(*) FILTER (WHERE event_type='HTTP_404_OBSERVED') AS http_404_observations,
                       count(*) FILTER (WHERE event_type='UPDATED') AS payload_changes,
                       count(*) FILTER (WHERE event_type='DEACTIVATED') AS confirmed_deactivations
                  FROM property_listing_lifecycle_event
                 WHERE occurred_at >= (?::date::timestamp AT TIME ZONE 'Europe/Chisinau')
                 GROUP BY 1
                """, (org.springframework.jdbc.core.RowCallbackHandler) rs -> {
            DailyBuilder row = rows.computeIfAbsent(rs.getDate("metric_date").toLocalDate(), ignored -> new DailyBuilder());
            row.http404Observations = rs.getLong("http_404_observations");
            row.payloadChangeEvents = rs.getLong("payload_changes");
            row.confirmedDeactivations = rs.getLong("confirmed_deactivations");
        }, Date.valueOf(queryStart));

        jdbc.query("""
                WITH ordered_prices AS (
                    SELECT valid_from, amount, currency, price_basis,
                           lag(amount) OVER (PARTITION BY listing_id ORDER BY valid_from, id) AS previous_amount,
                           lag(currency) OVER (PARTITION BY listing_id ORDER BY valid_from, id) AS previous_currency,
                           lag(price_basis) OVER (PARTITION BY listing_id ORDER BY valid_from, id) AS previous_basis
                      FROM property_price_history
                )
                SELECT (valid_from AT TIME ZONE 'Europe/Chisinau')::date AS metric_date,
                       count(*) AS seller_price_changes
                  FROM ordered_prices
                 WHERE previous_amount IS NOT NULL
                   AND price_basis = previous_basis
                   AND (amount IS DISTINCT FROM previous_amount OR currency IS DISTINCT FROM previous_currency)
                   AND valid_from >= (?::date::timestamp AT TIME ZONE 'Europe/Chisinau')
                 GROUP BY 1
                """, (org.springframework.jdbc.core.RowCallbackHandler) rs -> rows.computeIfAbsent(rs.getDate("metric_date").toLocalDate(), ignored -> new DailyBuilder())
                .sellerPriceChanges = rs.getLong("seller_price_changes"), Date.valueOf(queryStart));

        Map<String, Long> availability = new LinkedHashMap<>();
        jdbc.query("SELECT availability_status, count(*) AS amount FROM property_listing GROUP BY availability_status ORDER BY availability_status",
                (org.springframework.jdbc.core.RowCallbackHandler) rs -> availability.put(rs.getString("availability_status"), rs.getLong("amount")));
        Long dueConfirmations = jdbc.queryForObject("""
                SELECT count(*) FROM property_listing
                 WHERE availability_status='SUSPECTED_UNAVAILABLE' AND is_active=TRUE
                   AND http_404_confirmation_count < 3
                """, Long.class);

        List<Long> baseline = rows.entrySet().stream()
                .filter(entry -> entry.getKey().isBefore(today) && !entry.getKey().isBefore(today.minusDays(7)))
                .map(Map.Entry::getValue)
                .filter(row -> row.detailAttempts >= 100)
                .map(row -> row.http404Responses)
                .sorted().toList();
        BigDecimal baselineMedian = median(baseline);
        List<DailyMetrics> daily = new ArrayList<>();
        for (int i = 0; i < days; i++) {
            LocalDate date = start.plusDays(i);
            DailyBuilder row = rows.getOrDefault(date, new DailyBuilder());
            List<String> flags = new ArrayList<>();
            if (row.incompleteDiscoveryRuns > 0) flags.add("DISCOVERY_INCOMPLETE");
            if (row.retries + row.failures > 0) flags.add("DETAIL_RETRY_OR_FAILURE");
            if (row.detailAttempts >= 100 && row.http404Responses >= 25 && baseline.size() >= 4
                    && baselineMedian != null
                    && BigDecimal.valueOf(row.http404Responses).compareTo(baselineMedian.multiply(BigDecimal.valueOf(2))) >= 0) {
                flags.add("HTTP_404_SPIKE_VS_7_DAY_MEDIAN");
            }
            BigDecimal notFoundRate = row.detailAttempts == 0 ? BigDecimal.ZERO
                    : BigDecimal.valueOf(row.http404Responses).multiply(BigDecimal.valueOf(100))
                    .divide(BigDecimal.valueOf(row.detailAttempts), 2, RoundingMode.HALF_UP);
            daily.add(new DailyMetrics(date, row.discoveryRuns, row.catalogCardsObserved, row.newUniqueListings,
                    row.rediscoveredListings, row.incompleteDiscoveryRuns, row.detailRuns, row.detailAttempts,
                    row.parsedListings, row.skippedListings, row.http404Responses, row.http404Observations,
                    row.retries, row.failures, row.payloadChangeEvents, row.sellerPriceChanges,
                    row.confirmedDeactivations, notFoundRate, flags));
        }
        return new CollectionMetrics(days, "Europe/Chisinau", "JOB_START_DATE_LOCAL", availability,
                dueConfirmations == null ? 0 : dueConfirmations, baselineMedian, daily);
    }

    private BigDecimal median(List<Long> sortedValues) {
        if (sortedValues.isEmpty()) return null;
        int middle = sortedValues.size() / 2;
        if (sortedValues.size() % 2 == 1) return BigDecimal.valueOf(sortedValues.get(middle));
        return BigDecimal.valueOf(sortedValues.get(middle - 1) + sortedValues.get(middle))
                .divide(BigDecimal.valueOf(2), 2, RoundingMode.HALF_UP);
    }

    private static final class DailyBuilder {
        long discoveryRuns, catalogCardsObserved, newUniqueListings, rediscoveredListings, incompleteDiscoveryRuns;
        long detailRuns, detailAttempts, parsedListings, skippedListings, http404Responses, http404Observations;
        long retries, failures, payloadChangeEvents, sellerPriceChanges, confirmedDeactivations;
    }

    public record DailyMetrics(LocalDate date, long discoveryRuns, long catalogCardsObserved,
                               long newUniqueListings, long rediscoveredListings,
                               long incompleteDiscoveryRuns, long detailRuns, long detailAttempts,
                               long parsedListings, long skippedListings, long http404Responses,
                               long http404Observations, long retries, long failures,
                               long normalizedPayloadChanges, long sellerPriceChanges,
                               long confirmedDeactivations, BigDecimal http404RatePercent,
                               List<String> qualityFlags) { }

    public record CollectionMetrics(int days, String timezone, String aggregationDateBasis,
                                    Map<String, Long> availabilityStatusCounts,
                                    long suspected404AwaitingConfirmation,
                                    BigDecimal sevenDay404ResponseMedian, List<DailyMetrics> daily) { }
}
