package com.project.scrapping999.data;

import java.time.Duration;
import java.time.Instant;
import org.springframework.stereotype.Service;

/** Последовательный идемпотентный пересчёт производных слоёв данных. */
@Service
public class DataIntelligenceService {
    private final DataHistoryBackfillService history;
    private final DerivedFeatureService features;
    private final GeoEnrichmentService geography;
    private final DuplicateDetectionService duplicates;
    private final DatasetProfileService profiles;
    private final DataIntelligenceQueryService queries;

    public DataIntelligenceService(DataHistoryBackfillService history, DerivedFeatureService features,
                                   GeoEnrichmentService geography, DuplicateDetectionService duplicates,
                                   DatasetProfileService profiles, DataIntelligenceQueryService queries) {
        this.history = history;
        this.features = features;
        this.geography = geography;
        this.duplicates = duplicates;
        this.profiles = profiles;
        this.queries = queries;
    }

    public RebuildResult rebuild() {
        Instant started = Instant.now();
        var historyResult = history.ensureCoverage();
        int featureRows = features.rebuild();
        var geoResult = geography.rebuild();
        var duplicateResult = duplicates.rebuild();
        var profile = profiles.generate();
        return new RebuildResult(Duration.between(started, Instant.now()).toMillis(), historyResult,
                featureRows, geoResult, duplicateResult, profile, queries.overview());
    }

    public record RebuildResult(long durationMs, DataHistoryBackfillService.HistoryBackfillResult history,
                                long featureRows, GeoEnrichmentService.GeoRebuildResult geography,
                                DuplicateDetectionService.DuplicateRebuildResult duplicates,
                                DatasetProfileService.DatasetProfile datasetProfile,
                                DataIntelligenceQueryService.IntelligenceOverview overview) { }
}
