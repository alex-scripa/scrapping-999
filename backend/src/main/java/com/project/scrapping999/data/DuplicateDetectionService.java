package com.project.scrapping999.data;

import com.project.scrapping999.detail.ContentFingerprintService;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** Детерминированная группировка объявлений в кандидаты физических объектов. */
@Service
public class DuplicateDetectionService {
    public static final String ALGORITHM_VERSION = "dedupe-characteristics-v1";
    private static final double COORDINATE_GRID = 0.002;
    private static final double MATCH_THRESHOLD = 0.90;
    private static final int MAX_CANDIDATE_GROUP_SIZE = 10;

    private final JdbcTemplate jdbc;
    private final ContentFingerprintService fingerprints;

    public DuplicateDetectionService(JdbcTemplate jdbc, ContentFingerprintService fingerprints) {
        this.jdbc = jdbc;
        this.fingerprints = fingerprints;
    }

    @Transactional
    public DuplicateRebuildResult rebuild() {
        List<Candidate> candidates = jdbc.query("""
                SELECT id, COALESCE((SELECT 'LINEAGE:' || v.lineage_key FROM property_listing_version v WHERE v.id=property_listing.current_version_id),
                       'LEGACY_UNKNOWN:' || id) AS source_listing_id, property_type, title, description_sanitized, city, district, street,
                       street_number, address_raw, latitude, longitude, total_area_m2, rooms, floor
                  FROM property_listing
                 WHERE reuse_review_pending=FALSE AND current_price_mdl > 0
                """, (rs, rowNum) -> new Candidate(
                rs.getLong("id"), rs.getString("source_listing_id"), rs.getString("property_type"),
                rs.getString("title"), rs.getString("description_sanitized"), rs.getString("city"), rs.getString("district"),
                rs.getString("street"), rs.getString("street_number"), rs.getString("address_raw"),
                nullableDouble(rs.getObject("latitude")), nullableDouble(rs.getObject("longitude")),
                nullableDouble(rs.getObject("total_area_m2")), rs.getObject("rooms", Integer.class),
                rs.getObject("floor", Integer.class)));

        UnionFind union = new UnionFind(candidates.size());
        compareSpatialCandidates(candidates, union);
        compareAddressCandidates(candidates, union);

        Map<Integer, List<Integer>> rawComponents = new TreeMap<>();
        for (int index = 0; index < candidates.size(); index++) {
            rawComponents.computeIfAbsent(union.find(index), ignored -> new ArrayList<>()).add(index);
        }
        Map<Integer, List<Integer>> components = new TreeMap<>();
        int componentKey = 0;
        for (List<Integer> component : rawComponents.values()) {
            if (component.size() <= MAX_CANDIDATE_GROUP_SIZE) {
                components.put(componentKey++, component);
            } else {
                // Большая транзитивная группа обычно описывает дом или квартал, а не один объект.
                for (Integer index : component) components.put(componentKey++, List.of(index));
            }
        }

        jdbc.update("DELETE FROM property_object_listing_link");
        jdbc.update("DELETE FROM property_object");
        Timestamp now = Timestamp.from(Instant.now());
        List<Object[]> objects = new ArrayList<>(components.size());
        Map<Integer, String> componentKeys = new HashMap<>();
        Map<Integer, GroupProjection> projections = new HashMap<>();
        for (Map.Entry<Integer, List<Integer>> entry : components.entrySet()) {
            GroupProjection projection = project(entry.getValue(), candidates);
            String objectKey = fingerprints.fingerprint(Map.of("sourceListingIds", projection.sourceListingIds()));
            componentKeys.put(entry.getKey(), objectKey);
            projections.put(entry.getKey(), projection);
            objects.add(new Object[]{objectKey, projection.propertyType(), projection.representativeListingId(),
                    decimal(projection.latitude()), decimal(projection.longitude()), entry.getValue().size(),
                    decimal(projection.confidence()), ALGORITHM_VERSION, now, now});
        }
        jdbc.batchUpdate("""
                INSERT INTO property_object (
                    object_key, property_type, representative_listing_id, centroid_latitude,
                    centroid_longitude, listing_count, confidence, algorithm_version, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, objects);

        Map<String, Long> objectIds = new HashMap<>();
        jdbc.query("SELECT id, object_key FROM property_object",
                (org.springframework.jdbc.core.RowCallbackHandler) rs -> objectIds.put(rs.getString("object_key"), rs.getLong("id")));
        List<Object[]> links = new ArrayList<>(candidates.size());
        for (Map.Entry<Integer, List<Integer>> entry : components.entrySet()) {
            GroupProjection projection = projections.get(entry.getKey());
            Candidate representative = candidates.get(projection.representativeIndex());
            long objectId = objectIds.get(componentKeys.get(entry.getKey()));
            for (Integer index : entry.getValue()) {
                Candidate candidate = candidates.get(index);
                Match match = index == projection.representativeIndex()
                        ? new Match(1.0, List.of("REPRESENTATIVE")) : bestMatch(index, entry.getValue(), candidates);
                links.add(new Object[]{candidate.id(), objectId, decimal(match.score()),
                        entry.getValue().size() == 1 ? "SINGLETON" : "CHARACTERISTIC_MATCH",
                        fingerprints.json(match.reasons()), now});
            }
        }
        jdbc.batchUpdate("""
                INSERT INTO property_object_listing_link (
                    listing_id, object_id, match_score, match_method, match_reasons, linked_at
                ) VALUES (?, ?, ?, ?, ?::jsonb, ?)
                """, links);
        long duplicateGroups = components.values().stream().filter(group -> group.size() > 1).count();
        long listingsInDuplicateGroups = components.values().stream().filter(group -> group.size() > 1).mapToLong(List::size).sum();
        return new DuplicateRebuildResult(candidates.size(), components.size(), duplicateGroups, listingsInDuplicateGroups);
    }

    private void compareSpatialCandidates(List<Candidate> candidates, UnionFind union) {
        Map<GridCell, List<Integer>> buckets = new HashMap<>();
        for (int index = 0; index < candidates.size(); index++) {
            Candidate candidate = candidates.get(index);
            if (candidate.latitude() == null || candidate.longitude() == null) continue;
            buckets.computeIfAbsent(grid(candidate), ignored -> new ArrayList<>()).add(index);
        }
        for (Map.Entry<GridCell, List<Integer>> entry : buckets.entrySet()) {
            GridCell cell = entry.getKey();
            for (Integer left : entry.getValue()) {
                for (int latitudeDelta = -1; latitudeDelta <= 1; latitudeDelta++) {
                    for (int longitudeDelta = -1; longitudeDelta <= 1; longitudeDelta++) {
                        List<Integer> neighbours = buckets.get(new GridCell(cell.latitudeIndex() + latitudeDelta,
                                cell.longitudeIndex() + longitudeDelta));
                        if (neighbours == null) continue;
                        for (Integer right : neighbours) {
                            if (right <= left) continue;
                            if (match(candidates.get(left), candidates.get(right)).score() >= MATCH_THRESHOLD) union.union(left, right);
                        }
                    }
                }
            }
        }
    }

    private void compareAddressCandidates(List<Candidate> candidates, UnionFind union) {
        Map<String, List<Integer>> buckets = new HashMap<>();
        for (int index = 0; index < candidates.size(); index++) {
            Candidate candidate = candidates.get(index);
            String address = normalizedAddress(candidate);
            if (address.isBlank()) continue;
            buckets.computeIfAbsent(candidate.propertyType() + "|" + address, ignored -> new ArrayList<>()).add(index);
        }
        for (List<Integer> bucket : buckets.values()) {
            for (int leftIndex = 0; leftIndex < bucket.size(); leftIndex++) {
                for (int rightIndex = leftIndex + 1; rightIndex < bucket.size(); rightIndex++) {
                    int left = bucket.get(leftIndex), right = bucket.get(rightIndex);
                    if (match(candidates.get(left), candidates.get(right)).score() >= MATCH_THRESHOLD) union.union(left, right);
                }
            }
        }
    }

    private GroupProjection project(List<Integer> indices, List<Candidate> candidates) {
        List<String> sourceIds = indices.stream().map(index -> candidates.get(index).sourceListingId()).sorted().toList();
        int representativeIndex = indices.stream().min((left, right) -> Long.compare(candidates.get(left).id(), candidates.get(right).id())).orElseThrow();
        Candidate representative = candidates.get(representativeIndex);
        double latitude = indices.stream().map(candidates::get).map(Candidate::latitude).filter(java.util.Objects::nonNull).mapToDouble(Double::doubleValue).average().orElse(Double.NaN);
        double longitude = indices.stream().map(candidates::get).map(Candidate::longitude).filter(java.util.Objects::nonNull).mapToDouble(Double::doubleValue).average().orElse(Double.NaN);
        double confidence = indices.size() == 1 ? 1.0 : indices.stream().filter(index -> index != representativeIndex)
                .mapToDouble(index -> bestMatch(index, indices, candidates).score()).average().orElse(1.0);
        return new GroupProjection(representativeIndex, representative.id(), representative.propertyType(), sourceIds,
                Double.isFinite(latitude) ? latitude : null, Double.isFinite(longitude) ? longitude : null, confidence);
    }

    private Match bestMatch(int source, List<Integer> group, List<Candidate> candidates) {
        Match best = new Match(0, List.of());
        for (Integer target : group) {
            if (source == target) continue;
            Match candidate = match(candidates.get(source), candidates.get(target));
            if (candidate.score() > best.score()) best = candidate;
        }
        return best;
    }

    private Match match(Candidate left, Candidate right) {
        if (!java.util.Objects.equals(left.propertyType(), right.propertyType())) return new Match(0, List.of());
        String leftAddress = normalizedAddress(left), rightAddress = normalizedAddress(right);
        boolean sameAddress = !leftAddress.isBlank() && leftAddress.equals(rightAddress);
        boolean sameStreetAndNumber = !normalize(left.street()).isBlank()
                && normalize(left.street()).equals(normalize(right.street()))
                && !normalize(left.streetNumber()).isBlank()
                && normalize(left.streetNumber()).equals(normalize(right.streetNumber()))
                && normalize(left.city()).equals(normalize(right.city()));
        if (!sameAddress && !sameStreetAndNumber) return new Match(0, List.of());
        if (left.areaM2() == null || right.areaM2() == null || Math.max(left.areaM2(), right.areaM2()) <= 0) {
            return new Match(0, List.of());
        }
        double areaDifference = Math.abs(left.areaM2() - right.areaM2()) / Math.max(left.areaM2(), right.areaM2());
        if (areaDifference > 0.01) return new Match(0, List.of());
        if (left.rooms() == null || !left.rooms().equals(right.rooms())) return new Match(0, List.of());
        if (!java.util.Objects.equals(left.floor(), right.floor())) return new Match(0, List.of());
        double textSimilarity = jaccard(left.title() + " " + Objects.toString(left.description(), ""),
                right.title() + " " + Objects.toString(right.description(), ""));
        if (textSimilarity < 0.70) return new Match(0, List.of());

        List<String> reasons = new ArrayList<>();
        double score = 0.35;
        reasons.add(sameAddress ? "SAME_NORMALIZED_ADDRESS" : "SAME_STREET_AND_NUMBER");
        if (left.latitude() != null && right.latitude() != null && left.longitude() != null && right.longitude() != null) {
            double distance = haversine(left.latitude(), left.longitude(), right.latitude(), right.longitude());
            if (distance <= 0.05) { score += 0.15; reasons.add("COORDINATES_WITHIN_50M"); }
            else if (distance <= 0.15) { score += 0.08; reasons.add("COORDINATES_WITHIN_150M"); }
            else if (distance > 0.30) return new Match(0, List.of());
        }
        score += 0.20; reasons.add("AREA_WITHIN_1_PERCENT");
        score += 0.10; reasons.add("SAME_ROOMS");
        score += 0.10; reasons.add("SAME_FLOOR");
        score += Math.min(0.10, textSimilarity * 0.10); reasons.add("SIMILAR_TITLE_AND_DESCRIPTION");
        return new Match(Math.min(1, score), reasons);
    }

    private String normalizedAddress(Candidate candidate) {
        String direct = normalize(candidate.addressRaw());
        if (!direct.isBlank() && (direct.matches(".*\\d.*") || !normalize(candidate.street()).isBlank())) return direct;
        if (normalize(candidate.street()).isBlank()) return "";
        String composite = String.join(" ", normalize(candidate.city()), normalize(candidate.district()),
                normalize(candidate.street()), normalize(candidate.streetNumber())).trim();
        return normalize(composite);
    }

    private String normalize(String value) {
        if (value == null) return "";
        return value.toLowerCase(Locale.ROOT).replace('ё', 'е')
                .replaceAll("[^\\p{L}\\p{N}]+", " ").trim().replaceAll("\\s+", " ");
    }

    private double jaccard(String left, String right) {
        Set<String> leftTokens = new HashSet<>(Arrays.asList(normalize(left).split(" ")));
        Set<String> rightTokens = new HashSet<>(Arrays.asList(normalize(right).split(" ")));
        leftTokens.remove(""); rightTokens.remove("");
        if (leftTokens.isEmpty() || rightTokens.isEmpty()) return 0;
        Set<String> intersection = new HashSet<>(leftTokens); intersection.retainAll(rightTokens);
        Set<String> union = new HashSet<>(leftTokens); union.addAll(rightTokens);
        return (double) intersection.size() / union.size();
    }

    private GridCell grid(Candidate candidate) {
        return new GridCell((int) Math.floor(candidate.latitude() / COORDINATE_GRID),
                (int) Math.floor(candidate.longitude() / COORDINATE_GRID));
    }

    private double haversine(double latitude1, double longitude1, double latitude2, double longitude2) {
        double latitudeDistance = Math.toRadians(latitude2 - latitude1);
        double longitudeDistance = Math.toRadians(longitude2 - longitude1);
        double a = Math.sin(latitudeDistance / 2) * Math.sin(latitudeDistance / 2)
                + Math.cos(Math.toRadians(latitude1)) * Math.cos(Math.toRadians(latitude2))
                * Math.sin(longitudeDistance / 2) * Math.sin(longitudeDistance / 2);
        return 6371.0088 * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
    }

    private Double nullableDouble(Object value) { return value instanceof Number number ? number.doubleValue() : null; }
    private BigDecimal decimal(Double value) { return value == null || !Double.isFinite(value) ? null : BigDecimal.valueOf(value).setScale(4, RoundingMode.HALF_UP); }

    private record Candidate(long id, String sourceListingId, String propertyType, String title, String description, String city,
                             String district, String street, String streetNumber, String addressRaw,
                             Double latitude, Double longitude, Double areaM2, Integer rooms, Integer floor) { }
    private record GridCell(int latitudeIndex, int longitudeIndex) { }
    private record Match(double score, List<String> reasons) { }
    private record GroupProjection(int representativeIndex, long representativeListingId, String propertyType,
                                   List<String> sourceListingIds, Double latitude, Double longitude,
                                   double confidence) { }

    private static final class UnionFind {
        private final int[] parent;
        private final byte[] rank;
        UnionFind(int size) { parent = new int[size]; rank = new byte[size]; for (int index = 0; index < size; index++) parent[index] = index; }
        int find(int value) { if (parent[value] != value) parent[value] = find(parent[value]); return parent[value]; }
        void union(int left, int right) {
            int leftRoot = find(left), rightRoot = find(right); if (leftRoot == rightRoot) return;
            if (rank[leftRoot] < rank[rightRoot]) parent[leftRoot] = rightRoot;
            else if (rank[leftRoot] > rank[rightRoot]) parent[rightRoot] = leftRoot;
            else { parent[rightRoot] = leftRoot; rank[leftRoot]++; }
        }
    }

    public record DuplicateRebuildResult(long analyzedListings, long physicalObjects,
                                         long duplicateGroups, long listingsInDuplicateGroups) { }
}
