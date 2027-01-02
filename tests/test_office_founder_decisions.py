"""Issue #299, acceptance #199 G8: the office page asks the founder for exactly the decisions that are the founder's.

SYNTHETIC DATA ONLY: every task, pull request, commit and comment below is made up. The real office/board/page.js runs in office/page_stub.js against
these records. No browser, no network, no cost. Only temporary files of this test are written and removed.

Criteria, fixed in the issue before the run: TABLE names each kind of waiting work. For each, at the moment it arises and 59, 61 and 200 minutes later,
the list under "Needs your attention", its count, the heading of the briefing and the step told to the founder are as written here by hand, from
docs/office/CHARTER.md ("Merging"), docs/office/DESIGN.md ("Needs your attention") and issue #287. Class Changed alters one rule in a copy of the page
and expects the named rows to fail.

Held elsewhere and not written again:
  test_office_place_shown.py   a merge place to the second, and everything that makes a place count for nothing (author, edit, commit, draft, base)
  test_office_same_state.py    room and briefing say the same of each person
  office/test_office.py        test_the_founder_is_asked_only_when_it_is_the_founders_turn (ECHO's passes and fails on an office pull request),
                               test_a_refusal_for_a_missing_permission_needs_your_attention, test_an_empty_queue_says_what_is_held_and_what_waits_for_you,
                               test_the_founder_is_asked_only_when_the_office_cannot_merge (the notice of GitHub's account)
  test_office_independence.py  a blocked task asks for no label
"""
import datetime as dt
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

OFFICE = Path(__file__).resolve().parent.parent / "office"
CFG = json.loads((OFFICE / "office.json").read_text(encoding="utf-8"))
ME, BOT = CFG["founder"], "github-actions[bot]"
T0 = dt.datetime(2027, 1, 15, 4, 0, tzinfo=dt.timezone.utc)  # the moment at which the waiting work arises
MOMENTS = (0, 59, 61, 200)  # minutes after it
SHA = "c" * 40


def z(minutes):
    return (T0 + dt.timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------- made-up records ----------
def said(n, at, body, who=ME):
    return {"body": body, "user": {"login": who}, "created_at": z(at), "updated_at": z(at), "html_url": "https://github.com/c/%d" % n,
            "issue_url": "https://api.github.com/x/issues/%d" % n}


def task(n, *labels, files="cw/web/app.js", state="open"):
    return {"number": n, "title": "Task %d" % n, "user": {"login": ME}, "state": state, "html_url": "https://github.com/i/%d" % n,
            "closed_at": None if state == "open" else z(-1), "updated_at": z(0), "labels": [{"name": x} for x in ("cw:task",) + labels],
            "body": "**Goal.** g\n\n**Lead:** NEO\nDepends on: none\nFiles: %s\n" % files}


def pull(n, ref, title="p"):
    return {"number": n, "title": title, "body": "", "user": {"login": ME}, "state": "open", "draft": False, "created_at": z(-60), "merged_at": None,
            "html_url": "https://github.com/p/%d" % n, "head": {"ref": ref, "sha": SHA}}


def world(issues=(), pulls=(), comments=(), claim=None, runs=()):
    claim = claim or {"state": "free", "at": z(-10)}
    return {"lock": [{"sha": "1", "html_url": "https://github.com/lock/1", "commit": {"message": json.dumps(claim)}}], "issues": list(issues),
            "pulls": list(pulls), "comments": sorted(comments, key=lambda c: c["created_at"], reverse=True), "runs": list(runs)}


ECHO = said(40, -8, "CW-QA PASS " + SHA)
GHOST = said(40, -7, "GHOST PASS " + SHA)
RESULT = said(4, 0, "CW-RESULT review\n\nResult 4.")
NOTICE = said(4, 0, "CW-NOTICE @x this task waits for your decision. The result is in the comment above.", BOT)
APPROVAL = said(40, 0, "CW-APPROVE " + SHA)  # the moment from which the two rows after it count


def gate(tier, at=-6):
    then = {"B": "(tier B: this one comment is enough, GitHub then merges by itself)", "C": "(tier C: you merge it after the comment)"}[tier]
    return said(40, at, "CW-GATE %s\n\nneeds the founder: comment CW-APPROVE %s %s" % (SHA, SHA[:12], then), BOT)


def place(free_at, at=0):
    return said(40, at, "CW-PLACE %s %s" % (SHA, z(free_at)), BOT)


def finished(*comments):
    """Task #4 handed over for review with its open pull request #40."""
    return world([task(4, "cw:review")], [pull(40, "claude/cw-task-4")], comments)


def approved(tier):
    """Handed over 30 minutes before the founder's approval: both verdicts, the gate's request, the result, GitHub's notice, then the approval."""
    return finished(said(40, -50, ECHO["body"]), said(40, -49, GHOST["body"]), gate(tier, -45), said(4, -30, RESULT["body"]),
                    said(4, -29, NOTICE["body"], BOT), APPROVAL)


def office_pull(*comments):
    return world(pulls=[pull(196, "office/x", "Office: a change")], comments=comments)


# ---------- expected values, written by hand ----------
NONE = "No eligible assignment is queued"
YOURS = "Awaiting your decision"
ONE_COMMENT = "Read it, then comment on the pull request: CW-APPROVE %s. GitHub then merges it." % SHA
MERGE_YOURSELF = "Read it, then comment on the pull request: CW-APPROVE %s. When cw-gate is green, choose Squash and merge." % SHA
# After the approval no wording is fixed. The step must say something and must not ask for the approval again; for tier C it must tell the founder to merge.
SAYS_NEXT = "(a step that says what happens next, without asking for the approval again)"
SAYS_MERGE = "Squash and merge"


def asks(title, url, *paragraphs, heading=YOURS):
    return {"list": [[title, list(paragraphs), url]], "count": "1 matter", "heading": heading}


def nothing(heading=NONE):
    return {"list": [], "count": "Nothing", "heading": heading}


def review(step, heading=YOURS):
    return asks("Task #4 waits for your decision: Task 4 (pull request #40)", "https://github.com/p/40", "Result 4.", step, heading=heading)


def at(first, second=None, third=None, fourth=None):
    """The four moments; one left out is as the one before it."""
    out = [first]
    for x in (second, third, fourth):
        out.append(x or out[-1])
    return out


OFFICE_PULL = asks("Office pull request #196 passed ECHO's check and waits for your decision: Office: a change", "https://github.com/p/196", MERGE_YOURSELF)
GRANT = asks("Task #4 cannot start without your permission for files: Task 4", "https://github.com/i/4",
             "Files to open in office/grants.json on main: office/board/page.js.", heading="The next task waits")
OFF = asks("The office is switched off.", None, "Nothing starts until CW_OFFICE is on again (GitHub, Settings, Variables).", heading="The office is switched off")

# kind of waiting work -> (records, what the founder is shown at 0, 59, 61 and 200 minutes)
TABLE = {
    # the gate merges it by itself; the founder is told only if it is still open 60 minutes after the result, or after its place opened
    "tier A, waits for a merge place that opens at 120 min": (finished(ECHO, GHOST, RESULT, place(120)), at(nothing(), nothing(), nothing(), review(MERGE_YOURSELF))),
    "tier A, waits for a merge place that opens at 300 min": (finished(ECHO, GHOST, RESULT, place(300)), at(nothing())),
    "tier A, waits for the tests": (finished(ECHO, GHOST, RESULT), at(nothing(), nothing(), review(MERGE_YOURSELF))),
    "tier A, waits for a verdict": (finished(RESULT), at(nothing(), nothing(), review(MERGE_YOURSELF))),
    # consequential: the founder's from the gate's request on, whether or not the checks have passed
    "tier B, both passes": (finished(ECHO, GHOST, gate("B"), RESULT, NOTICE), at(review(ONE_COMMENT))),
    "tier B, without GHOST's pass": (finished(ECHO, gate("B"), RESULT, NOTICE), at(review(ONE_COMMENT))),
    "tier B, without ECHO's pass": (finished(GHOST, gate("B"), RESULT, NOTICE), at(review(ONE_COMMENT))),
    "tier B, with neither pass": (finished(gate("B"), RESULT, NOTICE), at(review(ONE_COMMENT))),
    "tier C, both passes": (finished(ECHO, GHOST, gate("C"), RESULT, NOTICE), at(review(MERGE_YOURSELF))),
    "tier C, without GHOST's pass": (finished(ECHO, gate("C"), RESULT, NOTICE), at(review(MERGE_YOURSELF))),
    "tier C, without ECHO's pass": (finished(GHOST, gate("C"), RESULT, NOTICE), at(review(MERGE_YOURSELF))),
    "tier C, with neither pass": (finished(gate("C"), RESULT, NOTICE), at(review(MERGE_YOURSELF))),
    # Here the minutes count from the approval. Tier B: GitHub merges after that one comment; the founder's again only if it is still open 60 minutes
    # after it. Tier C: the founder merges.
    "tier B, after the approval": (approved("B"), at(nothing(), nothing(), review(SAYS_NEXT))),
    "tier C, after the approval": (approved("C"), at(review(SAYS_MERGE))),
    "a failed check after the hand-over": (finished(said(40, -6, "CW-QA FAIL " + SHA), RESULT, NOTICE, place(300, -5)), at(review(MERGE_YOURSELF))),
    # the office repairs these itself
    "a failed check while the task is built": (world([task(4, "cw:active")], [pull(40, "claude/cw-task-4")], [said(40, 0, "CW-QA FAIL " + SHA)],
                                                     claim={"state": "held", "issue": 4, "run": "r", "agent": "developer", "note": "building", "at": z(0)}), at(nothing("Task 4"))),
    "blocked, no successor": (world([task(4, "cw:blocked")], comments=[said(4, 0, "CW-RESULT blocked\n\nIt failed twice."), said(4, 0, "CW-NOTICE @x this task is blocked.", BOT)]),
                              at(asks("Task #4 is blocked: Task 4", "https://github.com/i/4", "It failed twice.", "To go on: answer on the task; ACE then replaces it. To end it: close the task."))),
    "blocked, replaced by a successor": (world([task(4, "cw:blocked", state="closed"), task(5, "cw:queued")], comments=[said(4, 0, "CW-REPLACED by #5")]),
                                         at(nothing("The next assignment is starting"))),
    "held": (world([task(4, "cw:held")]), at(nothing())),
    "a task that needs a permission for files": (world([task(4, "cw:queued", files="office/board/page.js")], comments=[said(4, 0, "CW-REFUSED grant\n\n@x this task is not started.", BOT)]), at(GRANT)),
    "an office pull request that passed its check": (office_pull(said(196, 0, "CW-QA PASS " + SHA)), at(OFFICE_PULL)),
    "an office pull request not yet checked": (office_pull(), at(nothing())),
    "an office pull request that failed its check": (office_pull(said(196, 0, "CW-QA FAIL " + SHA)), at(nothing())),
    "the office is switched off": (world(runs=[{"event": "schedule", "conclusion": "skipped", "updated_at": z(0)}]), at(OFF)),
}

# ---------- the built page ----------
DRIVE = """const fs=require('fs'),open=require(process.argv[1]),d=JSON.parse(fs.readFileSync(0));
const see=async(w,now)=>{const github=url=>url.startsWith('https://raw.')?{body:d.cfg}:url.includes('/commits?')?{body:w.lock}:url.includes('/issues/comments?')?{body:w.comments}
    :url.includes('/issues?')?{body:w.issues}:url.includes('/pulls?')?{body:w.pulls}:{body:{workflow_runs:w.runs}};
  const p=open(now,github);await p.settle();
  const items=p.ids.attention.kids.filter(li=>li.kids[0].tag==='b').map(li=>{const rest=li.kids.slice(1),a=rest.flatMap(x=>x.all('a'));
    return[li.kids[0].textContent,rest.filter(x=>!x.all('a').length).map(x=>x.textContent),a.length?a[0].href:null]});
  const h=p.ids.objective.all('h3')[0];
  return{list:items,count:p.text('count'),heading:h?h.textContent:p.text('banner')}};
(async()=>{const out={};for(const[name,w]of Object.entries(d.worlds)){out[name]=[];for(const now of d.times)out[name].push(await see(w,now))}console.log(JSON.stringify(out))})()
  .catch(e=>{console.error(e);process.exit(1)});"""


def build(changes=()):
    """What a copy of the page shows for every row at every moment. changes: (file under office/, old text, new text), each found exactly once."""
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp) / "office"
        shutil.copytree(OFFICE, d, ignore=shutil.ignore_patterns("__pycache__", "ledger.json", "ledger-older.json"))
        for name, old, new in changes:
            text = (d / name).read_text(encoding="utf-8")
            if text.count(old) != 1:
                raise LookupError("%s holds %d times, not once: %s" % (name, text.count(old), old))
            (d / name).write_text(text.replace(old, new), encoding="utf-8")
        data = {"cfg": CFG, "worlds": {k: v[0] for k, v in TABLE.items()}, "times": [int((T0 + dt.timedelta(minutes=m)).timestamp() * 1000) for m in MOMENTS]}
        r = subprocess.run(["node", "-e", DRIVE, str(d / "page_stub.js")], input=json.dumps(data), capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError(r.stderr)
        return json.loads(r.stdout)


def differs(want, got):
    """The names of what is not as expected at one moment."""
    out = [k for k in ("count", "heading") if want[k] != got[k]]
    listed, shown = want["list"], got["list"]
    if [(t, u) for t, _, u in listed] != [(t, u) for t, _, u in shown]:
        return out + ["list"]
    for (_, a, _), (_, b, _) in zip(listed, shown):
        if a[-1] in (SAYS_NEXT, SAYS_MERGE):  # what stands before the step is as written; the step itself is held by what it says
            before, step = b[:len(a) - 1], " ".join(b[len(a) - 1:]).strip()
            if before != a[:-1] or not step or any("CW-APPROVE" in p for p in b) or a[-1] == SAYS_MERGE and SAYS_MERGE not in step:
                out.append("step")
        elif a != b:
            out.append("step")
    return out


def wrong(shown):
    """{(row, minutes, what is wrong)} over the whole table."""
    return {(name, m, what) for name, (_, want) in TABLE.items() for m, w, g in zip(MOMENTS, want, shown[name]) for what in differs(w, g)}


NODE = unittest.skipUnless(shutil.which("node") or os.environ.get("GITHUB_ACTIONS"), "node is not installed")


@NODE
class Decisions(unittest.TestCase):
    def test_the_table(self):
        shown = build()
        for name, (_, want) in TABLE.items():
            for m, w, g in zip(MOMENTS, want, shown[name]):
                with self.subTest(name, minutes=m):
                    self.assertEqual(differs(w, g), [], "\nexpected %s\nshown    %s" % (w, g))


class AfterTheApproval(unittest.TestCase):
    def test_an_empty_step_or_a_second_request_fails(self):
        """The comparison itself, for the two rows whose wording is not fixed. No page is run."""
        for row, moment, must_merge in (("tier B, after the approval", 2, False), ("tier C, after the approval", 0, True)):
            want = TABLE[row][1][moment]
            title, _, url = want["list"][0]
            shows = lambda *steps: differs(want, {**want, "list": [[title, ["Result 4.", *steps], url]]})
            for name, steps in [("no step", []), ("an empty step", [""]), ("a blank step", ["  "]), ("the approval again", [ONE_COMMENT]),
                                ("the approval again, then merge", [MERGE_YOURSELF])]:
                with self.subTest(row, steps=name):
                    self.assertEqual(shows(*steps), ["step"])
            with self.subTest(row, steps="without the merge"):
                self.assertEqual(shows("The office looks at it again."), ["step"] if must_merge else [])
            with self.subTest(row, steps="says to merge"):
                self.assertEqual(shows("When cw-gate is green, choose Squash and merge."), [])


# The whole choice of the step, so that a repair may keep it beside new sentences of its own that use the same words.
STEP = (r'''(/\(tier B:/.test((d.comments.find(c => c.bot && c.body.startsWith("CW-GATE " + p.sha)) || {}).body) ? ". GitHub then merges it." '''
        r''': ". When cw-gate is green, choose Squash and merge.")''')
B_ROWS = [r for r in TABLE if r.startswith("tier B, ") and "approval" not in r]
C_ROWS = [r for r in TABLE if r.startswith("tier C, ") and "approval" not in r]
A_PLACE, B_PLACE, TESTS, VERDICT = list(TABLE)[:4]
# (rule changed in the copy, file, old text, new text, rows that must then fail)
MUTATIONS = [
    ("a merge place counts for nothing", "board/model.js", 'if (!parsed(t) || mins(now, t) >= LAST) return "";', 'return "";', [A_PLACE, B_PLACE]),
    ("a place stays good for six hours", "board/model.js", "mins(now, t) >= LAST) return", "mins(now, t) >= 6 * LAST) return", [A_PLACE]),
    ("no hour of grace after the result", "board/model.js", "!result || mins(now, result.at) >= LAST ||", "!result || mins(now, result.at) >= 0 ||", [TESTS, VERDICT]),
    ("two hours of grace after the result", "board/model.js", "!result || mins(now, result.at) >= LAST ||", "!result || mins(now, result.at) >= 2 * LAST ||", [TESTS, VERDICT]),
    ("GitHub's notice counts for nothing", "board/model.js", "own.some(c => c.bot && /^CW-NOTICE", "own.some(c => false && /^CW-NOTICE", B_ROWS + C_ROWS),
    ("tier B is told as tier C", "board/model.js", STEP, STEP.replace("tier B:", "tier X:"), B_ROWS),
    ("the step of tier C", "board/model.js", STEP, STEP.replace("When cw-gate is green, choose Squash and merge.", "Merge it."), C_ROWS),
    ("no finished task is ever listed", "board/model.js", "...o.review.filter(i => asked(i, d, o.now))", "...[]",
     ["tier B, after the approval", "tier C, after the approval"]),
    ("a failed check does not stop a place", "board/model.js", 'stop(c)) ? "" : t;', "stop(c)) ? t : t;", ["a failed check after the hand-over"]),
    ("a task being built is listed", "board/model.js", "...o.review.filter(", "...[...o.review, ...o.active].filter(", ["a failed check while the task is built"]),
    ("a blocked task is not listed", "board/model.js", "...o.blocked.map(", "...[].map(", ["blocked, no successor"]),
    ("a closed blocked task stays listed", "board/model.js", "const has = (i, label) => i.open && ", "const has = (i, label) => ", ["blocked, replaced by a successor"]),
    ("a held task is listed", "board/model.js", "...o.blocked.map(", '...d.issues.filter(i => has(i, "cw:held")).map(', ["held"]),
    ("a missing permission is not listed", "board/model.js", "no && no.grant);", "false);", ["a task that needs a permission for files"]),
    ("an office pull request is listed without a pass", "board/model.js", "return !!own && !failed && ", "return ",
     ["an office pull request not yet checked", "an office pull request that failed its check"]),
    ("no office pull request is listed", "board/model.js", '...d.pulls.filter(p => p.open && !p.draft && p.ref.startsWith("office/") && ready(p, d, o.now)).map(p => item(',
     '...[].map(p => item(', ["an office pull request that passed its check"]),
    ("the switch is not named", "board/model.js", "...(o.off ? [", "...(false ? [", ["the office is switched off"]),
]


@NODE
class Changed(unittest.TestCase):
    def test_every_row_has_a_change_that_it_catches(self):
        self.assertEqual(set(TABLE) - {row for m in MUTATIONS for row in m[4]}, set())

    def test_each_change_fails_its_rows(self):
        before = wrong(build())
        for name, file, old, new, rows in MUTATIONS:
            with self.subTest(name):
                new_faults = wrong(build([(file, old, new)])) - before
                self.assertEqual(set(rows) - {f[0] for f in new_faults}, set())


if __name__ == "__main__":
    unittest.main()
