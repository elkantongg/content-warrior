"""The built page through every course of a task (issue #293): acceptance A3, F11 (2), G1 and G2 of docs/office/ACCEPTANCE.md.
Taken over from commit 4d5c1603a65b6af072b552b75b9440a324079d31 with issue #296, which adds what a check's end leaves behind.

SYNTHETIC DATA ONLY: every record, task, pull request and commit below is made up. The real office/board/*.js runs unchanged in
office/page_stub.js against a stand-in GitHub (the helper of office/test_office.py); nothing is read from or sent to a network.

Each course is one page that stays open while the records move on. After each step the room's tag, the person's own panel and the
briefing are read from the page for all eight. Every expected state and task is written here by hand. The tag shows the state and no
task number; the task is compared between panel and briefing.

Not written again, because existing tests cover it:
- office/test_office.py: test_handover_and_return_after_a_fail and test_a_fail_and_a_later_repair_commit (a fail and its repair, NEO
  and ECHO); test_rule_3c_*, test_rule_3e_recovery, test_rule_3f_silence (blocked, recovering, the bounds of 30 and 60 minutes);
  test_the_briefing_follows_the_objective (work beside the queue, history); test_limits (which claim the limits refuse).
- tests/test_office_states.py: test_a_used_up_run_limit_is_quota_limited_at_every_window (the other two windows),
  test_replay_before_during_and_after_a_run_for_all_eight, test_records_silent_for_over_an_hour_leave_their_owners_unknown.
- tests/test_office_same_state.py: tag and briefing of one person with several records.
"""
import copy
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "office"))
import control as O  # noqa: E402
import test_office as T  # noqa: E402  (its classes are not imported by name, so that they do not run twice)

CALLS = [O.TEAM[k] for k in ("project-lead", "developer", "qa-engineer", "systems-architect", "ui-ux-designer", "product-strategist",
                             "security-cost-auditor", "operations")]
KEYS = {v: k for k, v in O.TEAM.items()}
BOT = "github-actions[bot]"
A, B = "a" * 40, "b" * 40


def stamp(minutes):
    """The time `minutes` after the page was opened."""
    return T.ago(-minutes).replace("+00:00", "Z")


class Records:
    """Made-up public records, changed step by step. Times are minutes after the page was opened."""

    def __init__(self, claims=()):
        self.claims = [stamp(m) for m in claims]
        self.lock, self.issues, self.pulls, self.comments, self.steps = [], {}, {}, [], []
        self.free(-600, "#300 done")

    def _lock(self, at, state, **k):
        entry = {"state": state, "agent": "project-lead", "at": stamp(at), "claims": list(self.claims), "attempts": {}, "kicks": {}, **k}
        self.lock.insert(0, {"sha": "s%d" % len(self.lock), "html_url": "https://github.com/lock/%d" % len(self.lock), "commit": {"message": json.dumps(entry)}})

    def claim(self, at, n, run="r1", attempt=1):
        self.claims.append(stamp(at))
        self.held, self.since = {"issue": n, "run": run, "attempts": {str(n): attempt}}, getattr(self, "since", {})
        self.since.setdefault(n, stamp(at))
        self._lock(at, "held", note="claimed", assigned={str(n): {"since": self.since[n]}}, **self.held)
        self.label(n, "cw:active")

    def beat(self, at, agent, stage, note):
        self._lock(at, "held", agent=agent, stage=stage, note=note, assigned={str(self.held["issue"]): {"since": self.since[self.held["issue"]]}}, **self.held)

    def free(self, at, note, **k):
        self._lock(at, "free", note=note, **k)

    def task(self, n, label, depends="none"):
        body = "**Goal.** Synthetic goal %d.\n**Done when** ECHO passes the exact commit.\n\n**Lead:** NEO\nDepends on: %s\nFiles: none\n" % (n, depends)
        self.issues[n] = {"number": n, "title": "Synthetic task %d" % n, "user": {"login": O.FOUNDER}, "state": "open", "closed_at": None,
                          "html_url": "https://github.com/i/%d" % n, "body": body, "labels": [{"name": "cw:task"}, {"name": label}]}

    def label(self, n, label):
        self.issues[n]["labels"] = [{"name": "cw:task"}, {"name": label}]

    def close(self, n, at):
        self.issues[n].update(state="closed", closed_at=stamp(at))

    def pull(self, n, ref, at, sha=A, merged=None):
        self.pulls[n] = {"number": n, "title": "Synthetic change %d" % n, "html_url": "https://github.com/p/%d" % n, "head": {"ref": ref, "sha": sha},
                         "state": "open" if merged is None else "closed", "draft": False, "created_at": stamp(at),
                         "merged_at": None if merged is None else stamp(merged), "user": {"login": O.FOUNDER}}

    def say(self, at, n, body, who=O.FOUNDER):
        self.comments.append({"created_at": stamp(at), "updated_at": stamp(at), "html_url": "https://github.com/c/%d" % len(self.comments),
                              "issue_url": "https://api.github.com/x/issues/%d" % n, "user": {"login": who}, "body": body})

    def work(self, at, n, agent, state, note):
        self.say(at, n, "OFFICE-WORK " + json.dumps({"agent": agent, "state": state, "note": note}))

    def step(self, name, read, objective, reason="", banner=None, told=None, says=None, **people):
        """Read the page at minute `read`. people: call -> (state word, task number[, "planned"]); whoever is not named is
        available with no task. objective: the briefing's heading. reason: a text that stands under it, or as a list all that stands
        under it. banner: a text above. told: the whole text above. says: call -> the words after the state word, in panel and briefing."""
        self.steps.append({"name": name, "read": read, "lock": copy.deepcopy(self.lock), "issues": copy.deepcopy(list(self.issues.values())),
                           "pulls": copy.deepcopy(list(self.pulls.values())), "comments": copy.deepcopy(self.comments[::-1]),
                           "expect": {"people": {c: list(people.get(c, ("available", None))) for c in CALLS}, "objective": objective, "reason": reason,
                                      "banner": banner, "told": told, "says": says or {}}})


def built(r, n=301, at=10):
    """Claimed at `at`, ten minutes later NEO builds and the pull request is open."""
    r.claim(at, n)
    r.beat(at + 10, "developer", "building", "building the change")
    r.pull(400 + n - 300, "claude/cw-task-%d" % n, at + 10)


def queued_to_next_task():
    r = Records()
    r.task(301, "cw:queued")
    r.step("queued", 7, "The next assignment is starting", "Task #301 is next.")
    r.claim(10, 301)
    r.step("claimed", 17, "Synthetic task 301", ACE=("working", 301), NEO=("waiting", 301, "planned"), ECHO=("waiting", 301, "planned"))
    r.beat(20, "developer", "building", "building the change")
    r.pull(401, "claude/cw-task-301", 20)
    r.step("built", 27, "Synthetic task 301", ACE=("waiting", 301), NEO=("working", 301), ECHO=("waiting", 301, "planned"))
    r.beat(30, "qa-engineer", "checking", "checking the commit")
    r.step("checked", 37, "Synthetic task 301", says={"NEO": " for ECHO"}, ACE=("waiting", 301), NEO=("waiting", 301), ECHO=("reviewing", 301))
    r.say(40, 401, "CW-QA FAIL " + A)
    # the newest record is ECHO's verdict: ECHO's check is over, and the repair is NEO's, whose own record is 27 minutes old
    r.step("failed check", 47, "Synthetic task 301", says={"NEO": ": building the change"}, ACE=("waiting", 301), NEO=("working", 301), ECHO=("completed", 301))
    r.beat(50, "developer", "building", "repairing")
    r.step("repaired", 57, "Synthetic task 301", ACE=("waiting", 301), NEO=("working", 301), ECHO=("waiting", 301))
    r.pull(401, "claude/cw-task-301", 20, sha=B)
    r.beat(60, "qa-engineer", "checking", "checking the repair")
    r.step("checked again", 67, "Synthetic task 301", says={"NEO": " for ECHO"}, ACE=("waiting", 301), NEO=("waiting", 301), ECHO=("reviewing", 301))
    r.say(69, 401, "CW-QA PASS " + B)
    r.free(70, "#301 review", completion={"task": 301, "by": "developer", "link": "https://github.com/p/401", "result": "review"})
    r.label(301, "cw:review")
    r.say(70, 301, "CW-RESULT review\n\nSynthetic result.")
    r.say(71, 301, "CW-NOTICE @founder this task waits for you.", BOT)
    r.task(302, "cw:queued", depends="#301")
    r.step("handed over", 77, "The next task waits", ["No queued task can start. Task #302, the first, waits for #301, which waits for you (the founder)."],
           ACE=("completed", 301), NEO=("completed", 301), ECHO=("completed", 301))
    r.pull(401, "claude/cw-task-301", 20, sha=B, merged=80)
    r.label(301, "cw:done")
    r.close(301, 80)
    r.step("merged", 87, "The next assignment is starting", "Task #302 is next.", ACE=("completed", 301), NEO=("completed", 301), ECHO=("completed", 301))
    r.claim(90, 302, run="r2")
    r.step("next task", 97, "Synthetic task 302", ACE=("working", 302), NEO=("waiting", 302, "planned"), ECHO=("waiting", 302, "planned"))
    r.free(100, "#302 done", completion={"task": 302, "by": "developer", "link": "https://github.com/i/302", "result": "done"})
    r.label(302, "cw:done")
    r.close(302, 100)
    r.step("nothing left", 107, "No eligible assignment is queued", ["Nothing is queued. No task is on hold. No decision waits for you."],
           ACE=("completed", 302), NEO=("completed", 302), ECHO=("completed", 301))
    return r


def blocked_and_replaced():
    r = Records()
    r.task(301, "cw:queued")
    built(r)
    r.step("built", 27, "Synthetic task 301", ACE=("waiting", 301), NEO=("working", 301), ECHO=("waiting", 301, "planned"))
    r.free(30, "#301 blocked")
    r.label(301, "cw:blocked")
    r.say(30, 301, "CW-RESULT blocked\n\nSynthetic block.")
    r.step("blocked", 37, "Awaiting your decision", ["Nothing is queued. No task is on hold. Waiting for your decision: task #301."],
           ACE=("available", 301), NEO=("blocked", 301))
    r.close(301, 40)
    r.say(40, 301, "CW-REPLACED by #303")
    r.task(303, "cw:queued")
    r.step("replaced", 47, "The next assignment is starting", "Task #303 is next.", ACE=("available", 301), NEO=("available", 301))
    r.claim(50, 303, run="r2")
    r.step("replacement claimed", 57, "Synthetic task 303", ACE=("working", 303), NEO=("waiting", 303, "planned"), ECHO=("waiting", 303, "planned"))
    return r


def silent_and_restarted():
    r = Records()
    r.task(301, "cw:queued")
    built(r)
    r.step("built", 27, "Synthetic task 301", ACE=("waiting", 301), NEO=("working", 301), ECHO=("waiting", 301, "planned"))
    r.step("silent for 32 minutes", 52, "Synthetic task 301", banner="Working, not confirmed lately",
           ACE=("waiting", 301), NEO=("unknown", 301), ECHO=("waiting", 301, "planned"))
    r.step("silent for 65 minutes", 85, "Synthetic task 301", told="StalledTask #301. Last sign of life 1 h 5 min ago. Recovery restarts it once, then blocks it.",
           says={"NEO": ": no sign of life"},
           ACE=("waiting", 301), NEO=("stalled", 301), ECHO=("waiting", 301, "planned"))
    r.free(90, "restart #301: no sign of life for 70 min", attempts={"301": 1}, kicks={"301": {"n": 0, "at": stamp(90)}})
    r.label(301, "cw:go")
    r.say(90, 301, "@founder recovery: no sign of life for 70 min. The task was started again.", BOT)
    r.step("restart called", 97, "Synthetic task 301", told="StartingTask #301 waits for a cloud run to take it up.",
           says={"ACE": ": the run is restarted", "NEO": ": the run is restarted"},
           ACE=("recovering", 301), NEO=("recovering", 301), ECHO=("waiting", 301, "planned"))
    r.claim(100, 301, run="r2", attempt=2)
    r.step("taken up again", 107, "Synthetic task 301", ACE=("recovering", 301), NEO=("recovering", 301), ECHO=("waiting", 301, "planned"))
    r.beat(110, "developer", "building", "building again")
    r.step("restarted", 117, "Synthetic task 301", ACE=("waiting", 301), NEO=("working", 301), ECHO=("waiting", 301, "planned"))
    return r


def run_limit_used_up_and_free():
    hours, most = O.LIM["runs"][0]
    oldest = 10 - hours * 60  # leaves the window at minute 10
    r = Records(claims=[oldest] + [-200 + 30 * k for k in range(most - 1)])
    r.task(301, "cw:queued")
    r.free(-20, "#300 done")
    r.step("limit used up", 7, "The office's share of runs is used", ["Purpose: not recorded"],
           told="Quota-limited%d runs in %d hours are used. Next start from 22 Dec 2026, 20:10 Singapore time." % (most, hours), ACE=("quota-limited", None))
    r.step("free again", 17, "The next assignment is starting", "Task #301 is next.")
    r.claim(20, 301)
    r.step("claimed", 27, "Synthetic task 301", ACE=("working", 301), NEO=("waiting", 301, "planned"), ECHO=("waiting", 301, "planned"))
    return r


def work_outside_the_queue():
    r = Records()
    r.task(301, "cw:queued")
    built(r)
    r.pull(196, "office/synthetic", 5)
    r.work(30, 196, "systems-architect", "working", "outside the queue")
    r.step("beside the task", 37, "Synthetic task 301", ACE=("waiting", 301), NEO=("working", 301), ECHO=("waiting", 301, "planned"), ORION=("working", 196))
    r.beat(60, "developer", "building", "still building")
    r.step("outside record 35 minutes old", 65, "Synthetic task 301",
           ACE=("waiting", 301), NEO=("working", 301), ECHO=("waiting", 301, "planned"), ORION=("unknown", 196))
    r.say(69, 401, "CW-QA PASS " + A)
    r.free(70, "#301 review", completion={"task": 301, "by": "developer", "link": "https://github.com/p/401", "result": "review"})
    r.label(301, "cw:review")
    r.say(70, 301, "CW-RESULT review\n\nSynthetic result.")
    r.say(70, 301, "CW-NOTICE @founder this task waits for you.", BOT)
    r.work(70, 196, "systems-architect", "testing", "outside the queue")
    r.step("only outside work", 77, "Synthetic change 196", told="Office workOutside the queue: ORION testing on #196.",
           ACE=("completed", 301), NEO=("completed", 301), ECHO=("completed", 301), ORION=("testing", 196))
    r.work(80, 196, "systems-architect", "done", "ended")
    r.step("outside work ended", 87, "Awaiting your decision", "Office pull request #196 is open and not ready, and nobody is recorded at work on it.",
           banner="nobody is recorded at work on it", ACE=("completed", 301), NEO=("completed", 301), ECHO=("completed", 301), ORION=("available", 196))
    return r


def checked(r, at, agent, n=401, verdict=None, sha=A):
    """A check by a lock record at `at`, or its verdict."""
    if verdict:
        r.say(at, n, "%s %s %s" % ("CW-QA" if agent == "qa-engineer" else "GHOST", verdict, sha))
    else:
        r.beat(at, agent, "checking", "checking the commit")


def check_ends(verdict, **neo):
    r = Records()
    r.task(301, "cw:queued")
    built(r)
    checked(r, 30, "qa-engineer")
    r.step("checking", 37, "Synthetic task 301", says={"NEO": " for ECHO"}, ACE=("waiting", 301), NEO=("waiting", 301), ECHO=("reviewing", 301))
    checked(r, 40, "qa-engineer", verdict=verdict)
    r.step("ended", 47, "Synthetic task 301", ACE=("waiting", 301), ECHO=("completed", 301), **neo)
    return r


def check_fails():
    return check_ends("FAIL", says={"NEO": ": building the change"}, NEO=("working", 301))


def check_passes():
    return check_ends("PASS", says={"NEO": " for ACE"}, NEO=("waiting", 301))


def two_checkers(first, last, says, neo):
    """ECHO begins, then GHOST. GHOST ends while ECHO is still at work."""
    r = Records()
    r.task(301, "cw:queued")
    built(r)
    checked(r, 22, "qa-engineer")
    checked(r, 24, "security-cost-auditor")
    r.step("both checking", 28, "Synthetic task 301", says={"NEO": " for GHOST"},
           ACE=("waiting", 301), NEO=("waiting", 301), ECHO=("reviewing", 301), GHOST=("reviewing", 301))
    checked(r, 30, "security-cost-auditor", verdict=first)
    r.step("GHOST ended, ECHO at work", 35, "Synthetic task 301", says={"NEO": " for ECHO"},
           ACE=("waiting", 301), NEO=("waiting", 301), ECHO=("reviewing", 301), GHOST=("completed", 301))
    checked(r, 37, "qa-engineer", verdict=last)
    r.step("both ended", 42, "Synthetic task 301", says={"NEO": says},
           ACE=("waiting", 301), NEO=(neo, 301), ECHO=("completed", 301), GHOST=("completed", 301))
    return r


def two_checkers_pass():
    return two_checkers("PASS", "PASS", " for ACE", "waiting")


def two_checkers_the_first_to_end_fails():
    return two_checkers("FAIL", "PASS", ": building the change", "working")


def two_checkers_the_last_to_end_fails():
    return two_checkers("PASS", "FAIL", ": building the change", "working")


def check_by_work_records():
    """The developer and the checker record their own work; the claim stays with ACE."""
    r = Records()
    r.task(301, "cw:queued")
    r.claim(15, 301)
    r.pull(401, "claude/cw-task-301", 18)
    r.work(20, 301, "developer", "working", "building by hand")
    r.work(22, 401, "qa-engineer", "reviewing", "checking by hand")
    people = {"ACE": ("working", 301), "ECHO": ("reviewing", 401)}
    r.step("checking", 24, "Synthetic task 301", says={"NEO": " for ECHO"}, NEO=("waiting", 301), **people)
    checked(r, 26, "qa-engineer", verdict="FAIL")
    people["ECHO"] = ("completed", 301)
    r.step("failed", 30, "Synthetic task 301", says={"NEO": ": building by hand"}, NEO=("working", 301), **people)
    r.work(31, 401, "qa-engineer", "reviewing", "checking again by hand")
    r.step("checking again", 36, "Synthetic task 301", says={"NEO": " for ECHO"}, NEO=("waiting", 301), **{**people, "ECHO": ("reviewing", 401)})
    checked(r, 38, "qa-engineer", verdict="PASS")
    r.step("passed", 43, "Synthetic task 301", says={"NEO": " for ACE"}, NEO=("waiting", 301), **people)
    return r


COURSES = {f.__name__: f for f in (queued_to_next_task, blocked_and_replaced, silent_and_restarted, run_limit_used_up_and_free, work_outside_the_queue,
                                   check_fails, check_passes, two_checkers_pass, two_checkers_the_first_to_end_fails,
                                   two_checkers_the_last_to_end_fails, check_by_work_records)}

PLAY = """
const course=JSON.parse(require('fs').readFileSync(%s));
const serve=s=>{hub.lock=()=>s.lock;hub.issues=s.issues;hub.pulls=s.pulls;hub.comments=s.comments};
const look=p=>{const out={people:{},objective:p.ids.objective.kids.map(x=>x.textContent),banner:p.text('banner'),rows:[],rest:[]};
  for(const [key,call] of course.team){const tag=p.ids.tags.kids.find(x=>x.value==='see-'+key),word=tag.kids[1].textContent,look_=tag.className;tag.onclick();
    const kids=p.ids.person.all('dl')[0].kids,pairs=[];for(let i=0;i<kids.length;i+=2)pairs.push([kids[i].textContent,kids[i+1]]);const dd=t=>pairs.find(x=>x[0]===t)[1];
    out.people[call]={tag:word,cls:look_,head:p.ids.person.all('h2')[0].textContent,status:dd('Status').kids[0].textContent,said:dd('Status').textContent,planned:dd('Status').textContent.includes(', planned'),task:dd('Task').textContent,
      also:pairs.filter(x=>x[0]==='Also').map(x=>[x[1].kids[0],x[1].all('a').map(a=>a.textContent)[0]||null])}}
  for(const li of p.ids.parts.kids){const b=li.all('b')[0];if(!b){out.rest.push(li.textContent);continue}const a=li.all('a')[0];
    out.rows.push({call:b.textContent,state:li.all('em')[0].textContent,task:a?a.textContent:null,said:li.all('span')[0].textContent,planned:li.textContent.includes(', planned')})}
  return out};
serve(course.steps[0]);const p=open(d.now,github),out=[];await p.settle();
for(const s of course.steps){serve(s);await p.pass(s.read-(p.now()-d.now)/60000);out.push(look(p))}
return out"""


@unittest.skipUnless(shutil.which("node") or os.environ.get("GITHUB_ACTIONS"), "node is not installed")
class WholeCourse(unittest.TestCase):
    ROOT, page = T.Dashboard.ROOT, T.Dashboard.page

    def play(self, course):
        records = course()
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "course.json"
            f.write_text(json.dumps({"steps": records.steps, "team": [[KEYS[c], c] for c in CALLS]}))
            seen = self.page(PLAY % json.dumps(str(f)))
        for step, view in zip(records.steps, seen):
            with self.subTest(course=course.__name__, step=step["name"]):
                self.same(step["expect"], view)

    def same(self, want, view):
        free = []
        for call, expected in want["people"].items():
            state, n, planned = (expected + [""])[:3]
            who, task = view["people"][call], "#%d" % n if n else None
            rows = [x for x in view["rows"] if x["call"] == call]
            self.assertEqual(who["tag"], state + (", planned" if planned else ""), (call, "room"))
            self.assertEqual((who["head"], who["status"], who["planned"], who["task"]), (call, state, bool(planned), task or "Not recorded"), (call, "panel"))
            if state == "available" and not n:
                self.assertEqual(rows, [], (call, "briefing"))
                free.append(call)
            else:
                self.assertTrue(rows, (call, "briefing", view["rows"]))
                self.assertEqual((rows[0]["state"], rows[0]["task"], rows[0]["planned"]), (state, task, bool(planned)), (call, "briefing"))
            self.assertEqual([[x["state"], x["task"]] for x in rows[1:]], who["also"], (call, "further rows"))
        line = [x for x in view["rest"] if x.endswith("no assignment recorded.")]
        self.assertEqual([c for c in CALLS if line and c in line[0].split(" available")[0].split(" is ")[0]], free, ("briefing's line of the free", line))
        self.assertEqual(view["objective"][0], want["objective"], view["objective"])
        if isinstance(want["reason"], list):
            self.assertEqual(view["objective"][1:], want["reason"])
        else:
            self.assertIn(want["reason"], " ".join(view["objective"][1:]), view["objective"])
        if want["told"]:
            self.assertEqual(view["banner"], want["told"])
        for call, words in want["says"].items():
            row = next(x for x in view["rows"] if x["call"] == call)
            for where, said in (("panel", view["people"][call]["said"]), ("briefing", row["said"])):
                self.assertTrue(said.startswith(row["state"] + words), (call, where, said))
        if want["banner"]:
            self.assertIn(want["banner"], view["banner"])

    def test_queued_claimed_built_checked_failed_repaired_handed_over_merged_next(self):
        self.play(queued_to_next_task)

    def test_blocked_and_replaced(self):
        self.play(blocked_and_replaced)

    def test_silent_until_stalled_then_restarted(self):
        self.play(silent_and_restarted)

    def test_run_limit_used_up_and_free_again(self):
        self.play(run_limit_used_up_and_free)

    def test_work_outside_the_queue_beside_a_task(self):
        self.play(work_outside_the_queue)

    def test_a_failed_check_leaves_the_developers_own_record(self):
        self.play(check_fails)

    def test_a_passed_check_leaves_the_developer_waiting_for_the_lead(self):
        self.play(check_passes)

    def test_two_checkers_the_developer_waits_for_the_one_still_at_work(self):
        self.play(two_checkers_pass)

    def test_two_checkers_and_a_fail_of_the_first_to_end(self):
        self.play(two_checkers_the_first_to_end_fails)

    def test_two_checkers_and_a_fail_of_the_last_to_end(self):
        self.play(two_checkers_the_last_to_end_fails)

    def test_a_check_recorded_as_work_outside_the_claim(self):
        self.play(check_by_work_records)


if __name__ == "__main__":
    unittest.main()
