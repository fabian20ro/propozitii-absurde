import unittest

from audit import Evidence
from verbs import resolve


class VerbTest(unittest.TestCase):
    def test_exact_present_and_imperfect(self):
        key = ("fug'i", "V", "311", "")
        evidence = Evidence(
            [(1, *key)],
            [(1, 49, "fugi"), (1, 56, "fuge"), (1, 68, "fugea")],
            {"fugi", "fuge", "fugea"},
        )
        result = resolve(key, evidence)
        self.assertEqual(result["key"], key)
        self.assertEqual(
            result["present"], {"slot": 56, "status": "ok", "candidates": ["fuge"]}
        )
        self.assertEqual(
            result["imperfect"], {"slot": 68, "status": "ok", "candidates": ["fugea"]}
        )

    def test_multiple_candidates_are_preserved_without_choosing_one(self):
        for key, options in [
            (("f'i", "V", "339", ""), ["e", "este", "îi"]),
            (("mânc'a", "VT", "11", ""), ["mâncă", "mănâncă"]),
        ]:
            evidence = Evidence(
                [(1, *key)], [(1, 56, w) for w in reversed(options)], set(options)
            )
            row = resolve(key, evidence)
            self.assertEqual(row["present"]["status"], "ambiguous")
            self.assertEqual(row["present"]["candidates"], options)
            self.assertEqual(row["imperfect"]["status"], "no_slot")

    def test_only_exact_witnesses_survive(self):
        key = ("șt'i", "VT", "340", "")
        evidence = Evidence(
            [(1, *key), (2, "șt'i", "V", "340", ""), (3, *key[:3], "U")],
            [(1, 56, "știe"), (1, 56, "stie"), (2, 56, "alt"), (3, 56, "alta")],
            {"știe", "alt", "alta"},
        )
        row = resolve(key, evidence)
        self.assertEqual(row["present"]["candidates"], ["știe"])
        self.assertEqual(row["witnesses"], {"56": {"știe": [1]}, "68": {}})
        self.assertEqual(
            resolve(("ști", "VT", "340", ""), evidence)["present"]["status"],
            "no_lexeme",
        )

    def test_restrictions_apply_per_tense_no_infinitive_fallback(self):
        for flag, expected in [
            ("T", ("forbidden", "ok")),
            ("P", ("forbidden", "forbidden")),
            ("U", ("ok", "ok")),
            ("I", ("ok", "ok")),
        ]:
            key = ("x", "V", "3", flag)
            evidence = Evidence([(1, *key)], [(1, 56, "a"), (1, 68, "b")], {"a", "b"})
            row = resolve(key, evidence)
            self.assertEqual(
                (row["present"]["status"], row["imperfect"]["status"]), expected
            )
            if flag in ("P", "T"):
                self.assertEqual(row["present"]["candidates"], [])
                self.assertEqual(row["witnesses"]["56"], {})
        with self.assertRaises(ValueError):
            resolve(("x", "A", "3", ""), evidence)


class CommandTest(unittest.TestCase):
    def test_extract_from_pinned_archives_without_rehearsal(self):
        import gzip
        import hashlib
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from zipfile import ZipFile

        from verbs import run

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, text in [
                ("baza", "m'erge V 653\nm'erge N 4\ncânt'a VT 3"),
                ("flexiuni", "merge\nmergea\ncântă\ncânta\nalt"),
            ]:
                with ZipFile(root / f"loc-{name}-6.0.zip", "w") as archive:
                    archive.writestr(f"loc-{name}-6.0.txt", text)
            with gzip.open(root / "dex.sql.gz", "wt") as f:
                for i, base, pos, model, stale in [
                    (1, "m'erge", "V", "653", 0),
                    (2, "cânt'a", "VT", "3", 0),
                    (3, "m'erge", "V", "653", 1),
                ]:
                    marked = base.replace("'", "\\'")
                    f.write(
                        f"INSERT INTO `Lexeme` VALUES ({i},'{marked}',"
                        + "0," * 12
                        + f"'{pos}','{model}','',{stale},0,0,0,0,0);\n"
                    )
                for i, (ident, slot, word, cut) in enumerate(
                    [
                        (1, 56, "merge", 0),
                        (1, 68, "mergea", 0),
                        (2, 56, "cântă", 0),
                        (2, 68, "cânta", 0),
                        (3, 56, "alt", 0),
                        (1, 56, "alt", 1),
                    ]
                ):
                    f.write(
                        f"INSERT INTO `InflectedForm` VALUES ({i},'x','{word}','x',{ident},{slot},0,0,0,{cut});\n"
                    )
            pins = {
                p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                for p in root.iterdir()
            }
            summary = run(root, pins)
            output = root / "loc-verbs.jsonl"
            rows = list(map(json.loads, output.read_text().splitlines()))
            self.assertEqual([r["word"] for r in rows], ["cânta", "merge"])
            self.assertEqual(summary["paradigms"]["present"], {"ok": 2})
            self.assertEqual(summary["consensus"]["present"], {"ok": 2})
            self.assertEqual(rows[1]["present"]["unanimous"], "merge")
            self.assertEqual(rows[0]["imperfect"]["unanimous"], "cânta")
            self.assertEqual(rows[1]["paradigms"][0]["witnesses"]["56"], {"merge": [1]})
            before = output.read_bytes()
            (root / "dex.sql.gz").write_bytes(b"corrupt")
            with self.assertRaisesRegex(ValueError, "SHA256"):
                run(root, pins)
            self.assertEqual(output.read_bytes(), before)


class SpellingReportTest(unittest.TestCase):
    def test_inventa_conflicts_only_at_present_regardless_of_order(self):
        from verbs import spelling_report

        a, b = ("invent'a", "VT", "3", ""), ("invent'a", "VT", "201", "")
        ev = Evidence(
            [(1, *a), (2, *b)],
            [
                (1, 56, "inventă"),
                (2, 56, "inventează"),
                (1, 68, "inventa"),
                (2, 68, "inventa"),
            ],
            {"inventă", "inventează", "inventa"},
        )
        row = spelling_report("inventa", [a, b], ev)
        self.assertEqual(row, spelling_report("inventa", [b, a], ev))
        self.assertEqual(row["present"], {"unanimous": None, "issues": ["conflict"]})
        self.assertEqual(row["imperfect"], {"unanimous": "inventa", "issues": []})
        self.assertEqual(len(row["paradigms"]), 2)

    def test_partial_and_ambiguous_evidence_preserves_every_reason(self):
        from verbs import spelling_report

        a, b = ("ave'a", "V", "514-aux", ""), ("ave'a", "VT", "514", "")
        ev = Evidence(
            [(1, *a), (2, *b)],
            [(1, 56, "a"), (1, 56, "ar"), (2, 56, "are"), (2, 68, "avea")],
            {"a", "ar", "are", "avea"},
        )
        row = spelling_report("avea", [a, b], ev)
        self.assertEqual(row["present"], {"unanimous": None, "issues": ["ambiguous"]})
        self.assertEqual(row["imperfect"], {"unanimous": None, "issues": ["no_slot"]})
        unknown = ("ave'a", "VT", "other", "")
        self.assertEqual(
            spelling_report("avea", [a, unknown], ev)["present"]["issues"],
            ["ambiguous", "no_lexeme"],
        )
