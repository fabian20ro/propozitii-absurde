# LOC 6.0 verb forms

## Offline replay

From the repository root with Python 3.11+ and the three private files in
[the input manifest](../scripts/loc/sources.sha256) already in build/:

```sh
set -e
python3 -B -m unittest discover scripts/loc
python3 -B scripts/loc/verbs.py > build/loc-verbs-summary.json
shasum -a 256 build/loc-verbs.jsonl build/loc-verbs-summary.json
```

The command verifies all three hashes before reading the archives. It
requires neither a database nor a rehearsal export. It never executes SQL.
Keep both files in the ignored build directory. Reference SHA-256 (UTF-8, LF)

- Details `38db629b55af294c0784488e1b25e0118c8d66e0a6c4a11598d4e08359eb74b9`
- Summary `62cf654b63749f7753c48c0734108c58f27f24da536527dcc9680289883bdae0`

## Evidence

One JSONL row per exact verb spelling, retaining diacritics. Each paradigm
key consists of the stressed lemma, original V or VT class, full model
and restriction string. Reuse the [audit](loc6-morphology-audit.md) join
to non-stale Dexonline Lexeme records and InflectedForm by lexeme ID.
Exclude apheresis and apocope. Require membership in LOC 6.0 inflections.
For each paradigm, witnesses maps slot and candidate spelling to the sorted
Dexonline Lexeme IDs supporting that candidate. These IDs belong to the
dictionary snapshot. Never use them as application word IDs.

Only indicative third-person singular is considered. Slot 56 is present,
68 imperfect. [LOC restrictions](https://wiki.dexonline.ro/wiki/Preciz%C4%83ri_privind_LOC)
I and U allow third-person singular. T excludes present and P excludes both.
V and VT are both retained. There are no semantic or transitivity filters.

Each tense has its own candidates and status. A unique spelling gives ok,
multiple spellings give ambiguous, no exact lexeme gives no_lexeme and no
accepted form on that lexeme gives no_slot. Restrictions take precedence.
The top-level unanimous field for each tense contains the common form only
when every paradigm supplies one identical spelling. Otherwise it is null
and issues lists all blockers, including conflict between unique forms.
No infinitive fallback or ranking occurs. An attested form can equal the
lemma. Spelling agreement cannot establish a particular word sense.

Examples from the pinned files

| Lemma | Present | Imperfect | Observation |
|---|---|---|---|
| merge | merge | mergea | Attested present equals lemma |
| fugi | fuge | fugea | Both slots differ from lemma |
| cânta | cântă | cânta | Attested imperfect equals lemma |
| ști | știe | știa | Both slots differ from lemma |
| fi | — | era | Multiple present candidates |
| mânca | — | mânca | Multiple present candidates |
| avea | — | — | Auxiliary paradigm has multiple present forms and no accepted imperfect |
| inventa | — | inventa | Models 3 and 201 disagree only in present |

## Coverage

| Unit | Total | Unique present | Unique imperfect |
|---|---:|---:|---:|
| LOC verb paradigms | 7,927 | 7,669 | 7,719 |
| Verb spellings with agreement across paradigms | 7,628 | 7,107 | 7,425 |
| Active verb IDs in the separate #18 rehearsal | 7,927 | 7,112 | 7,704 |

The rehearsal counts follow from matching verb spelling on each active
verb ID, preserving multiplicity. The equal totals for IDs and paradigms
do not establish a one-to-one mapping. The offline artifact has no
application IDs or scores. Of the 7,628 spellings, 7,103 have both forms,
322 only imperfect, 4 only present and 199 neither.

| Blockers per spelling | Present | Imperfect |
|---|---:|---:|
| Different unique forms | 270 | 0 |
| Missing exact lexeme | 183 | 184 |
| Ambiguous | 52 | 2 |
| Missing slot | 14 | 16 |
| Forbidden | 2 | 0 |
| Ambiguous and missing slot on different paradigms | 0 | 1 |

The categories are disjoint. The command produces evidence for later
analysis. It does not update the import, choose a tense for a template,
change rarity, compute syllables or change production behavior.

## Offline metadata for displayed verbs

After the replay above, run with JDK 25 and cached Gradle dependencies

```sh
./gradlew --offline prepareVerbMetadata
shasum -a 256 build/loc-verb-metadata.jsonl
```

Expected SHA-256 `fdd251592237d5b7d2d7c5e287e33767129be72c22cb749721dd6355d6ddccc5`.
The task checks the details digest above before parsing. It replaces the
private report atomically after processing all rows, preserving source order.
Join to the evidence by exact `word` including diacritics. Each of `present`
and `imperfect` is null when unavailable, otherwise it contains

- `form` — the unanimous spelling for that tense
- `syllables` — the existing Kotlin Verb estimate
- `rhyme` — the final three characters or the entire shorter form
- `prefix` — the first two characters

For example, cădea gives prefix ca for cade and că for cădea.
Abandona has four estimated syllables and abandonează has five.
These are generator constraints. Syllable counts and rhyme keys still need
linguistic evaluation. The task adds no morphology rules or runtime changes.

Across 7,628 spellings, compared with lemma metadata from the pinned
`build/import-loc.sql` (V rows grouped by exact spelling, no SQL execution),
the counts below exclude null slots and can overlap across columns.

| Tense | Available | Changed syllables | Changed rhyme | Changed prefix |
|---|---:|---:|---:|---:|
| Present | 7,107 | 5,744 | 6,806 | 58 |
| Imperfect | 7,425 | 842 | 3,185 | 7 |
