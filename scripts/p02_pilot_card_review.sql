BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
SET LOCAL statement_timeout = '12s';
SET LOCAL TIME ZONE 'Europe/Bucharest';

\if :{?pilot_bundle}
SELECT jsonb_build_object('projection_captured_at', transaction_timestamp());
\endif

WITH candidates AS (
    SELECT p.id, p.source_listing_id, p.first_seen_at, p.last_scraped_at,
           p.parse_status, p.source_price_amount, p.source_currency,
           s.sale_price, s.currency AS sale_currency, p.region, p.city,
           p.locality, p.street, p.street_number, p.latitude, p.longitude,
           p.total_area_m2, p.rooms, p.floor, p.floors_total, p.construction_year,
           p.layout_type, p.building_type, p.location_precision
    FROM public.property_listing p
    LEFT JOIN public.property_sale_listing s ON s.listing_id = p.id
    WHERE p.source = 'SOURCE_999_MD'
      AND p.property_type = 'APARTMENT'
      AND p.offer_type = 'SALE'
      AND p.availability_status = 'ACTIVE'
      AND p.first_seen_at >= TIMESTAMPTZ '2026-11-09 00:00:00+02'
      AND p.first_seen_at < TIMESTAMPTZ '2026-11-16 00:00:00+02'
    ORDER BY p.id
    LIMIT 5001
)
SELECT (to_jsonb(c) - 'id') || jsonb_build_object(
    'object_ids', COALESCE(links.object_ids, '[]'::jsonb),
    'linked_prior', COALESCE(links.linked_prior, FALSE)
)
FROM candidates c
LEFT JOIN LATERAL (
    SELECT jsonb_agg(DISTINCT l.object_id::text) AS object_ids,
           bool_or(EXISTS (
               SELECT 1 FROM public.property_object_listing_link previous_link
               JOIN public.property_listing previous ON previous.id = previous_link.listing_id
               WHERE previous_link.object_id = l.object_id
                 AND (previous.first_seen_at IS NULL
                      OR previous.first_seen_at < TIMESTAMPTZ '2026-11-09 00:00:00+02')
           )) AS linked_prior
    FROM public.property_object_listing_link l
    WHERE l.listing_id = c.id
) links ON TRUE
ORDER BY c.id;

ROLLBACK;
