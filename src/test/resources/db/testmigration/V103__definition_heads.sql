CREATE VIEW IF NOT EXISTS generation_heads AS
SELECT id, word, rarity_level FROM generation_words WHERE type='N';
