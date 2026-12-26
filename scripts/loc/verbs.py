"""Offline LOC 6 indicative third-person singular forms."""

import json
from collections import Counter, defaultdict
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZipFile

from audit import identity, read_evidence, source_pins, verify_inputs
from loc import parse

TENSES = {"present": 56, "imperfect": 68}


def resolve(key, evidence):
    if key[1] not in ("V", "VT"):
        raise ValueError("Expected V or VT")
    result = {"key": key, "witnesses": {}}
    for tense, slot in TENSES.items():
        status, options = evidence.check(key, slot, None)
        result["witnesses"][str(slot)] = {
            word: evidence.witnesses(key, slot, word) for word in options
        }
        result[tense] = dict(
            slot=slot,
            status={"unfilled": "ok", "multiple_unfilled": "ambiguous"}.get(
                status, status
            ),
            candidates=options,
        )
    return result


def spelling_report(word, keys, evidence):
    paradigms = [resolve(k, evidence) for k in sorted(keys)]
    row = dict(word=word, paradigms=paradigms)
    for tense in TENSES:
        slots = [p[tense] for p in paradigms]
        issues = {s["status"] for s in slots if s["status"] != "ok"}
        values = {s["candidates"][0] for s in slots if s["status"] == "ok"}
        if len(values) > 1:
            issues.add("conflict")
        row[tense] = dict(
            unanimous=None if issues else values.pop(), issues=sorted(issues)
        )
    return row


def run(root, pins):
    verify_inputs(root, pins)
    groups = defaultdict(set)
    with ZipFile(root / "loc-baza-6.0.zip") as archive:
        for line in archive.read("loc-baza-6.0.txt").decode().splitlines():
            key = parse(line)
            if key[1] in ("V", "VT"):
                groups[identity(key)[0]].add(key)
    evidence = read_evidence(root, groups)
    counts = {tense: Counter() for tense in TENSES}
    consensus = {tense: Counter() for tense in TENSES}
    out = NamedTemporaryFile(mode="w", dir=root, encoding="utf8", delete=False)
    temp = Path(out.name)
    try:
        with out:
            for word, keys in sorted(groups.items()):
                row = spelling_report(word, keys, evidence)
                for tense in TENSES:
                    counts[tense].update(p[tense]["status"] for p in row["paradigms"])
                    consensus[tense]["+".join(row[tense]["issues"]) or "ok"] += 1
                out.write(json.dumps(row, ensure_ascii=False) + "\n")
        temp.replace(root / "loc-verbs.jsonl")
    finally:
        temp.unlink(missing_ok=True)
    return dict(consensus=consensus, paradigms=counts, spellings=len(groups))


if __name__ == "__main__":
    print(json.dumps(run(Path("build"), source_pins()), indent=2, sort_keys=True))
