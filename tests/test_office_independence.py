"""One approval is enough: finished office changes reach main by themselves (issue #260). Synthetic data only; GitHub is the stand-in of
office/test_office.py with the additions of tests/test_office_gate.py, git is a local remote, and time is a made-up clock."""
import argparse
import datetime as dt
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "office"))
sys.path.insert(0, str(HERE))
import control as O  # noqa: E402
import test_office as T  # noqa: E402
import test_office_gate as G  # noqa: E402  (classes of both are not imported by name, so that they do not run twice)

SHA, BOT = T.SHA, "github-actions[bot]"
ASK = "CW-APPROVE"
MOVED = "2026-12-20T10:36:00Z"  # main moved after the tests of 10:05 and the present time of 10:35
RUNS = "actions/workflows/cw-tests.yml/runs?head_sha=%s&per_page=20" % SHA


def made(at, line="CW-POLICY office-1 tier A"):
    return {"commit": {"message": "t (#1)\n\n" + line, "committer": {"date": at}}}


def merged_line(tier, count=1):
    return "CW-POLICY office-1 tier %s commit %s ECHO pass 501 GHOST pass 502 merges used %d of 4" % (tier, SHA, count)


class Hub(G.Hub):
    """Also: open pull requests can be changed, several can exist, and test runs of cw-tests are listed as they are."""

    def call(self, method, path, body):
        if path == "actions/workflows/cw-tests.yml/runs?event=workflow_dispatch&per_page=20":
            return {"workflow_runs": [r for r in self.tests if r.get("event") == "workflow_dispatch"]}
        if method == "PATCH" and path.startswith("pulls/"):
            return next(p for p in self.pulls if p["number"] == int(path[6:])).update(body)
        return super().call(method, path, body)


class World(G.World):
    def hub_(self, *found, entry=G.policy()):
        self.hub = Hub(*found, entry=entry)
        p = mock.patch.object(O, "run", self.hub.run)
        p.start()
        self.addCleanup(p.stop)


class Waiting(World):
    """Point 1: tests that the gate started itself end without an event."""

    def clock(self, on_sleep=lambda seconds: None):
        self.slept, self.ticks = [], 0.0

        def sleep(s):
            self.slept.append(s)
            self.ticks += s
            on_sleep(s)
        for name, f in (("sleep", sleep), ("monotonic", lambda: self.ticks)):
            p = mock.patch.object(O.time, name, f)
            p.start()
            self.addCleanup(p.stop)

    def run_(self, status="in_progress", title=7, at="2026-12-20T10:36:30Z"):
        return {"id": 56, "event": "workflow_dispatch", "display_title": "cw-tests with main: %d" % title, "status": status, "created_at": at}

    def start(self):
        self.hub.tests = [{}, self.run_()]

    def end(self, conclusion="success"):
        self.hub.tests = [{}, self.run_("completed")]
        self.hub.checks = [{**T.check(conclusion, i=2), "details_url": "https://github.com/x/actions/runs/56/job/1"}]

    def stale(self, **k):
        self.ready(**k)
        self.hub.main_head = MOVED

    def cw_gate(self, *a, workflow="cw-gate"):
        before = len(self.hub.merges)
        out = self.do("gate", *(a or (7,)), CW_AUTOMERGE="on+office", GITHUB_WORKFLOW=workflow)[1]
        return out, len(self.hub.merges) - before

    def started(self, what):
        return sum(w == what for w, _ in self.hub.calls)

    def test_the_run_that_started_the_tests_merges_when_they_end(self):
        self.stale()
        self.clock(lambda s: self.start() if len(self.slept) == 1 else self.end())
        self.assertEqual(self.cw_gate()[1], 1)
        self.assertEqual((self.started("tests"), self.started("gate")), (1, 0))
        self.assertEqual(self.states(), ["pending", "success"])

    def test_tests_that_last_longer_are_handed_to_a_new_run_within_five_minutes(self):
        self.stale()
        self.clock(lambda s: self.start())
        self.assertEqual(self.cw_gate()[1], 0)
        self.assertEqual((self.started("tests"), self.started("gate")), (1, 1))
        self.assertTrue(0 < sum(self.slept) <= O.WAIT_S <= 180, self.slept)
        self.assertLessEqual(O.PAUSE_S, 60)
        for status, links in [("in_progress", 2), ("completed", 2)]:  # the successor looks at everything; it ends with the test run
            self.hub.tests = [{}, self.run_(status)]
            if status == "completed":
                self.end()
            self.slept, self.ticks = [], 0.0
            with mock.patch.object(self.hub, "pulls", self.hub.pulls):
                self.do("gate", CW_AUTOMERGE="on+office", GITHUB_WORKFLOW="cw-gate")
            self.assertEqual((self.started("tests"), self.started("gate")), (1, links))
        self.assertEqual(len(self.hub.merges), 1)

    def test_failed_tests_are_looked_at_too_and_end_it(self):
        self.stale()
        self.clock(lambda s: self.start() if len(self.slept) == 1 else self.end("failure"))
        self.cw_gate()
        self.assertEqual((self.states()[-1], self.started("tests"), self.started("gate"), self.started("watch")), ("failure", 1, 0, 1))

    def test_no_second_test_run_on_the_same_main(self):
        self.stale()
        self.hub.tests = [{}, self.run_("completed")]  # the run is over, its check is not listed yet
        self.clock()
        self.cw_gate()
        self.assertEqual((self.started("tests"), self.slept), (0, []))
        self.hub.tests = [{}, self.run_("completed", at="2026-12-20T10:00:00Z")]  # one of an older main
        self.cw_gate()
        self.assertEqual(self.started("tests"), 1)

    def test_only_the_gates_workflow_waits_and_only_for_a_change_that_lacks_nothing_else(self):
        for name, comments, workflow in [("outside cw-gate", (G.ECHO, G.GHOST), "cw-tests"), ("no GHOST yet", (G.ECHO,), "cw-gate")]:
            with self.subTest(name):
                self.stale(comments=comments)
                self.clock(lambda s: self.start())
                self.cw_gate(workflow=workflow)
                self.assertEqual((self.slept, self.started("gate")), ([], 0))

    def test_a_reading_that_fails_ends_it_without_green(self):
        self.stale()

        def spoil(s):
            self.end()
            self.hub.fails = "issues/7/comments"
        self.clock(lambda s: self.start() if len(self.slept) == 1 else spoil(s))
        with self.assertRaises(RuntimeError):
            self.cw_gate()
        self.assertEqual((self.hub.merges, "success" in self.states(), self.started("gate")), ([], False, 0))

    def test_a_run_for_another_pull_request_takes_over_a_wait_that_it_may_have_displaced(self):
        for title, status, links in [(70, "in_progress", 1), (70, "completed", 0), (7, "completed", 0)]:
            with self.subTest(title=title, status=status):
                self.ready(comments=(G.ECHO,))
                self.clock()
                self.hub.tests = [{}, self.run_(status, title)]
                self.cw_gate()
                self.assertEqual(self.started("gate"), links)

    def test_the_founders_own_pull_request_of_no_task_is_looked_at_and_followed(self):
        self.stale(files=[G.file("office/grants.json")], comments=(G.ECHO, G.GHOST, G.APPROVE), ref="patch-1", records=())
        self.clock(lambda s: self.start() if len(self.slept) == 1 else self.end())
        out, merged = self.cw_gate("--dry", workflow="cw-gate")
        self.assertEqual([g["branch"] for g in out], ["patch-1"])
        out, merged = self.do("gate", CW_AUTOMERGE="on+office", GITHUB_WORKFLOW="cw-gate")[1], len(self.hub.merges)
        self.assertEqual((self.started("tests"), merged, self.states()[-1]), (1, 0, "success"))  # tier C: green, and the founder merges
        for name, spoil in [("a draft", {"draft": True}), ("another base", {"base": {"ref": "x"}}), ("a stranger's", {"user": {"login": "x"}})]:
            with self.subTest(name):
                self.stale(files=[G.file("office/grants.json")], ref="patch-1")
                self.hub.pr.update(spoil)
                self.assertEqual(self.do("gate", "--dry", CW_AUTOMERGE="on+office")[1], [])


class Places(World):
    """Points 1 and 2: the four merges of 24 hours."""

    def full(self, files=None, comments=(G.ECHO, G.GHOST), recent=None):
        self.ready(files=files, comments=comments)
        self.hub.recent = recent if recent is not None else [made("2026-12-19T%02d:00:00Z" % h) for h in (15, 16, 17, 18)]

    def watch(self):
        self.do("watch", CW_AUTOMERGE="on+office")
        return sum(w == "gate" for w, _ in self.hub.calls)

    def at(self, day, hour, minute):
        self.now = dt.datetime(2026, 12, day, hour, minute, tzinfo=dt.timezone.utc)
        O.LOOKED.clear(), O.PLACE.clear()

    def itself(self):
        O.LOOKED.clear()
        with mock.patch.dict(O.os.environ, {"CW_AUTOMERGE": "on+office"}):
            return O.merges_itself(9)

    def test_a_change_that_waits_for_a_place_is_looked_at_when_it_opens_and_not_before(self):
        self.full()
        self.hub.author = BOT
        self.do("gate", 7, CW_AUTOMERGE="on+office")  # at the hand-off
        self.at(20, 14, 0)  # hours after the result: no look at the change, the timer goes on, and the founder is not asked
        self.assertEqual((self.watch(), self.itself(), self.hub.timers != []), (0, True, True))
        self.assertFalse([c for c in self.hub.comments[9] if c["body"].startswith("CW-NOTICE")])
        self.at(20, 15, 20)  # the first of the four is a day old
        self.assertEqual(self.watch(), 1)
        self.at(20, 15, 55)
        self.assertTrue(self.itself())
        self.at(20, 16, 30)  # wait_min after the place opened, as after any hand-off
        self.assertFalse(self.itself())

    def test_no_tick_of_the_wait_reads_the_gate(self):
        self.full()
        self.hub.author = BOT
        self.assertEqual(self.watch(), 1)  # no record yet: one cw-gate run, which writes it
        self.do("gate", 7, CW_AUTOMERGE="on+office")
        self.do("gate", 7, CW_AUTOMERGE="on+office")
        records = [c["body"] for c in self.hub.comments[7] if c["body"].startswith("CW-PLACE ")]
        self.assertEqual(records, ["CW-PLACE %s 2026-12-20T15:00:00+00:00" % SHA])
        self.hub.calls.clear()
        with mock.patch.object(O, "gate", side_effect=AssertionError("the gate was read")):
            for hour in (11, 12, 13, 14):
                self.at(20, hour, 0)
                self.hub.timers.clear()
                self.assertEqual((self.watch(), len(self.hub.timers)), (0, 1))
        self.hub.pr["head"]["sha"] = "d" * 40  # another commit: the record says nothing about it
        with mock.patch.object(O, "gate", wraps=O.gate) as read:
            self.itself()
        self.assertTrue(read.called)

    def test_a_permission_that_ended_counts_during_the_wait(self):
        self.full()
        self.hub.author = BOT
        self.do("gate", 7, CW_AUTOMERGE="on+office")
        self.assertTrue(self.itself())
        self.hub.events[9] = [{"event": "closed"}]
        self.assertFalse(self.itself())

    def test_old_tests_do_not_change_what_it_waits_for_and_none_are_started_meanwhile(self):
        self.full()
        self.hub.main_head = MOVED
        g = self.do("gate", 7, CW_AUTOMERGE="on+office")[1]
        self.assertEqual((g["queued"], self.hub.calls), (True, []))
        self.hub.comments[7] = [G.ECHO]  # something else is missing: it is no queue
        self.assertFalse(self.do("gate", 7, CW_AUTOMERGE="on+office")[1]["queued"])

    def test_the_fifth_a_waits_and_a_b_does_not(self):
        self.full()
        self.assertEqual(self.gate()[1], 0)
        self.full(files=[G.file(G.MODEL)], comments=(G.ECHO, G.GHOST, G.APPROVE))
        self.assertEqual(self.gate()[1], 1)
        self.assertTrue(self.hub.merges[0]["commit_message"].endswith("merges used 4 of 4"))
        self.assertIn(" tier B ", self.hub.merges[0]["commit_message"])

    def test_a_b_still_needs_everything_else(self):
        for name, comments, spoil in [("no approval", (G.ECHO, G.GHOST), None), ("no GHOST", (G.ECHO, G.APPROVE), None), ("no ECHO", (G.GHOST, G.APPROVE), None),
                                      ("old tests", (G.ECHO, G.GHOST, G.APPROVE), lambda: setattr(self.hub, "main_head", MOVED))]:
            with self.subTest(name):
                self.full(files=[G.file(G.MODEL)], comments=comments)
                if spoil:
                    spoil()
                self.no_merge()

    def test_only_a_merges_count_and_a_line_that_cannot_be_read_counts(self):
        when = "2026-12-20T10:00:00Z"
        for name, line, counted in [("B", merged_line("B"), False), ("A", merged_line("A"), True), ("no gate line", "plain", False),
                                    ("no gate line, quoted", "see CW-POLICY office-1 tier A", False),
                                    ("cut off", "CW-POLICY office-1 tier B", True), ("no tier", "CW-POLICY x", True), ("unknown tier", merged_line("D"), True),
                                    ("B and A in one line", merged_line("B") + " tier A", True), ("a B line and an A line", merged_line("B") + "\n" + merged_line("A"), True),
                                    ("two B lines", merged_line("B") + "\n" + merged_line("B"), True)]:
            with self.subTest(name):
                self.assertEqual(O.counts("t (#1)\n\n" + line), counted)
                self.full(recent=[made(when, line)] * 4)
                self.assertEqual(self.gate()[1], 0 if counted else 1)
        self.full(recent=[made(when, merged_line("B"))] * 9 + [made(when, merged_line("A"))] * 3)
        self.assertEqual(self.gate()[1], 1)
        self.assertTrue(self.hub.merges[0]["commit_message"].endswith("merges used 4 of 4"))


class Words(World):
    """Point 3: what follows the founder's one comment."""

    def asked(self, files, **env):
        self.ready(files=files)
        self.hub.author = BOT
        self.do("gate", 7, CW_AUTOMERGE=env.pop("switch", "on+office"), **env)
        return [c["body"] for c in self.hub.comments[7] if c["body"].startswith("CW-GATE " + SHA)]

    def test_the_request_says_for_each_tier_what_happens_then(self):
        b = self.asked([G.file(G.MODEL)])
        self.assertIn("comment %s %s (tier B: this one comment is enough, GitHub then merges by itself)" % (ASK, SHA[:12]), b[0])
        self.assertIn("(tier B", self.hub.statuses[-1]["description"])
        c = self.asked([G.file("office/control.py")])
        self.assertIn("(tier C: you merge it after the comment)", c[0])
        self.assertIn("(tier B, merging by the gate is off: you merge it after the comment)", self.asked([G.file(G.MODEL)], switch="on")[0])

    def test_the_record_is_written_once_and_again_only_when_what_follows_changed(self):
        said = self.asked([G.file(G.MODEL)])
        self.do("gate", 7, CW_AUTOMERGE="on+office")
        records = lambda: [c["body"] for c in self.hub.comments[7] if c["body"].startswith("CW-GATE ")]
        self.assertEqual((len(said), len(records())), (1, 1))
        self.hub.comments[7].append(G.APPROVE)
        self.hub.events[9] = [{"event": "closed"}]  # its permission ends after the approval: now the founder merges
        self.do("gate", 7, CW_AUTOMERGE="on+office")
        self.do("gate", 7, CW_AUTOMERGE="on+office")
        self.assertEqual(len(records()), 2)
        self.assertIn("(tier C: you merge it after the comment)", records()[-1])


class Page(unittest.TestCase):
    """Point 3 on the page, and the blocked task's words (point 4)."""
    js, show, ROOT = T.Dashboard.js, T.Dashboard.show, T.Dashboard.ROOT

    def steps(self, *records):
        pr = (9, "claude/cw-task-4", {"head": {"ref": "claude/cw-task-4", "sha": SHA}})
        comments = [(4, 90, O.FOUNDER, "CW-RESULT review")] + [(9, m, who, "CW-GATE %s\n\nneeds the founder: comment %s %s %s; task names: a" % (sha, ASK, sha[:12], word))
                                                              for m, who, sha, word in records]
        m = self.show([T.lock(at=T.ago(600))], [T.issue(4, "cw:review")], [pr], comments)
        return " ".join(m["attention"][0]["more"])

    def test_the_page_says_the_same_as_the_gates_record(self):
        b, c = "(tier B: this one comment is enough, GitHub then merges by itself)", "(tier C: you merge it after the comment)"
        off = "(tier B, merging by the gate is off: you merge it after the comment)"
        alone, own = "GitHub then merges it.", "choose Squash and merge."
        for name, records, want in [("B", [(10, BOT, SHA, b)], alone), ("C", [(10, BOT, SHA, c)], own), ("B switched off", [(10, BOT, SHA, off)], own),
                                    ("the newest counts", [(10, BOT, SHA, c), (20, BOT, SHA, b)], own), ("another commit", [(10, BOT, "b" * 40, b)], own),
                                    ("not GitHub's", [(10, O.FOUNDER, SHA, b)], own), ("none", [], own)]:
            with self.subTest(name):
                self.assertTrue(self.steps(*records).endswith(want), self.steps(*records))

    def test_a_blocked_task_asks_for_no_label(self):
        m = self.show([T.lock(at=T.ago(600))], [T.issue(4, "cw:blocked")])
        text = " ".join(m["attention"][0]["more"])
        self.assertIn("ACE then replaces it", text)
        self.assertNotIn("cw:", text)


class Replace(World):
    """Point 4."""

    def old(self, *labels, stream="office", n=5, **k):
        return {**T.issue(n, *(labels or ("cw:blocked",))), "title": "Old task", "body": T.body(stream=stream), **k}

    def add(self, *found, text=None, title="New task", replaces=5, stream="office"):
        self.hub_(*found)
        pr = lambda number, ref: {"number": number, "state": "open", "merged_at": None, "user": {"login": O.FOUNDER}, "base": {"ref": "main"}, "head": {"ref": ref}}
        self.hub.pulls = [pr(71, "claude/cw-task-5"), pr(72, "claude/cw-task-6"), pr(73, "office/x")]
        f = tempfile.NamedTemporaryFile("w")
        self.addCleanup(f.close)
        f.write(text or T.body(more="changed\n").split("\n", 2)[2]), f.flush()
        return O.cmd_add(argparse.Namespace(stream=stream, title=title, body_file=f.name, first=False, replaces=replaces))

    def states(self):
        return [(i["number"], i["state"]) for i in self.hub.issues.values()]

    def refused(self, why, *found, **k):
        with self.assertRaises(SystemExit) as e:
            self.add(*found, **k)
        self.assertIn(why, str(e.exception))
        self.assertEqual((len(self.hub.issues), self.hub.comments, [p["state"] for p in self.hub.pulls]), (len(found), {}, ["open"] * 3))

    def test_the_new_task_takes_the_place_of_the_blocked_one(self):
        r = self.add(self.old())
        old = self.hub.issues[5]
        self.assertEqual((r["issue"], r["replaces"], old["state"], old["state_reason"]), (6, 5, "closed", "not_planned"))
        self.assertIn("cw:blocked", self.hub.labels(5))  # its failures stay on record
        self.assertIn("CW-REPLACED by #6", self.hub.comments[5][0]["body"])
        self.assertEqual([p["state"] for p in self.hub.pulls], ["closed", "open", "open"])  # only its own branch's
        self.assertEqual((self.hub.labels(6), self.hub.comments.get(6)), (["cw:queued"], None))

    def test_who_cannot_be_replaced(self):
        for why, old in [("not blocked", self.old("cw:review")), ("not blocked", self.old("cw:queued")), ("is held", self.old("cw:blocked", "cw:held")),
                         ("not open", self.old(state="closed")), ("another stream", self.old(stream="product")), ("not a task", self.old(user={"login": "x"}))]:
            with self.subTest(why):
                self.refused(why, old)
        for n in (163, 166):
            self.refused("#163 to #166", self.old(n=n), replaces=n)
        self.assertEqual((162 in O.NEVER_REPLACED, 167 in O.NEVER_REPLACED), (False, False))

    def test_the_footer_of_a_stored_body_makes_no_other_text(self):
        same = T.body().split("\n", 2)[2]
        footer = "\n\n---\n_Generated by [Claude Code](https://claude.ai/code)_"
        for name, stored in [("once", footer), ("twice, CRLF", (footer + "\n" + footer).replace("\n", "\r\n")),
                             ("with a session", "\n---\n_Generated by [Claude Code](https://claude.ai/code/session_x)_\n")]:
            with self.subTest(name):
                self.refused("differs", self.old(body=T.body() + stored), text=same)
        self.refused("differs", self.old(), text=same + footer)  # on the new text too

    def test_the_same_text_renews_no_attempts(self):
        same = T.body().split("\n", 2)[2]
        for text in (same, same.upper().replace("DEPENDS ON: NONE", "Depends on: none").replace("FILES: NONE", "Files: none").replace("**LEAD:**", "**Lead:**")
                     .replace("**GOAL.**", "**Goal.**").replace("**DONE WHEN**", "**Done when**"), same.replace("1. d", "1.   d.")):
            with self.subTest(text):
                self.refused("differs", self.old(), text=text)

    def test_a_title_that_differs_only_in_case_spacing_or_final_punctuation_is_refused(self):
        for title in ("old TASK", "Old  task", " Old task. ", "Oldtask", "Old task!?"):
            with self.subTest(title):
                self.refused("already exists", self.old(), title=title, replaces=None)
        self.assertEqual(self.add(self.old(), title="Old task, part 2", replaces=None)["issue"], 6)

    def test_of_two_hand_overs_at_once_only_the_first_stays(self):
        real = G.Hub.call

        def call(hub, method, path, body):
            if method == "POST" and path == "issues":  # the other one is created just before this one
                hub.issues[6] = {**T.issue(6, "cw:queued"), "state": "open", "title": "new task."}
            return real(hub, method, path, body)
        with mock.patch.object(G.Hub, "call", call):
            with self.assertRaises(SystemExit) as e:
                self.add(self.old())
        self.assertIn("#6 stays, #7 is closed again", str(e.exception))
        self.assertEqual((self.states(), self.hub.comments, self.hub.pulls[0]["state"]), ([(5, "open"), (6, "open"), (7, "closed")], {}, "open"))

    def test_the_notice_of_a_blocked_task_asks_for_no_label(self):
        self.world(T.issue(1, "cw:go"))
        self.do("claim")
        self.later(minutes=O.LIM["stale_min"])
        self.do("watch")
        self.do("claim")
        self.later(minutes=O.LIM["stale_min"])
        self.do("watch")
        text = next(c["body"] for c in self.hub.comments[1] if "this task is blocked" in c["body"])
        self.assertIn("add --replaces 1", text)
        self.assertNotIn("cw:queued", text)


class Tiers(unittest.TestCase):
    """Point 5."""
    P = O.standing(G.policy(), G.TODAY)

    def tier(self, files, named=None):
        return O.tier_of(self.P, T.pr(), files, G.task(*(named or [f["filename"] for f in files])))

    def test_a_changed_office_test_that_the_task_names_is_b_and_never_a(self):
        tier, why = self.tier([G.file(G.NEW)])
        self.assertEqual((tier, why), ("B", [G.NEW + " is a changed existing test"]))
        self.assertEqual(self.tier([G.file(G.PAGE), G.file(G.NEW)])[0], "B")
        self.assertEqual(self.tier([G.file(G.NEW, "added")])[0], "A")

    def test_everything_else_stays_as_it_is(self):
        for name, files, named in [("unnamed", [G.file(G.NEW)], [G.PAGE]), ("removed", [G.file(G.NEW, "removed")], None),
                                   ("renamed", [G.file(G.NEW, "renamed", previous_filename="tests/test_office_old.py")], None),
                                   ("another test", [G.file("tests/test_w1a.py")], None)]:
            with self.subTest(name):
                self.assertEqual(self.tier(files, named)[0], "C")


class Base(World):
    """Point 6."""

    def test_only_a_pull_request_into_main_is_merged(self):
        for base in ({"ref": "x"}, {}, None, "absent"):
            with self.subTest(base=base):
                self.ready()
                self.hub.pr = {**self.hub.pr, "base": base}  # what GitHub answers for this one pull request
                if base == "absent":
                    del self.hub.pr["base"]
                g = self.no_merge()
                self.assertEqual((g["state"], "its base is not main" in g["open"]), ("failure", True))

    def test_a_base_changed_after_the_first_look_stops_the_merge(self):
        self.ready()
        with self.between(lambda: self.hub.pr.update(base={"ref": "x"})):
            self.no_merge()

    def test_a_product_change_too(self):
        g = O.plan_gate(T.pr(base={"ref": "x"}), T.LOW, [T.QA], [T.check()], T.context())
        self.assertEqual((g["state"], g["auto_merge"]), ("failure", False))


if __name__ == "__main__":
    unittest.main()
