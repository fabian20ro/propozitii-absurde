package scrabble.phrases.words

import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.assertThrows

class NounTest {
    @Test
    fun acceptsLocLoanwords() {
        assertEquals("tiramisùul", Noun("tiramisù", NounGender.N, articulated = "tiramisùul").articulated)
    }

    @Test
    fun rejectsMissingArticulatedForm() {
        assertThrows<IllegalArgumentException> { Noun("macara", NounGender.F, articulated = " ") }
    }

    @Test
    fun shouldComputeSyllablesAndRhyme() {
        val noun = Noun("macara", NounGender.F, articulated = "macaraua")
        assertEquals(3, noun.syllables)
        assertEquals("ara", noun.rhyme)
    }
}
