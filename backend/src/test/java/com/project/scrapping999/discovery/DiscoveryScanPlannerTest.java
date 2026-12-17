package com.project.scrapping999.discovery;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class DiscoveryScanPlannerTest {
    private final DiscoveryScanPlanner planner = new DiscoveryScanPlanner();
    private final Instant now = Instant.parse("2026-09-24T12:00:00Z");

    @Test
    void firstCatalogPassIsFull() {
        var plan = planner.plan(null, 25_000, now, Duration.ofHours(24), 100, 2);

        assertThat(plan.mode()).isEqualTo("FULL");
        assertThat(plan.startSkip()).isZero();
        assertThat(plan.targetTotalCount()).isEqualTo(25_000);
    }

    @Test
    void recentFullSweepUsesTailWithConfiguredOverlapAndPageAlignment() {
        var checkpoint = new DiscoverySegmentCheckpointService.Checkpoint(
                "APARTMENT_MOLDOVA", 25_022, now.minus(Duration.ofHours(2)), now.minus(Duration.ofHours(12)));

        var plan = planner.plan(checkpoint, 25_130, now, Duration.ofHours(24), 100, 2);

        assertThat(plan.mode()).isEqualTo("INCREMENTAL");
        assertThat(plan.startSkip()).isEqualTo(24_800);
        assertThat(plan.targetTotalCount()).isEqualTo(25_130);
    }

    @Test
    void catalogShrinkForcesFullReconciliation() {
        var checkpoint = new DiscoverySegmentCheckpointService.Checkpoint(
                "HOUSE_MOLDOVA", 6_700, now.minus(Duration.ofHours(2)), now.minus(Duration.ofHours(12)));

        var plan = planner.plan(checkpoint, 6_600, now, Duration.ofHours(24), 100, 2);

        assertThat(plan.mode()).isEqualTo("FULL");
        assertThat(plan.startSkip()).isZero();
    }

    @Test
    void elapsedFullSweepIntervalForcesFullReconciliation() {
        var checkpoint = new DiscoverySegmentCheckpointService.Checkpoint(
                "HOUSE_MOLDOVA", 6_700, now.minus(Duration.ofHours(25)), now.minus(Duration.ofHours(24)));

        var plan = planner.plan(checkpoint, 6_700, now, Duration.ofHours(24), 100, 2);

        assertThat(plan.mode()).isEqualTo("FULL");
    }
}
