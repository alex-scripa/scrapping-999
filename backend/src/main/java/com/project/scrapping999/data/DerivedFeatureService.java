package com.project.scrapping999.data;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** Пересчитываемая feature-витрина. Исходные объявления не изменяются. */
@Service
public class DerivedFeatureService {
    public static final String FEATURE_VERSION = "feature-v1";
    private final JdbcTemplate jdbc;

    public DerivedFeatureService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public int rebuild() {
        return jdbc.update("""
                WITH price_stats AS (
                    SELECT h.listing_id,
                           count(DISTINCT amount_mdl) - 1 AS price_change_count,
                           (array_agg(amount_mdl ORDER BY valid_from ASC))[1] AS first_price,
                           (array_agg(amount_mdl ORDER BY valid_from DESC))[1] AS last_price
                      FROM property_price_history h
                      JOIN property_listing_version v ON v.id=h.listing_version_id
                      JOIN property_listing p ON p.id=h.listing_id
                      JOIN property_listing_version current ON current.id=p.current_version_id
                     WHERE v.lineage_key=current.lineage_key AND v.review_status IN ('CLEAR','SAME','DIFFERENT')
                       AND p.reuse_review_pending=FALSE
                     GROUP BY h.listing_id
                ), attribute_stats AS (
                    SELECT listing_id, count(*) AS attribute_count
                      FROM property_listing_attribute GROUP BY listing_id
                ), amenity_stats AS (
                    SELECT listing_id, count(*) AS amenity_count
                      FROM property_listing_amenity GROUP BY listing_id
                ), calculated AS (
                    SELECT pl.*,
                           COALESCE(ps.price_change_count, 0) AS calculated_price_change_count,
                           CASE WHEN ps.first_price > 0
                                THEN (ps.last_price - ps.first_price) / ps.first_price * 100 END AS calculated_price_change_percent,
                           COALESCE(ast.attribute_count, 0) AS calculated_attribute_count,
                           COALESCE(ams.amenity_count, 0) AS calculated_amenity_count,
                           ((CASE WHEN pl.current_price_mdl > 0 THEN 1 ELSE 0 END
                             + CASE WHEN pl.total_area_m2 > 0 THEN 1 ELSE 0 END
                             + CASE WHEN pl.rooms IS NOT NULL THEN 1 ELSE 0 END
                             + CASE WHEN NULLIF(TRIM(pl.region), '') IS NOT NULL THEN 1 ELSE 0 END
                             + CASE WHEN NULLIF(TRIM(pl.city), '') IS NOT NULL THEN 1 ELSE 0 END
                             + CASE WHEN NULLIF(TRIM(pl.district), '') IS NOT NULL THEN 1 ELSE 0 END
                             + CASE WHEN pl.latitude IS NOT NULL AND pl.longitude IS NOT NULL THEN 1 ELSE 0 END
                             + CASE WHEN pl.floor IS NOT NULL THEN 1 ELSE 0 END
                             + CASE WHEN pl.floors_total IS NOT NULL THEN 1 ELSE 0 END
                             + CASE WHEN NULLIF(TRIM(pl.renovation_level), '') IS NOT NULL THEN 1 ELSE 0 END
                             + CASE WHEN pl.bathrooms IS NOT NULL THEN 1 ELSE 0 END
                             + CASE WHEN NULLIF(TRIM(pl.seller_category), '') IS NOT NULL THEN 1 ELSE 0 END
                           )::numeric / 12 * 100) AS calculated_completeness
                      FROM property_listing pl
                      LEFT JOIN price_stats ps ON ps.listing_id=pl.id
                      LEFT JOIN attribute_stats ast ON ast.listing_id=pl.id
                      LEFT JOIN amenity_stats ams ON ams.listing_id=pl.id
                )
                INSERT INTO property_listing_feature (
                    listing_id, feature_version, computed_at, price_per_m2_mdl, log_price_mdl,
                    observation_age_days, floor_ratio, is_first_floor, is_top_floor,
                    rooms_per_100m2, area_per_room, living_area_share, kitchen_area_share,
                    bathrooms_per_room, land_to_building_ratio, building_age_years,
                    amenity_count, attribute_count, price_change_count, price_change_percent,
                    completeness_score, quality_score, quality_flags
                )
                SELECT id, ?, CURRENT_TIMESTAMP,
                       current_price_mdl / NULLIF(total_area_m2, 0),
                       CASE WHEN current_price_mdl > 0 THEN ln(current_price_mdl) END,
                       GREATEST(0, CURRENT_DATE - COALESCE(first_seen_at::date, CURRENT_DATE)),
                       floor::numeric / NULLIF(floors_total, 0),
                       CASE WHEN floor IS NULL THEN NULL ELSE floor = 1 END,
                       CASE WHEN floor IS NULL OR floors_total IS NULL THEN NULL ELSE floor = floors_total END,
                       rooms::numeric / NULLIF(total_area_m2, 0) * 100,
                       total_area_m2 / NULLIF(rooms, 0),
                       living_area_m2 / NULLIF(total_area_m2, 0),
                       kitchen_area_m2 / NULLIF(total_area_m2, 0),
                       bathrooms::numeric / NULLIF(rooms, 0),
                       land_area_m2 / NULLIF(total_area_m2, 0),
                       CASE WHEN construction_year BETWEEN 1800 AND EXTRACT(YEAR FROM CURRENT_DATE)::integer
                            THEN EXTRACT(YEAR FROM CURRENT_DATE)::integer - construction_year END,
                       calculated_amenity_count, calculated_attribute_count,
                       calculated_price_change_count, calculated_price_change_percent,
                       round(calculated_completeness, 3),
                       round(GREATEST(0, calculated_completeness
                           - CASE WHEN total_area_m2 IS NULL OR total_area_m2 < 5 OR total_area_m2 > 5000 THEN 25 ELSE 0 END
                           - CASE WHEN current_price_mdl IS NULL OR current_price_mdl <= 0 THEN 25 ELSE 0 END
                           - CASE WHEN rooms IS NOT NULL AND (rooms < 1 OR rooms > 50) THEN 15 ELSE 0 END
                           - CASE WHEN latitude IS NULL OR longitude IS NULL THEN 5 ELSE 0 END), 3),
                       to_jsonb(array_remove(ARRAY[
                           CASE WHEN total_area_m2 IS NULL THEN 'MISSING_AREA'::text END,
                           CASE WHEN total_area_m2 IS NOT NULL AND total_area_m2 < 5 THEN 'AREA_TOO_SMALL'::text END,
                           CASE WHEN total_area_m2 > 5000 THEN 'AREA_TOO_LARGE'::text END,
                           CASE WHEN current_price_mdl IS NULL OR current_price_mdl <= 0 THEN 'INVALID_PRICE'::text END,
                           CASE WHEN rooms IS NOT NULL AND (rooms < 1 OR rooms > 50) THEN 'INVALID_ROOMS'::text END,
                           CASE WHEN latitude IS NULL OR longitude IS NULL THEN 'MISSING_COORDINATES'::text END
                       ], NULL))
                  FROM calculated
                ON CONFLICT (listing_id, feature_version) DO UPDATE SET
                    computed_at=EXCLUDED.computed_at,
                    price_per_m2_mdl=EXCLUDED.price_per_m2_mdl,
                    log_price_mdl=EXCLUDED.log_price_mdl,
                    observation_age_days=EXCLUDED.observation_age_days,
                    floor_ratio=EXCLUDED.floor_ratio,
                    is_first_floor=EXCLUDED.is_first_floor,
                    is_top_floor=EXCLUDED.is_top_floor,
                    rooms_per_100m2=EXCLUDED.rooms_per_100m2,
                    area_per_room=EXCLUDED.area_per_room,
                    living_area_share=EXCLUDED.living_area_share,
                    kitchen_area_share=EXCLUDED.kitchen_area_share,
                    bathrooms_per_room=EXCLUDED.bathrooms_per_room,
                    land_to_building_ratio=EXCLUDED.land_to_building_ratio,
                    building_age_years=EXCLUDED.building_age_years,
                    amenity_count=EXCLUDED.amenity_count,
                    attribute_count=EXCLUDED.attribute_count,
                    price_change_count=EXCLUDED.price_change_count,
                    price_change_percent=EXCLUDED.price_change_percent,
                    completeness_score=EXCLUDED.completeness_score,
                    quality_score=EXCLUDED.quality_score,
                    quality_flags=EXCLUDED.quality_flags
                """, FEATURE_VERSION);
    }
}
