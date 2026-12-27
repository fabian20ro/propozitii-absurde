BEGIN;
-- Any articulated-only or plural-only paradigm vetoes a bare singular.
-- Keep the restricted keys private and leave words RLS on the invoker.
CREATE INDEX IF NOT EXISTS loc_blocked_heads ON loc_private.loc_forms(word, gender)
WHERE restrictions LIKE '%A%' OR restrictions LIKE '%P%';

CREATE OR REPLACE VIEW loc_private.blocked_heads AS
SELECT word, gender FROM loc_private.loc_forms
WHERE restrictions LIKE '%A%' OR restrictions LIKE '%P%';

CREATE OR REPLACE VIEW public.generation_heads WITH (security_invoker = true) AS
SELECT w.id, w.word, w.rarity_level
FROM public.generation_words w
WHERE w.type = 'N' AND NOT EXISTS (
    SELECT FROM loc_private.blocked_heads b
    WHERE b.word = w.word AND b.gender = w.gender::text
);

DO $$
DECLARE grantee name;
BEGIN
    FOR grantee IN SELECT rolname FROM pg_roles WHERE rolname IN ('anon', 'authenticated', 'service_role') LOOP
        EXECUTE format('REVOKE ALL ON public.generation_heads, loc_private.blocked_heads FROM %I', grantee);
        EXECUTE format('GRANT SELECT ON public.generation_heads, loc_private.blocked_heads TO %I', grantee);
    END LOOP;
END $$;
COMMIT;
