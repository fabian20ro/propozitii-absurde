# Singular nouns and adjectives · LOC 6.0 · 2026-12-27

## Decision

Use `generation_heads` (V10) only for the first noun before the colon
in a definition. Both generators draw by live rarity and return the usual
unsatisfied result when the range has no head. The subject and object
still use articulated forms from `generation_words`.

Start from eligible noun IDs. Reject a bare singular if any imported
paradigm of that exact spelling and gender requires an article (A) or
plural (P) under the [LOC rules](https://wiki.dexonline.ro/wiki/Preciz%C4%83ri_privind_LOC).
The inventory cannot assign an ID to just one of several paradigms.
Four IDs have A, including masculine *con*. Neuter *con* remains available.
P already prevents a resolved singular. No runtime dictionary lookup,
spelling blacklist, suffix rules or changes to scores and verb selection.
See [rollout](loc.md) before merging.

## Reproduce

Use the [original rehearsal and checksums](loc6-morphology-audit.md)
with the current pinned V9 import. No connection to production.

```sh
set -e
python3 -B -m unittest discover scripts/loc
python3 -B scripts/loc/nominals.py > build/nominal-summary.json
wc -l build/nominal-ids.jsonl
shasum -a 256 build/nominal-summary.json build/nominal-ids.jsonl
scripts/rehearse-loc.sh --full
./gradlew test
npm run lint
```

- Summary SHA-256 `3d3eee96c7d1d18031ea97361d3cbee548b76cce9f5e200d9c1578c9a8d4f199`
- Private JSONL SHA-256 `6bc85947f1f4d91d74477951ee49b3408238785d373aa06321757edd9e5c3b6b`

79,184 nominal IDs, one row per rehearsal ID. Do not transfer IDs to
another snapshot. The private checks list LOC keys, slots, imported values,
inflected counts, blocked keys and qualifying spellings with Dexonline
Lexeme IDs. Distinct IDs can share evidence. Verbs are outside this audit.

## Evidence and impact

Reuse the original exact slot audit and its source checks. For diagnosis,
also group by stressed lemma, full model and importer class (only IL/F
and PT/A share a class). Preserve diacritics. Ignore a witness when its
flags are unknown or disallow that slot. A unique matching spelling across
the remaining forms is exact only with a witness on the full key.
Related support records which fields differ across contributing keys.
It cannot establish identity or justify expanding eligibility.

| Role before V10 | Exact | Other flags | Other class | Remaining | Total |
|---|---:|---:|---:|---:|---:|
| Definition head | 53,292 | 2,230 | 208 | 25 | 55,755 |
| Articulated noun | 53,304 | 2,238 | 208 | 5 | 55,755 |
| Masculine/neuter adjective | 20,189 | 34 | 227 | 1 | 20,451 |
| Feminine adjective | 20,189 | 34 | 227 | 1 | 20,451 |

Across both roles per ID, 73,481 are exact and 2,699 have only related
support in both roles. Of the remaining 26 IDs, four have explicit LOC
restrictions. The other 22 stay unchanged pending independent evidence.

- Eight heads have a paradigm whose Dexonline witnesses all block the slot.
  Six lack an accepted slot. Two have alternatives (*stea/steauă*, *zi/ziuă*).
  Multiple candidates do not prove that the displayed variant is wrong.
- Five noun IDs span four MF paradigms without matching family evidence.
  The importer's explicit mappings cannot independently verify themselves.
- One adjective has a witness with an unrecognised flag (Y). Both roles
  remain unverified. Resolve that flag from source metadata before accepting it.

Among 2,978 excluded IDs, one is hyphenated. 2,932 lack an imported
singular on at least one paradigm. All 45 conflicts involve different
spellings (18 nouns and 27 adjectives). None is solely a syllable count
conflict. Keep all excluded. The summary joins non-exact statuses with
`+` across paradigms, giving conflicting imported spellings priority.
`eligible_pairs` lists head/definite or masculine-neuter/feminine in order.
These counts measure available IDs, not sentence frequency or naturalness.
