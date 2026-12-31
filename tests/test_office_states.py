"""The office page's states that no live run has shown (issue #246). Stand-in records of GitHub only; office/board/model.js runs unchanged, driven as in office/test_office.py.

Every expected state was written from docs/office/ACCEPTANCE.md before the code was run. F11 (2) is line 51, G1 line 57, G2 line 58, G3 line 59.
Its words "idle", "unknown" and "quota-limited" are the states "available", "unverified" and "quota" of the code. These tests are no live observation.
"""
import datetime as dt
import json
import os
import shutil
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "office"))
import control as O  # noqa: E402
import test_office as T  # noqa: E402  (its classes are not imported by name, so that they do not run twice)

EVERYBODY = list(O.TEAM.values())
NAMED = "**Goal.** g\n**Done when** ECHO and GHOST pass the exact commit.\n\n**Lead:** NEO\nDepends on: none\nFiles: none\n"


def stamp(minutes):
    return T.ago(minutes).replace("+00:00", "Z")


def record(agent, state, written, begun):
    """Work beside the queue on #196: first written `begun` minutes ago, last written `written` minutes ago."""
    return (196, written, O.FOUNDER, "OFFICE-WORK " + json.dumps({"agent": agent, "state": state, "note": "n"}), {"created_at": stamp(begun)})


def eight(rest, **named):
    return {**{x: rest for x in EVERYBODY}, **named}


@unittest.skipUnless(shutil.which("node") or os.environ.get("GITHUB_ACTIONS"), "node is not installed")
class Unseen(unittest.TestCase):
    ROOT, js, show, states = T.Dashboard.ROOT, T.Dashboard.js, T.Dashboard.show, T.Dashboard.states  # show() also holds room, panel and briefing to the same words (G1)
    CHANGE = [(196, "office/x", {"head": {"ref": "office/x", "sha": T.SHA}})]

    def rows(self, m):
        return {x["call"]: x for x in m["brief"]["people"] + m["brief"]["others"]}

    def test_work_recorded_for_over_an_hour_and_still_renewed_is_current(self):
        # F11 (1), line 51: shown with assignment and age. F11 (2), line 51: told apart "by a record or by its age"; the record is recent, however long the work is open.
        m = self.show([T.lock(at=T.ago(600))], pulls=self.CHANGE, comments=[record("developer", "working", 5, 200), record("qa-engineer", "testing", 29, 90),
                                                                             record("security-cost-auditor", "waiting", 1, 61)])
        self.assertEqual(self.states(m), eight("available", NEO="working", ECHO="testing", GHOST="waiting"))
        neo = next(a for a in m["team"] if a["call"] == "NEO")
        self.assertEqual((neo["n"], neo["at"], m["office"]["state"]), (196, stamp(5), "working"))

    def test_records_silent_for_over_an_hour_leave_their_owners_unknown(self):
        # G1, line 57: old records show as unknown. F11 (2), line 51: an open office change on which nobody is recorded is unknown, never idle.
        # ECHO alone is in test_a_record_that_lapsed_reads_the_same_everywhere; here all eight, and every kind of open record.
        said = [("developer", "working"), ("qa-engineer", "testing"), ("systems-architect", "reviewing"), ("ui-ux-designer", "waiting"), ("product-strategist", "blocked")]
        m = self.show([T.lock(at=T.ago(600))], pulls=self.CHANGE, comments=[record(a, s, 61, 90) for a, s in said])
        self.assertEqual(self.states(m), eight("available", **{O.TEAM[a]: "unverified" for a, _ in said}))
        self.assertEqual(m["office"]["state"], "unverified")

    def test_a_used_up_run_limit_is_quota_limited_at_every_window(self):
        # F11 (2), line 51: quota-limited is told apart, by a record (the claims). G2, line 58: with nothing under way the true reason is the allowance.
        # The five-hour window with ACE alone is in test_what_the_office_waits_for and test_the_briefing_follows_the_objective.
        older = 0
        for hours, most in O.LIM["runs"]:
            with self.subTest(hours=hours):
                claims = [T.ago(older * 60 + 30)] * most  # inside this window, outside the shorter one
                m = self.show([T.lock(claims=claims, at=T.ago(1))], [T.issue(1, "cw:queued")])
                self.assertEqual(self.states(m), eight("available", ACE="quota"))
                self.assertEqual((m["office"]["state"], m["brief"]["none"], m["brief"]["title"]), ("quota", True, "The office's share of runs is used"))
                self.assertIn("%d runs in %d hours" % (most, hours), self.rows(m)["ACE"]["part"])
            older = hours

    def test_a_used_up_run_limit_beside_a_task_marked_to_start(self):
        # G2, line 58: who waits and why. ACE cannot start it (allowance); those the task names wait; the others rest.
        m = self.show([T.lock(claims=[T.ago(9)] * O.LIM["runs"][0][1], at=T.ago(1))], [T.issue(1, "cw:go", body=NAMED)])
        self.assertEqual(self.states(m), eight("available", ACE="quota", NEO="waiting", ECHO="waiting", GHOST="waiting"))
        self.assertEqual((m["office"]["state"], m["brief"]["n"]), ("quota", 1))
        self.assertIn("runs in", self.rows(m)["ACE"]["part"])

    def test_a_restart_before_the_new_claim_for_all_eight_and_the_briefing(self):
        # G2, line 58: the true reason is recovery. F11 (2), line 51: nobody is at work, as no record says so since the restart.
        # ACE and NEO as "recovering" are in test_rule_3e_recovery; the other six and the reason in the briefing were not asked.
        lock = [T.lock(at=T.ago(2), note="restart #1: no sign of life for 61 min", attempts={"1": 1}),
                T.held(1, 63) | {"agent": "developer", "note": "building", "stage": "building"}]
        for label, sure in [("cw:go", False), ("cw:active", True)]:  # after the label was moved, and before
            with self.subTest(label=label):
                m = self.show(lock, [T.issue(1, label, body=NAMED)], sure=sure)
                self.assertEqual(self.states(m), eight("available", ACE="recovering", NEO="recovering", ECHO="waiting", GHOST="waiting"))
                self.assertEqual((m["brief"]["n"], [self.rows(m)[x]["part"] for x in ("ACE", "NEO")]), (1, ["the run is restarted"] * 2))

    def test_an_open_record_reads_unknown_after_a_day_too(self):
        # #252: no age ends an open record of a task that is listed as open, as an issue or as a pull request.
        issue = [T.issue(196, "cw:direct")]
        for minutes in (1439, 1441, 10000):
            for name, todo, pulls in [("issue", issue, []), ("pull request", [], self.CHANGE)]:
                with self.subTest(minutes=minutes, listed=name):
                    m = self.show([T.lock(at=T.ago(20000))], todo, pulls, [record("developer", "working", minutes, minutes + 9)])
                    self.assertEqual((self.states(m), m["office"]["state"]), (eight("available", NEO="unverified"), "unverified"))
                    self.assertIn("ended without proof", self.rows(m)["NEO"]["part"])
                    self.assertIn("NEO working on #196", m["office"]["text"])

    def test_the_end_of_the_task_ends_an_old_record(self):
        # #252: closed (issue or pull request), or not listed at all.
        old = record("developer", "working", 3000, 3009)
        for name, todo, pulls in [("issue closed", [T.issue(196, "cw:direct", state="closed", closed_at=T.ago(2000))], []),
                                  ("pull request closed", [], [(196, "office/x", {"state": "closed"})]),
                                  ("not listed", [], [])]:
            with self.subTest(name):
                m = self.show([T.lock(at=T.ago(20000))], todo, pulls, [old])
                self.assertEqual((self.states(m), m["office"]["title"]), (eight("available"), "Idle"))

    def test_a_merge_after_the_record_ends_it_while_the_issue_stays_open(self):
        # #252. ECHO, who is not the lead, so no delivery is counted from the merge: only the merge itself can end the record.
        for name, merged, want in [("merged after", 2000, "available"), ("merged before", 4000, "unverified")]:
            with self.subTest(name):
                pulls = [(197, "claude/cw-task-196", {"state": "closed", "merged_at": stamp(merged)})]
                m = self.show([T.lock(at=T.ago(20000))], [T.issue(196, "cw:direct")], pulls, [record("qa-engineer", "reviewing", 3000, 3009)])
                self.assertEqual(self.states(m)["ECHO"], want)

    def test_a_delivered_record_stays_ended_when_the_task_is_assigned_again(self):
        # #252: the verdict is older than the present assignment, but it still ended the record before it.
        comments = [record("qa-engineer", "reviewing", 3000, 3009), (196, 2000, O.FOUNDER, "CW-QA PASS " + T.SHA)]
        again = T.lock(at=T.ago(100), assigned={"196": {"since": T.ago(100)}})
        m = self.show([again], [T.issue(196, "cw:direct")], comments=comments)
        self.assertEqual((self.states(m)["ECHO"], m["office"]["title"]), ("available", "Idle"))

    def test_only_a_later_record_on_the_same_task_or_a_delivery_ends_it(self):
        # #252: a record on another task hides nothing; on the same task, or a verdict after it, ends it.
        todo, old = [T.issue(196, "cw:direct")], record("qa-engineer", "reviewing", 3000, 3009)
        other = (233, 2000, O.FOUNDER, "OFFICE-WORK " + json.dumps({"agent": "qa-engineer", "state": "done", "note": "n"}))
        for name, later, want in [("another task", other, "unverified"), ("same task", record("qa-engineer", "done", 2000, 2009), "available"),
                                  ("delivery", (196, 2000, O.FOUNDER, "CW-QA PASS " + T.SHA), "available"),
                                  ("delivery before it", (196, 4000, O.FOUNDER, "CW-QA PASS " + T.SHA), "unverified")]:
            with self.subTest(name):
                m = self.show([T.lock(at=T.ago(20000))], todo, comments=[old, later])
                self.assertEqual((self.states(m)["ECHO"], m["office"]["title"]), (want, "Unknown" if want == "unverified" else "Idle"))

    def test_a_replay_of_a_release_denies_no_proof(self):
        # #252, G3: the verdict is on GitHub, but a replay has the claim's records only.
        lock = [T.lock(at=T.ago(10), note="#1 review"), T.held(1, 20) | {"agent": "qa-engineer", "note": "n", "stage": "checking"}]
        verdict = (1, 12, O.FOUNDER, "CW-QA PASS " + T.SHA)
        live = self.show(lock, [T.issue(1, "cw:review")], comments=[verdict])
        self.assertNotIn("proof", next(a for a in live["team"] if a["call"] == "ECHO")["why"])
        raw = {"lock": [{"html_url": "https://github.com/lock/%d" % k, "commit": {"message": json.dumps(s)}} for k, s in enumerate(lock)], "issues": [], "pulls": [], "comments": [], "runs": []}
        team = self.js("return B.past(B.slim(d.raw,d.cfg),0,d.cfg).team", raw=raw)
        self.assertEqual([a["why"] for a in team if "proof" in a["why"]], ["only the claim's records are known for that moment; proof is not known"])

    def test_replay_before_during_and_after_a_run_for_all_eight(self):
        # G3, line 59: only recorded entries. F11 (2), line 51, and G1, line 57: what a moment's records do not say is unknown, not idle.
        # NEO and ECHO during a run are also in test_replay_shows_the_records_and_never_as_live; the other six, and after a delivery, were not asked.
        run = lambda agent, m, **k: T.held(1, m) | {"agent": agent, "note": "n", **k}
        done = {"task": 1, "by": "developer", "link": "https://github.com/p/7", "result": "done"}
        lock = [T.lock(at=T.ago(10), note="#1 review", completion=done), run("qa-engineer", 20, stage="checking"), run("developer", 30, stage="building"),
                run("project-lead", 40, note="claimed"), T.lock(at=T.ago(600), note="#9 review")]
        raw = {"lock": [{"html_url": "https://github.com/lock/%d" % k, "commit": {"message": json.dumps(s)}} for k, s in enumerate(lock)], "issues": [], "pulls": [], "comments": [], "runs": []}
        seen = self.js("const s=B.slim(d.raw,d.cfg);return s.lock.map((x,k)=>B.past(s,k,d.cfg))", raw=raw)[::-1]  # oldest first
        for name, p, s, want in zip(["before", "claimed", "building", "checking", "after"], seen, lock[::-1],
                                    [eight("unverified"), eight("unverified", ACE="working"), eight("unverified", ACE="waiting", NEO="working"),
                                     eight("unverified", ACE="waiting", NEO="waiting", ECHO="reviewing"), eight("unverified", NEO="completed")]):
            with self.subTest(name):
                self.assertEqual((self.states(p), dt.datetime.fromisoformat(p["at"])), (want, dt.datetime.fromisoformat(s["at"])))
                self.assertIsNone(p["attention"])


if __name__ == "__main__":
    unittest.main()
