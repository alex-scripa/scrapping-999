package com.project.scrapping999.model;

import java.util.List;
import java.util.Optional;

/**
 * A price model segment; keys and filters match SEGMENTS in scripts/p02_v2_train.py.
 * priceColumn is the EUR asking price of the segment (converted at the NBM rate for MDL/USD listings).
 */
public record ModelSegment(String key, String label, String propertyType, String offerType, String priceUnit,
                           Range price, Range area, Range pricePerM2) {
    /** Plausible values, as the cleaning filters of the training script; outside them a listing is a data error. */
    public record Range(double min, double max) { }

    public static final String DEFAULT_KEY = "P02_APARTMENT_SALE";

    public static final List<ModelSegment> ALL = List.of(
            new ModelSegment(DEFAULT_KEY, "Продажа квартир", "APARTMENT", "SALE", "€",
                    new Range(5_000, 1_500_000), new Range(12, 350), new Range(300, 6_000)),
            new ModelSegment("P02_APARTMENT_RENT_MONTHLY", "Аренда квартир помесячно", "APARTMENT", "RENT_MONTHLY", "€/мес",
                    new Range(80, 5_000), new Range(12, 350), new Range(2, 40)),
            new ModelSegment("P02_HOUSE_SALE", "Продажа домов", "HOUSE", "SALE", "€",
                    new Range(5_000, 2_000_000), new Range(20, 1_000), new Range(50, 5_000)));

    public static ModelSegment of(String key) {
        String wanted = key == null || key.isBlank() ? DEFAULT_KEY : key.trim();
        return ALL.stream().filter(s -> s.key().equals(wanted)).findFirst()
                .orElseThrow(() -> new IllegalArgumentException("Неизвестный сегмент модели: " + wanted));
    }

    public static Optional<ModelSegment> forListing(String propertyType, String offerType) {
        return ALL.stream().filter(s -> s.propertyType().equals(propertyType) && s.offerType().equals(offerType)).findFirst();
    }

    public boolean sale() {
        return "SALE".equals(offerType);
    }

    /** SQL expression of the EUR asking price, given aliases s (sale) and r (rental) joined to listing p. */
    public static final String PRICE_JOINS = """
            LEFT JOIN property_sale_listing s ON s.listing_id = p.id AND p.offer_type = 'SALE'
            LEFT JOIN property_rental_listing r ON r.listing_id = p.id AND p.offer_type <> 'SALE'
            """;
    public static final String PRICE_EUR = "COALESCE(s.price_eur, r.rent_amount_eur)";

    /** SQL condition that the listing's price, area and price per m² are plausible for this segment. */
    public String plausibleSql() {
        return ("(%1$s BETWEEN %2$s AND %3$s AND p.total_area_m2 BETWEEN %4$s AND %5$s"
                + " AND %1$s / p.total_area_m2 BETWEEN %6$s AND %7$s)").formatted(PRICE_EUR, price.min(), price.max(),
                area.min(), area.max(), pricePerM2.min(), pricePerM2.max());
    }
}
