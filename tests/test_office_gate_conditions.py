"""Every condition of the merge gate is held by a test that fails without it (issue #283). Synthetic data only; the stand-ins are those of tests/test_office_gate.py."""
import datetime as dt
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_office_gate as G  # noqa: E402  (its classes are not imported by name, so that they do not run twice)

O, T, SHA = G.O, G.T, G.SHA


class Hub(G.Hub):
    """Also says when the commit was pushed, and takes the merge call as GitHub does: one that names a head is refused once another one is there."""
    pushed, push_before_merge, landed = "10:00", None, None

    def call(self, method, path, body):
        if path == "commits/" + SHA:
            return {"commit": {"committer": {"date": "2026-12-20T%s:00Z" % self.pushed}}}
        if method == "PUT" and path == "pulls/7/merge":
            self.pr["head"]["sha"] = self.push_before_merge or self.pr["head"]["sha"]
            if body.get("sha") not in (None, self.pr["head"]["sha"]):
                raise RuntimeError("Head branch was modified (HTTP 409)")
            self.landed = self.pr["head"]["sha"]
        return super().call(method, path, body)


class Held(G.World):
    def setUp(self):
        super().setUp()
        p = mock.patch.object(G, "Hub", Hub)
        p.start()
        self.addCleanup(p.stop)

    def test_a_push_just_before_the_merge_call_is_not_merged(self):
        self.ready()
        self.assertEqual((self.gate()[1], self.hub.landed), (1, SHA))  # without the push it merges
        self.ready()
        self.hub.push_before_merge = "d" * 40
        try:
            self.gate()
        except RuntimeError:  # the refused call stops the run
            pass
        self.assertIsNone(self.hub.landed, "a commit that the gate never checked was merged")
        self.assertEqual(self.states()[-1], "pending")

    def test_a_record_of_a_check_from_before_the_push_does_not_count(self):
        for who, records in [("ECHO", ("qa-engineer", "security-cost-auditor")), ("GHOST", ("security-cost-auditor", "qa-engineer"))]:
            with self.subTest(who):  # the first of the records is at 10:20, the other at 10:22
                self.ready(records=records)
                self.hub.pushed = "10:19"
                self.assertEqual(self.gate()[1], 1)
                self.ready(records=records)
                self.hub.pushed = "10:21"
                self.assertIn("no record that %s checked this commit before the verdict" % who, self.no_merge()["open"])

    def test_a_record_of_work_on_another_task_does_not_count(self):
        for who, agent, other in [("ECHO", "qa-engineer", "security-cost-auditor"), ("GHOST", "security-cost-auditor", "qa-engineer")]:
            for issue, merged in [(9, 1), (10, 0)]:
                with self.subTest(who, issue=issue):
                    self.ready(records=(other,))
                    self.now = dt.datetime(2026, 12, 20, 10, 24, tzinfo=dt.timezone.utc)
                    O.write_lock(O.read_lock()[0], T.lock(state="held", issue=issue, run="r", agent=agent))
                    self.now = dt.datetime(2026, 12, 20, 10, 35, tzinfo=dt.timezone.utc)
                    g, got = self.gate()
                    self.assertEqual(got, merged, g["open"])
                    self.assertEqual("no record that %s checked this commit before the verdict" % who in g["open"], not merged)

    def test_tests_without_a_known_run_with_main_are_not_current(self):
        self.ready()
        self.hub.tests = [{"event": "workflow_dispatch", "display_title": "cw-tests with main: 7"}]
        self.assertEqual(self.gate()[1], 1)
        self.ready()
        self.hub.tests = [{"event": "workflow_dispatch"}]  # green, but not known to have run together with main
        self.assertIn("tests are older than main", self.no_merge()["open"])

    def test_an_office_task_without_the_task_label_is_no_task(self):
        for tier, name in [("A", G.PAGE), ("B", G.MODEL)]:
            with self.subTest(tier):
                self.ready(files=[G.file(name)], comments=(G.ECHO, G.GHOST, G.APPROVE))
                self.assertEqual(self.gate()[0]["tier"], tier)
                self.ready(files=[G.file(name)], comments=(G.ECHO, G.GHOST, G.APPROVE))
                self.hub.issues[9]["labels"] = [{"name": "cw:review"}]
                g, got = self.gate()  # tier C turns green with the founder's approval, and the founder merges
                self.assertEqual((g["tier"], got, g["risk_reasons"]), ("C", 0, ["no office task of the founder belongs to this branch"]))

    def product(self, spoil):
        """A product change that is ready, with its task spoiled. The refusal must say that no task belongs to the branch."""
        T.Commands.checked(self, [T.f("docs/NEW_ACCEPTANCE.md")], [T.QA])
        spoil(self.hub.issues[9])
        g = self.no_merge()
        self.assertEqual((g["risk"], g["risk_reasons"]), ("consequential", ["no task of the founder belongs to this branch"]))

    def test_a_product_task_of_someone_else_than_the_founder_is_no_task(self):
        self.product(lambda task: task.update(user={"login": "stranger"}))

    def test_a_product_task_without_the_task_label_is_no_task(self):
        self.product(lambda task: task.update(labels=[{"name": "cw:review"}]))


if __name__ == "__main__":
    unittest.main()
