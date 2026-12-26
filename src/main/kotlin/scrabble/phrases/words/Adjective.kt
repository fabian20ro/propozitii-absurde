package scrabble.phrases.words

data class Adjective(
    override val word: String,
    override val syllables: Int = WordUtils.computeSyllableNumber(word),
    override val rhyme: String = WordUtils.computeRhyme(word),
    val feminine: String,
    val feminineSyllables: Int = WordUtils.computeSyllableNumber(feminine)
) : Word {

    init {
        require(word.isNotBlank() && feminine.isNotBlank()) { "Adjective requires both singular forms" }
    }

    /** Singular agreement. Neuter nouns take the masculine form. */
    fun forGender(gender: NounGender): String = when (gender) {
        NounGender.M, NounGender.N -> word
        NounGender.F -> feminine
    }
}
