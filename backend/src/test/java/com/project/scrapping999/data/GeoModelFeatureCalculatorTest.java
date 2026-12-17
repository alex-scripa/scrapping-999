package com.project.scrapping999.data;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class GeoModelFeatureCalculatorTest {
    private static final Instant EARLY = Instant.parse("2026-09-01T00:00:00Z");
    private static final Instant TARGET_TIME = Instant.parse("2026-09-10T00:00:00Z");
    private static final Instant FUTURE = Instant.parse("2026-09-11T00:00:00Z");

    @Test
    void excludesSelfDuplicatesOtherOffersAndFuturePrices() {
        List<GeoModelFeatureCalculator.Listing> listings = List.of(
                listing(1, 47.000, 10L),
                listing(2, 47.001, 2L), listing(3, 47.002, 3L),
                listing(4, 47.003, 4L), listing(5, 47.001, 10L),
                listing(6, 47.001, 6L), listing(7, 47.001, 7L),
                listing(8, 47.015, 8L), listing(9, 47.001, 9L));
        List<GeoModelFeatureCalculator.Observation> observations = new ArrayList<>(List.of(
                observation(1, 1, EARLY, "SALE", 100_000),
                observation(2, 2, EARLY, "SALE", 200_000),
                observation(3, 3, EARLY, "SALE", 300_000),
                observation(4, 4, EARLY, "SALE", 400_000),
                observation(5, 5, EARLY, "SALE", 900_000),
                observation(6, 6, EARLY, "RENT_MONTHLY", 100_000),
                observation(7, 8, EARLY, "SALE", 500_000),
                observation(8, 7, FUTURE, "SALE", 1_000_000),
                observation(9, 9, TARGET_TIME, "SALE", 1_000_000),
                observation(10, 1, TARGET_TIME, "SALE", 700_000)));
        var result = new GeoModelFeatureCalculator().calculate(listings, observations, List.of(
                new GeoModelFeatureCalculator.Poi(GeoModelFeatureCalculator.Category.SCHOOL, 47.005, 28.0),
                new GeoModelFeatureCalculator.Poi(GeoModelFeatureCalculator.Category.PARK, 47.020, 28.0),
                new GeoModelFeatureCalculator.Poi(GeoModelFeatureCalculator.Category.TRANSPORT, 47.001, 28.0),
                new GeoModelFeatureCalculator.Poi(GeoModelFeatureCalculator.Category.PHARMACY, 47.003, 28.0)));
        var target = result.stream().filter(item -> item.listingId() == 1).findFirst().orElseThrow();

        assertThat(target.asOf()).isEqualTo(TARGET_TIME);
        assertThat(target.comparableCounts()).containsExactly(3, 3, 4);
        assertThat(target.medianPrices()).containsExactly(3_000.0, 3_000.0, 3_500.0);
        assertThat(target.nearestMeters().get(GeoModelFeatureCalculator.Category.SCHOOL)).isBetween(550, 560);
        assertThat(target.poiCounts1km().get(GeoModelFeatureCalculator.Category.SCHOOL)).isEqualTo(1);
        assertThat(target.poiCounts1km().get(GeoModelFeatureCalculator.Category.PARK)).isZero();
        assertThat(target.poiCountBands().get(GeoModelFeatureCalculator.Category.SCHOOL)).containsExactly(0, 0, 1);
        assertThat(target.poiCountBands().get(GeoModelFeatureCalculator.Category.TRANSPORT)).containsExactly(1, 0, 0);
        assertThat(target.poiCountBands().get(GeoModelFeatureCalculator.Category.PHARMACY)).containsExactly(0, 1, 0);
    }

    @Test
    void returnsNullMedianWhenTooFewComparables() {
        var result = new GeoModelFeatureCalculator().calculate(
                List.of(listing(1, 47.000, null), listing(2, 47.001, null)),
                List.of(observation(1, 2, EARLY, "SALE", 200_000),
                        observation(2, 1, TARGET_TIME, "SALE", 100_000)),
                List.of());
        var target = result.stream().filter(item -> item.listingId() == 1).findFirst().orElseThrow();
        assertThat(target.comparableCounts()).containsExactly(1, 1, 1);
        assertThat(target.medianPrices()).containsExactly(null, null, null);
        assertThat(target.nearestMeters()).isEmpty();
    }

    @Test
    void deactivationEventRemovesCandidateBeforeTargetDate() {
        var result = new GeoModelFeatureCalculator().calculate(
                List.of(listing(1, 47.000, null), listing(2, 47.001, null)),
                List.of(observation(1, 2, EARLY, "SALE", 200_000),
                        new GeoModelFeatureCalculator.Observation(-1, 2,
                                Instant.parse("2026-09-05T00:00:00Z"), "UNKNOWN", null, false, false),
                        observation(2, 1, TARGET_TIME, "SALE", 100_000)),
                List.of());
        var target = result.stream().filter(item -> item.listingId() == 1).findFirst().orElseThrow();
        assertThat(target.comparableCounts()).containsExactly(0, 0, 0);
    }

    @Test
    void usesHistoricalCoordinatesAndAreaInsteadOfCurrentValues() {
        var oldCandidate = new GeoModelFeatureCalculator.Observation(1, 2, EARLY,
                "SALE", 200_000.0, true, true, 100.0, 47.001, 28.0);
        var result = new GeoModelFeatureCalculator().calculate(
                List.of(listing(1, 47.000, null),
                        new GeoModelFeatureCalculator.Listing(2, "APARTMENT", 400, 47.100, 28.0, null)),
                List.of(oldCandidate, observation(2, 1, TARGET_TIME, "SALE", 100_000)), List.of());
        var target = result.stream().filter(item -> item.listingId() == 1).findFirst().orElseThrow();
        assertThat(target.comparableCounts()).containsExactly(1, 1, 1);
    }

    @Test
    void createsRecentAndStructurallySimilarComparableFeatures() {
        var listings = List.of(listing(1, 47.000, null), listing(2, 47.001, null),
                listing(3, 47.002, null), listing(4, 47.003, null), listing(5, 47.004, null));
        var observations = List.of(
                richObservation(2, 2, Instant.parse("2026-09-01T00:00:00Z"), 100_000, 2, "PANEL", "GOOD"),
                richObservation(3, 3, Instant.parse("2026-08-20T00:00:00Z"), 300_000, 2, "PANEL", "GOOD"),
                richObservation(4, 4, Instant.parse("2026-08-01T00:00:00Z"), 500_000, 2, "PANEL", "GOOD"),
                richObservation(5, 5, Instant.parse("2026-09-05T00:00:00Z"), 400_000, 3, "PANEL", "GOOD"),
                new GeoModelFeatureCalculator.Observation(1, 1, TARGET_TIME, "SALE", 700_000.0, true,
                        true, 100.0, 47.000, 28.0, TARGET_TIME, 2, "PANEL", "GOOD"));

        var target = new GeoModelFeatureCalculator().calculate(listings, observations, List.of()).stream()
                .filter(item -> item.listingId() == 1).findFirst().orElseThrow();

        assertThat(target.comparableCounts()).containsExactly(4, 4, 4);
        assertThat(target.windowComparableCounts()[0]).containsExactly(3, 3, 3);
        assertThat(target.windowComparableCounts()[1]).containsExactly(4, 4, 4);
        assertThat(target.windowComparableCounts()[2]).containsExactly(4, 4, 4);
        assertThat(target.windowMedianPrices()[0][0]).isEqualTo(3_000.0);
        assertThat(target.windowMedianPrices()[1][0]).isEqualTo(3_500.0);
        assertThat(target.similarComparableCounts()).containsExactly(3, 3, 3);
        assertThat(target.similarMedianPrices()).containsExactly(3_000.0, 3_000.0, 3_000.0);
        assertThat(target.youngestComparableAges()).containsExactly(5, 5, 5);
        assertThat(target.medianComparableAges()).containsExactly(15, 15, 15);
        assertThat(target.weightedMedianPrices()).doesNotContainNull();
    }

    private GeoModelFeatureCalculator.Observation richObservation(long id, long listingId, Instant priceAsOf,
                                                                  double price, int rooms,
                                                                  String building, String condition) {
        return new GeoModelFeatureCalculator.Observation(id, listingId, priceAsOf, "SALE", price, true,
                true, 100.0, 47.0 + listingId * 0.0008, 28.0, priceAsOf, rooms, building, condition);
    }

    private GeoModelFeatureCalculator.Listing listing(long id, double latitude, Long objectId) {
        return new GeoModelFeatureCalculator.Listing(id, "APARTMENT", 100, latitude, 28.0, objectId);
    }

    private GeoModelFeatureCalculator.Observation observation(long id, long listingId, Instant at,
                                                               String offer, double price) {
        return new GeoModelFeatureCalculator.Observation(id, listingId, at, offer, price, true);
    }
}
