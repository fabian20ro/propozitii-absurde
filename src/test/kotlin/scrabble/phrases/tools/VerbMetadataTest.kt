package scrabble.phrases.tools

import com.fasterxml.jackson.databind.ObjectMapper
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertThrows
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.io.TempDir
import java.nio.file.Path
import java.security.MessageDigest
import java.util.HexFormat
import kotlin.io.path.readBytes
import kotlin.io.path.readLines
import kotlin.io.path.readText
import kotlin.io.path.writeText

class VerbMetadataTest {
    @TempDir
    lateinit var directory: Path

    private val json = ObjectMapper()
    private val input get() = directory.resolve("loc-verbs.jsonl")
    private val output get() = directory.resolve("loc-verb-metadata.jsonl")

    private fun report() = json.readTree(output.readLines().joinToString(",", "[", "]"))
    private fun inputHash() = HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(input.readBytes()))

    @Test
    fun metadataUsesEachDisplayedFormIncludingAttestedLemma() {
        input.writeText("""
            {"word":"abandona","present":{"unanimous":"abandonează"},"imperfect":{"unanimous":"abandona"}}
            {"word":"cădea","present":{"unanimous":"cade"},"imperfect":{"unanimous":"cădea"}}
        """.trimIndent())

        prepareVerbMetadata(directory, inputHash())

        assertEquals(json.readTree("""
            [{"word":"abandona",
              "present":{"form":"abandonează","syllables":5,"rhyme":"ază","prefix":"ab"},
              "imperfect":{"form":"abandona","syllables":4,"rhyme":"ona","prefix":"ab"}},
             {"word":"cădea",
             "present":{"form":"cade","syllables":2,"rhyme":"ade","prefix":"ca"},
             "imperfect":{"form":"cădea","syllables":2,"rhyme":"dea","prefix":"că"}}]
        """), report())
    }

    @Test
    fun unavailableSlotsStayNullIndependentlyAndShortFormsKeepDiacritics() {
        input.writeText("""
            {"word":"avea","present":{"unanimous":null},"imperfect":{"unanimous":null}}
            {"word":"da","present":{"unanimous":"dă"},"imperfect":{"unanimous":null}}
            {"word":"fi","present":{"unanimous":null},"imperfect":{"unanimous":"era"}}
        """.trimIndent())

        prepareVerbMetadata(directory, inputHash())

        assertEquals(json.readTree("""
            [{"word":"avea","present":null,"imperfect":null},
             {"word":"da","present":{"form":"dă","syllables":1,"rhyme":"dă","prefix":"dă"},"imperfect":null},
             {"word":"fi","present":null,"imperfect":{"form":"era","syllables":2,"rhyme":"era","prefix":"er"}}]
        """), report())
    }

    @Test
    fun changedEvidenceCannotReplaceThePreviousReport() {
        input.writeText("""{"word":"fi","present":{"unanimous":null},"imperfect":{"unanimous":"era"}}""")
        val expected = inputHash()
        input.writeText(input.readText().replace("era", "este"))
        output.writeText("previous")

        assertThrows(IllegalArgumentException::class.java) { prepareVerbMetadata(directory, expected) }
        assertEquals("previous", output.readText())
    }

    @Test
    fun duplicateSpellingCannotLeaveAPartialReport() {
        val row = """{"word":"fi","present":{"unanimous":null},"imperfect":{"unanimous":"era"}}"""
        input.writeText("$row\n$row\n")
        output.writeText("previous")

        assertThrows(IllegalArgumentException::class.java) { prepareVerbMetadata(directory, inputHash()) }
        assertEquals("previous", output.readText())
    }
}
