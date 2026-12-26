-- After reverting BOTH consumers. Retain the source artifact for re-import.
BEGIN;
DROP VIEW IF EXISTS public.generation_words;
DROP MATERIALIZED VIEW IF EXISTS loc_private.loc_consensus;
DROP TABLE IF EXISTS loc_private.loc_forms;
DROP SCHEMA IF EXISTS loc_private;
COMMIT;
