package com.project.scrapping999.detail;

import static org.assertj.core.api.Assertions.assertThat;

import com.project.scrapping999.domain.OfferType;
import com.project.scrapping999.domain.PropertyCategory;
import java.time.Instant;
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;

class DetailPageParserTest {
    private final DetailPageParser parser = new DetailPageParser(new OfferTypeClassifier());

    @Test
    void parsesExplicitSalePrice() throws Exception {
        String html = Files.readString(Path.of("src/test/resources/detail/sale.html"));
        var page = parser.parse(html);
        assertThat(page.price().amount()).isEqualByComparingTo("119000");
        assertThat(page.price().currency()).isEqualTo("EUR");
        assertThat(page.offerType()).isEqualTo(OfferType.SALE);
        assertThat(page.attributes()).anySatisfy(attribute -> assertThat(attribute.label()).isEqualTo("Общая площадь"));
        assertThat(page.location().latitude()).isEqualByComparingTo("47.063244");
        assertThat(page.amenities()).hasSize(1);
    }

    @Test
    void imageNodesDoNotChangeParsedPropertyData() {
        String page = "<meta property='og:title' content='Дом'><meta property='product:price:amount' content='1'><meta property='product:price:currency' content='EUR'>"
                + "<div>Тип предложения:<span>Продам</span></div><div>Тип:<span>Дом</span></div>";
        assertThat(parser.parse("<html><body>" + page + "</body></html>"))
                .isEqualTo(parser.parse("<html><body>" + page + "<img src='https://example.invalid/photo.jpg'></body></html>"));
    }

    @Test
    void parsesMonthlyRentWithRequiredPrice() {
        String html = "<meta property='og:title' content='Квартира'>"
                + "<meta property='product:price:amount' content='750'>"
                + "<meta property='product:price:currency' content='EUR'>"
                + "<div>Тип предложения:<span>Сдам помесячно</span></div>"
                + "<div>Тип:<span>Квартира</span></div>";

        var page = parser.parse("<html><body>" + html + "</body></html>");

        assertThat(page.offerType()).isEqualTo(OfferType.RENT_MONTHLY);
        assertThat(page.price().amount()).isEqualByComparingTo("750");
        assertThat(page.price().currency()).isEqualTo("EUR");
    }

    @Test
    void parsesOfferTypeWhenNextJsAddsCommentBetweenLabelAndColon() {
        String html = "<meta property='product:price:amount' content='35'>"
                + "<meta property='product:price:currency' content='EUR'>"
                + "<div>Тип предложения<!-- -->:<span>Сдаю посуточно</span></div>"
                + "<div>Тип<!-- -->:<span>Квартира</span></div>";

        assertThat(parser.parse("<html><body>" + html + "</body></html>").offerType())
                .isEqualTo(OfferType.RENT_DAILY);
    }

    @Test
    void keepsUnknownOfferTypeExplicitWhenThePageHasNoRecognizedLabel() {
        String html = "<meta property='og:title' content='Квартира'>"
                + "<div>Тип предложения:<span>Новый тип предложения</span></div>"
                + "<div>Тип:<span>Квартира</span></div>";

        var page = parser.parse("<html><body>" + html + "</body></html>");

        assertThat(page.offerType()).isEqualTo(OfferType.UNKNOWN);
        assertThat(page.price()).isNull();
    }

    @Test
    void parsesCurrent999FeatureAndMapBlocks() throws Exception {
        String html = Files.readString(Path.of("src/test/resources/detail/apartment-current-layout.html"));

        var page = parser.parse(html);
        var normalized = new PropertyNormalizer(new DescriptionSanitizer()).normalize(page, PropertyCategory.APARTMENT);

        assertThat(page.offerType()).isEqualTo(OfferType.SALE);
        assertThat(page.propertyType()).isEqualTo(PropertyCategory.APARTMENT);
        assertThat(page.propertySubtype()).isEqualTo(com.project.scrapping999.domain.PropertySubtype.APARTMENT);
        assertThat(page.sourceUpdatedAt()).isEqualTo(Instant.parse("2026-07-10T08:00:00Z"));
        assertThat(page.publishedAt()).isEqualTo(Instant.parse("2026-07-08T06:30:00Z"));
        assertThat(page.location().addressRaw()).isEqualTo("Кишинёв мун., Кишинёв, Ботаника, bd. Traian, 4");
        assertThat(page.location().city()).isEqualTo("Кишинёв");
        assertThat(page.location().district()).isEqualTo("Ботаника");
        assertThat(page.location().street()).isEqualTo("bd. Traian");
        assertThat(page.location().streetNumber()).isEqualTo("4");
        assertThat(page.location().latitude()).isEqualByComparingTo("46.984962");
        assertThat(page.location().longitude()).isEqualByComparingTo("28.85439");
        assertThat(normalized.fields()).containsEntry("rooms", 3)
                .containsEntry("total_area_m2", new java.math.BigDecimal("72"))
                .containsEntry("attic_area_m2", new java.math.BigDecimal("24"))
                .containsEntry("floor", 10)
                .containsEntry("floors_total", 10)
                .containsEntry("housing_stock", "Вторичный")
                .containsEntry("building_type", "Панельный")
                .containsEntry("seller_category", "Частное лицо");
        assertThat(page.attributes()).anySatisfy(attribute -> assertThat(attribute)
                .isEqualTo(new RawPropertyAttribute("Меблированная", "true")));
        assertThat(page.attributes()).anySatisfy(attribute -> assertThat(attribute)
                .isEqualTo(new RawPropertyAttribute("Стеклопакет", "true")));
        assertThat(page.amenities()).extracting(RawPropertyAmenity::label)
                .contains("Парковочное место", "Меблированная", "Стеклопакет", "Дети", "Животные");
        assertThat(page.attributes()).noneMatch(attribute -> attribute.label().contains("Поддержка"));
    }

    @Test
    void mapSectionHeadingIsNotParsedAsAddress() {
        String html = "<meta property='og:title' content='Квартира'>"
                + "<meta property='product:price:amount' content='133000'>"
                + "<meta property='product:price:currency' content='EUR'>"
                + "<div>Тип предложения:<span>Продам</span></div>"
                + "<div data-block='map'><div class='No-yhq_map__container'><div class='No-yhq_map__wrapper'>"
                + "<div class='No-yhq_map__title'>Расположение</div>"
                + "<div class='No-yhq_map__address'>Кишинёв мун., Кишинёв, Ботаника, str. Grădina Botanică, --</div>"
                + "</div><div class='No-yhq_map__map'></div></div></div>";
        var location = parser.parse("<html><body>" + html + "</body></html>").location();
        assertThat(location.addressRaw()).isEqualTo("Кишинёв мун., Кишинёв, Ботаника, str. Grădina Botanică, --");
        assertThat(location.region()).isEqualTo("Кишинёв мун.");
        assertThat(location.city()).isEqualTo("Кишинёв");
        assertThat(location.district()).isEqualTo("Ботаника");
        assertThat(location.street()).isEqualTo("str. Grădina Botanică");
        assertThat(location.latitude()).isNull();
    }

    @Test
    void mapSectionWithOnlyHeadingLeavesLocationEmpty() {
        String html = "<meta property='og:title' content='Квартира'>"
                + "<meta property='product:price:amount' content='50000'>"
                + "<meta property='product:price:currency' content='EUR'>"
                + "<div>Тип предложения:<span>Продам</span></div>"
                + "<div data-block='map'><div class='map__title'>Расположение</div></div>";
        var location = parser.parse("<html><body>" + html + "</body></html>").location();
        assertThat(location.city()).isNull();
        assertThat(location.addressRaw()).isNull();
    }
}
