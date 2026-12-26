package scrabble.phrases.words

import org.assertj.core.api.Assertions.assertThat
import org.junit.jupiter.api.Test
import org.junit.jupiter.params.ParameterizedTest
import org.junit.jupiter.params.provider.CsvSource

class AdjectiveTest {
    @Test
    fun shouldComputeSyllablesAndRhyme() {
        val adj = Adjective("frumos", feminine = "frumoasă")
        assertThat(adj.syllables).isEqualTo(2)
        assertThat(adj.rhyme).isEqualTo("mos")
    }

    @ParameterizedTest
    @CsvSource(
        "frumos, frumoasă, 3",
        "muncitor, muncitoare, 4",
        "negru, neagră, 2",
        "alb, albă, 2",
        "mare, mare, 2",
        "verde, verde, 2",
        "minunat, minunată, 4",
        "superior, superioară, 4",
        "drept, dreaptă, 2",
        "întreg, întreagă, 3",
        "deșert, deșeartă, 3",
        "mort, moartă, 2",
        "greu, grea, 1",
    )
    fun shouldComputeFeminineSyllables(masculine: String, feminine: String, expected: Int) {
        val adj = Adjective(masculine, feminine = feminine)
        assertThat(adj.feminineSyllables).isEqualTo(expected)
    }

    @Test
    fun shouldUseMasculineForNeuterSingular() {
        val adj = Adjective("frumos", feminine = "frumoasă")
        assertThat(adj.forGender(NounGender.N)).isEqualTo("frumos")
        assertThat(adj.forGender(NounGender.F)).isEqualTo("frumoasă")
        assertThat(adj.forGender(NounGender.M)).isEqualTo("frumos")
    }
}
