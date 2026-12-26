-- V6 had separate code and gender checks. Replace them together, keeping
-- the invariant adjective (I9) and status checks intact.
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT FROM pg_constraint WHERE conrelid='loc_private.loc_forms'::regclass
        AND conname='loc6_code_gender'
    ) THEN
        ALTER TABLE loc_private.loc_forms
            DROP CONSTRAINT IF EXISTS loc_forms_code_check,
            DROP CONSTRAINT IF EXISTS loc_forms_check1,
            ADD CONSTRAINT loc6_code_gender CHECK (
                (code IN ('M', 'N', 'F') AND gender=code)
                OR (code='MF' AND gender='M')
                OR (code='IL' AND gender='F')
                OR (code IN ('A', 'PT', 'I') AND gender='')
            );
    END IF;
END $$;

-- Keep every supported source occurrence, including exact duplicate lines.
-- A lexical key can have many classifier IDs and many unrelated paradigms.
CREATE TABLE IF NOT EXISTS loc_private.inventory (
    word varchar(50) NOT NULL,
    type char(1) NOT NULL,
    gender text NOT NULL,
    syllables smallint NOT NULL,
    rhyme varchar(10) NOT NULL,
    first_letter char(1) NOT NULL,
    marked text NOT NULL,
    code text NOT NULL,
    model text NOT NULL,
    restrictions text NOT NULL,
    CHECK ((code IN ('V', 'VT') AND type = 'V' AND gender = '')
        OR (code IN ('A', 'PT', 'I') AND type = 'A' AND gender = '')
        OR (code IN ('M', 'MF', 'F', 'N', 'IL') AND type = 'N' AND gender IN ('M','F','N')))
);

CREATE MATERIALIZED VIEW IF NOT EXISTS loc_private.active_keys AS
SELECT DISTINCT word, type, gender, syllables, rhyme, first_letter
FROM loc_private.inventory;
-- Reject inconsistent base-form metadata for a key instead of choosing one row.
CREATE UNIQUE INDEX IF NOT EXISTS active_keys_identity
    ON loc_private.active_keys(word, type, gender);

-- Durable queue for the external classifier. A retry must retain the first batch.
CREATE TABLE IF NOT EXISTS loc_private.loc6_added_ids (id bigint PRIMARY KEY);

CREATE OR REPLACE FUNCTION loc_private.activate_loc6() RETURNS void
LANGUAGE plpgsql SECURITY INVOKER SET search_path = pg_catalog, pg_temp AS $$
BEGIN
    LOCK TABLE public.words IN SHARE ROW EXCLUSIVE MODE;
    DELETE FROM loc_private.inventory;
    INSERT INTO loc_private.inventory
    SELECT word, type, coalesce(gender, ''), syllables, rhyme, first_letter,
           marked, code, model, restrictions
    FROM pg_temp.loc_input;
    IF (SELECT count(DISTINCT type) FROM loc_private.inventory) <> 3 OR EXISTS (
        SELECT FROM (SELECT * FROM loc_private.inventory WHERE type <> 'V') i
        FULL JOIN loc_private.loc_forms f USING (marked, code, model, restrictions, word, gender)
        WHERE i.code IS NULL OR f.code IS NULL
    ) THEN
        RAISE check_violation USING MESSAGE = 'Incomplete or inconsistent LOC inventory and paradigms';
    END IF;
    REFRESH MATERIALIZED VIEW loc_private.active_keys;
    REFRESH MATERIALIZED VIEW loc_private.loc_consensus;

    -- Missing keys only. Keep existing rows, classifier scores and revisions intact.
    WITH added AS (
        INSERT INTO public.words(word, type, gender, syllables, rhyme, first_letter)
        SELECT k.word, k.type, nullif(k.gender, ''), k.syllables, k.rhyme, k.first_letter
        FROM loc_private.active_keys k
        WHERE NOT EXISTS (
            SELECT FROM public.words w
            WHERE w.word = k.word AND w.type = k.type AND coalesce(w.gender::text, '') = k.gender
        )
        ORDER BY k.word COLLATE "C", k.type, k.gender
        RETURNING id
    )
    INSERT INTO loc_private.loc6_added_ids SELECT id FROM added;
END $$;
REVOKE ALL ON FUNCTION loc_private.activate_loc6() FROM PUBLIC;

-- Include unresolved entries for crossword and classification clients.
CREATE OR REPLACE VIEW public.loc_words WITH (security_invoker = true) AS
SELECT w.id, w.word, w.type, w.gender, k.syllables, k.rhyme, k.first_letter,
       CASE WHEN w.type = 'N' THEN c.singular END AS articulated,
       CASE WHEN w.type = 'A' THEN c.singular END AS feminine,
       CASE WHEN w.type = 'N' THEN c.singular_syllables END AS articulated_syllables,
       w.rarity_level,
       CASE WHEN w.type = 'A' THEN c.singular_syllables END AS feminine_syllables
FROM public.words w
JOIN loc_private.active_keys k
     ON k.word = w.word AND k.type = w.type AND k.gender = coalesce(w.gender::text, '')
LEFT JOIN loc_private.loc_consensus c
     ON k.type <> 'V' AND c.word = k.word AND c.gender = k.gender;

CREATE OR REPLACE VIEW public.generation_words WITH (security_invoker = true) AS
SELECT * FROM public.loc_words
WHERE word NOT LIKE '%-%' AND (type = 'V' OR articulated IS NOT NULL OR feminine IS NOT NULL);

DO $$
DECLARE grantee name;
BEGIN
    FOR grantee IN SELECT rolname FROM pg_roles WHERE rolname IN ('anon', 'authenticated', 'service_role') LOOP
        EXECUTE format('REVOKE ALL ON public.loc_words, loc_private.inventory, loc_private.loc6_added_ids, loc_private.active_keys FROM %I', grantee);
        EXECUTE format('GRANT SELECT ON public.loc_words, loc_private.active_keys TO %I', grantee);
    END LOOP;
END $$;
