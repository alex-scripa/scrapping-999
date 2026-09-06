-- Forward-only migration. The Phase 3 sale-only columns and tables are retained
-- for backwards compatibility; new processing writes the normalized model below.

ALTER TABLE property_listing DROP CONSTRAINT IF EXISTS ck_property_listing_offer_type;

-- Legacy Phase 3 columns remain readable, but new rental and sale processing must not
-- be forced to duplicate values into the obsolete sale-only representation.
ALTER TABLE property_listing
    ALTER COLUMN property_category DROP NOT NULL,
    ALTER COLUMN source_price_amount DROP NOT NULL,
    ALTER COLUMN source_currency DROP NOT NULL,
    ALTER COLUMN current_price_mdl DROP NOT NULL,
    ALTER COLUMN bnm_exchange_rate DROP NOT NULL,
    ALTER COLUMN bnm_rate_date DROP NOT NULL,
    ALTER COLUMN first_processed_at DROP NOT NULL,
    ALTER COLUMN last_processed_at DROP NOT NULL;

ALTER TABLE property_listing
    ADD COLUMN property_type VARCHAR(20),
    ADD COLUMN property_subtype VARCHAR(30) NOT NULL DEFAULT 'UNKNOWN',
    ADD COLUMN description_sanitized TEXT,
    ADD COLUMN description_language VARCHAR(12),
    ADD COLUMN published_at TIMESTAMPTZ,
    ADD COLUMN source_updated_at TIMESTAMPTZ,
    ADD COLUMN first_seen_at TIMESTAMPTZ,
    ADD COLUMN last_seen_at TIMESTAMPTZ,
    ADD COLUMN last_scraped_at TIMESTAMPTZ,
    ADD COLUMN is_active BOOLEAN NOT NULL DEFAULT TRUE,
    ADD COLUMN inactive_at TIMESTAMPTZ,
    ADD COLUMN missed_successful_runs INTEGER NOT NULL DEFAULT 0,
    ADD COLUMN content_fingerprint VARCHAR(64),
    ADD COLUMN parser_version VARCHAR(40),
    ADD COLUMN normalization_version VARCHAR(40),
    ADD COLUMN parse_status VARCHAR(30) NOT NULL DEFAULT 'PARSED',
    ADD COLUMN validation_errors JSONB NOT NULL DEFAULT '[]'::jsonb,
    ADD COLUMN country VARCHAR(100),
    ADD COLUMN region VARCHAR(150),
    ADD COLUMN city VARCHAR(150),
    ADD COLUMN locality VARCHAR(150),
    ADD COLUMN district VARCHAR(150),
    ADD COLUMN subdistrict VARCHAR(150),
    ADD COLUMN street VARCHAR(200),
    ADD COLUMN street_number VARCHAR(50),
    ADD COLUMN address_raw TEXT,
    ADD COLUMN latitude NUMERIC(10, 7),
    ADD COLUMN longitude NUMERIC(10, 7),
    ADD COLUMN location_precision VARCHAR(20) NOT NULL DEFAULT 'UNKNOWN',
    ADD COLUMN location_source VARCHAR(40),
    ADD COLUMN address_normalization_confidence NUMERIC(4, 3),
    ADD COLUMN location_confidence NUMERIC(4, 3),
    ADD COLUMN rooms INTEGER,
    ADD COLUMN bedrooms INTEGER,
    ADD COLUMN bathrooms INTEGER,
    ADD COLUMN total_area_m2 NUMERIC(12, 2),
    ADD COLUMN living_area_m2 NUMERIC(12, 2),
    ADD COLUMN kitchen_area_m2 NUMERIC(12, 2),
    ADD COLUMN land_area_m2 NUMERIC(14, 2),
    ADD COLUMN land_area_are NUMERIC(12, 2),
    ADD COLUMN floor INTEGER,
    ADD COLUMN floors_total INTEGER,
    ADD COLUMN construction_year INTEGER,
    ADD COLUMN ceiling_height_m NUMERIC(6, 2),
    ADD COLUMN housing_stock VARCHAR(100),
    ADD COLUMN building_type VARCHAR(100),
    ADD COLUMN developer VARCHAR(200),
    ADD COLUMN layout_type VARCHAR(100),
    ADD COLUMN condition_raw VARCHAR(200),
    ADD COLUMN condition_normalized VARCHAR(100),
    ADD COLUMN renovation_level VARCHAR(100),
    ADD COLUMN construction_stage VARCHAR(100),
    ADD COLUMN move_in_ready BOOLEAN,
    ADD COLUMN balcony_count INTEGER,
    ADD COLUMN loggia_count INTEGER,
    ADD COLUMN water_supply_type VARCHAR(100),
    ADD COLUMN sewerage_type VARCHAR(100),
    ADD COLUMN gas_supply VARCHAR(100),
    ADD COLUMN heating_type VARCHAR(100),
    ADD COLUMN seller_category VARCHAR(20),
    ADD COLUMN raw_attributes JSONB NOT NULL DEFAULT '[]'::jsonb,
    ADD COLUMN raw_amenities JSONB NOT NULL DEFAULT '[]'::jsonb,
    ADD COLUMN raw_location JSONB NOT NULL DEFAULT '{}'::jsonb,
    ADD COLUMN raw_listing_snapshot JSONB NOT NULL DEFAULT '{}'::jsonb,
    ADD COLUMN created_at TIMESTAMPTZ,
    ADD COLUMN updated_at TIMESTAMPTZ;

UPDATE property_listing
SET property_type = property_category,
    first_seen_at = first_processed_at,
    last_seen_at = last_processed_at,
    last_scraped_at = last_processed_at,
    created_at = first_processed_at,
    updated_at = last_processed_at
WHERE property_type IS NULL;

ALTER TABLE property_listing ALTER COLUMN property_type SET NOT NULL;

ALTER TABLE property_listing
    ADD CONSTRAINT ck_property_listing_property_type CHECK (property_type IN ('APARTMENT', 'HOUSE')),
    ADD CONSTRAINT ck_property_listing_offer_type_v2 CHECK (offer_type IN (
        'SALE', 'RENT_MONTHLY', 'RENT_DAILY', 'RENT_WEEKLY', 'RENT_LONG_TERM', 'RENT_OTHER',
        'WANTED_TO_BUY', 'WANTED_TO_RENT', 'EXCHANGE', 'SERVICE', 'OTHER_UNSUPPORTED', 'UNKNOWN'
    )),
    ADD CONSTRAINT ck_property_listing_location_precision CHECK (location_precision IN ('EXACT', 'STREET', 'DISTRICT', 'LOCALITY', 'APPROXIMATE', 'UNKNOWN')),
    ADD CONSTRAINT ck_property_listing_coordinates CHECK (
        (latitude IS NULL OR latitude BETWEEN -90 AND 90) AND
        (longitude IS NULL OR longitude BETWEEN -180 AND 180)
    );

CREATE TABLE property_sale_listing (
    listing_id BIGINT PRIMARY KEY REFERENCES property_listing(id) ON DELETE CASCADE,
    sale_price NUMERIC(14, 2) NOT NULL,
    currency VARCHAR(3) NOT NULL,
    price_mdl NUMERIC(16, 2) NOT NULL,
    price_eur NUMERIC(16, 2),
    price_per_m2 NUMERIC(16, 2),
    price_negotiable BOOLEAN,
    exchange_rate NUMERIC(16, 6) NOT NULL,
    exchange_rate_date DATE NOT NULL,
    exchange_rate_source VARCHAR(40) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    CONSTRAINT ck_property_sale_listing_currency CHECK (currency IN ('MDL', 'EUR', 'USD')),
    CONSTRAINT ck_property_sale_listing_price CHECK (sale_price > 0)
);

CREATE TABLE property_rental_listing (
    listing_id BIGINT PRIMARY KEY REFERENCES property_listing(id) ON DELETE CASCADE,
    rent_amount NUMERIC(14, 2) NOT NULL,
    currency VARCHAR(3) NOT NULL,
    rent_amount_mdl NUMERIC(16, 2) NOT NULL,
    rent_amount_eur NUMERIC(16, 2),
    rent_per_m2 NUMERIC(16, 2),
    rental_period_type VARCHAR(20) NOT NULL,
    deposit_amount NUMERIC(14, 2),
    deposit_currency VARCHAR(3),
    advance_months INTEGER,
    minimum_rental_period VARCHAR(100),
    utilities_included BOOLEAN,
    price_negotiable BOOLEAN,
    exchange_rate NUMERIC(16, 6) NOT NULL,
    exchange_rate_date DATE NOT NULL,
    exchange_rate_source VARCHAR(40) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    CONSTRAINT ck_property_rental_listing_currency CHECK (currency IN ('MDL', 'EUR', 'USD')),
    CONSTRAINT ck_property_rental_listing_period CHECK (rental_period_type IN ('PER_DAY', 'PER_WEEK', 'PER_MONTH', 'LONG_TERM', 'OTHER', 'UNKNOWN')),
    CONSTRAINT ck_property_rental_listing_price CHECK (rent_amount > 0)
);

CREATE TABLE property_price_history (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    listing_id BIGINT NOT NULL REFERENCES property_listing(id) ON DELETE CASCADE,
    amount NUMERIC(14, 2) NOT NULL,
    currency VARCHAR(3) NOT NULL,
    amount_mdl NUMERIC(16, 2) NOT NULL,
    amount_eur NUMERIC(16, 2),
    price_basis VARCHAR(20) NOT NULL,
    exchange_rate NUMERIC(16, 6) NOT NULL,
    exchange_rate_date DATE NOT NULL,
    exchange_rate_source VARCHAR(40) NOT NULL,
    valid_from TIMESTAMPTZ NOT NULL,
    valid_to TIMESTAMPTZ NOT NULL,
    observed_at TIMESTAMPTZ NOT NULL,
    CONSTRAINT ck_property_price_history_currency CHECK (currency IN ('MDL', 'EUR', 'USD')),
    CONSTRAINT ck_property_price_history_basis CHECK (price_basis IN ('TOTAL_SALE', 'RENT_PER_DAY', 'RENT_PER_WEEK', 'RENT_PER_MONTH', 'RENT_LONG_TERM', 'OTHER', 'UNKNOWN'))
);

CREATE TABLE property_listing_attribute (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    listing_id BIGINT NOT NULL REFERENCES property_listing(id) ON DELETE CASCADE,
    attribute_code VARCHAR(100) NOT NULL,
    raw_label TEXT NOT NULL,
    raw_value TEXT NOT NULL,
    normalized_text TEXT,
    normalized_number NUMERIC(16, 4),
    normalized_boolean BOOLEAN,
    normalized_date DATE,
    unit VARCHAR(30),
    value_type VARCHAR(20) NOT NULL,
    first_seen_at TIMESTAMPTZ NOT NULL,
    last_seen_at TIMESTAMPTZ NOT NULL,
    CONSTRAINT uk_property_listing_attribute_value UNIQUE (listing_id, attribute_code, raw_value),
    CONSTRAINT ck_property_listing_attribute_value_type CHECK (value_type IN ('TEXT', 'NUMBER', 'BOOLEAN', 'DATE', 'ENUM', 'MULTI_VALUE', 'UNKNOWN'))
);

CREATE TABLE property_listing_amenity (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    listing_id BIGINT NOT NULL REFERENCES property_listing(id) ON DELETE CASCADE,
    amenity_code VARCHAR(100) NOT NULL,
    raw_label TEXT NOT NULL,
    raw_value TEXT,
    normalized_boolean BOOLEAN,
    first_seen_at TIMESTAMPTZ NOT NULL,
    last_seen_at TIMESTAMPTZ NOT NULL,
    CONSTRAINT uk_property_listing_amenity UNIQUE (listing_id, amenity_code)
);

INSERT INTO property_sale_listing (
    listing_id, sale_price, currency, price_mdl, price_eur, exchange_rate, exchange_rate_date, exchange_rate_source, created_at, updated_at
)
SELECT id, source_price_amount, source_currency, current_price_mdl,
       CASE WHEN source_currency = 'EUR' THEN source_price_amount END,
       bnm_exchange_rate, bnm_rate_date, 'BNM', first_processed_at, last_processed_at
FROM property_listing
WHERE offer_type = 'SALE'
ON CONFLICT (listing_id) DO NOTHING;

INSERT INTO property_price_history (
    listing_id, amount, currency, amount_mdl, amount_eur, price_basis, exchange_rate, exchange_rate_date, exchange_rate_source, valid_from, valid_to, observed_at
)
SELECT property_listing_id, source_price_amount, source_currency, price_mdl,
       CASE WHEN source_currency = 'EUR' THEN source_price_amount END,
       'TOTAL_SALE', bnm_exchange_rate, bnm_rate_date, 'BNM', observed_from, observed_until, observed_until
FROM listing_price_history;

CREATE INDEX idx_property_listing_offer_type ON property_listing (offer_type);
CREATE INDEX idx_property_listing_property_type ON property_listing (property_type);
CREATE INDEX idx_property_listing_active ON property_listing (is_active);
CREATE INDEX idx_property_listing_city ON property_listing (city);
CREATE INDEX idx_property_listing_district ON property_listing (district);
CREATE INDEX idx_property_listing_street ON property_listing (street);
CREATE INDEX idx_property_listing_coordinates ON property_listing (latitude, longitude);
CREATE INDEX idx_property_listing_total_area ON property_listing (total_area_m2);
CREATE INDEX idx_property_listing_rooms ON property_listing (rooms);
CREATE INDEX idx_property_listing_last_seen ON property_listing (last_seen_at DESC);
CREATE INDEX idx_property_sale_listing_price_mdl ON property_sale_listing (price_mdl);
CREATE INDEX idx_property_rental_listing_price_mdl ON property_rental_listing (rent_amount_mdl);
CREATE INDEX idx_property_price_history_listing_period ON property_price_history (listing_id, valid_from DESC);
