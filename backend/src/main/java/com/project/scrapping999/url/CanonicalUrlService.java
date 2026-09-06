package com.project.scrapping999.url;

import java.net.IDN;
import java.net.URI;
import java.net.URISyntaxException;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import org.springframework.stereotype.Service;

@Service
public class CanonicalUrlService {

    private static final Set<String> LANGUAGE_PATH_SEGMENTS = Set.of("ru", "ro", "en");
    private static final Set<String> REMOVED_QUERY_PARAMETERS = Set.of(
            "gclid", "fbclid", "dclid", "msclkid", "lang", "locale", "language");

    public String canonicalize(String rawUrl) {
        if (rawUrl == null || rawUrl.isBlank()) {
            throw new IllegalArgumentException("URL is required");
        }

        try {
            URI input = new URI(rawUrl.trim());
            String scheme = requireHttpScheme(input.getScheme());
            if (input.getUserInfo() != null) {
                throw new IllegalArgumentException("URL must not contain user info");
            }
            String host = input.getHost();
            if (host == null || host.isBlank()) {
                throw new IllegalArgumentException("URL host is required");
            }
            host = IDN.toASCII(host.toLowerCase(Locale.ROOT));

            int port = input.getPort();
            if (("http".equals(scheme) && port == 80) || ("https".equals(scheme) && port == 443)) {
                port = -1;
            }

            URI result = new URI(scheme, null, host, port, normalizePath(input.getRawPath()),
                    normalizeQuery(input.getRawQuery()), null).normalize();
            return result.toASCIIString();
        } catch (URISyntaxException exception) {
            throw new IllegalArgumentException("Invalid URL", exception);
        }
    }

    private String requireHttpScheme(String scheme) {
        if (scheme == null) {
            throw new IllegalArgumentException("URL scheme is required");
        }
        String normalized = scheme.toLowerCase(Locale.ROOT);
        if (!normalized.equals("http") && !normalized.equals("https")) {
            throw new IllegalArgumentException("Only HTTP(S) URLs are supported");
        }
        return normalized;
    }

    private String normalizePath(String rawPath) {
        String path = rawPath == null || rawPath.isEmpty() ? "/" : rawPath;
        String[] segments = path.split("/", 3);
        if (segments.length > 1 && LANGUAGE_PATH_SEGMENTS.contains(segments[1].toLowerCase(Locale.ROOT))) {
            path = segments.length == 3 ? "/" + segments[2] : "/";
        }
        return path;
    }

    private String normalizeQuery(String rawQuery) {
        if (rawQuery == null || rawQuery.isBlank()) {
            return null;
        }

        List<String> retained = new ArrayList<>();
        for (String item : rawQuery.split("&")) {
            String rawKey = item.split("=", 2)[0];
            String key = URLDecoder.decode(rawKey, StandardCharsets.UTF_8).toLowerCase(Locale.ROOT);
            if (!key.startsWith("utm_") && !REMOVED_QUERY_PARAMETERS.contains(key)) {
                retained.add(item);
            }
        }
        retained.sort(Comparator.naturalOrder());
        return retained.isEmpty() ? null : String.join("&", retained);
    }
}
