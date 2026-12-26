import unittest

from production_gate import GateError, verify

SHA = "a" * 40
NAMES = [
    "build",
    "test",
    "Test Results",
    "Analyze (actions)",
    "Analyze (java-kotlin)",
    "Analyze (javascript-typescript)",
    "Analyze (python)",
]


def check(name, number=100, result="success", app="github-actions"):
    return dict(
        id=number,
        name=name,
        app={"slug": app},
        head_sha=SHA,
        status="completed" if result else "in_progress",
        conclusion=result,
    )


def snapshot(checks=None, statuses=(), runs=()):
    if checks is None:
        checks = [check(name, i) for i, name in enumerate(NAMES)]
    return (
        [{"total_count": len(checks), "check_runs": checks}],
        [list(statuses)],
        [{"total_count": len(runs), "workflow_runs": list(runs)}],
    )


class ProductionGate(unittest.TestCase):
    def test_requires_the_whole_baseline_to_stay_green_for_30_seconds(self):
        missing = snapshot([check("test")])
        with self.assertRaises(GateError):
            verify(
                SHA,
                42,
                [(0, missing), (60, missing), (70, snapshot()), (99, snapshot())],
            )
        verify(SHA, 42, [(0, missing), (5, snapshot()), (35, snapshot())])

    def test_discovers_late_checks_and_restarts_the_window_even_if_already_green(self):
        base = snapshot()[0][0]["check_runs"]
        late = snapshot(base + [check("new CI")])
        with self.assertRaises(GateError):
            verify(SHA, 42, [(0, snapshot()), (30, late), (59, late)])
        pending = snapshot(base + [check("new CI", result=None)])
        with self.assertRaises(GateError):
            verify(SHA, 42, [(0, pending), (50, pending)])
        verify(SHA, 42, [(0, pending), (15, late), (45, late)])

    def test_incomplete_pages_wrong_commit_and_wrong_provider_cannot_satisfy_baseline(
        self,
    ):
        for changed in [
            dict(head_sha="b" * 40),
            dict(app={"slug": "other"}),
            dict(status="queued"),
        ]:
            data = snapshot()
            data[0][0]["check_runs"][0].update(changed)
            with self.assertRaises(GateError):
                verify(SHA, 42, [(0, data), (30, data)])
        data = snapshot()
        data[0][0]["total_count"] += 1
        with self.assertRaises(GateError):
            verify(SHA, 42, [(0, data), (30, data)])

    def test_second_page_failure_is_terminal_and_identifies_the_check(self):
        for result in ["failure", "cancelled", "skipped", "neutral", "timed_out"]:
            pages, statuses, runs = snapshot()
            pages[0]["total_count"] += 1
            pages.append(
                {"total_count": 8, "check_runs": [check("audit", result=result)]}
            )
            with self.assertRaisesRegex(GateError, "audit: " + result):
                verify(SHA, 42, [(0, (pages, statuses, runs))])

    def test_only_own_gate_is_ignored_and_queued_workflows_are_awaited(self):
        own = dict(
            check("production-gate", result=None),
            details_url="https://github.com/acme/demo/actions/runs/42/job/50",
        )
        rows = snapshot()[0][0]["check_runs"] + [own]
        gate = dict(id=42, head_sha=SHA, name="Production", status="in_progress")
        data = snapshot(rows, runs=[gate])
        verify(SHA, 42, [(0, data), (30, data)])
        for blocked in [
            snapshot(rows, runs=[dict(gate, id=43, status="queued")]),
            snapshot(
                rows + [dict(own, id=101, details_url="/actions/runs/123/job/90")]
            ),
        ]:
            with self.assertRaises(GateError):
                verify(SHA, 42, [(0, blocked), (30, blocked)])

    def test_latest_status_per_context_and_only_vercel_bot_can_wait_on_promotion(self):
        def status(i, state, context="audit", login="ci"):
            return dict(id=i, context=context, state=state, creator={"login": login})

        pages, _, runs = snapshot()
        data = (
            pages,
            [
                [status(4, "pending", "Vercel", "vercel[bot]"), status(3, "success")],
                [status(2, "failure")],
            ],
            runs,
        )
        verify(SHA, 42, [(0, data), (30, data)])
        for extra in [
            status(6, "pending"),
            status(7, "error", "Vercel"),
            status(8, "failure"),
        ]:
            blocked = snapshot(statuses=[extra, status(1, "success")])
            with self.assertRaises(GateError):
                verify(SHA, 42, [(0, blocked), (30, blocked)])

    def test_api_adapter_uses_explicit_sha_and_all_pages_on_every_read(self):
        from production_gate import read_github

        pages, statuses, runs = snapshot()
        pages[0]["total_count"] = 8
        pages.append({"total_count": 8, "check_runs": [check("extra")]})
        expected = {
            f"repos/acme/demo/commits/{SHA}/check-runs?filter=latest&per_page=100": pages,
            f"repos/acme/demo/commits/{SHA}/statuses?per_page=100": statuses,
            f"repos/acme/demo/actions/runs?head_sha={SHA}&per_page=100": runs,
        }

        def gh(command):
            import json

            self.assertEqual(command[:-1], ["gh", "api", "--paginate", "--slurp"])
            return json.dumps(expected[command[-1]])

        data = read_github("acme/demo", SHA, gh)
        self.assertEqual(data, (pages, statuses, runs))
        verify(SHA, 42, [(0, data), (30, data)])

    def test_timeout_during_api_read_cannot_release_an_unstable_commit(self):
        with self.assertRaisesRegex(GateError, "Timed out"):
            verify(SHA, 42, [(0, snapshot()), (901, snapshot())])

    def test_partial_or_malformed_pages_interrupt_the_green_window(self):
        duplicate = snapshot()
        duplicate[0][0]["check_runs"].append(check("build", number=0))
        changed_count = snapshot()
        changed_count[0].append({"total_count": 8, "check_runs": []})
        malformed = (snapshot()[0], [{}], snapshot()[2])
        for bad in [([], [], []), malformed, duplicate, changed_count]:
            with self.assertRaises(GateError):
                verify(SHA, 42, [(0, snapshot()), (15, bad), (30, snapshot())])

    def test_pagination_race_can_recover_only_after_another_full_green_window(self):
        partial = snapshot()
        partial[0][0]["total_count"] += 1
        verify(
            SHA,
            42,
            [(0, snapshot()), (10, partial), (20, snapshot()), (50, snapshot())],
        )
