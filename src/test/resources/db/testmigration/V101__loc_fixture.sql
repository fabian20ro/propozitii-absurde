-- H2 fixture of the generation_words result. The PostgreSQL migration and
-- materialized consensus are exercised separately by scripts/rehearse-loc.sh.
CREATE TABLE IF NOT EXISTS generation_words AS SELECT * FROM words;
-- V100 predates the strict 5-7-5 check. Replace its miscounted forms.
UPDATE generation_words SET articulated_syllables=4 WHERE word IN ('călătorie','întâmplare');

INSERT INTO generation_words
    (id, word, type, gender, syllables, rhyme, first_letter, articulated, feminine,
     articulated_syllables, rarity_level, feminine_syllables)
VALUES
    (101,'locomotivă','N','F',5,'ivă','l','locomotiva',NULL,5,2,NULL),
    (102,'motocicletă','N','F',5,'etă','m','motocicleta',NULL,5,2,NULL),
    (103,'calculator','N','N',4,'tor','c','calculatorul',NULL,5,3,NULL),
    (104,'televizor','N','N',4,'zor','t','televizorul',NULL,5,3,NULL),
    (105,'barem','N','N',2,'rem','b','baremul',NULL,3,3,NULL),
    (106,'miraculos','A',NULL,4,'los','m',NULL,'miraculoasă',NULL,3,5),
    (107,'respiră','V',NULL,3,'iră','r',NULL,NULL,NULL,3,NULL),
    (108,'caricatură','N','F',5,'ură','c','caricatura',NULL,5,4,NULL),
    (109,'fată','N','F',2,'ată','f','fata',NULL,2,4,NULL),
    (110,'invizibil','A',NULL,4,'bil','i',NULL,'invizibilă',NULL,4,5),
    (111,'ascultă','V',NULL,3,'ltă','a',NULL,NULL,NULL,4,NULL);
