# LOC morphology · 2026-12-26

## Sources and license

Use the extended LOC 6.0 (2018-02-11) from [Dexonline Scrabble](https://dexonline.ro/scrabble).
Dexonline still lists 5.0 as official. The ignored local words.txt matched 5.0
and is no longer read or packaged. [Input hashes](../scripts/loc/sources.sha256)
pin both 6.0 ZIPs and the [SQL dump](https://dexonline.ro/static/download/dex-database.sql.gz).
[Output hashes](../scripts/loc/outputs.sha256) cover the full inventory,
duplicate counts, distinct paradigms, verb evidence and metadata, CSV and transactional import.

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
apheresis/apocope and require membership in the LOC 6.0 inflection list.
ModelType maps PT to A and IL to F. LOC 6.0 has four MF entries (5.0 had
2,409). [Historical schema](https://github.com/mgax/DEXonline/blob/master/docs/schema.txt#L986-L992)
identifies A as the canonical MF model. The resolver records the four exact
marked lemma/model triples and their audited transform IDs in
[loc.py](../scripts/loc/loc.py), then checks every form against the 6.0 list.
These masculine noun slots cover nănășel, nânășel, redactor and recordman.
Keep MF21.1 recordmeni separate from M1 recordmani.

| Class | Singular | Second | Third |
|---|---|---|---|
| M | definite 5 | plural 3 | definite plural 7 |
| F | definite 13 | plural 11 | definite plural 15 |
| N | definite 21 | plural 19 | definite plural 23 |
| A | feminine 33 | masculine plural 27 | feminine plural 35 |
| MF | definite 29 | plural 27 | definite plural 31 |
| I9 | invariant 84 | invariant 84 | invariant 84 |

S forbids plural, P forbids singular in this noun inventory. The resolver
retains stress, attached codes and models such as 145.1 or 24--. Multiple
different candidates yield `ambiguous`. Folding only diagnoses collisions.
`unknown_model` means no compatible class/model in the accepted lexeme set.
`missing` means no verified form for that slot. No heuristic fallback.
I means invariant. Only I9 adjectives enter resolution (39 of 41 resolved).
Partial AM/AF/AN classes remain in the full inventory. The hyphenated
bingo-keno stays in loc_words and outside the single-word generator.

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
forms. The [syllable audit](loc6-syllables.md) corrects two base noun counts
by exact LOC key. Other counts remain estimates. Haiku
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

| Metric | Entries | Distinct paradigms | Distinct spellings |
|---|---:|---:|---:|
| Nouns and adjectives | 79,264 | 79,227 | 75,037 |
| Singular resolved | 76,637 (96.69%) | 76,601 | 72,493 (96.61%) |
| Eligible after consensus | 76,248 (96.19%) | 76,212 | 72,466 (96.57%) |
| Complete | 76,133 (96.05%) | 76,097 | 72,011 (95.97%) |

89,755 source lines include 37 repeated occurrences. Count each distinct
paradigm once in the CSV. Of 237,681 slots, 214,499 resolved, 16,039 forbidden,
7,066 missing, 15 unknown model and 62 ambiguous. Zero fallbacks.
10,491 out-of-scope lines include 7,927 verbs. Blank old plurals have no
legacy equivalent. The baseline reproduces the former functions per input.

667 singular differences across 663 spellings (337 A, 172 F, 73 M, 54 N,
22 I, 9 PT). Independent spot checks follow. Other differences remain unverified.

| Source | Former | Resolved |
|---|---|---|
| [zi](https://ro.wiktionary.org/wiki/zi) | zia | ziua |
| [greu](https://ro.wiktionary.org/wiki/greu) | greuă | grea |
| [rău](https://ro.wiktionary.org/wiki/r%C4%83u) | răuă | rea |
| [vechi](https://ro.wiktionary.org/wiki/vechi) | vechi | veche |

## Reproduce

Use Python 3.11+, Java 25, curl, shasum and Docker from the repository root.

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
cached inputs the same preparation script verifies the local files. Inspect `build/loc.csv` and
`build/loc.tsv`. See build/loc-duplicates.tsv for multiplicities.
For a fresh runner after dump rotation, set the Actions secret
`LOC_DEX_SNAPSHOT_URL` to a private HTTPS copy of the exact compressed dump.
Local preparation accepts the same environment variable. Hash checks always apply.

## Rollout and rollback

1. Run Database Operations → `verify-loc` on the reviewed commit before
   downtime. It prepares the artifacts and rehearses without production DB
   credentials. The disposable PostgreSQL test checks RLS, duplicate IDs,
   revision triggers, exact row snapshots, failed activation, reimport,
   rollback and fresh import (85,500 keys). A separate PG 17.9 rehearsal
   starting from LOC 5 preserved 77,698 original rows with synthetic scores
   and revisions, added 9,641 IDs and left 228 old IDs inactive. Of 87,339
   stored IDs, 87,111 were active and 84,133 eligible. Actual counts vary.
2. Pause Render, Vercel, crossword builds and classifier writes. Back up
   words, sequences, classifier history and private schema. Confirm restore.
   Production has no Flyway history. On PostgreSQL 15+ run Database Operations
   → `run-migrations` with `V6,V7,V8,V9,V10` if through V5. Skip applied versions.
   For V8 run `V9,V10`. Each of V7–V9 replaces
   the activation function. Never rerun an older version over a newer one.
   **On populated V9 apply only V10 before merging either generator.**
   No reimport or restart required for this view. Verify SELECT on
   public.generation_heads and loc_private.blocked_heads for the Render role,
   plus PostgREST access to generation_heads as anon. Check that the view
   has four fewer rows than eligible nouns on this snapshot.
   [Nominal audit and evidence](loc6-nominals.md).

   For a new V9 installation run `import-loc` on the same commit before restarting. V9 alone leaves
   the new view empty on first installation. Use the V9 import only.
   One transaction replaces private data and inserts only missing
   (word, type, gender) keys. Existing matching IDs share paradigms and
   retain individual scores. No changes to existing words or their schema.
   New IDs receive the DB default rarity 4 pending external classification.
3. Compare original rows and revisions with backup. Check counts by type
   and rarity. Verify RLS and Render SELECT on public.words, public.loc_words,
   public.generation_words, loc_private.generation_forms, loc_private.active_keys
   and loc_private.loc_consensus. Also verify SELECT on public.generation_verbs
   and loc_private.verb_slots for the runtime role.
   Supabase API roles receive read grants on the views. Run the exports below.
   Smoke-test both clients, restart Render to refresh counts and promote the
   shared API source separately. Keep the approved artifacts for recovery.
4. To revert, stop writes and revert both consumers first. Run
   `scripts/rollback-loc.sql` to remove the views, private inventory and
   morphology. All words and loc_private.loc6_added_ids survive. A full
   return to the prior inventory requires the coordinated backup.

## Classifier and crossword exports

Use a privileged read connection after activation. Keep exports private.

```sh
mkdir -p build/loc6-export/current
psql -X -q -v ON_ERROR_STOP=1 -f scripts/loc/export.sql > build/loc6-export/current/source.csv &&
  python3 -B scripts/loc/export_consumers.py build/loc6-export/current/source.csv
```

- word-rarity-classifier can use classify.csv as the step 2 base CSV.
  This batch includes every active ID added by LOC6, even after scoring.
  Check history before scoring. Regenerate database fingerprints and approvals
  after insertion. Keep full-table checks and promotion safeguards intact.
- Regenerate exports after scoring. Pass `--words build/loc6-export/current/words.json`
  to generator-rebus using an absolute path from another checkout. Its legacy
  downloader reads all words, including retired IDs. Grid keys with competing
  spelling, class, gender or rarity are set aside in conflicts.json. The
  LOC5 rehearsal produced 75,258 usable keys and 5,735 conflicts.

### LOC 6.0 handoff (2026-12-26)

Use a separate parent directory per snapshot. Write one variant at a time
and keep its source fixed during export. Each run replaces the three entries
for that variant in the parent's SHA256SUMS, preserving sibling variants.
Verify from the parent with `(cd build/loc6-export && shasum -a 256 -c SHA256SUMS)`.
Each line contains the hex digest, two spaces and a relative path such as
`current/source.csv`. Transfer the parent including the manifest. The covered
files are source.csv, words.json and conflicts.json. The separate classify.csv
retains its original three columns and falls outside this checksum contract.

The [#76 reader](https://github.com/fabian20ro/generator-rebus/blob/d06b7993b6cf1390b2c7fe299a68d7ddf166b5ef/packages/rebus-generator/src/rebus_generator/platform/io/loc6.py)
joins equivalent IDs only when exact spelling, POS, gender and level agree.
The grid key loses diacritics. Neither key nor spelling identifies a sense.
Read added membership from source.csv per ID, including old and new level 4
rows. In the classifier rehearsal conflicts.json had placeholder flags.
Only export.sql reading loc_words establishes active membership. A CSV alone
cannot identify a retired row. Historical words includes inactive IDs and
generation_words omits some active ones. The six fields omit revisions,
epoch and time. Preserve snapshot provenance separately. Checksums detect
byte changes but cannot certify freshness or authorize classifier writes.

Run synthetic tests with `python3 -B -m unittest discover scripts/loc`.
For the opt-in integration test, point PYTHONPATH at the pinned reader and
its normalization module. From this repository root, with GitHub CLI access,

```sh
set -e
rev=d06b7993b6cf1390b2c7fe299a68d7ddf166b5ef
pkg=packages/rebus-generator/src/rebus_generator
dest=build/loc-contract/rebus_generator
mkdir -p "$dest/domain" "$dest/platform/io"
for f in domain/diacritics.py platform/io/loc6.py; do
  gh api -H 'Accept: application/vnd.github.raw+json' \
    "repos/fabian20ro/generator-rebus/contents/$pkg/$f?ref=$rev" > "$dest/$f"
done
PYTHONPATH=build/loc-contract REBUS_CONTRACT=1 python3 -B -m unittest discover scripts/loc
```

See the [offline sentence trial](loc6-benchmark.md) for private inputs and results.

## Verb forms

[Offline verb extraction](loc6-verbs.md) records third-person singular
present and imperfect evidence separately. The [tense benchmark](loc6-verb-benchmark.md)
compares policies. Render and Vercel use the following mixed policy.

| Template | Indicative third-person singular | Selection constraint |
|---|---|---|
| Definition | Present | Subject followed by care and verb |
| Haiku | Present | Three syllables in the displayed verb |
| Tautogram | Present | Same first two letters after inflection |
| Distih | Imperfect | Two different displayed verbs |
| Mirror | Imperfect | [ABBA with three-letter matches and two-letter contrast](loc6-rhymes.md), four different displayed verbs |

Comparison keeps the fixed copula and Vercel minimalist has no verb.
Both generators filter by the original ID’s rarity. An unavailable slot
never falls back to another tense or the lemma. A verified form can
coincide with the lemma. Dexonline links use the displayed form.
No semantic, transitivity or reflexivity constraints are applied.

Mirror differs from the offline trial by requiring two distinct spellings
per group and different final two letters between groups.
Vercel probes the two views in parallel with separate 1,000-row pages
ordered by ID. The benchmark models one combined stream. Its rates are
estimates for the simulated policies.

The Kotlin importer stages both tenses for every exact verb spelling in
the same transaction as the nominal forms and inventory. V9 checks the
staged key set before allocating IDs. A null slot records missing consensus.
The private table has one row per lemma and tense and indexes for filtering
by tense with syllables, rhyme or prefix. The security-invoker view
`public.generation_verbs` joins available slots to eligible V rows by exact
spelling. It exposes `id, lemma, rarity_level, tense, word, syllables, rhyme, prefix`.
Here `word` is the displayed form. Filter by one tense per query. All IDs
sharing a lemma retain their own live scores and words RLS. No changes
to the classifier schema or to crossword exports.

After import, check coverage with a privileged read connection.

```sql
SELECT tense, count(*) AS slots, count(form) AS available
FROM loc_private.verb_slots GROUP BY tense;

SELECT tense, count(*) AS eligible_ids, count(DISTINCT id) AS distinct_ids
FROM public.generation_verbs GROUP BY tense;
```

Expect 7,628 slots per tense, 7,107 available for present and 7,425 for
imperfect. The two ID counts must agree within each tense. On a fresh
import they equal the available counts. Historical duplicate IDs can
increase both. The existing views continue to expose the lemma.
