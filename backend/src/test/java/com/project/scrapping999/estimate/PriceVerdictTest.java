package com.project.scrapping999.estimate;

import static org.assertj.core.api.Assertions.assertThat;

import com.project.scrapping999.estimate.PriceVerdict.Level;
import org.junit.jupiter.api.Test;

class PriceVerdictTest {

    @Test
    void withinTenPercentIsTheMarketWhateverTheNeighbours() {
        assertThat(PriceVerdict.judge(109_000, 100_000, 95.0, true).level()).isEqualTo(Level.FAIR);
        assertThat(PriceVerdict.judge(90_500, 100_000, null, false).level()).isEqualTo(Level.FAIR);
    }

    @Test
    void strongLevelsNeedReliableEstimateAndAgreeingNeighbours() {
        assertThat(PriceVerdict.judge(125_000, 100_000, 90.0, true).level()).isEqualTo(Level.MUCH_ABOVE);
        assertThat(PriceVerdict.judge(75_000, 100_000, 10.0, true).level()).isEqualTo(Level.MUCH_BELOW);
        // Expensive or poorly supported estimates never get the strong level.
        assertThat(PriceVerdict.judge(125_000, 100_000, 90.0, false).level()).isEqualTo(Level.ABOVE);
        // Neighbours only mildly agree, or are unknown.
        assertThat(PriceVerdict.judge(125_000, 100_000, 60.0, true).level()).isEqualTo(Level.ABOVE);
        assertThat(PriceVerdict.judge(75_000, 100_000, null, true).level()).isEqualTo(Level.BELOW);
        assertThat(PriceVerdict.judge(115_000, 100_000, 80.0, true).level()).isEqualTo(Level.ABOVE);
        assertThat(PriceVerdict.judge(115_000, 100_000, 80.0, true).title()).isEqualTo("Немного выше рынка");
        // A large gap that cannot be confirmed is not called "slightly" and says why.
        var unconfirmed = PriceVerdict.judge(216_000, 100_000, null, false);
        assertThat(unconfirmed.title()).isEqualTo("Выше оценки модели");
        assertThat(unconfirmed.explanation()).contains("116%").contains("ненадёжная");
        assertThat(PriceVerdict.judge(75_000, 100_000, null, true).explanation()).contains("похожих объявлений рядом нет");
    }

    @Test
    void oppositeSignalsGiveNoVerdict() {
        var result = PriceVerdict.judge(113_000, 100_000, 46.0, true);
        assertThat(result.level()).isEqualTo(Level.CONFLICT);
        assertThat(result.signalsAgree()).isFalse();
        assertThat(PriceVerdict.judge(85_000, 100_000, 70.0, true).level()).isEqualTo(Level.CONFLICT);
        assertThat(result.diffPct()).isCloseTo(13.0, org.assertj.core.data.Offset.offset(1e-9));
    }
}
