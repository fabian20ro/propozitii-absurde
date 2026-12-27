#!/usr/bin/env bash
# Fresh, disposable PostgreSQL >= 15. No host database, volumes, ports or network.
set -euo pipefail
cd "$(dirname "$0")/.."
migrations=src/main/resources/db/migration
if [[ ${1:-} == --full ]]; then
  shasum -a 256 -c scripts/loc/outputs.sha256
  test -s build/import-loc.sql && test -s build/loc.tsv || { echo 'Generate build/loc.tsv and build/import-loc.sql first.' >&2; exit 1; }
fi

synthetic_inventory() {
    cat <<'SQL'
BEGIN;
DELETE FROM loc_private.loc_forms;
DO $$
BEGIN
  INSERT INTO loc_private.loc_forms VALUES
  ('bar''em','N','1','P','barem','N','baremul','bareme','baremele','forbidden,ok,ok',3);
  RAISE EXCEPTION 'a forbidden form must not be stored as resolved';
EXCEPTION WHEN check_violation THEN NULL;
END $$;
INSERT INTO loc_private.loc_forms VALUES
('bar''em','N','1','','barem','N','baremul','bareme','baremele','ok,ok,ok',3),
('bar''em','N','24','','barem','N','baremul','baremuri','baremurile','ok,ok,ok',3),
('bingo-keno','N','77','S','bingo-keno','N','bingo-kenoul',NULL,NULL,'ok,forbidden,forbidden',5),
('abhor''at','PT','2','','abhorat','','abhorată','abhorați','abhorate','ok,ok,ok',4),
('acces''are','IL','113','','accesare','F','accesarea',NULL,NULL,'ok,missing,missing',4),
('n''egru','A','test','','negru','','neagră','negri','negre','ok,ok,ok',2),
('conflict','N','1','','conflict','N','variant1',NULL,NULL,'ok,missing,missing',3),
('conflict','N','2','','conflict','N','variant2',NULL,NULL,'ok,missing,missing',3),
('missing','N','1','','missing','N','variant1',NULL,NULL,'ok,missing,missing',3),
('missing','N','2','','missing','N',NULL,NULL,NULL,'forbidden,missing,missing',NULL);
CREATE TEMP TABLE IF NOT EXISTS loc_input (
    word text, type text, gender text, syllables smallint, rhyme text, first_letter text,
    marked text, code text, model text, restrictions text
) ON COMMIT DROP;
INSERT INTO pg_temp.loc_input
SELECT word, CASE WHEN gender='' THEN 'A' ELSE 'N' END, nullif(gender,''), 2, right(word,3), left(word,1),
       marked, code, model, restrictions FROM loc_private.loc_forms;
INSERT INTO pg_temp.loc_input VALUES
('merge','V',NULL,2,'rge','m','m''erge','V','1',''),
('nou','V',NULL,1,'nou','n','n''ou','V','1',''),
('nou','V',NULL,1,'nou','n','n''ou','VT','2','');
SQL
}

synthetic_import() {
    synthetic_inventory
    cat <<'SQL'
CREATE TEMP TABLE IF NOT EXISTS verb_input (LIKE loc_private.verb_slots INCLUDING ALL) ON COMMIT DROP;
INSERT INTO pg_temp.verb_input VALUES
('merge','present','merge',2,'rge','me'),
('merge','imperfect','mergea',2,'gea','me'),
('nou','present',NULL,NULL,NULL,NULL),
('nou','imperfect','noua',2,'oua','no');
-- Validate against the staged inventory before V7 allocates IDs or revisions.
DO $$
BEGIN
  BEGIN
    DELETE FROM pg_temp.verb_input WHERE lemma='nou' AND tense='present';
    PERFORM loc_private.activate_loc6();
    RAISE EXCEPTION 'missing null slot accepted';
  EXCEPTION WHEN check_violation THEN NULL;
  END;
  BEGIN
    UPDATE pg_temp.verb_input SET lemma='nóu' WHERE lemma='nou';
    PERFORM loc_private.activate_loc6();
    RAISE EXCEPTION 'mismatched verb identity accepted';
  EXCEPTION WHEN check_violation THEN NULL;
  END;
END $$;
SELECT loc_private.activate_loc6();
-- Never replace a complete release with a truncated or mismatched source.
DO $$
BEGIN
  DELETE FROM pg_temp.loc_input WHERE word='barem';
  PERFORM loc_private.activate_loc6();
  RAISE EXCEPTION 'incomplete input accepted';
EXCEPTION WHEN check_violation THEN NULL;
END $$;
COMMIT;
SQL
}

{
  cat "$migrations"/V[1-5]__*.sql
  cat <<'SQL'
CREATE ROLE anon;
CREATE ROLE service_role;
GRANT SELECT ON public.words TO anon, service_role;
ALTER TABLE public.words ENABLE ROW LEVEL SECURITY;
CREATE POLICY public_read ON public.words FOR SELECT TO anon USING (type <> 'V');
CREATE POLICY service_read ON public.words FOR SELECT TO service_role USING (true);
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO anon;
ALTER TABLE public.words ADD COLUMN classificator_revision bigint NOT NULL;
CREATE SEQUENCE revision_seq;
CREATE FUNCTION revise() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN NEW.classificator_revision := nextval('public.revision_seq'); RETURN NEW; END $$;
CREATE TRIGGER classificator_word_revision BEFORE INSERT OR UPDATE ON public.words
FOR EACH ROW EXECUTE FUNCTION revise();
ALTER TABLE public.words ENABLE ALWAYS TRIGGER classificator_word_revision;
INSERT INTO public.words (word, type, gender, syllables, rhyme, first_letter, articulated, rarity_level) VALUES
('barem','N','N',2,'em','b','legacy',1),
('barem','N','N',2,'em','b','legacy',5),
('conflict','N','N',2,'ict','c','legacy',3),
('missing','N','N',2,'ing','m','legacy',4),
('absent','N','N',2,'ent','a','legacy',2),
('negru','A',NULL,2,'ru','n',NULL,2),
('bingo-keno','N','N',4,'eno','b',NULL,4),
('abhorat','A',NULL,3,'rat','a',NULL,4),
('accesare','N','F',4,'are','a',NULL,4),
('retired','V',NULL,2,'ed','r',NULL,2),
('merge','V',NULL,2,'ge','m',NULL,2),
('merge','V',NULL,2,'ge','m',NULL,5);
CREATE TEMP TABLE before_import AS SELECT to_jsonb(w) AS snapshot FROM public.words w;
CREATE TEMP TABLE before_seq AS SELECT last_value FROM revision_seq;
CREATE FUNCTION pg_temp.check_inventory() RETURNS void LANGUAGE plpgsql AS $$
BEGIN
  -- Compare all fields, including id, scores, revisions and every fingerprint input.
  ASSERT NOT EXISTS (
    (SELECT snapshot FROM before_import EXCEPT ALL SELECT to_jsonb(w) FROM public.words w)
    UNION ALL
    (SELECT to_jsonb(w) FROM public.words w EXCEPT ALL SELECT snapshot FROM before_import)
  );
  ASSERT (SELECT last_value FROM before_seq) = (SELECT last_value FROM revision_seq);
END $$;
SQL
  for pass in 1 2; do
    cat "$migrations"/V6__loc_forms.sql "$migrations"/V7__activate_loc6.sql "$migrations"/V8__generation_by_id.sql
    if [[ $pass == 1 ]]; then
      # Exercise the actual upgrade from a populated V8.
      synthetic_inventory
      printf 'SELECT loc_private.activate_loc6(); COMMIT;\n'
    fi
    cat "$migrations"/V9__verb_slots.sql
    cat "$migrations"/V10__definition_heads.sql
    synthetic_import
    cat <<'SQL'
DO $$
BEGIN
  ASSERT (SELECT count(*) FROM public.loc_words WHERE word='nou' AND rarity_level=4) = 1;
  ASSERT NOT EXISTS (SELECT snapshot FROM before_import EXCEPT ALL SELECT to_jsonb(w) FROM public.words w);
  ASSERT (SELECT last_value FROM revision_seq) = (SELECT last_value+1 FROM before_seq);
  ASSERT NOT EXISTS (SELECT FROM public.loc_words WHERE word IN ('retired','absent'));
  ASSERT (SELECT array_agg(id) FROM loc_private.loc6_added_ids) =
         (SELECT array_agg(id::bigint) FROM public.words WHERE word='nou');
  ASSERT NOT EXISTS (SELECT FROM public.generation_words WHERE word IN ('retired','bingo-keno'));
  ASSERT EXISTS (SELECT FROM public.loc_words WHERE word='bingo-keno');
  ASSERT EXISTS (SELECT FROM public.generation_words WHERE word='abhorat' AND feminine='abhorată');
  ASSERT EXISTS (SELECT FROM public.generation_words WHERE word='accesare' AND articulated='accesarea');
  ASSERT (SELECT array_agg(form2 ORDER BY model) FROM loc_private.loc_forms WHERE word='barem')
          = ARRAY['bareme','baremuri'];
END $$;
SET ROLE anon;
DO $$
BEGIN
  ASSERT (SELECT array_agg(rarity_level::int ORDER BY id) FROM public.generation_heads
          WHERE word='barem') = ARRAY[1,5];
  ASSERT NOT EXISTS (SELECT FROM public.generation_heads WHERE word IN ('merge','negru','missing'));
  ASSERT NOT has_table_privilege('anon','public.generation_heads','INSERT,DELETE,UPDATE');
  ASSERT NOT EXISTS (SELECT FROM public.generation_verbs);
  ASSERT NOT EXISTS (SELECT FROM public.generation_words WHERE word IN ('conflict','missing','absent','merge'));
  ASSERT (SELECT array_agg(rarity_level::int ORDER BY id) FROM public.generation_words
          WHERE word='barem' AND articulated='baremul' AND articulated_syllables=3) = ARRAY[1,5];
END $$;
RESET ROLE;
BEGIN;
ALTER POLICY public_read ON public.words USING (type <> 'V' AND rarity_level <> 5);
SET LOCAL ROLE anon;
DO $$
BEGIN
  ASSERT (SELECT array_agg(rarity_level::int) FROM public.generation_heads
          WHERE word='barem') = ARRAY[1];
END $$;
ROLLBACK;
BEGIN;
-- One restricted paradigm rules out both equivalent IDs, only in the bare role.
UPDATE loc_private.loc_forms SET restrictions='ASv' WHERE word='barem' AND model='24';
SET LOCAL ROLE anon;
DO $$
BEGIN
  ASSERT NOT EXISTS (SELECT FROM public.generation_heads WHERE word='barem');
  ASSERT (SELECT count(*) FROM public.generation_words WHERE word='barem') = 2;
  ASSERT EXISTS (SELECT FROM public.generation_heads WHERE word='accesare');
END $$;
ROLLBACK;
SET ROLE service_role;
DO $$
BEGIN
  ASSERT (SELECT array_agg(rarity_level::int ORDER BY id) FROM public.generation_verbs
          WHERE lemma='merge' AND tense='imperfect' AND word='mergea'
          AND syllables=2 AND rhyme='gea' AND prefix='me') = ARRAY[2,5];
  ASSERT (SELECT count(*) FROM public.generation_verbs) = 5;
  ASSERT NOT EXISTS (SELECT FROM public.generation_verbs WHERE lemma='nou' AND tense='present');
  ASSERT EXISTS (SELECT FROM public.generation_words WHERE word='merge' AND type='V');
  ASSERT EXISTS (SELECT FROM public.loc_words WHERE word='missing' AND articulated IS NULL);
  ASSERT EXISTS (SELECT FROM public.generation_words WHERE word='negru' AND feminine='neagră' AND feminine_syllables=2);
END $$;
RESET ROLE;
DO $$
BEGIN
  ASSERT NOT has_table_privilege('anon','public.generation_verbs','INSERT,DELETE,UPDATE');
  ASSERT NOT has_table_privilege('anon','loc_private.verb_slots','INSERT,DELETE,UPDATE');
  ASSERT NOT has_table_privilege('anon','loc_private.loc_forms','SELECT');
  ASSERT NOT has_table_privilege('anon','loc_private.loc6_added_ids','SELECT');
  ASSERT NOT has_table_privilege('anon','public.loc_words','INSERT,DELETE,UPDATE');
  ASSERT NOT has_function_privilege('anon','loc_private.activate_loc6()','EXECUTE');
  ASSERT NOT has_table_privilege('anon','public.generation_words','INSERT,DELETE,UPDATE');
END $$;
SQL
  done
  cat <<'SQL'
INSERT INTO before_import SELECT to_jsonb(w) FROM public.words w WHERE word='nou';
UPDATE before_seq SET last_value = last_value + 1;
SQL
  if [[ ${1:-} == --full ]]; then
    cat <<'SQL'
-- Independent inventory: one existing ID per input line, including duplicate spellings.
CREATE TEMP TABLE source_forms AS SELECT marked, code, model, restrictions, word, gender,
    singular, form2, form3, status FROM loc_private.loc_forms WITH NO DATA;
COPY source_forms FROM STDIN;
SQL
    cat build/loc.tsv
    cat <<'SQL'
\.
INSERT INTO public.words (word, type, gender, syllables, rhyme, first_letter, rarity_level)
SELECT word, CASE WHEN gender='' THEN 'A' ELSE 'N' END, nullif(gender,''), 1, '', left(word,1),
       1 + row_number() OVER () % 5 FROM source_forms WHERE word <> 'studentă';
TRUNCATE before_import, before_seq;
INSERT INTO before_import SELECT to_jsonb(w) FROM public.words w;
INSERT INTO before_seq SELECT last_value FROM revision_seq;
SQL
    cat build/import-loc.sql
    cat <<'SQL'
DO $$
BEGIN
  ASSERT (SELECT count(*) FROM loc_private.inventory) = 87191;
  ASSERT (SELECT count(*) FROM loc_private.active_keys) = 85500;
  ASSERT (SELECT count(*) FROM loc_private.inventory WHERE marked='agn''ată' AND code='F') = 2;
  ASSERT NOT EXISTS (SELECT snapshot FROM before_import EXCEPT ALL SELECT to_jsonb(w) FROM public.words w);
  ASSERT EXISTS (SELECT FROM public.generation_words JOIN loc_private.loc6_added_ids USING (id)
                 WHERE word='studentă' AND articulated='studenta' AND rarity_level=4);
  ASSERT (SELECT last_value FROM revision_seq) = (SELECT count(*) FROM public.words);
END $$;
TRUNCATE before_import, before_seq;
INSERT INTO before_import SELECT to_jsonb(w) FROM public.words w;
INSERT INTO before_seq SELECT last_value FROM revision_seq;
SQL
    cat build/import-loc.sql
    cat <<'SQL'
SELECT pg_temp.check_inventory();
DO $$
BEGIN
  ASSERT (SELECT count(*) FROM source_forms) = (SELECT count(*) FROM loc_private.loc_forms);
  ASSERT NOT EXISTS (
    SELECT marked,code,model,restrictions,word,gender,nullif(singular,''),nullif(form2,''),nullif(form3,''),status
    FROM source_forms EXCEPT ALL
    SELECT marked,code,model,restrictions,word,gender,singular,form2,form3,status FROM loc_private.loc_forms
  );
  ASSERT (SELECT count(*) FROM public.generation_words WHERE word='barem' AND gender='N' AND articulated='baremul') = 4;
  ASSERT NOT EXISTS (SELECT id FROM public.generation_words GROUP BY id HAVING count(*) > 1);
END $$;
SELECT (SELECT count(*) FROM loc_private.loc_forms) AS paradigms,
       (SELECT count(*) FROM public.words) AS inventory, count(*) AS eligible FROM public.generation_words;
SQL
  fi
  cat <<'SQL'
-- Generation must not repeat the expensive spelling and gender joins per draw.
DO $$
DECLARE plan json;
BEGIN
  EXECUTE 'EXPLAIN (FORMAT JSON) SELECT word, articulated FROM public.generation_words
           WHERE type=''N'' AND rarity_level BETWEEN 1 AND 5 LIMIT 1 OFFSET 35000' INTO plan;
  ASSERT plan::text NOT LIKE '%loc_consensus%', 'repeated morphology lookup on the generation path';
  ASSERT NOT EXISTS (
    (SELECT * FROM public.generation_words EXCEPT ALL SELECT * FROM public.loc_words
      WHERE word NOT LIKE '%-%' AND (type='V' OR articulated IS NOT NULL OR feminine IS NOT NULL))
    UNION ALL
    (SELECT * FROM public.loc_words WHERE word NOT LIKE '%-%' AND
      (type='V' OR articulated IS NOT NULL OR feminine IS NOT NULL)
      EXCEPT ALL SELECT * FROM public.generation_words)
  );
END $$;
SQL
  cat scripts/rollback-loc.sql
  cat <<'SQL'
SELECT pg_temp.check_inventory();
DO $$
BEGIN
  ASSERT to_regclass('public.generation_heads') IS NULL;
  ASSERT to_regclass('public.generation_verbs') IS NULL;
  ASSERT to_regclass('loc_private.verb_slots') IS NULL;
  ASSERT to_regclass('public.generation_words') IS NULL;
  ASSERT to_regclass('public.loc_words') IS NULL;
  ASSERT EXISTS (SELECT FROM loc_private.loc6_added_ids JOIN public.words USING(id) WHERE word='nou');
  ASSERT to_regclass('loc_private.loc_forms') IS NULL;
END $$;
SQL
  # The same import works on an empty database.
  printf 'CREATE DATABASE fresh;\n\\connect fresh\n'
  cat "$migrations"/V[1-9]__*.sql "$migrations"/V10__definition_heads.sql
  if [[ ${1:-} == --full ]]; then
    cat build/import-loc.sql
    cat <<'SQL'
DO $$
BEGIN
  ASSERT (SELECT count(*) FROM loc_private.verb_slots) = 15256;
  ASSERT EXISTS (SELECT FROM public.generation_words WHERE word='abientin' AND gender='N'
                 AND syllables=4 AND articulated='abientinul' AND articulated_syllables=4);
  ASSERT EXISTS (SELECT FROM public.generation_words WHERE word='bronhie' AND gender='F'
                 AND syllables=3 AND articulated='bronhia' AND articulated_syllables=2);
  ASSERT (SELECT count(*) FROM public.generation_words WHERE type='N') -
         (SELECT count(*) FROM public.generation_heads) = 4;
  ASSERT EXISTS (SELECT FROM public.generation_heads h JOIN public.generation_words w USING(id)
                 WHERE w.word='con' AND w.gender='N');
  ASSERT (SELECT count(*) FROM public.generation_verbs WHERE tense='present') = 7107;
  ASSERT (SELECT count(*) FROM public.generation_verbs WHERE tense='imperfect') = 7425;
  ASSERT EXISTS (SELECT FROM public.generation_verbs WHERE lemma='cădea' AND tense='present'
                 AND word='cade' AND prefix='ca' AND syllables=2 AND rhyme='ade');
  ASSERT (SELECT array_agg(word) FROM public.generation_verbs WHERE lemma='fi') = ARRAY['era'];
  ASSERT NOT EXISTS (SELECT FROM public.generation_verbs WHERE lemma='avea');
  ASSERT (SELECT count(*) FROM public.words) = 85500;
  ASSERT (SELECT count(*) FROM loc_private.loc6_added_ids) = 85500;
  ASSERT (SELECT count(*) FROM public.loc_words) = 85500;
  ASSERT (SELECT count(*) FROM public.generation_words WHERE word='barem') = 1;
  ASSERT (SELECT array_agg(form2 ORDER BY model) FROM loc_private.loc_forms WHERE word='recordman')
         = ARRAY['recordmani','recordmeni'];
  ASSERT EXISTS (SELECT FROM public.generation_words WHERE word='greu' AND feminine='grea' AND feminine_syllables=1);
  ASSERT EXISTS (SELECT FROM public.generation_words WHERE word='zi' AND articulated='ziua');
  ASSERT EXISTS (SELECT FROM public.generation_words WHERE type='V');
END $$;
ANALYZE public.words;
ANALYZE loc_private.loc_forms;
-- Render random draw and Vercel exact count over the broadest range.
EXPLAIN (ANALYZE, BUFFERS)
SELECT word FROM public.generation_heads
WHERE rarity_level BETWEEN 1 AND 5 ORDER BY RANDOM() LIMIT 1;
EXPLAIN (ANALYZE, BUFFERS)
SELECT count(*) FROM public.generation_heads WHERE rarity_level BETWEEN 1 AND 5;
-- Inspect the selective Mirror path on the full inventory. The planner may
-- legitimately choose different indexes across PostgreSQL versions.
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, word FROM public.generation_verbs
WHERE tense='imperfect' AND rarity_level BETWEEN 1 AND 5 AND rhyme='gea'
LIMIT 1;
SQL
  else
    synthetic_import
    cat <<'SQL'
DO $$
BEGIN
  ASSERT (SELECT count(*) FROM public.words) = (SELECT count(*) FROM loc_private.active_keys);
  ASSERT (SELECT count(*) FROM public.generation_words WHERE word='barem') = 1;
END $$;
SQL
  fi
  cat <<'SQL'
-- Reading scores must not require another morphology refresh.
UPDATE public.words SET rarity_level=1 WHERE word='merge' AND type='V';
DO $$
BEGIN
  ASSERT (SELECT count(*) FROM public.generation_verbs WHERE lemma='merge' AND rarity_level=1) = 2;
END $$;
SQL
} | docker run --rm -i --network none --user postgres --entrypoint sh "${POSTGRES_IMAGE:-postgres:17}" -ec '
  initdb -D /tmp/pg -A trust --encoding=UTF8 --no-locale >/dev/null
  pg_ctl -D /tmp/pg -l /tmp/pg.log -o "-c listen_addresses= -k /tmp" -w start || { cat /tmp/pg.log; exit 1; }
  psql -X -q -h /tmp -v ON_ERROR_STOP=1 -d postgres
'
