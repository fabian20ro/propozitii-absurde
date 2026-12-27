"""Offline LOC 6.0 audit of stored counts against explicit segmentations."""

import csv
import json
from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZipFile

from audit import (
    SLOTS,
    SNAPSHOT,
    active_rows,
    audit_pins,
    dump_rows,
    exclusion_reason,
    forbidden,
    identity,
    read_import,
    verify_inputs,
)
from export_consumers import HEADER
from loc import parse
from simulation import RANGES
from verbs import TENSES


def compare(word, stored, annotations):
    counts = set()
    issues = set()
    for annotation in annotations:
        if annotation in ("", "NULL"):
            issues.add("missing")
            continue
        for variant in annotation.split(","):
            parts = variant.strip().split("-")
            if (
                len(parts) < 2
                or not all(p.isalpha() for p in parts)
                or "".join(parts) != word
            ):
                issues.add("unsupported")
            else:
                counts.add(len(parts))
    if len(counts) > 1:
        issues.add("conflict")
    status = "+".join(sorted(issues)) or ("same" if stored in counts else "different")
    return dict(status=status, counts=sorted(counts))


def assess(word, stored, annotations):
    graphic, pronunciation = zip(*annotations)
    return dict(
        graphic=compare(word, stored, graphic),
        pronunciation=compare(word, stored, pronunciation),
    )


class Evidence:
    def __init__(self, lexemes, forms):
        self.by_key = defaultdict(list)
        self.stress = defaultdict(set)
        wanted = {}
        for ident, key, base, graphic, pron in lexemes:
            self.by_key[key].append((ident, graphic, pron))
            wanted[ident] = base
        for ident, slot, marked, word in forms:
            if wanted.get(ident) == word:
                self.stress[ident, slot].add(marked)

    def inspect(self, keys, index, word, stored):
        issues = set()
        witnesses = []
        for key in keys:
            marked, code, _, _ = key
            slot = SLOTS[code][index]
            if word != identity(key)[0]:
                issues.add("changed_form")
                continue
            if key not in self.by_key:
                issues.add("no_lexeme")
                continue
            for ident, graphic, pron in self.by_key[key]:
                stress = self.stress.get((ident, slot))
                if not stress:
                    issues.add("no_slot")
                elif stress != {marked}:
                    issues.add("different_stress")
                else:
                    witnesses.append((ident, graphic, pron))
        if issues:
            verdict = dict(status="+".join(sorted(issues)), counts=[])
            return dict(graphic=verdict, pronunciation=verdict)
        return dict(
            witnesses=sorted(witnesses),
            **assess(word, stored, [(g, p) for _, g, p in witnesses]),
        )


@dataclass
class Surface:
    id: str
    base: str
    gender: str
    level: int
    keys: list
    role: str
    index: int
    word: str
    stored: int


def metadata(sql):
    bases = {}
    verbs = {}
    for line in sql:
        if not line.startswith("COPY "):
            continue
        table = line.split()[1]
        for data in sql:
            if data.rstrip() == r"\.":
                break
            row = data.rstrip("\n").split("\t")
            if table == "pg_temp.loc_input":
                key = identity(tuple(row[6:]))
                count = int(row[3])
                if bases.setdefault(key, count) != count:
                    raise ValueError("Inconsistent base counts")
            elif table == "pg_temp.verb_input":
                lemma, tense, word, count, _, _ = row
                if (lemma, tense) in verbs or (word == r"\N") != (count == r"\N"):
                    raise ValueError("Invalid verb row")
                verbs[lemma, tense] = None if word == r"\N" else (word, int(count))
    if verbs.keys() != {(w, t) for w, p, _ in bases if p == "V" for t in TENSES}:
        raise ValueError("Incomplete V9 inventory")
    return bases, verbs


def inventory(rows, source, sql):
    entries, forms = read_import(sql, source)
    sql.seek(0)
    bases, verbs = metadata(sql)
    for ident, base, pos, gender, level, _ in active_rows(rows, entries):
        key = base, pos, gender
        keys = entries[key]
        if exclusion_reason(base, pos, keys, forms):
            continue
        common = (ident, base, gender, int(level), keys)
        if pos == "V":
            for index, tense in enumerate(TENSES):
                if pair := verbs[base, tense]:
                    yield Surface(*common, tense, index, *pair)
            continue
        if pos == "A" or not any(forbidden(SLOTS[k[1]][0], k[3]) for k in keys):
            yield Surface(
                *common,
                "head" if pos == "N" else "masculine_neuter",
                0,
                base,
                bases[key],
            )
        ((word, count),) = {(forms[k][0], forms[k][3]) for k in keys}
        yield Surface(*common, "definite" if pos == "N" else "feminine", 1, word, count)


TARGET = {"definite": 5, "masculine_neuter": 4, "feminine": 4, "present": 3}


def haiku(pool):
    candidates = [s for s in pool if TARGET.get(s.role) == s.stored]
    result = {}
    for lo, hi in RANGES:
        selected = [s for s in candidates if lo <= s.level <= hi]
        counts = Counter(s.role for s in selected)
        nouns = [s for s in selected if s.role == "definite"]
        by_base = Counter(n.base for n in nouns)
        pairs = sum(
            (len(nouns) - by_base[n.base])
            * counts["feminine" if n.gender == "F" else "masculine_neuter"]
            for n in nouns
        )
        result[f"{lo}-{hi}"] = {role: counts[role] for role in TARGET}
        result[f"{lo}-{hi}"]["tuples"] = pairs * counts["present"]
    return result


def load_evidence(root, source):
    with ZipFile(root / "loc-flexiuni-6.0.zip") as archive:
        words = set(archive.read("loc-flexiuni-6.0.txt").decode().splitlines())
    dump = root / "dex.sql.gz"
    wanted = set(source)
    lexemes = []
    for r in dump_rows(dump, "Lexeme", 23):
        key = r[1], r[14], r[15], r[16]
        if (
            key in wanted
            and r[17] == "0"
            and r[2] in words
            and r[2] == key[0].replace("'", "")
        ):
            lexemes.append((int(r[0]), key, r[2], r[10], r[11]))
    forms = (
        (int(r[4]), int(r[5]), r[1], r[2])
        for r in dump_rows(dump, "InflectedForm", 10)
        if r[8:] == ["0", "0"]
    )
    return Evidence(lexemes, forms)


def report(pool, evidence, out):
    summary = {name: defaultdict(Counter) for name in ("graphic", "pronunciation")}
    haiku_evidence = defaultdict(lambda: defaultdict(Counter))
    scenario = []
    crossings = defaultdict(Counter)
    for s in pool:
        result = evidence.inspect(s.keys, s.index, s.word, s.stored)
        for name in summary:
            status = result[name]["status"]
            summary[name][s.role][status] += 1
            if TARGET.get(s.role) == s.stored:
                haiku_evidence[s.role][name][status] += 1
        graphic = result["graphic"]
        if graphic["status"] == "different" and s.role in TARGET:
            if s.stored == TARGET[s.role]:
                crossings[s.role]["leave"] += 1
            elif graphic["counts"][0] == TARGET[s.role]:
                crossings[s.role]["enter"] += 1
        scenario.append(
            replace(s, stored=graphic["counts"][0])
            if graphic["status"] == "different"
            else s
        )
        out.write(json.dumps({**vars(s), **result}, ensure_ascii=False) + "\n")
    return dict(
        **summary,
        crossings=crossings,
        haiku_evidence=haiku_evidence,
        stored=haiku(pool),
        graphic_scenario=haiku(scenario),
    )


def run(root, pins):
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
        pool = list(inventory(rows, source, sql))
    evidence = load_evidence(root, source)
    out = NamedTemporaryFile(mode="w", dir=root, encoding="utf8", delete=False)
    temp = Path(out.name)
    try:
        with out:
            summary = report(pool, evidence, out)
        temp.replace(root / "syllable-roles.jsonl")
    finally:
        temp.unlink(missing_ok=True)
    return summary


if __name__ == "__main__":
    print(json.dumps(run(Path("build"), audit_pins()), indent=2, sort_keys=True))
