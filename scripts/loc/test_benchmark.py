import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from benchmark import measure
from export_consumers import write_exports


class BenchmarkTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.inventory = self.root / "inventory.csv"
        self.inventory.write_text(
            "word_id,word,type,gender,rarity_level,added,status\n"
            "1,oxa,N,F,4,False,existing\n2,axă,N,F,4,True,pending\n3,vechi,A,,1,False,inactive\n"
        )
        self.sql = self.root / "import.sql"
        self.sql.write_text(
            "COPY loc_private.loc_forms (...) FROM STDIN;\n"
            "x\tF\t1\t\toxa\tF\taxa\t\t\tok\t2\n"
            "y\tF\t1\t\taxă\tF\taxa\t\t\tok\t2\n"
            "y\tF\t2\t\taxă\tF\taxele\t\t\tok\t3\n"
            "\\.\nCOPY pg_temp.loc_input FROM STDIN;\n"
            "oxa\tN\tF\t2\txa\ta\tx\tF\t1\t\naxă\tN\tF\t2\txă\ta\ty\tF\t1\t\n\\.\n"
        )
        for name, score in (("migration", 4), ("baseline", 2), ("nemotron", 1)):
            path = self.root / name / "source.csv"
            path.parent.mkdir()
            path.write_text(
                f"id,word,type,gender,rarity_level,added\n2,axă,N,F,{score},t\n1,oxa,N,F,4,f\n"
            )
            write_exports(path)

    def report(self):
        return measure(self.root, self.inventory, self.sql, range(41, 44))

    def test_exact_consensus_excludes_disagreement_and_inactive_id(self):
        report = self.report()
        self.assertEqual(
            report["coverage"],
            {"inactive": 1, "active": 2, "unresolved": 1, "eligible": 1},
        )
        self.assertEqual(report["availability"]["baseline"]["N"], [0, 0, 0, 1, 0])

    def test_tampering_and_rehashed_identity_drift_are_blocked(self):
        path = self.root / "baseline" / "source.csv"
        original = path.read_text()
        path.write_text(original + "\n")
        with self.assertRaisesRegex(ValueError, "SHA256"):
            self.report()
        for drift in (
            "2,axe,N,F,2,t",
            "2,axă,N,F,2,f",
            "3,vechi,A,,1,f",
            "2,axă,N,M,2,t",
        ):
            path.write_text(original.replace("2,axă,N,F,2,t", drift))
            write_exports(path)
            with self.assertRaisesRegex(ValueError, "identity"):
                self.report()

    def test_budget_and_null_pairs_on_exhausted_pools(self):
        cells = self.report()["cells"]
        for backend, attempts in [("render", 6), ("vercel", 3)]:
            cell = cells[backend]["1-5"]["comparison"]
            self.assertEqual(cell["baseline"]["failures"], {"A": 3})
            self.assertEqual(cell["baseline"]["attempts"], attempts)
        self.assertEqual(cells["vercel"]["1-5"]["minimalist"]["baseline"]["success"], 3)

    def fill(self, extra_nouns=0, duplicate_verb=False):
        forms = []
        keys = []
        with self.inventory.open("a") as out:
            for i, pos in enumerate("N" * extra_nouns + "NNNNAAAAVVVV", 10):
                prefix = "ze" if i < 10 + extra_nouns else "pa"
                suffix = 18 if duplicate_verb and i == 20 else i
                word = prefix + chr(97 + suffix - 10)
                noun_class = "F" if pos == "N" else ""
                out.write(f"{i},{word},{pos},{noun_class},2,False,existing\n")
                for path in self.root.glob("*/source.csv"):
                    with path.open("a") as f:
                        f.write(f"{i},{word},{pos},{noun_class},2,f\n")
                keys.append(
                    "\t".join(
                        [
                            word,
                            pos,
                            noun_class or r"\N",
                            "3",
                            str(i % 2),
                            "p",
                            "a",
                            pos,
                            "1",
                            "",
                        ]
                    )
                )
                if pos != "V":
                    forms.append(
                        "\t".join(
                            [
                                "a",
                                pos,
                                "1",
                                "",
                                word,
                                noun_class,
                                word + "a",
                                "",
                                "",
                                "ok",
                                "5" if noun_class else "4",
                            ]
                        )
                    )
        for path in self.root.glob("*/source.csv"):
            write_exports(path)
        self.sql.write_text(
            self.sql.read_text()
            .replace("\nx\tF\t1", "\n" + "\n".join(forms) + "\nx\tF\t1")
            .replace("oxa\tN", "\n".join(keys) + "\noxa\tN")
        )

    def test_six_templates_and_feminine_haiku(self):
        self.fill()
        report = self.report()
        for backend in ("render", "vercel"):
            group = report["cells"][backend]["1-2"]
            for name in (
                "haiku",
                "distih",
                "comparison",
                "definition",
                "mirror",
                "tautogram",
            ):
                self.assertEqual(group[name]["baseline"]["success"], 3)
            haiku = group["haiku"]["baseline"]
            self.assertEqual(haiku["feminine"], 3)
            self.assertEqual(haiku["articulated"], 6)
            self.assertEqual(haiku["violations"], 0)

    def test_fixed_rescoring_is_distinct_from_regeneration(self):
        self.inventory.write_text(
            self.inventory.read_text().replace("False,existing", "True,pending")
        )
        for path in self.root.glob("*/source.csv"):
            score = {"migration": 4, "baseline": 2, "nemotron": 1}[path.parent.name]
            path.write_text(path.read_text().replace("F,4,f", f"F,{score},t"))
            write_exports(path)
        cells = self.report()["cells"]["vercel"]["1-2"]
        pair = cells["minimalist"]["nemotron"]
        self.assertEqual(pair["fixed"], {"n": 3, "delta": -1, "ci95": [-1, -1]})
        self.assertEqual(pair["regenerated"]["delta"], 0)
        self.assertEqual(pair["unique_ids"], 1)
        self.assertEqual(pair["added_tokens"], 3)
        self.assertEqual(pair["repeated_sentences"], 2)
        self.assertIsNone(cells["minimalist"]["migration"]["regenerated"]["delta"])
        self.assertEqual(cells["minimalist"]["migration"]["success_delta"]["delta"], -1)

    def test_missing_local_keys_are_counted_without_guessing_forms(self):
        self.sql.write_text(self.sql.read_text().replace("oxa\tN", "oxă\tN"))
        report = self.report()
        self.assertEqual(report["coverage"]["missing"], 1)
        self.assertEqual(report["coverage"]["eligible"], 0)

    def test_score_changes_outside_added_are_rejected(self):
        path = self.root / "nemotron/source.csv"
        path.write_text(path.read_text().replace("F,4,f", "F,1,f"))
        write_exports(path)
        with self.assertRaisesRegex(ValueError, "level change"):
            self.report()

    def test_seed_iterator_is_replayed_for_every_cell(self):
        report = measure(self.root, self.inventory, self.sql, iter(range(41, 44)))
        for ranges in report["cells"].values():
            for group in ranges.values():
                for variants in group.values():
                    for cell in variants.values():
                        self.assertEqual(cell["success_delta"]["n"], 3)

    def test_equivalent_verb_ids_cannot_fill_both_rhyme_slots(self):
        self.fill(duplicate_verb=True)
        for ranges in self.report()["cells"].values():
            self.assertEqual(ranges["1-2"]["mirror"]["baseline"]["failures"], {"V": 3})

    def test_cached_prefix_can_succeed_outside_vercel_window(self):
        self.fill(extra_nouns=11)
        cells = self.report()["cells"]
        self.assertEqual(cells["render"]["1-2"]["tautogram"]["baseline"]["success"], 3)
        self.assertEqual(
            cells["vercel"]["1-2"]["tautogram"]["baseline"]["failures"], {"prefix": 3}
        )
