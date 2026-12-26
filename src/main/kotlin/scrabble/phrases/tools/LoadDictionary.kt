package scrabble.phrases.tools

import scrabble.phrases.words.NounGender
import scrabble.phrases.words.WordUtils
import java.io.File

data class LocRow(val fields: List<String>, val syllables: Int?)

fun reportLoc(lines: Sequence<String>, csv: Appendable): List<LocRow> {
    csv.appendLine("word,code,model,slot,old,new,source,status,marked,restrictions,syllables")
    return lines.map { line ->
        val fields = line.split('\t')
        require(fields.size == 10 && fields.dropLast(1).none { ',' in it })
        val (marked, code, model, restrictions, word) = fields
        val adjective = code == "A" || (code == "I" && model == "9")
        val slots = if (adjective) listOf("f_sg", "m_pl", "f_pl") else listOf("sg_def", "pl", "pl_def")
        val baseline = if (adjective) LegacyBaseline.computeFeminine(word)
            else LegacyBaseline.computeArticulated(word, NounGender.valueOf(fields[5]))
        val statuses = fields.last().split(',')
        val counts = slots.mapIndexed { index, slot ->
            val form = fields[6 + index]
            val count = form.takeIf(String::isNotEmpty)?.let(WordUtils::computeSyllableNumber)
            val old = if (index == 0) baseline else ""
            val source = if (form.isEmpty()) "" else "dexonline+LOC5"
            csv.appendLine(listOf(word, code, model, slot, old, form, source, statuses[index],
                marked, restrictions, count ?: "").joinToString(","))
            count
        }
        LocRow(fields, counts.first())
    }.toList()
}

fun writeLocImport(rows: List<LocRow>, sql: Appendable) {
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
    sql.appendLine("REFRESH MATERIALIZED VIEW loc_private.loc_consensus;")
    sql.appendLine("COMMIT;")
}

// Separate, opt-in seed script for a new local database. Never part of reimport.
fun writeBootstrap(inventory: Sequence<String>, sql: Appendable, csv: Appendable) {
    sql.appendLine("\\set ON_ERROR_STOP on")
    sql.appendLine("BEGIN;")
    sql.appendLine("LOCK TABLE public.words IN EXCLUSIVE MODE;")
    sql.appendLine("DO $$ BEGIN IF EXISTS (SELECT FROM public.words) THEN RAISE EXCEPTION 'Existing inventory'; END IF; END $$;")
    sql.appendLine("COPY public.words (word,type,gender,syllables,rhyme,first_letter) FROM STDIN;")
    inventory.forEach { line ->
        val (marked, code, model, restrictions) = line.split('\t')
        val word = WordUtils.fixWordCharacters(marked)
        val type = when (code) {
            "M", "F", "N", "MF" -> "N"
            "A" -> "A"
            "V", "VT" -> "V"
            "I" -> if (model == "9") "A" else null
            else -> null
        }
        if (type != "A" && type != "N") {
            csv.appendLine("$word,$code,$model,,,,,out_of_scope,$marked,$restrictions,")
        }
        if (type != null) {
            require(word.isNotEmpty() && word.all { it.isLetter() })
            val gender = if (type == "N") code.take(1) else "\\N"
            sql.appendLine(listOf(word, type, gender, WordUtils.computeSyllableNumber(word),
                WordUtils.computeRhyme(word), word.first()).joinToString("\t"))
        }
    }
    sql.appendLine("\\.")
    sql.appendLine("COMMIT;")
}

fun main() {
    val rows = File("build/loc.csv").bufferedWriter().use { csv ->
        File("build/loc-inventory.tsv").useLines { inventory ->
            File("build/bootstrap-empty.sql").bufferedWriter().use { sql ->
                val rows = File("build/loc.tsv").useLines { reportLoc(it, csv) }
                writeBootstrap(inventory, sql, csv)
                rows
            }
        }
    }
    require(rows.size == 69862) { "Incomplete LOC 5.0 inventory" }
    File("build/import-loc.sql").bufferedWriter().use { writeLocImport(rows, it) }
}
