"""Issue #287: no decision is asked for work that merges by itself. office/board/model.js runs unchanged, driven as in office/test_office.py.

Criteria, fixed in the issue before the code:
1. A finished task whose open pull request has, for its present commit, an unedited CW-PLACE comment of GitHub's own account is no decision of the
   founder until 60 minutes after the time named there.
2. Where it is named, or another task waits for it, the page says that it merges by itself and from what time, in the founder's local time.
3. Everything else is as before.

The records are a synthetic copy of what #279, #280, #283 and pull requests #282 and #284 showed at 02:00 UTC on 2 January 2027: numbers, commits,
labels, dependencies, comment times and first words. Titles, texts and addresses are stand-ins.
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

BOT = "github-actions[bot]"
PLACE = "2027-01-02T05:10:56+00:00"
WHEN = "merges by itself from 2 Jan 2027, 13:10 Singapore time"
NOW = "2027-01-02T02:00:00+00:00"
CLAIM = "2027-01-01T16:10:00+00:00"
# task: pull request, present commit, and the times of the result, ECHO's pass and the place
TASKS = {279: (282, "21db55d82e0df29a66f3ebb392180baafcaa54a2", "15:42:29", "15:42:13", "15:42:58"),
         280: (284, "a0e9d26d2214f27d403a7f725a1ce562feac4fdf", "16:01:56", "16:01:08", "16:02:39")}
HEAD = TASKS[280][1]


def said(n, at, body, who=O.FOUNDER, edited=None):
    t = "2027-01-01T%sZ" % at
    return (n, 0, who, body, {"created_at": t, "updated_at": edited or t})


def place(task=280, sha=None, until=PLACE, who=BOT, edited=None):
    pr, head, _, _, at = TASKS[task]
    return said(pr, at, "CW-PLACE %s %s" % (sha or head, until), who, edited)


def task(n, *labels, **k):
    return T.issue(n, *labels, title="Task %d" % n, body=T.body(**k), updated_at="2027-01-01T16:10:00Z")


def pr(n, **k):
    number, head = TASKS[n][:2]
    return (number, "claude/cw-task-%d" % n, {"head": {"ref": "claude/cw-task-%d" % n, "sha": head}, **k})


@unittest.skipUnless(shutil.which("node") or os.environ.get("GITHUB_ACTIONS"), "node is not installed")
class Placed(unittest.TestCase):
    ROOT, js, show = T.Dashboard.ROOT, T.Dashboard.js, T.Dashboard.show

    def page(self, places=None, labels=("cw:review",), extra=(), pull=None, now=NOW):
        """#279 and #280 in review and #283 queued behind #280. `places`: the CW-PLACE comments, by default both real ones."""
        issues = [task(279, *labels, files="a.py"), task(280, *labels, files="b.py"), task(283, "cw:queued", deps="#280", files="c.py")]
        comments = [said(283, "15:37:54", "CW-REFUSED dep:280", BOT), *extra, *([place(279), place(280)] if places is None else places)]
        comments.append(said(282, "15:35:02", "CW-QA FAIL 02b0b74ff7b6fb1aabb7024a15ca7bf8a014cd44"))  # an older commit of #282: it stops nothing
        for n, (number, head, result, passed, _) in TASKS.items():
            comments += [said(n, result, "CW-RESULT review"), said(number, passed, "CW-QA PASS %s" % head)]
        return self.show([T.lock(at=CLAIM)], issues, [pr(n, **(pull or {})) for n in TASKS], comments, now=now)

    def decisions(self, m):
        return sorted(int(a["url"].rsplit("/", 1)[1]) for a in m["attention"] if a["key"].startswith("review:"))

    def test_a_placed_change_asks_nothing(self):
        m = self.page()
        self.assertEqual((m["attention"], m["office"]["title"]), ([], "Queued task waits"))
        words = json.dumps([m["office"], m["brief"], m["team"]])
        for gone in ("waits for you", "your decision", "Waiting for you"):
            self.assertNotIn(gone, words)
        # point 2: the task that waits for it says when
        want = "No queued task can start. Task #283, the first, waits for #280, which %s." % WHEN
        self.assertEqual((m["office"]["text"], m["brief"]["why"]), (want, want))

    def test_the_count_and_the_list_of_decisions(self):
        three = [task(279, "cw:review"), task(280, "cw:review"), task(281, "cw:review")]
        for queued, title in [([], "Waiting for you"), ([task(5, "cw:queued")], "Waiting for you")]:
            with self.subTest(len(queued)):
                m = self.show([T.lock(at=CLAIM)], three + queued, [pr(280)], [place(280)], now=NOW)
                self.assertEqual((len(self.decisions(m)), m["office"]["title"]), (2, title))
                self.assertNotIn("#280", m["office"]["text"])
                self.assertIn("2 tasks wait" if queued else "task #279 and task #281.", m["office"]["text"])
        m = self.show([T.lock(at=CLAIM)], [task(279, "cw:review"), task(280, "cw:review")], [pr(279), pr(280)], [place(279), place(280)], now=NOW)
        self.assertEqual((m["office"]["title"], m["office"]["text"]), ("Idle", "Nothing is queued. No task is on hold. No decision waits for you. 2 finished task(s) are with the merge gate."))

    def test_the_lead_waits_for_the_merge_not_for_the_founder(self):
        neo = next(a for a in self.page()["team"] if a["call"] == "NEO")
        self.assertEqual((neo["state"], neo["why"]), ("waiting", "Merges by itself from 2 Jan 2027, 13:10 Singapore time"))

    def test_until_sixty_minutes_after_the_place(self):
        self.assertEqual(self.decisions(self.page(now="2027-01-02T06:10:00+00:00")), [])
        for now in ("2027-01-02T06:10:56+00:00", "2027-01-02T06:12:00+00:00"):
            with self.subTest(now):
                self.assertEqual(len(self.decisions(self.page(now=now))), 2)

    def test_everything_else_is_still_the_founders(self):
        gate = lambda tier: said(284, "16:02:39", "CW-GATE %s\n\nneeds the founder (tier %s: x)" % (HEAD, tier), BOT)
        one = lambda *more: dict(places=[place(280)], extra=list(more))
        cases = {
            "no place": dict(places=[]),
            "tier B": dict(places=[gate("B")]),
            "tier C": dict(places=[gate("C")]),
            "an older commit": dict(places=[place(sha="b" * 40)]),
            "by the founder": dict(places=[place(who=O.FOUNDER)]),
            "by a stranger": dict(places=[place(who="stranger")]),
            "edited": dict(places=[place(edited="2027-01-01T17:00:00Z")]),
            "unreadable time": dict(places=[place(until="soon")]),
            "failed check": one(said(284, "17:00:00", "CW-QA FAIL %s" % HEAD)),
            "failed check, plain form of GHOST": one(said(284, "17:00:00", "GHOST FAIL %s" % HEAD)),
            "failed check on the task": one(said(280, "17:00:00", "CW-QA FAIL %s" % HEAD)),
            "on the task, not the pull request": dict(places=[said(280, "16:02:39", "CW-PLACE %s %s" % (HEAD, PLACE), BOT)]),
            "on another pull request": dict(places=[said(282, "16:02:39", "CW-PLACE %s %s" % (HEAD, PLACE), BOT)]),
            "newest place long past": dict(places=[place(), said(284, "17:00:00", "CW-PLACE %s 2027-01-01T18:00:00+00:00" % HEAD, BOT)]),
            "not against main": dict(places=[place(280)], pull={"base": {"ref": "office/setup"}}),
            "failed check of GHOST": one(said(284, "17:00:00", "GHOST verdict: fail\ncommit: %s" % HEAD)),
            "told afterwards": one(said(280, "17:00:00", "CW-NOTICE @x this task waits", BOT)),
            "task text changed": one(said(284, "17:00:00", "CW-CHANGED %s" % HEAD, BOT)),
            "draft": dict(places=[place(280)], pull={"draft": True}),
            "closed unmerged": dict(places=[place(280)], pull={"state": "closed"}),
        }
        for name, k in cases.items():
            with self.subTest(name):
                m = self.page(**k)
                self.assertEqual(len(self.decisions(m)), 2)
                self.assertIn("waits for #280, which waits for you (the founder).", m["office"]["text"])
                self.assertNotIn("by itself from", json.dumps(m["office"]))

    def test_what_does_not_stop_the_merge(self):
        older = said(284, "15:00:00", "CW-PLACE %s 2027-01-01T18:00:00+00:00" % HEAD, BOT)
        for name, k in {"newest of two places": dict(places=[older, place(279), place(280)]),
                        "a notice before the place": dict(extra=[said(280, "16:02:00", "CW-NOTICE @x this task waits", BOT)])}.items():
            with self.subTest(name):
                self.assertEqual(self.decisions(self.page(**k)), [])

    def test_a_checker_of_a_placed_change_does_not_merge_it(self):
        named = task(280, "cw:review", more="ECHO and GHOST pass the exact commit.\n")
        m = self.show([T.lock(at=CLAIM)], [named], [pr(280)], [place(280), said(280, "16:01:56", "CW-RESULT review")], now=NOW)
        ghost = next(a for a in m["team"] if a["call"] == "GHOST")
        self.assertEqual((ghost["why"], ghost["next"]), ("Waiting for NEO", "check the pull request"))

    def test_blocked_and_held_tasks(self):
        m = self.page(labels=("cw:blocked",))
        self.assertEqual([a["key"].split(":")[0] for a in m["attention"]], ["blocked", "blocked"])
        self.assertIn("waits for #280, which is blocked.", m["office"]["text"])
        m = self.page(labels=("cw:review", "cw:blocked"))
        self.assertIn("waits for #280, which is blocked.", m["office"]["text"])
        self.assertEqual(len(self.decisions(m)), 2)
        m = self.page(labels=("cw:review", "cw:held"))
        self.assertIn("waits for #280, which waits for you (the founder).", m["office"]["text"])


if __name__ == "__main__":
    unittest.main()
