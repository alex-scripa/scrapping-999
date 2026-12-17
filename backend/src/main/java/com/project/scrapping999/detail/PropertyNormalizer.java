package com.project.scrapping999.detail;

import com.project.scrapping999.domain.PropertyCategory;
import com.project.scrapping999.domain.PropertySubtype;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.springframework.stereotype.Component;

/** Maps stable public labels to ML columns and preserves every other non-personal label/value. */
@Component
public class PropertyNormalizer {
    private static final Pattern NUMBER = Pattern.compile("[-+]?\\d+(?:[.,]\\d+)?");
    // These sets contain normalized attribute codes, not display labels.
    private static final Set<String> EXCLUDED = Set.of("тип_предложения", "тип", "адрес", "местоположение", "автор_объявления", "обновлено", "дата_публикации");
    private final DescriptionSanitizer descriptionSanitizer;

    public PropertyNormalizer(DescriptionSanitizer descriptionSanitizer) {
        this.descriptionSanitizer = descriptionSanitizer;
    }

    /** Maps persisted raw attributes to the same typed fields used by normal detail processing. */
    public Map<String, Object> mapFields(List<RawPropertyAttribute> attributes) {
        Map<String, Object> fields = new HashMap<>();
        for (RawPropertyAttribute attribute : attributes) putKnown(fields, code(attribute.label()), attribute.value());
        return fields;
    }

    public NormalizedProperty normalize(RawPropertyListing raw, PropertyCategory queuedType) {
        Map<String, Object> fields = new HashMap<>();
        List<RawPropertyAttribute> rawAttributes = new ArrayList<>();
        List<RawPropertyAttribute> dynamic = new ArrayList<>();
        for (RawPropertyAttribute source : raw.attributes()) {
            var attribute = new RawPropertyAttribute(descriptionSanitizer.sanitize(source.label()),
                    descriptionSanitizer.sanitize(source.value()));
            String code = code(attribute.label());
            rawAttributes.add(attribute);
            if (!putKnown(fields, code, attribute.value())) dynamic.add(attribute);
        }
        var amenities = raw.amenities().stream().map(amenity -> new RawPropertyAmenity(
                descriptionSanitizer.sanitize(amenity.label()), descriptionSanitizer.sanitize(amenity.value()))).toList();
        PropertyCategory type = raw.propertyType() == null ? queuedType : raw.propertyType();
        PropertySubtype subtype = raw.propertySubtype() == null ? PropertySubtype.UNKNOWN : raw.propertySubtype();
        return new NormalizedProperty(type, subtype, descriptionSanitizer.sanitize(raw.description()), language(raw.description()), fields,
                rawAttributes,
                dynamic.stream().filter(attribute -> !EXCLUDED.contains(code(attribute.label()))).toList(), amenities, raw.location());
    }

    private boolean putKnown(Map<String, Object> fields, String code, String raw) {
        return switch (code) {
            case "количество_комнат", "комнаты" -> put(fields, "rooms", integer(raw));
            case "спальни" -> put(fields, "bedrooms", integer(raw));
            case "санузел", "санузлы", "санузлов" -> put(fields, "bathrooms", integer(raw));
            case "общая_площадь" -> put(fields, "total_area_m2", decimal(raw));
            case "жилая_площадь" -> put(fields, "living_area_m2", decimal(raw));
            case "площадь_кухни" -> put(fields, "kitchen_area_m2", decimal(raw));
            case "площадь_участка", "площадь_земельного_участка" -> putLand(fields, raw);
            case "этаж" -> put(fields, "floor", integer(raw));
            case "количество_этажей", "кол_этажей", "этажность" -> put(fields, "floors_total", integer(raw));
            case "год_постройки" -> put(fields, "construction_year", integer(raw));
            case "высота_потолков" -> putCeiling(fields, raw);
            case "площадь_мансарды" -> put(fields, "attic_area_m2", decimal(raw));
            case "жилой_фонд" -> put(fields, "housing_stock", ScriptLookalikes.fix(raw));
            case "тип_здания" -> put(fields, "building_type", ScriptLookalikes.fix(raw));
            case "застройщик" -> put(fields, "developer", raw);
            case "ливинг", "планировка" -> put(fields, "layout_type", ScriptLookalikes.fix(raw));
            case "состояние_квартиры", "состояние_дома" -> putCondition(fields, raw);
            case "уровень_ремонта", "ремонт" -> put(fields, "renovation_level", ScriptLookalikes.fix(raw));
            case "стадия_строительства", "этап_строительства", "готовность_дома" -> put(fields, "construction_stage", ScriptLookalikes.fix(raw));
            case "опубликовано", "дата_публикации" -> put(fields, "published_at", SourceDateParser.parse(raw));
            case "обновлено" -> put(fields, "source_updated_at", SourceDateParser.parse(raw));
            case "готова_к_въезду", "готов_к_въезду" -> put(fields, "move_in_ready", booleanValue(raw, true));
            case "балкон", "балкон_лоджия" -> put(fields, "balcony_count", integer(raw));
            case "лоджия" -> put(fields, "loggia_count", integer(raw));
            case "водопровод" -> put(fields, "water_supply_type", ScriptLookalikes.fix(raw));
            case "канализация" -> put(fields, "sewerage_type", ScriptLookalikes.fix(raw));
            case "газификация" -> put(fields, "gas_supply", ScriptLookalikes.fix(raw));
            case "отопление" -> put(fields, "heating_type", ScriptLookalikes.fix(raw));
            case "автор_объявления" -> put(fields, "seller_category", raw);
            default -> false;
        };
    }

    private boolean putLand(Map<String, Object> fields, String raw) {
        BigDecimal value = decimal(raw);
        if (value == null) return false;
        if (raw.toLowerCase(Locale.ROOT).contains("сот")) {
            fields.put("land_area_are", value);
            fields.put("land_area_m2", value.multiply(BigDecimal.valueOf(100)));
        } else fields.put("land_area_m2", value);
        return true;
    }

    private boolean putCeiling(Map<String, Object> fields, String raw) {
        BigDecimal value = decimal(raw);
        if (value == null) return false;
        if (raw.toLowerCase(Locale.ROOT).contains("см") || value.compareTo(BigDecimal.TEN) > 0) value = value.divide(BigDecimal.valueOf(100), 2, RoundingMode.HALF_UP);
        fields.put("ceiling_height_m", value);
        return true;
    }

    private boolean putCondition(Map<String, Object> fields, String raw) {
        raw = ScriptLookalikes.fix(raw);
        fields.put("condition_raw", raw);
        fields.put("condition_normalized", code(raw));
        if (raw != null && raw.toLowerCase(Locale.ROOT).contains("ремонт")) fields.put("renovation_level", raw);
        return true;
    }

    private boolean put(Map<String, Object> fields, String key, Object value) {
        if (value == null) return false;
        fields.put(key, value);
        return true;
    }

    private BigDecimal decimal(String value) {
        Matcher matcher = NUMBER.matcher(value == null ? "" : value);
        if (!matcher.find()) return null;
        try { return new BigDecimal(matcher.group().replace(',', '.')); } catch (NumberFormatException ignored) { return null; }
    }
    private Integer integer(String value) { BigDecimal decimal = decimal(value); return decimal == null ? null : decimal.intValue(); }
    private Boolean booleanValue(String raw, boolean defaultValue) {
        String normalized = raw == null ? "" : raw.toLowerCase(Locale.ROOT);
        if (normalized.contains("нет") || normalized.contains("не ")) return false;
        return defaultValue;
    }
    private String language(String value) {
        if (value == null || value.isBlank()) return null;
        return value.codePoints().anyMatch(c -> Character.UnicodeBlock.of(c) == Character.UnicodeBlock.CYRILLIC) ? "ru" : "und";
    }
    private String code(String label) {
        return label == null ? "" : label.toLowerCase(Locale.ROOT).replace('ё', 'е').replaceAll("[^\\p{L}\\p{N}]+", "_").replaceAll("^_+|_+$", "");
    }
}
