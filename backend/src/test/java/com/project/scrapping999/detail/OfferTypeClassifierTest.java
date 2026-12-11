package com.project.scrapping999.detail;

import static org.assertj.core.api.Assertions.assertThat;

import com.project.scrapping999.domain.OfferType;
import org.junit.jupiter.api.Test;

class OfferTypeClassifierTest {
    private final OfferTypeClassifier classifier = new OfferTypeClassifier();

    @Test
    void doesNotTreatWantedToRentAsRentalSupply() {
        assertThat(classifier.classify("Сниму в аренду")).isEqualTo(OfferType.WANTED_TO_RENT);
        assertThat(classifier.classify("Сдам посуточно")).isEqualTo(OfferType.RENT_DAILY);
        assertThat(classifier.classify("Сдаю посуточно")).isEqualTo(OfferType.RENT_DAILY);
        assertThat(classifier.classify("Сдаю помесячно")).isEqualTo(OfferType.RENT_MONTHLY);
        assertThat(classifier.classify("Меняю")).isEqualTo(OfferType.EXCHANGE);
    }
}
