"""Audit imported forms against pinned LOC and Dexonline data, never executing SQL."""

import csv
import gzip
import hashlib
import json
from collections import Counter, defaultdict
from contextlib import contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZipFile

from export_consumers import HEADER, validated
from loc import parse, records

# Dexonline Inflection IDs. Noun and adjective slots in display order,
# followed by the two stored plural slots. Verbs use simple indicative 3sg.
SLOTS = {
    "M": (1, 5, 3, 7),
    "F": (9, 13, 11, 15),
    "N": (17, 21, 19, 23),
    "MF": (25, 29, 27, 31),
    "A": (25, 33, 27, 35),
    "I": (84, 84, 84, 84),
    "V": (56, 68, 74, 80),
}
SLOTS.update(IL=SLOTS["F"], PT=SLOTS["A"], VT=SLOTS["V"])


def forbidden(slot, flags):
    if slot in SLOTS["V"]:
        return "P" in flags or (slot == 56 and "T" in flags)
    plural = slot in (3, 7, 11, 15, 19, 23, 27, 31, 35)
    definite = slot in (5, 7, 13, 15, 21, 23, 29, 31)
    return ("S" if plural else "P") in flags or ("E" if definite else "A") in flags


class Evidence:
    def __init__(self, lexemes, forms, inventory):
        by_id = {i: tuple(key) for i, *key in lexemes}
        self.keys = set(by_id.values())
        self.classes = {(k[0], k[2]) for k in self.keys}
        self.models = {k[:3] for k in self.keys}
        self.index = defaultdict(dict)
        for i, slot, word in forms:
            if i in by_id and word in inventory:
                self.index[by_id[i], slot].setdefault(word, set()).add(i)

    def witnesses(self, key, slot, word):
        return sorted(self.index[key, slot][word])

    def missing_reason(self, key):
        if key in self.keys:
            return None
        if key[:3] in self.models:
            return "different_restriction"
        if (key[0], key[2]) in self.classes:
            return "different_class"
        return "no_marked_model"

    def check(self, key, slot, value):
        if forbidden(slot, key[3]):
            return "forbidden", []
        options = sorted(self.index.get((key, slot), ()))
        if key not in self.keys:
            return "no_lexeme", []
        if not options:
            return "no_slot", []
        if value is None:
            return ("unfilled" if len(options) == 1 else "multiple_unfilled"), options
        if len(options) > 1:
            return (
                "multiple_matched" if value in options else "multiple_unmatched"
            ), options
        return ("attested" if value in options else "mismatch"), options


def exclusion_reason(base, pos, keys, forms):
    if "-" in base:
        return "hyphen"
    if pos == "V":
        return None
    pairs = {(forms[k][0], forms[k][3]) for k in keys}
    if any(form is None or count is None for form, count in pairs):
        return "missing_form"
    if len(pairs) > 1:
        return "conflict"


def classify(statuses):
    if "forbidden" in statuses:
        return "restricted"
    if "mismatch" in statuses or "multiple_unmatched" in statuses:
        return "mismatch"
    if statuses == {"attested"}:
        return "attested"
    return "unverified"


def verb_support(paradigms, base):
    matches = [
        {s["slot"] for s in p["slots"] if base in s["candidates"]} for p in paradigms
    ]
    common = set.intersection(*matches)
    if common:
        simple = "attested"
    elif all(matches):
        simple = "different_tenses"
    elif any(matches):
        simple = "partial"
    elif all(s["candidates"] for p in paradigms for s in p["slots"]):
        simple = "mismatch"
    else:
        simple = "unverified"
    present = (
        "all"
        if 56 in common
        else "partial"
        if any(56 in m for m in matches)
        else "none"
    )
    return dict(
        present_support=present, simple_indicative=simple, common_slots=sorted(common)
    )


def inspect_ids(rows, entries, forms, evidence):
    for ident, base, pos, gender, level, added in rows:
        keys = entries[base, pos, gender]
        paradigms = []
        statuses = set()
        for key in keys:
            values = (base,) * 4 if pos == "V" else (base, *forms[key][:3])
            slots = []
            for index, (slot, value) in enumerate(zip(SLOTS[key[1]], values)):
                status, options = evidence.check(key, slot, value)
                slots.append(
                    dict(slot=slot, value=value, status=status, candidates=options)
                )
                if index == 0 or (index == 1 and pos != "V"):
                    statuses.add(status)
            paradigms.append(
                dict(key=key, missing=evidence.missing_reason(key), slots=slots)
            )
        exclusion = exclusion_reason(base, pos, keys, forms)
        verdict = "excluded" if exclusion else classify(statuses)
        verb = {}
        if pos == "V":
            verdicts = {classify({status}) for status in statuses}
            if len(verdicts) > 1:
                verdict = "mixed"
            verb = verb_support(paradigms, base)
        yield dict(
            **verb,
            exclusion=exclusion,
            id=ident,
            word=base,
            pos=pos,
            gender=gender,
            level=level,
            added=added,
            verdict=verdict,
            paradigms=paradigms,
        )


def identity(key):
    marked, code, model, _ = key
    base = marked.replace("'", "")
    if code in ("VT", "V"):
        return base, "V", ""
    if code in ("PT", "A") or (code == "I" and model == "9"):
        return base, "A", ""
    if code in ("F", "M", "N", "MF", "IL"):
        return base, "N", {"IL": "F", "MF": "M"}.get(code, code)


def read_import(lines, source):
    entries, forms, _, _ = read_payload(lines, source)
    return entries, forms


def read_payload(lines, source):
    bases = {}
    verbs = {}
    expected = Counter(key for key in source if identity(key))
    entries = defaultdict(list)
    forms = {}
    imported = Counter()
    lines = iter(lines)
    for line in lines:
        if not line.startswith("COPY "):
            continue
        table = line.split()[1]
        for data in lines:
            if data.rstrip() == r"\.":
                break
            row = data.rstrip("\n").split("\t")
            if table == "loc_private.loc_forms":
                key = tuple(row[:4])
                if key in forms or identity(key)[::2] != tuple(row[4:6]):
                    raise ValueError("Invalid form identity")
                values = [None if x == r"\N" else x for x in row[6:9]]
                count = None if row[10] == r"\N" else int(row[10])
                forms[key] = (*values, count)
            elif table == "pg_temp.verb_input":
                # Stored metadata only. Evidence comes independently from Dexonline.
                lemma, tense, word, count, rhyme, _ = row
                if (lemma, tense) in verbs or (word == r"\N") != (count == r"\N"):
                    raise ValueError("Invalid verb row")
                if rhyme != (r"\N" if word == r"\N" else word[-3:]):
                    raise ValueError("Invalid displayed verb rhyme")
                verbs[lemma, tense] = (
                    None if word == r"\N" else (word, int(count), rhyme)
                )
            elif table == "pg_temp.loc_input":
                key = tuple(row[6:])
                ref = identity(key)
                if ref != (row[0], row[1], "" if row[2] == r"\N" else row[2]):
                    raise ValueError("Invalid inventory identity")
                count = int(row[3])
                if bases.setdefault(ref, count) != count:
                    raise ValueError("Inconsistent base counts")
                if key not in imported:
                    entries[ref].append(key)
                imported[key] += 1
            else:
                raise ValueError("Unexpected COPY table")
        else:
            raise ValueError("Truncated COPY")
    if (
        not expected
        or imported != expected
        or forms.keys() != {k for k in expected if identity(k)[1] != "V"}
    ):
        raise ValueError("LOC and imported paradigms disagree")
    return dict(entries), forms, bases, verbs


def active_rows(rows, entries):
    rows = list(validated(rows))
    if {tuple(row[1:4]) for row in rows} != entries.keys():
        raise ValueError("Active snapshot and LOC keys disagree")
    return rows


def report(rows, entries, forms, evidence, details):
    rows = active_rows(rows, entries)
    counts = defaultdict(Counter)
    for r in inspect_ids(rows, entries, forms, evidence):
        details.write(json.dumps(r, ensure_ascii=False) + "\n")
        pos = r["pos"]
        counts[pos][r["verdict"]] += 1
        scope = "excluded" if r["exclusion"] else "eligible"
        missing = {p["missing"] for p in r["paradigms"] if p["missing"]}
        if missing:
            counts[scope + "_evidence"]["+".join(sorted(missing))] += 1
        if r["exclusion"]:
            statuses = {p["slots"][1]["status"] for p in r["paradigms"]}
            counts["excluded_singular"]["+".join(sorted(statuses))] += 1
            counts["exclusions"][r["exclusion"]] += 1
        elif pos == "V":
            counts["simple_indicative"][r["simple_indicative"]] += 1
            counts["present_support"][r["present_support"]] += 1
            for slot in r["common_slots"]:
                counts["common_slots"][str(slot)] += 1
        else:
            for index in (0, 1):
                statuses = {p["slots"][index]["status"] for p in r["paradigms"]}
                counts[pos + ("_base" if index == 0 else "_inflected")][
                    classify(statuses)
                ] += 1
    return dict(counts)


def dump_rows(path, table, width):
    with gzip.open(path) as stream:
        prefix = f"INSERT INTO `{table}` VALUES ".encode()
        yield from records(
            (line.decode() for line in stream if line.startswith(prefix)), table, width
        )


def read_evidence(root, entries):
    with ZipFile(root / "loc-flexiuni-6.0.zip") as archive:
        inventory = set(archive.read("loc-flexiuni-6.0.txt").decode().splitlines())
    dump = root / "dex.sql.gz"
    wanted = {(k[0], k[2]) for group in entries.values() for k in group}
    lexemes = []
    for row in dump_rows(dump, "Lexeme", 23):
        key = (row[1], row[14], row[15], row[16])
        if row[17] == "0" and (key[0], key[2]) in wanted:
            lexemes.append((int(row[0]), *key))
    if not lexemes:
        raise ValueError("No matching Dexonline lexemes")
    slots = {str(slot) for group in SLOTS.values() for slot in group}
    forms = (
        (int(r[4]), int(r[5]), r[2])
        for r in dump_rows(dump, "InflectedForm", 10)
        if r[5] in slots and r[8:] == ["0", "0"]
    )
    return Evidence(lexemes, forms, inventory)


SNAPSHOT = "loc6-rehearsal/rebus-source.csv"


SOURCE_FILES = {"dex.sql.gz", "loc-baza-6.0.zip", "loc-flexiuni-6.0.zip"}


def source_pins():
    pins = {}
    for line in Path(__file__).with_name("sources.sha256").read_text().splitlines():
        digest, path = line.split()
        pins[Path(path).name] = digest
    return pins


def verify_inputs(root, pins, extra=()):
    required = SOURCE_FILES.union(extra)
    missing = required.difference(pins)
    if missing:
        raise ValueError(f"Missing SHA256 for {sorted(missing)}")
    for name, digest in pins.items():
        with (root / name).open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                raise ValueError(f"SHA256 mismatch for {name}")


@contextmanager
def verified_audit(root, pins, filename):
    verify_inputs(root, pins, (SNAPSHOT, "import-loc.sql"))
    with ZipFile(root / "loc-baza-6.0.zip") as archive:
        source = list(
            map(parse, archive.read("loc-baza-6.0.txt").decode().splitlines())
        )
    with (
        (root / SNAPSHOT).open(encoding="utf8", newline="") as stream,
        (root / "import-loc.sql").open(encoding="utf8") as sql,
    ):
        rows = csv.reader(stream)
        if next(rows, None) != HEADER:
            raise ValueError("Expected active source CSV")
        out = NamedTemporaryFile(mode="w", dir=root, encoding="utf8", delete=False)
        temporary = Path(out.name)
        try:
            with out:
                yield rows, source, sql, out
            temporary.replace(root / filename)
        finally:
            temporary.unlink(missing_ok=True)


def run_report(root, pins, reporter, filename):
    with verified_audit(root, pins, filename) as (rows, source, sql, out):
        entries, forms = read_import(sql, source)
        evidence = read_evidence(root, entries)
        return reporter(rows, entries, forms, evidence, out)


def run(root, pins):
    return run_report(root, pins, report, "morphology-ids.jsonl")


def audit_pins():
    pins = {
        SNAPSHOT: "cde43eb0a020403ab255855cb885d766f6d8902012ecf3000aaeee4a8834ac2b"
    }
    pins.update(source_pins())
    for line in Path(__file__).with_name("outputs.sha256").read_text().splitlines():
        digest, path = line.split()
        if path == "build/import-loc.sql":
            pins["import-loc.sql"] = digest
    return pins


if __name__ == "__main__":
    print(json.dumps(run(Path("build"), audit_pins()), indent=2, sort_keys=True))
