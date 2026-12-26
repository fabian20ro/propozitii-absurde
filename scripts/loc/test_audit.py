import unittest

from audit import Evidence


class EvidenceTest(unittest.TestCase):
    def test_definite_requires_same_marked_lemma_model_gender_and_slot(self):
        key = ("m'ăr", "M", "26", "")
        lexemes = [
            (1, *key),
            (2, "m'ăr", "N", "8", ""),
            (3, "măr", "M", "26", ""),
            (4, "m'ăr", "M", "1", ""),
        ]
        forms = [
            (1, 5, "mărul"),
            (1, 3, "meri"),
            (2, 21, "mărul"),
            (3, 5, "merii"),
            (4, 5, "măr"),
        ]
        evidence = Evidence(lexemes, forms, {"mărul", "meri", "merii", "măr"})
        self.assertEqual(evidence.check(key, 5, "mărul"), ("attested", ["mărul"]))
        self.assertEqual(evidence.check(key, 5, "merii"), ("mismatch", ["mărul"]))

    def test_missing_and_multiple_candidates_never_pick_a_form(self):
        key = ("mânc'a", "VT", "11", "")
        evidence = Evidence(
            [(1, *key)],
            [(1, 56, "mănâncă"), (1, 56, "mâncă"), (1, 49, "mânca")],
            {"mănâncă", "mâncă"},
        )
        self.assertEqual(
            evidence.check(key, 56, "mânca"),
            ("multiple_unmatched", ["mâncă", "mănâncă"]),
        )
        self.assertEqual(evidence.check(key, 56, "mâncă")[0], "multiple_matched")
        self.assertEqual(evidence.check(key, 49, "mânca"), ("no_slot", []))
        self.assertEqual(
            evidence.check((*key[:3], "U"), 56, "mânca"), ("no_lexeme", [])
        )

    def test_restrictions_override_even_exact_witnesses(self):
        for key, slot in [
            (("x", "VT", "1", "T"), 56),
            (("x", "M", "1", "ASv"), 1),
            (("x", "N", "1", "P"), 21),
            (("x", "F", "1", "S"), 11),
        ]:
            with self.subTest(key=key):
                self.assertEqual(
                    Evidence([(1, *key)], [(1, slot, "x")], {"x"}).check(
                        key, slot, "x"
                    ),
                    ("forbidden", []),
                )


class AuditTest(unittest.TestCase):
    def test_same_spelling_different_gender_and_equivalent_ids(self):
        from audit import inspect_ids

        m = ("m'ăr", "M", "26", "")
        n = ("m'ăr", "N", "8", "")
        ev = Evidence(
            [(1, *m), (2, *n)],
            [(1, 1, "măr"), (1, 5, "mărul"), (2, 17, "măr"), (2, 21, "mărul")],
            {"măr", "mărul"},
        )
        rows = [
            ["1", "măr", "N", "M", "1", "f"],
            ["2", "măr", "N", "M", "4", "t"],
            ["3", "măr", "N", "N", "4", "f"],
        ]
        entries = {("măr", "N", "M"): [m], ("măr", "N", "N"): [n]}
        forms = {m: ("mărul", "meri", "merii", 2), n: ("măru", "mere", "merele", 2)}
        results = list(inspect_ids(rows, entries, forms, ev))
        self.assertEqual(
            [(r["id"], r["verdict"]) for r in results],
            [("1", "attested"), ("2", "attested"), ("3", "mismatch")],
        )
        self.assertEqual(
            results[2]["paradigms"][0]["slots"][1]["candidates"], ["mărul"]
        )

    def test_exclusion_by_consensus_and_unverified_eligible_form(self):
        from audit import inspect_ids

        a, b = ("x", "A", "1", ""), ("x", "A", "2", "")
        rows = [["1", "x", "A", "", "4", "f"]]
        for x, y, reason in [
            ("xa", None, "missing_form"),
            ("xa", "xb", "conflict"),
            ("xa", "xa", None),
        ]:
            [r] = inspect_ids(
                rows,
                {("x", "A", ""): [a, b]},
                {a: (x, None, None, 2), b: (y, None, None, 2)},
                Evidence([], [], set()),
            )
            self.assertEqual(r["exclusion"], reason)
            self.assertEqual(r["verdict"], "excluded" if reason else "unverified")

    def test_present_mismatch_can_be_attested_imperfect(self):
        from audit import inspect_ids

        key = ("cânt'a", "VT", "3", "")
        ev = Evidence(
            [(1, *key)],
            [(1, 49, "cânta"), (1, 56, "cântă"), (1, 68, "cânta")],
            {"cânta", "cântă"},
        )
        [r] = inspect_ids(
            [["9", "cânta", "V", "", "2", "f"]], {("cânta", "V", ""): [key]}, {}, ev
        )
        self.assertEqual(r["verdict"], "mismatch")
        self.assertEqual(r["simple_indicative"], "attested")
        self.assertEqual(r["paradigms"][0]["slots"][0]["candidates"], ["cântă"])

    def test_import_requires_exact_paradigm_and_counts_source_multiplicity(self):
        from audit import read_import

        entry = ("f'ată", "F", "17", "")
        data = [
            "COPY loc_private.loc_forms (...) FROM STDIN;",
            "f'ată\tF\t17\t\tfată\tF\tfata\tfete\tfetele\tok,ok,ok\t2",
            r"\.",
            "COPY pg_temp.loc_input FROM STDIN;",
            "fată\tN\tF\t2\tată\tf\tf'ată\tF\t17\t",
            r"\.",
        ]
        entries, forms = read_import(data, [entry])
        self.assertEqual(forms[entry], ("fata", "fete", "fetele", 2))
        self.assertEqual(entries[("fată", "N", "F")], [entry])
        with self.assertRaises(ValueError):
            read_import(data, [entry, entry])
        with self.assertRaises(ValueError):
            read_import(data, [("f'ată", "F", "1", "")])

    def test_report_counts_ids_once_and_keeps_details_private(self):
        import io
        import json

        from audit import report

        key = ("frăț'ică", "M", "84", "S")
        details = io.StringIO()
        rows = [["1", "frățică", "N", "M", "4", "f"]]
        entries = {("frățică", "N", "M"): [key]}
        forms = {key: (None, None, None, None)}
        ev = Evidence([], [], set())
        summary = report(rows, entries, forms, ev, details)
        self.assertEqual(summary["exclusions"], {"missing_form": 1})
        self.assertEqual(summary["excluded_singular"], {"no_lexeme": 1})
        self.assertEqual(summary["excluded_evidence"], {"no_marked_model": 1})
        self.assertNotIn("frățică", json.dumps(summary, ensure_ascii=False))
        self.assertEqual(json.loads(details.getvalue())["verdict"], "excluded")
        with self.assertRaises(ValueError):
            report(rows * 2, entries, forms, ev, io.StringIO())
        with self.assertRaises(ValueError):
            report([], entries, forms, ev, io.StringIO())

    def test_command_verifies_bytes_before_auditing_dump(self):
        import gzip
        import hashlib
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from zipfile import ZipFile

        from audit import run

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, text in [("baza", "merge V 653"), ("flexiuni", "merge")]:
                with ZipFile(root / f"loc-{name}-6.0.zip", "w") as z:
                    z.writestr(f"loc-{name}-6.0.txt", text)
            with gzip.open(root / "dex.sql.gz", "wt") as f:
                f.write(
                    "INSERT INTO `InflectedForm` VALUES (1,'merge','merge','merge',2,56,0,0,0,0);\n"
                )
                f.write(
                    "INSERT INTO `Lexeme` VALUES (2,'merge',"
                    + "0," * 12
                    + "'V','653','',0,0,0,0,0,0);\n"
                )
            (root / "import-loc.sql").write_text(
                "COPY pg_temp.verb_input FROM STDIN;\nmerge\tpresent\tmerge\t2\trge\tme\n"
                "merge\timperfect\tmergea\t2\tgea\tme\n\\.\n"
                "COPY pg_temp.loc_input FROM STDIN;\nmerge\tV\t\\N\t2\trge\tm\tmerge\tV\t653\t\n\\.\n"
            )
            (root / "loc6-rehearsal").mkdir()
            source = root / "loc6-rehearsal/rebus-source.csv"
            source.write_text(
                "id,word,type,gender,rarity_level,added\n1,merge,V,,1,f\n"
            )
            pins = {
                p.relative_to(root).as_posix(): hashlib.sha256(
                    p.read_bytes()
                ).hexdigest()
                for p in root.rglob("*")
                if p.is_file()
            }
            self.assertEqual(run(root, pins)["V"], {"attested": 1})
            with self.assertRaisesRegex(ValueError, "Missing SHA256"):
                run(root, {k: v for k, v in pins.items() if k != "dex.sql.gz"})
            output = root / "morphology-ids.jsonl"
            previous = output.read_bytes()
            files = set(root.iterdir())
            with source.open("a") as f:
                f.write("1,merge,V,,1,f\n")
            pins["loc6-rehearsal/rebus-source.csv"] = hashlib.sha256(
                source.read_bytes()
            ).hexdigest()
            with self.assertRaisesRegex(ValueError, "duplicate"):
                run(root, pins)
            self.assertEqual(output.read_bytes(), previous)
            self.assertEqual(set(root.iterdir()), files)
            source.write_text("")
            with self.assertRaisesRegex(ValueError, "SHA256"):
                run(root, pins)

    def test_restriction_or_class_drift_is_diagnostic_only(self):
        key = ("f'ată", "F", "17", "")
        ev = Evidence(
            [(1, *key[:3], "S"), (2, "f'ată", "IL", "17", "")],
            [(1, 13, "fata"), (2, 13, "fata")],
            {"fata"},
        )
        self.assertEqual(ev.missing_reason(key), "different_restriction")
        self.assertEqual(ev.check(key, 13, "fata"), ("no_lexeme", []))
        self.assertEqual(ev.missing_reason(("f'ată", "A", "17", "")), "different_class")
        self.assertEqual(ev.missing_reason(("fată", "A", "17", "")), "no_marked_model")

    def test_homonyms_need_a_shared_tense_for_unanimous_support(self):
        from audit import inspect_ids

        a, b = ("x", "V", "1", ""), ("x", "VT", "2", "")
        ev = Evidence(
            [(1, *a), (2, *b)], [(1, 56, "x"), (2, 56, "y"), (2, 68, "x")], {"x", "y"}
        )
        [r] = inspect_ids(
            [["9", "x", "V", "", "2", "f"]], {("x", "V", ""): [a, b]}, {}, ev
        )
        self.assertEqual(r["verdict"], "mixed")
        self.assertEqual(r["present_support"], "partial")
        self.assertEqual(r["simple_indicative"], "different_tenses")
        self.assertEqual(r["common_slots"], [])

    def test_all_four_slots_must_have_counterevidence(self):
        from audit import inspect_ids

        key = ("șt'i", "VT", "340", "")
        forms = [(1, 56, "știe"), (1, 68, "știa"), (1, 74, "știu"), (1, 80, "știuse")]
        for candidates, status in [(forms, "mismatch"), (forms[:-1], "unverified")]:
            ev = Evidence([(1, *key)], candidates, {f[2] for f in forms})
            [r] = inspect_ids(
                [["9", "ști", "V", "", "2", "f"]], {("ști", "V", ""): [key]}, {}, ev
            )
            self.assertEqual(r["simple_indicative"], status)

    def test_fratica_has_a_base_but_no_attested_definite_singular(self):
        from audit import inspect_ids

        key = ("frăț'ică", "M", "84", "S")
        evidence = Evidence([(1, *key)], [(1, 1, "frățică")], {"frățică"})
        [result] = inspect_ids(
            [["1", "frățică", "N", "M", "4", "f"]],
            {("frățică", "N", "M"): [key]},
            {key: (None, None, None, None)},
            evidence,
        )
        base, definite = result["paradigms"][0]["slots"][:2]
        self.assertEqual((base["slot"], base["status"]), (1, "attested"))
        self.assertEqual(
            definite, dict(slot=5, value=None, status="no_slot", candidates=[])
        )
        self.assertEqual(result["verdict"], "excluded")
