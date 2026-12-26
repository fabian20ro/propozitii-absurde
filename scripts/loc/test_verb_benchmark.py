import hashlib
import json
import unittest

from benchmark import Word
from verb_benchmark import compare_tenses, read_metadata


class VerbBenchmarkTest(unittest.TestCase):
    def setUp(self):
        self.words = [
            Word(1, "ab", "N", "M", 4, "ab", "abul", 5, False),
            Word(2, "ac", "N", "M", 4, "ac", "acul", 5, False),
            Word(3, "ad", "A", "", 4, "ad", "adă", 4, False),
            Word(4, "visa", "V", "", 2, "isa", "visa", 2, False),
        ]
        self.scale = {w.id: 1 for w in self.words}
        self.forms = {
            "visa": {
                "present": dict(form="visează", syllables=3, rhyme="ază", prefix="vi"),
                "imperfect": None,
            }
        }

    def report(self):
        return compare_tenses(self.words, self.scale, self.forms, range(3))

    def test_haiku_uses_surface_counts_and_excludes_missing_slots(self):
        report, examples = self.report()
        for backend in ("render", "vercel"):
            cell = report["cells"][backend]["1-2"]["haiku"]
            self.assertEqual(0, cell["current"]["success"])
            self.assertEqual(3, cell["present"]["success"])
            self.assertEqual(0, cell["imperfect"]["success"])
            self.assertEqual(1, cell["present"]["success_delta"]["delta"])
            self.assertEqual(cell["present"], cell["mixed"])
            self.assertIn(
                "visează", examples[backend]["1-2"]["haiku"]["mixed"]["slots"]
            )

    def test_mirror_requires_distinct_displayed_forms_in_abba_order(self):
        for i, surface in enumerate(["canta", "incanta", "visa", "avisa"], 5):
            for pos in "NAV":
                ident = len(self.words) + 1
                base = pos + str(i)
                self.words.append(Word(ident, base, pos, "M", 2, base, base, 2, False))
                self.scale[ident] = 1
            self.forms[base] = dict(
                present=None,
                imperfect=dict(
                    form=surface, rhyme=surface[-3:], prefix=surface[:2], syllables=2
                ),
            )
        report, samples = self.report()
        for backend in ("render", "vercel"):
            cell = report["cells"][backend]["1-2"]["mirror"]
            self.assertEqual(3, cell["mixed"]["success"])
            self.assertEqual(cell["imperfect"], cell["mixed"])
            a, b, c, d = samples[backend]["1-2"]["mirror"]["mixed"]["slots"][2::3]
            self.assertEqual((a[-3:], b[-3:]), (d[-3:], c[-3:]))
            self.assertNotEqual(a[-3:], b[-3:])
        self.forms["V6"] = self.forms["V5"]
        report, _ = self.report()
        self.assertEqual(
            0, report["cells"]["render"]["1-2"]["mirror"]["mixed"]["success"]
        )

    def test_tautogram_uses_actual_prefix_and_counts_duplicate_ids_by_level(self):
        for i, base in enumerate(["casa", "cal", "calm", "cădea", "cădea"], 1):
            pos = "NNAVV"[i - 1]
            self.words[i - 1 : i] = [
                Word(i, base, pos, "M", 2, base[-3:], base, 2, False)
            ]
        self.scale[5] = 4
        self.forms = {
            "cădea": dict(
                present=dict(form="cade", rhyme="ade", prefix="ca", syllables=2),
                imperfect=None,
            )
        }
        report, _ = self.report()
        for backend in ("render", "vercel"):
            cell = report["cells"][backend]["1-2"]["tautogram"]
            self.assertEqual(0, cell["current"]["success"])
            self.assertEqual(3, cell["mixed"]["success"])
            self.assertEqual(1, cell["mixed"]["unique_verb_forms"])
        self.assertEqual([1, 0, 0, 1, 0], report["availability"]["present"]["ids"])
        self.assertEqual(1, report["availability"]["present"]["distinct_forms"])

    def test_pinned_input_rejects_tampering_or_inconsistent_prefix(self):
        data = json.dumps(dict(word="visa", **self.forms["visa"])).encode()
        digest = hashlib.sha256(data).hexdigest()
        self.assertEqual(self.forms, read_metadata(data, digest))
        with self.assertRaisesRegex(ValueError, "SHA256"):
            read_metadata(data + b" ", digest)
        bad = data.replace(b'"vi"', b'"va"')
        with self.assertRaisesRegex(ValueError, "prefix"):
            read_metadata(bad, hashlib.sha256(bad).hexdigest())

    def test_equal_budgets_and_paired_failures_for_each_template(self):
        report, samples = self.report()
        for backend, budget in (("render", 2), ("vercel", 1)):
            cells = report["cells"][backend]["1-2"]
            self.assertEqual(backend == "vercel", "minimalist" in cells)
            self.assertEqual(
                cells["comparison"]["current"], cells["comparison"]["mixed"]
            )
            self.assertEqual(cells["distih"]["imperfect"], cells["distih"]["mixed"])
            self.assertEqual(3 * budget, cells["haiku"]["current"]["attempts"])
            self.assertEqual(3, cells["haiku"]["mixed"]["gained"])
            self.assertEqual(0, cells["haiku"]["mixed"]["lost"])
            self.assertEqual(0, samples[backend]["1-2"]["haiku"]["mixed"]["seed"])
            self.assertEqual([], samples[backend]["1-2"]["haiku"]["current"]["slots"])

    def test_checks_displayed_rhymes_even_when_index_keys_match(self):
        for i in range(4):
            for pos in "NAV":
                ident = len(self.words) + 1
                base = pos + str(i)
                self.words.append(
                    Word(
                        ident,
                        base,
                        pos,
                        "M",
                        2,
                        "aba" if i < 2 else "aca",
                        base,
                        2,
                        False,
                    )
                )
                self.scale[ident] = 1
            self.forms[base] = dict(present=None, imperfect=None)
        report, _ = self.report()
        current = report["cells"]["render"]["1-2"]["mirror"]["current"]
        self.assertEqual(3, current["constraint_violations"])
