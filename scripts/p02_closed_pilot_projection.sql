BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
SET LOCAL statement_timeout = '40s';
SET LOCAL TIME ZONE 'Europe/Bucharest';
SELECT jsonb_build_object('kind', 'capture', 'captured_at', transaction_timestamp());

WITH pilot AS (
    SELECT p.id, p.source_listing_id, p.first_seen_at, s.captured_at,
           s.typed_features AS features, s.raw_location AS geo,
           s.source_price_amount, s.source_currency, s.is_active
    FROM property_listing p
    JOIN LATERAL (
        SELECT * FROM property_listing_snapshot observation
        WHERE observation.listing_id = p.id
          AND observation.captured_at >= TIMESTAMPTZ '2026-11-09 00:00:00+02'
          AND observation.captured_at < TIMESTAMPTZ '2026-11-16 00:00:00+02'
        ORDER BY observation.captured_at DESC, observation.id DESC LIMIT 1
    ) s ON TRUE
    WHERE p.source = 'SOURCE_999_MD' AND p.property_type = 'APARTMENT'
      AND p.first_seen_at >= TIMESTAMPTZ '2026-11-09 00:00:00+02'
      AND p.first_seen_at < TIMESTAMPTZ '2026-11-16 00:00:00+02'
      AND s.offer_type = 'SALE'
    ORDER BY p.id LIMIT 5001
)
SELECT jsonb_build_object(
    'kind', 'candidate', 'source_listing_id', p.source_listing_id,
    'first_seen_at', p.first_seen_at, 'last_scraped_at', p.captured_at,
    'is_active', p.is_active, 'parse_status', 'PARSED',
    'source_price_amount', p.source_price_amount, 'sale_price', p.source_price_amount,
    'source_currency', p.source_currency, 'sale_currency', p.source_currency,
    'region', p.geo->>'region', 'city', p.geo->>'city', 'locality', p.geo->>'locality',
    'street', p.geo->>'street', 'street_number', p.geo->>'streetNumber',
    'latitude', p.geo->>'latitude', 'longitude', p.geo->>'longitude',
    'total_area_m2', p.features->'total_area_m2', 'rooms', p.features->'rooms',
    'floor', p.features->'floor', 'floors_total', p.features->'floors_total',
    'construction_year', p.features->'construction_year',
    'layout_type', p.features->>'layout_type', 'building_type', p.features->>'building_type',
    'location_precision', NULL,
    'object_ids', COALESCE(links.ids, '[]'::jsonb), 'linked_prior', COALESCE(links.prior, FALSE)
)
FROM pilot p
LEFT JOIN LATERAL (
    SELECT jsonb_agg(DISTINCT l.object_id::text) AS ids,
           bool_or(EXISTS (
               SELECT 1 FROM property_object_listing_link old
               JOIN property_listing pl ON pl.id = old.listing_id
               WHERE old.object_id = l.object_id
                 AND (pl.first_seen_at IS NULL OR pl.first_seen_at <= TIMESTAMPTZ '2026-11-10 19:29:50.843177+02')
           )) AS prior
    FROM property_object_listing_link l WHERE l.listing_id = p.id
) links ON TRUE
ORDER BY p.id;

SELECT jsonb_build_object(
    'kind', 'prior_observation', 'source_listing_id', p.source_listing_id,
    'region', s.raw_location->>'region', 'city', s.raw_location->>'city',
    'locality', s.raw_location->>'locality', 'street', s.raw_location->>'street',
    'street_number', s.raw_location->>'streetNumber',
    'latitude', s.raw_location->>'latitude', 'longitude', s.raw_location->>'longitude',
    'total_area_m2', s.typed_features->'total_area_m2', 'rooms', s.typed_features->'rooms',
    'floor', s.typed_features->'floor', 'floors_total', s.typed_features->'floors_total',
    'layout_type', s.typed_features->>'layout_type', 'building_type', s.typed_features->>'building_type',
    'location_precision', NULL
)
FROM property_listing_snapshot s
JOIN property_listing p ON p.id = s.listing_id
WHERE p.source = 'SOURCE_999_MD' AND p.property_type = 'APARTMENT'
  AND s.captured_at > TIMESTAMPTZ '2026-11-04 00:00:00+02'
  AND s.captured_at <= TIMESTAMPTZ '2026-11-10 19:29:50.843177+02'
ORDER BY s.id LIMIT 500001;

ROLLBACK;
