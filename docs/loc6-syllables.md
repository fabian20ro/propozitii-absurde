# LOC 6.0 syllable audit · 2026-12-27

## Decision

Two base noun counts change in the next LOC import. Each correction
requires the complete marked LOC key and the full pronunciation on the
pinned Dexonline Lexeme. The public entries corroborate the dump.

| Base | Lexeme | Pronunciation | Previous | Corrected |
|---|---:|---|---:|---:|
| [abientin](https://dexonline.ro/intrare/abientin/39) | 40 | a-bi-en-tin | 3 | 4 |
| [bronhie](https://dexonline.ro/definitie/bronhie) | 6974 | bron-hi-e | 2 | 3 |

Only these two base counts differ in the regenerated COPY payload from
74dba849. The [importer](../src/main/kotlin/scrabble/phrases/tools/LoadDictionary.kt)
keeps the existing estimate elsewhere. Both backends read the same views.
Deploying code alone leaves existing data unchanged. The next controlled
[LOC import](loc.md) refreshes the counts without rewriting existing
`words` rows or rarity. No migration or immediate reimport is required.
The counts for the articulated forms remain estimates. Do not infer their
pronunciation from the base.

## Evidence

Use the [pinned rehearsal](loc6-morphology-audit.md), including repeated
IDs per lexical key. Read the verified COPY blocks as data. Apply the
V8 singular consensus and exclusions, V9 available tense slots and V10
definition head restrictions. One private record represents one eligible
ID and display role. An ID may have several roles. The base count for
a head is the inventory value. The head selector does not filter by count.

Require exact stressed lemma, class, full model and restrictions on
every non-stale matching Lexeme. Require its unaccented spelling in
LOC inflections and an InflectedForm with the same spelling and stress
at the requested slot, without apocope or apheresis. No related class
or restriction substitution. A changed spelling or stress blocks reuse.
InflectedForm has no independent segmentation field.

Evaluate Lexeme.hyphenations and Lexeme.pronunciations independently.
Accept only explicit hyphen-separated alphabetic segments reconstructing
the entire display spelling with diacritics. All comma-separated variants
and all witnesses must supply a count and agree. Missing, abbreviated,
unsegmented or differently transcribed entries remain unresolved. Never
infer a monosyllable from absent separators. See the [DOOM 3 discussion
of line breaks and pronunciation](https://doom.lingv.ro/studiu_introductiv/despartire_capat_rand).

| Role | IDs | Graphic same | Graphic different | Comparable pronunciations |
|---|---:|---:|---:|---:|
| Definition head | 55,751 | 3,124 | 1,923 | 4 |
| Articulated noun | 55,755 | 5 | 9 | 0 |
| Masculine/neuter adjective | 20,451 | 1,075 | 672 | 0 |
| Feminine adjective | 20,451 | 3 | 2 | 0 |
| Present 3sg | 7,112 | 19 | 8 | 0 |
| Imperfect 3sg | 7,704 | 320 | 165 | 0 |

All four comparable pronunciations now agree. Across 167,224 ID-role
pairs, 86,114 display a different spelling from the lemma. The 2,779
graphic differences are review candidates. The audit cannot estimate a
phonetic error rate from this coverage.

## Haiku impact

[Render](../src/main/kotlin/scrabble/phrases/providers/HaikuProvider.kt)
and [Vercel](../shared-api/src/domain.ts) use identical eligibility rules.
Count ordered ID tuples exhaustively. For each first five-syllable noun,
multiply the number of five-syllable nouns with a different base by the
number of four-syllable adjectives matching its singular gender and the
number of three-syllable present verbs. Sum over first nouns. Counts
include equivalent IDs, and do not measure unique sentences or draw
probabilities. Levels come from the rehearsal only.

| Levels | Noun 5 | Adj M/N 4 | Adj F 4 | Present 3 | Eligible tuples on either backend |
|---|---:|---:|---:|---:|---:|
| 1–2 | 3,421 | 2,092 | 2,901 | 747 | 22,776,742,563,300 |
| 1–5 | 10,384 | 5,787 | 7,846 | 1,821 | 1,398,384,719,019,999 |
| 4–5 | 5,273 | 2,585 | 3,507 | 728 | 64,597,472,791,488 |

The two fixes leave every pool unchanged. None of the four haiku roles
has comparable pronunciation evidence. Actual 5–7–5 remains unverified.

The offline `graphic_scenario` substitutes only unanimous full graphic
counts as a sensitivity check. Across 1–5, 250 masculine/neuter adjective
IDs enter and 98 leave, one feminine ID enters, four present IDs enter
and four leave. No noun crosses the threshold. Prioritize independent
phonetic evidence for articulated nouns and the 102 currently selected
adjective and verb IDs with graphic disagreements. No scenario value is
written back to the import.

## Reproduce

From the repository root with the pinned sources, original rehearsal CSV,
Python 3.11+ and JDK 25. Keep details in ignored build/.

```sh
set -e
scripts/loc/prepare.sh
python3 -B -m unittest discover scripts/loc
python3 -B scripts/loc/syllables.py > build/syllable-summary.json
wc -l build/syllable-roles.jsonl
shasum -a 256 build/syllable-{summary.json,roles.jsonl}
./gradlew test
scripts/rehearse-loc.sh --full
```

- Summary SHA-256 `02bb526d0b4954489c9150964c38d724d5a57d86bac9f851aed4fd22caf33b61`
- Private JSONL SHA-256 `e17872578244fa9b0dd5dffbbc8e4d3de495cbeac5d167f53b3b0ac73ba38e21`

CI exercises synthetic fixtures. Full replay needs the private inputs.
