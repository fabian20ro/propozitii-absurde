"""Consume scripts/loc/export.sql CSV locally. No credentials or database writes."""

from collections import defaultdict
import csv
import json
from pathlib import Path
import sys

GRID = str.maketrans("ĂÂÎȘŞȚŢ", "AAISSTT")


def export(rows):
    groups = defaultdict(list)
    added = []
    for row in rows:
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
    with source.open(encoding="utf8", newline="") as stream:
        rows = csv.reader(stream)
        if next(rows, []) != ["id", "word", "type", "gender", "rarity_level", "added"]:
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


if __name__ == "__main__":
    write_exports(Path(sys.argv[1]))
