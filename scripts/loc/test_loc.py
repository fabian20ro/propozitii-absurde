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
