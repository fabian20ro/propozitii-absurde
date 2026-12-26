package scrabble.phrases.repository

import org.h2.jdbcx.JdbcDataSource
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.assertThrows
import org.junit.jupiter.api.Assertions.assertTrue
import scrabble.phrases.providers.DefinitionProvider
import scrabble.phrases.providers.TautogramProvider
import java.util.UUID

class LocGenerationTest {
    private val source = JdbcDataSource().apply {
        setURL("jdbc:h2:mem:${UUID.randomUUID()};DB_CLOSE_DELAY=-1")
        connection.use { conn ->
            conn.createStatement().use { stmt ->
                stmt.execute("""CREATE TABLE generation_words (
                    word varchar, type varchar, gender varchar, articulated varchar, feminine varchar,
                    rarity_level int default 2, rhyme varchar default 'orb', syllables int default 2,
                    articulated_syllables int default 3, feminine_syllables int default 2)""")
                stmt.execute("""CREATE VIEW generation_heads AS
                    SELECT word, rarity_level FROM generation_words WHERE type='N' AND word='zi'""")
                stmt.execute("INSERT INTO generation_words(word,type) VALUES ('orbita','V')")
                stmt.execute("""CREATE TABLE generation_verbs (
                    word varchar, tense varchar, rarity_level int, syllables int, rhyme varchar, prefix varchar)""")
                stmt.execute("""INSERT INTO generation_verbs VALUES
                    ('orbitează','present',2,4,'ază','or'), ('orbita','imperfect',2,3,'ita','or')""")
            }
        }
    }

    @Test
    fun verbsAloneCannotStartGeneration() {
        assertThrows<IllegalStateException> { WordRepository(source).initCounts() }
    }

    @Test
    fun feminineAlternationCannotBreakTautogramPrefix() {
        source.connection.use { conn ->
            conn.createStatement().use { stmt ->
                stmt.execute("""INSERT INTO generation_words(word,type,gender,articulated,feminine) VALUES
                    ('orbită','N','F','orbita',NULL), ('oră','N','F','ora',NULL), ('orb','A',NULL,NULL,'oarbă')""")
            }
        }
        val repo = WordRepository(source).apply { initCounts() }
        assertThrows<IllegalStateException> { TautogramProvider(repo, 1, 2).getSentence() }
    }

    @Test
    fun twoRowsForOneNounCannotMakeATautogram() {
        source.connection.use { conn ->
            conn.createStatement().use { stmt ->
                stmt.execute("""INSERT INTO generation_words(word,type,gender,articulated,feminine) VALUES
                    ('orbită','N','F','orbita',NULL), ('orbită','N','F','orbita',NULL), ('orb','A',NULL,NULL,'oarbă')""")
            }
        }
        val repo = WordRepository(source).apply { initCounts() }
        for (min in 1..2) {
            org.junit.jupiter.api.Assertions.assertNull(repo.getRandomPrefixWithAllTypes(min, 2))
        }
    }

    @Test
    fun definitionReadsOnlyPresentForSelectedRarity() {
        source.connection.use { conn ->
            conn.createStatement().use { stmt ->
                stmt.execute("""INSERT INTO generation_words(word,type,gender,articulated,feminine) VALUES
                    ('orbită','N','F','orbita',NULL), ('oră','N','F','ora',NULL),
                    ('zi','N','F','ziua',NULL), ('mare','A',NULL,NULL,'mare')""")
            }
        }
        val repo = WordRepository(source).apply { initCounts() }
        val sentence = DefinitionProvider(repo, 2, 2).getSentence()
        assertTrue(sentence.startsWith("ZI: ") && sentence.contains(" care orbitează "), sentence)
        source.connection.use { conn ->
            conn.createStatement().use { stmt ->
                stmt.execute("UPDATE generation_words SET rarity_level=1 WHERE word='zi'")
                stmt.execute("INSERT INTO generation_words(word,type,gender,articulated) VALUES ('casă','N','F','casa')")
            }
        }
        assertThrows<IllegalStateException> { DefinitionProvider(repo, 2, 2).getSentence() }
    }

    @Test
    fun tautogramDiscoversAndDrawsThePresentPrefixForBothCachePaths() {
        source.connection.use { conn ->
            conn.createStatement().use { stmt ->
                stmt.execute("""INSERT INTO generation_words(word,type,gender,articulated,feminine) VALUES
                    ('casă','N','F','casa',NULL), ('cale','N','F','calea',NULL),
                    ('calm','A',NULL,NULL,'calmă'), ('cădea','V',NULL,NULL,NULL)""")
                stmt.execute("""INSERT INTO generation_verbs VALUES
                    ('cade','present',2,2,'ade','ca'), ('cădea','imperfect',2,2,'dea','că')""")
            }
        }
        val repo = WordRepository(source).apply { initCounts() }
        for (min in 1..2) {
            assertTrue(TautogramProvider(repo, min, 2).getSentence().contains(" calmă cade "))
        }
    }
}
