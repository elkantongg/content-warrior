"""Issue #289: the office page counts ACE's hand-over as a delivery. office/board/model.js runs unchanged, driven as in office/test_office.py.

Criteria, fixed in the issue before the code:
1. A release record with a valid completion is a delivery of the Project Lead for that task too, at the record's time, with its link. ACE then reads
   as delivered at that time, and later as available without "ended without proof".
2. A claim that ended without such a record, a record for another task, and one with a damaged completion still read "ended without proof".
   Nobody else's state changes.

The claim records are a synthetic copy of those of #285 and #287 on 1 and 2 January 2027: times, agents, tasks, runs of records and completions are
as on claude/cw-lock, shortened to the ones that decide; notes are stand-ins.
"""
import os
import shutil
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "office"))
import control as O  # noqa: E402
import test_office as T  # noqa: E402  (its classes are not imported by name, so that they do not run twice)

PULL = "https://github.com/elkantongg/content-warrior/pull/%d"
DAY1, DAY2 = "2027-01-01T%s+00:00", "2027-01-02T%s+00:00"


def done(task, pull):
    return {"by": "developer", "link": PULL % pull, "recorded_by": "project-lead", "result": "review", "task": task}


def held(n, at, agent="project-lead", note="claimed"):
    return T.lock(state="held", issue=n, run="r%d" % n, agent=agent, note=note, at=at)


def free(n, at, completion):
    return T.lock(at=at, note="#%d review" % n, **({"completion": completion} if completion is not None else {}))


def claim(completion=done(287, 288)):
    """The records of #287 and #285, newest first. `completion`: that of the release of #287."""
    return [free(287, DAY2 % "03:32:40", completion),
            held(287, DAY2 % "03:32:22", "qa-engineer", "verdict"), held(287, DAY2 % "03:12:12", "developer", "building"), held(287, DAY2 % "03:11:42"),
            free(285, DAY1 % "23:58:06", done(285, 286)),
            held(285, DAY1 % "23:56:39", "qa-engineer", "verdict"), held(285, DAY1 % "23:45:46", "developer", "building"), held(285, DAY1 % "23:45:16")]


@unittest.skipUnless(shutil.which("node") or os.environ.get("GITHUB_ACTIONS"), "node is not installed")
class HandOver(unittest.TestCase):
    ROOT, js, show, states = T.Dashboard.ROOT, T.Dashboard.js, T.Dashboard.show, T.Dashboard.states

    def read(self, lock, now):
        m = self.show(lock, now=now)
        return {a["call"]: a for a in m["team"]}

    def test_the_hand_over_is_the_leads_delivery(self):
        for name, lock, now, at, pull in [("#285", claim()[4:], DAY2 % "00:05:00", DAY1 % "23:58:06", 286),
                                          ("#287", claim(), DAY2 % "03:33:20", DAY2 % "03:32:40", 288)]:
            with self.subTest(name):
                ace = self.read(lock, now)["ACE"]
                self.assertEqual((ace["state"], ace["why"], ace["at"], ace["url"]), ("completed", "delivered", at, PULL % pull))
                self.assertEqual((ace["last"]["at"], ace["last"]["url"]), (at, PULL % pull))

    def test_later_the_lead_is_available_and_nothing_ended_without_proof(self):
        for name, lock, now in [("before the claim of #287", claim()[4:], DAY2 % "03:11:00"), ("after #287", claim(), DAY2 % "04:40:00")]:
            with self.subTest(name):
                ace = self.read(lock, now)["ACE"]
                self.assertEqual((ace["state"], ace["why"]), ("available", "no assignment recorded"))

    def test_without_a_whole_record_of_this_task_it_still_ended_without_proof(self):
        good = done(287, 288)
        cases = {"no completion": None, "another task": done(285, 286), "not a record": "broken", "no task": {**good, "task": None},
                 "task as text": {**good, "task": "287"}, "no maker": {**good, "by": None}, "unknown maker": {**good, "by": "x"},
                 "unknown recorder": {**good, "recorded_by": "x"},
                 "no link": {**good, "link": None}, "link elsewhere": {**good, "link": "javascript:0"}, "no result": {**good, "result": "x"}}
        for name, completion in cases.items():
            with self.subTest(name):
                ace = self.read(claim(completion), DAY2 % "04:40:00")["ACE"]
                self.assertEqual((ace["state"], ace["why"], ace["n"]), ("available", "no assignment recorded; ended without proof", 287))

    def test_a_delivery_older_than_a_newer_claim_record_still_counts(self):
        ace = self.read([held(287, DAY2 % "00:01:00", "developer", "building"), *claim()[4:]], DAY2 % "00:05:00")["ACE"]
        self.assertEqual((ace["last"]["at"], ace["last"]["url"]), (DAY1 % "23:58:06", PULL % 286))

    def test_a_task_that_is_no_whole_number_is_no_delivery(self):
        for task in ("287", 287.5, None):
            with self.subTest(task=task):
                ace = self.read(claim({**done(287, 288), "task": task}), DAY2 % "03:33:20")["ACE"]
                self.assertEqual((ace["state"], ace["why"]), ("available", "no assignment recorded; ended without proof"))

    def test_nobody_else_changes(self):
        # the same records with and without what makes the completion of #287 the Lead's delivery
        for now in (DAY2 % "03:33:20", DAY2 % "04:40:00"):
            with self.subTest(now):
                a, b = (self.read(claim(c), now) for c in (done(287, 288), {**done(287, 288), "result": "x"}))
                self.assertEqual({k: v for k, v in a.items() if k != "ACE"}, {k: v for k, v in b.items() if k != "ACE"})
                self.assertEqual(a["NEO"]["state"], "completed" if now < DAY2 % "04:00:00" else "available")


if __name__ == "__main__":
    unittest.main()
