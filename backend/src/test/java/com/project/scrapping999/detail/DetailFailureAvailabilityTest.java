package com.project.scrapping999.detail;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import com.project.scrapping999.catalog.CatalogContractException;
import com.project.scrapping999.discovery.*;
import com.project.scrapping999.domain.*;
import com.project.scrapping999.http.*;
import java.math.BigDecimal;
import java.net.URI;
import java.util.*;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.http.HttpHeaders;
import org.springframework.jdbc.core.JdbcTemplate;

class DetailFailureAvailabilityTest {
    @ParameterizedTest
    @ValueSource(strings = {"invalid200", "parserFailure", "network", "http503"})
    void unsuccessfulDetailNeitherRestoresNorCounts404(String failure) {
        var item = mock(ListingDiscoveryQueue.class);
        when(item.getId()).thenReturn(1L);
        when(item.getCanonicalUrl()).thenReturn("https://synthetic.invalid/detail/1");
        when(item.getPropertyCategory()).thenReturn(PropertyCategory.APARTMENT);
        var queue = mock(ListingDiscoveryQueueRepository.class);
        when(queue.findDetailCandidates(any())).thenReturn(List.of(item));
        var http = mock(CatalogHttpClient.class);
        var parser = mock(DetailPageParser.class);
        var normalizer = mock(PropertyNormalizer.class);
        if (failure.equals("network")) when(http.get(any())).thenThrow(new IllegalStateException("synthetic network failure"));
        else if (failure.equals("http503")) when(http.get(any())).thenThrow(new CatalogHttpException(URI.create("https://synthetic.invalid/detail/1"), 503));
        else {
            when(http.get(any())).thenReturn(new CatalogHttpResponse(200, HttpHeaders.EMPTY, "synthetic"));
            if (failure.equals("parserFailure")) when(parser.parse("synthetic")).thenThrow(new CatalogContractException("missing listing"));
            else {
                var location = new RawPropertyLocation(null,null,null,null,null,null,null,null,null,null,null);
                var raw = new RawPropertyListing("Invalid price",null,new RawPropertyPrice(BigDecimal.ZERO,"EUR",false),
                        OfferType.SALE,PropertyCategory.APARTMENT,PropertySubtype.APARTMENT,location,List.of(),List.of());
                when(parser.parse("synthetic")).thenReturn(raw);
                when(normalizer.normalize(raw,PropertyCategory.APARTMENT)).thenReturn(new NormalizedProperty(
                        PropertyCategory.APARTMENT,PropertySubtype.APARTMENT,"","",Map.of(),List.of(),List.of(),location));
            }
        }
        var persistence = mock(ListingPersistenceService.class);
        var availability = mock(ListingAvailabilityService.class);
        var rates = mock(BnmExchangeRateClient.class);
        var jdbc = mock(JdbcTemplate.class);
        when(jdbc.update(any(String.class), any(Object[].class))).thenReturn(1);
        when(jdbc.queryForList(any(String.class), eq(Long.class), any(), any(), any())).thenReturn(List.of(1L));
        var service = new DetailProcessingService(queue,http,parser,rates,normalizer,new ListingValidator(),
                persistence,availability,new DetailQueueLeaseService(jdbc),mock(ScrapingRunRepository.class));
        var result = service.process(1);
        assertThat(result.completed()).isZero();
        assertThat(result.notFound()).isZero();
        assertThat(result.failed()).isEqualTo(failure.equals("invalid200") || failure.equals("parserFailure") ? 1 : 0);
        assertThat(result.retried()).isEqualTo(failure.equals("network") || failure.equals("http503") ? 1 : 0);
        verifyNoInteractions(persistence,availability,rates);
        assertThat(mockingDetails(jdbc).getInvocations()).noneMatch(i -> i.getArguments().length > 0
                && i.getArgument(0) instanceof String sql && sql.contains("property_listing"));
    }
}
