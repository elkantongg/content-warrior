"""A person's tag in the room and their first row in the briefing say the same, and the held task stays listed (issue #271).

The input is ECHO's two live cases of 1 January (https://github.com/elkantongg/content-warrior/issues/199#issuecomment-8274249770),
as stand-in records of GitHub; office/board/model.js runs unchanged, driven as in office/test_office.py.
"""
import json
import os
import shutil
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "office"))
import control as O  # noqa: E402
import test_office as T  # noqa: E402  (its classes are not imported by name, so that they do not run twice)


def work(minutes, state, n=268, agent="developer"):
    return (n, minutes, O.FOUNDER, "OFFICE-WORK " + json.dumps({"agent": agent, "state": state, "note": "n"}))


PULL = [(268, "claude/cw-task-265", {})]


@unittest.skipUnless(shutil.which("node") or os.environ.get("GITHUB_ACTIONS"), "node is not installed")
class SameState(unittest.TestCase):
    ROOT, js, show = T.Dashboard.ROOT, T.Dashboard.js, T.Dashboard.show

    def neo(self, m):
        """NEO's tag, the (state, task) of each of NEO's briefing rows in the order shown, and what stands under "also"."""
        a = next(a for a in m["team"] if a["call"] == "NEO")
        rows = [(x["state"], x["n"]) for x in m["brief"]["people"] + m["brief"]["others"] if x["call"] == "NEO"]
        self.assertEqual(rows[0], (a["state"], a["n"]), m["brief"])
        return (a["state"], a["n"]), rows, [(x["state"], x["n"]) for x in a["also"]]

    def delivered(self, *comments, pulls=PULL):
        """05:25: NEO's hand-over of #267, and an older record of NEO's on the pull request of #265."""
        done = T.lock(at=T.ago(1), note="#267 review", completion={"by": "developer", "task": 267, "link": "https://github.com/p/272"})
        return self.show([done], [T.issue(265, "cw:review"), T.issue(267, "cw:review")], pulls, comments)

    def test_blocked_work_goes_before_a_finished_piece(self):
        tag, rows, _ = self.neo(self.delivered(work(3, "blocked")))
        self.assertEqual((tag, rows), (("blocked", 268), [("blocked", 268)]))

    def test_open_work_on_an_open_item_goes_before_a_finished_piece(self):
        for state in ("working", "testing", "reviewing", "waiting"):
            with self.subTest(state):
                self.assertEqual(self.neo(self.delivered(work(3, state)))[0], (state, 268))

    def test_a_finished_piece_keeps_the_first_row_when_the_other_item_is_not_listed_open(self):
        tag, rows, _ = self.neo(self.delivered(work(3, "testing", n=196), work(2, "working", n=265, agent="qa-engineer"), pulls=[]))
        self.assertEqual((tag, rows), (("completed", 267), [("completed", 267), ("testing", 196)]))

    def test_open_work_stays_before_the_finished_piece_when_its_record_has_aged(self):
        for state in ("blocked", "waiting", "testing"):
            for age in (31, 45, 59):
                with self.subTest(state, age=age):
                    m = self.delivered(work(age, state))
                    self.assertEqual((self.neo(m)[:2], m["office"]["title"]), ((("unverified", 268), [("unverified", 268)]), "Unknown"))

    def test_an_old_record_on_the_held_tasks_pull_request_is_not_listed(self):
        pulls = PULL + [(272, "claude/cw-task-267", {})]
        claim = T.held(267, 1) | {"agent": "developer", "stage": "building", "note": "building"}
        for age in (40, 200):
            with self.subTest(age=age):
                m = self.show([claim], [T.issue(267, "cw:active")], pulls, [work(age, "testing", n=272)])
                self.assertEqual(self.neo(m), (("working", 267), [("working", 267)], []))
                m = self.show([claim], [T.issue(267, "cw:active"), T.issue(265, "cw:review")], pulls, [work(age, "testing", n=272), work(0, "testing")])
                self.assertEqual(self.neo(m)[2], [("working", 267)])

    def test_the_claim_is_listed_beside_newer_work_whatever_else_is_on_record(self):
        claim = T.held(267, 3) | {"agent": "developer", "stage": "building", "note": "building"}
        m = self.show([claim], [T.issue(267, "cw:active"), T.issue(265, "cw:review")], PULL, [work(2, "testing"), work(1, "done", n=267)])
        self.assertEqual(self.neo(m)[2], [("working", 267)])

    def test_a_record_on_a_task_delivered_later_has_ended(self):
        for other, want in ((None, ("unverified", 268)), (265, ("testing", 268))):
            with self.subTest(other=other):
                said = [work(40, "blocked"), work(3, "testing", n=267 if other is None else 268)]
                self.assertEqual(self.neo(self.delivered(*said))[0], want)

    def test_an_open_labelled_task_changes_neither(self):
        for said, want in (([work(40, "blocked"), work(3, "testing", n=267)], ("unverified", 268)), ([work(40, "blocked"), work(3, "testing")], ("testing", 268))):
            with self.subTest(want):
                m = self.show([T.lock(at=T.ago(1), note="#267 review", completion={"by": "developer", "task": 267, "link": "https://github.com/p/272"})],
                              [T.issue(265, "cw:review"), T.issue(267, "cw:review"), T.issue(269, "cw:blocked")], PULL, said)
                self.assertEqual(self.neo(m)[0], want)

    def test_the_bounds_of_30_and_60_minutes(self):
        for age, want in ((29, ("testing", 268)), (30, ("unverified", 268)), (60, ("unverified", 268)), (61, ("completed", 267))):
            with self.subTest(age=age):
                self.assertEqual(self.neo(self.delivered(work(age, "testing")))[0], want)

    def holder(self, beat, said=2, pulls=PULL):
        """05:17: the claim holds NEO on #267, and NEO's newer work record is on the pull request of #265."""
        claim = T.held(267, beat) | {"agent": "developer", "stage": "building", "note": "building"}
        return self.show([claim], [T.issue(267, "cw:active"), T.issue(265, "cw:review")], pulls, [work(said, "testing")])

    def test_the_held_task_stays_listed_beside_a_newer_record(self):
        tag, rows, also = self.neo(self.holder(3))
        self.assertEqual((tag, rows, also), (("testing", 268), [("testing", 268), ("working", 267)], [("working", 267)]))

    def test_a_held_task_without_recent_news_stays_listed_and_is_not_called_working(self):
        for beat, state in ((40, "unverified"), (O.LIM["stale_min"] + 5, "stalled")):
            with self.subTest(state):
                self.assertEqual(self.neo(self.holder(beat))[2], [(state, 267)])

    def test_the_held_task_is_not_listed_twice(self):
        tag, rows, also = self.neo(self.holder(1))
        self.assertEqual((tag, also), (("working", 267), [("testing", 268)]))
        self.assertEqual(rows, [("working", 267), ("testing", 268)])

    def held_record(self, beat, *said):
        """NEO records on the held task #267 itself, and then on the pull request of #265."""
        claim = T.held(267, beat) | {"agent": "developer", "stage": "building", "note": "building"}
        return self.show([claim], [T.issue(267, "cw:active"), T.issue(265, "cw:review")], PULL, [*said, work(1, "testing")])

    def test_the_held_tasks_row_shows_the_holders_newest_record_on_it(self):
        for beat, state in ((10, "blocked"), (10, "waiting"), (40, "testing")):
            with self.subTest(state, beat=beat):
                tag, rows, also = self.neo(self.held_record(beat, work(5, state, n=267)))
                self.assertEqual((tag, rows, also), (("testing", 268), [("testing", 268), (state, 267)], [(state, 267)]))

    def test_a_record_the_holder_has_finished_does_not_come_back_on_the_held_tasks_row(self):
        m = self.held_record(10, work(5, "blocked", n=267), work(3, "done", n=267))
        self.assertEqual(self.neo(m)[2], [("working", 267)])

    def test_a_3_minute_record_on_another_open_item_is_the_one_named(self):
        pulls = PULL + [(270, "office/x", {})]
        for other, want in ((270, ("testing", 270)), (196, ("unverified", 268))):  # #196 is not listed open
            with self.subTest(other=other):
                self.assertEqual(self.neo(self.delivered(work(40, "blocked"), work(3, "testing", n=other), pulls=pulls))[0], want)

    def test_the_holder_is_as_on_main_and_goes_before_open_work(self):
        claim = T.held(267, 3) | {"agent": "developer", "stage": "building", "note": "building"}
        for said, want in ((work(40, "blocked"), ("working", 267)), (work(2, "testing"), ("testing", 268))):
            with self.subTest(want):
                m = self.show([claim], [T.issue(267, "cw:active"), T.issue(265, "cw:review")], PULL, [said])
                self.assertEqual((self.neo(m)[0], [x for x in self.neo(m)[2] if x[1] == 267]), (want, [] if want[1] == 267 else [("working", 267)]))

    def test_a_done_record_of_the_same_task_ends_the_work(self):
        for said, want in (([work(40, "blocked")], ("unverified", 268)), ([work(40, "blocked"), work(20, "done")], ("completed", 267)),
                           ([work(40, "blocked"), work(20, "done", n=196)], ("unverified", 268))):  # another task's `done` ends nothing here
            with self.subTest(said=len(said), want=want):
                self.assertEqual(self.neo(self.delivered(*said))[0], want)

    def test_a_checker_who_began_afterwards_makes_it_waiting(self):
        checker = lambda minutes: work(minutes, "reviewing", agent="qa-engineer")
        for said, want in (([work(10, "testing"), checker(5)], ("waiting", 268)), ([checker(15), work(10, "testing")], ("testing", 268)),
                           ([work(40, "testing"), checker(5)], ("unverified", 268))):  # from 30 minutes on `unverified`, as on main
            with self.subTest(want):
                self.assertEqual(self.neo(self.delivered(*said))[0], want)

    def test_the_order_of_open_work_delivery_and_the_rest(self):
        for delivered, said, want in ((1, 45, ("unverified", 268)), (1, 61, ("completed", 267)), (61, 45, ("unverified", 268))):
            with self.subTest(delivered=delivered, said=said):
                done = T.lock(at=T.ago(delivered), note="#267 review", completion={"by": "developer", "task": 267, "link": "https://github.com/p/272"})
                m = self.show([done], [T.issue(265, "cw:review"), T.issue(267, "cw:review"), T.issue(269, "cw:blocked")], PULL, [work(said, "testing")])
                self.assertEqual(self.neo(m)[0], want)
        done = T.lock(at=T.ago(61), note="#267 review", completion={"by": "developer", "task": 267, "link": "https://github.com/p/272"})
        m = self.show([done], [T.issue(267, "cw:review"), T.issue(269, "cw:blocked")], PULL, [work(45, "done")])  # nothing open, no fresh delivery
        self.assertEqual(self.neo(m)[0], ("blocked", 269))

    def test_aces_open_work_goes_before_waiting_for_the_holder(self):
        """Step b holds for ACE too: a record from before the holder's last beat is still ACE's newest open work."""
        claim = T.held(267, 3) | {"agent": "developer", "stage": "building", "note": "building"}
        for age, want in ((1, ("testing", 268)), (10, ("testing", 268)), (45, ("unverified", 268)), (61, ("unverified", 268))):  # at 61 it has lapsed, as on main
            with self.subTest(age=age):
                m = self.show([claim], [T.issue(267, "cw:active"), T.issue(265, "cw:review")], PULL, [work(age, "testing", agent="project-lead")])
                a = next(a for a in m["team"] if a["call"] == "ACE")
                self.assertEqual((a["state"], a["n"]), want)
                self.assertEqual([(x["state"], x["n"]) for x in m["brief"]["people"] + m["brief"]["others"] if x["call"] == "ACE"][0], want)


if __name__ == "__main__":
    unittest.main()
