package com.project.scrapping999.detail;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

class ScriptLookalikesTest {
    @Test
    void latinLettersInsideRussianWordsBecomeCyrillic() {
        assertThat(ScriptLookalikes.fix("Eвроремонт")).isEqualTo("Евроремонт");
        assertThat(ScriptLookalikes.fix("Kирпичный")).isEqualTo("Кирпичный");
        assertThat(ScriptLookalikes.fix("Косметический pемонт")).isEqualTo("Косметический ремонт");
        assertThat(ScriptLookalikes.fix("cерый_вариант")).isEqualTo("серый_вариант");
    }

    @Test
    void latinWordsAndCleanValuesAreUntouched() {
        assertThat(ScriptLookalikes.fix("Euro ремонт")).isEqualTo("Euro ремонт");
        assertThat(ScriptLookalikes.fix("Евроремонт")).isEqualTo("Евроремонт");
        assertThat(ScriptLookalikes.fix("Lux")).isEqualTo("Lux");
        assertThat(ScriptLookalikes.fix("")).isEmpty();
        assertThat(ScriptLookalikes.fix(null)).isNull();
    }
}
