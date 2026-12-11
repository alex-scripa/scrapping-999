package com.project.scrapping999.discovery;

import java.time.Duration;
import java.time.Instant;

/** Selects a tail scan or a periodic full reconciliation from persisted per-catalog state. */
public class DiscoveryScanPlanner {
    public Plan plan(DiscoverySegmentCheckpointService.Checkpoint checkpoint, long currentTotalCount,
                     Instant now, Duration fullSweepInterval, int batchSize, int overlapPages) {
        if (currentTotalCount < 0 || batchSize < 1 || overlapPages < 0
                || fullSweepInterval == null || fullSweepInterval.isNegative() || fullSweepInterval.isZero()) {
            throw new IllegalArgumentException("Invalid Discovery scan planning inputs");
        }
        boolean firstScan = checkpoint == null;
        boolean fullSweepDue = !firstScan && (checkpoint.lastFullSweepAt() == null
                || !checkpoint.lastFullSweepAt().plus(fullSweepInterval).isAfter(now));
        boolean catalogShrank = !firstScan && currentTotalCount < checkpoint.lastSuccessfulTotalCount();
        boolean fullSweep = firstScan || fullSweepDue || catalogShrank;
        if (fullSweep) return new Plan("FULL", 0, currentTotalCount);

        long overlapStart = Math.max(0L,
                checkpoint.lastSuccessfulTotalCount() - (long) overlapPages * batchSize);
        long alignedStart = (overlapStart / batchSize) * batchSize;
        return new Plan("INCREMENTAL", Math.toIntExact(alignedStart), currentTotalCount);
    }

    public record Plan(String mode, int startSkip, long targetTotalCount) {
        public boolean fullSweep() {
            return "FULL".equals(mode);
        }
    }
}
