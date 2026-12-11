package com.project.scrapping999.detail;

import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.project.scrapping999.catalog.CatalogContractException;
import com.project.scrapping999.domain.PropertyCategory;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class DetailSourceContractTest {
    @ParameterizedTest
    @CsvSource({
            "0,EUR,47,28,Listing price must be positive",
            "1000,XYZ,47,28,Listing currency is unsupported",
            "1000,EUR,91,28,Listing latitude is invalid",
            "1000,EUR,47,181,Listing longitude is invalid",
            "oops,EUR,47,28,Detail page contains an invalid structured price"
    })
    void invalidSourceFactsAreRejectedBeforePersistence(String amount, String currency, String lat, String lon,
                                                        String expectedError) {
        String html = """
                <meta property="product:price:amount" content="%s">
                <meta property="product:price:currency" content="%s">
                <meta name="geo.position" content="%s,%s">
                <div>Тип предложения:<span>Продам</span></div>
                <div>Тип:<span>Квартира</span></div>
                """.formatted(amount, currency, lat, lon);
        var parser = new DetailPageParser(new OfferTypeClassifier());
        var normalizer = new PropertyNormalizer(new DescriptionSanitizer());
        assertThatThrownBy(() -> {
            var raw = parser.parse(html);
            new ListingValidator().validate("https://fixture.invalid/1", raw,
                    normalizer.normalize(raw, PropertyCategory.APARTMENT));
        }).isInstanceOf(CatalogContractException.class).hasMessage(expectedError);
    }
}
