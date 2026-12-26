"""Count a spelling as covered only if every in-scope entry passes."""

from collections import Counter, defaultdict
import csv


def summarize(rows):
    variants = defaultdict(set)
    for row in rows:
        variants[row[4], row[5]].add(row[6])

    def counts(predicate):
        failed = [r[4] for r in rows if not predicate(r)]
        return len(rows) - len(failed), len({r[4] for r in rows} - set(failed))

    return {
        "total": counts(lambda r: True),
        "singular": counts(lambda r: r[6]),
        "eligible": counts(lambda r: r[6] and len(variants[r[4], r[5]]) == 1),
        "complete": counts(lambda r: set(r[9].split(",")) <= {"ok", "forbidden"}),
    }


if __name__ == "__main__":
    with open("build/loc.tsv", encoding="utf8") as source:
        rows = list(csv.reader(source, delimiter="\t"))
    print("metric entries spellings")
    for label, values in summarize(rows).items():
        print(label, *values)
    with open("build/loc.csv", encoding="utf8") as report:
        statuses, differences = Counter(), Counter()
        changed = set()
        for row in csv.DictReader(report):
            statuses[row["status"]] += 1
            if row["old"] and row["new"] and row["old"] != row["new"]:
                differences[row["code"]] += 1
                changed.add(row["word"])
    print("slots", dict(statuses))
    print("differences", sum(differences.values()), len(changed), dict(differences))
    print("fallbacks", statuses["fallback"])
