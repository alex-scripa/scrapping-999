package com.project.scrapping999.detail;

import com.project.scrapping999.catalog.CatalogContractException;
import com.project.scrapping999.domain.OfferType;
import com.project.scrapping999.domain.PropertyCategory;
import com.project.scrapping999.domain.PropertySubtype;
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.jsoup.Jsoup;
import org.jsoup.nodes.Document;
import org.jsoup.nodes.Element;
import org.jsoup.nodes.TextNode;
import org.springframework.stereotype.Component;

/**
 * Parses public property content into a raw DTO. It neither follows links nor writes to a database.
 * Photo and seller/profile nodes are intentionally never selected.
 */
@Component
public class DetailPageParser {
    private static final Set<String> EXPLICIT_LABELS = Set.of("тип предложения", "тип", "адрес", "местоположение", "обновлено", "дата публикации");
    private static final Set<String> KNOWN_FEATURE_LABELS = Set.of(
            "количество комнат", "комнаты", "спальни", "санузел", "санузлы", "общая площадь", "жилая площадь",
            "площадь кухни", "площадь участка", "этаж", "количество этажей", "этажность", "год постройки",
            "высота потолков", "жилой фонд", "тип здания", "застройщик", "ливинг", "планировка",
            "состояние квартиры", "состояние дома", "готова к въезду", "балкон", "балкон/лоджия", "балкон лоджия",
            "лоджия", "водопровод", "канализация", "газификация", "отопление", "автор объявления");
    /**
     * Labels which 999.md renders as amenities or selectable policy/features.
     * This is deliberately an allow-list: numeric characteristics such as
     * "Площадь мансарды" must remain property fields, not amenities.
     */
    private static final Set<String> MAP_HEADINGS = Set.of("расположение", "местоположение", "адрес", "карта",
            "locație", "locatie", "amplasare", "adresa", "hartă", "harta", "location", "address", "map");
    private static final Set<String> AMENITY_LABELS = Set.of(
            "меблированная", "меблирован", "с бытовой техникой", "парковочное место",
            "стеклопакет", "бронированная дверь", "домофон", "детская площадка", "дети", "животные",
            "можно с детьми", "можно с животными", "гараж", "ворота с д/у", "погреб / подвал",
            "лифт", "сауна", "бассейн", "терраса", "сад / оранжерея", "помещение для прислуги / охраны",
            "электрогенератор", "система очистки воды", "автономное отопление", "кондиционеры", "кондиционер",
            "камин", "теплые полы", "паркет", "система \"умный дом\"", "часть дома", "по договоренности");
    private static final Pattern UPDATED_DATE = Pattern.compile("(\\d{1,2})\\s+([\\p{L}.]+)\\s+(\\d{4}),\\s*(\\d{1,2}):(\\d{2})", Pattern.CASE_INSENSITIVE | Pattern.UNICODE_CASE);
    private static final Pattern NUMERIC_DATE = Pattern.compile("(\\d{1,2})[./-](\\d{1,2})[./-](\\d{4})(?:,?\\s+(\\d{1,2}):(\\d{2}))?");
    private final OfferTypeClassifier offerTypeClassifier;

    public DetailPageParser(OfferTypeClassifier offerTypeClassifier) {
        this.offerTypeClassifier = offerTypeClassifier;
    }

    public RawPropertyListing parse(String html) {
        Document document = Jsoup.parse(html);
        Map<String, String> fields = extractPropertyFields(document);
        RawPropertyPrice price = null;
        String offer = value(fields, "тип предложения");
        if (offer == null) throw new CatalogContractException("Detail page is missing explicit offer type");
        OfferType offerType = offerTypeClassifier.classify(offer);
        // A price is required for supported supply offers.  Unsupported and
        // unknown types may not expose product price metadata; they are
        // classified by DetailProcessingService before persistence.
        price = parsePrice(document, isSupportedSupplyOffer(offerType));
        String title = meta(document, "og:title");
        String description = metaByName(document, "description");
        RawPropertyLocation location = parseLocation(document, fields);
        Instant sourceUpdatedAt = SourceDateParser.parse(value(fields, "обновлено"));
        // Current pages use "Опубликовано" while older pages used
        // "Дата публикации". Both are source publication metadata.
        Instant publishedAt = SourceDateParser.parse(firstNonBlank(
                value(fields, "дата публикации"), value(fields, "опубликовано")));
        String typeHint = firstNonBlank(value(fields, "тип"), title, value(fields, "количество комнат"));
        return new RawPropertyListing(
                title,
                description,
                price,
                offerType,
                inferPropertyType(typeHint),
                inferSubtype(typeHint),
                location,
                fields.entrySet().stream().map(entry -> new RawPropertyAttribute(entry.getKey(), entry.getValue())).toList(),
                extractAmenities(document),
                sourceUpdatedAt,
                publishedAt);
    }

    private RawPropertyPrice parsePrice(Document document, boolean required) {
        String amount = meta(document, "product:price:amount");
        String currency = meta(document, "product:price:currency");
        if (amount == null || currency == null) {
            if (!required) return null;
            throw new CatalogContractException("Detail page is missing structured product price metadata");
        }
        try {
            return new RawPropertyPrice(new BigDecimal(amount), currency.toUpperCase(Locale.ROOT), null);
        } catch (NumberFormatException exception) {
            throw new CatalogContractException("Detail page contains an invalid structured price", exception);
        }
    }

    private boolean isSupportedSupplyOffer(OfferType offerType) {
        return offerType == OfferType.SALE
                || offerType == OfferType.RENT_DAILY
                || offerType == OfferType.RENT_MONTHLY;
    }

    private Map<String, String> extractPropertyFields(Document document) {
        Map<String, String> fields = new LinkedHashMap<>();

        // The current 999.md layout stores real estate characteristics as
        // key/value rows without a colon (for example, "Общая площадь" and
        // "72 м²").  Restrict this selector to the dedicated feature block so
        // navigation, analytics and footer text cannot become attributes.
        for (FeatureRow feature : extractFeatureRows(document)) {
            if (!feature.label().isBlank()) fields.putIfAbsent(feature.label(), feature.value());
        }

        // A small allow-list is used for labelled blocks.  Older pages and the
        // Next.js markup use a visible colon (sometimes separated by a
        // comment), while the previous generic scan also captured footer text.
        for (Element element : document.getAllElements()) {
            // Next.js may split a visible label and its colon with an HTML
            // comment ("Тип предложения<!-- -->:").  ownText() drops that
            // text node, so collect all direct text nodes explicitly.
            String rawLabel = directText(element);
            if (!rawLabel.endsWith(":")) {
                // In the same markup variant Jsoup can keep the colon in the
                // element HTML but omit it from the direct text-node view.
                if (element.html().contains(":")) rawLabel = rawLabel + ":";
                else continue;
            }
            if (!rawLabel.endsWith(":")) continue;
            String label = cleanup(rawLabel.substring(0, rawLabel.length() - 1));
            String normalized = normalizeLabel(label);
            if (!EXPLICIT_LABELS.contains(normalized) && !KNOWN_FEATURE_LABELS.contains(normalized)) continue;
            String value = valueBesideLabel(element);
            if (value != null && !value.isBlank()) fields.putIfAbsent(label, value);
        }
        return fields;
    }

    private String valueBesideLabel(Element labelElement) {
        Element childValue = labelElement.selectFirst("span, a");
        if (childValue != null && !childValue.text().isBlank()) return cleanup(childValue.text());
        Element sibling = labelElement.nextElementSibling();
        if (sibling != null && !sibling.text().isBlank()) return cleanup(sibling.text());
        Element parent = labelElement.parent();
        if (parent != null) {
            List<Element> children = parent.children();
            int index = children.indexOf(labelElement);
            if (index >= 0 && index + 1 < children.size()) return cleanup(children.get(index + 1).text());
        }
        return null;
    }

    private String directText(Element element) {
        StringBuilder value = new StringBuilder();
        for (TextNode textNode : element.textNodes()) {
            value.append(textNode.getWholeText());
        }
        return cleanup(value.toString());
    }

    private List<FeatureRow> extractFeatureRows(Document document) {
        List<FeatureRow> features = new ArrayList<>();
        for (Element row : document.select("[data-block='features'] li")) {
            Element key = row.selectFirst("[class*=key], [class*=label]");
            Element value = row.selectFirst("[class*=value]");
            if (key == null || value == null) {
                List<Element> children = row.children();
                if (children.size() >= 2) {
                    key = children.get(0);
                    value = children.get(children.size() - 1);
                } else {
                    List<Element> valueNodes = row.select("span, a");
                    if (valueNodes.size() >= 2) {
                        key = valueNodes.get(0);
                        value = valueNodes.get(valueNodes.size() - 1);
                    }
                }
            }
            if (key == null || value == null) continue;
            String label = cleanup(key.text());
            if (label.isBlank()) continue;
            // A present but empty value span is the current site's boolean
            // marker (e.g. "Меблированная", "Стеклопакет").
            String fieldValue = cleanup(value.text());
            if (fieldValue.isBlank()) fieldValue = "true";
            features.add(new FeatureRow(label, fieldValue, featureGroup(row)));
        }
        return features;
    }

    private String featureGroup(Element row) {
        Element current = row;
        for (int depth = 0; current != null && depth < 6; depth++, current = current.parent()) {
            String group = cleanup(current.attr("data-testid"));
            if (!group.isBlank()) return group;
        }
        return null;
    }

    private List<RawPropertyAmenity> extractAmenities(Document document) {
        Map<String, RawPropertyAmenity> byLabel = new LinkedHashMap<>();
        for (FeatureRow feature : extractFeatureRows(document)) {
            if (isAmenityLabel(feature.label())) {
                byLabel.putIfAbsent(normalizeLabel(feature.label()), new RawPropertyAmenity(feature.label(), feature.value()));
            }
        }
        for (Element node : document.select("[data-property-amenity]")) {
            String label = cleanup(node.attr("data-property-amenity"));
            if (!label.isBlank()) byLabel.putIfAbsent(normalizeLabel(label), new RawPropertyAmenity(label, cleanup(node.text())));
        }
        return new ArrayList<>(byLabel.values());
    }

    private boolean isAmenityLabel(String label) {
        return AMENITY_LABELS.contains(normalizeLabel(label));
    }

    private RawPropertyLocation parseLocation(Document document, Map<String, String> fields) {
        MapLocation mapLocation = parseMapLocation(document);
        String address = firstNonBlank(value(fields, "адрес"), value(fields, "местоположение"), metaByName(document, "address"), mapLocation.address());
        BigDecimal latitude = firstNonNull(number(metaByName(document, "geo.position"), 0), mapLocation.latitude());
        BigDecimal longitude = firstNonNull(number(metaByName(document, "geo.position"), 1), mapLocation.longitude());
        String city = firstNonBlank(value(fields, "город"), mapLocation.city());
        String region = firstNonBlank(value(fields, "регион"), mapLocation.region());
        String district = firstNonBlank(value(fields, "район"), mapLocation.district());
        String street = firstNonBlank(value(fields, "улица"), mapLocation.street());
        String streetNumber = firstNonBlank(value(fields, "номер дома"), mapLocation.streetNumber());
        return new RawPropertyLocation(
                value(fields, "страна"), region, city, firstNonBlank(value(fields, "населенный пункт"), city),
                district, value(fields, "подрайон"), street, streetNumber,
                address, latitude, longitude);
    }

    private MapLocation parseMapLocation(Document document) {
        Element map = document.selectFirst("[data-block='map']");
        if (map == null) return MapLocation.empty();
        // The current layout renders a static section heading ("Расположение") before
        // the real address element; prefer the address and never treat a heading as one.
        String address = null;
        for (Element candidate : map.select("[class*=address], [class*=title], h1, h2, h3, h4")) {
            String text = cleanup(candidate.text());
            if (!text.isBlank() && !MAP_HEADINGS.contains(normalizeLabel(text))) {
                address = text;
                break;
            }
        }
        Element coordinates = map.selectFirst("a[href*='map_lat'][href*='map_lon'], [href*='map_lat'][href*='map_lon']");
        String href = coordinates == null ? map.html() : coordinates.attr("href");
        BigDecimal latitude = number(queryParameter(href, "map_lat"), 0);
        BigDecimal longitude = number(queryParameter(href, "map_lon"), 0);
        if (address == null || address.isBlank()) return new MapLocation(null, null, null, null, null, null, latitude, longitude);

        String[] parts = address.split("\\s*,\\s*");
        for (int i = 0; i < parts.length; i++) {
            // 999.md renders a missing house number as "--".
            if (parts[i].matches("[-–—]+")) parts[i] = null;
        }
        if (parts.length >= 5) {
            return new MapLocation(address, parts[0], parts[1], parts[2], parts[3], parts[4], latitude, longitude);
        }
        if (parts.length == 4) {
            return new MapLocation(address, null, parts[0], parts[1], parts[2], parts[3], latitude, longitude);
        }
        return new MapLocation(address, null, parts.length > 0 ? parts[0] : null, null, null, null, latitude, longitude);
    }

    private String queryParameter(String value, String name) {
        if (value == null) return null;
        Matcher matcher = Pattern.compile("(?:[?&]|^)" + Pattern.quote(name) + "=([-+]?\\d+(?:[.,]\\d+)?)").matcher(value);
        return matcher.find() ? matcher.group(1) : null;
    }

    private BigDecimal number(String pair, int position) {
        if (pair == null) return null;
        String[] parts = pair.split("[,; ]+");
        if (parts.length <= position) return null;
        try { return new BigDecimal(parts[position]); } catch (NumberFormatException ignored) { return null; }
    }

    private BigDecimal firstNonNull(BigDecimal first, BigDecimal second) { return first != null ? first : second; }

    private PropertyCategory inferPropertyType(String type) {
        if (type == null) return null;
        String normalized = type.toLowerCase(Locale.ROOT);
        if (normalized.contains("дом") || normalized.contains("house") || normalized.contains("townhouse")) return PropertyCategory.HOUSE;
        if (normalized.contains("квартир") || normalized.contains("apartment") || normalized.contains("комнат")) return PropertyCategory.APARTMENT;
        return null;
    }

    private PropertySubtype inferSubtype(String value) {
        if (value == null) return PropertySubtype.UNKNOWN;
        String normalized = value.toLowerCase(Locale.ROOT);
        if (normalized.contains("townhouse") || normalized.contains("таунхаус")) return PropertySubtype.TOWNHOUSE;
        if (normalized.contains("duplex") || normalized.contains("дуплекс")) return PropertySubtype.DUPLEX;
        if (normalized.contains("villa") || normalized.contains("вилл")) return PropertySubtype.VILLA;
        if (normalized.contains("cottage") || normalized.contains("коттедж")) return PropertySubtype.COTTAGE;
        if (normalized.contains("penthouse") || normalized.contains("пентхаус")) return PropertySubtype.PENTHOUSE;
        if (normalized.contains("studio") || normalized.contains("студи")) return PropertySubtype.STUDIO;
        // "3-х комнатная квартира" is an apartment with a room count, not a
        // standalone room.  Check the explicit apartment word first.
        if (normalized.contains("квартир") || normalized.contains("apartment")) return PropertySubtype.APARTMENT;
        if (normalized.contains("комнат")) return PropertySubtype.ROOM;
        if (normalized.contains("дом") || normalized.contains("house")) return PropertySubtype.HOUSE;
        return PropertySubtype.UNKNOWN;
    }

    private Instant parseSourceUpdatedAt(String raw) {
        return parseDateTime(raw);
    }

    private Instant parseDateTime(String raw) {
        if (raw == null || raw.isBlank()) return null;
        try {
            if (raw.matches("\\d{4}-\\d{2}-\\d{2}T.*")) return Instant.parse(raw);
        } catch (RuntimeException ignored) {
            // Fall through to the public Russian/numeric date formats.
        }
        Matcher matcher = UPDATED_DATE.matcher(raw.toLowerCase(Locale.ROOT));
        if (matcher.find()) {
            int month = russianMonth(matcher.group(2));
            if (month == 0) return null;
            try {
                LocalDateTime local = LocalDateTime.of(Integer.parseInt(matcher.group(3)), month,
                        Integer.parseInt(matcher.group(1)), Integer.parseInt(matcher.group(4)), Integer.parseInt(matcher.group(5)));
                return local.atZone(ZoneId.of("Europe/Chisinau")).toInstant();
            } catch (RuntimeException ignored) {
                return null;
            }
        }
        Matcher numeric = NUMERIC_DATE.matcher(raw);
        if (!numeric.find()) return null;
        try {
            int hour = numeric.group(4) == null ? 0 : Integer.parseInt(numeric.group(4));
            int minute = numeric.group(5) == null ? 0 : Integer.parseInt(numeric.group(5));
            LocalDateTime local = LocalDateTime.of(Integer.parseInt(numeric.group(3)), Integer.parseInt(numeric.group(2)),
                    Integer.parseInt(numeric.group(1)), hour, minute);
            return local.atZone(ZoneId.of("Europe/Chisinau")).toInstant();
        } catch (RuntimeException ignored) {
            return null;
        }
    }

    private int russianMonth(String value) {
        String month = value.replace(".", "");
        if (month.startsWith("янв")) return 1;
        if (month.startsWith("февр")) return 2;
        if (month.startsWith("мар")) return 3;
        if (month.startsWith("апр")) return 4;
        if (month.startsWith("май") || month.startsWith("мая")) return 5;
        if (month.startsWith("июн")) return 6;
        if (month.startsWith("июл")) return 7;
        if (month.startsWith("авг")) return 8;
        if (month.startsWith("сент")) return 9;
        if (month.startsWith("окт")) return 10;
        if (month.startsWith("нояб")) return 11;
        if (month.startsWith("дек")) return 12;
        return 0;
    }

    private String value(Map<String, String> fields, String expectedLabel) {
        String expected = normalizeLabel(expectedLabel);
        return fields.entrySet().stream()
                .filter(entry -> normalizeLabel(entry.getKey()).equals(expected))
                .map(Map.Entry::getValue).findFirst().orElse(null);
    }

    private String meta(Document document, String property) {
        Element element = document.selectFirst("meta[property='" + property + "']");
        return element == null || element.attr("content").isBlank() ? null : cleanup(element.attr("content"));
    }

    private String metaByName(Document document, String name) {
        Element element = document.selectFirst("meta[name='" + name + "']");
        return element == null || element.attr("content").isBlank() ? null : cleanup(element.attr("content"));
    }

    private static String normalizeLabel(String value) {
        return cleanup(value).toLowerCase(Locale.ROOT).replace('ё', 'е');
    }

    private static String cleanup(String value) { return value == null ? "" : value.replaceAll("\\s+", " ").trim(); }
    private static String firstNonBlank(String... values) {
        for (String value : values) if (value != null && !value.isBlank()) return value;
        return null;
    }

    private record MapLocation(String address, String region, String city, String district, String street, String streetNumber,
                               BigDecimal latitude, BigDecimal longitude) {
        private static MapLocation empty() { return new MapLocation(null, null, null, null, null, null, null, null); }
    }

    private record FeatureRow(String label, String value, String group) { }
}
