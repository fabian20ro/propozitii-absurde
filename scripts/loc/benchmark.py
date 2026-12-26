"""Offline LOC 6 rehearsal. Parse COPY payloads only, never execute SQL."""

import csv
import hashlib
import io
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

from export_consumers import FILES, HEADER, validated
from simulation import simulate

VARIANTS = ("migration", "baseline", "nemotron")


@dataclass(frozen=True)
class Word:
    id: int
    base: str
    pos: str
    gender: str
    syllables: int
    rhyme: str
    form: str
    count: int
    added: bool


def morphology(path):
    forms = defaultdict(set)
    keys = {}
    with path.open(encoding="utf8") as lines:
        for line in lines:
            if not line.startswith("COPY "):
                continue
            table = line.split()[1]
            for data in lines:
                if data.rstrip() == r"\.":
                    break
                row = data.rstrip("\n").split("\t")
                if table == "loc_private.loc_forms":
                    forms[row[4], row[5]].add((row[6], row[10]))
                elif table == "pg_temp.loc_input":
                    base, pos, gender, syllables, rhyme = row[:5]
                    keys[base, pos, "" if gender == r"\N" else gender] = (
                        int(syllables),
                        rhyme,
                    )
    return forms, keys


def sources(root, inventory):
    manifest = (root / "SHA256SUMS").read_text().splitlines()
    active = {}
    seen = set()
    with inventory.open(encoding="utf8", newline="") as f:
        for r in csv.DictReader(f):
            i = int(r["word_id"])
            if i in seen or r["added"] not in ("True", "False"):
                raise ValueError("Invalid inventory identity")
            seen.add(i)
            if r["status"] != "inactive":
                active[i] = (
                    r["word"],
                    r["type"],
                    r["gender"],
                    r["added"] == "True",
                    int(r["rarity_level"]),
                )
    scales = {}
    for variant in VARIANTS:
        for name in FILES:
            path = f"{variant}/{name}"
            data = (root / path).read_bytes()
            if [x for x in manifest if x.endswith("  " + path)] != [
                f"{hashlib.sha256(data).hexdigest()}  {path}"
            ]:
                raise ValueError(f"SHA256 mismatch for {path}")
            if name == "source.csv":
                source = data
        reader = csv.reader(io.StringIO(source.decode("utf8")))
        if next(reader, None) != HEADER:
            raise ValueError("Invalid source header")
        scale = {}
        for ident, base, pos, gender, level, new in validated(reader):
            i = int(ident)
            if i not in active or active[i][:4] != (base, pos, gender, new == "t"):
                raise ValueError(f"{variant} identity mismatch at ID {i}")
            if (variant == "migration" or new == "f") and active[i][4] != int(level):
                raise ValueError(f"{variant} unexpected level change at ID {i}")
            scale[i] = int(level)
        if not scale or scale.keys() != active.keys():
            raise ValueError("Incomplete identity set")
        scales[variant] = scale
    return scales, active, len(seen) - len(active)


def eligible(root, inventory, sql):
    scales, active, inactive = sources(root, inventory)
    forms, keys = morphology(sql)
    coverage = Counter()
    words = []
    coverage.update(inactive=inactive, active=len(active))
    for ident, (base, pos, gender, added, _) in sorted(active.items()):
        key = base, pos, gender
        if key not in keys:
            coverage["missing"] += 1
            continue
        if "-" in base:
            coverage["hyphen"] += 1
            continue
        syllables, rhyme = keys[key]
        if pos == "V":
            form, count = base, syllables
        else:
            options = forms[base, gender]
            if len(options) != 1 or r"\N" in next(iter(options)):
                coverage["unresolved"] += 1
                continue
            ((form, count),) = options
        words.append(
            Word(ident, base, pos, gender, syllables, rhyme, form, int(count), added)
        )
    coverage["eligible"] = len(words)
    return words, scales, dict(coverage)


def measure(root, inventory, sql, seeds):
    words, scales, coverage = eligible(root, inventory, sql)
    availability = {}
    for variant, scale in scales.items():
        counts = Counter((w.pos, scale[w.id]) for w in words)
        availability[variant] = {p: [counts[p, i] for i in range(1, 6)] for p in "NAV"}
    return dict(
        cells=simulate(words, scales, seeds),
        coverage=dict(coverage),
        availability=availability,
    )


def verified_paths(handoff):
    inventory = handoff.parent / "rehearsal/inventory.csv"
    sql = Path("build/import-loc.sql")
    pins = {
        sql: next(
            line.split()[0]
            for line in Path("scripts/loc/outputs.sha256").read_text().splitlines()
            if line.endswith("  build/import-loc.sql")
        ),
        inventory: "45423028219c5254d3cf24c6f9a5cd21a539f1c357e71cc63de7cef2d266cf2c",
        handoff
        / "SHA256SUMS": "573d1979ca9e19ca21336345a80a176503b5204c3756d4bdbf41c518ce5de45a",
    }
    for path, digest in pins.items():
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Snapshot mismatch for {path.name}")
    return inventory, sql


if __name__ == "__main__":
    import argparse
    import json

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("handoff", type=Path)
    args = parser.parse_args()
    inventory, sql = verified_paths(args.handoff)
    print(
        json.dumps(
            measure(args.handoff, inventory, sql, range(41, 1041)),
            sort_keys=True,
            indent=2,
        )
    )
