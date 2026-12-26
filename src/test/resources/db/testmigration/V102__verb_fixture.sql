-- H2 projection of V9. Deliberately keep lemmas separate from surfaces.
DELETE FROM generation_words WHERE type='V';
CREATE TABLE IF NOT EXISTS generation_verbs (
    id int, lemma varchar, rarity_level int, tense varchar, word varchar,
    syllables int, rhyme varchar, prefix varchar
);
INSERT INTO generation_verbs VALUES
    (1010,'marca',2,'present','marchează',3,'ază','ma'),
    (1011,'merge',1,'present','merge',2,'rge','me'),
    (107,'citi',3,'present','citește',3,'ște','ci'),
    (111,'asculta',4,'present','ascultă',3,'ltă','as'),
    (1011,'merge',1,'imperfect','mergea',2,'gea','me'),
    (1015,'fugi',2,'imperfect','fugea',2,'gea','fu'),
    (1012,'fugi',2,'imperfect','fugea',2,'gea','fu'),
    (1013,'vedea',2,'imperfect','vedea',2,'dea','ve'),
    (1014,'cădea',2,'imperfect','cădea',2,'dea','că'),
    (107,'citi',3,'imperfect','citea',2,'tea','ci');

INSERT INTO generation_words (id, word, type, syllables, rhyme, first_letter, feminine, rarity_level, feminine_syllables)
VALUES (112, 'vesel', 'A', 2, 'sel', 'v', 'veselă', 2, 3);

INSERT INTO generation_words (id, word, type, syllables, rhyme, first_letter, rarity_level)
SELECT DISTINCT id, lemma, 'V', CASE WHEN lemma='asculta' THEN 3 ELSE 2 END,
       RIGHT(lemma,3), LEFT(lemma,1), rarity_level FROM generation_verbs;
