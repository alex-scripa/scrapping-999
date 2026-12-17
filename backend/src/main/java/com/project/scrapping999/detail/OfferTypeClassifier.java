package com.project.scrapping999.detail;

import com.project.scrapping999.catalog.CatalogContractException;
import com.project.scrapping999.domain.OfferType;
import java.util.Locale;
import org.springframework.stereotype.Component;

/** Classifies only explicit source labels; unknown text is never converted into supply. */
@Component
public class OfferTypeClassifier {
    public OfferType classify(String rawValue) {
        if (rawValue == null || rawValue.isBlank()) {
            throw new CatalogContractException("Detail page is missing explicit offer type value");
        }
        String value = rawValue.toLowerCase(Locale.ROOT).replace('ё', 'е').trim();
        return switch (value) {
            case "продам", "продажа" -> OfferType.SALE;
            case "сдам посуточно", "сдаю посуточно", "посуточно", "аренда посуточно" -> OfferType.RENT_DAILY;
            case "сдам понедельно", "аренда понедельно" -> OfferType.RENT_WEEKLY;
            case "сдам помесячно", "сдаю помесячно", "сдам", "сдаю", "аренда", "аренда помесячно" -> OfferType.RENT_MONTHLY;
            case "долгосрочная аренда" -> OfferType.RENT_LONG_TERM;
            case "куплю", "ищу для покупки" -> OfferType.WANTED_TO_BUY;
            case "сниму", "сниму в аренду", "ищу в аренду" -> OfferType.WANTED_TO_RENT;
            case "обмен", "меняю" -> OfferType.EXCHANGE;
            case "услуги" -> OfferType.SERVICE;
            default -> OfferType.UNKNOWN;
        };
    }
}
