"""Offline LOC 6.0 Mirror inventory and ABBA audit."""

import json
from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from math import comb
from pathlib import Path
from zipfile import ZipFile

from audit import audit_pins, dump_rows, forbidden, verified_audit
from syllables import inventory as surfaces
from syllables import segmentation
from verbs import TENSES


@dataclass
class Verb:
    id: str
    level: int
    word: str
    rhyme: str
    tense: str
    keys: list


def inventory(rows, source, sql):
    for s in surfaces(rows, source, sql):
        if s.role in TENSES:
            yield Verb(s.id, s.level, s.word, s.rhyme, s.role, s.keys)


def final_segment(word, annotations):
    endings = set()
    for annotation in annotations:
        for variant in annotation.split(","):
            parts = segmentation(word, variant)
            if not parts:
                return None
            endings.add(parts[-1])
    return endings.pop() if len(endings) == 1 else None


class Evidence:
    def __init__(self, lexemes, forms):
        by_id = {i: (key, pron, graphic) for i, key, pron, graphic in lexemes}
        self.index = defaultdict(set)
        for i, slot, marked, word in forms:
            if i in by_id:
                key, pron, graphic = by_id[i]
                self.index[key, slot].add((i, marked, word, pron, graphic))

    def inspect(self, v):
        witnesses = []
        tails = set()
        annotations = set()
        issues = set()
        graphics, pronunciations = [], []
        slot = TENSES[v.tense]
        for key in v.keys:
            if forbidden(slot, key[3]):
                raise ValueError("Imported verb slot forbidden by LOC")
            forms = self.index.get((key, slot), ())
            if not forms:
                issues.add("missing")
            for i, marked, word, pron, graphic in forms:
                if word != v.word or marked.replace("'", "") != word:
                    raise ValueError("Inconsistent displayed surface")
                witnesses.append((i, marked))
                if marked.count("'") != 1 or marked.endswith("'"):
                    issues.add("unmarked")
                else:
                    tails.add(marked.split("'")[1])
                graphics.append(graphic)
                pronunciations.append(pron)
                if marked != key[0]:
                    annotations.add("changed_form")
                elif pron in ("", "NULL"):
                    annotations.add("missing")
                else:
                    annotations.add("annotated")
        if len(tails) > 1:
            issues.add("conflict")
        status = "+".join(sorted(issues)) or "marked"
        exact = not issues and "changed_form" not in annotations
        return dict(
            graphic_final=final_segment(v.word, graphics) if exact else None,
            pronounced_final=final_segment(v.word, pronunciations) if exact else None,
            status=status,
            tail=None if issues else tails.pop(),
            pronunciation="unresolved" if issues else "+".join(sorted(annotations)),
            witnesses=sorted(witnesses),
        )


def arrangements(pairs):
    # Choose distinct ordered groups and either order within each pair.
    pairs = list(pairs)
    return 4 * (sum(pairs) ** 2 - sum(n * n for n in pairs))


def mirror(pool, lo, hi, tense="imperfect"):
    groups = defaultdict(lambda: defaultdict(set))
    sizes = Counter()
    for v, tail in pool:
        if v.tense == tense and lo <= v.level <= hi:
            sizes[v.rhyme] += 1
            groups[v.rhyme][v.word].add(tail)

    pairs = []
    resolved = []
    matching = []
    by_tail = defaultdict(list)
    totals = Counter()
    for words in groups.values():
        tails = Counter(
            next(iter(options))
            for options in words.values()
            if len(options) == 1 and None not in options
        )
        totals.update(tails)
        if len(words) < 2:
            continue
        pairs.append(comb(len(words), 2))
        resolved.append(comb(sum(tails.values()), 2))
        same = 0
        for tail, count in tails.items():
            n = comb(count, 2)
            by_tail[tail].append(n)
            same += n
        matching.append(same)
    total = arrangements(pairs)
    resolved_quads = arrangements(resolved)
    within_pair_matches = arrangements(matching)
    collapsed = sum(arrangements(counts) for counts in by_tail.values())
    return dict(
        ids=sum(sizes.values()),
        tail_count=len(totals),
        largest_tail_group=max(totals.values(), default=0),
        paired_tails=sum(n >= 2 for n in totals.values()),
        duplicate_only_groups=sum(
            n > 1 and len(groups[k]) == 1 for k, n in sizes.items()
        ),
        same_tail_pairs=sum(matching),
        unresolved_pairs=sum(pairs) - sum(resolved),
        same_tail_outside_key=sum(comb(n, 2) for n in totals.values()) - sum(matching),
        spellings=sum(map(len, groups.values())),
        groups=len(pairs),
        pairs=sum(pairs),
        abba=dict(
            total=total,
            distinct=within_pair_matches - collapsed,
            collapsed=collapsed,
            split=resolved_quads - within_pair_matches,
            unresolved=total - resolved_quads,
        ),
    )


def alternatives(pool, lo, hi):
    selected = [
        (v, tail) for v, tail in pool if v.tense == "imperfect" and lo <= v.level <= hi
    ]
    two = [(replace(v, rhyme=v.word[-2:]), tail) for v, tail in selected]
    current = [(v, v.word[-2:]) for v, _ in selected]
    return dict(
        two_letters=mirror(two, lo, hi),
        current_by_two_letters=mirror(current, lo, hi)["abba"],
    )


def segment_scenario(pool, lo, hi):
    selected = [
        (v, tail, end)
        for v, tail, end in pool
        if v.tense == "imperfect" and lo <= v.level <= hi
    ]
    endings = defaultdict(set)
    for v, _, end in selected:
        endings[v.word].add(end)
    certain = [
        (replace(v, rhyme=end), tail)
        for v, tail, end in selected
        if end is not None and len(endings[v.word]) == 1
    ]
    return mirror(certain, lo, hi)


def load_evidence(root, verbs):
    wanted = {k for v in verbs for k in v.keys}
    dump = root / "dex.sql.gz"
    lexemes = []
    for r in dump_rows(dump, "Lexeme", 23):
        key = r[1], r[14], r[15], r[16]
        if key in wanted and r[17] == "0":
            lexemes.append((int(r[0]), key, r[11], r[10]))
    with ZipFile(root / "loc-flexiuni-6.0.zip") as archive:
        words = set(archive.read("loc-flexiuni-6.0.txt").decode().splitlines())
    slots = {str(slot) for slot in TENSES.values()}
    forms = (
        (int(r[4]), int(r[5]), r[1], r[2])
        for r in dump_rows(dump, "InflectedForm", 10)
        if r[5] in slots and r[8:] == ["0", "0"] and r[2] in words
    )
    return Evidence(lexemes, forms)


def run(root, pins):
    with verified_audit(root, pins, "rhyme-verbs.jsonl") as (rows, source, sql, out):
        verbs = list(inventory(rows, source, sql))
        evidence = load_evidence(root, verbs)
        report = {
            tense: dict(stress=Counter(), pronunciation=Counter()) for tense in TENSES
        }
        pool = []
        segments = {"graphic_final": [], "pronounced_final": []}
        for v in verbs:
            detail = evidence.inspect(v)
            report[v.tense]["stress"][detail["status"]] += 1
            report[v.tense]["pronunciation"][detail["pronunciation"]] += 1
            out.write(json.dumps({**vars(v), **detail}, ensure_ascii=False) + "\n")
            pool.append((v, detail["tail"]))
            if v.tense == "imperfect":
                for field in segments:
                    segments[field].append((v, detail["tail"], detail[field]))
        for name, tense in (("mirror", "imperfect"), ("present_scenario", "present")):
            report[name] = {
                f"{lo}-{hi}": mirror(pool, lo, hi, tense)
                for lo in range(1, 6)
                for hi in range(lo, 6)
            }
        report["alternatives"] = {}
        for lo in range(1, 6):
            for hi in range(lo, 6):
                cell = alternatives(pool, lo, hi)
                for field, items in segments.items():
                    cell[field] = segment_scenario(items, lo, hi)
                report["alternatives"][f"{lo}-{hi}"] = cell
        return report


if __name__ == "__main__":
    print(json.dumps(run(Path("build"), audit_pins()), indent=2, sort_keys=True))
