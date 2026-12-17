package com.project.scrapping999.api;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

/** Provisional local admin capability; disabled and fail closed by default. Never logs credentials. */
@Component
public class ListingReviewAuthorization {
    private final boolean enabled;
    private final String token;
    public ListingReviewAuthorization(@Value("${listing-review.enabled:false}") boolean enabled,
                                     @Value("${listing-review.bearer-token:}") String token) {
        this.enabled=enabled; this.token=token;
    }
    public void require(String header) {
        // Configuration requires at least 256 bits encoded as 64 hexadecimal characters.
        if (!enabled || !token.matches("[a-fA-F0-9]{64,128}"))
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Review unavailable");
        String supplied=header != null && header.startsWith("Bearer ") ? header.substring(7) : "";
        if(!MessageDigest.isEqual(token.getBytes(StandardCharsets.UTF_8), supplied.getBytes(StandardCharsets.UTF_8)))
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Administrative credential required");
    }
}
