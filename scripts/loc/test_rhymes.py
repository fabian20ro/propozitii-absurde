import unittest

from rhymes import inventory


class RhymeTest(unittest.TestCase):
    def test_import_checks_the_displayed_key_and_keeps_equivalent_ids(self):
        rows = [["1", "citi", "V", "", "2", "f"], ["2", "citi", "V", "", "5", "t"]]
        source = [("cit'i", "VT", "3", "")]
        sql = [
            "COPY pg_temp.loc_input FROM STDIN;",
            "citi\tV\t\\N\t2\titi\tc\tcit'i\tVT\t3\t",
            r"\.",
            "COPY pg_temp.verb_input FROM STDIN;",
            "citi\tpresent\t\\N\t\\N\t\\N\t\\N",
            "citi\timperfect\tcitea\t3\ttea\tci",
            r"\.",
        ]
        records = list(inventory(rows, source, sql))
        self.assertEqual(
            [(v.id, v.level, v.word, v.rhyme, v.tense) for v in records],
            [
                ("1", 2, "citea", "tea", "imperfect"),
                ("2", 5, "citea", "tea", "imperfect"),
            ],
        )
        with self.assertRaisesRegex(ValueError, "rhyme"):
            list(
                inventory(
                    rows, source, [line.replace("tea\tci", "iti\tci") for line in sql]
                )
            )

    def test_stress_comes_from_the_inflection_and_pronunciation_requires_the_same_marked_form(
        self,
    ):
        from rhymes import Evidence, Verb

        key = ("cit'i", "VT", "3", "")
        v = Verb("7", 1, "citea", "tea", "imperfect", [key])
        ev = Evidence(
            [(3, key, "ci-t'i", "ci-ti")],
            [(3, 56, "cit'ește", "citește"), (3, 68, "cite'a", "citea")],
        )
        self.assertEqual(
            ev.inspect(v),
            dict(
                status="marked",
                graphic_final=None,
                pronounced_final=None,
                tail="a",
                pronunciation="changed_form",
                witnesses=[(3, "cite'a")],
            ),
        )
        other = ("ab'ate", "V", "12", "")
        ev = Evidence([(8, other, "ab'ate", "")], [(8, 56, "ab'ate", "abate")])
        result = ev.inspect(Verb("8", 1, "abate", "ate", "present", [other]))
        self.assertEqual(result["tail"], "ate")
        self.assertEqual(result["pronunciation"], "annotated")

    def test_require_exact_consensus_for_every_paradigm_without_guessing_stress(self):
        from rhymes import Evidence, Verb

        k = ("x'a", "V", "1", "")
        alt = ("x'a", "VT", "2", "S")
        v = Verb("9", 3, "xia", "xia", "imperfect", [k, alt])
        for marked, status in [
            (None, "missing"),
            ("xia", "unmarked"),
            ("x'ia", "conflict"),
            ("x'i'a", "unmarked"),
        ]:
            with self.subTest(marked=marked):
                forms = [(1, 68, "xi'a", "xia"), (3, 68, "xi'a", "xia")]
                if marked:
                    forms.append((2, 68, marked, "xia"))
                ev = Evidence(
                    [(1, k, "", ""), (2, alt, "", ""), (3, (*alt[:3], ""), "", "")],
                    forms,
                )
                result = ev.inspect(v)
                self.assertEqual(result["status"], status)
                self.assertIsNone(result["tail"])
        ev = Evidence(
            [(1, k, "", ""), (2, alt, "", "")],
            [(1, 68, "xi'a", "xia"), (2, 68, "x'a", "xa")],
        )
        with self.assertRaisesRegex(ValueError, "surface"):
            ev.inspect(v)

    def test_abba_counts_distinct_displayed_endings_not_duplicate_ids(self):
        from rhymes import Verb, mirror

        words = ["citea", "citea", "bătea", "cânta", "planta", "lua", "lua"]
        pool = [
            (Verb(str(i), 1, w, w[-3:], "imperfect", []), "a")
            for i, w in enumerate(words)
        ]
        pool.append((Verb("8", 1, "flua", "lua", "present", []), "a"))
        pool.append((Verb("9", 5, "flua", "lua", "imperfect", []), "a"))
        cell = mirror(pool, 1, 2)
        self.assertEqual(
            (cell["ids"], cell["spellings"], cell["groups"], cell["pairs"]),
            (7, 5, 2, 2),
        )
        self.assertEqual(
            cell["abba"], dict(total=8, distinct=0, collapsed=8, split=0, unresolved=0)
        )
        self.assertEqual(mirror(pool, 1, 5)["abba"]["total"], 24)
        self.assertEqual(mirror(pool, 5, 5)["abba"]["total"], 0)

    def test_partition_separates_split_pairs_collapsed_tails_and_uncertain_homographs(
        self,
    ):
        from rhymes import Verb, mirror

        # A has three pairs: one agrees on 'a', two split. B agrees on 'ia', C on 'a'.
        rows = [
            ("axia", "a"),
            ("bxia", "a"),
            ("cxia", "ia"),
            ("ayia", "ia"),
            ("byia", "ia"),
            ("azua", "a"),
            ("bzua", "a"),
        ]
        pool = [
            (Verb(str(i), 1, w, w[-3:], "imperfect", []), tail)
            for i, (w, tail) in enumerate(rows)
        ]
        self.assertEqual(
            mirror(pool, 1, 1)["abba"],
            dict(total=56, distinct=16, collapsed=8, split=32, unresolved=0),
        )
        pool.append((Verb("8", 2, "cxia", "xia", "imperfect", []), "a"))
        self.assertEqual(
            mirror(pool[::-1], 1, 2)["abba"],
            dict(total=56, distinct=16, collapsed=8, split=0, unresolved=32),
        )
        pool.append((Verb("9", 1, "ayia", "yia", "imperfect", []), None))
        self.assertEqual(
            mirror(pool, 1, 2)["abba"],
            dict(total=56, distinct=0, collapsed=8, split=0, unresolved=48),
        )

    def test_pairs_with_equal_marked_tail_across_different_keys_are_counted_separately(
        self,
    ):
        from rhymes import Verb, mirror

        words = [
            ("făcea", "a"),
            ("zicea", "a"),
            ("cădea", "a"),
            ("vedea", "a"),
            ("ședea", None),
            ("sta", "a"),
            ("sta", "a"),
        ]
        pool = [
            (Verb(str(i), 1, w, w[-3:], "imperfect", []), tail)
            for i, (w, tail) in enumerate(words)
        ]
        result = mirror(pool, 1, 1)
        self.assertEqual(result["same_tail_pairs"], 2)
        self.assertEqual(result["unresolved_pairs"], 2)
        self.assertEqual(result["same_tail_outside_key"], 8)
        self.assertEqual(result["duplicate_only_groups"], 1)
        self.assertEqual(result["largest_tail_group"], 5)

    def test_command_pins_files_and_reports_all_ranges_without_exposing_lexemes(self):
        import gzip
        import hashlib
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from zipfile import ZipFile

        from rhymes import run

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, text in [("baza", "cit'i VT 3"), ("flexiuni", "citi\ncitea")]:
                with ZipFile(root / f"loc-{name}-6.0.zip", "w") as archive:
                    archive.writestr(f"loc-{name}-6.0.txt", text)
            with gzip.open(root / "dex.sql.gz", "wt") as f:
                for i, stale in [(1, 0), (2, 1)]:
                    f.write(
                        "INSERT INTO `Lexeme` VALUES ("
                        + str(i)
                        + ",'cit\\'i','citi',"
                        + "0," * 11
                        + f"'VT','3','',{stale},0,0,0,0,0);\n"
                    )
                f.write(
                    "INSERT INTO `InflectedForm` VALUES (1,'cite\\'a','citea','',1,68,0,1,0,0),(2,'c\\'itea','citea','',2,68,0,1,0,0),(3,'c\\'itea','citea','',1,68,0,1,1,0);\n"
                )
            (root / "import-loc.sql").write_text(
                "COPY pg_temp.loc_input FROM STDIN;\nciti\tV\t\\N\t2\titi\tc\tcit'i\tVT\t3\t\n\\.\n"
                "COPY pg_temp.verb_input FROM STDIN;\nciti\tpresent\t\\N\t\\N\t\\N\t\\N\nciti\timperfect\tcitea\t3\ttea\tci\n\\.\n"
            )
            (root / "loc6-rehearsal").mkdir()
            source = root / "loc6-rehearsal/rebus-source.csv"
            source.write_text("id,word,type,gender,rarity_level,added\n1,citi,V,,4,t\n")
            pins = {
                p.relative_to(root).as_posix(): hashlib.sha256(
                    p.read_bytes()
                ).hexdigest()
                for p in root.rglob("*")
                if p.is_file()
            }
            summary = run(root, pins)
            self.assertNotIn("citea", json.dumps(summary))
            self.assertEqual(len(summary["mirror"]), 15)
            self.assertEqual(summary["present_scenario"]["1-5"]["ids"], 0)
            self.assertEqual(summary["mirror"]["4-5"]["tail_count"], 1)
            self.assertNotIn("tails", summary["mirror"]["4-5"])
            self.assertEqual(summary["mirror"]["4-5"]["ids"], 1)
            self.assertEqual(summary["mirror"]["1-3"]["ids"], 0)
            self.assertEqual(summary["imperfect"]["stress"], {"marked": 1})
            output = root / "rhyme-verbs.jsonl"
            self.assertEqual(
                json.loads(output.read_text())["witnesses"], [[1, "cite'a"]]
            )
            source.write_text("")
            with self.assertRaisesRegex(ValueError, "SHA256"):
                run(root, pins)

    def test_present_comparison_uses_only_present_without_changing_mirror(self):
        from rhymes import Verb, mirror

        pool = [
            (Verb(str(i), 2, word, key, "present", []), tail)
            for i, (word, key, tail) in enumerate(
                [
                    ("plânge", "nge", "ânge"),
                    ("strânge", "nge", "ânge"),
                    ("cântă", "ntă", "ântă"),
                    ("încântă", "ntă", "ântă"),
                ]
            )
        ]
        self.assertEqual(mirror(pool, 1, 2)["abba"]["total"], 0)
        self.assertEqual(mirror(pool, 1, 2, tense="present")["abba"]["distinct"], 8)

    def test_imported_singular_must_respect_the_exact_loc_restrictions(self):
        from rhymes import Evidence, Verb

        key = ("x'a", "V", "1", "P")
        ev = Evidence([(1, key, "", "")], [(1, 68, "x'a", "xa")])
        with self.assertRaisesRegex(ValueError, "forbidden"):
            ev.inspect(Verb("1", 1, "xa", "xa", "imperfect", [key]))

    def test_two_letters_merge_tea_and_dea_but_keep_a_separate_nta(self):
        from rhymes import Verb, alternatives

        words = ["citea", "bătea", "vedea", "cădea", "planta", "cânta"]
        pool = [
            (Verb(str(i), 1, w, w[-3:], "imperfect", []), "a")
            for i, w in enumerate(words)
        ]
        result = alternatives(pool, 1, 1)
        self.assertEqual(result["two_letters"]["groups"], 2)
        self.assertEqual(result["two_letters"]["pairs"], 7)
        self.assertEqual(result["two_letters"]["abba"]["total"], 48)
        self.assertEqual(result["current_by_two_letters"]["distinct"], 16)
        self.assertEqual(result["current_by_two_letters"]["collapsed"], 8)

    def test_final_segment_requires_complete_agreement_and_never_uses_another_surface(
        self,
    ):
        from rhymes import Evidence, Verb

        key = ("abrog'a", "VT", "1", "")
        v = Verb("1", 1, "abroga", "oga", "imperfect", [key])
        for graphic, last in [
            ("a-bro-ga", "ga"),
            ("a-bro-ga, ab-ro-ga", "ga"),
            ("a-bro-ga, a-brog-a", None),
            ("-ro-ga", None),
        ]:
            ev = Evidence([(3, key, "", graphic)], [(3, 68, "abrog'a", "abroga")])
            detail = ev.inspect(v)
            self.assertEqual(detail["graphic_final"], last)
            self.assertIsNone(detail["pronounced_final"])
        ev = Evidence([(3, key, "a-bro-ga", "")], [(3, 68, "abrog'a", "abroga")])
        self.assertEqual(ev.inspect(v)["pronounced_final"], "ga")

    def test_graphic_pool_excludes_uncertain_spellings_before_forming_pairs(self):
        from rhymes import Verb, segment_scenario

        rows = [
            ("axia", "ia"),
            ("bxia", "ia"),
            ("cxia", "ia"),
            ("alta", "ta"),
            ("cânta", "ta"),
            ("alta", None),
        ]
        pool = [
            (Verb(str(i), 1, w, w[-3:], "imperfect", []), "a", end)
            for i, (w, end) in enumerate(rows)
        ]
        result = segment_scenario(pool, 1, 1)
        self.assertEqual(result["spellings"], 4)
        self.assertEqual(result["groups"], 1)
        self.assertEqual(result["abba"]["total"], 0)
        self.assertEqual(segment_scenario(pool[:-1], 1, 1)["abba"]["total"], 24)
