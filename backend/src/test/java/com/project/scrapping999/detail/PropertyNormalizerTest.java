package com.project.scrapping999.detail;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import org.junit.jupiter.api.Test;

class PropertyNormalizerTest {
    private final PropertyNormalizer normalizer = new PropertyNormalizer(new DescriptionSanitizer());

    @Test
    void redactsContactsBeforePreparingTypedAndRawProjections() {
        String email = "fixture-contact@example.invalid";
        var raw = new RawPropertyListing("Home " + email,
                "Property https://example.invalid/contact/" + email,
                null, null, null, null, null,
                List.of(new RawPropertyAttribute("Ремонт", "Good " + email),
                        new RawPropertyAttribute("Количество комнат", "2")),
                List.of(new RawPropertyAmenity("Garage", "Ask " + email)));

        var result = normalizer.normalize(raw, null);

        assertThat(DescriptionSanitizer.removeContacts(raw.title())).isEqualTo("Home [removed-contact]");
        assertThat(result.descriptionSanitized()).isEqualTo("Property [removed-contact-url]");
        assertThat(result.fields()).containsEntry("rooms", 2)
                .containsEntry("renovation_level", "Good [removed-contact]");
        assertThat(result.rawAttributes()).contains(new RawPropertyAttribute("Ремонт", "Good [removed-contact]"));
        assertThat(result.amenities()).containsExactly(new RawPropertyAmenity("Garage", "Ask [removed-contact]"));
    }

    @Test
    void mapsRawRepairAndConstructionFieldsToTypedColumns() {
        var fields = normalizer.mapFields(List.of(
                new RawPropertyAttribute("\u0420\u0435\u043c\u043e\u043d\u0442", "\u0415\u0432\u0440\u043e\u0440\u0435\u043c\u043e\u043d\u0442"),
                new RawPropertyAttribute("\u0421\u0442\u0430\u0434\u0438\u044f \u0441\u0442\u0440\u043e\u0438\u0442\u0435\u043b\u044c\u0441\u0442\u0432\u0430", "\u0417\u0430\u043a\u0430\u043d\u0447\u0438\u0432\u0430\u0435\u0442\u0441\u044f"),
                new RawPropertyAttribute("\u041f\u043b\u043e\u0449\u0430\u0434\u044c \u043c\u0430\u043d\u0441\u0430\u0440\u0434\u044b", "24 \u043c\u00b2"),
                new RawPropertyAttribute("\u041e\u043f\u0443\u0431\u043b\u0438\u043a\u043e\u0432\u0430\u043d\u043e", "9 \u0438\u044e\u043b. 2026, 12:19")));

        assertThat(fields).containsEntry("renovation_level", "\u0415\u0432\u0440\u043e\u0440\u0435\u043c\u043e\u043d\u0442")
                .containsEntry("construction_stage", "\u0417\u0430\u043a\u0430\u043d\u0447\u0438\u0432\u0430\u0435\u0442\u0441\u044f")
                .containsEntry("attic_area_m2", new java.math.BigDecimal("24"))
                .containsKey("published_at");
        assertThat(fields.get("published_at"))
                .isEqualTo(java.time.Instant.parse("2026-07-09T09:19:00Z"));
    }

    @Test
    void latinLookalikesInCategoriesAreRepairedDuringCollection() {
        var fields = normalizer.mapFields(List.of(
                new RawPropertyAttribute("Ремонт", "Eвроремонт"),
                new RawPropertyAttribute("Тип здания", "Kирпичный"),
                new RawPropertyAttribute("Состояние квартиры", "Косметический pемонт")));
        assertThat(fields).containsEntry("renovation_level", "Косметический ремонт")
                .containsEntry("building_type", "Кирпичный")
                .containsEntry("condition_raw", "Косметический ремонт")
                .containsEntry("condition_normalized", "косметический_ремонт");
    }
}
