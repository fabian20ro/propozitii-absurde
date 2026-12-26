package scrabble.phrases.repository

import org.h2.jdbcx.JdbcDataSource
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.assertThrows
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
                stmt.execute("INSERT INTO generation_words(word,type) VALUES ('orbitează','V')")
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
}
