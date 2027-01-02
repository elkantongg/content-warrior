"""The office page's states that no live run has shown (issue #246). Stand-in records of GitHub only; office/board/model.js runs unchanged, driven as in office/test_office.py.

Every expected state was written from docs/office/ACCEPTANCE.md before the code was run. F11 (2) is line 51, G1 line 57, G2 line 58, G3 line 59.
Its words "idle", "unknown" and "quota-limited" are the states "available", "unverified" and "quota" of the code. These tests are no live observation.
"""
import datetime as dt
import json
import os
import shutil
import subprocess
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

    def published(self, comments, todo=(), lock=None):
        """What office/ledger.js would publish from stand-ins of GitHub's lists. todo: (number, state, more) of every issue and pull request."""
        code = """const make=require(process.argv[1]+'/ledger.js'),d=JSON.parse(require('fs').readFileSync(0));
          const get=async a=>{const p=+/&page=(\\d+)/.exec(a)[1],all=a.startsWith('commits?')?d.lock:a.startsWith('issues?')?d.issues:a.startsWith('issues/comments?')?d.comments:d.pulls;return all.slice(p*100-100,p*100)};
          make(get,d.now).then(l=>console.log(JSON.stringify(l)))"""
        item = lambda n, state, more: {"number": n, "title": "t", "state": state, "closed_at": None, "html_url": "https://github.com/i/%d" % n, "user": {"login": O.FOUNDER}, "labels": [], **more}
        raw = {"lock": [{"html_url": "https://github.com/lock/0", "commit": {"message": json.dumps(lock or T.lock(at=T.ago(20000)))}}],
               "issues": [item(n, state, more) for n, state, more in todo],
               "pulls": [item(n, state, {"head": {"ref": more["ref"], "sha": T.SHA}, "created_at": stamp(5000), "merged_at": more.get("merged_at"), "draft": False}) for n, state, more in todo if "ref" in more],
               "comments": [{"created_at": stamp(m), "updated_at": stamp(m), "html_url": "https://github.com/c/%d" % k, "issue_url": "https://api.github.com/x/issues/%d" % n, "user": {"login": who}, "body": body}
                            for k, (n, m, who, body, *_) in enumerate(sorted(comments, key=lambda c: c[1]))]}
        return self.node(code, {"now": T.NOW.timestamp() * 1000, **raw})

    def seen(self, led, todo=(), pulls=(), comments=()):
        """The page's reading of these lists with this ledger. show() is not used: it takes no record that the lists lack."""
        page = lambda x: {"html_url": "https://github.com/i/%d" % x["number"], "closed_at": None, "state": "open", **x}
        raw = {"lock": [{"html_url": "https://github.com/lock/0", "commit": {"message": json.dumps(T.lock(at=T.ago(20000)))}}], "issues": [page(i) for i in todo], "runs": [],
               "pulls": [{"number": n, "title": "p", "html_url": "https://github.com/p/%d" % n, "head": {"ref": ref, "sha": T.SHA}, "draft": False, "created_at": stamp(50), "merged_at": None, "user": {"login": O.FOUNDER}, **k} for n, ref, k in pulls],
               "comments": [{"created_at": stamp(m), "updated_at": stamp(m), "html_url": "https://github.com/c/%d" % n, "issue_url": "https://api.github.com/x/issues/%d" % n, "user": {"login": who}, "body": body} for n, m, who, body, *_ in comments]}
        return self.js("return B.model(B.slim(d.raw,d.cfg),d.cfg,d.now,d.now,false,'',[],B.given(d.led))", raw=raw, led=led)

    def node(self, code, data):
        run = subprocess.run(["node", "-e", code, str(self.ROOT.parent)], input=json.dumps(data), text=True, capture_output=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        return json.loads(run.stdout)

    def test_an_open_record_is_published_and_read_however_far_back_and_wherever(self):
        # #256: the 101st comment, an open issue without cw:task, an open pull request on another branch prefix. The page's own lists hold none of them.
        filler = [(5, k, O.FOUNDER, "talk") for k in range(1, 101)]
        for name, more in [("the 101st comment", {"labels": [{"name": "cw:task"}]}), ("an issue without cw:task", {}), ("a pull request on another branch", {"ref": "codex/x", "pull_request": {}})]:
            with self.subTest(name):
                led = self.published(filler + [record("developer", "working", 3000, 3009)], [(196, "open", more)])
                self.assertEqual([(w["agent"], w["n"]) for w in led["work"]], [("developer", 196)])
                m = self.seen(led, comments=filler)
                self.assertEqual((self.states(m)["NEO"], m["office"]["title"]), ("unverified", "Unknown"))
                self.assertIn("NEO working on #196", m["office"]["text"])

    def test_what_is_closed_or_held_is_not_published(self):
        # #256: a later record, a delivery, a merge of its task, the end of the item or of its task, or the claim.
        open_, old = [(196, "open", {})], record("qa-engineer", "reviewing", 3000, 3009)
        held = T.lock(at=T.ago(5), state="held", issue=196, agent="qa-engineer", run="r")
        task_pull = (197, "open", {"ref": "claude/cw-task-196", "pull_request": {}})
        merged = (197, "closed", {"ref": "claude/cw-task-196", "merged_at": stamp(2000), "pull_request": {}})
        on_pull = (197, *old[1:])
        for name, comments, todo, lock, want in [
                ("nothing closes it", [old], open_, None, [196]),
                ("later record", [old, record("qa-engineer", "done", 2000, 2009)], open_, None, []),
                ("delivery", [old, (196, 2000, O.FOUNDER, "CW-QA PASS " + T.SHA)], open_, None, []),
                ("item closed", [old], [(196, "closed", {})], None, []),
                ("held by the claim", [old], open_, held, []),
                ("merged after", [old], open_ + [merged], None, []),
                ("on an open task pull request", [on_pull], open_ + [task_pull], None, [197]),
                ("on an open task pull request, issue closed", [on_pull], [(196, "closed", {}), task_pull], None, [])]:
            with self.subTest(name):
                self.assertEqual([w["n"] for w in self.published(comments, todo, lock)["work"]], want)

    def test_what_the_page_reads_itself_ends_a_published_record(self):
        # #256: a newer record, delivery or close, at once; also the close of a pull request on another branch.
        led = self.published([record("qa-engineer", "reviewing", 3000, 3009)], [(196, "open", {})])
        closed = [(196, "codex/x", {"state": "closed"})]
        for name, todo, pulls, comments, want in [("nothing new", [], [], [], "unverified"), ("record", [], [], [record("qa-engineer", "done", 20, 3009)], "available"),
                                                  ("delivery", [], [], [(196, 90, O.FOUNDER, "CW-QA PASS " + T.SHA)], "available"),
                                                  ("issue closed", [T.issue(196, "cw:direct", state="closed", closed_at=T.ago(20))], [], [], "available"), ("pull request closed", [], closed, [], "available")]:
            with self.subTest(name):
                m = self.seen(led, todo, pulls, comments)
                self.assertEqual(self.states(m)["ECHO"], want)

    def test_a_record_made_after_the_publication_reads_unknown_at_any_age(self):
        # #256: on an item that neither the ledger nor the page lists. A record older than the publication, which did not take it, stays ended.
        led = {**self.published([]), "made": stamp(5000)}
        for minutes in (1439, 1441, 4000):
            for name, pulls, want in [("issue without cw:task", [], "unverified"), ("open pull request on another branch", [], "unverified"), ("closed pull request", [(196, "codex/x", {"state": "closed"})], "available")]:
                with self.subTest(minutes=minutes, item=name):
                    m = self.seen(led, pulls=pulls, comments=[record("developer", "working", minutes, minutes + 9)])
                    self.assertEqual((self.states(m)["NEO"], m["office"]["title"]), (want, "Unknown" if want == "unverified" else "Idle"))
        m = self.seen(led, comments=[record("developer", "working", 6000, 6009)])
        self.assertEqual((self.states(m)["NEO"], m["office"]["title"]), ("available", "Idle"))

    def test_the_closed_issue_ends_a_record_on_its_open_task_pull_request(self):
        comments = [(197, *record("qa-engineer", "reviewing", 3000, 3009)[1:])]
        pulls = [(197, "claude/cw-task-196", {})]
        for state, want in [("open", "unverified"), ("closed", "available")]:
            with self.subTest(state):
                m = self.show([T.lock(at=T.ago(20000))], [T.issue(196, "cw:direct", state=state, closed_at=T.ago(2000) if state == "closed" else None)], pulls, comments)
                self.assertEqual(self.states(m)["ECHO"], want)

    def test_a_missing_old_or_damaged_ledger_changes_nothing_else(self):
        good = self.published([record("developer", "working", 3000, 3009)], [(196, "open", {})])
        w, made = good["work"][0], good["made"]
        wrong = [None, 7, {**w, "agent": "x"}, {**w, "state": "done"}, {**w, "n": "196"}, {**w, "tn": None}, {**w, "at": "x"}, {**w, "note": 7}, {**w, "url": "javascript:0"}, {**w, "url": [w["url"]]}]
        for k, led in enumerate([None, {}, {"made": made}, {**good, "made": "x"}, {**good, "work": "broken"}, {**good, "work": wrong, "left": "x"}]):
            with self.subTest(k):
                m = self.show([T.lock(at=T.ago(20000))], given=self.js("return B.given(d.led)", led=led))
                self.assertEqual((self.states(m), m["office"]["title"]), (eight("available"), "Idle"))

    def test_records_that_do_not_fit_are_counted_and_the_page_says_so(self):
        many = [(n, 3000 + n, O.FOUNDER, record("developer", "working", 0, 0)[3]) for n in range(1000, 1100)]
        led = self.published(many, [(n, "open", {}) for n in range(1000, 1100)])
        self.assertEqual(len(led["work"]), 100)
        a = self.node("console.log(JSON.stringify(require(process.argv[1]+'/ledger.js').split(JSON.parse(require('fs').readFileSync(0)))['ledger.json']))", led)
        self.assertLessEqual(len(json.dumps(a, separators=(",", ":")).encode()), 11_000)
        self.assertEqual((a["left"] + len(a["work"]), a["left"] > 0, a["work"][0]["n"]), (100, True, 1000))
        said = T.Dashboard.page(self, "const p=open(d.now,github,{ledger:%s});await p.settle();await p.pass(7);return p.text('source')" % json.dumps(a))
        self.assertIn("did not fit in the ledger and are not shown: %d." % a["left"], said)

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
                                     eight("unverified", ACE="waiting", NEO="waiting", ECHO="reviewing"), eight("unverified", ACE="completed", NEO="completed")]):
            with self.subTest(name):
                self.assertEqual((self.states(p), dt.datetime.fromisoformat(p["at"])), (want, dt.datetime.fromisoformat(s["at"])))
                self.assertIsNone(p["attention"])


if __name__ == "__main__":
    unittest.main()
