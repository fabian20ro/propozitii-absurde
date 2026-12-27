package scrabble.phrases.tools

import com.fasterxml.jackson.databind.ObjectMapper
import scrabble.phrases.words.NounGender
import scrabble.phrases.words.Verb
import scrabble.phrases.words.WordUtils
import java.io.File

data class LocRow(val fields: List<String>, val syllables: Int?)

fun reportLoc(lines: Sequence<String>, csv: Appendable): List<LocRow> {
    csv.appendLine("word,code,model,slot,old,new,source,status,marked,restrictions,syllables")
    return lines.map { line ->
        val fields = line.split('\t')
        require(fields.size == 10 && fields.dropLast(1).none { ',' in it })
        val (marked, code, model, restrictions, word) = fields
        val adjective = code == "A" || code == "PT" || (code == "I" && model == "9")
        val slots = if (adjective) listOf("f_sg", "m_pl", "f_pl") else listOf("sg_def", "pl", "pl_def")
        val baseline = if (adjective) LegacyBaseline.computeFeminine(word)
            else LegacyBaseline.computeArticulated(word, NounGender.valueOf(fields[5]))
        val statuses = fields.last().split(',')
        val counts = slots.mapIndexed { index, slot ->
            val form = fields[6 + index]
            val count = form.takeIf(String::isNotEmpty)?.let(WordUtils::computeSyllableNumber)
            val old = if (index == 0) baseline else ""
            val source = if (form.isEmpty()) "" else "dexonline+LOC6"
            csv.appendLine(listOf(word, code, model, slot, old, form, source, statuses[index],
                marked, restrictions, count ?: "").joinToString(","))
            count
        }
        LocRow(fields, counts.first())
    }.toList()
}

private fun stageVerbs(verbs: Sequence<String>, sql: Appendable) {
    val json = ObjectMapper()
    sql.appendLine("CREATE TEMP TABLE IF NOT EXISTS verb_input (LIKE loc_private.verb_slots INCLUDING ALL) ON COMMIT DROP;")
    sql.appendLine("COPY pg_temp.verb_input FROM STDIN;")
    for (line in verbs) {
        val row = json.readTree(line)
        val word = row.required("word").textValue()
        require(!word.isNullOrEmpty() && word.all { it.isLetter() || it == '-' })
        for (tense in listOf("present", "imperfect")) {
            val slot = row.required(tense)
            val fields = if (slot.isNull) List(4) { "\\N" } else {
                val form = slot.required("form").textValue()
                val count = slot.required("syllables")
                require(!form.isNullOrEmpty() && form.all(Char::isLetter))
                val verb = Verb(form)
                require(count.isInt && count.intValue() == verb.syllables)
                require(slot.required("rhyme").textValue() == verb.rhyme)
                require(slot.required("prefix").textValue() == form.take(2))
                listOf(form, count.asText(), verb.rhyme, form.take(2))
            }
            sql.appendLine((listOf(word, tense) + fields).joinToString("\t"))
        }
    }
    sql.appendLine("\\.")
}

// Full LOC base key only. See docs/loc6-syllables.md for the pinned pronunciation evidence.
private val reviewedBaseCounts = mapOf(
    "abient'in\tN\t29\tS" to 4, // a-bi-en-tin
    "br'onhie\tF\t135\t" to 3 // bron-hi-e
)

fun writeLocImport(
    rows: List<LocRow>, inventory: Sequence<String>, sql: Appendable, csv: Appendable, verbs: Sequence<String>
) {
    sql.appendLine("\\set ON_ERROR_STOP on")
    sql.appendLine("BEGIN;")
    sql.appendLine("LOCK TABLE loc_private.loc_forms IN EXCLUSIVE MODE;")
    sql.appendLine("DELETE FROM loc_private.loc_forms;")
    sql.appendLine("COPY loc_private.loc_forms (marked,code,model,restrictions,word,gender,singular,form2,form3,status,singular_syllables) FROM STDIN;")
    for ((fields, count) in rows) {
        require(fields.none { '\\' in it || '\r' in it || '\n' in it || '\t' in it })
        val values = fields.mapIndexed { i, value -> if (i in 6..8 && value.isEmpty()) "\\N" else value }
        sql.appendLine((values + (count?.toString() ?: "\\N")).joinToString("\t"))
    }
    sql.appendLine("\\.")
    sql.appendLine("""CREATE TEMP TABLE IF NOT EXISTS loc_input (
        word text, type text, gender text, syllables smallint, rhyme text, first_letter text,
        marked text, code text, model text, restrictions text
    ) ON COMMIT DROP;""")
    sql.appendLine("COPY pg_temp.loc_input FROM STDIN;")
    inventory.forEach { line ->
        require('\\' !in line && line.count { it == '\t' } == 3)
        val (marked, code, model, restrictions) = line.split('\t')
        val word = WordUtils.fixWordCharacters(marked)
        val type = when (code) {
            "M", "F", "N", "MF", "IL" -> "N"
            "A", "PT" -> "A"
            "V", "VT" -> "V"
            "I" -> if (model == "9") "A" else null
            else -> null
        }
        if (type != "A" && type != "N") {
            csv.appendLine("$word,$code,$model,,,,,out_of_scope,$marked,$restrictions,")
        }
        if (type != null) {
            require(word.isNotEmpty() && word.all { it.isLetter() || it == '-' })
            val gender = when {
                code == "IL" -> "F"
                type == "N" -> code.take(1)
                else -> "\\N"
            }
            val count = reviewedBaseCounts[line] ?: WordUtils.computeSyllableNumber(word)
            sql.appendLine(listOf(word, type, gender, count,
                WordUtils.computeRhyme(word), word.first(), line).joinToString("\t"))
        }
    }
    sql.appendLine("\\.")
    stageVerbs(verbs, sql)
    sql.appendLine("SELECT loc_private.activate_loc6();")
    sql.appendLine("COMMIT;")
}

fun main() {
    val inventory = File("build/loc-inventory.tsv").readLines()
    require(inventory.size == 89755) { "Incomplete LOC 6.0 inventory" }
    File("build/loc.csv").bufferedWriter().use { csv ->
        val rows = File("build/loc.tsv").useLines { reportLoc(it, csv) }
        require(rows.size == 79227) { "Incomplete LOC 6.0 paradigms" }
        File("build/import-loc.sql").bufferedWriter().use { sql ->
            File("build/loc-verb-metadata.jsonl").useLines { verbs ->
                writeLocImport(rows, inventory.asSequence(), sql, csv, verbs)
            }
        }
    }
}
