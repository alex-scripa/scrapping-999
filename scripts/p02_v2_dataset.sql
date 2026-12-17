-- P-02 v2: read-only dataset of one segment from the full listing table.
-- psql variables: property_type (APARTMENT/HOUSE) and offer_type (SALE/RENT_MONTHLY/...).
-- Asking price converted to EUR at the NBM rate of the listing (all currencies); active and inactive listings.
-- No addresses, source IDs, photos or contacts are exported. The sanitized description is exported only
-- to derive yes/no facts (heating, parking, ...); it never becomes a model feature itself.
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;
SET LOCAL statement_timeout = '120s';
COPY (
  SELECT
    p.id AS row_key,
    COALESCE(l.object_id::text, 'L' || p.id) AS object_key,
    p.first_seen_at,
    p.last_seen_at,
    p.is_active,
    COALESCE(s.price_eur, r.rent_amount_eur) AS target_eur,
    p.total_area_m2, p.rooms, p.floor, p.floors_total,
    p.bathrooms, p.balcony_count, p.ceiling_height_m,
    -- living/kitchen area are only present in typed snapshot features
    NULLIF(snap.typed_features->>'living_area_m2', '')::numeric AS living_area_m2,
    NULLIF(snap.typed_features->>'kitchen_area_m2', '')::numeric AS kitchen_area_m2,
    p.housing_stock, p.building_type, p.layout_type, p.condition_normalized,
    p.renovation_level, p.move_in_ready, p.seller_category, p.heating_type,
    NULLIF(p.region, '') AS region, NULLIF(p.city, '') AS city, NULLIF(p.district, '') AS district,
    p.land_area_m2,
    p.gas_supply,
    p.water_supply_type,
    p.sewerage_type,
    p.property_subtype,
    p.description_sanitized AS description,
    p.latitude, p.longitude, p.location_precision
  FROM property_listing p
  LEFT JOIN property_sale_listing s ON s.listing_id = p.id AND p.offer_type = 'SALE'
  LEFT JOIN property_rental_listing r ON r.listing_id = p.id AND p.offer_type <> 'SALE'
  LEFT JOIN LATERAL (
    SELECT min(object_id) AS object_id FROM property_object_listing_link WHERE listing_id = p.id
  ) l ON TRUE
  LEFT JOIN LATERAL (
    SELECT typed_features FROM property_listing_snapshot
     WHERE listing_id = p.id ORDER BY captured_at DESC, id DESC LIMIT 1
  ) snap ON TRUE
  WHERE p.source = 'SOURCE_999_MD'
    AND p.property_type = :'property_type'
    AND p.offer_type = :'offer_type'
    AND p.parse_status = 'PARSED'
    AND COALESCE(s.price_eur, r.rent_amount_eur) IS NOT NULL
  ORDER BY p.id  -- stable order: training depends on it
) TO STDOUT WITH (FORMAT csv, HEADER true);
ROLLBACK;
