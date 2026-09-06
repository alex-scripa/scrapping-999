package com.project.scrapping999.detail;

import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.util.Locale;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Parses the public date formats used in 999.md attributes. */
public final class SourceDateParser {
    private static final ZoneId SOURCE_ZONE = ZoneId.of("Europe/Chisinau");
    private static final Pattern RUSSIAN_DATE = Pattern.compile(
            "(\\d{1,2})\\s+([\\p{L}.]+)\\s+(\\d{4}),\\s*(\\d{1,2}):(\\d{2})",
            Pattern.CASE_INSENSITIVE | Pattern.UNICODE_CASE);
    private static final Pattern NUMERIC_DATE = Pattern.compile(
            "(\\d{1,2})[./-](\\d{1,2})[./-](\\d{4})(?:,?\\s+(\\d{1,2}):(\\d{2}))?");
    private static final Map<String, Integer> MONTHS = Map.ofEntries(
            Map.entry("янв", 1), Map.entry("фев", 2), Map.entry("мар", 3), Map.entry("апр", 4),
            Map.entry("май", 5), Map.entry("мая", 5), Map.entry("июн", 6), Map.entry("июл", 7),
            Map.entry("авг", 8), Map.entry("сен", 9), Map.entry("окт", 10), Map.entry("ноя", 11),
            Map.entry("дек", 12));

    private SourceDateParser() { }

    public static Instant parse(String raw) {
        if (raw == null || raw.isBlank()) return null;
        String value = raw.trim().replace('\u00a0', ' ');
        try {
            if (value.matches("\\d{4}-\\d{2}-\\d{2}T.*")) return Instant.parse(value);
        } catch (RuntimeException ignored) {
            // Fall through to public Russian/numeric formats.
        }
        Matcher russian = RUSSIAN_DATE.matcher(value.toLowerCase(Locale.ROOT));
        if (russian.find()) {
            String monthToken = russian.group(2).replace(".", "");
            Integer month = MONTHS.entrySet().stream()
                    .filter(entry -> monthToken.startsWith(entry.getKey()))
                    .map(Map.Entry::getValue)
                    .findFirst().orElse(null);
            if (month == null) return null;
            try {
                return LocalDateTime.of(Integer.parseInt(russian.group(3)), month,
                        Integer.parseInt(russian.group(1)), Integer.parseInt(russian.group(4)),
                        Integer.parseInt(russian.group(5))).atZone(SOURCE_ZONE).toInstant();
            } catch (RuntimeException ignored) {
                return null;
            }
        }
        Matcher numeric = NUMERIC_DATE.matcher(value);
        if (!numeric.find()) return null;
        try {
            int hour = numeric.group(4) == null ? 0 : Integer.parseInt(numeric.group(4));
            int minute = numeric.group(5) == null ? 0 : Integer.parseInt(numeric.group(5));
            return LocalDateTime.of(Integer.parseInt(numeric.group(3)), Integer.parseInt(numeric.group(2)),
                    Integer.parseInt(numeric.group(1)), hour, minute).atZone(SOURCE_ZONE).toInstant();
        } catch (RuntimeException ignored) {
            return null;
        }
    }
}
