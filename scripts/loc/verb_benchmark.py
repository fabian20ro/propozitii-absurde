"""Paired offline trial of LOC 6 verb surfaces on one fixed rarity scale."""

import hashlib
import json
from collections import Counter
from dataclasses import replace

from simulation import RANGES, TEMPLATES, Pool, compare, display, trials


def surfaces(words, forms, tense):
    """Pool uses base for prefix, display and exclusion. Rarity follows the original ID."""
    for w in words:
        if w.pos != "V":
            yield w
        elif slot := forms[w.base][tense]:
            yield replace(
                w,
                base=slot["form"],
                form=slot["form"],
                syllables=slot["syllables"],
                count=slot["syllables"],
                rhyme=slot["rhyme"],
            )


def valid_constraints(kind, row):
    if kind == "mirror":
        a, b, c, d = [text[-3:] for text in list(display(kind, row))[2::3]]
        return a == d and b == c and a != b
    if kind == "tautogram":
        return len({text[:2] for text in display(kind, row)}) == 1
    if kind == "haiku":
        noun, adjective, verb, last = row
        adj_count = adjective.count if noun.gender == "F" else adjective.syllables
        return (noun.count, adj_count + verb.syllables, last.count) == (5, 7, 5)
    return True


MIXED = {
    "definition": "present",
    "tautogram": "present",
    "haiku": "present",
    "distih": "imperfect",
    "mirror": "imperfect",
}


def compare_template(pools, backend, kind, seeds, scale):
    results = {v: trials(pool, kind, backend, seeds) for v, pool in pools.items()}
    reference = results["current"][0]
    cell, sample = {}, {}
    for v, (draws, summary) in results.items():
        summary.update(compare(draws, reference, scale, scale, kind))
        verbs = [w for row in draws for w in row if w.pos == "V"]
        summary.update(
            verb_tokens=len(verbs), unique_verb_forms=len({w.base for w in verbs})
        )
        summary["gained"] = sum(bool(d) and not r for d, r in zip(draws, reference))
        summary["lost"] = sum(bool(r) and not d for d, r in zip(draws, reference))
        summary["constraint_violations"] = sum(
            not valid_constraints(kind, row) for row in draws if row
        )
        cell[v] = summary
        sample[v] = dict(seed=seeds[0], slots=list(display(kind, draws[0])))
    selected = MIXED.get(kind, "current")
    cell["mixed"] = cell[selected]
    sample["mixed"] = sample[selected]
    return cell, sample


def compare_tenses(words, scale, forms, seeds):
    seeds = tuple(seeds)
    variants = {"current": words}
    for tense in ("present", "imperfect"):
        variants[tense] = list(surfaces(words, forms, tense))
    availability = {}
    for v, rows in variants.items():
        verbs = [w for w in rows if w.pos == "V"]
        counts = Counter(scale[w.id] for w in verbs)
        availability[v] = dict(
            ids=[counts[i] for i in range(1, 6)],
            distinct_forms=len({w.base for w in verbs}),
        )
    cells = {"render": {}, "vercel": {}}
    examples = {backend: {} for backend in cells}
    for lo, hi in RANGES:
        pools = {
            v: Pool([w for w in rows if lo <= scale[w.id] <= hi], lo)
            for v, rows in variants.items()
        }
        for backend in cells:
            group = cells[backend][f"{lo}-{hi}"] = {}
            samples = examples[backend][f"{lo}-{hi}"] = {}
            for kind in TEMPLATES:
                if kind == "minimalist" and backend == "render":
                    continue
                group[kind], samples[kind] = compare_template(
                    pools, backend, kind, seeds, scale
                )
    return dict(cells=cells, availability=availability), examples


def read_metadata(data, digest):
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("Verb metadata SHA256 mismatch")
    forms = {}
    for line in data.splitlines():
        row = json.loads(line)
        word = row.pop("word")
        if word in forms:
            raise ValueError("Duplicate verb spelling")
        for tense in ("present", "imperfect"):
            slot = row[tense]
            if slot is not None and slot["prefix"] != slot["form"][:2]:
                raise ValueError("Invalid verb prefix")
        forms[word] = row
    return forms


if __name__ == "__main__":
    import argparse
    from pathlib import Path

    from benchmark import eligible, verified_paths

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("handoff", type=Path)
    root = parser.parse_args().handoff
    words, scales, coverage = eligible(root, *verified_paths(root))
    forms = read_metadata(
        Path("build/loc-verb-metadata.jsonl").read_bytes(),
        "fdd251592237d5b7d2d7c5e287e33767129be72c22cb749721dd6355d6ddccc5",
    )
    if forms.keys() != {w.base for w in words if w.pos == "V"}:
        raise ValueError("Verb spelling inventory mismatch")
    report, examples = compare_tenses(words, scales["baseline"], forms, range(41, 1041))
    report.update(coverage=coverage, scale="baseline", first_seed=41, last_seed=1040)
    Path("build/verb-examples.json").write_text(
        json.dumps(examples, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf8",
    )
    print(json.dumps(report, indent=2, sort_keys=True))
