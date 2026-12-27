import unittest

from audit import Evidence
from nominals import NominalEvidence


class NominalTest(unittest.TestCase):
    def test_articled_only_applies_to_one_paradigm_and_role(self):
        m = ("x", "M", "1", "ASv")
        n = ("x", "N", "1", "")
        index = NominalEvidence(
            Evidence(
                [(8, *m), (6, *n), (2, *m)],
                [(8, 1, "x"), (6, 17, "x"), (2, 5, "xul"), (8, 5, "xul")],
                {"x", "xul"},
            )
        )
        self.assertEqual(index.inspect(m, 1, "x")["status"], "restricted")
        self.assertEqual(index.inspect(n, 17, "x")["status"], "exact")
        result = index.inspect(m, 5, "xul")
        self.assertEqual(result["status"], "exact")
        self.assertEqual(result["sources"], [dict(key=m, forms={"xul": [2, 8]})])

    def test_related_keys_are_diagnostics_only_and_must_allow_the_slot(self):
        key = ("ș'a", "IL", "1-a", "S")
        other = ("ș'a", "F", "1-a", "")
        lexemes = [
            (1, *other),
            (2, *other[:3], "P"),
            (3, *other[:3], "E"),
            (4, *other[:3], "Z"),
            (5, "s'a", "F", "1-a", ""),
            (6, "șa", "F", "1-a", ""),
            (7, "ș'a", "AF", "1-a", ""),
            (8, "ș'a", "F", "1", ""),
        ]
        index = NominalEvidence(
            Evidence(
                lexemes,
                [(1, 13, "șaua")] + [(i, 13, "x") for i in range(2, 9)],
                {"șaua", "x"},
            )
        )
        result = index.inspect(key, 13, "șaua")
        self.assertEqual(result["status"], "related_class_flags")
        self.assertEqual(result["sources"], [dict(key=other, forms={"șaua": [1]})])
        self.assertEqual(
            index.inspect((*key[:3], "Z"), 13, "șaua")["status"], "unknown_flags"
        )

    def test_conflicting_support_never_selects_a_winner_or_fills_a_gap(self):
        key = ("x", "PT", "5", "")
        alt = ("x", "A", "5", "")
        index = NominalEvidence(
            Evidence(
                [(1, *key), (2, *alt)],
                [(1, 33, "y"), (2, 33, "z"), (2, 25, "x")],
                {"x", "y", "z"},
            )
        )
        self.assertEqual(index.inspect(key, 33, "y")["status"], "ambiguous")
        self.assertEqual(index.inspect(key, 25, None)["status"], "unfilled")
        self.assertEqual(index.inspect(key, 25, "z")["status"], "mismatch")
        self.assertEqual(
            index.inspect(("x", "MF", "5", ""), 29, "y")["status"], "no_family"
        )
        self.assertEqual(index.inspect(key, 33, None)["status"], "ambiguous")

    def test_report_counts_ids_once_and_separates_form_from_count_conflicts(self):
        import json
        from io import StringIO

        from nominals import report

        a, b = ("x", "A", "1", ""), ("x", "A", "2", "S")
        rows = [[str(i), "x", "A", "", "4", "f"] for i in [3, 4]]
        evidence = Evidence(
            [(1, *a), (2, *b)],
            [(1, 25, "x"), (2, 25, "x"), (1, 33, "y"), (2, 33, "z")],
            {"x", "y", "z"},
        )
        for value, count, reason, status in [
            ("z", 1, "form_conflict", "conflict"),
            ("y", 2, "count_conflict", "mismatch"),
            (None, None, "missing_form", "unfilled"),
        ]:
            details = StringIO()
            result = report(
                rows,
                {("x", "A", ""): [a, b]},
                {a: ("y", None, None, 1), b: (value, None, None, count)},
                evidence,
                details,
            )
            self.assertEqual(result["exclusions"], {reason: 2})
            self.assertEqual(result["excluded"]["feminine"], {status: 2})
            self.assertEqual(result["excluded"]["masculine_neuter"], {"exact": 2})
            self.assertEqual(
                [r["id"] for r in map(json.loads, details.getvalue().splitlines())],
                ["3", "4"],
            )

    def test_command_validates_snapshot_and_keeps_private_evidence_out_of_totals(self):
        import gzip
        import hashlib
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from zipfile import ZipFile

        from nominals import run

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, text in [
                ("baza", "exemplu N 1"),
                ("flexiuni", "exemplu\nexemplul"),
            ]:
                with ZipFile(root / f"loc-{name}-6.0.zip", "w") as archive:
                    archive.writestr(f"loc-{name}-6.0.txt", text)
            with gzip.open(root / "dex.sql.gz", "wt") as f:
                f.write(
                    "INSERT INTO `Lexeme` VALUES (2,'exemplu',"
                    + "0," * 12
                    + "'N','1','S',0,0,0,0,0,0);\n"
                )
                f.write(
                    "INSERT INTO `InflectedForm` VALUES (1,'exemplu','exemplu','',2,17,0,0,0,0);\n"
                )
            (root / "import-loc.sql").write_text(
                "COPY pg_temp.loc_input FROM STDIN;\nexemplu\tN\tN\t3\tplu\tex\texemplu\tN\t1\t\n\\.\n"
                "COPY loc_private.loc_forms FROM STDIN;\nexemplu\tN\t1\t\texemplu\tN\texemplul\t\\N\t\\N\t3\t3\n\\.\n"
            )
            (root / "loc6-rehearsal").mkdir()
            source = root / "loc6-rehearsal/rebus-source.csv"
            source.write_text(
                "id,word,type,gender,rarity_level,added\n1,exemplu,N,N,4,t\n"
            )
            pins = {
                p.relative_to(root).as_posix(): hashlib.sha256(
                    p.read_bytes()
                ).hexdigest()
                for p in root.rglob("*")
                if p.is_file()
            }
            summary = run(root, pins)
            self.assertEqual(
                summary["eligible"],
                {"head": {"related_flags": 1}, "definite": {"no_slot": 1}},
            )
            self.assertNotIn("exemplu", json.dumps(summary))
            output = root / "nominal-ids.jsonl"
            previous = output.read_bytes()
            self.assertEqual(json.loads(previous)["word"], "exemplu")
            source.write_text("")
            with self.assertRaisesRegex(ValueError, "SHA256"):
                run(root, pins)
            self.assertEqual(output.read_bytes(), previous)

    def test_blocked_witness_is_distinct_from_absent_evidence(self):
        key = ("x", "N", "1", "")
        index = NominalEvidence(
            Evidence([(1, *key[:3], "A")], [(1, 17, "x"), (1, 21, "xul")], {"x", "xul"})
        )
        self.assertEqual(index.inspect(key, 17, "x")["status"], "blocked_witness")
        self.assertEqual(index.inspect(key, 21, "xul")["status"], "related_flags")

    def test_paired_impact_counts_a_limitation_on_either_role_only_once(self):
        from io import StringIO

        from nominals import report

        a, b = ("x", "M", "1", ""), ("x", "M", "2", "S")
        evidence = Evidence(
            [(1, *a), (2, *b[:3], "AS")],
            [(1, 1, "x"), (1, 5, "xul"), (2, 5, "xul")],
            {"x", "xul"},
        )
        result = report(
            [["1", "x", "N", "M", "4", "f"]],
            {("x", "N", "M"): [a, b]},
            {a: ("xul", None, None, 2), b: ("xul", None, None, 2)},
            evidence,
            StringIO(),
        )
        self.assertEqual(result["eligible_pairs"], {"blocked_witness/related_flags": 1})
