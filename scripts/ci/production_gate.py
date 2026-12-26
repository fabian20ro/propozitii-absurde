"""Read-only production gate for one immutable GitHub commit."""

import json
import os
import subprocess
import time

TIMEOUT = 15 * 60
STABLE_SECONDS = 30
REQUIRED = {
    "build",
    "test",
    "Test Results",
    "Analyze (actions)",
    "Analyze (java-kotlin)",
    "Analyze (javascript-typescript)",
    "Analyze (python)",
}


class GateError(Exception):
    pass


class IncompleteSnapshot(GateError):
    pass


def collect(pages, key, sha):
    rows = [row for page in pages for row in page[key]]
    if (
        not pages
        or len({r["id"] for r in rows}) != len(rows)
        or any(p["total_count"] != len(rows) for p in pages)
    ):
        raise IncompleteSnapshot(f"Incomplete GitHub response for {key}")
    if any(row["head_sha"] != sha for row in rows):
        raise GateError("GitHub returned a different commit")
    return rows


def successful(row, name, pending):
    if row["status"] != "completed":
        pending.add(name)
        return False
    if row["conclusion"] != "success":
        raise GateError(f"{name}: {row['conclusion']}")
    return True


def evaluate(sha, run_id, pages, statuses, runs):
    seen, passed, pending = set(), set(), set()
    for c in collect(pages, "check_runs", sha):
        if (
            c["name"] == "production-gate"
            and c["app"]["slug"] == "github-actions"
            and f"/actions/runs/{run_id}/job/" in c["details_url"]
        ):
            continue
        seen.add(("check", c["id"]))
        if successful(c, c["name"], pending) and c["app"]["slug"] == "github-actions":
            passed.add(c["name"])
    for run in collect(runs, "workflow_runs", sha):
        if run["id"] != run_id:
            seen.add(("workflow", run["id"], run.get("run_attempt")))
            successful(run, run["name"], pending)
    # GitHub returns commit statuses newest first. Vercel posts a pending
    # status while it waits for this very job to allow production promotion.
    if not statuses or any(not isinstance(page, list) for page in statuses):
        raise GateError("Invalid status pages")
    contexts = set()
    for page in statuses:
        for row in page:
            context = row["context"]
            if context in contexts:
                continue
            contexts.add(context)
            if (
                context == "Vercel"
                and (row.get("creator") or {}).get("login") == "vercel[bot]"
            ):
                continue
            seen.add(("status", row["id"]))
            if row["state"] == "pending":
                pending.add(context)
            elif row["state"] != "success":
                raise GateError(f"{context}: {row['state']}")
    return seen, pending | (REQUIRED - passed)


def verify(sha, run_id, samples):
    previous, since, pending = None, None, set()
    for now, snapshot in samples:
        if now >= TIMEOUT:
            break
        try:
            seen, pending = evaluate(sha, run_id, *snapshot)
        except IncompleteSnapshot as error:
            print(f"Retrying: {error}", flush=True)
            since = None
            continue
        if pending:
            since = None
        elif since is None or seen != previous:
            since = now
        elif now - since >= STABLE_SECONDS:
            return
        previous = seen
        if __name__ == "__main__":
            print(
                f"{now:.0f}s: {len(seen)} results, pending or missing: {sorted(pending)!r}",
                flush=True,
            )
    raise GateError(f"Timed out. Pending or missing: {sorted(pending)}")


def read_github(repo, sha, execute=None):
    def pages(path):
        cmd = ["gh", "api", "--paginate", "--slurp", f"repos/{repo}/{path}"]
        result = json.loads(
            execute(cmd) if execute else subprocess.check_output(cmd, timeout=30)
        )
        if not isinstance(result, list) or not result:
            raise GateError(f"Missing pages from {path}")
        return result

    return (
        pages(f"commits/{sha}/check-runs?filter=latest&per_page=100"),
        pages(f"commits/{sha}/statuses?per_page=100"),
        pages(f"actions/runs?head_sha={sha}&per_page=100"),
    )


def samples(repo, sha):
    start = time.monotonic()
    while time.monotonic() - start < TIMEOUT:
        data = read_github(repo, sha)
        yield time.monotonic() - start, data
        time.sleep(10)


if __name__ == "__main__":
    commit = os.environ["GITHUB_SHA"]
    print(f"Waiting for CI on {commit}", flush=True)
    verify(
        commit,
        int(os.environ["GITHUB_RUN_ID"]),
        samples(os.environ["GITHUB_REPOSITORY"], commit),
    )
    print(f"All required and discovered checks passed on {commit}")
