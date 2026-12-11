package com.project.scrapping999.api;

import com.project.scrapping999.domain.OfferType;
import com.project.scrapping999.domain.PropertyCategory;
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

/** Read-only, zoom-aware spatial aggregation for the all-listings map. */
@Service
public class ListingMapQueryService {
    private static final double MIN_LATITUDE = 45.35;
    private static final double MAX_LATITUDE = 48.55;
    private static final double MIN_LONGITUDE = 26.55;
    private static final double MAX_LONGITUDE = 30.25;
    private static final int MAX_MAP_POINTS = 5000;
    private static final int MIN_POINT_MAP_ZOOM = 15;

    private final JdbcTemplate jdbc;

    public ListingMapQueryService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public MapOverview overview(String propertyType, String offerType, Boolean activeOnly, int zoom) {
        validateZoom(zoom);
        validatePropertyType(propertyType);
        validateOfferType(offerType);

        QueryParts query = where(propertyType, offerType, activeOnly);
        List<Object> countParameters = new ArrayList<>();
        countParameters.add(MIN_LATITUDE);
        countParameters.add(MAX_LATITUDE);
        countParameters.add(MIN_LONGITUDE);
        countParameters.add(MAX_LONGITUDE);
        countParameters.add(MIN_LATITUDE);
        countParameters.add(MAX_LATITUDE);
        countParameters.add(MIN_LONGITUDE);
        countParameters.add(MAX_LONGITUDE);
        countParameters.addAll(query.parameters());
        List<Long> counts = jdbc.queryForObject("""
                SELECT count(*) AS total,
                       count(*) FILTER (WHERE pl.latitude IS NOT NULL AND pl.longitude IS NOT NULL
                           AND pl.latitude BETWEEN ? AND ? AND pl.longitude BETWEEN ? AND ?) AS mapped,
                       count(*) FILTER (WHERE pl.latitude IS NULL OR pl.longitude IS NULL) AS missing,
                       count(*) FILTER (WHERE pl.latitude IS NOT NULL AND pl.longitude IS NOT NULL
                           AND NOT (pl.latitude BETWEEN ? AND ? AND pl.longitude BETWEEN ? AND ?)) AS outside
                  FROM property_listing pl
                """ + query.sql(), countParameters.toArray(),
                (rs, rowNum) -> List.of(rs.getLong("total"), rs.getLong("mapped"), rs.getLong("missing"), rs.getLong("outside")));

        double gridDegrees = gridDegreesForZoom(zoom);
        List<Object> cellParameters = new ArrayList<>();
        cellParameters.add(gridDegrees);
        cellParameters.add(gridDegrees);
        cellParameters.addAll(query.parameters());
        List<MapCell> cells = jdbc.query("""
                WITH points AS (
                    SELECT floor(pl.latitude / CAST(? AS numeric)) AS grid_y,
                           floor(pl.longitude / CAST(? AS numeric)) AS grid_x,
                           pl.latitude, pl.longitude
                      FROM property_listing pl
                """ + query.sql() + """
                       AND pl.latitude BETWEEN 45.35 AND 48.55
                       AND pl.longitude BETWEEN 26.55 AND 30.25
                )
                SELECT avg(latitude) AS latitude, avg(longitude) AS longitude, count(*) AS listings,
                       grid_x, grid_y
                  FROM points
                 GROUP BY grid_y, grid_x
                 ORDER BY listings DESC, latitude, longitude
                """, cellParameters.toArray(), (rs, rowNum) -> new MapCell(
                rs.getDouble("latitude"), rs.getDouble("longitude"), rs.getLong("listings"),
                rs.getLong("grid_x"), rs.getLong("grid_y")));

        return new MapOverview(counts.get(0), counts.get(1), counts.get(2), counts.get(3), zoom,
                gridDegrees, cells);
    }

    public CellListingsPage cell(String propertyType, String offerType, Boolean activeOnly, int zoom,
                                 long gridX, long gridY, int page, int size, String sort) {
        validateZoom(zoom);
        validatePropertyType(propertyType);
        validateOfferType(offerType);
        if (page < 0 || page > 10000) throw new IllegalArgumentException("page must be between 0 and 10000");
        if (size < 1 || size > 50) throw new IllegalArgumentException("size must be between 1 and 50");
        String orderBy = cellSortExpression(sort);

        double gridDegrees = gridDegreesForZoom(zoom);
        QueryParts query = where(propertyType, offerType, activeOnly);
        String cellPredicate = query.sql() + """
                 AND pl.latitude BETWEEN ? AND ? AND pl.longitude BETWEEN ? AND ?
                 AND floor(pl.latitude / CAST(? AS numeric))=?
                 AND floor(pl.longitude / CAST(? AS numeric))=?
                """;
        List<Object> parameters = new ArrayList<>(query.parameters());
        parameters.add(MIN_LATITUDE);
        parameters.add(MAX_LATITUDE);
        parameters.add(MIN_LONGITUDE);
        parameters.add(MAX_LONGITUDE);
        parameters.add(gridDegrees);
        parameters.add(gridY);
        parameters.add(gridDegrees);
        parameters.add(gridX);

        Long total = jdbc.queryForObject("SELECT count(*) FROM property_listing pl" + cellPredicate,
                parameters.toArray(), Long.class);
        long totalElements = total == null ? 0 : total;
        List<Object> pageParameters = new ArrayList<>(parameters);
        pageParameters.add(size);
        pageParameters.add((long) page * size);
        List<MapListing> items = jdbc.query("""
                SELECT pl.id, pl.source_listing_id, pl.canonical_url, pl.title, pl.property_type, pl.offer_type,
                       pl.source_price_amount, pl.source_currency, pl.current_price_mdl, pl.city, pl.district,
                       pl.rooms, pl.total_area_m2, pl.is_active
                  FROM property_listing pl
                """ + cellPredicate + " ORDER BY " + orderBy + " LIMIT ? OFFSET ?",
                pageParameters.toArray(), (rs, rowNum) -> new MapListing(rs.getLong("id"),
                        rs.getString("source_listing_id"), rs.getString("canonical_url"), rs.getString("title"),
                        rs.getString("property_type"), rs.getString("offer_type"), rs.getBigDecimal("source_price_amount"),
                        rs.getString("source_currency"), rs.getBigDecimal("current_price_mdl"), rs.getString("city"),
                        rs.getString("district"), (Integer) rs.getObject("rooms"), rs.getBigDecimal("total_area_m2"),
                        (Boolean) rs.getObject("is_active")));
        int totalPages = totalElements == 0 ? 0 : (int) ((totalElements + size - 1) / size);
        return new CellListingsPage(gridX, gridY, zoom, gridDegrees, page, size, totalElements, totalPages, items);
    }

    /**
     * Returns individual source coordinates for a bounded viewport. A source ID lookup is available at any
     * supported zoom so a researcher can inspect one record without first navigating to its approximate cell.
     */
    public MapPointsPage points(String propertyType, String offerType, Boolean activeOnly, int zoom,
                                Double minLatitude, Double maxLatitude, Double minLongitude, Double maxLongitude,
                                String sourceListingId) {
        validateZoom(zoom);
        validatePropertyType(propertyType);
        validateOfferType(offerType);
        QueryParts query = where(propertyType, offerType, activeOnly);
        List<Object> parameters = new ArrayList<>(query.parameters());
        String predicate;
        boolean bySourceId = sourceListingId != null && !sourceListingId.isBlank();

        if (bySourceId) {
            String normalizedId = sourceListingId.trim();
            if (normalizedId.length() > 80) throw new IllegalArgumentException("sourceListingId must be at most 80 characters");
            predicate = query.sql() + " AND pl.source_listing_id=?";
            parameters.add(normalizedId);
            predicate += " AND pl.latitude BETWEEN ? AND ? AND pl.longitude BETWEEN ? AND ?";
            parameters.add(MIN_LATITUDE);
            parameters.add(MAX_LATITUDE);
            parameters.add(MIN_LONGITUDE);
            parameters.add(MAX_LONGITUDE);
        } else {
            if (zoom < MIN_POINT_MAP_ZOOM) {
                throw new IllegalArgumentException("Individual listing points require zoom >= " + MIN_POINT_MAP_ZOOM);
            }
            validateViewport(minLatitude, maxLatitude, minLongitude, maxLongitude);
            double south = Math.max(minLatitude, MIN_LATITUDE);
            double north = Math.min(maxLatitude, MAX_LATITUDE);
            double west = Math.max(minLongitude, MIN_LONGITUDE);
            double east = Math.min(maxLongitude, MAX_LONGITUDE);
            if (south >= north || west >= east) return new MapPointsPage(0, MAX_MAP_POINTS, false, List.of());
            predicate = query.sql() + " AND pl.latitude BETWEEN ? AND ? AND pl.longitude BETWEEN ? AND ?";
            parameters.add(south);
            parameters.add(north);
            parameters.add(west);
            parameters.add(east);
        }

        Long count = jdbc.queryForObject("SELECT count(*) FROM property_listing pl" + predicate,
                parameters.toArray(), Long.class);
        long totalElements = count == null ? 0 : count;
        List<Object> pointParameters = new ArrayList<>(parameters);
        pointParameters.add(MAX_MAP_POINTS + 1);
        List<MapPoint> items = jdbc.query("""
                SELECT pl.id, pl.source_listing_id, pl.canonical_url, pl.title, pl.property_type, pl.offer_type,
                       pl.source_price_amount, pl.source_currency, pl.current_price_mdl, pl.city, pl.district,
                       pl.street, pl.street_number, pl.address_raw, pl.latitude, pl.longitude,
                       pl.location_precision, pl.location_source, pl.is_active
                  FROM property_listing pl
                """ + predicate + " ORDER BY md5(pl.source_listing_id) LIMIT ?", pointParameters.toArray(),
                (rs, rowNum) -> new MapPoint(rs.getLong("id"), rs.getString("source_listing_id"),
                        rs.getString("canonical_url"), rs.getString("title"), rs.getString("property_type"),
                        rs.getString("offer_type"), rs.getBigDecimal("source_price_amount"),
                        rs.getString("source_currency"), rs.getBigDecimal("current_price_mdl"),
                        rs.getString("city"), rs.getString("district"), rs.getString("street"),
                        rs.getString("street_number"), rs.getString("address_raw"), rs.getDouble("latitude"),
                        rs.getDouble("longitude"), rs.getString("location_precision"),
                        rs.getString("location_source"), (Boolean) rs.getObject("is_active")));
        if (items.size() > MAX_MAP_POINTS) items = items.subList(0, MAX_MAP_POINTS);
        return new MapPointsPage(totalElements, MAX_MAP_POINTS, totalElements > MAX_MAP_POINTS, items);
    }

    private void validateViewport(Double south, Double north, Double west, Double east) {
        if (south == null || north == null || west == null || east == null
                || !Double.isFinite(south) || !Double.isFinite(north)
                || !Double.isFinite(west) || !Double.isFinite(east)) {
            throw new IllegalArgumentException("A finite map viewport is required for individual points");
        }
        if (south >= north || west >= east || north - south > 10 || east - west > 10) {
            throw new IllegalArgumentException("Invalid map viewport bounds");
        }
        if (south < -90 || north > 90 || west < -180 || east > 180) {
            throw new IllegalArgumentException("Map viewport bounds are outside valid coordinate ranges");
        }
    }

    private String cellSortExpression(String sort) {
        return switch (sort == null || sort.isBlank() ? "activeDesc" : sort) {
            case "titleAsc" -> "lower(pl.title) ASC NULLS LAST, pl.id ASC";
            case "titleDesc" -> "lower(pl.title) DESC NULLS LAST, pl.id DESC";
            case "typeAsc" -> "pl.property_type ASC, pl.offer_type ASC, pl.id ASC";
            case "typeDesc" -> "pl.property_type DESC, pl.offer_type DESC, pl.id DESC";
            case "locationAsc" -> "COALESCE(NULLIF(lower(pl.city), ''), NULLIF(lower(pl.district), ''), NULLIF(lower(pl.region), '')) ASC NULLS LAST, pl.id ASC";
            case "locationDesc" -> "COALESCE(NULLIF(lower(pl.city), ''), NULLIF(lower(pl.district), ''), NULLIF(lower(pl.region), '')) DESC NULLS LAST, pl.id DESC";
            case "areaAsc" -> "pl.total_area_m2 ASC NULLS LAST, pl.id ASC";
            case "areaDesc" -> "pl.total_area_m2 DESC NULLS LAST, pl.id DESC";
            case "priceMdlAsc" -> "pl.current_price_mdl ASC NULLS LAST, pl.id ASC";
            case "priceMdlDesc" -> "pl.current_price_mdl DESC NULLS LAST, pl.id DESC";
            case "activeAsc" -> "pl.is_active ASC, pl.last_seen_at DESC NULLS LAST, pl.id DESC";
            case "activeDesc" -> "pl.is_active DESC, pl.last_seen_at DESC NULLS LAST, pl.id DESC";
            default -> throw new IllegalArgumentException("Unsupported map cell sort: " + sort);
        };
    }

    private void validateZoom(int zoom) {
        if (zoom < 6 || zoom > 19) throw new IllegalArgumentException("zoom must be between 6 and 19");
    }

    static double gridDegreesForZoom(int zoom) {
        if (zoom <= 7) return 0.12;
        if (zoom <= 8) return 0.06;
        if (zoom <= 9) return 0.03;
        if (zoom <= 10) return 0.015;
        if (zoom <= 12) return 0.0075;
        return 0.00375;
    }

    private QueryParts where(String propertyType, String offerType, Boolean activeOnly) {
        StringBuilder sql = new StringBuilder(" WHERE pl.reuse_review_pending=FALSE");
        List<Object> parameters = new ArrayList<>();
        if (propertyType != null && !propertyType.isBlank()) {
            sql.append(" AND pl.property_type=?");
            parameters.add(propertyType.trim().toUpperCase());
        }
        if (offerType != null && !offerType.isBlank()) {
            sql.append(" AND pl.offer_type=?");
            parameters.add(offerType.trim().toUpperCase());
        }
        if (activeOnly != null && activeOnly) {
            sql.append(" AND pl.is_active=TRUE AND pl.availability_status='ACTIVE'");
        }
        return new QueryParts(sql.toString(), parameters);
    }

    private void validatePropertyType(String value) {
        if (value == null || value.isBlank()) return;
        try { PropertyCategory.valueOf(value.trim().toUpperCase()); }
        catch (IllegalArgumentException exception) { throw new IllegalArgumentException("Unsupported propertyType: " + value); }
    }

    private void validateOfferType(String value) {
        if (value == null || value.isBlank()) return;
        try { OfferType.valueOf(value.trim().toUpperCase()); }
        catch (IllegalArgumentException exception) { throw new IllegalArgumentException("Unsupported offerType: " + value); }
    }

    private record QueryParts(String sql, List<Object> parameters) { }

    public record MapCell(double latitude, double longitude, long listingCount, long gridX, long gridY) { }

    public record MapListing(long id, String sourceListingId, String canonicalUrl, String title, String propertyType,
                             String offerType, BigDecimal sourcePriceAmount, String sourceCurrency,
                             BigDecimal currentPriceMdl, String city, String district, Integer rooms,
                             BigDecimal totalAreaM2, Boolean active) { }

    public record MapPoint(long id, String sourceListingId, String canonicalUrl, String title, String propertyType,
                           String offerType, BigDecimal sourcePriceAmount, String sourceCurrency,
                           BigDecimal currentPriceMdl, String city, String district, String street,
                           String streetNumber, String addressRaw, double latitude, double longitude,
                           String locationPrecision, String locationSource, Boolean active) { }

    public record MapPointsPage(long totalElements, int limit, boolean truncated, List<MapPoint> items) { }

    public record CellListingsPage(long gridX, long gridY, int zoom, double gridDegrees, int page, int size,
                                   long totalElements, int totalPages, List<MapListing> items) { }

    public record MapOverview(long totalListings, long mappedListings, long missingCoordinates,
                              long coordinatesOutsideMoldovaBounds, int zoom, double gridDegrees,
                              List<MapCell> cells) { }
}
