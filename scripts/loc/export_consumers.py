"""Consume scripts/loc/export.sql CSV locally. No credentials or database writes."""

import csv
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path
from tempfile import NamedTemporaryFile

GRID = str.maketrans("ĂÂÎȘŞȚŢ", "AAISSTT")


HEADER = ["id", "word", "type", "gender", "rarity_level", "added"]


def validated(rows):
    seen = set()
    for row in rows:
        ident, word, kind, gender, rarity, new = row
        key = int(ident)
        if (
            key <= 0
            or key in seen
            or not word.strip()
            or kind not in ("N", "V", "A")
            or gender not in (("F", "M", "N") if kind == "N" else ("",))
            or rarity not in ("1", "2", "3", "4", "5")
            or new not in ("t", "f")
        ):
            raise ValueError(f"Invalid or duplicate LOC row {key}")
        seen.add(key)
        yield row


def export(rows):
    groups = defaultdict(list)
    added = []
    for row in validated(rows):
        ident, word, kind, gender, rarity, new = row
        if new == "t":
            added.append((ident, word, kind))
        key = word.upper().translate(GRID)
        if len(key) >= 2 and key.isalpha():
            groups[key].append(row)

    grid, conflicts = [], {}
    for key in sorted(groups, key=lambda k: (len(k), k)):
        variants = groups[key]
        distinct = {tuple(row[1:5]) for row in variants}
        if len(distinct) != 1:
            conflicts[key] = variants
            continue
        ((word, kind, _, rarity),) = distinct
        grid.append(
            dict(
                normalized=key,
                original=word,
                length=len(key),
                word_type=kind,
                rarity_level=int(rarity),
            )
        )
    return grid, conflicts, added


def write_exports(source):
    source = source.absolute()
    if source.name != "source.csv":
        raise ValueError("Expected <variant>/source.csv")
    with source.open(encoding="utf8", newline="") as stream:
        rows = csv.reader(stream)
        if next(rows, []) != HEADER:
            raise ValueError("Expected scripts/loc/export.sql output")
        grid, conflicts, added = export(rows)
    if not grid:
        raise ValueError("Empty LOC6 crossword export")
    for filename, data in [("words.json", grid), ("conflicts.json", conflicts)]:
        source.with_name(filename).write_text(
            json.dumps(data, ensure_ascii=False), encoding="utf8"
        )
    with source.with_name("classify.csv").open(
        "w", encoding="utf8", newline=""
    ) as output:
        writer = csv.writer(output)
        writer.writerow(["word_id", "word", "type"])
        writer.writerows(added)
    update_manifest(source.parent)


FILES = ("source.csv", "words.json", "conflicts.json")


def update_manifest(folder):
    manifest = folder.parent / "SHA256SUMS"
    paths = [f"{folder.name}/{name}" for name in FILES]
    lines = manifest.read_text().splitlines() if manifest.exists() else []
    keep = [line for line in lines if line.partition("  ")[2] not in paths]
    for path in paths:
        digest = hashlib.sha256((folder.parent / path).read_bytes()).hexdigest()
        keep.append(f"{digest}  {path}")
    with NamedTemporaryFile(mode="w", dir=folder.parent, delete=False) as tmp:
        tmp.write("\n".join(sorted(keep)) + "\n")
    Path(tmp.name).replace(manifest)


if __name__ == "__main__":
    write_exports(Path(sys.argv[1]))
