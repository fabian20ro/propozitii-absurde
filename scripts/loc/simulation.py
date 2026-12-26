"""Simulate lexical slots only, with one independent stream per trial."""

from collections import Counter, defaultdict
from heapq import merge
from math import sqrt
from random import Random
from statistics import fmean, stdev

TEMPLATES = {
    "comparison": "NAN",
    "minimalist": "N",
    "definition": "NNAVN",
    "distih": "NAVNA" * 2,
    "haiku": "NAVN",
    "mirror": "NAV" * 4,
    "tautogram": "NAVN",
}
RANGES = ((1, 2), (1, 5), (4, 5))


def templates_for(backend):
    return [k for k in TEMPLATES if k != "minimalist" or backend == "vercel"]


class Exhausted(Exception):
    pass


class Pool:
    def __init__(self, words, lo):
        self.by_pos = defaultdict(list)
        self.lo = lo
        self.prefix = defaultdict(list)
        self.rhymes = defaultdict(list)
        self.haiku = defaultdict(list)
        self.nouns = []
        for w in words:
            if len(w.base) >= 2:
                self.prefix[w.base[:2]].append(w)
                if w.pos == "N":
                    self.nouns.append(w)
            if w.pos == "V":
                self.rhymes[w.rhyme].append(w)
            if (
                (w.pos == "N" and w.count == 5)
                or (w.pos == "V" and w.syllables == 3)
                or (w.pos == "A" and w.syllables == 4)
            ):
                self.haiku[w.pos].append(w)
            if w.pos == "A" and w.count == 4:
                self.haiku["F"].append(w)
            self.by_pos[w.pos].append(w)

        self.groups = sorted(k for k, v in self.rhymes.items() if len(v) >= 2)
        self.valid = sorted(
            k
            for k, rows in self.prefix.items()
            if len({w.pos for w in rows}) == 3
            and len({w.base for w in rows if w.pos == "N"}) >= 2
        )

    def choose_prefix(self, backend, rng):
        if backend == "render":
            choices = self.valid
            if self.lo > 1 or not choices:
                sample = rng.sample(self.nouns, min(5, len(self.nouns)))
                choices = sorted({w.base[:2] for w in sample}.intersection(choices))
            if choices:
                return rng.choice(choices)
        else:
            nouns = self.by_pos["N"]
            offset = rng.randrange(max(1, len(nouns) - 5))
            keys = dict.fromkeys(
                w.base[:2] for w in nouns[offset : offset + 5] if len(w.base) >= 2
            )
            # Vercel stops at the first qualifying 1000-row page in ID order.
            stats = defaultdict(set)
            distinct = defaultdict(set)
            stream = merge(*(self.prefix[k] for k in keys), key=lambda w: w.id)
            for i, w in enumerate(stream, 1):
                k = w.base[:2]
                stats[k].add(w.pos)
                if w.pos == "N":
                    distinct[k].add(w.base)
                if i % 1000 == 0:
                    choices = [
                        k for k in keys if len(stats[k]) == 3 and len(distinct[k]) >= 2
                    ]
                    if choices:
                        return rng.choice(choices)
            choices = [k for k in keys if len(stats[k]) == 3 and len(distinct[k]) >= 2]
            if choices:
                return rng.choice(choices)
        raise Exhausted("prefix")

    def draw(self, kind, backend, rng):
        used = defaultdict(set)
        result = []
        if kind == "mirror":
            if len(self.groups) < 2:
                raise Exhausted("rhymes")
            a, b = rng.sample(self.groups, 2)
            scheme = iter([a, b, b, a])
        if kind == "tautogram":
            prefix = self.choose_prefix(backend, rng)
        for pos in TEMPLATES[kind]:
            candidates = self.by_pos[pos]
            if kind == "tautogram":
                candidates = [w for w in self.prefix[prefix] if w.pos == pos]
            elif kind == "mirror" and pos == "V":
                candidates = self.rhymes[next(scheme)]
            elif kind == "haiku":
                candidates = self.haiku[
                    "F" if pos == "A" and result[0].gender == "F" else pos
                ]
            for _ in range(5):
                if not candidates:
                    raise Exhausted(pos)
                w = rng.choice(candidates)
                if w.base not in used[pos]:
                    break
            else:
                available = [x for x in candidates if x.base not in used[pos]]
                if not available:
                    raise Exhausted(pos)
                w = rng.choice(available)
            used[pos].add(w.base)
            result.append(w)
        if kind == "tautogram" and any(
            not text.startswith(prefix) for text in display(kind, result)
        ):
            raise Exhausted("inflected prefix")
        return result


def display(kind, words):
    for i, w in enumerate(words):
        if w.pos == "N" and not (kind == "definition" and i == 0):
            yield w.form
        elif w.pos == "A" and words[i - 1].gender == "F":
            yield w.form
        else:
            yield w.base


def checks(kind, draws):
    counts = Counter(articulated=0, feminine=0, violations=0, agreements=0)
    for words in draws:
        gender = None
        for i, (w, text) in enumerate(zip(words, display(kind, words))):
            expected = w.base
            if w.pos == "N":
                gender = w.gender
                if i != 0 or kind != "definition":
                    expected = w.form
                    counts["articulated"] += 1
            if w.pos == "A":
                counts["agreements"] += 1
                if gender == "F":
                    expected = w.form
                    counts["feminine"] += 1
            counts["violations"] += int(not text or text != expected)
    return counts


def trials(pool, kind, backend, seeds):
    attempts = 0
    failures = Counter()
    draws = []
    for seed in seeds:
        rng = Random(f"{seed}/{kind}")
        for _ in range(2 if backend == "render" else 1):
            attempts += 1
            try:
                draws.append(pool.draw(kind, backend, rng))
                break
            except Exhausted as e:
                reason = str(e)
        else:
            failures[reason] += 1
            draws.append([])
    return draws, dict(
        **checks(kind, draws),
        attempts=attempts,
        failures=dict(failures),
        success=len(draws) - sum(failures.values()),
    )


def paired(values):
    values = list(values)
    n = len(values)
    delta = fmean(values) if n else None
    ci = None
    if n > 1:
        margin = 1.96 * stdev(values) / sqrt(n)
        ci = [delta - margin, delta + margin]
    return dict(n=n, delta=delta, ci95=ci)


def score(draw, scale):
    return fmean(scale[w.id] for w in draw)


def compare(draws, reference, scale, baseline, kind):
    words = [w for row in draws for w in row]
    levels = Counter(baseline[w.id] for w in words)
    sentences = [tuple(display(kind, row)) for row in draws if row]
    return dict(
        tokens=len(words),
        added_tokens=sum(w.added for w in words),
        unique_ids=len({w.id for w in words}),
        unique_bases=len({w.base for w in words}),
        repeated_sentences=len(sentences) - len(set(sentences)),
        level4=levels[4],
        level5=levels[5],
        mean_baseline=score(words, baseline) if words else None,
        fixed=paired(score(r, scale) - score(r, baseline) for r in reference if r),
        regenerated=paired(
            score(d, baseline) - score(r, baseline)
            for d, r in zip(draws, reference)
            if d and r
        ),
        success_delta=paired(
            int(bool(d)) - int(bool(r)) for d, r in zip(draws, reference)
        ),
    )


def simulate(words, scales, seeds):
    seeds = tuple(seeds)
    cells = {"render": {}, "vercel": {}}
    for lo, hi in RANGES:
        pools = {
            v: Pool([w for w in words if lo <= s[w.id] <= hi], lo)
            for v, s in scales.items()
        }
        for backend, ranges in cells.items():
            group = ranges[f"{lo}-{hi}"] = {}
            for kind in templates_for(backend):
                results = {
                    v: trials(pool, kind, backend, seeds) for v, pool in pools.items()
                }
                group[kind] = {}
                for v, (draws, summary) in results.items():
                    summary.update(
                        compare(
                            draws,
                            results["baseline"][0],
                            scales[v],
                            scales["baseline"],
                            kind,
                        )
                    )
                    group[kind][v] = summary
    return cells
