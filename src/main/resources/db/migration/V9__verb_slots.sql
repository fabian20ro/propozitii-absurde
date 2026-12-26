BEGIN;
LOCK TABLE loc_private.loc_forms IN EXCLUSIVE MODE;

-- Keep explicit absence so an incomplete import cannot masquerade as ambiguity.
CREATE TABLE IF NOT EXISTS loc_private.verb_slots (
    lemma text NOT NULL,
    tense text NOT NULL CHECK (tense IN ('present', 'imperfect')),
    form text,
    syllables smallint,
    rhyme text,
    prefix text,
    PRIMARY KEY (lemma, tense),
    CHECK (num_nonnulls(form, syllables, rhyme, prefix) IN (0, 4)),
    CHECK (length(form) >= 2 AND syllables > 0 AND rhyme = right(form, 3) AND prefix = left(form, 2))
);

CREATE INDEX IF NOT EXISTS verb_syllables ON loc_private.verb_slots(tense, syllables) WHERE form IS NOT NULL;
CREATE INDEX IF NOT EXISTS verb_rhyme ON loc_private.verb_slots(tense, rhyme) WHERE form IS NOT NULL;
CREATE INDEX IF NOT EXISTS verb_prefix ON loc_private.verb_slots(tense, prefix) WHERE form IS NOT NULL;

CREATE OR REPLACE FUNCTION loc_private.activate_loc6() RETURNS void
LANGUAGE plpgsql SECURITY INVOKER SET search_path = pg_catalog, pg_temp AS $$
BEGIN
    IF EXISTS (
        WITH expected AS (
            SELECT DISTINCT word AS lemma, tense FROM pg_temp.loc_input
            CROSS JOIN (VALUES ('present'), ('imperfect')) AS t(tense)
            WHERE type = 'V'
        )
        SELECT FROM expected e FULL JOIN pg_temp.verb_input v USING (lemma, tense)
        WHERE e.lemma IS NULL OR v.lemma IS NULL
    ) THEN
        RAISE check_violation USING MESSAGE = 'Incomplete or inconsistent LOC verb slots';
    END IF;
    DELETE FROM loc_private.verb_slots;
    INSERT INTO loc_private.verb_slots SELECT * FROM pg_temp.verb_input;
    PERFORM loc_private.load_loc6_inventory();
    REFRESH MATERIALIZED VIEW loc_private.generation_forms;
    ANALYZE loc_private.generation_forms;
    ANALYZE loc_private.verb_slots;
END $$;
REVOKE ALL ON FUNCTION loc_private.activate_loc6() FROM PUBLIC;

CREATE OR REPLACE VIEW public.generation_verbs WITH (security_invoker = true) AS
SELECT w.id, w.word AS lemma, w.rarity_level, s.tense, s.form AS word,
       s.syllables, s.rhyme, s.prefix
FROM public.generation_words w
JOIN loc_private.verb_slots s ON s.lemma = w.word
WHERE w.type = 'V' AND s.form IS NOT NULL;

DO $$
DECLARE grantee name;
BEGIN
    FOR grantee IN SELECT rolname FROM pg_roles WHERE rolname IN ('anon', 'authenticated', 'service_role') LOOP
        EXECUTE format('REVOKE ALL ON public.generation_verbs, loc_private.verb_slots FROM %I', grantee);
        EXECUTE format('GRANT SELECT ON public.generation_verbs, loc_private.verb_slots TO %I', grantee);
    END LOOP;
END $$;
COMMIT;
