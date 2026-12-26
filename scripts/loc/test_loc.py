import unittest
from loc import resolve


class LocTest(unittest.TestCase):
    def test_barem(self):
        lexemes = [(1, "bar'em", "N", "1"), (2, "bar'em", "N", "24")]
        forms = [
            (1, 21, "baremul"),
            (1, 19, "bareme"),
            (1, 23, "baremele"),
            (2, 21, "baremul"),
            (2, 19, "baremuri"),
            (2, 23, "baremurile"),
        ]
        rows = list(
            resolve(["bar'em N 1", "b'arem I 1", "bar'em N 24"], lexemes, forms)
        )
        self.assertEqual(
            [row[6:9] for row in rows],
            [("baremul", "bareme", "baremele"), ("baremul", "baremuri", "baremurile")],
        )

    def test_exact_key_and_restrictions(self):
        rows = list(
            resolve(
                [
                    "m'ărN 8",
                    "m'ăr M 26",
                    "'ou N 48",
                    "f'ată F 17",
                    "n'egru A 98",
                    "z'ahăr N 29 S",
                    "apl'auze F 168 P",
                    "mar N 8",
                    "m'ăr N 999",
                ],
                [
                    (1, "m'ăr", "N", "8"),
                    (2, "m'ăr", "M", "26"),
                    (3, "'ou", "N", "48"),
                    (4, "f'ată", "F", "17"),
                    (5, "n'egru", "A", "98"),
                    (6, "other", "N", "29"),
                    (7, "other", "F", "168"),
                ],
                [
                    (1, 19, "mere"),
                    (2, 3, "meri"),
                    (3, 19, "ouă"),
                    (4, 13, "fata"),
                    (5, 33, "neagră"),
                    (5, 27, "negri"),
                    (5, 35, "negre"),
                ],
            )
        )
        self.assertEqual([r[7] for r in rows[:3]], ["mere", "meri", "ouă"])
        self.assertEqual(rows[3][6], "fata")
        self.assertEqual(rows[4][6:9], ("neagră", "negri", "negre"))
        self.assertEqual(rows[5][-1], "missing,forbidden,forbidden")
        self.assertEqual(rows[6][-1], "forbidden,missing,missing")
        self.assertEqual(rows[7][7], "")
        self.assertEqual(rows[8][-1], "unknown_model,unknown_model,unknown_model")

    def test_dump_uses_marked_form_and_rejects_conflicting_variants(self):
        from loc import extract

        dump = [
            r"INSERT INTO `Lexeme` VALUES (1,'m\'ăr','măr','mar','răm',1,'a,b',0,1,1,'','',0,0,'N','8','',0,'',0,0,1,1);",
            r"INSERT INTO `InflectedForm` VALUES (1,'m\'ere','mere','mere',1,19,0,1,0,0),(2,'x','x','x',1,19,1,1,0,0);",
        ]
        (row,) = extract(["m'ăr N 8"], dump, {"mere", "x"})
        self.assertEqual(row[-1], "missing,ambiguous,missing")

    def test_canonical_classes(self):
        rows = list(
            resolve(
                ["adsorb'it A 2", "afui'ere F 107", "stud'ent MF 2"],
                [
                    (1, "adsorb'it", "PT", "2"),
                    (2, "afui'ere", "IL", "107"),
                    (3, "stud'ent", "A", "2"),
                ],
                [(1, 33, "adsorbită"), (2, 13, "afuierea"), (3, 29, "studentul")],
            )
        )
        self.assertEqual([r[6] for r in rows], ["adsorbită", "afuierea", ""])

    def test_stripped_spelling_never_resolves_by_guessing(self):
        (row,) = resolve(
            ["fata F 17"],
            [(1, "f'ată", "F", "17"), (2, "f'ață", "F", "17")],
            [(1, 13, "fata"), (2, 13, "fața")],
        )
        self.assertEqual(row[-1], "ambiguous,ambiguous,ambiguous")

    def test_invariant_adjective_does_not_turn_I1_into_a_noun(self):
        rows = list(
            resolve(
                ["bleu I 9", "b'arem I 1"], [(1, "bleu", "I", "9")], [(1, 84, "bleu")]
            )
        )
        self.assertEqual(
            rows,
            [("bleu", "I", "9", "", "bleu", "", "bleu", "bleu", "bleu", "ok,ok,ok")],
        )

    def test_coverage_counts_variants_and_spellings_separately(self):
        from loc_report import summarize

        rows = [
            (
                "bar'em",
                "N",
                str(model),
                "",
                "barem",
                "N",
                "baremul",
                "",
                "",
                "ok,missing,missing",
            )
            for model in (1, 24)
        ]
        self.assertEqual(summarize(rows)["singular"], (2, 1))
        self.assertEqual(summarize(rows)["complete"], (0, 0))

    def test_inventory_preserves_uninflected_entries_and_attached_codes(self):
        from loc import parse

        self.assertEqual(
            parse("electrocardiogr'aficA 10"), ("electrocardiogr'afic", "A", "10", "")
        )
        self.assertEqual(parse("b'arem I 1"), ("b'arem", "I", "1", ""))
        self.assertEqual(parse("cop'ilMF 2 S"), ("cop'il", "MF", "2", "S"))

    def test_neuter_agreement_by_number(self):
        from loc import agree

        (adjective,) = resolve(
            ["cor'ect A 2"],
            [(1, "cor'ect", "A", "2")],
            [(1, 33, "corectă"), (1, 27, "corecți"), (1, 35, "corecte")],
        )
        self.assertEqual(agree(adjective, "N", plural=False), ("corect", "ok"))
        self.assertEqual(agree(adjective, "N", plural=True), ("corecte", "ok"))
        self.assertEqual(agree(adjective, "M", plural=True), ("corecți", "ok"))
        self.assertEqual(agree(adjective, "F", plural=False), ("corectă", "ok"))

    def test_combined_flags_preserve_case_and_block_plural(self):
        (row,) = resolve(
            ["c'on M 1-oa ASv"],
            [(1, "c'on", "M", "1-oa")],
            [(1, 5, "conul"), (1, 3, "coni"), (1, 7, "conii")],
        )
        self.assertEqual(row[:4], ("c'on", "M", "1-oa", "ASv"))
        self.assertEqual(row[6:], ("conul", "", "", "ok,forbidden,forbidden"))

    def test_articulation_flags_are_independent_of_number(self):
        rows = list(
            resolve(
                ["f'ată F 17 A", "f'ată F 17 E"],
                [(1, "f'ată", "F", "17")],
                [(1, 13, "fata"), (1, 11, "fete"), (1, 15, "fetele")],
            )
        )
        self.assertEqual(rows[0][6:], ("fata", "", "fetele", "ok,forbidden,ok"))
        self.assertEqual(rows[1][6:], ("", "fete", "", "forbidden,ok,forbidden"))

    def test_participle_and_long_infinitive_keep_source_classes(self):
        rows = list(
            resolve(
                ["abord'at PT 2", "afui'ere IL 107"],
                [(1, "abord'at", "PT", "2"), (2, "afui'ere", "IL", "107")],
                [(1, 33, "abordată"), (2, 13, "afuierea")],
            )
        )
        self.assertEqual(
            [(r[1], r[5], r[6]) for r in rows],
            [("PT", "", "abordată"), ("IL", "F", "afuierea")],
        )

    def test_duplicates_keep_source_rows_but_resolve_once_per_paradigm(self):
        from loc import prepare

        inventory, forms, duplicates = prepare(
            ["'albă F 1", "'albă F 1", "b'arem I 8"], [], set()
        )
        self.assertEqual(len(inventory), 3)
        self.assertEqual(len(forms), 1)
        self.assertEqual(duplicates, [("'albă", "F", "1", "", 2)])

    def test_import_reads_loc6_base_and_inflections_together(self):
        from loc import prepare_archives
        from io import BytesIO
        from zipfile import ZipFile

        def archive(name, contents):
            data = BytesIO()
            with ZipFile(data, "w") as out:
                out.writestr(name, contents)
            data.seek(0)
            return data

        base = archive("loc-baza-6.0.txt", "stud'ent M 3\nstud'entă F 1\n")
        forms = archive("loc-flexiuni-6.0.txt", "studentul\n")
        dump = [
            r"INSERT INTO `Lexeme` VALUES (1,'stud\'ent','student','student','tneduts',1,'',0,1,1,'','',0,0,'M','3','',0,'',0,0,1,1);",
            r"INSERT INTO `InflectedForm` VALUES (1,'stud\'entul','studentul','studentul',1,5,0,1,0,0),(2,'bad','bad','bad',1,3,0,1,0,0);",
        ]
        inventory, rows, duplicates = prepare_archives(base, forms, dump)
        self.assertEqual(len(inventory), 2)
        self.assertEqual(rows[0][6:9], ("studentul", "", ""))
        self.assertEqual(duplicates, [])

    def test_recordman_preserves_both_loc6_plurals(self):
        from loc import prepare

        inventory = {
            "recordmanul",
            "recordmani",
            "recordmanii",
            "recordmeni",
            "recordmenii",
        }
        dump = [
            r"INSERT INTO `Lexeme` VALUES (1,'rec\'ordman','recordman','recordman','namdrocer',1,'',0,1,1,'','',0,0,'M','1','',0,'',0,0,1,1);",
            r"INSERT INTO `InflectedForm` VALUES (1,'recordmani','recordmani','recordmani',1,3,0,1,0,0);",
        ]
        _, rows, _ = prepare(["rec'ordman M 1", "rec'ordman MF 21.1"], dump, inventory)
        self.assertEqual(rows[0][7], "recordmani")
        self.assertEqual(rows[1][6:9], ("recordmanul", "recordmeni", "recordmenii"))
        _, rows, _ = prepare(["rec'ordman MF 21.1"], dump, inventory - {"recordmeni"})
        self.assertEqual(rows[0][7], "")

    def test_gender_limited_and_invariant_non_adjectives_stay_out_of_resolution(self):
        lexemes = [(1, "aduct'or", "AM", "1"), (2, "b'arem", "I", "8")]
        forms = [(1, 5, "aductorul"), (2, 84, "barem")]
        self.assertEqual(
            list(resolve(["aduct'or AM 1", "b'arem I 8"], lexemes, forms)), []
        )

    def test_coverage_counts_original_occurrences_but_filters_hyphenated_generation(
        self,
    ):
        from loc_report import summarize

        rows = [
            (
                "bingo-keno",
                "N",
                "77",
                "S",
                "bingo-keno",
                "N",
                "bingo-kenoul",
                "",
                "",
                "ok,forbidden,forbidden",
            ),
            ("'albă", "F", "1", "", "albă", "F", "alba", "albe", "albele", "ok,ok,ok"),
        ]
        counts = summarize(rows, {("'albă", "F", "1", ""): 2})
        self.assertEqual(counts["total"], (3, 2))
        self.assertEqual(counts["eligible"], (2, 1))
