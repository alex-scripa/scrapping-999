package com.project.scrapping999.detail;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import ch.qos.logback.classic.Logger;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.read.ListAppender;
import com.project.scrapping999.config.ScrapingProperties;
import com.project.scrapping999.discovery.ListingDiscoveryQueueRepository;
import com.project.scrapping999.discovery.ScrapingRunRepository;
import com.project.scrapping999.domain.DiscoveryQueueStatus;
import com.project.scrapping999.domain.ListingDiscoveryQueue;
import com.project.scrapping999.domain.PropertyCategory;
import com.project.scrapping999.http.CatalogHttpClient;
import com.project.scrapping999.http.CatalogHttpResponse;
import java.net.URI;
import java.util.List;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpHeaders;

class BnmFailureContractTest {
    @ParameterizedTest
    @ValueSource(strings = {
            "<ValCurs Date='03.11.2026'><Valute><CharCode>USD</CharCode><Nominal>1</Nominal><Value>17</Value></Valute></ValCurs>",
            "<ValCurs><Valute>",
            "<ValCurs Date='03.11.2026'><Valute><CharCode>EUR</CharCode><Nominal>1</Nominal><Value>canary@example.invalid</Value></Valute></ValCurs>"
    })
    void invalidOrMissingRateRetriesWithoutPersistingOrExposingPayload(String bnmResponse) {
        URI detail = URI.create("https://fixture.invalid/detail/75");
        var item = mock(ListingDiscoveryQueue.class);
        when(item.getId()).thenReturn(75L);
        when(item.getCanonicalUrl()).thenReturn(detail.toString());
        when(item.getPropertyCategory()).thenReturn(PropertyCategory.APARTMENT);
        var queue = mock(ListingDiscoveryQueueRepository.class);
        when(queue.findTop400ByStatusOrderById(DiscoveryQueueStatus.PENDING)).thenReturn(List.of(item));
        var http = mock(CatalogHttpClient.class);
        when(http.get(eq(detail))).thenReturn(response("""
                <meta property="og:title" content="Synthetic apartment">
                <meta property="product:price:amount" content="1000">
                <meta property="product:price:currency" content="EUR">
                <div>Тип предложения:<span>Продам</span></div>
                <div>Тип:<span>Квартира</span></div>
                """));
        when(http.get(org.mockito.ArgumentMatchers.argThat(uri -> uri != null && "/bnm".equals(uri.getPath()))))
                .thenReturn(response(bnmResponse));
        var properties = new ScrapingProperties(null, null, null,
                new ScrapingProperties.Detail(false, 1, "https://fixture.invalid/bnm?date=%s"));
        var persistence = mock(ListingPersistenceService.class);
        var availability = mock(ListingAvailabilityService.class);
        var leases = mock(DetailQueueLeaseService.class);
        when(leases.claim(eq(75L), any(), any())).thenReturn(true);
        var service = new DetailProcessingService(queue, http, new DetailPageParser(new OfferTypeClassifier()),
                new BnmExchangeRateClient(http, properties), new PropertyNormalizer(new DescriptionSanitizer()),
                new ListingValidator(), persistence, availability, leases, mock(ScrapingRunRepository.class));
        Logger logger = (Logger) LoggerFactory.getLogger(DetailProcessingService.class);
        ListAppender<ILoggingEvent> capture = new ListAppender<>();
        capture.start();
        logger.addAppender(capture);
        try {
            assertThat(service.process(1).retried()).isEqualTo(1);
            verify(leases).complete(eq(75L), any(), any(), eq(DiscoveryQueueStatus.RETRY),
                    eq("Detail processing failed (IllegalStateException)"), any());
            verifyNoInteractions(persistence, availability);
            assertThat(capture.list).singleElement().satisfies(event -> {
                assertThat(event.getFormattedMessage()).contains("IllegalStateException").doesNotContain("canary");
                assertThat(event.getThrowableProxy()).isNull();
            });
        } finally {
            logger.detachAppender(capture);
            capture.stop();
        }
    }

    private static CatalogHttpResponse response(String body) {
        return new CatalogHttpResponse(200, HttpHeaders.EMPTY, body);
    }
}
