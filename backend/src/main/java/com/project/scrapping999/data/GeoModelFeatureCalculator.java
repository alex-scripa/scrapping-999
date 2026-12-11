package com.project.scrapping999.data;

import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/** Чистый расчёт геопризнаков без обучения и без использования цены самой цели. */
final class GeoModelFeatureCalculator {
    static final String METHOD_VERSION = "historical-comparables-osm-v2";
    static final int[] PRICE_AGE_WINDOWS_DAYS = {30, 60, 90};
    private static final double GRID_DEGREES = 0.01;
    private static final double[] RADII_METERS = {500, 1_000, 3_000};
    private static final double[] POI_RING_LIMITS_METERS = {250, 500, 1_000};
    private static final int MAX_CELL_OFFSET = 5;
    private static final int MIN_COMPARABLES_FOR_MEDIAN = 3;
    private static final double WEIGHTED_PRICE_HALF_LIFE_DAYS = 60;

    enum Category { SCHOOL, KINDERGARTEN, TRANSPORT, SUPERMARKET, PHARMACY, PARK, HEALTHCARE }
    record Listing(long id, String propertyType, double areaM2, double latitude, double longitude, Long objectId) { }
    record Observation(long id, long listingId, Instant capturedAt, String offerType,
                       Double priceMdl, boolean active, boolean sample,
                       Double areaM2, Double latitude, Double longitude, Instant priceAsOf,
                       Integer rooms, String buildingType, String condition) {
        Observation(long id, long listingId, Instant capturedAt, String offerType,
                    Double priceMdl, boolean active) {
            this(id, listingId, capturedAt, offerType, priceMdl, active, true,
                    null, null, null, capturedAt, null, null, null);
        }
        Observation(long id, long listingId, Instant capturedAt, String offerType,
                    Double priceMdl, boolean active, boolean sample) {
            this(id, listingId, capturedAt, offerType, priceMdl, active, sample,
                    null, null, null, capturedAt, null, null, null);
        }
        Observation(long id, long listingId, Instant capturedAt, String offerType,
                    Double priceMdl, boolean active, boolean sample,
                    Double areaM2, Double latitude, Double longitude) {
            this(id, listingId, capturedAt, offerType, priceMdl, active, sample,
                    areaM2, latitude, longitude, capturedAt, null, null, null);
        }
    }
    record Poi(Category category, double latitude, double longitude) { }
    record Feature(long listingId, Instant asOf, int[] comparableCounts, Double[] medianPrices,
                   int[][] windowComparableCounts, Double[][] windowMedianPrices,
                   Double[] weightedMedianPrices, Integer[] youngestComparableAges,
                   Integer[] medianComparableAges, int[] similarComparableCounts,
                   Double[] similarMedianPrices, Map<Category, Integer> nearestMeters,
                   Map<Category, Integer> poiCounts1km, Map<Category, int[]> poiCountBands) { }
    private record Cell(int latitude, int longitude) { }
    private record Candidate(Listing listing, String offerType, double pricePerM2,
                             Instant priceAsOf, Integer rooms, String buildingType, String condition) { }
    private record ComparablePrice(double pricePerM2, double distanceMeters, double ageDays) { }
    private record WeightedPrice(double price, double weight) { }

    List<Feature> calculate(List<Listing> listings, List<Observation> observations, List<Poi> pois) {
        Map<Long, Listing> byId = new HashMap<>();
        for (Listing listing : listings) byId.put(listing.id(), listing);
        Map<Cell, List<Poi>> poiGrid = new HashMap<>();
        for (Poi poi : pois) {
            if (validCoordinates(poi.latitude(), poi.longitude())) {
                poiGrid.computeIfAbsent(cell(poi.latitude(), poi.longitude()), ignored -> new ArrayList<>()).add(poi);
            }
        }

        List<Observation> ordered = new ArrayList<>(observations);
        ordered.sort(Comparator.comparing(Observation::capturedAt).thenComparingLong(Observation::id));
        Map<Long, Long> latestObservationIds = new HashMap<>();
        for (Observation observation : ordered) {
            if (observation.sample()) latestObservationIds.put(observation.listingId(), observation.id());
        }

        Map<Cell, Map<Long, Candidate>> candidateGrid = new HashMap<>();
        Map<Long, Candidate> currentCandidates = new HashMap<>();
        List<Feature> features = new ArrayList<>(listings.size());
        for (int start = 0; start < ordered.size();) {
            int end = start + 1;
            Instant at = ordered.get(start).capturedAt();
            while (end < ordered.size() && ordered.get(end).capturedAt().equals(at)) end++;

            // Сначала строим признаки всех целей на момент T; наблюдения с тем же T недоступны.
            for (int index = start; index < end; index++) {
                Observation observation = ordered.get(index);
                if (!observation.sample()
                        || !Long.valueOf(observation.id()).equals(latestObservationIds.get(observation.listingId()))) continue;
                Listing target = observedListing(byId.get(observation.listingId()), observation);
                if (target != null && validCoordinates(target.latitude(), target.longitude())) {
                    features.add(feature(target, observation, candidateGrid, poiGrid));
                }
            }
            for (int index = start; index < end; index++) {
                Observation observation = ordered.get(index);
                Candidate previous = currentCandidates.remove(observation.listingId());
                if (previous != null) {
                    Cell previousCell = cell(previous.listing().latitude(), previous.listing().longitude());
                    Map<Long, Candidate> bucket = candidateGrid.get(previousCell);
                    bucket.remove(previous.listing().id());
                    if (bucket.isEmpty()) candidateGrid.remove(previousCell);
                }
                Listing listing = observedListing(byId.get(observation.listingId()), observation);
                if (listing == null || !validCoordinates(listing.latitude(), listing.longitude())
                        || !observation.active() || !validPrice(listing.areaM2(), observation.priceMdl())
                        || !supportedOffer(observation.offerType())) continue;
                Instant priceAsOf = observation.priceAsOf() == null ? observation.capturedAt() : observation.priceAsOf();
                Candidate candidate = new Candidate(listing, observation.offerType(),
                        observation.priceMdl() / listing.areaM2(), priceAsOf,
                        observation.rooms(), normalize(observation.buildingType()), normalize(observation.condition()));
                currentCandidates.put(listing.id(), candidate);
                candidateGrid.computeIfAbsent(cell(listing.latitude(), listing.longitude()),
                        ignored -> new HashMap<>()).put(listing.id(), candidate);
            }
            start = end;
        }
        return features;
    }

    private Feature feature(Listing target, Observation observation,
                            Map<Cell, Map<Long, Candidate>> candidateGrid, Map<Cell, List<Poi>> poiGrid) {
        @SuppressWarnings("unchecked")
        List<ComparablePrice>[] prices = new List[RADII_METERS.length];
        @SuppressWarnings("unchecked")
        List<ComparablePrice>[] similarPrices = new List[RADII_METERS.length];
        for (int radius = 0; radius < RADII_METERS.length; radius++) {
            prices[radius] = new ArrayList<>();
            similarPrices[radius] = new ArrayList<>();
        }
        EnumMap<Category, Integer> nearest = new EnumMap<>(Category.class);
        EnumMap<Category, Integer> poiCounts1km = new EnumMap<>(Category.class);
        EnumMap<Category, int[]> poiCountBands = new EnumMap<>(Category.class);
        for (Category category : Category.values()) {
            poiCounts1km.put(category, 0);
            poiCountBands.put(category, new int[3]);
        }
        Cell origin = cell(target.latitude(), target.longitude());
        Instant asOf = observation.capturedAt();

        for (int lat = origin.latitude() - MAX_CELL_OFFSET; lat <= origin.latitude() + MAX_CELL_OFFSET; lat++) {
            for (int lon = origin.longitude() - MAX_CELL_OFFSET; lon <= origin.longitude() + MAX_CELL_OFFSET; lon++) {
                Cell neighbor = new Cell(lat, lon);
                Map<Long, Candidate> candidates = candidateGrid.get(neighbor);
                if (candidates != null && supportedOffer(observation.offerType())
                        && validArea(target.areaM2())) {
                    for (Candidate candidate : candidates.values()) {
                        if (candidate.listing().id() == target.id()
                                || sameObject(target, candidate.listing())
                                || !target.propertyType().equals(candidate.listing().propertyType())
                                || !observation.offerType().equals(candidate.offerType())
                                || candidate.listing().areaM2() < target.areaM2() * 0.5
                                || candidate.listing().areaM2() > target.areaM2() * 2.0) continue;
                        double ageDays = priceAgeDays(candidate.priceAsOf(), asOf);
                        if (!Double.isFinite(ageDays)) continue;
                        double distance = haversineMeters(target.latitude(), target.longitude(),
                                candidate.listing().latitude(), candidate.listing().longitude());
                        ComparablePrice comparable = new ComparablePrice(candidate.pricePerM2(), distance, ageDays);
                        for (int radius = 0; radius < RADII_METERS.length; radius++) {
                            if (distance <= RADII_METERS[radius]) {
                                prices[radius].add(comparable);
                                if (compatibleAttributes(observation, candidate)) similarPrices[radius].add(comparable);
                            }
                        }
                    }
                }
                List<Poi> nearbyPois = poiGrid.get(neighbor);
                if (nearbyPois == null) continue;
                for (Poi poi : nearbyPois) {
                    double distance = haversineMeters(target.latitude(), target.longitude(),
                            poi.latitude(), poi.longitude());
                    if (distance > RADII_METERS[2]) continue;
                    int rounded = (int) Math.round(distance);
                    nearest.merge(poi.category(), rounded, Math::min);
                    if (distance <= POI_RING_LIMITS_METERS[2]) {
                        poiCounts1km.merge(poi.category(), 1, Integer::sum);
                        int band = distance <= POI_RING_LIMITS_METERS[0] ? 0
                                : distance <= POI_RING_LIMITS_METERS[1] ? 1 : 2;
                        poiCountBands.get(poi.category())[band]++;
                    }
                }
            }
        }

        int[] counts = new int[RADII_METERS.length];
        Double[] medians = new Double[RADII_METERS.length];
        Double[] weightedMedians = new Double[RADII_METERS.length];
        Integer[] youngestAges = new Integer[RADII_METERS.length];
        Integer[] medianAges = new Integer[RADII_METERS.length];
        int[] similarCounts = new int[RADII_METERS.length];
        Double[] similarMedians = new Double[RADII_METERS.length];
        int[][] windowCounts = new int[PRICE_AGE_WINDOWS_DAYS.length][RADII_METERS.length];
        Double[][] windowMedians = new Double[PRICE_AGE_WINDOWS_DAYS.length][RADII_METERS.length];
        for (int radius = 0; radius < RADII_METERS.length; radius++) {
            counts[radius] = prices[radius].size();
            medians[radius] = medianPrice(prices[radius]);
            weightedMedians[radius] = weightedMedian(prices[radius], RADII_METERS[radius]);
            youngestAges[radius] = youngestAge(prices[radius]);
            medianAges[radius] = medianAge(prices[radius]);
            similarCounts[radius] = similarPrices[radius].size();
            similarMedians[radius] = medianPrice(similarPrices[radius]);
            for (int window = 0; window < PRICE_AGE_WINDOWS_DAYS.length; window++) {
                int maximumAge = PRICE_AGE_WINDOWS_DAYS[window];
                List<ComparablePrice> recent = prices[radius].stream()
                        .filter(price -> price.ageDays() <= maximumAge).toList();
                windowCounts[window][radius] = recent.size();
                windowMedians[window][radius] = medianPrice(recent);
            }
        }
        return new Feature(target.id(), observation.capturedAt(), counts, medians,
                windowCounts, windowMedians, weightedMedians, youngestAges, medianAges,
                similarCounts, similarMedians, nearest, poiCounts1km, poiCountBands);
    }

    private Double medianPrice(List<ComparablePrice> prices) {
        if (prices.size() < MIN_COMPARABLES_FOR_MEDIAN) return null;
        List<Double> sorted = prices.stream().map(ComparablePrice::pricePerM2).sorted().toList();
        int middle = sorted.size() / 2;
        return sorted.size() % 2 == 0
                ? (sorted.get(middle - 1) + sorted.get(middle)) / 2
                : sorted.get(middle);
    }

    private Double weightedMedian(List<ComparablePrice> prices, double radiusMeters) {
        List<WeightedPrice> weighted = prices.stream()
                .filter(price -> price.ageDays() <= PRICE_AGE_WINDOWS_DAYS[PRICE_AGE_WINDOWS_DAYS.length - 1])
                .map(price -> new WeightedPrice(price.pricePerM2(),
                        Math.exp(-price.distanceMeters() / radiusMeters)
                                * Math.exp(-Math.log(2) * price.ageDays() / WEIGHTED_PRICE_HALF_LIFE_DAYS)))
                .sorted(Comparator.comparingDouble(WeightedPrice::price))
                .toList();
        if (weighted.size() < MIN_COMPARABLES_FOR_MEDIAN) return null;
        double totalWeight = weighted.stream().mapToDouble(WeightedPrice::weight).sum();
        double cumulative = 0;
        for (WeightedPrice value : weighted) {
            cumulative += value.weight();
            if (cumulative >= totalWeight / 2) return value.price();
        }
        return weighted.getLast().price();
    }

    private Integer youngestAge(List<ComparablePrice> prices) {
        if (prices.isEmpty()) return null;
        return (int) Math.floor(prices.stream().mapToDouble(ComparablePrice::ageDays).min().orElseThrow());
    }

    private Integer medianAge(List<ComparablePrice> prices) {
        if (prices.isEmpty()) return null;
        List<Double> sorted = prices.stream().map(ComparablePrice::ageDays).sorted().toList();
        int middle = sorted.size() / 2;
        double median = sorted.size() % 2 == 0
                ? (sorted.get(middle - 1) + sorted.get(middle)) / 2
                : sorted.get(middle);
        return (int) Math.round(median);
    }

    private double priceAgeDays(Instant priceAsOf, Instant asOf) {
        if (priceAsOf == null) return Double.NaN;
        long seconds = Duration.between(priceAsOf, asOf).getSeconds();
        return seconds < 0 ? Double.NaN : seconds / 86_400.0;
    }

    private boolean compatibleAttributes(Observation target, Candidate candidate) {
        if (target.rooms() != null && candidate.rooms() != null && !target.rooms().equals(candidate.rooms())) return false;
        String targetBuilding = normalize(target.buildingType());
        if (targetBuilding != null && candidate.buildingType() != null
                && !targetBuilding.equals(candidate.buildingType())) return false;
        String targetCondition = normalize(target.condition());
        return targetCondition == null || candidate.condition() == null || targetCondition.equals(candidate.condition());
    }

    private String normalize(String value) {
        if (value == null || value.isBlank()) return null;
        return value.trim().replaceAll("\\s+", " ").toUpperCase(java.util.Locale.ROOT);
    }

    private boolean sameObject(Listing a, Listing b) {
        return a.objectId() != null && a.objectId().equals(b.objectId());
    }

    private Listing observedListing(Listing fallback, Observation observation) {
        if (fallback == null) return null;
        double area = observation.areaM2() != null ? observation.areaM2() : fallback.areaM2();
        double latitude = observation.latitude() != null ? observation.latitude() : fallback.latitude();
        double longitude = observation.longitude() != null ? observation.longitude() : fallback.longitude();
        return new Listing(fallback.id(), fallback.propertyType(), area, latitude, longitude, fallback.objectId());
    }

    private boolean validPrice(double area, Double price) {
        return validArea(area) && price != null && Double.isFinite(price) && price > 0;
    }

    private boolean validArea(double area) {
        return Double.isFinite(area) && area >= 5 && area <= 2_000;
    }

    private boolean supportedOffer(String offer) {
        return "SALE".equals(offer) || "RENT_MONTHLY".equals(offer) || "RENT_DAILY".equals(offer);
    }

    private boolean validCoordinates(double lat, double lon) {
        return Double.isFinite(lat) && Double.isFinite(lon)
                && lat >= 45 && lat <= 49 && lon >= 26 && lon <= 31;
    }

    private Cell cell(double lat, double lon) {
        return new Cell((int) Math.floor(lat / GRID_DEGREES), (int) Math.floor(lon / GRID_DEGREES));
    }

    private double haversineMeters(double lat1, double lon1, double lat2, double lon2) {
        double dLat = Math.toRadians(lat2 - lat1);
        double dLon = Math.toRadians(lon2 - lon1);
        double a = Math.sin(dLat / 2) * Math.sin(dLat / 2)
                + Math.cos(Math.toRadians(lat1)) * Math.cos(Math.toRadians(lat2))
                * Math.sin(dLon / 2) * Math.sin(dLon / 2);
        return 6_371_008.8 * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
    }
}
