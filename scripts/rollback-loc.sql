-- After reverting all consumers. Preserve every public.words row, including new IDs.
BEGIN;
DROP VIEW IF EXISTS public.generation_heads;
DROP VIEW IF EXISTS loc_private.blocked_heads;
DROP VIEW IF EXISTS public.generation_verbs;
DROP TABLE IF EXISTS loc_private.verb_slots;
DROP VIEW IF EXISTS public.generation_words;
DROP MATERIALIZED VIEW IF EXISTS loc_private.generation_forms;
DROP VIEW IF EXISTS public.loc_words;
DROP FUNCTION IF EXISTS loc_private.load_loc6_inventory();
DROP FUNCTION IF EXISTS loc_private.activate_loc6();
DROP MATERIALIZED VIEW IF EXISTS loc_private.active_keys;
DROP TABLE IF EXISTS loc_private.inventory;
DROP MATERIALIZED VIEW IF EXISTS loc_private.loc_consensus;
DROP TABLE IF EXISTS loc_private.loc_forms;
-- Keep loc_private.loc6_added_ids so the classifier can still identify inserted IDs.
COMMIT;
