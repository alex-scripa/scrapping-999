package com.project.scrapping999.discovery;

import com.project.scrapping999.detail.DescriptionSanitizer;
import java.time.Clock;
import org.springframework.beans.factory.annotation.Autowired;
import java.time.Instant;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class DiscoveryUpsertService {

    private final ListingDiscoveryQueueRepository repository;
    private final Clock clock;

    @Autowired
    public DiscoveryUpsertService(ListingDiscoveryQueueRepository repository) {
        this(repository, Clock.systemUTC());
    }

    DiscoveryUpsertService(ListingDiscoveryQueueRepository repository, Clock clock) {
        this.repository = repository;
        this.clock = clock;
    }

    @Transactional
    public DiscoveryUpsertOutcome upsert(DiscoveryUpsertCommand command) {
        Instant discoveredAt = clock.instant();
        boolean alreadyKnown = repository.existsBySourceAndSourceListingId(command.source(), command.sourceListingId());
        int affectedRows = repository.upsert(
                command.source().name(),
                command.sourceListingId(),
                command.canonicalUrl(),
                DescriptionSanitizer.removeContacts(command.previewTitle()),
                command.previewPrice(),
                command.previewCurrency(),
                command.propertyCategory() == null ? null : command.propertyCategory().name(),
                command.previewOfferType() == null ? null : command.previewOfferType().name(),
                command.catalogSegment(),
                discoveredAt);
        if (affectedRows != 1) {
            throw new IllegalStateException("Discovery upsert affected " + affectedRows + " rows");
        }
        return alreadyKnown ? DiscoveryUpsertOutcome.REDISCOVERED : DiscoveryUpsertOutcome.INSERTED;
    }
}
