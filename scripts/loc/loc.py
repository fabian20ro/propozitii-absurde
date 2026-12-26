"""Resolve LOC N-Acc forms by exact marked lemma, class and model."""

from collections import defaultdict
import re

FOLD = str.maketrans("ăâîșț", "aaist", "'’")

# ModelType.canonical in the public dump (participles and long infinitives).
CANONICAL = {"PT": "A", "IL": "F"}

# Inflection.id in the dexonline export, in output slot order
SLOTS = {
    "N": (21, 19, 23),
    "M": (5, 3, 7),
    "F": (13, 11, 15),
    "A": (33, 27, 35),
    "MF": (),
    "I": (84, 84, 84),
}


def parse(line):
    match = re.fullmatch(r"(.+?)\s*([A-Z]+)\s+(\S+)\s*([A-Z]?)", line.strip())
    if not match:
        raise ValueError(line)
    marked, code, model, restriction = match.groups()
    return marked.replace("’", "'"), code, model, restriction


def resolve(lines, lexemes, forms):
    keys = {
        i: (marked, CANONICAL.get(code, code), model)
        for i, marked, code, model in lexemes
    }
    models = {(code, model) for _, code, model in keys.values()}
    folded = defaultdict(set)
    for spelling, code, model in keys.values():
        folded[spelling.translate(FOLD), code, model].add(spelling)
    index = defaultdict(set)
    for i, slot, form in forms:
        if i in keys and slot in SLOTS[keys[i][1]]:
            index[keys[i], slot].add(form)
    for line in lines:
        marked, code, model, restriction = parse(line)
        if code not in SLOTS or (code == "I" and model != "9"):
            continue
        spellings = folded[marked.translate(FOLD), code, model]
        values, states = [], []
        for n, slot in enumerate(SLOTS[code] or (None,) * 3):
            candidates = index.get(((marked, code, model), slot), set())
            if restriction == ("P" if n == 0 else "S"):
                state = "forbidden"
            elif len(candidates) > 1:
                state = "ambiguous"
            elif candidates:
                state = "ok"
            elif marked not in spellings and len(spellings) > 1:
                state = "ambiguous"
            elif (code, model) not in models:
                state = "unknown_model"
            else:
                state = "missing"
            states.append(state)
            values.append(next(iter(candidates)) if state == "ok" else "")
        gender = "" if code in ("A", "I") else code[0]
        yield (
            marked,
            code,
            model,
            restriction,
            marked.replace("'", ""),
            gender,
            *values,
            ",".join(states),
        )


def agree(adjective, gender, *, plural):
    """Select an imported adjective slot, retaining the non-resolution reason."""
    if gender not in ("M", "N", "F") or adjective[5] != "":
        raise ValueError("Expected an adjective and a noun gender")
    if not plural and gender != "F":
        return adjective[4], "ok"
    slot = (1 if gender == "M" else 2) if plural else 0
    return adjective[6 + slot], adjective[9].split(",")[slot]


def records(lines, table, width):
    import csv

    prefix = f"INSERT INTO `{table}` VALUES ("
    for line in lines:
        if line.startswith(prefix):
            data = line.strip().removeprefix(prefix).removesuffix(");")
            for row in csv.reader(
                re.split(r"\),\((?=\d+,)", data), quotechar="'", escapechar="\\"
            ):
                if len(row) != width:
                    raise ValueError(f"Unexpected {table} schema at {row[0]}")
                yield row


def extract(lines, dump, inventory):
    lexemes = (
        (int(r[0]), r[1], r[14], r[15])
        for r in records(dump, "Lexeme", 23)
        if (r[14] in SLOTS or r[14] in CANONICAL)
        and r[17] == "0"
        and (r[14] != "I" or r[15] == "9")
    )
    forms = (
        (int(r[4]), int(r[5]), r[2])
        for r in records(dump, "InflectedForm", 10)
        if r[8:] == ["0", "0"] and r[2] in inventory
    )
    return resolve(lines, lexemes, forms)


if __name__ == "__main__":
    import gzip
    from pathlib import Path
    from zipfile import ZipFile

    with ZipFile("build/loc-flexiuni-5.0.zip") as archive:
        inventory = set(archive.read("loc-flexiuni-5.0.txt").decode().splitlines())
    with gzip.open("build/dex.sql.gz") as sql:
        dump = [
            line.decode()
            for line in sql
            if line.startswith(
                (b"INSERT INTO `Lexeme`", b"INSERT INTO `InflectedForm`")
            )
        ]
    with open("src/main/resources/words.txt", encoding="utf8") as lines:
        lines = list(lines)
    rows = list(extract(lines, dump, inventory))
    Path("build/loc-inventory.tsv").write_text(
        "".join("\t".join(parse(line)) + "\n" for line in lines), encoding="utf8"
    )
    Path("build/loc.tsv").write_text(
        "".join("\t".join(row) + "\n" for row in rows), encoding="utf8"
    )
