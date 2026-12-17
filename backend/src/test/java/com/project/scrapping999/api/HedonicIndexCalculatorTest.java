package com.project.scrapping999.api;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.Random;
import org.junit.jupiter.api.Test;

class HedonicIndexCalculatorTest {

    /**
     * True constant-quality prices rise 1% per week, while the mix shifts towards cheap districts and
     * small flats. A raw median would understate the rise; the hedonic index must recover about +1%/week.
     */
    @Test
    void recoversConstantQualityTrendDespiteCompositionShift() {
        Random random = new Random(42);
        LocalDate start = LocalDate.of(2026, 9, 28);
        List<HedonicIndexCalculator.Observation> rows = new ArrayList<>();
        for (int w = 0; w < 6; w++) {
            for (int i = 0; i < 200; i++) {
                boolean cheap = random.nextDouble() < 0.2 + 0.1 * w;
                String district = cheap ? "Ботаника" : "Центр";
                double area = cheap ? 40 + random.nextDouble() * 20 : 60 + random.nextDouble() * 40;
                String rooms = area < 55 ? "1" : area < 75 ? "2" : "3";
                double logPrice = Math.log(2000) + Math.log(area) + (cheap ? -0.3 : 0) + w * Math.log(1.01)
                        + random.nextGaussian() * 0.05;
                rows.add(new HedonicIndexCalculator.Observation(start.plusWeeks(w), logPrice, Math.log(area),
                        List.of(rooms, district)));
            }
        }

        var result = HedonicIndexCalculator.fit(rows);

        assertThat(result.weeks()).hasSize(6);
        assertThat(result.weeks().getFirst().index()).isEqualTo(100.0);
        var last = result.weeks().getLast();
        assertThat(last.index()).isBetween(104.0, 106.2);
        assertThat(last.low90()).isLessThan(last.index());
        assertThat(last.high90()).isGreaterThan(last.index());
        assertThat(result.r2()).isGreaterThan(0.9);
    }

    @Test
    void identicalDummyColumnsDoNotBreakTheFit() {
        LocalDate start = LocalDate.of(2026, 9, 28);
        List<HedonicIndexCalculator.Observation> rows = new ArrayList<>();
        for (int w = 0; w < 3; w++) {
            for (int i = 0; i < 120; i++) {
                // Both attributes are missing on exactly the same rows, so their dummies are identical columns.
                boolean missing = i % 3 == 0;
                rows.add(new HedonicIndexCalculator.Observation(start.plusWeeks(w), 11 + w * 0.01 + (missing ? 0.1 : 0),
                        Math.log(50 + i % 10), java.util.Arrays.asList(missing ? null : "a", missing ? null : "b")));
            }
        }

        var result = HedonicIndexCalculator.fit(rows);

        assertThat(result.weeks()).hasSize(3);
        assertThat(result.weeks().getLast().index()).isBetween(101.5, 102.5);
    }

    @Test
    void dropsWeeksWithTooFewRowsAndPoolsRareLevels() {
        LocalDate start = LocalDate.of(2026, 9, 28);
        List<HedonicIndexCalculator.Observation> rows = new ArrayList<>();
        for (int w = 0; w < 3; w++) {
            int count = w == 2 ? 3 : 100;
            for (int i = 0; i < count; i++) {
                String level = i == 0 ? "rare-" + w : "common";
                rows.add(new HedonicIndexCalculator.Observation(start.plusWeeks(w), 11 + w * 0.02 + (i % 7) * 0.01,
                        Math.log(50 + i % 10), List.of(level)));
            }
        }

        var result = HedonicIndexCalculator.fit(rows);

        assertThat(result.weeks()).extracting(HedonicIndexCalculator.WeekIndex::week)
                .containsExactly(start, start.plusWeeks(1));
        assertThat(result.weeks().getLast().index()).isBetween(101.5, 102.5);
    }
}
