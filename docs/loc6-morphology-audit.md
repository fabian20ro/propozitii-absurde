# LOC 6.0 morphology audit · 2026-12-26

This is an offline audit of commit 158094f against the local rehearsal.
It covers all 87,111 active IDs, 85,500 distinct spelling/POS/gender keys
and their imported paradigms. No assertion about live database rows,
historical IDs, classifier decisions or semantic correctness follows.

## Reproduce

From the repository root with Python 3.11+ and the pinned private inputs
in build/ (see [LOC preparation](loc.md)):

```sh
set -e
python3 -B -m unittest discover scripts/loc
python3 -B scripts/loc/audit.py > build/morphology-summary.json
wc -l build/morphology-ids.jsonl
shasum -a 256 build/morphology-summary.json build/morphology-ids.jsonl
```

Expected SHA-256 for the pinned rehearsal (UTF-8, LF, 87,111 detail lines)

- Summary `f129063d9ddb70fa3a21f57e1a31716d0f64193ead708d103f999f56ed7ac9db`
- Details `e1d0f68e284cd40c62c67dfec17e13ac991168c4d2be74a40a05a2a27ffc64bc`

CI exercises the audit on synthetic inputs. Full replay needs local files.

The driver checks SHA-256 for both LOC archives, the Dexonline dump,
import-loc.sql and the original loc6-rehearsal/rebus-source.csv. The latter
is an active six-column export without revision tokens. Preserve this
specific snapshot. Other rehearsals can have entirely different IDs.
No database, SQL execution or online lookup is involved. Keep the JSONL
private. Each row gives ID, base spelling, POS, gender, level, added flag,
exclusion, verdict and all matching paradigms with their exact candidates.
Use e.g. `jq -c 'select(.simple_indicative == "mismatch")' build/morphology-ids.jsonl`.

## Evidence

- Reconcile the raw LOC base ZIP with the inventory COPY block, including
  repeated entries. Require one form row per distinct in-scope nominal
  paradigm. Reproduce V6–V8 consensus on singular form and stored count,
  hyphen exclusion and exact active key membership. An ID is never assigned
  arbitrarily to one of several paradigms.
- The verifier shares the LOC line and SQL record parsers with the importer.
  It builds its own index from the same underlying sources. It tests
  consistency, not agreement with a second dictionary. Require exact
  stressed spelling, original class, model and restriction string on a
  non-stale Lexeme. Follow its ID to InflectedForm, excluding apocope and
  apheresis. Require the exact unaccented spelling (diacritics preserved)
  in the LOC 6.0 inflection ZIP. Pool equal candidates across matching
  lexemes. The sources cannot disambiguate senses.
- No suffix inference, folding, frequency, class substitution, manually
  supplied MF forms or winner selection among alternatives. Missing exact
  witnesses include legitimate canonical mappings used by the importer.
  A different restriction string alone cannot prove a wrong inflection.
  See [LOC flags](https://wiki.dexonline.ro/wiki/Preciz%C4%83ri_privind_LOC).
- [Slot numbers](../scripts/loc/audit.py) come from the pinned Inflection
  table. For nouns, check the base used as definition head separately from
  the articulated singular. For adjectives, check the masculine/neuter
  base and feminine singular. Keep both plural slots in the private evidence.
  They do not affect singular eligibility. I9 uses invariant slot 84.
  An attested nominal verdict requires unique matching evidence in both
  singular roles across all paradigms. Restricted means at least one role
  encounters a LOC prohibition. An unverified verdict is inconclusive.

## Findings by active ID

| Role | Eligible | Exact and unique | Restricted | Inconclusive |
|---|---:|---:|---:|---:|
| Noun as bare head | 55,755 | 53,292 | 4 | 2,459 |
| Articulated noun | 55,755 | 53,304 | 0 | 2,451 |
| Masculine/neuter adjective | 20,451 | 20,189 | 0 | 262 |
| Feminine adjective | 20,451 | 20,189 | 0 | 262 |

No eligible nominal role showed a direct contradiction from a different
set of exact candidate spellings. Four noun IDs have the A flag, allowing
only articulated forms. Inspect definition heads separately, since the head
is displayed as a dictionary label. A restriction on the bare role does
not invalidate the articulated slot.

Of the 2,978 excluded IDs, one is hyphenated, 2,932 lack a singular form
or count on at least one paradigm, and 45 have conflicting form/count pairs.
Within the exclusions, 236 have only forbidden singular slots and 24 have
multiple candidates for an unfilled slot. Details can include multiple
reasons on one ID. For frățică, M84 S, the exact base is attested. No
accepted candidate survives for slot 5. The generator excludes the ID.
This does not establish a replacement spelling.

Among eligible IDs across all POS, 2,328 have an unmatched paradigm with
a different restriction, 521 with a different class and 66 without a
matching marked spelling and model. These diagnostic comparisons never
supply forms. They overlap the role counts above.

## Predicates

Both backend implementations use the base verb unchanged. Compare it
with the third-person singular indicative. Present is a separate diagnostic.
Neither backend currently declares a uniform tense.

| Present evidence | IDs |
|---|---:|
| Unique match for every paradigm | 302 |
| Candidates exist but differ across all paradigms | 7,404 |
| Mixed evidence by paradigm | 32 |
| Restricted to past tenses | 2 |
| Inconclusive | 187 |

Six of the 32 mixed IDs have some present support. Across the four simple
indicative tenses, 7,703 of 7,927 verb IDs have a common matching tense on
every paradigm. Counts by tense can overlap. Present (56) covers 302,
imperfect (68) 4,378, simple perfect (74) 3,024 and pluperfect (80) zero.
For example, merge matches present, cânta matches imperfect and fugi
matches simple perfect. A further 32 have partial support and 188 have
insufficient evidence. For **four IDs** every checked slot has candidates
and none contains the displayed base. These are fi, prești, răsști and ști.
No form is selected automatically.

## Recommended follow-up

1. Decide the intended predicate tense per template before changing selection.
   Prioritize the four fully contradicted predicates and the 32 partial cases.
   Validate both backends with the same fixtures, including syllables, rhyme
   and prefix constraints on the actual displayed forms.
2. Review the four restricted definition heads. Inspect the class and restriction
   differences against source metadata before expanding any accepted mapping.
3. Keep unresolved paradigms out of generation. Sense, transitivity, required
   reflexive markers, naturalness and phonetic syllabification require evidence
   beyond this slot audit. No production behavior changes in this audit.
