package com.project.scrapping999.detail;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import com.project.scrapping999.config.ScrapingProperties;
import com.project.scrapping999.http.CatalogHttpClient;
import com.project.scrapping999.http.CatalogHttpResponse;
import java.time.LocalDate;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.http.HttpHeaders;

class BnmRateDateTest {
    @Test
    void persistsFeedEffectiveDateAndNormalizesNominal() {
        var rate = client("03.11.2026", "10", "200").rateForToday("EUR");
        assertThat(rate.value()).isEqualByComparingTo("20");
        assertThat(rate.date()).isEqualTo(LocalDate.of(2026, 11, 3));
    }

    @ParameterizedTest
    @ValueSource(strings = {"", "31.02.2026", "01.01.2999"})
    void missingMalformedOrFutureDateIsRejected(String date) {
        assertThatThrownBy(() -> client(date, "1", "20").rateForToday("EUR"))
                .isInstanceOf(IllegalStateException.class).hasMessage("Unable to load BNM exchange rate");
    }

    @ParameterizedTest
    @ValueSource(strings = {"0", "-1"})
    void nonpositiveRateIsRejected(String value) {
        assertThatThrownBy(() -> client("03.11.2026", "1", value).rateForToday("EUR"))
                .isInstanceOf(IllegalStateException.class);
    }

    private static BnmExchangeRateClient client(String date, String nominal, String value) {
        var http = mock(CatalogHttpClient.class);
        when(http.get(any())).thenReturn(new CatalogHttpResponse(200, HttpHeaders.EMPTY,
                "<ValCurs Date='" + date + "'><Valute><CharCode>EUR</CharCode><Nominal>" + nominal
                        + "</Nominal><Value>" + value + "</Value></Valute></ValCurs>"));
        return new BnmExchangeRateClient(http, new ScrapingProperties(null, null, null,
                new ScrapingProperties.Detail(false, 1, "https://fixture.invalid/bnm?date=%s")));
    }
}
