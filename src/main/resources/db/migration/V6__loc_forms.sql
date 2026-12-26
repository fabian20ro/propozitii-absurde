-- Full paradigms and import metadata stay outside the PostgREST public schema.
CREATE SCHEMA IF NOT EXISTS loc_private;
REVOKE ALL ON SCHEMA loc_private FROM PUBLIC;
CREATE TABLE IF NOT EXISTS loc_private.loc_forms (
    marked text NOT NULL,
    code text NOT NULL CHECK (code IN ('M', 'F', 'N', 'MF', 'A', 'I')),
    model text NOT NULL CHECK (code <> 'I' OR model = '9'),
    restrictions text NOT NULL,
    word text NOT NULL,
    gender text NOT NULL CHECK (gender = CASE code WHEN 'MF' THEN 'M' WHEN 'A' THEN '' WHEN 'I' THEN '' ELSE code END),
    singular text CHECK (singular <> ''),
    form2 text CHECK (form2 <> ''),
    form3 text CHECK (form3 <> ''),
    status text NOT NULL,
    singular_syllables smallint,
    PRIMARY KEY (marked, code, model, restrictions),
    CHECK ((split_part(status, ',', 1) = 'ok') = (singular IS NOT NULL)),
    CHECK ((split_part(status, ',', 2) = 'ok') = (form2 IS NOT NULL)),
    CHECK ((split_part(status, ',', 3) = 'ok') = (form3 IS NOT NULL)),
    CHECK ((singular IS NULL) = (singular_syllables IS NULL))
);

CREATE MATERIALIZED VIEW IF NOT EXISTS loc_private.loc_consensus AS
SELECT word, gender, min(singular) AS singular, min(singular_syllables) AS singular_syllables
FROM loc_private.loc_forms
GROUP BY word, gender
-- No arbitrary variant. A single unresolved paradigm blocks this lexical key.
HAVING count(*) = count(singular) AND min(singular) = max(singular)
   AND count(*) = count(singular_syllables) AND min(singular_syllables) = max(singular_syllables);
CREATE UNIQUE INDEX IF NOT EXISTS loc_consensus_key ON loc_private.loc_consensus(word, gender);

CREATE OR REPLACE VIEW public.generation_words WITH (security_invoker = true) AS
SELECT w.id, w.word, w.type, w.gender, w.syllables, w.rhyme, w.first_letter,
       CASE WHEN w.type = 'N' THEN c.singular END AS articulated,
       CASE WHEN w.type = 'A' THEN c.singular END AS feminine,
       CASE WHEN w.type = 'N' THEN c.singular_syllables END AS articulated_syllables,
       w.rarity_level,
       CASE WHEN w.type = 'A' THEN c.singular_syllables END AS feminine_syllables
FROM public.words w
JOIN loc_private.loc_consensus c ON c.word = w.word AND c.gender = coalesce(w.gender::text, '')
WHERE (w.type = 'N' AND w.gender IS NOT NULL) OR (w.type = 'A' AND w.gender IS NULL)
UNION ALL
SELECT id, word, type, gender, syllables, rhyme, first_letter,
       articulated, feminine, articulated_syllables, rarity_level, feminine_syllables
FROM public.words
WHERE type = 'V';

-- Invoker rights preserve words RLS. No USAGE on the private schema is needed
-- to query the view, and the original words grants are never changed.
DO $$
DECLARE grantee name;
BEGIN
    FOR grantee IN SELECT rolname FROM pg_roles WHERE rolname IN ('anon', 'authenticated', 'service_role') LOOP
        EXECUTE format('REVOKE ALL ON public.generation_words, loc_private.loc_forms, loc_private.loc_consensus FROM %I', grantee);
        EXECUTE format('GRANT SELECT ON loc_private.loc_consensus, public.generation_words TO %I', grantee);
    END LOOP;
END $$;
