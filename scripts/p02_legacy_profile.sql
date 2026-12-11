-- P-02 legacy aggregate profile. Read only; outputs no row-level identifiers or text.
BEGIN TRANSACTION READ ONLY;
SET LOCAL statement_timeout = '45min';
SET LOCAL lock_timeout = '1s';
SET LOCAL idle_in_transaction_session_timeout = '46min';
SET LOCAL work_mem = '32MB';
SET LOCAL temp_file_limit = '1GB';
SET LOCAL max_parallel_workers_per_gather = 0;
SET LOCAL TIME ZONE 'UTC';

WITH
segment_seed(property_type, offer_type) AS (
    VALUES ('APARTMENT', 'SALE'), ('APARTMENT', 'RENT_DAILY'), ('APARTMENT', 'RENT_MONTHLY'),
           ('HOUSE', 'SALE'), ('HOUSE', 'RENT_DAILY'), ('HOUSE', 'RENT_MONTHLY')
),
base AS MATERIALIZED (
    SELECT p.id,
           p.source,
           p.source_listing_id,
           p.property_type,
           p.offer_type,
           p.is_active,
           p.parse_status,
           p.content_fingerprint,
           p.parser_version,
           p.normalization_version,
           p.total_area_m2,
           p.rooms,
           p.latitude,
           p.longitude,
           p.city,
           p.district,
           p.first_seen_at,
           p.last_seen_at,
           p.last_scraped_at,
           p.first_processed_at,
           p.last_processed_at,
           p.published_at,
           p.source_updated_at,
           p.created_at,
           p.updated_at,
           CASE WHEN COALESCE(s.currency, r.currency, p.source_currency) IN ('MDL', 'EUR', 'USD')
                THEN COALESCE(s.currency, r.currency, p.source_currency)
                WHEN COALESCE(s.currency, r.currency, p.source_currency) IS NULL
                     OR btrim(COALESCE(s.currency, r.currency, p.source_currency)) = '' THEN NULL
                ELSE 'OTHER' END AS currency,
           CASE WHEN p.offer_type = 'SALE' THEN COALESCE(s.sale_price, p.source_price_amount)
                WHEN p.offer_type IN ('RENT_DAILY', 'RENT_MONTHLY') THEN COALESCE(r.rent_amount, p.source_price_amount)
                ELSE p.source_price_amount END AS source_price,
           CASE WHEN p.offer_type = 'SALE' THEN COALESCE(s.price_mdl, p.current_price_mdl)
                WHEN p.offer_type IN ('RENT_DAILY', 'RENT_MONTHLY') THEN COALESCE(r.rent_amount_mdl, p.current_price_mdl)
                ELSE p.current_price_mdl END AS price_mdl,
           CASE WHEN COALESCE(s.currency, r.currency, p.source_currency) = 'EUR'
                THEN CASE WHEN p.offer_type = 'SALE' THEN COALESCE(s.sale_price, p.source_price_amount)
                          WHEN p.offer_type IN ('RENT_DAILY', 'RENT_MONTHLY') THEN COALESCE(r.rent_amount, p.source_price_amount)
                          ELSE p.source_price_amount END
                WHEN p.offer_type = 'SALE' THEN s.price_eur
                WHEN p.offer_type IN ('RENT_DAILY', 'RENT_MONTHLY') THEN r.rent_amount_eur END AS price_eur,
           CASE WHEN p.offer_type = 'SALE' THEN s.exchange_rate_date
                WHEN p.offer_type IN ('RENT_DAILY', 'RENT_MONTHLY') THEN r.exchange_rate_date
                ELSE p.bnm_rate_date END AS price_fx_date,
           l.object_id
      FROM public.property_listing p
      LEFT JOIN public.property_sale_listing s ON s.listing_id = p.id
      LEFT JOIN public.property_rental_listing r ON r.listing_id = p.id
      LEFT JOIN public.property_object_listing_link l ON l.listing_id = p.id
),
segment_rows AS (
    SELECT b.*,
           COALESCE(b.first_seen_at, b.first_processed_at, b.created_at) AS first_date_proxy,
           COALESCE(b.last_seen_at, b.last_scraped_at, b.last_processed_at, b.updated_at) AS last_date_proxy
      FROM base b
      JOIN segment_seed s USING (property_type, offer_type)
),
property_price_history_by_listing AS (
    SELECT listing_id, COUNT(*)::bigint AS row_count, MIN(observed_at) AS earliest_at, MAX(observed_at) AS latest_at
      FROM public.property_price_history GROUP BY listing_id
),
listing_price_history_by_listing AS (
    SELECT property_listing_id AS listing_id, COUNT(*)::bigint AS row_count,
           MIN(observed_from) AS earliest_at, MAX(observed_until) AS latest_at
      FROM public.listing_price_history GROUP BY property_listing_id
),
snapshot_by_listing AS (
    SELECT listing_id, COUNT(*)::bigint AS row_count, MIN(captured_at) AS earliest_at, MAX(captured_at) AS latest_at
      FROM public.property_listing_snapshot GROUP BY listing_id
),
lifecycle_by_listing AS (
    SELECT listing_id, COUNT(*)::bigint AS row_count, MIN(occurred_at) AS earliest_at, MAX(occurred_at) AS latest_at
      FROM public.property_listing_lifecycle_event GROUP BY listing_id
),
history_by_listing AS (
    SELECT COALESCE(p.listing_id, l.listing_id, s.listing_id, e.listing_id) AS listing_id,
           COALESCE(p.row_count, 0) + COALESCE(l.row_count, 0) AS price_history_rows,
           COALESCE(s.row_count, 0) AS snapshot_rows,
           COALESCE(e.row_count, 0) AS lifecycle_event_rows,
           LEAST(p.earliest_at, l.earliest_at, s.earliest_at, e.earliest_at) AS earliest_history_at,
           GREATEST(p.latest_at, l.latest_at, s.latest_at, e.latest_at) AS latest_history_at
      FROM property_price_history_by_listing p
      FULL OUTER JOIN listing_price_history_by_listing l USING (listing_id)
      FULL OUTER JOIN snapshot_by_listing s USING (listing_id)
      FULL OUTER JOIN lifecycle_by_listing e USING (listing_id)
),
segment_metrics AS (
    SELECT s.property_type,
           s.offer_type,
           COUNT(r.id)::bigint AS listing_count,
           COUNT(DISTINCT (r.source, r.source_listing_id)) FILTER (WHERE r.id IS NOT NULL)::bigint AS unique_source_listings,
           COUNT(DISTINCT r.object_id)::bigint AS listings_linked_to_distinct_objects,
           COUNT(r.id) FILTER (WHERE r.object_id IS NOT NULL)::bigint AS rows_with_object_link,
           COUNT(r.id) FILTER (WHERE r.object_id IS NULL)::bigint AS rows_without_object_link,
           COUNT(r.id) FILTER (WHERE r.source_price IS NULL OR r.source_price <= 0)::bigint AS missing_or_nonpositive_price,
           COUNT(r.id) FILTER (WHERE r.price_mdl IS NULL OR r.price_mdl <= 0)::bigint AS missing_or_nonpositive_price_mdl,
           COUNT(r.id) FILTER (WHERE r.price_eur IS NULL OR r.price_eur <= 0)::bigint AS missing_or_nonpositive_price_eur,
           COUNT(r.id) FILTER (WHERE r.currency IS NULL OR btrim(r.currency) = '')::bigint AS missing_currency,
           COUNT(r.id) FILTER (WHERE r.price_fx_date IS NULL)::bigint AS missing_price_fx_date,
           COUNT(r.id) FILTER (WHERE r.total_area_m2 IS NULL OR r.total_area_m2 <= 0)::bigint AS missing_or_nonpositive_area,
           COUNT(r.id) FILTER (WHERE r.rooms IS NULL)::bigint AS missing_rooms,
           COUNT(r.id) FILTER (WHERE r.latitude IS NULL OR r.longitude IS NULL)::bigint AS missing_coordinate_pair,
           COUNT(r.id) FILTER (WHERE r.latitude IS NOT NULL AND r.longitude IS NOT NULL
                                AND (r.latitude NOT BETWEEN -90 AND 90 OR r.longitude NOT BETWEEN -180 AND 180))::bigint AS invalid_coordinate_pair,
           COUNT(r.id) FILTER (WHERE r.city IS NULL OR btrim(r.city) = '')::bigint AS missing_city,
           COUNT(r.id) FILTER (WHERE r.district IS NULL OR btrim(r.district) = '')::bigint AS missing_district,
           COUNT(r.id) FILTER (WHERE r.first_date_proxy IS NULL)::bigint AS missing_first_date_proxy,
           COUNT(r.id) FILTER (WHERE r.last_date_proxy IS NULL)::bigint AS missing_last_date_proxy,
           COUNT(r.id) FILTER (WHERE r.content_fingerprint IS NULL OR btrim(r.content_fingerprint) = '')::bigint AS missing_content_fingerprint,
           COUNT(r.id) FILTER (WHERE r.parser_version IS NULL OR btrim(r.parser_version) = '')::bigint AS missing_parser_version,
           COUNT(r.id) FILTER (WHERE r.normalization_version IS NULL OR btrim(r.normalization_version) = '')::bigint AS missing_normalization_version,
           COUNT(r.id) FILTER (WHERE r.is_active)::bigint AS active_rows,
           COUNT(r.id) FILTER (WHERE NOT r.is_active)::bigint AS inactive_rows,
           COUNT(r.id) FILTER (WHERE COALESCE(h.price_history_rows, 0) > 0)::bigint AS rows_with_legacy_price_history,
           SUM(COALESCE(h.price_history_rows, 0))::bigint AS legacy_price_history_rows,
           COUNT(r.id) FILTER (WHERE COALESCE(h.snapshot_rows, 0) > 0)::bigint AS rows_with_snapshots,
           SUM(COALESCE(h.snapshot_rows, 0))::bigint AS legacy_snapshot_rows,
           COUNT(r.id) FILTER (WHERE COALESCE(h.lifecycle_event_rows, 0) > 0)::bigint AS rows_with_lifecycle_events,
           SUM(COALESCE(h.lifecycle_event_rows, 0))::bigint AS lifecycle_event_rows,
           MIN(r.first_date_proxy) AS earliest_first_date_proxy,
           MAX(r.last_date_proxy) AS latest_last_date_proxy,
           MIN(h.earliest_history_at) AS earliest_available_history_table_date,
           MAX(h.latest_history_at) AS latest_available_history_table_date,
           MIN(r.price_fx_date) AS earliest_fx_date,
           MAX(r.price_fx_date) AS latest_fx_date
      FROM segment_seed s
      LEFT JOIN segment_rows r USING (property_type, offer_type)
      LEFT JOIN history_by_listing h ON h.listing_id = r.id
     GROUP BY s.property_type, s.offer_type
),
currency_metrics AS (
    SELECT property_type, offer_type, currency,
           COUNT(*)::bigint AS row_count,
           MIN(source_price) AS source_price_min,
           percentile_cont(0.5) WITHIN GROUP (ORDER BY source_price) AS source_price_median,
           MAX(source_price) AS source_price_max,
           MIN(price_mdl) AS price_mdl_min,
           percentile_cont(0.5) WITHIN GROUP (ORDER BY price_mdl) AS price_mdl_median,
           MAX(price_mdl) AS price_mdl_max,
           MIN(price_eur) AS price_eur_min,
           percentile_cont(0.5) WITHIN GROUP (ORDER BY price_eur) AS price_eur_median,
           MAX(price_eur) AS price_eur_max
      FROM segment_rows
     WHERE source_price > 0
     GROUP BY property_type, offer_type, currency
),
monthly_metrics AS (
    SELECT property_type, offer_type, date_trunc('month', first_date_proxy)::date AS month_utc,
           COUNT(*)::bigint AS listing_rows
      FROM segment_rows
     WHERE first_date_proxy IS NOT NULL
     GROUP BY property_type, offer_type, date_trunc('month', first_date_proxy)::date
),
object_groups AS (
    SELECT property_type, offer_type, object_id, COUNT(*)::bigint AS linked_rows
      FROM segment_rows
     WHERE object_id IS NOT NULL
     GROUP BY property_type, offer_type, object_id
),
object_group_summary AS (
    SELECT property_type, offer_type,
           COUNT(*)::bigint AS distinct_linked_objects,
           COUNT(*) FILTER (WHERE linked_rows > 1)::bigint AS objects_with_multiple_listings,
           MAX(linked_rows)::bigint AS max_listings_per_linked_object
      FROM object_groups
     GROUP BY property_type, offer_type
),
history_rollup AS (
    SELECT 'property_price_history'::text AS history_table,
           COUNT(*)::bigint AS row_count,
           COUNT(DISTINCT listing_id)::bigint AS listing_count,
           MIN(observed_at) AS earliest_date,
           MAX(observed_at) AS latest_date,
           COUNT(*) FILTER (WHERE observed_at IS NULL OR valid_from IS NULL OR valid_to IS NULL)::bigint AS incomplete_time_rows
      FROM public.property_price_history
    UNION ALL
    SELECT 'listing_price_history', COUNT(*)::bigint,
           COUNT(DISTINCT property_listing_id)::bigint,
           MIN(observed_from), MAX(observed_until),
           COUNT(*) FILTER (WHERE observed_from IS NULL OR observed_until IS NULL)::bigint
      FROM public.listing_price_history
    UNION ALL
    SELECT 'property_listing_snapshot', COUNT(*)::bigint,
           COUNT(DISTINCT listing_id)::bigint,
           MIN(captured_at), MAX(captured_at),
           COUNT(*) FILTER (WHERE captured_at IS NULL OR last_observed_at IS NULL)::bigint
      FROM public.property_listing_snapshot
    UNION ALL
    SELECT 'property_listing_lifecycle_event', COUNT(*)::bigint,
           COUNT(DISTINCT listing_id)::bigint,
           MIN(occurred_at), MAX(occurred_at),
           COUNT(*) FILTER (WHERE occurred_at IS NULL)::bigint
      FROM public.property_listing_lifecycle_event
),
exclusions AS (
    SELECT CASE WHEN p.property_type IN ('APARTMENT', 'HOUSE') THEN p.property_type ELSE 'OTHER' END AS property_type,
           CASE WHEN p.offer_type IN ('SALE', 'RENT_DAILY', 'RENT_MONTHLY') THEN p.offer_type ELSE 'OTHER' END AS offer_type,
           CASE
             WHEN p.property_type NOT IN ('APARTMENT', 'HOUSE') OR p.offer_type NOT IN ('SALE', 'RENT_DAILY', 'RENT_MONTHLY') THEN 'UNSUPPORTED_SEGMENT'
             WHEN (CASE WHEN p.offer_type = 'SALE' THEN COALESCE(s.sale_price, p.source_price_amount)
                        WHEN p.offer_type IN ('RENT_DAILY', 'RENT_MONTHLY') THEN COALESCE(r.rent_amount, p.source_price_amount)
                        ELSE p.source_price_amount END) IS NULL
                  OR (CASE WHEN p.offer_type = 'SALE' THEN COALESCE(s.sale_price, p.source_price_amount)
                           WHEN p.offer_type IN ('RENT_DAILY', 'RENT_MONTHLY') THEN COALESCE(r.rent_amount, p.source_price_amount)
                           ELSE p.source_price_amount END) <= 0 THEN 'MISSING_OR_NONPOSITIVE_PRICE'
             WHEN p.total_area_m2 IS NULL OR p.total_area_m2 <= 0 THEN 'MISSING_OR_NONPOSITIVE_AREA'
             WHEN COALESCE(s.currency, r.currency, p.source_currency, 'MISSING') NOT IN ('MDL', 'EUR', 'USD') THEN 'MISSING_OR_UNSUPPORTED_CURRENCY'
             WHEN COALESCE(s.currency, r.currency, p.source_currency) <> 'EUR' AND p.offer_type = 'SALE' AND (s.price_eur IS NULL OR s.price_eur <= 0) THEN 'MISSING_EUR_TARGET'
             WHEN COALESCE(s.currency, r.currency, p.source_currency) <> 'EUR' AND p.offer_type IN ('RENT_DAILY', 'RENT_MONTHLY') AND (r.rent_amount_eur IS NULL OR r.rent_amount_eur <= 0) THEN 'MISSING_EUR_TARGET'
             WHEN COALESCE(s.currency, r.currency, p.source_currency) <> 'EUR' AND p.offer_type = 'SALE' AND s.exchange_rate_date IS NULL THEN 'MISSING_DATED_FX'
             WHEN COALESCE(s.currency, r.currency, p.source_currency) <> 'EUR' AND p.offer_type IN ('RENT_DAILY', 'RENT_MONTHLY') AND r.exchange_rate_date IS NULL THEN 'MISSING_DATED_FX'
             ELSE 'LEGACY_CURRENT_ROW_NOT_TRAIN_ADMITTED'
           END AS exclusion_reason,
           COUNT(*)::bigint AS row_count
      FROM public.property_listing p
      LEFT JOIN public.property_sale_listing s ON s.listing_id = p.id
      LEFT JOIN public.property_rental_listing r ON r.listing_id = p.id
     GROUP BY 1, 2, 3
),
parse_metrics AS (
    SELECT property_type, offer_type,
           CASE WHEN parse_status IN ('PARSED', 'PARTIAL', 'INVALID', 'REJECTED', 'UNSUPPORTED')
                THEN parse_status ELSE 'OTHER_OR_UNKNOWN' END AS parse_status,
           COUNT(*)::bigint AS row_count
      FROM segment_rows
     GROUP BY property_type, offer_type,
              CASE WHEN parse_status IN ('PARSED', 'PARTIAL', 'INVALID', 'REJECTED', 'UNSUPPORTED')
                   THEN parse_status ELSE 'OTHER_OR_UNKNOWN' END
),
summary AS (
    SELECT jsonb_build_object(
        'profile_version', 'p02-legacy-aggregate-v1',
        'target_claim', 'Current legacy snapshot counts and quality only; not versioned observations, temporal holdout, or train-ready dataset',
        'source_rows', (SELECT COUNT(*)::bigint FROM public.property_listing),
        'six_segment_rows', (SELECT COALESCE(SUM(listing_count), 0)::bigint FROM segment_metrics),
        'versioned_observation_schema_present', to_regclass('public.property_listing_version') IS NOT NULL,
        'identity_review_schema_present', to_regclass('public.property_listing_review_event') IS NOT NULL,
        'legacy_current_rows_without_immutable_version_lineage',
            CASE WHEN to_regclass('public.property_listing_version') IS NULL
                 THEN (SELECT COUNT(*)::bigint FROM public.property_listing) ELSE NULL END,
        'legacy_current_rows_without_immutable_version_lineage_percent',
            CASE WHEN to_regclass('public.property_listing_version') IS NULL
                      AND (SELECT COUNT(*) FROM public.property_listing) > 0
                 THEN 100.0 ELSE NULL END,
        'segments', (SELECT COALESCE(jsonb_agg(to_jsonb(m) ORDER BY m.property_type, m.offer_type), '[]'::jsonb) FROM segment_metrics m),
        'source_currency_and_price_ranges', (SELECT COALESCE(jsonb_agg(to_jsonb(c) ORDER BY c.property_type, c.offer_type, c.currency NULLS LAST), '[]'::jsonb) FROM currency_metrics c),
        'first_date_proxy_counts_by_month', (SELECT COALESCE(jsonb_agg(to_jsonb(m) ORDER BY m.property_type, m.offer_type, m.month_utc), '[]'::jsonb) FROM monthly_metrics m),
        'linked_duplicate_group_summary', (SELECT COALESCE(jsonb_agg(to_jsonb(g) ORDER BY g.property_type, g.offer_type), '[]'::jsonb) FROM object_group_summary g),
        'legacy_history_tables', (SELECT COALESCE(jsonb_agg(to_jsonb(h) ORDER BY h.history_table), '[]'::jsonb) FROM history_rollup h),
        'parse_status_counts', (SELECT COALESCE(jsonb_agg(to_jsonb(p) ORDER BY p.property_type, p.offer_type, p.parse_status NULLS LAST), '[]'::jsonb) FROM parse_metrics p),
        'exclusion_reason_counts', (SELECT COALESCE(jsonb_agg(to_jsonb(e) ORDER BY e.property_type, e.offer_type, e.exclusion_reason), '[]'::jsonb) FROM exclusions e),
        'identity_review_status', CASE WHEN to_regclass('public.property_listing_version') IS NULL
             THEN 'NOT_AVAILABLE_IN_LEGACY_SCHEMA' ELSE 'REQUIRES_SEPARATE_REVIEW_PROFILE' END,
        'privacy', 'No address, title, description, contact, URL, source identifier, or row-level value is emitted.'
    ) AS document
)
SELECT document::text FROM summary;

COMMIT;
