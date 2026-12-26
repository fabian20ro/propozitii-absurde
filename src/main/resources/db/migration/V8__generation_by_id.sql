-- Precompute morphology once per import. Keep RLS and scores live on public.words.
BEGIN;
LOCK TABLE loc_private.loc_forms IN EXCLUSIVE MODE;
CREATE MATERIALIZED VIEW IF NOT EXISTS loc_private.generation_forms USING heap AS
SELECT id, syllables, rhyme, first_letter, articulated, feminine,
       articulated_syllables, feminine_syllables
FROM public.loc_words
WHERE word NOT LIKE '%-%' AND (type='V' OR articulated IS NOT NULL OR feminine IS NOT NULL)
ORDER BY id;
CREATE UNIQUE INDEX IF NOT EXISTS generation_forms_id ON loc_private.generation_forms(id);
ANALYZE loc_private.generation_forms;

DO $$
BEGIN
    IF to_regprocedure('loc_private.load_loc6_inventory()') IS NULL THEN
        ALTER FUNCTION loc_private.activate_loc6() RENAME TO load_loc6_inventory;
    END IF;
END $$;
CREATE OR REPLACE FUNCTION loc_private.activate_loc6() RETURNS void
LANGUAGE plpgsql SECURITY INVOKER SET search_path = pg_catalog, pg_temp AS $$
BEGIN
    PERFORM loc_private.load_loc6_inventory();
    REFRESH MATERIALIZED VIEW loc_private.generation_forms;
    ANALYZE loc_private.generation_forms;
END $$;
REVOKE ALL ON FUNCTION loc_private.activate_loc6() FROM PUBLIC;

CREATE OR REPLACE VIEW public.generation_words WITH (security_invoker = true) AS
SELECT w.id, w.word, w.type, w.gender, f.syllables, f.rhyme, f.first_letter,
       f.articulated, f.feminine, f.articulated_syllables, w.rarity_level, f.feminine_syllables
FROM public.words w JOIN loc_private.generation_forms f USING (id);

DO $$
DECLARE grantee name;
BEGIN
    FOR grantee IN SELECT rolname FROM pg_roles WHERE rolname IN ('anon', 'authenticated', 'service_role') LOOP
        EXECUTE format('GRANT SELECT ON loc_private.generation_forms TO %I', grantee);
    END LOOP;
END $$;
COMMIT;
