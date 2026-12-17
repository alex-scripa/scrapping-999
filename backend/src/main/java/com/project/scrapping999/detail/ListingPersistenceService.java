package com.project.scrapping999.detail;

import com.project.scrapping999.domain.ListingDiscoveryQueue;
import com.project.scrapping999.domain.OfferType;
import com.project.scrapping999.domain.PriceBasis;
import com.project.scrapping999.domain.RentalPeriodType;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.sql.Timestamp;
import java.time.Instant;
import java.time.LocalDate;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import org.springframework.dao.EmptyResultDataAccessException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** Transactional router for the common listing, exactly one current subtype, attributes and price periods. */
@Service
public class ListingPersistenceService {
    private static final String PARSER_VERSION = "phase3-v5";
    private static final String NORMALIZATION_VERSION = "phase3-v4";
    private final JdbcTemplate jdbc;
    private final ContentFingerprintService fingerprints;
    private final ListingVersionService versions;

    public ListingPersistenceService(JdbcTemplate jdbc, ContentFingerprintService fingerprints, ListingVersionService versions) {
        this.jdbc = jdbc;
        this.fingerprints = fingerprints;
        this.versions = versions;
    }

    @Transactional
    public void persist(ListingDiscoveryQueue queue, RawPropertyListing raw, NormalizedProperty normalized,
                        List<String> warnings, BnmExchangeRateClient.ExchangeRate sourceRate,
                        BnmExchangeRateClient.ExchangeRate eurRate) {
        Instant now = Instant.now();
        Timestamp timestamp = Timestamp.from(now);
        var priorVersion = versions.prepare(queue.getSource().name(), queue.getSourceListingId(), normalized, timestamp);
        ExistingState previous = existingState(queue);
        BigDecimal amountMdl = raw.price().amount().multiply(sourceRate.value()).setScale(2, RoundingMode.HALF_UP);
        BigDecimal amountEur = "EUR".equals(raw.price().currency()) ? raw.price().amount()
                : amountMdl.divide(eurRate.value(), 2, RoundingMode.HALF_UP);
        Map<String, Object> snapshot = snapshot(raw, normalized);
        String fingerprint = fingerprints.fingerprint(snapshot);
        Long listingId = jdbc.queryForObject("""
                INSERT INTO property_listing (
                    source, source_listing_id, canonical_url, property_type, property_subtype, offer_type, title,
                    description_sanitized, description_language, published_at, source_updated_at, first_seen_at, last_seen_at, last_scraped_at, is_active,
                    content_fingerprint, parser_version, normalization_version, parse_status, validation_errors,
                    country, region, city, locality, district, subdistrict, street, street_number, address_raw, latitude, longitude,
                    location_precision, location_source, raw_attributes, raw_amenities, raw_location, raw_listing_snapshot,
                    rooms, bedrooms, bathrooms, total_area_m2, living_area_m2, kitchen_area_m2, land_area_m2, land_area_are, attic_area_m2,
                    floor, floors_total, construction_year, ceiling_height_m, housing_stock, building_type, developer, layout_type,
                    condition_raw, condition_normalized, renovation_level, construction_stage, move_in_ready, balcony_count, loggia_count, water_supply_type, sewerage_type,
                    gas_supply, heating_type, seller_category, created_at, updated_at
                ) VALUES (
                    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, TRUE, ?, ?, ?, 'PARSED', ?::jsonb,
                    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?::jsonb, ?::jsonb, ?::jsonb, ?::jsonb,
                    ?, ?, ?, ?, ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (source, source_listing_id) DO UPDATE SET
                    canonical_url=EXCLUDED.canonical_url, property_type=EXCLUDED.property_type, property_subtype=EXCLUDED.property_subtype,
                    offer_type=EXCLUDED.offer_type, title=EXCLUDED.title, description_sanitized=EXCLUDED.description_sanitized,
                    description_language=EXCLUDED.description_language, published_at=EXCLUDED.published_at,
                    source_updated_at=EXCLUDED.source_updated_at,
                    last_seen_at=EXCLUDED.last_seen_at, last_scraped_at=EXCLUDED.last_scraped_at,
                    is_active=TRUE, inactive_at=NULL, missed_successful_runs=0,
                    availability_status='ACTIVE', http_404_confirmation_count=0, last_http_404_at=NULL,
                    content_fingerprint=EXCLUDED.content_fingerprint,
                    parser_version=EXCLUDED.parser_version, normalization_version=EXCLUDED.normalization_version, parse_status='PARSED',
                    validation_errors=EXCLUDED.validation_errors, country=EXCLUDED.country, region=EXCLUDED.region, city=EXCLUDED.city,
                    locality=EXCLUDED.locality, district=EXCLUDED.district, subdistrict=EXCLUDED.subdistrict, street=EXCLUDED.street,
                    street_number=EXCLUDED.street_number, address_raw=EXCLUDED.address_raw, latitude=EXCLUDED.latitude, longitude=EXCLUDED.longitude,
                    location_precision=EXCLUDED.location_precision, location_source=EXCLUDED.location_source, raw_attributes=EXCLUDED.raw_attributes,
                    raw_amenities=EXCLUDED.raw_amenities, raw_location=EXCLUDED.raw_location,
                    raw_listing_snapshot=CASE WHEN property_listing.content_fingerprint IS DISTINCT FROM EXCLUDED.content_fingerprint
                        THEN EXCLUDED.raw_listing_snapshot ELSE property_listing.raw_listing_snapshot END,
                    rooms=EXCLUDED.rooms, bedrooms=EXCLUDED.bedrooms, bathrooms=EXCLUDED.bathrooms, total_area_m2=EXCLUDED.total_area_m2,
                    living_area_m2=EXCLUDED.living_area_m2, kitchen_area_m2=EXCLUDED.kitchen_area_m2, land_area_m2=EXCLUDED.land_area_m2,
                    land_area_are=EXCLUDED.land_area_are, attic_area_m2=EXCLUDED.attic_area_m2, floor=EXCLUDED.floor, floors_total=EXCLUDED.floors_total,
                    construction_year=EXCLUDED.construction_year, ceiling_height_m=EXCLUDED.ceiling_height_m, housing_stock=EXCLUDED.housing_stock,
                    building_type=EXCLUDED.building_type, developer=EXCLUDED.developer, layout_type=EXCLUDED.layout_type,
                    condition_raw=EXCLUDED.condition_raw, condition_normalized=EXCLUDED.condition_normalized, renovation_level=EXCLUDED.renovation_level,
                    construction_stage=EXCLUDED.construction_stage, move_in_ready=EXCLUDED.move_in_ready,
                    balcony_count=EXCLUDED.balcony_count, loggia_count=EXCLUDED.loggia_count, water_supply_type=EXCLUDED.water_supply_type,
                    sewerage_type=EXCLUDED.sewerage_type, gas_supply=EXCLUDED.gas_supply, heating_type=EXCLUDED.heating_type,
                    seller_category=EXCLUDED.seller_category, updated_at=EXCLUDED.updated_at
                RETURNING id
                """, Long.class, commonParameters(queue, raw, normalized, warnings, fingerprint, timestamp));
        jdbc.update("UPDATE property_listing SET source_price_amount=?, source_currency=?, current_price_mdl=?, bnm_exchange_rate=?, bnm_rate_date=? WHERE id=?",
                raw.price().amount(), raw.price().currency(), amountMdl, sourceRate.value(), sourceRate.date(), listingId);
        // Persist every safe source feature, including typed and currently unknown fields.
        // Replace the current attribute/amenity projection so fields removed from
        // a changed source page do not remain as stale values.
        jdbc.update("DELETE FROM property_listing_attribute WHERE listing_id=?", listingId);
        jdbc.update("DELETE FROM property_listing_amenity WHERE listing_id=?", listingId);
        persistAttributes(listingId, normalized.rawAttributes(), timestamp);
        persistAmenities(listingId, normalized.amenities(), timestamp);
        if (raw.offerType() == OfferType.SALE) {
            persistSale(listingId, raw.price().amount(), raw.price().currency(), amountMdl, amountEur, normalized.fields(), sourceRate, timestamp);
            jdbc.update("DELETE FROM property_rental_listing WHERE listing_id=?", listingId);

        } else if (raw.offerType() == OfferType.RENT_DAILY || raw.offerType() == OfferType.RENT_MONTHLY) {
            RentalPeriodType period = rentalPeriod(raw.offerType());
            persistRental(listingId, raw.price().amount(), raw.price().currency(), amountMdl, amountEur, period, normalized.fields(), sourceRate, timestamp);
            jdbc.update("DELETE FROM property_sale_listing WHERE listing_id=?", listingId);

        } else {
            throw new IllegalArgumentException("Unsupported offer type reached listing persistence: " + raw.offerType());
        }
        Map<String,Object> versionIdentity = new LinkedHashMap<>();
        versionIdentity.put("sourceFingerprint", fingerprint);
        versionIdentity.put("sourceRate", sourceRate.value().stripTrailingZeros());
        versionIdentity.put("sourceRateDate", sourceRate.date().toString());
        versionIdentity.put("eurRate", eurRate.value().stripTrailingZeros());
        versionIdentity.put("eurRateDate", eurRate.date().toString());
        long versionId = versions.captureCurrent(listingId, fingerprints.fingerprint(versionIdentity), amountMdl, timestamp, priorVersion, fingerprints.json(versionIdentity));
        persistHistory(listingId, versionId, raw.price().amount(), raw.price().currency(), amountMdl, amountEur,
                raw.offerType() == OfferType.SALE ? PriceBasis.TOTAL_SALE : priceBasis(rentalPeriod(raw.offerType())), sourceRate, timestamp);
        persistSnapshotAndLifecycle(listingId, raw, normalized, fingerprint, amountMdl, timestamp, previous);
        jdbc.update("UPDATE property_listing_snapshot SET listing_version_id=? WHERE listing_id=? AND content_fingerprint=? AND listing_version_id IS NULL AND captured_at=?", versionId, listingId, fingerprint, timestamp);
    }

    private ExistingState existingState(ListingDiscoveryQueue queue) {
        try {
            return jdbc.queryForObject("""
                    SELECT id, content_fingerprint, current_price_mdl, source_price_amount, source_currency,
                           offer_type, is_active, availability_status
                      FROM property_listing
                     WHERE source=? AND source_listing_id=?
                    """, (rs, rowNum) -> new ExistingState(rs.getLong("id"), rs.getString("content_fingerprint"),
                    rs.getBigDecimal("current_price_mdl"), rs.getBigDecimal("source_price_amount"),
                    rs.getString("source_currency"), rs.getString("offer_type"), rs.getBoolean("is_active"),
                    rs.getString("availability_status")),
                    queue.getSource().name(), queue.getSourceListingId());
        } catch (EmptyResultDataAccessException exception) {
            return null;
        }
    }

    private void persistSnapshotAndLifecycle(long listingId, RawPropertyListing raw, NormalizedProperty normalized,
                                             String fingerprint, BigDecimal amountMdl, Timestamp now,
                                             ExistingState previous) {
        List<String> changeTypes = new java.util.ArrayList<>();
        if (previous == null) changeTypes.add("FIRST_SEEN");
        else {
            if (!java.util.Objects.equals(previous.fingerprint(), fingerprint)) changeTypes.add("UPDATED");
            if (!previous.active()) changeTypes.add("REACTIVATED");
            else if ("SUSPECTED_UNAVAILABLE".equals(previous.availabilityStatus())) {
                changeTypes.add("AVAILABILITY_RESTORED");
            }
            boolean sameAmount = previous.sourcePriceAmount() != null
                    && previous.sourcePriceAmount().compareTo(raw.price().amount()) == 0;
            boolean sameCurrency = java.util.Objects.equals(previous.sourceCurrency(), raw.price().currency());
            boolean sameBasis = java.util.Objects.equals(previous.offerType(), raw.offerType().name());
            if (!sameAmount || !sameCurrency || !sameBasis) {
                if (sameCurrency && sameBasis && previous.sourcePriceAmount() != null) {
                    int comparison = raw.price().amount().compareTo(previous.sourcePriceAmount());
                    if (comparison < 0) changeTypes.add("PRICE_DECREASED");
                    else if (comparison > 0) changeTypes.add("PRICE_INCREASED");
                } else {
                    changeTypes.add("SOURCE_PRICE_CHANGED");
                }
            }
        }
        jdbc.update("""
                INSERT INTO property_listing_snapshot (
                    listing_id, content_fingerprint, captured_at, last_observed_at, change_types,
                    title, description_sanitized, offer_type, source_price_amount, source_currency,
                    current_price_mdl, is_active, typed_features, raw_attributes, raw_amenities,
                    raw_location, raw_listing_snapshot, parser_version, normalization_version
                ) VALUES (?, ?, ?, ?, ?::jsonb, ?, ?, ?, ?, ?, ?, TRUE, ?::jsonb, ?::jsonb, ?::jsonb,
                          ?::jsonb, ?::jsonb, ?, ?)
                ON CONFLICT (listing_id, content_fingerprint) DO UPDATE SET
                    last_observed_at=EXCLUDED.last_observed_at,
                    is_active=EXCLUDED.is_active
                """, listingId, fingerprint, now, now, json(changeTypes), DescriptionSanitizer.removeContacts(raw.title()),
                normalized.descriptionSanitized(), raw.offerType().name(), raw.price().amount(),
                raw.price().currency(), amountMdl, json(normalized.fields()), json(normalized.rawAttributes()),
                json(normalized.amenities()), json(normalized.location()), json(snapshot(raw, normalized)),
                PARSER_VERSION, NORMALIZATION_VERSION);

        Map<String, Object> newState = state(true, fingerprint, amountMdl, raw.price().amount(),
                raw.price().currency(), raw.offerType().name(), "ACTIVE");
        Map<String, Object> oldState = previous == null ? null
                : state(previous.active(), previous.fingerprint(), previous.priceMdl(), previous.sourcePriceAmount(),
                        previous.sourceCurrency(), previous.offerType(), previous.availabilityStatus());
        for (String eventType : changeTypes) {
            insertLifecycleEvent(listingId, eventType, now, oldState, newState,
                    Map.of("origin", "DETAIL_PAGE", "parserVersion", PARSER_VERSION,
                            "priceSemantics", "SOURCE_ASKING_PRICE"));
        }
    }

    private void insertLifecycleEvent(long listingId, String eventType, Timestamp now,
                                      Map<String, Object> previousState, Map<String, Object> newState,
                                      Map<String, Object> details) {
        jdbc.update("""
                INSERT INTO property_listing_lifecycle_event (
                    listing_id, event_type, occurred_at, previous_state, new_state, details
                ) VALUES (?, ?, ?, ?::jsonb, ?::jsonb, ?::jsonb)
                """, listingId, eventType, now, previousState == null ? null : json(previousState),
                newState == null ? null : json(newState), json(details));
    }

    private Map<String, Object> state(boolean active, String fingerprint, BigDecimal priceMdl,
                                      BigDecimal sourcePrice, String currency, String offerType,
                                      String availabilityStatus) {
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("active", active);
        result.put("fingerprint", fingerprint);
        result.put("priceMdl", priceMdl);
        result.put("sourcePriceAmount", sourcePrice);
        result.put("sourceCurrency", currency);
        result.put("offerType", offerType);
        result.put("availabilityStatus", availabilityStatus);
        return result;
    }

    private record ExistingState(long id, String fingerprint, BigDecimal priceMdl,
                                 BigDecimal sourcePriceAmount, String sourceCurrency, String offerType,
                                 boolean active, String availabilityStatus) { }

    private Object[] commonParameters(ListingDiscoveryQueue queue, RawPropertyListing raw, NormalizedProperty normalized, List<String> warnings, String fingerprint, Timestamp timestamp) {
        RawPropertyLocation location = normalized.location(); Map<String, Object> f = normalized.fields();
        java.time.Instant publishedAt = raw.publishedAt() != null ? raw.publishedAt() : asInstant(f.get("published_at"));
        java.time.Instant sourceUpdatedAt = raw.sourceUpdatedAt() != null ? raw.sourceUpdatedAt() : asInstant(f.get("source_updated_at"));
        return new Object[] { queue.getSource().name(), queue.getSourceListingId(), queue.getCanonicalUrl(), normalized.propertyType().name(), normalized.propertySubtype().name(), raw.offerType().name(), DescriptionSanitizer.removeContacts(raw.title()),
                normalized.descriptionSanitized(), normalized.descriptionLanguage(), publishedAt == null ? null : Timestamp.from(publishedAt), sourceUpdatedAt == null ? null : Timestamp.from(sourceUpdatedAt), timestamp, timestamp, timestamp, fingerprint, PARSER_VERSION, NORMALIZATION_VERSION, json(warnings),
                location.country(), location.region(), location.city(), location.locality(), location.district(), location.subdistrict(), location.street(), location.streetNumber(), location.addressRaw(), location.latitude(), location.longitude(),
                precision(location), "DETAIL_PAGE", json(normalized.rawAttributes()), json(normalized.amenities()), json(location), json(snapshot(raw, normalized)),
                f.get("rooms"), f.get("bedrooms"), f.get("bathrooms"), f.get("total_area_m2"), f.get("living_area_m2"), f.get("kitchen_area_m2"), f.get("land_area_m2"), f.get("land_area_are"), f.get("attic_area_m2"),
                f.get("floor"), f.get("floors_total"), f.get("construction_year"), f.get("ceiling_height_m"), f.get("housing_stock"), f.get("building_type"), f.get("developer"), f.get("layout_type"),
                f.get("condition_raw"), f.get("condition_normalized"), f.get("renovation_level"), f.get("construction_stage"), f.get("move_in_ready"), f.get("balcony_count"), f.get("loggia_count"), f.get("water_supply_type"), f.get("sewerage_type"),
                f.get("gas_supply"), f.get("heating_type"), f.get("seller_category"), timestamp, timestamp };
    }

    private java.time.Instant asInstant(Object value) {
        if (value instanceof java.time.Instant instant) return instant;
        if (value instanceof java.sql.Timestamp timestamp) return timestamp.toInstant();
        if (value instanceof java.time.OffsetDateTime dateTime) return dateTime.toInstant();
        return null;
    }

    private void persistSale(long listingId, BigDecimal amount, String currency, BigDecimal mdl, BigDecimal eur, Map<String, Object> fields, BnmExchangeRateClient.ExchangeRate rate, Timestamp now) {
        BigDecimal pricePerM2 = perM2(amount, fields);
        jdbc.update("INSERT INTO property_sale_listing (listing_id, sale_price, currency, price_mdl, price_eur, price_per_m2, exchange_rate, exchange_rate_date, exchange_rate_source, created_at, updated_at) "
                + "VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'BNM', ?, ?) ON CONFLICT (listing_id) DO UPDATE SET sale_price=EXCLUDED.sale_price, currency=EXCLUDED.currency, price_mdl=EXCLUDED.price_mdl, price_eur=EXCLUDED.price_eur, price_per_m2=EXCLUDED.price_per_m2, exchange_rate=EXCLUDED.exchange_rate, exchange_rate_date=EXCLUDED.exchange_rate_date, exchange_rate_source='BNM', updated_at=EXCLUDED.updated_at",
                listingId, amount, currency, mdl, eur, pricePerM2, rate.value(), rate.date(), now, now);
    }

    private void persistRental(long listingId, BigDecimal amount, String currency, BigDecimal mdl, BigDecimal eur, RentalPeriodType period, Map<String, Object> fields, BnmExchangeRateClient.ExchangeRate rate, Timestamp now) {
        jdbc.update("INSERT INTO property_rental_listing (listing_id, rent_amount, currency, rent_amount_mdl, rent_amount_eur, rent_per_m2, rental_period_type, exchange_rate, exchange_rate_date, exchange_rate_source, created_at, updated_at) "
                + "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'BNM', ?, ?) ON CONFLICT (listing_id) DO UPDATE SET rent_amount=EXCLUDED.rent_amount, currency=EXCLUDED.currency, rent_amount_mdl=EXCLUDED.rent_amount_mdl, rent_amount_eur=EXCLUDED.rent_amount_eur, rent_per_m2=EXCLUDED.rent_per_m2, rental_period_type=EXCLUDED.rental_period_type, exchange_rate=EXCLUDED.exchange_rate, exchange_rate_date=EXCLUDED.exchange_rate_date, exchange_rate_source='BNM', updated_at=EXCLUDED.updated_at",
                listingId, amount, currency, mdl, eur, perM2(amount, fields), period.name(), rate.value(), rate.date(), now, now);
    }

    private void persistHistory(long listingId, long versionId, BigDecimal amount, String currency, BigDecimal mdl, BigDecimal eur, PriceBasis basis, BnmExchangeRateClient.ExchangeRate rate, Timestamp now) {
        int extended = jdbc.update("UPDATE property_price_history SET valid_to=?, observed_at=? WHERE id=(SELECT id FROM property_price_history "
                + "WHERE listing_id=? ORDER BY valid_from DESC, id DESC LIMIT 1) AND amount=? AND currency=? AND price_basis=? AND listing_version_id=?",
                now, now, listingId, amount, currency, basis.name(), versionId);
        if (extended == 0) {
            jdbc.update("UPDATE property_price_history SET valid_to=? WHERE id=(SELECT id FROM property_price_history WHERE listing_id=? ORDER BY valid_from DESC, id DESC LIMIT 1)", now, listingId);
            jdbc.update("INSERT INTO property_price_history (listing_id, listing_version_id, amount, currency, amount_mdl, amount_eur, price_basis, exchange_rate, exchange_rate_date, exchange_rate_source, valid_from, valid_to, observed_at) "
                    + "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'BNM', ?, ?, ?)", listingId, versionId, amount, currency, mdl, eur, basis.name(), rate.value(), rate.date(), now, now, now);
        }
    }

    private void persistAttributes(long listingId, List<RawPropertyAttribute> attributes, Timestamp now) {
        for (RawPropertyAttribute attribute : attributes) {
            String code = code(attribute.label());
            jdbc.update("INSERT INTO property_listing_attribute (listing_id, attribute_code, raw_label, raw_value, normalized_text, value_type, first_seen_at, last_seen_at) "
                    + "VALUES (?, ?, ?, ?, ?, 'TEXT', ?, ?) ON CONFLICT (listing_id, attribute_code, raw_value) DO UPDATE SET last_seen_at=EXCLUDED.last_seen_at",
                    listingId, code, attribute.label(), attribute.value(), attribute.value(), now, now);
        }
    }

    private void persistAmenities(long listingId, List<RawPropertyAmenity> amenities, Timestamp now) {
        for (RawPropertyAmenity amenity : amenities) {
            jdbc.update("INSERT INTO property_listing_amenity (listing_id, amenity_code, raw_label, raw_value, normalized_boolean, first_seen_at, last_seen_at) "
                    + "VALUES (?, ?, ?, ?, TRUE, ?, ?) ON CONFLICT (listing_id, amenity_code) DO UPDATE SET raw_label=EXCLUDED.raw_label, raw_value=EXCLUDED.raw_value, normalized_boolean=TRUE, last_seen_at=EXCLUDED.last_seen_at",
                    listingId, amenityCode(amenity.label()), amenity.label(), amenity.value(), now, now);
        }
    }

    private Map<String, Object> snapshot(RawPropertyListing raw, NormalizedProperty normalized) {
        Map<String, Object> snapshot = new LinkedHashMap<>();
        snapshot.put("title", DescriptionSanitizer.removeContacts(raw.title())); snapshot.put("description", normalized.descriptionSanitized()); snapshot.put("price", raw.price());
        snapshot.put("offerType", raw.offerType()); snapshot.put("propertyType", normalized.propertyType()); snapshot.put("propertySubtype", normalized.propertySubtype());
        snapshot.put("sourceUpdatedAt", raw.sourceUpdatedAt()); snapshot.put("publishedAt", raw.publishedAt());
        snapshot.put("typedFeatures", normalized.fields());
        snapshot.put("attributes", normalized.rawAttributes()); snapshot.put("amenities", normalized.amenities()); snapshot.put("location", normalized.location());
        return snapshot;
    }
    private String json(Object value) { return fingerprints.json(value); }
    private String precision(RawPropertyLocation location) { return location.latitude() != null && location.longitude() != null ? "EXACT" : location.street() != null ? "STREET" : location.district() != null ? "DISTRICT" : location.locality() != null ? "LOCALITY" : "UNKNOWN"; }
    private BigDecimal perM2(BigDecimal amount, Map<String, Object> fields) { Object area = fields.get("total_area_m2"); return area instanceof BigDecimal value && value.signum() > 0 ? amount.divide(value, 2, RoundingMode.HALF_UP) : null; }
    private RentalPeriodType rentalPeriod(OfferType type) { return switch (type) { case RENT_DAILY -> RentalPeriodType.PER_DAY; case RENT_WEEKLY -> RentalPeriodType.PER_WEEK; case RENT_MONTHLY -> RentalPeriodType.PER_MONTH; case RENT_LONG_TERM -> RentalPeriodType.LONG_TERM; case RENT_OTHER -> RentalPeriodType.OTHER; default -> RentalPeriodType.UNKNOWN; }; }
    private PriceBasis priceBasis(RentalPeriodType type) { return switch (type) { case PER_DAY -> PriceBasis.RENT_PER_DAY; case PER_WEEK -> PriceBasis.RENT_PER_WEEK; case PER_MONTH -> PriceBasis.RENT_PER_MONTH; case LONG_TERM -> PriceBasis.RENT_LONG_TERM; case OTHER -> PriceBasis.OTHER; default -> PriceBasis.UNKNOWN; }; }
    private String amenityCode(String label) {
        String code = code(label);
        return switch (code) { case "автономное_отопление" -> "autonomous_heating"; case "кондиционер" -> "air_conditioning"; case "меблированная", "меблирован" -> "furnished"; case "с_бытовой_техникой" -> "has_appliances"; case "лифт" -> "elevator"; case "гараж" -> "garage"; case "погреб_подвал" -> "basement"; default -> code; };
    }
    private String code(String value) { return value == null ? "unknown" : value.toLowerCase(Locale.ROOT).replace('ё', 'е').replaceAll("[^\\p{L}\\p{N}]+", "_").replaceAll("^_+|_+$", ""); }
}
