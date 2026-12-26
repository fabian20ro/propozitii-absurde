import unittest

from export_consumers import export


class ConsumerExportTest(unittest.TestCase):
    def test_conflicting_grid_keys_keep_all_candidates_for_review(self):
        rows = [
            ("1", "fată", "N", "F", "1", "f"),
            ("2", "față", "N", "F", "2", "t"),
            ("3", "student", "N", "M", "3", "f"),
        ]
        grid, conflicts, added = export(rows)
        self.assertEqual(
            grid,
            [
                dict(
                    normalized="STUDENT",
                    original="student",
                    word_type="N",
                    rarity_level=3,
                    length=7,
                )
            ],
        )
        self.assertEqual(conflicts, {"FATA": rows[:2]})
        self.assertEqual(added, [("2", "față", "N")])

    def test_equivalent_ids_can_share_an_answer_but_conflicting_levels_cannot(self):
        rows = [
            ("1", "barem", "N", "N", "1", "f"),
            ("2", "barem", "N", "N", "1", "f"),
            ("3", "recordman", "N", "M", "3", "t"),
            ("4", "recordman", "N", "M", "4", "f"),
        ]
        grid, conflicts, added = export(reversed(rows))
        self.assertEqual([r["normalized"] for r in grid], ["BAREM"])
        self.assertEqual(list(conflicts), ["RECORDMAN"])
        self.assertEqual(added, [("3", "recordman", "N")])

    def test_consumers_receive_expected_formats(self):
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from export_consumers import write_exports

        with TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "source.csv"
            source.write_text(
                "id,word,type,gender,rarity_level,added\n1,studentă,N,F,4,t\n2,merge,V,,1,f\n"
            )
            write_exports(source)
            self.assertEqual(
                (root / "classify.csv").read_text().splitlines(),
                ["word_id,word,type", "1,studentă,N"],
            )
            self.assertEqual(
                json.loads((root / "words.json").read_text())[1]["normalized"],
                "STUDENTA",
            )
