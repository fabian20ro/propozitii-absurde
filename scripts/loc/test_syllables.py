import unittest

from syllables import assess


class SyllablesTest(unittest.TestCase):
    def test_graphic_disagreement_is_not_pronunciation_evidence(self):
        result = assess("aalenian", 3, [("aa-le-ni-an", "alenian")])
        self.assertEqual(result["graphic"], {"status": "different", "counts": [4]})
        self.assertEqual(
            result["pronunciation"], {"status": "unsupported", "counts": []}
        )

    def test_require_complete_unanimous_alternatives_and_all_witnesses(self):
        for annotations, status in [
            (["con-ti-nuu, con-ti-nu-u"], "conflict"),
            (["con-ti-nuu", "con-ti-nu-u"], "conflict"),
            (["con-ti-nuu", "NULL"], "missing"),
            (["con-ti-nuu, -nuu"], "unsupported"),
            (["-con-ti-nuu", "con-ti--nuu"], "unsupported"),
            (["con-ti-nuu, cont-i-nuu"], "same"),
            (["con-ți-nuu"], "unsupported"),
            ([""], "missing"),
        ]:
            with self.subTest(annotations=annotations):
                result = assess(
                    "continuu", 3, [(a, "con-ti-nu-u") for a in annotations]
                )
                self.assertEqual(result["graphic"]["status"], status)
                self.assertEqual(
                    result["pronunciation"], dict(status="different", counts=[4])
                )

    def test_only_the_same_marked_surface_in_the_requested_slot_supplies_evidence(self):
        from syllables import Evidence

        key = ("ab'ate", "V", "606", "")
        other = ("ab'ate", "VT", "606", "")
        ev = Evidence(
            [
                (1, key, "abate", "a-ba-te", "a-ba-te"),
                (2, other, "abate", "a-bate", ""),
            ],
            [
                (1, 56, "ab'ate", "abate"),
                (1, 68, "abăt'ea", "abătea"),
                (2, 56, "abat'e", "abate"),
            ],
        )
        self.assertEqual(
            ev.inspect([key], 0, "abate", 3)["pronunciation"]["status"], "same"
        )
        self.assertEqual(
            ev.inspect([key], 1, "abătea", 3)["graphic"]["status"], "changed_form"
        )
        self.assertEqual(
            ev.inspect([key, other], 0, "abate", 3)["graphic"]["status"],
            "different_stress",
        )
        self.assertEqual(
            ev.inspect([key, ("ab'ate", "V", "606", "S")], 0, "abate", 3)["graphic"][
                "status"
            ],
            "no_lexeme",
        )
        self.assertEqual(
            ev.inspect([key], 1, "abate", 3)["graphic"]["status"], "no_slot"
        )

    def test_import_reads_surface_counts_per_id_and_excludes_unavailable_roles(self):
        from io import StringIO

        from syllables import inventory

        n = ("m'ăr", "M", "1", "AS")
        a = ("m'are", "A", "2", "")
        v = ("cit'i", "V", "3", "")
        sql = r"""COPY pg_temp.loc_input FROM STDIN;
măr\tN\tM\t1\tmăr\tm\tm'ăr\tM\t1\tAS
mare\tA\t\N\t2\tare\tm\tm'are\tA\t2\t
citi\tV\t\N\t2\titi\tc\tcit'i\tV\t3\t
\.
COPY loc_private.loc_forms FROM STDIN;
m'ăr\tM\t1\tAS\tmăr\tM\tmărul\t\N\t\N\tok\t2
m'are\tA\t2\t\tmare\t\tmărea\t\N\t\N\tok\t3
\.
COPY pg_temp.verb_input FROM STDIN;
citi\tpresent\tcitește\t3\tște\tci
citi\timperfect\t\N\t\N\t\N\t\N
\.
""".replace(r"\t", "\t")
        rows = [
            ["1", "măr", "N", "M", "2", "f"],
            ["2", "măr", "N", "M", "5", "t"],
            ["3", "mare", "A", "", "4", "f"],
            ["4", "citi", "V", "", "1", "f"],
        ]
        records = list(inventory(rows, [n, a, v], sql.splitlines(keepends=True)))
        self.assertEqual(
            [(r.id, r.role, r.word, r.stored, r.level) for r in records],
            [
                ("1", "definite", "mărul", 2, 2),
                ("2", "definite", "mărul", 2, 5),
                ("3", "masculine_neuter", "mare", 2, 4),
                ("3", "feminine", "mărea", 3, 4),
                ("4", "present", "citește", 3, 1),
            ],
        )
        with self.assertRaises(ValueError):
            list(
                inventory(
                    rows,
                    [n, a, v],
                    StringIO(sql.replace("citi\timperfect", "alt\timperfect")),
                )
            )

    def test_haiku_uses_first_noun_gender_and_excludes_all_ids_of_same_lemma(self):
        from syllables import Surface, haiku

        def row(i, word, gender, role, count, level=1):
            return Surface(str(i), word, gender, level, [], role, 0, word, count)

        pool = [
            row(1, "x", "N", "definite", 5),
            row(2, "x", "F", "definite", 5),
            row(3, "y", "F", "definite", 5),
            row(4, "a", "", "masculine_neuter", 4),
            row(4, "a", "", "feminine", 5),
            row(5, "v", "", "present", 3),
            row(6, "w", "", "imperfect", 3),
            row(7, "z", "M", "definite", 5, 5),
        ]
        stats = haiku(pool)
        self.assertEqual(stats["1-2"]["tuples"], 1)
        self.assertEqual(stats["1-5"]["tuples"], 5)
        self.assertEqual(stats["4-5"]["tuples"], 0)
        self.assertEqual(stats["1-2"]["present"], 1)
        self.assertEqual(stats["1-2"]["feminine"], 0)

    def test_command_pins_sources_and_reports_threshold_crossings_without_publishing_forms(
        self,
    ):
        import gzip
        import hashlib
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from zipfile import ZipFile

        from syllables import run

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, text in [
                ("baza", "ex'emplu A 1"),
                ("flexiuni", "exemplu\nexempla"),
            ]:
                with ZipFile(root / f"loc-{name}-6.0.zip", "w") as archive:
                    archive.writestr(f"loc-{name}-6.0.txt", text)
            with gzip.open(root / "dex.sql.gz", "wt") as f:
                for i, stale, annotation in [(1, 0, "e-xem-plu"), (2, 1, "e-xem-p-lu")]:
                    f.write(
                        "INSERT INTO `Lexeme` VALUES ("
                        + str(i)
                        + ",'ex\\'emplu','exemplu',"
                        + "0," * 7
                        + f"'{annotation}','',0,0,'A','1','',{stale},0,0,0,0,0);\n"
                    )
                f.write(
                    "INSERT INTO `InflectedForm` VALUES (1,'ex\\'emplu','exemplu','',1,25,0,0,0,0),(2,'exem\\'plu','exemplu','',1,25,0,0,0,1);\n"
                )
            (root / "import-loc.sql").write_text(
                "COPY pg_temp.loc_input FROM STDIN;\nexemplu\tA\t\\N\t4\tplu\te\tex'emplu\tA\t1\t\n\\.\n"
                "COPY loc_private.loc_forms FROM STDIN;\nex'emplu\tA\t1\t\texemplu\t\texempla\t\\N\t\\N\tok\t3\n\\.\n"
            )
            (root / "loc6-rehearsal").mkdir()
            source = root / "loc6-rehearsal/rebus-source.csv"
            source.write_text(
                "id,word,type,gender,rarity_level,added\n1,exemplu,A,,4,t\n"
            )
            pins = {
                p.relative_to(root).as_posix(): hashlib.sha256(
                    p.read_bytes()
                ).hexdigest()
                for p in root.rglob("*")
                if p.is_file()
            }
            summary = run(root, pins)
            self.assertNotIn("exemplu", json.dumps(summary))
            self.assertEqual(summary["graphic"]["masculine_neuter"], {"different": 1})
            self.assertEqual(
                summary["pronunciation"]["masculine_neuter"], {"missing": 1}
            )
            self.assertEqual(summary["stored"]["4-5"]["masculine_neuter"], 1)
            self.assertEqual(summary["graphic_scenario"]["4-5"]["masculine_neuter"], 0)
            output = root / "syllable-roles.jsonl"
            a, b = map(json.loads, output.read_text().splitlines())
            self.assertEqual(a["graphic"]["counts"], [3])
            self.assertEqual(b["graphic"]["status"], "changed_form")
            source.write_text("")
            with self.assertRaisesRegex(ValueError, "SHA256"):
                run(root, pins)

    def test_graphic_turnover_is_visible_even_when_pool_size_stays_constant(self):
        from io import StringIO

        from syllables import Evidence, Surface, report

        a, b = ("x'abc", "A", "1", ""), ("y'abc", "A", "1", "")
        evidence = Evidence(
            [(1, a, "xabc", "x-a-bc", ""), (2, b, "yabc", "y-a-b-c", "")],
            [(1, 25, "x'abc", "xabc"), (2, 25, "y'abc", "yabc")],
        )
        pool = [
            Surface(str(i), word, "", 1, [key], "masculine_neuter", 0, word, count)
            for i, key, word, count in [(1, a, "xabc", 4), (2, b, "yabc", 3)]
        ]
        summary = report(pool, evidence, StringIO())
        self.assertEqual(
            summary["crossings"]["masculine_neuter"], {"enter": 1, "leave": 1}
        )
        self.assertEqual(summary["stored"], summary["graphic_scenario"])

    def test_selected_role_coverage_never_counts_a_graphic_match_as_phonetic(self):
        from io import StringIO

        from syllables import Evidence, Surface, report

        key = ("educat'iv", "A", "1", "")
        ev = Evidence(
            [(3, key, "educativ", "e-du-ca-tiv", "")],
            [(3, 25, "educat'iv", "educativ")],
        )
        pool = [
            Surface("1", "educativ", "", 3, [key], "masculine_neuter", 0, "educativ", 4)
        ]
        summary = report(pool, ev, StringIO())
        self.assertEqual(
            summary["haiku_evidence"]["masculine_neuter"],
            {"graphic": {"same": 1}, "pronunciation": {"missing": 1}},
        )
