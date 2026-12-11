-- Локальная выгрузка OSM: только выбранные объекты инфраструктуры, без данных участников OSM.
CREATE TABLE osm_poi (
    osm_type VARCHAR(8) NOT NULL,
    osm_id BIGINT NOT NULL,
    category VARCHAR(24) NOT NULL,
    latitude NUMERIC(10, 7) NOT NULL,
    longitude NUMERIC(10, 7) NOT NULL,
    PRIMARY KEY (osm_type, osm_id, category),
    CONSTRAINT ck_osm_poi_type CHECK (osm_type IN ('NODE', 'WAY', 'RELATION')),
    CONSTRAINT ck_osm_poi_category CHECK (category IN (
        'SCHOOL', 'KINDERGARTEN', 'TRANSPORT', 'SUPERMARKET',
        'PHARMACY', 'PARK', 'HEALTHCARE'
    ))
);

CREATE INDEX idx_osm_poi_lat_lon ON osm_poi (latitude, longitude);
CREATE INDEX idx_osm_poi_category ON osm_poi (category);

CREATE TABLE osm_poi_dataset (
    sha256 VARCHAR(64) PRIMARY KEY,
    source_file VARCHAR(255) NOT NULL,
    imported_at TIMESTAMPTZ NOT NULL,
    poi_count INTEGER NOT NULL
);

-- Цена соседей относится к моменту последнего снимка объявления, а не к текущей дате.
-- Она не содержит цену самого объявления или известных дубликатов того же объекта.
CREATE TABLE property_model_geo_feature (
    listing_id BIGINT PRIMARY KEY REFERENCES property_listing(id) ON DELETE CASCADE,
    method_version VARCHAR(40) NOT NULL,
    feature_as_of TIMESTAMPTZ NOT NULL,
    osm_dataset_sha256 VARCHAR(64) NOT NULL REFERENCES osm_poi_dataset(sha256),
    comparable_count_500m INTEGER NOT NULL,
    comparable_count_1km INTEGER NOT NULL,
    comparable_count_3km INTEGER NOT NULL,
    median_price_per_m2_500m_mdl NUMERIC(16, 2),
    median_price_per_m2_1km_mdl NUMERIC(16, 2),
    median_price_per_m2_3km_mdl NUMERIC(16, 2),
    nearest_school_m INTEGER,
    nearest_kindergarten_m INTEGER,
    nearest_transport_m INTEGER,
    nearest_supermarket_m INTEGER,
    nearest_pharmacy_m INTEGER,
    nearest_park_m INTEGER,
    nearest_healthcare_m INTEGER,
    school_count_1km INTEGER NOT NULL,
    kindergarten_count_1km INTEGER NOT NULL,
    transport_count_1km INTEGER NOT NULL,
    supermarket_count_1km INTEGER NOT NULL,
    pharmacy_count_1km INTEGER NOT NULL,
    park_count_1km INTEGER NOT NULL,
    healthcare_count_1km INTEGER NOT NULL,
    computed_at TIMESTAMPTZ NOT NULL
);

CREATE INDEX idx_property_model_geo_feature_as_of ON property_model_geo_feature (feature_as_of);
