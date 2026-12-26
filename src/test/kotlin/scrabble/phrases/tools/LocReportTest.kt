package scrabble.phrases.tools

import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Test

class LocReportTest {
    @Test
    fun actualFormSyllablesAndIndependentBaseline() {
        val row = "gr'eu\tA\t104\t\tgreu\t\tgrea\tgrei\tgrele\tok,ok,ok"
        val csv = StringBuilder()
        val forms = reportLoc(sequenceOf(row), csv)
        assertEquals(1, forms.single().syllables)
        assertEquals("greu,A,104,f_sg,greuă,grea,dexonline+LOC5,ok,gr'eu,,1", csv.lines()[1])
    }

    @Test
    fun unresolvedFormsAreSqlNull() {
        val row = "apl'auze\tF\t168\tP\taplauze\tF\t\taplauze\taplauzele\tforbidden,ok,ok"
        val output = StringBuilder()
        writeLocImport(reportLoc(sequenceOf(row), StringBuilder()), output)
        assertEquals("apl'auze\tF\t168\tP\taplauze\tF\t\\N\taplauze\taplauzele\tforbidden,ok,ok\t\\N",
            output.lines().single { it.startsWith("apl'auze") })
    }

    @Test
    fun bootstrapPreservesVariantsAndVerbsOnlyForEmptyInventory() {
        val output = StringBuilder()
        val csv = StringBuilder()
        writeBootstrap(sequenceOf("bar'em\tN\t1\t", "bar'em\tN\t24\t", "b'arem\tI\t1\t", "merg'e\tV\t1\t"), output, csv)
        assertEquals(2, output.lines().count { it.startsWith("barem\tN\tN\t2\trem\tb") })
        assertEquals(1, output.lines().count { it.startsWith("merge\tV") })
        assertEquals(2, csv.lines().count { it.contains("out_of_scope") })
    }
}
