package scrabble.phrases.tools

import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.assertThrows

class LocReportTest {
    @Test
    fun onlyReviewedBaseParadigmsUseExplicitPronunciationCounts() {
        val output = StringBuilder()
        val inventory = sequenceOf(
            "abient'in\tN\t29\tS", "br'onhie\tF\t135\t",
            "abient'in\tN\t29\t", "br'onhie\tF\t136\t"
        )
        writeLocImport(emptyList(), inventory, output, StringBuilder(), emptySequence())
        val counts = output.lines().filter { it.startsWith("abientin\t") || it.startsWith("bronhie\t") }
            .map { it.split('\t')[3].toInt() }
        assertEquals(listOf(4, 3, 3, 2), counts)
    }

    @Test
    fun actualFormSyllablesAndIndependentBaseline() {
        val row = "gr'eu\tA\t104\t\tgreu\t\tgrea\tgrei\tgrele\tok,ok,ok"
        val csv = StringBuilder()
        val forms = reportLoc(sequenceOf(row), csv)
        assertEquals(1, forms.single().syllables)
        assertEquals("greu,A,104,f_sg,greuă,grea,dexonline+LOC6,ok,gr'eu,,1", csv.lines()[1])
    }

    @Test
    fun participleUsesAdjectiveSlotsAndKeepsOriginalClass() {
        val csv = StringBuilder()
        reportLoc(sequenceOf("abord'at\tPT\t2\t\tabordat\t\tabordată\tabordați\tabordate\tok,ok,ok"), csv)
        assertEquals("abordat,PT,2,f_sg,abordată,abordată,dexonline+LOC6,ok,abord'at,,4", csv.lines()[1])
    }

    @Test
    fun unresolvedFormsAreSqlNull() {
        val row = "apl'auze\tF\t168\tP\taplauze\tF\t\taplauze\taplauzele\tforbidden,ok,ok"
        val output = StringBuilder()
        writeLocImport(reportLoc(sequenceOf(row), StringBuilder()), emptySequence(), output, StringBuilder(), emptySequence())
        assertEquals("apl'auze\tF\t168\tP\taplauze\tF\t\\N\taplauze\taplauzele\tforbidden,ok,ok\t\\N",
            output.lines().single { it.startsWith("apl'auze") })
    }

    @Test
    fun inPlaceImportStagesBothModelsAndUsesCanonicalInventoryTypes() {
        val output = StringBuilder()
        val csv = StringBuilder()
        writeLocImport(emptyList(), sequenceOf("bar'em\tN\t1\t", "bar'em\tN\t24\t", "b'arem\tI\t1\t", "merg'e\tV\t1\t",
            "abord'at\tPT\t2\t", "afui'ere\tIL\t107\t", "bingo-keno\tN\t77\tS"), output, csv, emptySequence())
        assertEquals(1, output.lines().count { it.startsWith("abordat\tA\t\\N") })
        assertEquals(1, output.lines().count { it.startsWith("afuiere\tN\tF") })
        assertEquals(1, output.lines().count { it.startsWith("bingo-keno\tN\tN") })
        assertEquals(2, output.lines().count { it.startsWith("barem\tN\tN\t2\trem\tb") })
        assertEquals(1, output.lines().count { it.startsWith("merge\tV") })
        assertEquals(2, csv.lines().count { it.contains("out_of_scope") })
    }

    @Test
    fun verbSlotsAreStagedBeforeActivationWithExplicitAbsence() {
        val output = StringBuilder()
        val verbs = sequenceOf(
            """{"word":"fi","present":null,"imperfect":{"form":"era","syllables":2,"rhyme":"era","prefix":"er"}}"""
        )
        writeLocImport(emptyList(), sequenceOf("f'i\tV\t339\t"), output, StringBuilder(), verbs)
        val rows = output.toString().substringBefore("SELECT loc_private.activate_loc6()")
            .substringAfter("COPY pg_temp.verb_input FROM STDIN;\n").substringBefore("\\.")
        assertEquals("fi\tpresent\t\\N\t\\N\t\\N\t\\N\nfi\timperfect\tera\t2\tera\ter\n", rows)
    }

    @Test
    fun rejectsCopyControlCharactersInVerbMetadata() {
        val unsafe = """{"word":"fi","present":null,"imperfect":{"form":"era\n\\.","syllables":2,"rhyme":"era","prefix":"er"}}"""
        assertThrows<IllegalArgumentException> {
            writeLocImport(emptyList(), emptySequence(), StringBuilder(), StringBuilder(), sequenceOf(unsafe))
        }
    }

    @Test
    fun rejectsSyllableCountFromLemmaInsteadOfDisplayedForm() {
        val stale = """{"word":"fi","present":null,"imperfect":{"form":"era","syllables":1,"rhyme":"era","prefix":"er"}}"""
        assertThrows<IllegalArgumentException> {
            writeLocImport(emptyList(), emptySequence(), StringBuilder(), StringBuilder(), sequenceOf(stale))
        }
    }
}
