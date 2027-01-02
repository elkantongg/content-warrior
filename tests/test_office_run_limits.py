"""Every limit on the office's runs is held (issue #300). Synthetic data only: no network; GitHub is test_office's stand-in, git works in a temporary folder.

Pass criteria: each test below fails when the condition of office/control.py that it names is changed, or holds the last start allowed and the first one not."""
import datetime as dt
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "office"))
import test_office as T  # noqa: E402  (its classes are not imported by name, so that they do not run twice)

O = T.O
USED = O.LIM["attempts"]
GO = [T.issue(2, "cw:go")]
QUEUED = [T.issue(2, "cw:queued")]


def reviews(n):
    return [T.issue(k, "cw:review") for k in range(10, 10 + n)]


class Edges(unittest.TestCase):
    """The last start allowed, the first one not, and the moment at which a place opens again."""

    def allowed(self, state, now=T.NOW, extra=()):
        claim = O.plan_claim(state, GO + list(extra), now)[0] is not None
        start = O.plan_watch(state, QUEUED + list(extra), now)[0] == "start"
        return claim, start

    def test_each_window_of_the_share_alone(self):
        shorter = 0
        for hours, most in O.LIM["runs"]:
            age = shorter * 60 + 30  # older than the shorter windows, so that only this one counts these runs
            with self.subTest(hours=hours):
                self.assertEqual(self.allowed(T.lock(claims=[T.ago(age)] * (most - 1))), (True, True))
                full = T.lock(claims=[T.ago(age)] * most)
                self.assertEqual(self.allowed(full), (False, False))
                opens = T.NOW + dt.timedelta(hours=hours, minutes=-age)
                self.assertEqual(self.allowed(full, opens - dt.timedelta(seconds=1)), (False, False))
                self.assertEqual(self.allowed(full, opens), (True, True))
                self.assertIn("next from %s" % opens.strftime("%d %b %H:%M UTC"), O.spent(full, T.NOW))
            shorter = hours

    def test_open_reviews(self):
        most = O.LIM["open_reviews"]
        self.assertEqual(O.plan_watch(T.lock(), QUEUED + reviews(most - 1), T.NOW)[0], "start")
        self.assertEqual(O.plan_watch(T.lock(), QUEUED + reviews(most), T.NOW)[0], "none")
        self.assertTrue(O.goes_on(T.lock(), QUEUED + reviews(most - 1)))  # the last place: the next check is still called
        self.assertFalse(O.goes_on(T.lock(), QUEUED + reviews(most)))

    def test_attempts(self):
        self.assertIsNotNone(O.plan_claim(T.lock(attempts={"2": USED - 1}), GO, T.NOW)[0])
        self.assertIsNone(O.plan_claim(T.lock(attempts={"2": USED}), GO, T.NOW)[0])

    def test_silent_minutes(self):
        active = [T.issue(1, "cw:active")]
        early = T.held(1, O.LIM["stale_min"] - 1 / 60)
        self.assertEqual(O.plan_watch(early, active, T.NOW)[0], "none")
        self.assertEqual(O.plan_watch(T.held(1, O.LIM["stale_min"]), active, T.NOW)[0], "restart")
        self.assertEqual(O.plan_watch(T.held(1, O.LIM["stale_min"], USED), active, T.NOW)[0], "block")


class WhichTask(unittest.TestCase):
    """The attempts counted and the task acted on are those of the first task in the order of the queue."""

    def test_only_an_issue_labelled_as_a_task_can_start(self):  # tasks(): "cw:task" in names
        for label in ("cw:go", "cw:queued", "cw:active"):
            other = {**T.issue(2), "labels": [{"name": label}]}
            with self.subTest(label):
                self.assertIsNone(O.plan_claim(T.lock(), [other], T.NOW)[0])
                self.assertEqual(O.plan_watch(T.lock(), [other], T.NOW)[0], "none")
                self.assertFalse(O.goes_on(T.lock(), [other]))

    def test_the_claim_counts_and_takes_the_first_marked_task(self):  # plan_claim: ready[0]
        two = [T.issue(5, "cw:go"), T.issue(2, "cw:go")]
        got, why = O.plan_claim(T.lock(attempts={"2": USED}), two, T.NOW)
        self.assertEqual((got, why), (None, "task #2 used its %d attempts" % USED))
        self.assertEqual(O.plan_claim(T.lock(attempts={"5": USED}), two, T.NOW)[0]["number"], 2)

    def test_recovery_of_marked_tasks_reads_the_first(self):  # plan_watch: go[0], and used attempts block
        two = [T.issue(5, "cw:go"), T.issue(2, "cw:go")]
        self.assertEqual(O.plan_watch(T.lock(attempts={"2": USED}), two, T.NOW)[:2], ("block", 2))
        self.assertEqual(O.plan_watch(T.lock(attempts={"5": USED}), two, T.NOW)[:2], ("note", 2))
        full = T.lock(attempts={"2": USED}, claims=[T.ago(1)] * O.LIM["runs"][0][1])
        self.assertEqual(O.plan_watch(full, two, T.NOW)[:2], ("block", 2))  # blocking starts nothing, so a used share does not delay it

    def test_a_task_marked_active_that_no_run_holds(self):  # plan_watch: lost[0], restart or block by its own attempts
        two = [T.issue(5, "cw:active"), T.issue(2, "cw:active")]
        self.assertEqual(O.plan_watch(T.lock(attempts={"2": USED}), two, T.NOW)[:2], ("block", 2))
        self.assertEqual(O.plan_watch(T.lock(attempts={"2": USED - 1, "5": USED}), two, T.NOW)[:2], ("restart", 2))

    def test_a_claim_that_outlived_its_task_is_freed_while_another_task_is_marked_active(self):  # plan_watch: n not in the active ones
        state = T.held(1, O.LIM["stale_min"], USED)
        self.assertEqual(O.plan_watch(state, [T.issue(1, "cw:review"), T.issue(2, "cw:active")], T.NOW)[:2], ("free", 1))

    def test_the_next_check_is_called_for_an_active_task_that_no_run_holds(self):  # goes_on: "cw:active"
        self.assertTrue(O.goes_on(T.lock(), [T.issue(1, "cw:active")] + reviews(O.LIM["open_reviews"])))


class Record(unittest.TestCase):
    """The real commands with a real claim branch, as test_office.Commands runs them."""
    setUp, world, do, later = T.Commands.setUp, T.Commands.world, T.Commands.do, T.Commands.later

    def silent(self):
        self.later(minutes=O.LIM["stale_min"])
        return self.do("watch")[1]["action"]

    def test_a_restart_that_is_refused_keeps_the_count_of_attempts(self):  # recover: the requeued record keeps "attempts"
        self.world(T.issue(1, "cw:go"), T.issue(2, "cw:held"))
        self.assertEqual(self.do("claim")[1]["attempt"], 1)
        self.hub.issues[1]["body"] = T.body(deps="#2")  # now it waits for a task that is not done
        self.assertEqual(self.silent(), "requeue")
        self.assertEqual(O.read_lock()[1]["attempts"], {"1": 1})
        self.hub.issues[1]["body"] = T.body()
        self.assertEqual(self.do("claim")[1]["attempt"], USED)
        self.assertEqual(self.silent(), "block")

    def test_a_blocked_or_freed_task_leaves_no_earlier_call_behind(self):  # recover: "block" and "free" clear the calls
        for end in ("block", "free"):
            with self.subTest(end):
                self.world(T.issue(1, "cw:go"))
                self.do("claim")
                if end == "block":
                    self.assertEqual(self.silent(), "restart")
                    self.do("claim")
                else:
                    self.hub.issues[1]["labels"] = [{"name": "cw:task"}, {"name": "cw:review"}]
                self.assertEqual(self.silent(), end)
                self.assertEqual(O.read_lock()[1]["kicks"], {})
                self.hub.issues[1]["labels"] = [{"name": "cw:task"}, {"name": "cw:go"}]  # marked again: seen for the first time
                self.assertEqual(self.do("watch")[1]["action"], "note")
                O.run("git", "push", "-q", "origin", ":refs/heads/" + O.C["lock_branch"])

    def test_a_first_look_at_a_marked_task_calls_no_run(self):  # recover: "note" moves no label (adding cw:go again wakes a run)
        self.world(T.issue(1, "cw:go"))
        with mock.patch.object(O, "move") as move:
            self.assertEqual(self.do("watch")[1]["action"], "note")
        move.assert_not_called()

    def test_a_claim_refused_while_a_run_holds_the_claim_touches_no_other_task(self):  # cmd_claim: a held claim is not vetted
        self.world(T.issue(1, "cw:go"))
        self.do("claim")
        self.hub.issues[2] = {"state": "open", **T.issue(2, "cw:go", body="no valid task text")}
        code, answer = self.do("claim")
        self.assertEqual((code, answer["why"], self.hub.labels(2)), (3, "task #1 is already running", ["cw:go"]))


if __name__ == "__main__":
    unittest.main()
