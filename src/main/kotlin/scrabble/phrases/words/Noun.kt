package scrabble.phrases.words

data class Noun(
    override val word: String,
    val gender: NounGender,
    override val syllables: Int = WordUtils.computeSyllableNumber(word),
    override val rhyme: String = WordUtils.computeRhyme(word),
    val articulated: String
) : Word {
    init {
        require(articulated.isNotBlank()) { "Noun requires an articulated singular" }
        require(!word.isBlank()) { "Noun word must not be blank or whitespace-only" }
        require(word.all { it.isLetter() }) { "Noun must contain only letters" }
    }
}
