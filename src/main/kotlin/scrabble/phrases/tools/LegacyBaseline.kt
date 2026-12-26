package scrabble.phrases.tools

import scrabble.phrases.words.NounGender

// Frozen before LOC. Used exclusively by the offline comparison report.
internal object LegacyBaseline {
    fun computeArticulated(word: String, gender: NounGender): String = when (gender) {
        NounGender.M, NounGender.N -> articulateMasculine(word)
        NounGender.F -> articulateFeminine(word)
    }

    private fun articulateMasculine(word: String): String = when {
        word.endsWith("u") -> word + "l"
        word.endsWith("e") -> word + "le"
        word.endsWith("ă") -> word + "l"
        else -> word + "ul"
    }

    private fun articulateFeminine(word: String): String = when {
        word.length > 1 && (word.endsWith("ă") || word.endsWith("ie")) ->
            word.dropLast(1) + "a"
        word.endsWith("a") -> word + "ua"
        else -> word + "a"
    }

    fun computeFeminine(word: String): String {
        require(!word.isBlank()) { "Adjective feminine derivation requires non-blank input" }
        return when {
            word == "negru" -> "neagră"
            word == "roșu" -> "roșie"
            word == "sec" -> "seacă"
            word == "des" -> "deasă"
            word == "drept" -> "dreaptă"
            word == "întreg" -> "întreagă"
            word == "deșert" -> "deșeartă"
            word == "mort" -> "moartă"
            word.endsWith("esc") -> word.dropLast(2) + "ască"
            word.endsWith("eț") -> word.dropLast(1) + "ață"
            word.endsWith("tor") -> word.dropLast(2) + "oare"
            word.endsWith("șor") -> word.dropLast(2) + "oară"
            word.endsWith("ior") -> word.dropLast(2) + "oară"
            word.endsWith("os") -> word.dropLast(1) + "asă"
            word.endsWith("iu") -> word.dropLast(1) + "e"
            word.endsWith("ci") -> word.dropLast(1) + "e"
            word.endsWith("ru") -> word.dropLast(1) + "ă"
            word.endsWith("țel") || word.endsWith("șel") || word.endsWith("rel") ->
                word.dropLast(2) + "ică"
            word.endsWith("e") || word.endsWith("o") || word.endsWith("i") -> word
            else -> word + "ă"
        }
    }
}
