package com.project.scrapping999.detail;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import com.project.scrapping999.discovery.ListingDiscoveryQueueRepository;
import com.project.scrapping999.discovery.ScrapingRunRepository;
import com.project.scrapping999.domain.DiscoveryQueueStatus;
import com.project.scrapping999.domain.ListingDiscoveryQueue;
import com.project.scrapping999.domain.OfferType;
import com.project.scrapping999.domain.PropertyCategory;
import com.project.scrapping999.domain.PropertySubtype;
import com.project.scrapping999.http.CatalogHttpClient;
import com.project.scrapping999.http.CatalogHttpResponse;
import java.math.BigDecimal;
import java.util.Map;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.jdbc.core.JdbcTemplate;

class DetailProcessingServiceTest {
    @Test
    void wantedToRentIsSkippedAndNeverPersistedAsRentalSupply() {
        ListingDiscoveryQueue item = mock(ListingDiscoveryQueue.class);
        when(item.getId()).thenReturn(55L);
        when(item.getCanonicalUrl()).thenReturn("https://999.md/ru/55");
        when(item.getPropertyCategory()).thenReturn(PropertyCategory.APARTMENT);
        ListingDiscoveryQueueRepository queue = mock(ListingDiscoveryQueueRepository.class);
        when(queue.findTop400ByStatusOrderById(DiscoveryQueueStatus.PENDING)).thenReturn(List.of(item));
        CatalogHttpClient http = mock(CatalogHttpClient.class);
        when(http.get(any())).thenReturn(new CatalogHttpResponse(200, HttpHeaders.EMPTY, "unused"));
        DetailPageParser parser = mock(DetailPageParser.class);
        when(parser.parse("unused")).thenReturn(new RawPropertyListing("Сниму", null,
                new RawPropertyPrice(BigDecimal.ONE, "EUR", null), OfferType.WANTED_TO_RENT, PropertyCategory.APARTMENT,
                PropertySubtype.APARTMENT, new RawPropertyLocation(null, null, null, null, null, null, null, null, null, null, null), List.of(), List.of()));
        ListingPersistenceService persistence = mock(ListingPersistenceService.class);
        JdbcTemplate jdbc = mock(JdbcTemplate.class);
        DetailProcessingService service = new DetailProcessingService(queue, http, parser, mock(BnmExchangeRateClient.class),
                mock(PropertyNormalizer.class), mock(ListingValidator.class), persistence, jdbc, mock(ScrapingRunRepository.class));

        var result = service.process(1);

        assert result.skipped() == 1;
        verify(persistence, never()).persist(any(), any(), any(), any(), any(), any());
        verify(jdbc).update(eq("UPDATE listing_discovery_queue SET status=?, last_error=? WHERE id=?"),
                eq(DiscoveryQueueStatus.SKIPPED_UNSUPPORTED_OFFER_TYPE.name()), eq("unsupported_offer_type=WANTED_TO_RENT"), eq(55L));
    }

    @Test
    void unknownOfferTypeIsRetriedAndNeverPersisted() {
        ListingDiscoveryQueue item = mock(ListingDiscoveryQueue.class);
        when(item.getId()).thenReturn(56L);
        when(item.getCanonicalUrl()).thenReturn("https://999.md/ru/56");
        when(item.getPropertyCategory()).thenReturn(PropertyCategory.APARTMENT);
        ListingDiscoveryQueueRepository queue = mock(ListingDiscoveryQueueRepository.class);
        when(queue.findTop400ByStatusOrderById(DiscoveryQueueStatus.PENDING)).thenReturn(List.of(item));
        CatalogHttpClient http = mock(CatalogHttpClient.class);
        when(http.get(any())).thenReturn(new CatalogHttpResponse(200, HttpHeaders.EMPTY, "unused"));
        DetailPageParser parser = mock(DetailPageParser.class);
        when(parser.parse("unused")).thenReturn(new RawPropertyListing("Unknown", null, null,
                OfferType.UNKNOWN, PropertyCategory.APARTMENT, PropertySubtype.APARTMENT,
                new RawPropertyLocation(null, null, null, null, null, null, null, null, null, null, null), List.of(), List.of()));
        ListingPersistenceService persistence = mock(ListingPersistenceService.class);
        JdbcTemplate jdbc = mock(JdbcTemplate.class);
        DetailProcessingService service = new DetailProcessingService(queue, http, parser, mock(BnmExchangeRateClient.class),
                mock(PropertyNormalizer.class), mock(ListingValidator.class), persistence, jdbc, mock(ScrapingRunRepository.class));

        var result = service.process(1);

        assert result.retried() == 1;
        verify(persistence, never()).persist(any(), any(), any(), any(), any(), any());
        verify(jdbc).update(eq("UPDATE listing_discovery_queue SET status=?, last_error=? WHERE id=?"),
                eq(DiscoveryQueueStatus.RETRY.name()), eq("Listing offer type could not be classified authoritatively"), eq(56L));
    }

    @Test
    void monthlyRentIsAcceptedAsSupplyAndPersisted() {
        ListingDiscoveryQueue item = mock(ListingDiscoveryQueue.class);
        when(item.getId()).thenReturn(57L);
        when(item.getCanonicalUrl()).thenReturn("https://999.md/ru/57");
        when(item.getPropertyCategory()).thenReturn(PropertyCategory.APARTMENT);
        ListingDiscoveryQueueRepository queue = mock(ListingDiscoveryQueueRepository.class);
        when(queue.findTop400ByStatusOrderById(DiscoveryQueueStatus.PENDING)).thenReturn(List.of(item));
        CatalogHttpClient http = mock(CatalogHttpClient.class);
        when(http.get(any())).thenReturn(new CatalogHttpResponse(200, HttpHeaders.EMPTY, "unused"));
        DetailPageParser parser = mock(DetailPageParser.class);
        var page = new RawPropertyListing("Monthly rent", null,
                new RawPropertyPrice(BigDecimal.valueOf(750), "EUR", null), OfferType.RENT_MONTHLY,
                PropertyCategory.APARTMENT, PropertySubtype.APARTMENT,
                new RawPropertyLocation(null, null, null, null, null, null, null, null, null, null, null), List.of(), List.of());
        when(parser.parse("unused")).thenReturn(page);
        PropertyNormalizer normalizer = mock(PropertyNormalizer.class);
        var normalized = new NormalizedProperty(PropertyCategory.APARTMENT, PropertySubtype.APARTMENT,
                "", "", Map.of(), List.of(), List.of(), page.location());
        when(normalizer.normalize(page, PropertyCategory.APARTMENT)).thenReturn(normalized);
        ListingValidator validator = mock(ListingValidator.class);
        when(validator.validate(item.getCanonicalUrl(), page, normalized)).thenReturn(List.of());
        BnmExchangeRateClient rates = mock(BnmExchangeRateClient.class);
        when(rates.rateForToday("EUR")).thenReturn(new BnmExchangeRateClient.ExchangeRate(BigDecimal.ONE, java.time.LocalDate.now()));
        ListingPersistenceService persistence = mock(ListingPersistenceService.class);
        JdbcTemplate jdbc = mock(JdbcTemplate.class);
        DetailProcessingService service = new DetailProcessingService(queue, http, parser, rates, normalizer,
                validator, persistence, jdbc, mock(ScrapingRunRepository.class));

        var result = service.process(1);

        assert result.completed() == 1;
        verify(persistence).persist(eq(item), eq(page), eq(normalized), eq(List.of()), any(), any());
        verify(jdbc).update(eq("UPDATE listing_discovery_queue SET status=?, last_error=? WHERE id=?"),
                eq(DiscoveryQueueStatus.COMPLETED.name()), eq(null), eq(57L));
    }
}
