# LOC morphology · 2026-12-26

## Sources and license

[Dexonline Scrabble](https://dexonline.ro/scrabble) lists LOC 5.0 (2011-01-24)
as the official edition. The local 79,960-line file matches the unzipped 5.0
base byte-for-byte. 6.0 has additional unofficial changes. The base ZIP hash
is in `build.gradle`. [Input hashes](../scripts/loc/sources.sha256) pin the
base text, 5.0 inflections ZIP and [public SQL dump](https://dexonline.ro/static/download/dex-database.sql.gz).
[Output hashes](../scripts/loc/outputs.sha256) pin the resolved TSV, report and import.

Only published download sets are read. The SQL header credits dexonline
2004–2026 and declares GPL-2.0-or-later. The [site license](https://dexonline.ro/licenta)
distinguishes definition licenses. I found no separate explicit redistribution
grant for LOC archives. Keep the datasets, CSV and generated SQL local.
The repository distributes code, hashes, examples and counts. No definitions,
page scraping, SQL execution from the source dump or runtime morphology requests.

## Resolution

[LOC notation](https://wiki.dexonline.ro/wiki/Preciz%C4%83ri_privind_LOC)
uses type and model together. The plural list alone has no lemma associations.
Join marked spelling, class and full model string to non-stale Lexeme records,
then InflectedForm by lexeme ID and nominative-accusative slot. Exclude
apheresis/apocope and require membership in the LOC 5.0 inflection list.
ModelType explicitly maps PT to A and IL to F. No MF correspondence was
established in the current export. All 2,409 MF rows stay unresolved with
their original code and legacy M lookup gender. No assignment by row order.

| Class | Singular | Second | Third |
|---|---|---|---|
| M | definite 5 | plural 3 | definite plural 7 |
| F | definite 13 | plural 11 | definite plural 15 |
| N | definite 21 | plural 19 | definite plural 23 |
| A | feminine 33 | masculine plural 27 | feminine plural 35 |

S forbids plural, P forbids singular in this noun inventory. The resolver
retains stress, attached codes and models such as 145.1 or 24--. Multiple
different candidates yield `ambiguous`. Folding only diagnoses collisions.
`unknown_model` means no compatible class/model in the accepted lexeme set.
`missing` means no verified form for that slot. No heuristic fallback.
I means invariant. All I rows here are I1 and stay outside generation.
The modern I9 invariant adjective case (slot 84) is tested separately.

[barem](https://dexonline.ro/intrare/barem/5126) has N1 bareme/baremele
and [N24](https://dexonline.ro/model-flexiune/N24) baremuri/baremurile.
Both give baremul. b'arem I1 stays separate. M26 măr gives meri, N8 gives
mere, N48 ou gives ouă, F17 fată gives fata and A98 negru gives neagră.

The runtime view accepts a lexical key only when all its variants agree
on a non-null singular and syllable count. Every matching ID retains its
own rarity. Plurals remain available per model in the artifact and private
table. Singular neuter takes masculine agreement, plural neuter takes
feminine agreement (un barem corect, două bareme corecte). Existing
generators use singular only. Kotlin constructors now require explicit
forms. The existing syllable and rhyme algorithms are unchanged. Haiku
requires 5/4+3/5 using the displayed forms. An unsatisfied constraint
uses the existing failure path. Tautograms check the displayed prefix.
Vercel now matches Render for single-line comparisons and tautograms,
uses “care” in definitions, and renders both noun/adjective pairs per
distih line. The existing extra Vercel `minimalist` key is preserved.
The six common keys, timestamp and HTML contracts remain unchanged.

## Offline coverage

Each spelling below must pass for **all** its in-scope entries. Complete
means every allowed slot resolved. Eligibility adds consensus to singular
resolution. These are source counts, independent of production rarity.

| Metric | Entries | Distinct spellings |
|---|---:|---:|
| Nouns and adjectives | 69,862 | 67,676 |
| Singular resolved | 65,158 (93.27%) | 63,060 (93.18%) |
| Eligible after consensus | 64,729 (92.65%) | 63,043 (93.15%) |
| Complete | 64,808 (92.77%) | 62,735 (92.70%) |

209,586 slots include 182,461 resolved, 13,816 forbidden, 5,870 missing,
7,376 unknown model and 63 ambiguous. Zero fallbacks. The CSV also records
10,098 out-of-scope entries including verbs. Blank old plurals have no
legacy equivalent. The baseline reproduces the former functions on each
input, independent of stored values.

544 singular differences across 541 spellings (316 A, 116 F, 64 M, 48 N).
Independent spot checks follow. Other differences remain unverified.

| Source | Former | Resolved |
|---|---|---|
| [zi](https://ro.wiktionary.org/wiki/zi) | zia | ziua |
| [greu](https://ro.wiktionary.org/wiki/greu) | greuă | grea |
| [rău](https://ro.wiktionary.org/wiki/r%C4%83u) | răuă | rea |
| [vechi](https://ro.wiktionary.org/wiki/vechi) | vechi | veche |

## Reproduce

Use Python 3.10+, Java 25, curl, shasum and Docker from the repository root.

```sh
python3 -B -m unittest discover scripts/loc
scripts/loc/prepare.sh
scripts/rehearse-loc.sh --full
./gradlew test jacocoTestReport
npm run lint && npm run build && npm test -- --exclude 'dist/**'
(cd shared-api && npm test && npm run check)
```

The first preparation downloads missing inputs. Keep a private copy outside
`build/` before cleaning. The SQL URL rotates. On checksum mismatch stop,
restore the pinned file to `build/dex.sql.gz` or review schema, class mappings,
coverage and independent examples before updating both manifests. With
cached inputs use `python3 scripts/loc/loc.py`, `./gradlew --offline prepareLoc`
and `python3 scripts/loc/loc_report.py`. Inspect `build/loc.csv` and
`build/loc.tsv`. The latter follows V6 column order through status.
`build/bootstrap-empty.sql` is only for a fresh local migrated DB before
`build/import-loc.sql`. It refuses a populated inventory.

## Rollout and rollback

1. Rehearse on PostgreSQL 15+. The disposable test exercises RLS, duplicate
   IDs per spelling, an always-enabled revision trigger, two imports, exact
   row JSON and sequence comparisons, rollback and a separate empty bootstrap.
   Local PG 17.9 passed with 69,869 synthetic IDs and 77,698 fresh rows.
2. Before releasing either consumer, run Database Operations on the reviewed
   branch, `run-migrations` with V6 only, then `import-loc`. Production has no
   Flyway history. The import workflow repeats checksum checks and rehearsal.
   It replaces private data transactionally and refreshes the consensus.
   No existing words DDL or writes. A no-op update could advance revisions,
   and even adding a column could change classifier row fingerprints.
3. Verify SELECT rights for the Render role on the public view and private
   consensus, existing words access and RLS. The migration grants the view
   and consensus to existing Supabase API roles. Check type counts by rarity
   and smoke-test both clients against a staging copy. Restart Render after
   imports to rebuild cached counts. Promote shared API source separately.
   Preserve existing endpoint keys, anchor sanitization and verse delimiters.
4. Revert both consumers first. Reimport a previous verified artifact or
   run `scripts/rollback-loc.sql` to remove only V6 objects. Retain the
   verified files for recovery. No production operation was run in this review.
