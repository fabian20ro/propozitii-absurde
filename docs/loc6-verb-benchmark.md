# LOC 6.0 verb tense trial

Keep both tenses available for evaluation. Start human review with mixed
and all-imperfect. They tie on total successes in each range on each backend.
All-imperfect retains more distinct verb forms. Mixed gives definitions
a present-tense reading. Prefer imperfect for Mirror in either case.

## Replay

From the repository root with CPython 3.15.3, the private
[classifier rehearsal](loc6-benchmark.md) and [verb metadata](loc6-verbs.md)
already prepared, run offline

```sh
set -e
D="$HOME/git/word-rarity-classifier/build/loc6-work/build/rebus-handoff"
(cd "$D" && shasum -a 256 -c SHA256SUMS)
shasum -a 256 -c scripts/loc/outputs.sha256
python3 -B -m unittest discover scripts/loc
python3 -B scripts/loc/verb_benchmark.py "$D" > build/verb-metrics.json
shasum -a 256 build/verb-{metrics,examples}.json
```

- Metrics `bc980dcaf1bcce477a14666cc03afa2cfd7365cab7c150e2327b41cb06826c1c`
- Private examples `674e46055aebe9845c60c06d46c35640855b43367a45478f7d36c3e46c7acaac`

The runner checks the pinned snapshots and exact spelling inventory.
Only baseline rarity is used, by classifier ID. Of 84,133 eligible IDs,
7,927 are verbs. Each retains its weight and rarity even when multiple
IDs surface identically. Missing consensus removes only that tense.
No fallback or filtering by meaning, transitivity or reflexivity.

| Pool | IDs by level 1 / 2 / 3 / 4 / 5 | Distinct surfaces |
|---|---|---:|
| Current lemma | 134 / 1183 / 640 / 5814 / 156 | 7628 |
| Present | 121 / 1079 / 580 / 5183 / 149 | 7099 |
| Imperfect | 123 / 1160 / 629 / 5642 / 150 | 7403 |

## Paired results

[Existing simulator](loc6-benchmark.md#selection-and-coverage), seeds
41–1040 per template and range. Render allows two attempts, Vercel one.
Every current cell reproduced the previous baseline. Mixed reuses present
for definition, haiku and tautogram and imperfect for distih and mirror.
Comparison and Vercel minimalist are unchanged controls.
Verb exclusion, prefix and diversity use displayed spelling.

Each row covers 6,000 requests on Render or 7,000 on Vercel. Gains and
losses count seeds that changed outcome versus current. Failure columns
show mirror verb exhaustion and missing tautogram prefix. Diversity sums
distinct displayed verbs within each template. Repeats count repeated
lexical sequences within templates, including controls.

| Backend | Levels | Policy | Success | Gain / loss | Mirror / prefix failures | Diversity | Repeats |
|---|---|---|---:|---:|---:|---:|---:|
| render | 1-2 | current | 5998 | 0 / 0 | 2 / 0 | 3672 | 29 |
| render | 1-2 | present | 5999 | 2 / 1 | 1 / 0 | 3102 | 33 |
| render | 1-2 | imperfect | 6000 | 2 / 0 | 0 / 0 | 3578 | 29 |
| render | 1-2 | mixed | 6000 | 2 / 0 | 0 / 0 | 3539 | 33 |
| render | 1-5 | current | 5998 | 0 / 0 | 2 / 0 | 6576 | 7 |
| render | 1-5 | present | 6000 | 2 / 0 | 0 / 0 | 5255 | 5 |
| render | 1-5 | imperfect | 6000 | 2 / 0 | 0 / 0 | 6246 | 7 |
| render | 1-5 | mixed | 6000 | 2 / 0 | 0 / 0 | 6155 | 5 |
| render | 4-5 | current | 5999 | 0 / 0 | 1 / 0 | 6358 | 0 |
| render | 4-5 | present | 6000 | 1 / 0 | 0 / 0 | 4821 | 0 |
| render | 4-5 | imperfect | 6000 | 1 / 0 | 0 / 0 | 6007 | 0 |
| render | 4-5 | mixed | 6000 | 1 / 0 | 0 / 0 | 5824 | 0 |
| vercel | 1-2 | current | 6927 | 0 / 0 | 52 / 21 | 3760 | 96 |
| vercel | 1-2 | present | 6934 | 50 / 43 | 44 / 22 | 3188 | 96 |
| vercel | 1-2 | imperfect | 6962 | 52 / 17 | 16 / 22 | 3673 | 96 |
| vercel | 1-2 | mixed | 6962 | 52 / 17 | 16 / 22 | 3626 | 96 |
| vercel | 1-5 | current | 6967 | 0 / 0 | 28 / 5 | 6707 | 12 |
| vercel | 1-5 | present | 6980 | 28 / 15 | 15 / 5 | 5410 | 12 |
| vercel | 1-5 | imperfect | 6995 | 28 / 0 | 0 / 5 | 6421 | 12 |
| vercel | 1-5 | mixed | 6995 | 28 / 0 | 0 / 5 | 6318 | 12 |
| vercel | 4-5 | current | 6966 | 0 / 0 | 29 / 5 | 6324 | 14 |
| vercel | 4-5 | present | 6973 | 29 / 22 | 22 / 5 | 4823 | 14 |
| vercel | 4-5 | imperfect | 6987 | 29 / 8 | 8 / 5 | 5994 | 14 |
| vercel | 4-5 | mixed | 6987 | 29 / 8 | 8 / 5 | 5819 | 14 |

## Interpretation

On Vercel, mixed increases Mirror success by 3.6 percentage points at
1–2 (approximate paired 95% interval 2.0 to 5.2), 2.8 at 1–5 (1.8 to 3.8)
and 2.1 at 4–5 (0.9 to 3.3). Render gains only one or two Mirror successes
per thousand, with all three intervals crossing zero. At 1–2 Vercel loses
one tautogram success overall. At 1–5 the distinct Mirror verb counts for
current / present / imperfect are 2303 / 1088 / 1986 on Render and
2268 / 1080 / 1986 on Vercel. Present alone narrows the sampled vocabulary
particularly strongly in this template.

Per-cell JSON includes final failures, attempts, level 4 and 5 tokens,
agreement, and paired success deltas (fractions, normal intervals across
seeds). Regenerated rarity differences use jointly successful draws.
Fixed rescoring is zero wherever defined because the scale is frozen.
Intervals describe simulator sampling only. Shared seeds, overlapping
ranges and reused mixed cells preclude pooling as independent samples.

Zero detected violations of displayed ABBA endings, 5/7/5 counts, two-letter
prefixes or simulated agreement. Counts use the existing syllable estimator
and rhyme is a three-character suffix. The simulation omits query ordering,
network and cache effects. It cannot certify pronunciation, human preference
or comic effect. Review the paired lexical slots for seed 41 in the private
examples file (empty slots indicate failure). These illustrate regenerated
selections, so the surrounding words can also change.
