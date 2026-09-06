package com.project.scrapping999.url;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;

class CanonicalUrlServiceTest {

    private final CanonicalUrlService service = new CanonicalUrlService();

    @Test
    void removesLanguageAndTrackingInformationWhileKeepingMeaningfulParameters() {
        String result = service.canonicalize(
                "HTTPS://999.md/ru/listing/42/?z=2&utm_source=newsletter&lang=ru&a=1#photos");

        assertThat(result).isEqualTo("https://999.md/listing/42/?a=1&z=2");
    }

    @Test
    void normalizesHostAndDefaultPort() {
        String result = service.canonicalize("http://999.MD:80/ro/listing/42?fbclid=ignored");

        assertThat(result).isEqualTo("http://999.md/listing/42");
    }

    @Test
    void rejectsNonHttpAndRelativeUrls() {
        assertThatThrownBy(() -> service.canonicalize("ftp://999.md/listing/42"))
                .isInstanceOf(IllegalArgumentException.class);
        assertThatThrownBy(() -> service.canonicalize("/listing/42"))
                .isInstanceOf(IllegalArgumentException.class);
    }
}
