package com.project.scrapping999.domain;

public enum DiscoveryQueueStatus {
    PENDING,
    PROCESSING,
    COMPLETED,
    RETRY,
    FAILED,
    NOT_FOUND,
    SKIPPED_UNSUPPORTED_OFFER_TYPE;

    public boolean isTerminal() {
        return this == COMPLETED
                || this == FAILED
                || this == NOT_FOUND
                || this == SKIPPED_UNSUPPORTED_OFFER_TYPE;
    }
}
