package com.project.scrapping999.data;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** Географические признаки, рассчитанные только по уже сохранённым координатам объявлений. */
@Service
public class GeoEnrichmentService {
    public static final String METHOD_VERSION = "grid-density-v1";
    private static final double GRID_DEGREES = 0.01;
    private static final double CHISINAU_LATITUDE = 47.0105;
    private static final double CHISINAU_LONGITUDE = 28.8638;
    private static final int MINIMUM_CLUSTER_SIZE = 5;

    private final JdbcTemplate jdbc;

    public GeoEnrichmentService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public GeoRebuildResult rebuild() {
        List<GeoRecord> records = jdbc.query("""
                SELECT id, latitude, longitude,
                       current_price_mdl / NULLIF(total_area_m2, 0) AS price_per_m2_mdl
                  FROM property_listing
                 WHERE latitude BETWEEN 45 AND 49 AND longitude BETWEEN 26 AND 31
                """, (rs, rowNum) -> {
            BigDecimal price = rs.getBigDecimal("price_per_m2_mdl");
            return new GeoRecord(rs.getLong("id"), rs.getDouble("latitude"),
                    rs.getDouble("longitude"), price == null ? null : price.doubleValue());
        });

        Map<Cell, List<GeoRecord>> cells = new LinkedHashMap<>();
        for (GeoRecord record : records) cells.computeIfAbsent(cell(record.latitude(), record.longitude()), ignored -> new ArrayList<>()).add(record);
        Map<Cell, CellStats> statistics = cellStatistics(cells);
        Map<Cell, Integer> clusters = clusterCells(cells);
        Timestamp now = Timestamp.from(Instant.now());

        jdbc.update("DELETE FROM property_geo_enrichment");
        List<Object[]> batch = new ArrayList<>(records.size());
        for (GeoRecord record : records) {
            Cell cell = cell(record.latitude(), record.longitude());
            CellStats stats = statistics.get(cell);
            batch.add(new Object[]{record.id(), METHOD_VERSION, cell.key(),
                    decimal(haversine(record.latitude(), record.longitude(), CHISINAU_LATITUDE, CHISINAU_LONGITUDE)),
                    stats.count(), decimal(stats.medianPricePerM2()), clusters.get(cell), now});
        }
        jdbc.batchUpdate("""
                INSERT INTO property_geo_enrichment (
                    listing_id, method_version, coordinate_cell, distance_to_chisinau_center_km,
                    nearby_listing_count_1km, local_median_price_per_m2_mdl, spatial_cluster_id, computed_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, batch);
        long clustered = records.stream().filter(record -> clusters.get(cell(record.latitude(), record.longitude())) != null).count();
        return new GeoRebuildResult(records.size(), cells.size(), clusters.values().stream().distinct().count(), clustered);
    }

    private Map<Cell, CellStats> cellStatistics(Map<Cell, List<GeoRecord>> cells) {
        Map<Cell, CellStats> result = new HashMap<>();
        for (Cell origin : cells.keySet()) {
            List<Double> prices = new ArrayList<>();
            int count = 0;
            for (int latitudeDelta = -1; latitudeDelta <= 1; latitudeDelta++) {
                for (int longitudeDelta = -1; longitudeDelta <= 1; longitudeDelta++) {
                    List<GeoRecord> neighbours = cells.get(new Cell(origin.latitudeIndex() + latitudeDelta,
                            origin.longitudeIndex() + longitudeDelta));
                    if (neighbours == null) continue;
                    count += neighbours.size();
                    neighbours.stream().map(GeoRecord::pricePerM2).filter(java.util.Objects::nonNull).forEach(prices::add);
                }
            }
            prices.sort(Comparator.naturalOrder());
            Double median = prices.isEmpty() ? null : prices.get(prices.size() / 2);
            result.put(origin, new CellStats(count, median));
        }
        return result;
    }

    private Map<Cell, Integer> clusterCells(Map<Cell, List<GeoRecord>> cells) {
        Map<Cell, Integer> result = new HashMap<>();
        int cluster = 0;
        for (Cell start : cells.keySet()) {
            if (result.containsKey(start) || cells.get(start).size() < MINIMUM_CLUSTER_SIZE) continue;
            cluster++;
            List<Cell> queue = new ArrayList<>();
            queue.add(start);
            result.put(start, cluster);
            for (int index = 0; index < queue.size(); index++) {
                Cell current = queue.get(index);
                for (int latitudeDelta = -1; latitudeDelta <= 1; latitudeDelta++) {
                    for (int longitudeDelta = -1; longitudeDelta <= 1; longitudeDelta++) {
                        Cell neighbour = new Cell(current.latitudeIndex() + latitudeDelta,
                                current.longitudeIndex() + longitudeDelta);
                        if (result.containsKey(neighbour) || !cells.containsKey(neighbour)
                                || cells.get(neighbour).size() < MINIMUM_CLUSTER_SIZE) continue;
                        result.put(neighbour, cluster);
                        queue.add(neighbour);
                    }
                }
            }
        }
        return result;
    }

    private Cell cell(double latitude, double longitude) {
        return new Cell((int) Math.floor(latitude / GRID_DEGREES), (int) Math.floor(longitude / GRID_DEGREES));
    }

    private BigDecimal decimal(Double value) {
        return value == null || !Double.isFinite(value) ? null : BigDecimal.valueOf(value).setScale(4, RoundingMode.HALF_UP);
    }

    private double haversine(double latitude1, double longitude1, double latitude2, double longitude2) {
        double latitudeDistance = Math.toRadians(latitude2 - latitude1);
        double longitudeDistance = Math.toRadians(longitude2 - longitude1);
        double a = Math.sin(latitudeDistance / 2) * Math.sin(latitudeDistance / 2)
                + Math.cos(Math.toRadians(latitude1)) * Math.cos(Math.toRadians(latitude2))
                * Math.sin(longitudeDistance / 2) * Math.sin(longitudeDistance / 2);
        return 6371.0088 * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
    }

    private record GeoRecord(long id, double latitude, double longitude, Double pricePerM2) { }
    private record Cell(int latitudeIndex, int longitudeIndex) {
        String key() { return latitudeIndex + ":" + longitudeIndex; }
    }
    private record CellStats(int count, Double medianPricePerM2) { }
    public record GeoRebuildResult(long enrichedListings, long coordinateCells, long clusters, long clusteredListings) { }
}
