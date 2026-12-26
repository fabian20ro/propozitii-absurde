import json
import os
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
            root = Path(folder) / "variant"
            root.mkdir()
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

    def test_verified_rebus_handoff_preserves_other_variants(self):
        import hashlib
        from pathlib import Path
        from tempfile import TemporaryDirectory

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "baseline"
            folder.mkdir()
            manifest = root / "SHA256SUMS"
            other = "a" * 64 + "  migration/source.csv"
            manifest.write_text(other + "\n")
            for source in self.export_orders(folder):
                expected = [other]
                for name in ("source.csv", "words.json", "conflicts.json"):
                    digest = hashlib.sha256((folder / name).read_bytes()).hexdigest()
                    expected.append(f"{digest}  baseline/{name}")
                self.assertCountEqual(manifest.read_text().splitlines(), expected)
                self.assertEqual(
                    list(json.loads((folder / "conflicts.json").read_text())), ["ATA"]
                )
                self.assertCountEqual(
                    (folder / "classify.csv").read_text().splitlines()[1:],
                    ["8,șir,N", "3,ată,N"],
                )

    def export_orders(self, folder):
        from export_consumers import write_exports

        source = folder / "source.csv"
        rows = [
            "8,șir,N,N,4,t",
            "1,șir,N,N,4,f",
            "2,ata,N,F,4,f",
            "3,ată,N,F,4,t",
            "4,ață,N,F,4,f",
        ]
        for order in (rows, rows[::-1]):
            source.write_text(
                "id,word,type,gender,rarity_level,added\n" + "\n".join(order)
            )
            write_exports(source)
            yield source

    @unittest.skipUnless(
        os.environ.get("REBUS_CONTRACT"), "Optional generator-rebus #76 integration"
    )
    def test_pinned_consumer_preserves_ids_and_detects_tampering(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        from rebus_generator.platform.io.loc6 import prepare_words

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "baseline"
            folder.mkdir()
            for source in self.export_orders(folder):
                words = folder / "words.json"
                result = prepare_words(words, root / "cache")
                [entry] = json.loads(result.read_text())
                self.assertEqual(entry["loc_ids"], [1, 8])
                self.assertEqual(entry["added_ids"], [8])
                source.write_bytes(source.read_bytes() + b"\n")
                with self.assertRaisesRegex(ValueError, "SHA256"):
                    prepare_words(words, root / "cache")

    def test_bad_labels_or_duplicate_ids_cannot_be_exported(self):
        for bad in ["1,x,V,,2,t", "2,x,N,,4,f", "2,x,A,,0,f", "2,x,A,,4,unknown"]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                export([["1", "prim", "A", "", "4", "f"], bad.split(",")])
