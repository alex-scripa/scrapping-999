package com.project.scrapping999.detail;

import com.fasterxml.jackson.core.JsonProcessingException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.Map;
import org.springframework.stereotype.Component;

/** Stable fingerprint of the sanitized property payload. Images and seller-profile data are absent by design. */
@Component
public class ContentFingerprintService {
    /**
     * Detail attributes include parsed publication/update timestamps. Register
     * Jackson's Java Time module so those values can be persisted and hashed
     * instead of turning otherwise valid listings into RETRY records.
     */
    private final com.fasterxml.jackson.databind.ObjectMapper objectMapper =
            new com.fasterxml.jackson.databind.ObjectMapper().findAndRegisterModules();

    public String fingerprint(Map<String, ?> snapshot) {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256").digest(objectMapper.writeValueAsBytes(snapshot));
            return HexFormat.of().formatHex(digest);
        } catch (JsonProcessingException | NoSuchAlgorithmException exception) {
            throw new IllegalStateException("Cannot create sanitized listing fingerprint", exception);
        }
    }

    public String json(Object value) {
        try { return objectMapper.writeValueAsString(value); }
        catch (JsonProcessingException exception) { throw new IllegalStateException("Cannot serialize sanitized listing snapshot", exception); }
    }
}
