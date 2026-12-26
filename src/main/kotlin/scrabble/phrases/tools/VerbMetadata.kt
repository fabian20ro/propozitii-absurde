package scrabble.phrases.tools

import com.fasterxml.jackson.databind.JsonNode
import com.fasterxml.jackson.databind.ObjectMapper
import scrabble.phrases.words.Verb
import java.nio.file.Path
import java.nio.file.Files
import java.nio.file.StandardCopyOption.ATOMIC_MOVE
import java.security.MessageDigest
import java.util.HexFormat
import kotlin.io.path.bufferedWriter
import kotlin.io.path.readBytes

private fun metadata(tense: JsonNode): Map<String, Any>? {
    val consensus = tense.required("unanimous")
    if (consensus.isNull) return null
    require(consensus.isTextual)
    val form = Verb(consensus.textValue())
    return mapOf(
        "form" to form.word,
        "syllables" to form.syllables,
        "rhyme" to form.rhyme,
        "prefix" to form.word.take(2)
    )
}

fun prepareVerbMetadata(directory: Path, expectedSha256: String) {
    val bytes = directory.resolve("loc-verbs.jsonl").readBytes()
    val hash = MessageDigest.getInstance("SHA-256").digest(bytes)
    require(HexFormat.of().formatHex(hash) == expectedSha256) { "Unexpected loc-verbs.jsonl SHA-256" }
    val json = ObjectMapper()
    val seen = mutableSetOf<String>()
    val temp = Files.createTempFile(directory, "verb-metadata-", ".tmp")
    try {
        temp.bufferedWriter().use { out ->
            bytes.inputStream().bufferedReader().forEachLine { line ->
                val row = json.readTree(line)
                val word = row.required("word").textValue()
                require(!word.isNullOrBlank() && seen.add(word)) { "Missing or duplicate verb spelling" }
                val result = mapOf(
                    "word" to word,
                    "present" to metadata(row.required("present")),
                    "imperfect" to metadata(row.required("imperfect"))
                )
                out.write(json.writeValueAsString(result) + "\n")
            }
        }
        Files.move(temp, directory.resolve("loc-verb-metadata.jsonl"), ATOMIC_MOVE)
    } finally {
        Files.deleteIfExists(temp)
    }
}

fun main() {
    prepareVerbMetadata(Path.of("build"), "38db629b55af294c0784488e1b25e0118c8d66e0a6c4a11598d4e08359eb74b9")
}
