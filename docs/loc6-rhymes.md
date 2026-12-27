# Mirror ending audit · LOC 6.0 · 2026-12-27

## What Mirror guarantees

[Render](../src/main/kotlin/scrabble/phrases/providers/MirrorProvider.kt)
and [Vercel](../shared-api/src/domain.ts) end each line with a different
third-person singular imperfect verb. Both enforce ABBA on the final
three letters of the displayed forms, using the whole word if shorter.
The last two letters of A must differ from those of B. Both backends
pick A from all eligible groups, then B from all compatible groups.
If no compatible pair exists, Mirror returns the usual placeholder.
For example, *citea / cânta / planta / bătea* has keys *tea / nta / nta / tea*.
All four Lexeme-linked InflectedForm records mark the final *a* for stress.

[Rhyme concerns sound](https://dexonline.ro/intrare/rim%C4%83/48923).
The audit can compare the exact text starting at the marked vowel.
It cannot turn spelling into phonetic evidence. Of 7,403 distinct
imperfect spellings, 7,402 have the same marked ending *a*. The one
exception is *iniția*, recorded as `iniț'ia` in the pinned dump (Lexeme
28278, InflectedForm 8928327). Preserve the source mark as observed.
One spelling cannot supply a second pair. **No rarity range permits two
distinct matching endings from the stress mark under the current policy.**

The three-letter check itself passed for all 14,816 available ID-tense
rows. The combined rule reuses these keys, the same tense and rarity scores. Distih ends each line with an
adjective and has no enforced rhyme. Other templates do not select by rhyme.

## Reproduce

Use the [original private rehearsal](loc6-morphology-audit.md), the
[post-syllable import](loc6-syllables.md) and Python 3.11+. From the repo root:

```sh
set -e
python3 -B -m unittest discover scripts/loc
python3 -B scripts/loc/rhymes.py > build/rhyme-summary.json
wc -l build/rhyme-verbs.jsonl
shasum -a 256 build/rhyme-summary.json build/rhyme-verbs.jsonl
```

- Aggregate SHA-256 `fb25768eafc6c63ef77d023b6db8e579658958905074e1b6207efab50d103bd4`
- Private JSONL SHA-256 `2c2bc1e9fdbb20c32d3c42c3c0a45015f41efaf6f25a7f9879edd2d37a3eb61d`

The CLI verifies source, import and snapshot hashes before reading COPY
records as data. Keep per-ID evidence under build/. No database required.
CI uses synthetic fixtures.

## Evidence

Require the original marked lemma, class, full model and restrictions on
a non-stale Dexonline Lexeme. Use InflectedForm slots 56 and 68, excluding
apocope and apheresis. Require LOC spelling membership and agreement with
the imported surface. Missing witnesses, absent or multiple stress marks
and conflicting marked endings remain unresolved. Keep diacritics.
A nonempty Lexeme pronunciation counts only as an annotation on an
identical marked form. It can be partial or use a different transcription.
InflectedForm has no independent phonetic transcription.

| Tense | IDs | Unanimous stress | Conflicting | Same marked form with pronunciation annotation |
|---|---:|---:|---:|---:|
| Imperfect | 7,704 | 7,704 | 0 | 20 |
| Present | 7,112 | 7,110 | 2 | 0 |

Present *constă* and *încumete* each have multiple stress positions.
No pronunciation is guessed for them. The 20 annotations cannot validate
the phonetic scheme of the imperfect pool.

## Exact counts

Use each rehearsal ID's rarity before collapsing duplicate spellings.
[Render](../src/main/kotlin/scrabble/phrases/repository/WordRepository.kt)
uses distinct words per key, cached for ranges starting at 1. Vercel
accumulates sets across pages ordered by ID. With stable data and fresh
caches these rules yield the same sets. At 4–5 one group would qualify
by row count alone and is correctly excluded.

The audit retains the original three-letter baseline for comparison.
For each key with n distinct words let p = n(n−1)/2. Two different keys
fill ordered A and B pairs, with two orders per pair. This gives
4 × ((Σp)² − Σp²) ordered verb quadruples. Counts exclude noun and
adjective choices and are independent of sampling frequency.

| Levels | Imperfect spellings | Usable keys | Unordered pairs | ABBA by key | Two distinct marked endings |
|---|---:|---:|---:|---:|---:|
| 1–2 | 3,007 | 170 | 110,407 | 42,822,208,752 | 0 |
| 1–5 | 7,403 | 211 | 684,268 | 1,631,772,296,088 | 0 |
| 4–5 | 3,052 | 164 | 119,909 | 49,431,699,776 | 0 |

All 15 inclusive ranges are in the summary. At levels 1–5, 684,258
within-key pairs agree from the stress mark. A further 26,706,843 pairs
share a marked ending across different keys. The quadruple partition is
exhaustive. First set aside any unresolved spelling (including disagreement
between IDs). Then count pairs differing within A or B as `split`
(54,737,040 quadruples). Of those left, `collapsed` means both pairs have
the same marked ending (1,631,717,559,048). The rest are `distinct` (0).

## Two letters or the final syllable?

For a stronger written contrast, keep the three-letter match inside each
pair and also require A and B to differ on the last two letters.
The old *citea / vedea / cădea / bătea* qualifies by *tea / dea* but
all four end in *ea*. The combined rule rejects it and retains
*citea / cânta / planta / bătea*. The table measures the combined rule against the original baseline.

| Levels | Two-letter groups | Combined-rule quadruples | Retained | Forms with a known graphic ending | Graphic groups |
|---|---:|---:|---:|---:|---:|
| 1–2 | 21 | 36,306,235,328 | 84.78% | 188 | 25 |
| 1–5 | 21 | 1,400,128,198,360 | 85.80% | 483 | 32 |
| 4–5 | 21 | 43,264,107,424 | 87.52% | 194 | 22 |

The combined rule retains 83.64% to 88.20% of possible ordered verb
quadruples across the 15 ranges. In the JSON this is
`current_by_two_letters.distinct / current_by_two_letters.total`.
Here `current` names the original three-letter baseline in the audit.
This ratio does not predict the generator's draw frequency.

Using **only** two letters (`two_letters`) merges groups, allowing
4,154,757 pairs at 1–5 instead of 684,268. It loses the within-pair
three-letter match. Both policies still face the same stress limitation.

For `graphic_final` and `pronounced_final`, require the identical marked
lemma and [complete segmentations](loc6-syllables.md) on every matching
witness. All alternatives must agree on the final segment. Reject the
whole spelling within a range if even one eligible ID lacks that evidence
or disagrees. At 1–5 the graphic scenario covers 483 of 7,403 spellings
and yields 11,453 pairs. No imperfect spelling qualifies for the
pronunciation scenario. A phonetic final-syllable guarantee would leave
Mirror empty under this evidence standard.

## Decision for a future experiment

The offline `present_scenario` changes only the verb tense for comparison.
At 1–5 it yields 136 usable three-letter keys and 239 marked endings
with at least two spellings each. For example, *plânge / cântă / încântă /
strânge* has marked endings *ânge / ântă / ântă / ânge*. Across all ranges
there are candidates with two distinct internally matching marked endings.
Present alone still permits 1,663,756,244,736 split quadruples at 1–5.
Before changing Mirror, evaluate both the tense and the sound of the
endings with independently verified pronunciation data.
