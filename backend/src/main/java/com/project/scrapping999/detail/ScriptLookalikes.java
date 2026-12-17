package com.project.scrapping999.detail;

import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Sellers sometimes type a Latin letter inside a Russian word ("Eвроремонт", "Kирпичный"), which splits one category
 * into two. Inside words that mix both alphabets, Latin letters that look like Cyrillic ones are replaced; words written
 * fully in Latin are left alone. Migration V23 applies the same rule to stored values.
 */
public final class ScriptLookalikes {
    private static final String LATIN = "ABCEHKMOPTXYaceopxy";
    private static final String CYRILLIC = "АВСЕНКМОРТХУасеорху";
    private static final Pattern WORD = Pattern.compile("[^\\s_]+");
    private static final Pattern HAS_CYRILLIC = Pattern.compile("[А-Яа-яЁё]");
    private static final Pattern HAS_LATIN = Pattern.compile("[A-Za-z]");

    private ScriptLookalikes() { }

    public static String fix(String value) {
        if (value == null || !HAS_CYRILLIC.matcher(value).find() || !HAS_LATIN.matcher(value).find()) return value;
        Matcher words = WORD.matcher(value);
        StringBuilder out = new StringBuilder();
        while (words.find()) {
            String word = words.group();
            if (HAS_CYRILLIC.matcher(word).find() && HAS_LATIN.matcher(word).find()) {
                StringBuilder fixed = new StringBuilder(word.length());
                for (char ch : word.toCharArray()) {
                    int at = LATIN.indexOf(ch);
                    fixed.append(at >= 0 ? CYRILLIC.charAt(at) : ch);
                }
                word = fixed.toString();
            }
            words.appendReplacement(out, Matcher.quoteReplacement(word));
        }
        words.appendTail(out);
        return out.toString();
    }
}
