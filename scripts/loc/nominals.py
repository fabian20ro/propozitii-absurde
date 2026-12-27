"""Offline singular noun and adjective evidence for LOC 6.0."""

import json
from collections import Counter, defaultdict
from pathlib import Path

from audit import active_rows, audit_pins, forbidden, inspect_ids, run_report
from loc import CANONICAL


def family(key):
    marked, code, model, _ = key
    return marked, CANONICAL.get(code, code), model


def restriction(slot, flags):
    if set(flags).difference("AENPSVvWw"):
        return "unknown_flags"
    if forbidden(slot, flags):
        return "restricted"


class NominalEvidence:
    def __init__(self, evidence):
        self.evidence = evidence

        self.groups = defaultdict(list)
        for key in sorted(evidence.keys):
            self.groups[family(key)].append(key)

    def inspect(self, key, slot, value):
        if reason := restriction(slot, key[3]):
            return dict(status=reason, sources=[])
        sources = []
        group = self.groups.get(family(key), ())
        blocked = {w: reason for w in group if (reason := restriction(slot, w[3]))}
        for witness in group:
            if witness in blocked:
                continue
            _, options = self.evidence.check(witness, slot, value)
            forms = {
                word: self.evidence.witnesses(witness, slot, word) for word in options
            }
            if forms:
                sources.append(dict(key=witness, forms=forms))
        candidates = {word for s in sources for word in s["forms"]}
        if not group:
            status = "no_family"
        elif len(blocked) == len(group):
            status = "blocked_witness"
        elif not candidates:
            status = "no_slot"
        elif len(candidates) > 1:
            status = "ambiguous"
        elif value is None:
            status = "unfilled"
        elif value not in candidates:
            status = "mismatch"
        elif any(s["key"] == key for s in sources):
            status = "exact"
        else:
            _, code, _, flags = key
            witnesses = [source["key"] for source in sources]
            status = "related"
            if any(other_code != code for _, other_code, _, _ in witnesses):
                status += "_class"
            if any(other_flags != flags for _, _, _, other_flags in witnesses):
                status += "_flags"
        return dict(
            status=status,
            sources=sources,
            blocked=[dict(key=k, reason=v) for k, v in blocked.items()],
        )


ROLES = {"N": ("head", "definite"), "A": ("masculine_neuter", "feminine")}


def exclusion(row, forms):
    reason = row["exclusion"]
    if reason in ("conflict", "missing_form"):
        values = {forms[tuple(p["key"])][0] for p in row["paradigms"]}
        if None in values:
            return "missing_form"
        if reason == "missing_form":
            return "missing_count"
        return "form_conflict" if len(values) > 1 else "count_conflict"
    return reason


def role_status(checks):
    statuses = {c["status"] for c in checks}
    values = {c["value"] for c in checks if c["value"] is not None}
    if len(values) > 1:
        return "conflict"
    return "+".join(sorted(statuses - {"exact"})) or "exact"


def report(rows, entries, forms, evidence, details):
    rows = active_rows(rows, entries)
    index = NominalEvidence(evidence)
    counts = {
        "eligible": defaultdict(Counter),
        "excluded": defaultdict(Counter),
        "exclusions": Counter(),
        "eligible_pairs": Counter(),
    }
    for row in inspect_ids(rows, entries, forms, evidence):
        if row["pos"] == "V":
            continue
        reason = exclusion(row, forms)
        scope = "excluded" if reason else "eligible"
        if reason:
            counts["exclusions"][reason] += 1
        roles = {}
        for i, name in enumerate(ROLES[row["pos"]]):
            checks = []
            for p in row["paradigms"]:
                key = tuple(p["key"])
                slot = p["slots"][i]
                check = index.inspect(key, slot["slot"], slot["value"])
                checks.append(
                    dict(
                        key=key,
                        slot=slot["slot"],
                        value=slot["value"],
                        count=forms[key][3] if i else None,
                        **check,
                    )
                )
            status = role_status(checks)
            counts[scope][name][status] += 1
            roles[name] = dict(status=status, checks=checks)
        if not reason:
            pair = "/".join(role["status"] for role in roles.values())
            counts["eligible_pairs"][pair] += 1
        details.write(
            json.dumps(
                dict(
                    id=row["id"],
                    word=row["word"],
                    pos=row["pos"],
                    gender=row["gender"],
                    exclusion=reason,
                    roles=roles,
                ),
                ensure_ascii=False,
            )
            + "\n"
        )
    return counts


def run(root, pins):
    return run_report(root, pins, report, "nominal-ids.jsonl")


if __name__ == "__main__":
    print(json.dumps(run(Path("build"), audit_pins()), indent=2, sort_keys=True))
