COPY (
    SELECT w.id, w.word, w.type, w.gender, w.rarity_level, a.id IS NOT NULL AS added
    FROM public.loc_words w
    LEFT JOIN loc_private.loc6_added_ids a ON a.id = w.id
    ORDER BY w.id
) TO STDOUT WITH (FORMAT csv, HEADER);
