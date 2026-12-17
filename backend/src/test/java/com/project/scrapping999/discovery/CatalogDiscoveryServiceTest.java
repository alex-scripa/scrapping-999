package com.project.scrapping999.discovery;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import com.project.scrapping999.catalog.CatalogBatch;
import com.project.scrapping999.catalog.CatalogClient;
import com.project.scrapping999.catalog.CatalogListing;
import com.project.scrapping999.catalog.CatalogRequest;
import com.project.scrapping999.config.ScrapingProperties;
import com.project.scrapping999.domain.ListingSource;
import com.project.scrapping999.domain.OfferType;
import com.project.scrapping999.domain.PropertyCategory;
import com.project.scrapping999.domain.ScrapingRun;
import com.project.scrapping999.discovery.DiscoverySegmentCheckpointService.Checkpoint;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Optional;
import org.junit.jupiter.api.Test;

class CatalogDiscoveryServiceTest {
    private final CatalogClient catalog = mock(CatalogClient.class);
    private final DiscoveryUpsertService upsert = mock(DiscoveryUpsertService.class);
    private final DiscoveryObservationService observations = mock(DiscoveryObservationService.class);
    private final ScrapingRunRepository runs = mock(ScrapingRunRepository.class);
    private final DiscoverySegmentCheckpointService checkpoints = mock(DiscoverySegmentCheckpointService.class);
    private final ScrapingProperties.CatalogSegment segment = new ScrapingProperties.CatalogSegment(
            "APARTMENT_MOLDOVA", ListingSource.SOURCE_999_MD, PropertyCategory.APARTMENT,
            OfferType.UNKNOWN, "https://999.md/ru/list/real-estate/apartments-and-rooms",
            1404, "SORT_ADS_DATE_ASC", true, null);

    @Test
    void failedDiscoveryStoresSanitizedErrorAndPreservesCheckpoint() {
        when(runs.save(any(ScrapingRun.class))).thenAnswer(invocation -> invocation.getArgument(0));
        when(catalog.discover(any())).thenThrow(new IllegalStateException("Failure canary@example.invalid"));
        org.assertj.core.api.Assertions.assertThatThrownBy(() -> service(2).discoverSegment(segment, 1))
                .isInstanceOf(IllegalStateException.class);
        var saved = org.mockito.ArgumentCaptor.forClass(ScrapingRun.class);
        verify(runs, org.mockito.Mockito.atLeastOnce()).save(saved.capture());
        org.assertj.core.api.Assertions.assertThat(saved.getAllValues()).allSatisfy(run ->
                org.assertj.core.api.Assertions.assertThat(
                        org.springframework.test.util.ReflectionTestUtils.getField(run, "errorInformation"))
                        .isEqualTo("Failure [removed-contact]"));
        verify(checkpoints, never()).recordSuccessfulScan(any(), org.mockito.ArgumentMatchers.anyLong(),
                org.mockito.ArgumentMatchers.anyBoolean(), any(), any());
        verify(upsert, never()).upsert(any());
    }

    @Test
    void fullScanUsesConfirmedEmptyPageWhenCatalogCountIsOneTooHigh() {
        when(checkpoints.find(segment.id())).thenReturn(Optional.empty());
        when(runs.save(any(ScrapingRun.class))).thenAnswer(invocation -> invocation.getArgument(0));
        when(catalog.discover(any(CatalogRequest.class)))
                .thenReturn(new CatalogBatch(3, List.of(new CatalogListing("1", "First"),
                                new CatalogListing("2", "Second"))))
                .thenReturn(new CatalogBatch(3, List.of()));
        CatalogDiscoveryService service = service(2);

        service.discoverSegment(segment, 1);

        verify(checkpoints).recordSuccessfulScan(eq(segment.id()), eq(2L), eq(true), any(Instant.class), org.mockito.ArgumentMatchers.isNull());
    }

    @Test
    void unexpectedlyEarlyEndOfIncrementalTailForcesNextPassToBeFull() {
        Instant now = Instant.now();
        Checkpoint checkpoint = new Checkpoint(segment.id(), 3, now.minusSeconds(60), now.minusSeconds(3600));
        when(checkpoints.find(segment.id())).thenReturn(Optional.of(checkpoint));
        when(runs.save(any(ScrapingRun.class))).thenAnswer(invocation -> invocation.getArgument(0));
        when(catalog.discover(any(CatalogRequest.class)))
                .thenReturn(new CatalogBatch(3, List.of(new CatalogListing("probe", "ignored"))))
                .thenReturn(new CatalogBatch(3, List.of(new CatalogListing("1", "First"),
                                new CatalogListing("2", "Second"))))
                .thenReturn(new CatalogBatch(3, List.of()));
        CatalogDiscoveryService service = service(2);

        service.discoverSegment(segment, 1);

        verify(checkpoints).requireFullSweep(segment.id(), null);
        verify(checkpoints, never()).recordSuccessfulScan(
                any(), org.mockito.ArgumentMatchers.anyLong(), org.mockito.ArgumentMatchers.anyBoolean(), any(), any());
    }

    @Test
    void cancellationDuringEmptyFetchDoesNotAdvanceCheckpoint() {
        when(runs.save(any(ScrapingRun.class))).thenAnswer(invocation -> invocation.getArgument(0));
        var cancelled = new java.util.concurrent.atomic.AtomicBoolean();
        when(catalog.discover(any())).thenAnswer(i -> {
            cancelled.set(true);
            return new CatalogBatch(0, List.of());
        });
        org.assertj.core.api.Assertions.assertThatThrownBy(() -> service(2).discoverConfiguredSegments(
                null, p -> {}, cancelled::get)).isInstanceOf(com.project.scrapping999.scraping.RunCancelledException.class);
        verify(checkpoints, never()).recordSuccessfulScan(any(), org.mockito.ArgumentMatchers.anyLong(),
                org.mockito.ArgumentMatchers.anyBoolean(), any(), any());
        verify(upsert, never()).upsert(any());
    }

    @Test
    void cancellationAfterFinalPageProgressDoesNotAdvanceCheckpoint() {
        when(runs.save(any(ScrapingRun.class))).thenAnswer(invocation -> invocation.getArgument(0));
        when(catalog.discover(any())).thenReturn(new CatalogBatch(1, List.of(new CatalogListing("1", "First"))));
        var cancelled = new java.util.concurrent.atomic.AtomicBoolean();
        org.assertj.core.api.Assertions.assertThatThrownBy(() -> service(2).discoverConfiguredSegments(
                null, p -> cancelled.set(true), cancelled::get)).isInstanceOf(com.project.scrapping999.scraping.RunCancelledException.class);
        verify(checkpoints, never()).recordSuccessfulScan(any(), org.mockito.ArgumentMatchers.anyLong(),
                org.mockito.ArgumentMatchers.anyBoolean(), any(), any());
    }

    @Test
    void cancellationAfterEmptyCatalogProgressDoesNotAdvanceCheckpointOrSucceed() {
        when(runs.save(any(ScrapingRun.class))).thenAnswer(invocation -> invocation.getArgument(0));
        when(catalog.discover(any())).thenReturn(new CatalogBatch(0, List.of()));
        var cancelled = new java.util.concurrent.atomic.AtomicBoolean();
        var callbacks = new java.util.concurrent.atomic.AtomicInteger();
        org.assertj.core.api.Assertions.assertThatThrownBy(() -> service(2).discoverConfiguredSegments(
                null, p -> { callbacks.incrementAndGet(); cancelled.set(true); }, cancelled::get))
                .isInstanceOf(com.project.scrapping999.scraping.RunCancelledException.class);
        org.assertj.core.api.Assertions.assertThat(callbacks.get()).isEqualTo(1);
        verify(checkpoints, never()).recordSuccessfulScan(any(), org.mockito.ArgumentMatchers.anyLong(),
                org.mockito.ArgumentMatchers.anyBoolean(), any(), any());
        verify(checkpoints, never()).requireFullSweep(any(), any());
        verify(upsert, never()).upsert(any());
        var saved = org.mockito.ArgumentCaptor.forClass(ScrapingRun.class);
        verify(runs, org.mockito.Mockito.atLeastOnce()).save(saved.capture());
        org.assertj.core.api.Assertions.assertThat(saved.getAllValues()).allSatisfy(run ->
                org.assertj.core.api.Assertions.assertThat(org.springframework.test.util.ReflectionTestUtils.getField(run, "status"))
                        .isEqualTo(com.project.scrapping999.domain.ScrapingRunStatus.CANCELLED));
    }

    private CatalogDiscoveryService service(int batchSize) {
        ScrapingProperties.Discovery discovery = new ScrapingProperties.Discovery(
                1, Duration.ZERO, 10, 100, batchSize, Duration.ofHours(24), 2, List.of(segment));
        ScrapingProperties properties = new ScrapingProperties(null,
                new ScrapingProperties.GraphQl("https://999.md/graphql", true), discovery, null);
        return new CatalogDiscoveryService(catalog, upsert, observations, runs, checkpoints, properties);
    }
}
