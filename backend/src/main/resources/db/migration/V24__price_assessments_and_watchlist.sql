-- Model assessment of every active listing of a modelled segment, refreshed when the active model or the price changes.
-- Feeds the list of listings priced well below the market and its daily digest.
CREATE TABLE listing_price_assessment (
    listing_id        bigint PRIMARY KEY REFERENCES property_listing (id) ON DELETE CASCADE,
    model_key         text          NOT NULL,
    run_id            bigint        NOT NULL,
    asking_eur        numeric(14,2) NOT NULL,
    estimate_eur      numeric(14,2) NOT NULL,
    low_eur           numeric(14,2) NOT NULL,
    high_eur          numeric(14,2) NOT NULL,
    confidence        text          NOT NULL CHECK (confidence IN ('HIGH', 'MEDIUM', 'LOW')),
    share_cheaper_pct numeric(5,2),
    comparables       integer       NOT NULL,
    verdict           text          NOT NULL
        CHECK (verdict IN ('MUCH_BELOW', 'BELOW', 'FAIR', 'ABOVE', 'MUCH_ABOVE', 'CONFLICT')),
    diff_pct          numeric(8,2)  NOT NULL,
    signals_agree     boolean       NOT NULL,
    assessed_at       timestamptz   NOT NULL DEFAULT now()
);
CREATE INDEX listing_price_assessment_verdict ON listing_price_assessment (verdict, model_key, diff_pct);

-- Listings someone follows: a price change or removal is reported through the notification channels.
CREATE TABLE watched_listing (
    listing_id      bigint PRIMARY KEY REFERENCES property_listing (id) ON DELETE CASCADE,
    added_at        timestamptz   NOT NULL DEFAULT now(),
    price_at_add    numeric(14,2),
    last_price_eur  numeric(14,2),
    last_active     boolean       NOT NULL,
    last_change_at  timestamptz
);

-- Up to when each periodic message has been sent, so a restart neither repeats nor skips one.
CREATE TABLE notification_digest_state (
    kind        text PRIMARY KEY,
    sent_until  timestamptz NOT NULL
);
