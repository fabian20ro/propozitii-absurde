"""Offline LOC 6.0 Mirror inventory and ABBA audit."""

import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from math import comb
from pathlib import Path
from zipfile import ZipFile

from audit import audit_pins, dump_rows, forbidden, verified_audit
from syllables import inventory as surfaces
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
    # read_payload rejects any stored key that differs from this suffix.
    for s in surfaces(rows, source, sql):
        if s.role in TENSES:
            yield Verb(s.id, s.level, s.word, s.word[-3:], s.role, s.keys)


class Evidence:
    def __init__(self, lexemes, forms):
        by_id = {i: (key, pron) for i, key, pron in lexemes}
        self.index = defaultdict(set)
        for i, slot, marked, word in forms:
            if i in by_id:
                key, pron = by_id[i]
                self.index[key, slot].add((i, marked, word, pron))

    def inspect(self, v):
        witnesses = []
        tails = set()
        annotations = set()
        issues = set()
        slot = TENSES[v.tense]
        for key in v.keys:
            if forbidden(slot, key[3]):
                raise ValueError("Imported verb slot forbidden by LOC")
            forms = self.index.get((key, slot), ())
            if not forms:
                issues.add("missing")
            for i, marked, word, pron in forms:
                if word != v.word or marked.replace("'", "") != word:
                    raise ValueError("Inconsistent displayed surface")
                witnesses.append((i, marked))
                if marked.count("'") != 1 or marked.endswith("'"):
                    issues.add("unmarked")
                else:
                    tails.add(marked.split("'")[1])
                if marked != key[0]:
                    annotations.add("changed_form")
                elif pron in ("", "NULL"):
                    annotations.add("missing")
                else:
                    annotations.add("annotated")
        if len(tails) > 1:
            issues.add("conflict")
        status = "+".join(sorted(issues)) or "marked"
        return dict(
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
    known = arrangements(resolved)
    equal = arrangements(matching)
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
            distinct=equal - collapsed,
            collapsed=collapsed,
            split=known - equal,
            unresolved=total - known,
        ),
    )


def load_evidence(root, verbs):
    wanted = {k for v in verbs for k in v.keys}
    dump = root / "dex.sql.gz"
    lexemes = []
    for r in dump_rows(dump, "Lexeme", 23):
        key = r[1], r[14], r[15], r[16]
        if key in wanted and r[17] == "0":
            lexemes.append((int(r[0]), key, r[11]))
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
        for v in verbs:
            detail = evidence.inspect(v)
            report[v.tense]["stress"][detail["status"]] += 1
            report[v.tense]["pronunciation"][detail["pronunciation"]] += 1
            out.write(json.dumps({**vars(v), **detail}, ensure_ascii=False) + "\n")
            pool.append((v, detail["tail"]))
        for name, tense in (("mirror", "imperfect"), ("present_scenario", "present")):
            report[name] = {
                f"{lo}-{hi}": mirror(pool, lo, hi, tense)
                for lo in range(1, 6)
                for hi in range(lo, 6)
            }
        return report


if __name__ == "__main__":
    print(json.dumps(run(Path("build"), audit_pins()), indent=2, sort_keys=True))
