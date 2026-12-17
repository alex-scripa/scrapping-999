package com.project.scrapping999.detail;

import java.util.regex.Pattern;
import org.springframework.stereotype.Component;

/** Removes contact channels before a description can reach persistence or hashing. */
@Component
public class DescriptionSanitizer {
    private static final Pattern EMAIL = Pattern.compile("(?i)\\b[\\w.+-]+@[\\w.-]+\\.[a-z]{2,}\\b");
    private static final Pattern PHONE = Pattern.compile("(?<!\\w)(?:\\+?373|0)?[\\s().-]*\\d{2}[\\s().-]*\\d{3}[\\s().-]*\\d{3}(?!\\w)");
    private static final Pattern CONTACT_URL = Pattern.compile("(?i)\\b(?:https?://|www\\.)\\S+");
    private static final Pattern HANDLE = Pattern.compile("(?i)(?:telegram|viber|whatsapp|tg)\\s*[:@]\\s*[@\\w.-]+");

    public String sanitize(String description) {
        return removeContacts(description);
    }

    public static String removeContacts(String description) {
        if (description == null) return null;
        String sanitized = CONTACT_URL.matcher(description).replaceAll("[removed-contact-url]");
        sanitized = EMAIL.matcher(sanitized).replaceAll("[removed-contact]");
        sanitized = PHONE.matcher(sanitized).replaceAll("[removed-contact]");
        sanitized = HANDLE.matcher(sanitized).replaceAll("[removed-contact]");
        return sanitized.trim();
    }
}
