package com.project.scrapping999.detail;

import com.project.scrapping999.config.ScrapingProperties;
import com.project.scrapping999.http.CatalogHttpClient;
import java.io.ByteArrayInputStream;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.net.URI;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.time.format.ResolverStyle;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;
import org.springframework.stereotype.Component;
import org.w3c.dom.Element;
import org.w3c.dom.NodeList;

/** Reads the official daily rate published by the National Bank of Moldova. */
@Component
public class BnmExchangeRateClient {
    private final CatalogHttpClient http;
    private final ScrapingProperties.Detail properties;

    public BnmExchangeRateClient(CatalogHttpClient http, ScrapingProperties properties) {
        this.http = http; this.properties = properties.detail();
    }

    public ExchangeRate rateForToday(String currency) {
        LocalDate date = LocalDate.now(ZoneId.of("Europe/Chisinau"));
        if ("MDL".equals(currency)) return new ExchangeRate(BigDecimal.ONE, date);
        try {
            String xml = http.get(URI.create(properties.bnmRatesUrl().formatted(String.format("%02d.%02d.%04d", date.getDayOfMonth(), date.getMonthValue(), date.getYear())))).body();
            var factory = DocumentBuilderFactory.newInstance();
            factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
            factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
            factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
            var document = factory.newDocumentBuilder().parse(new ByteArrayInputStream(xml.getBytes(StandardCharsets.UTF_8)));
            LocalDate effectiveDate = LocalDate.parse(document.getDocumentElement().getAttribute("Date"),
                    DateTimeFormatter.ofPattern("dd.MM.uuuu").withResolverStyle(ResolverStyle.STRICT));
            if (effectiveDate.isAfter(date)) throw new IllegalStateException("BNM rate date is in the future");
            NodeList values = document.getElementsByTagName("Valute");
            for (int i = 0; i < values.getLength(); i++) {
                Element value = (Element) values.item(i);
                if (currency.equals(value.getElementsByTagName("CharCode").item(0).getTextContent())) {
                    BigDecimal nominal = new BigDecimal(value.getElementsByTagName("Nominal").item(0).getTextContent());
                    BigDecimal mdl = new BigDecimal(value.getElementsByTagName("Value").item(0).getTextContent());
                    if (nominal.signum() <= 0 || mdl.signum() <= 0) throw new IllegalStateException("BNM rate must be positive");
                    return new ExchangeRate(mdl.divide(nominal), effectiveDate);
                }
            }
            throw new IllegalStateException("BNM rate is missing for " + currency);
        } catch (Exception exception) { throw new IllegalStateException("Unable to load BNM exchange rate", exception); }
    }
    public record ExchangeRate(BigDecimal value, LocalDate date) { }
}
