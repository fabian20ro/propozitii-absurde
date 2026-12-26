# LOC 6.0 sentence trial · 2026-12-26

Keep the current policy. Nemotron remains experimental. At 1–2 it expands
the available noun pool from 5,352 to 6,738. Among its generated lexical
slots, 4,441/37,952 (Render) and 4,612/38,188 (Vercel) have baseline level 4.
That measures disagreement with a scale that includes fallback values.
It cannot establish how familiar the words are to readers.

## Replay

From the repository root with the private classifier rehearsal and the pinned
[LOC preparation](loc.md) already present, run the following offline.
Use CPython 3.15.3 for identical random draws and numerical output.

```sh
set -e
D="$HOME/git/word-rarity-classifier/build/loc6-work/build/rebus-handoff"
(cd "$D" && shasum -a 256 -c SHA256SUMS)
shasum -a 256 -c scripts/loc/outputs.sha256
python3 -B -m unittest discover scripts/loc
python3 -B scripts/loc/benchmark.py "$D" > build/loc6-metrics.json
shasum -a 256 build/loc6-metrics.json
```

Expected aggregate JSON SHA-256
`4a0223c25d524c878215819c584da57d45d73e59d28e6b40ecd2bb3b0ed4455d`.
The [runner](../scripts/loc/benchmark.py) pins SHA256SUMS and the adjacent
rehearsal/inventory.csv by digest and verifies all nine files. It reads
build/import-loc.sql as tabular data only. Keep the inputs private.

The classifier's LOC6.md describes a rehearsal based on 2204d72 with local
revision tokens. All three source.csv files match the 87,111 active IDs,
including 9,641 additions, by spelling, POS, gender and added flag. The
228 inactive IDs are excluded. Migration keeps historical levels and starts
additions at 4. Baseline applies wordfreq with fallback 4. Nemotron changes
only cohort scores. Compared with baseline, 3,464 added IDs differ, including
1,689 by at least two levels. There are also 61,045 existing active 4s.

Our separate local rehearsal shares the same multiset of spelling/POS/gender
but zero IDs with this snapshot. All scores follow classifier IDs. Only
morphology joins by the exact V7 key. Across 85,500 distinct keys there are
zero unmatched active IDs. V6 requires unanimous non-null singular and
syllable count per spelling and gender. V8 excludes one hyphenated row and
2,977 unresolved rows, leaving 84,133 eligible IDs. Crossword words.json
would discard conflicts and collapse IDs. No rehearsal revision transfers
to production.

## Eligible IDs

| Scale | POS | 1 | 2 | 3 | 4 | 5 |
|---|---|---:|---:|---:|---:|---:|
| migration | N | 517 | 4415 | 3439 | 46189 | 1195 |
| migration | A | 306 | 2154 | 1578 | 16212 | 201 |
| migration | V | 133 | 1177 | 635 | 5826 | 156 |
| baseline | N | 565 | 4787 | 3698 | 45510 | 1195 |
| baseline | A | 313 | 2243 | 1656 | 16038 | 201 |
| baseline | V | 134 | 1183 | 640 | 5814 | 156 |
| nemotron | N | 732 | 6006 | 4436 | 43269 | 1312 |
| nemotron | A | 321 | 2371 | 1796 | 15701 | 262 |
| nemotron | V | 138 | 1191 | 655 | 5787 | 156 |

## Selection and coverage

[Simulation](../scripts/loc/simulation.py) follows Render's WordRepository,
PhraseResource and providers and Vercel's shared-api/src/domain.ts at
94b6ff4. Seeds 41–1040 per template and range, reset per template/seed
across variants. Each ID has equal weight within a draw. Reuse excludes
the same spelling within POS. Haiku uses displayed 5 / 4+3 / 5 counts.
Mirror chooses two verb rhyme groups with two or more rows each for ABBA.
Duplicate spellings can exhaust the second draw. Tautogram requires two
distinct nouns, all POS and a shared two-letter prefix after inflection.

Render gets two attempts and cached valid prefixes for lower bound 1,
otherwise a five-noun sample. Vercel gets one attempt and a contiguous
five-noun window, scanning matches in pages of 1,000. Its minimalist adds
1,000 trials. Each Render row has 6,000 trials and each Vercel row 7,000.
The simulator uses ID order for unordered queries and a common semantic
slot order for concurrent draws. It models constraints, excluding network
timeouts, cache staleness, decorators and actual SQL ordering. Vercel's
window results in particular may vary with row order.

Failures are final mirror verb / tautogram prefix misses. Slots count selected
lexical tokens, excluding punctuation and fixed connectors. Added counts
cohort tokens. L4/L5 use the frozen baseline. Diversity sums distinct base
spellings within each template. Repeats count displayed lexical sequences
after their first occurrence within a template. Compare variants within rows
of the same backend and interval.

| Backend and range | Scale | Success | % | Failures | Slots | Added | L4 / L5 | Diversity | Repeats |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| render 1-2 | migration | 5997 | 99.95 | 3 / 0 | 37964 | 0 | 0 / 0 | 21243 | 39 |
| render 1-2 | baseline | 5998 | 99.97 | 2 / 0 | 37976 | 1939 | 0 / 0 | 21386 | 29 |
| render 1-2 | nemotron | 5996 | 99.93 | 4 / 0 | 37952 | 6045 | 4441 / 0 | 22682 | 22 |
| render 1-5 | migration | 5998 | 99.97 | 2 / 0 | 37976 | 3435 | 30018 / 677 | 33706 | 7 |
| render 1-5 | baseline | 5998 | 99.97 | 2 / 0 | 37976 | 3435 | 30018 / 677 | 33706 | 7 |
| render 1-5 | nemotron | 5998 | 99.97 | 2 / 0 | 37976 | 3435 | 30018 / 677 | 33706 | 7 |
| render 4-5 | migration | 5999 | 99.98 | 1 / 0 | 37988 | 4005 | 36813 / 776 | 33504 | 0 |
| render 4-5 | baseline | 5999 | 99.98 | 1 / 0 | 37988 | 3697 | 37237 / 751 | 33437 | 0 |
| render 4-5 | nemotron | 5999 | 99.98 | 1 / 0 | 37988 | 2752 | 37156 / 768 | 33404 | 0 |
| vercel 1-2 | migration | 6921 | 98.87 | 52 / 27 | 38268 | 0 | 0 / 0 | 22517 | 102 |
| vercel 1-2 | baseline | 6927 | 98.96 | 52 / 21 | 38292 | 2015 | 0 / 0 | 22679 | 96 |
| vercel 1-2 | nemotron | 6919 | 98.84 | 61 / 20 | 38188 | 6288 | 4612 / 0 | 23897 | 81 |
| vercel 1-5 | migration | 6967 | 99.53 | 28 / 5 | 38644 | 3592 | 30496 / 692 | 34924 | 12 |
| vercel 1-5 | baseline | 6967 | 99.53 | 28 / 5 | 38644 | 3592 | 30496 / 692 | 34924 | 12 |
| vercel 1-5 | nemotron | 6967 | 99.53 | 28 / 5 | 38644 | 3592 | 30496 / 692 | 34924 | 12 |
| vercel 4-5 | migration | 6964 | 99.49 | 29 / 7 | 38624 | 4098 | 37433 / 785 | 34213 | 14 |
| vercel 4-5 | baseline | 6966 | 99.51 | 29 / 5 | 38632 | 3792 | 37866 / 766 | 34182 | 14 |
| vercel 4-5 | nemotron | 6961 | 99.44 | 29 / 10 | 38612 | 2852 | 37750 / 794 | 34137 | 15 |

At 1–5 all variants select identical IDs for the same seeds. At 4–5,
baseline level 4 dominates even when level 5 is eligible. At 1–2 Nemotron
increases within-template diversity but offers no clear success gain.

## Paired effects at 1–2

Each entry gives mean difference from baseline and approximate 95% interval
(mean ± 1.96 sample standard errors of paired differences over seeds).
Fixed rescoring holds successful baseline sentences constant and changes
the scale. Regeneration changes the selection and measures both sentences
on baseline, using only joint successes (last column). Scores average the
ordinal levels per sentence, giving each slot equal weight. Success deltas
use all 1,000 pairs including failures, on a 0–1 scale. Intervals describe
simulation variation only. Rare or zero events give unreliable normal
intervals. There is no correction for multiple comparisons.

| Backend and type | Scale | Fixed | Regenerated | Success delta | Joint |
|---|---|---:|---:|---:|---:|
| render haiku | migration | +0.152 [+0.136, +0.168] | +0.004 [-0.006, +0.013] | +0.000 [+0.000, +0.000] | 1000 |
| render haiku | nemotron | +0.024 [+0.017, +0.032] | +0.398 [+0.374, +0.422] | +0.000 [+0.000, +0.000] | 1000 |
| render comparison | migration | +0.139 [+0.120, +0.158] | -0.000 [-0.006, +0.006] | +0.000 [+0.000, +0.000] | 1000 |
| render comparison | nemotron | +0.028 [+0.019, +0.038] | +0.326 [+0.298, +0.354] | +0.000 [+0.000, +0.000] | 1000 |
| render mirror | migration | +0.082 [+0.075, +0.089] | -0.001 [-0.004, +0.002] | -0.001 [-0.003, +0.001] | 997 |
| render mirror | nemotron | +0.016 [+0.013, +0.020] | +0.198 [+0.186, +0.210] | -0.002 [-0.007, +0.003] | 994 |
| render tautogram | migration | +0.104 [+0.090, +0.118] | -0.004 [-0.019, +0.010] | +0.000 [+0.000, +0.000] | 1000 |
| render tautogram | nemotron | +0.013 [+0.007, +0.019] | +0.255 [+0.231, +0.279] | +0.000 [+0.000, +0.000] | 1000 |
| vercel tautogram | migration | +0.115 [+0.100, +0.130] | -0.000 [-0.007, +0.006] | -0.006 [-0.011, -0.001] | 973 |
| vercel tautogram | nemotron | +0.016 [+0.010, +0.023] | +0.275 [+0.252, +0.299] | +0.001 [-0.006, +0.008] | 974 |
| vercel minimalist | migration | +0.185 [+0.147, +0.223] | +0.002 [-0.006, +0.010] | +0.000 [+0.000, +0.000] | 1000 |
| vercel minimalist | nemotron | +0.026 [+0.010, +0.042] | +0.455 [+0.401, +0.509] | +0.000 [+0.000, +0.000] | 1000 |
| vercel mirror | migration | +0.082 [+0.075, +0.089] | -0.002 [-0.005, +0.001] | +0.000 [+0.000, +0.000] | 948 |
| vercel mirror | nemotron | +0.017 [+0.013, +0.020] | +0.198 [+0.185, +0.211] | -0.009 [-0.029, +0.011] | 889 |

The full JSON includes all types and ranges, pair counts, missing estimates
as null, retries via attempts, distinct IDs, levels and failure reasons.
Haiku illustrates why the two comparisons matter. Nemotron moves the same
Render sentences by +0.024 but changes the selected vocabulary by +0.398
on baseline. The latter is a much larger shift.

Across all runs Render selected 143,928 articulated slots and 107,928
adjectives (62,110 feminine). Vercel selected 151,446 and 106,551 (61,436
feminine). A separate slot check against the governing noun and stored
forms found zero inconsistencies in either simulation. This checks internal
agreement with the source, including neuter singular using the base form.
It cannot validate the source, verb use, sense, phonetics or naturalness.
Before changing scores, blind-review paired outputs stratified by template,
range and cohort, especially baseline 4 → experimental 1–2. Rate familiarity,
grammaticality and naturalness separately.
