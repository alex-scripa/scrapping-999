package com.project.scrapping999.data;

import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Instant;
import java.time.LocalDate;
import java.util.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.ObjectMapper;

/** Versioned deterministic encoding and technical admission, never a production ML quality gate. */
public final class ExperimentalDatasetCodec {
    public static final String VERSION = "experimental-observations-v1";
    private ExperimentalDatasetCodec() { }

    public static String canonical(JsonNode node, ObjectMapper json) {
        if (node.isObject()) {
            var keys = new TreeSet<String>();
            node.properties().forEach(entry -> keys.add(entry.getKey()));
            var parts = new ArrayList<String>();
            for (var key : keys) parts.add(json.writeValueAsString(key) + ":" + canonical(node.get(key), json));
            return "{" + String.join(",", parts) + "}";
        }
        if (node.isArray()) {
            var parts = new ArrayList<String>();
            for (var value : node) parts.add(canonical(value, json));
            return "[" + String.join(",", parts) + "]";
        }
        if (node.isNumber()) return node.decimalValue().stripTrailingZeros().toPlainString();
        return json.writeValueAsString(node);
    }

    public static String hash(String text) {
        try { return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(text.getBytes(StandardCharsets.UTF_8))); }
        catch (java.security.NoSuchAlgorithmException impossible) { throw new IllegalStateException(impossible); }
    }

    public static boolean resolved(String status, Long baseline, String decision, Instant decisionAt, Instant asOf) {
        // CLEAR was never pending. A mutable resolved status alone must never admit a manual version.
        if ("CLEAR".equals(status)) return baseline == null && decision == null;
        return Set.of("SAME", "DIFFERENT").contains(status) && status.equals(decision)
                && decisionAt != null && !decisionAt.isAfter(asOf);
    }

    public static boolean technicalAdmission(JsonNode p, Instant observedAt) {
        try {
            String offer = p.path("offer_type").asText();
            if (!Set.of("APARTMENT", "HOUSE").contains(p.path("property_type").asText())
                    || !Set.of("SALE", "RENT_MONTHLY", "RENT_DAILY").contains(offer)
                    || p.path("source").asText().isBlank() || p.path("source_listing_id").asText().isBlank()
                    || !p.path("source_currency").asText().matches("[A-Z]{3}")
                    || !positive(p.get("source_price_amount")) || !positive(p.get("current_price_mdl"))
                    || !positive(p.get("total_area_m2"))) return false;
            var c = p.path("conversion");
            if (!positive(c.get("sourceRate")) || !positive(c.get("eurRate"))) return false;
            var date = observedAt.atZone(java.time.ZoneId.of("Europe/Chisinau")).toLocalDate();
            if (LocalDate.parse(c.path("sourceRateDate").asText()).isAfter(date)
                    || LocalDate.parse(c.path("eurRateDate").asText()).isAfter(date)) return false;
            BigDecimal mdl = p.get("source_price_amount").decimalValue().multiply(c.get("sourceRate").decimalValue())
                    .setScale(2, java.math.RoundingMode.HALF_UP);
            if (mdl.compareTo(p.get("current_price_mdl").decimalValue()) != 0) return false;
            var subtype = p.path("SALE".equals(offer) ? "sale" : "rental");
            String amount = "SALE".equals(offer) ? "sale_price" : "rent_amount";
            if (!positive(subtype.get(amount)) || !subtype.path("currency").asText().equals(p.path("source_currency").asText())
                    || subtype.get(amount).decimalValue().compareTo(p.get("source_price_amount").decimalValue()) != 0) return false;
            String mdlField="SALE".equals(offer)?"price_mdl":"rent_amount_mdl";
            String eurField="SALE".equals(offer)?"price_eur":"rent_amount_eur";
            BigDecimal eur="EUR".equals(p.path("source_currency").asText()) ? p.get("source_price_amount").decimalValue()
                    : mdl.divide(c.get("eurRate").decimalValue(),2,java.math.RoundingMode.HALF_UP);
            if (!positive(subtype.get(mdlField)) || !positive(subtype.get(eurField))
                    || subtype.get(mdlField).decimalValue().compareTo(mdl)!=0
                    || subtype.get(eurField).decimalValue().compareTo(eur)!=0) return false;
            if (!"SALE".equals(offer) && !subtype.path("rental_period_type").asText()
                    .equals("RENT_MONTHLY".equals(offer) ? "PER_MONTH" : "PER_DAY")) return false;
            return true;
        } catch (RuntimeException malformed) { return false; }
    }
    private static boolean positive(JsonNode value) { return value != null && value.isNumber() && value.decimalValue().signum() > 0; }
}
