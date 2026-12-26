package scrabble.phrases.words

import org.junit.jupiter.api.Test
import org.junit.jupiter.api.assertThrows

class AdjectiveFeminineContractTest {
    @Test
    fun rejectsMissingFormInsteadOfGuessing() {
        assertThrows<IllegalArgumentException> { Adjective("greu", feminine = "") }
        assertThrows<IllegalArgumentException> { Adjective(" ", feminine = "grea") }
    }
}
