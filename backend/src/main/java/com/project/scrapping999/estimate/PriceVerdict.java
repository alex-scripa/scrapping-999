package com.project.scrapping999.estimate;

/**
 * Verdict on an asking price from two signals: the model estimate and the listing's place among similar active
 * listings nearby (share of them that are cheaper per m²). Levels follow the approved design: within ±10% of the
 * estimate is the market, 10–20% is "slightly", 20%+ is "noticeably". A strong level needs the neighbours to agree;
 * when the two signals point in opposite directions no verdict is given.
 */
public final class PriceVerdict {
    public enum Level { MUCH_BELOW, BELOW, FAIR, ABOVE, MUCH_ABOVE, CONFLICT }

    public record Result(Level level, String title, double diffPct, boolean signalsAgree, String explanation) { }

    static final double FAIR_PCT = 10;
    static final double STRONG_PCT = 20;

    private PriceVerdict() { }

    /**
     * @param asking        asking price, EUR
     * @param estimate      model estimate, EUR
     * @param shareCheaper  share of similar listings nearby that are cheaper per m², 0–100, or null when there are none
     * @param reliable      false for low-confidence estimates (few neighbours, no coordinates, top price band)
     */
    public static Result judge(double asking, double estimate, Double shareCheaper, boolean reliable) {
        double diff = (asking / estimate - 1) * 100;
        if (Math.abs(diff) <= FAIR_PCT) {
            return new Result(Level.FAIR, "В пределах рынка", diff, true,
                    "Цена в пределах ±10% от оценки модели — это обычный разброс цен для таких объектов.");
        }
        boolean above = diff > 0;
        if (shareCheaper != null && (above ? shareCheaper < 50 : shareCheaper > 50)) {
            return new Result(Level.CONFLICT, "Оценки расходятся", diff, false, String.format(
                    "Модель считает цену на %.0f%% %s рынка, но среди похожих объявлений рядом она %s. "
                            + "Уверенного вердикта нет — сравните с вариантами ниже.",
                    Math.abs(diff), above ? "выше" : "ниже", above ? "скорее дешевле половины" : "скорее дороже половины"));
        }
        boolean neighboursConfirm = shareCheaper != null && (above ? shareCheaper >= 75 : shareCheaper <= 25);
        boolean strong = Math.abs(diff) >= STRONG_PCT && reliable && neighboursConfirm;
        boolean agree = shareCheaper != null;
        if (strong) {
            return above
                    ? new Result(Level.MUCH_ABOVE, "Заметно выше рынка", diff, true,
                    "Цена на 20%+ выше оценки и дороже почти всех похожих объявлений рядом. Стоит торговаться или посмотреть варианты ниже.")
                    : new Result(Level.MUCH_BELOW, "Заметно ниже рынка", diff, true,
                    "Цена на 20%+ ниже оценки и ниже почти всех похожих объявлений рядом. Так дёшево бывает редко: проверьте состояние, документы и нет ли ошибки в площади.");
        }
        if (Math.abs(diff) >= STRONG_PCT) {
            // A large gap without the strong level: say why instead of calling it "slightly".
            String why = !reliable ? "оценка для этого объекта ненадёжная (мало похожих рядом или дорогой сегмент)"
                    : shareCheaper == null ? "похожих объявлений рядом нет, сравнить не с чем"
                    : "соседи подтверждают это лишь частично";
            return new Result(above ? Level.ABOVE : Level.BELOW, above ? "Выше оценки модели" : "Ниже оценки модели", diff, agree,
                    String.format("Цена на %.0f%% %s оценки модели, но сильный вывод делать рано: %s.", Math.abs(diff), above ? "выше" : "ниже", why));
        }
        return above
                ? new Result(Level.ABOVE, "Немного выше рынка", diff, agree,
                "Цена выше оценки модели. Есть место для торга, но разница сравнима с ошибкой модели.")
                : new Result(Level.BELOW, "Немного ниже рынка", diff, agree,
                "Цена ниже оценки модели. Хороший повод присмотреться, но разница сравнима с ошибкой модели.");
    }
}
