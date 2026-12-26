"""Resolve LOC N-Acc forms by exact marked lemma, class and model."""

from collections import Counter, defaultdict
import re
from zipfile import ZipFile

FOLD = str.maketrans("ăâîșț", "aaist", "'’")

# ModelType.canonical in the public dump (participles and long infinitives).
CANONICAL = {"PT": "A", "IL": "F"}

# Inflection.id in the dexonline export, in output slot order
SLOTS = {
    "N": (21, 19, 23),
    "M": (5, 3, 7),
    "F": (13, 11, 15),
    "A": (33, 27, 35),
    "MF": (29, 27, 31),
    "I": (84, 84, 84),
}


# LOC6 has only these four MF rows. MF uses canonical A, but remains a noun.
# https://github.com/mgax/DEXonline/blob/master/docs/schema.txt#L986-L992
# Audit against the pinned dump (never execute the downloaded SQL):
# gzip -dc build/dex.sql.gz | LC_ALL=C grep -aE '^INSERT INTO `(Model|ModelDescription|Transform)`'
# Model.id -> Transform.id per slot 29 / 27 / 31, ordered by applOrder:
# 829 (A70.1) 3 / 18 / 2,18; 852 (A21.1) 3 / 2,24 / 5,24; 933 (A66.1) 3 / 2 / 5.
# Require each rendered spelling to occur in the pinned LOC6 inflections.
MF_FORMS = {
    ("nănăș'el", "70.1"): ("nănășelul", "nănășei", "nănășeii"),
    ("nânăș'el", "70.1"): ("nânășelul", "nânășei", "nânășeii"),
    ("rec'ordman", "21.1"): ("recordmanul", "recordmeni", "recordmenii"),
    ("red'actor", "66.1"): ("redactorul", "redactori", "redactorii"),
}


def parse(line):
    match = re.fullmatch(r"(.+?)\s*([A-Z]+)\s+(\S+)(?:\s+([A-Za-z]+))?", line.strip())
    if not match:
        raise ValueError(line)
    marked, code, model, restriction = match.groups("")
    return marked.replace("’", "'"), code, model, restriction


def supported(code, model):
    # AM/AF/AN lack the full adjective paradigm required by generation.
    return CANONICAL.get(code, code) in SLOTS and (code != "I" or model == "9")


def resolve(lines, lexemes, forms):
    return resolve_entries(map(parse, lines), lexemes, forms)


def resolve_entries(entries, lexemes, forms, inventory=()):
    keys = {
        i: (marked, CANONICAL.get(code, code), model)
        for i, marked, code, model in lexemes
        if supported(code, model)
    }
    models = {(code, model) for _, code, model in keys.values()}
    folded = defaultdict(set)
    for spelling, code, model in keys.values():
        folded[spelling.translate(FOLD), code, model].add(spelling)
    index = defaultdict(set)
    for i, slot, form in forms:
        if i in keys and slot in SLOTS[keys[i][1]]:
            index[keys[i], slot].add(form)
    for (marked, model), triple in MF_FORMS.items():
        models.add(("MF", model))
        for slot, form in zip(SLOTS["MF"], triple):
            if form in inventory:
                index[(marked, "MF", model), slot].add(form)
    for marked, source_code, model, restriction in entries:
        code = CANONICAL.get(source_code, source_code)
        if not supported(source_code, model):
            continue
        spellings = folded[marked.translate(FOLD), code, model]
        values, states = [], []
        for n, slot in enumerate(SLOTS[code]):
            candidates = index.get(((marked, code, model), slot), set())
            definite = code not in ("A", "I") and n != 1
            if ("P" if n == 0 else "S") in restriction or (
                "E" if definite else "A"
            ) in restriction:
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
            source_code,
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


def prepare(lines, dump, inventory):
    entries = [parse(line) for line in lines]
    counts = Counter(entries)
    duplicates = [(*key, n) for key, n in counts.items() if n > 1]
    return entries, list(extract_entries(counts, dump, inventory)), duplicates


def extract(lines, dump, inventory):
    return extract_entries(map(parse, lines), dump, inventory)


def extract_entries(entries, dump, inventory):
    lexemes = (
        (int(r[0]), r[1], r[14], r[15])
        for r in records(dump, "Lexeme", 23)
        if r[17] == "0"
    )
    forms = (
        (int(r[4]), int(r[5]), r[2])
        for r in records(dump, "InflectedForm", 10)
        if r[8:] == ["0", "0"] and r[2] in inventory
    )
    return resolve_entries(entries, lexemes, forms, inventory)


def prepare_archives(base_zip, forms_zip, dump):
    with ZipFile(base_zip) as archive:
        lines = archive.read("loc-baza-6.0.txt").decode().splitlines()
    with ZipFile(forms_zip) as archive:
        inventory = set(archive.read("loc-flexiuni-6.0.txt").decode().splitlines())
    return prepare(lines, dump, inventory)


if __name__ == "__main__":
    import gzip
    from pathlib import Path

    with gzip.open("build/dex.sql.gz") as sql:
        dump = [
            line.decode()
            for line in sql
            if line.startswith(
                (b"INSERT INTO `Lexeme`", b"INSERT INTO `InflectedForm`")
            )
        ]
    entries, rows, duplicates = prepare_archives(
        "build/loc-baza-6.0.zip", "build/loc-flexiuni-6.0.zip", dump
    )
    for name, records_to_write in [
        ("loc-inventory", entries),
        ("loc", rows),
        ("loc-duplicates", duplicates),
    ]:
        Path(f"build/{name}.tsv").write_text(
            "".join("\t".join(map(str, row)) + "\n" for row in records_to_write),
            encoding="utf8",
        )
