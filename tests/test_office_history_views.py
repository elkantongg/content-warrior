"""The whole Work history of the built office page: daily, weekly, monthly, and what every entry answers (issue #292; acceptance #199, G7).

SYNTHETIC DATA ONLY: every task, pull request, commit, comment and claim below is made up. No live observation, no network, no cost.
The page is built as .github/workflows/cw-board.yml builds it: a copy of office/, office/ledger.js run on it (GitHub replaced by the made-up lists),
then the real page.js in office/page_stub.js with the two published files. The page itself is given only the newest items, so that the rest of the
history comes from the ledger, and the button for the older entries is pressed. Class Changed alters one thing in a copy and expects the check to fail.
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
WEB = "https://github.com/%s/" % CFG["repo"]
NOW = "2027-01-15T12:00:00Z"
SPANS = ("day", "week", "month")

# Times are written in Singapore and converted here, so that the titles expected below are not computed by the same rule as the page's.
SINGAPORE = dt.timezone(dt.timedelta(hours=8))


def utc(local):
    return dt.datetime.fromisoformat(local).replace(tzinfo=SINGAPORE).astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def before(stamp, minutes):
    return (dt.datetime.fromisoformat(stamp.replace("Z", "+00:00")) - dt.timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha(n):
    return ("%04d" % n) * 10


def issue_url(n):
    return WEB + "issues/%d" % n


def pull_url(n):
    return WEB + "pull/%d" % n


FILLERS = list(range(300, 340))  # 40 newer entries with long reasons: they push the others out of the first published file

# number -> time of closing in Singapore. The numbers are deliberately not in the order of time.
CLOSED = {101: "2026-12-13T23:59", 108: "2026-12-14T00:00", 102: "2026-11-30T23:59", 109: "2026-12-01T00:00",
          103: "2026-12-31T23:59", 107: "2027-01-01T00:00", 104: "2027-01-01T09:00", 105: "2027-01-06T09:00", 106: "2027-01-06T09:01",
          **{n: "2027-01-06T10:%02d" % (n - 300) for n in FILLERS}}
OFFICE_PULL, OFFICE_PULL_AT = 110, "2027-01-04T10:00"  # an office change without a task: its own entry, at its merge
TIMES = {**CLOSED, OFFICE_PULL: OFFICE_PULL_AT}

F = FILLERS[::-1]
# The three views, written by hand: (title, entries newest first), newest group first.
VIEWS = {
    "day": [("6 January 2027", F + [106, 105]), ("4 January 2027", [110]), ("1 January 2027", [104, 107]), ("31 December 2026", [103]),
            ("14 December 2026", [108]), ("13 December 2026", [101]), ("1 December 2026", [109]), ("30 November 2026", [102])],
    "week": [("Week of 4 January 2027", F + [106, 105, 110]), ("Week of 28 December 2026", [104, 107, 103]), ("Week of 14 December 2026", [108]),
             ("Week of 7 December 2026", [101]), ("Week of 30 November 2026", [109, 102])],
    "month": [("January 2027", F + [106, 105, 110, 104, 107]), ("December 2026", [103, 108, 101, 109]), ("November 2026", [102])],
}
# number -> the time as written beside the entry: in the daily view, and in the other two.
SHOWN = {101: ("11:59 PM", "13 Dec"), 108: ("12:00 AM", "14 Dec"), 102: ("11:59 PM", "30 Nov"), 109: ("12:00 AM", "1 Dec"),
         103: ("11:59 PM", "31 Dec"), 107: ("12:00 AM", "1 Jan"), 104: ("9:00 AM", "1 Jan"), 105: ("9:00 AM", "6 Jan"),
         106: ("9:01 AM", "6 Jan"), 110: ("10:00 AM", "4 Jan"), **{n: ("10:%02d AM" % (n - 300), "6 Jan") for n in FILLERS}}

BODIES = {101: "**For.** synthetic reason of 101.", 102: "Why: synthetic reason of 102.", 103: "**Goal.** synthetic goal of 103.",
          104: "No line of this synthetic task says what it is for.", 105: "**For.** synthetic reason of 105.", 106: "**For.** synthetic reason of 106.",
          107: "**For.** synthetic reason of 107.", 108: "", 109: "**For.** synthetic reason of 109.",
          **{n: "**For.** synthetic filler %d %s" % (n, "x" * 220) for n in FILLERS}}
BEGINS = "This synthetic office change has an opening line and no stated purpose."
WHY = {101: "synthetic reason of 101.", 102: "synthetic reason of 102.", 103: "synthetic goal of 103.", 104: "What for: not recorded.",
       105: "synthetic reason of 105.", 106: "synthetic reason of 106.", 107: "synthetic reason of 107.", 108: "What for: not recorded.",
       109: "synthetic reason of 109.", 110: "What for: not recorded. Its text begins: “%s”" % BEGINS,
       **{n: BODIES[n][len("**For.** "):] for n in FILLERS}}

# number -> its merged pull requests. 107 has a second one, an office change that names it as its objective.
PULLS = {n: [n + 100] for n in CLOSED if n < 300}
PULLS.update({n: [n + 100] for n in FILLERS})
PULLS[107] = [207, 217]
PULLS[OFFICE_PULL] = [OFFICE_PULL]

NOBODY = "Who: not recorded"
# Who has a record for that task. 105 has only GHOST's verdict, 106 only the claim's record that NEO delivered it.
WHO = {101: "NEO", 102: "ECHO", 103: "ECHO · LUNA", 107: "ACE · NEO", 104: NOBODY, 108: NOBODY, 109: NOBODY, 110: "PULSE",
       **{n: NOBODY for n in FILLERS}}
WHO_GHOST, WHO_DELIVERY = {105: "GHOST"}, {106: "NEO"}


def world():
    """Made-up records in GitHub's own shapes: every list newest first."""
    me = {"login": CFG["founder"]}

    def issue(n, body, closed, *labels, state="closed"):
        return {"number": n, "title": "Synthetic task %d" % n, "body": body, "user": me, "state": state, "closed_at": closed,
                "updated_at": closed or NOW, "html_url": issue_url(n), "labels": [{"name": x} for x in ("cw:task",) + labels]}

    def pull(n, ref, merged, body="", title=""):
        return {"number": n, "title": title or "Synthetic pull %d" % n, "body": body, "user": me, "state": "closed", "draft": False,
                "created_at": before(merged or NOW, 30), "merged_at": merged, "html_url": pull_url(n), "head": {"ref": ref, "sha": sha(n)}}

    issues = [issue(n, BODIES[n], utc(t), "cw:done") for n, t in CLOSED.items()]
    issues += [issue(111, "**For.** given up.", utc("2027-01-02T10:00")), issue(112, "**For.** still open.", None, "cw:active", state="open")]
    pulls = [pull(k, "claude/cw-task-%d" % n, before(utc(CLOSED[n]), 5)) for n in CLOSED for k in PULLS[n][:1]]
    pulls += [pull(217, "office/second", before(utc(CLOSED[107]), 2), "Objective: #107"),
              pull(110, "office/tidy", utc(OFFICE_PULL_AT), BEGINS, "Office: tidy the synthetic shelves"),
              pull(251, "claude/cw-task-101", None)]  # closed without a merge: no evidence of anything done

    def comment(k, n, body, login=CFG["founder"]):
        at = before(utc(TIMES.get(n, TIMES.get(n - 100))), 20)
        return {"body": body, "user": {"login": login}, "created_at": at, "updated_at": at, "html_url": WEB + "issues/%d#issuecomment-%d" % (n, k),
                "issue_url": "https://api.github.com/repos/%s/issues/%d" % (CFG["repo"], n)}

    def work(agent):
        return "OFFICE-WORK " + json.dumps({"agent": agent, "state": "done", "note": "synthetic"})

    comments = [comment(1, 202, work("qa-engineer")), comment(2, 103, "CW-REPORT LUNA synthetic"), comment(3, 203, "CW-QA PASS " + sha(203)),
                comment(4, 104, "CW-REPORT NOVA written by a stranger", "stranger"), comment(5, 104, "CW-REPORT NOVA written by the bot", "github-actions[bot]"),
                comment(6, 107, work("developer")), comment(7, 110, work("operations")), comment(8, 205, "GHOST PASS " + sha(205))]

    def claim(at, **k):
        return {"state": "free", "at": at, **k}

    def held(n, agent, at):
        return claim(at, state="held", issue=n, agent=agent, run="synthetic", note="building")

    delivered = {"by": "developer", "task": 106, "link": pull_url(206), "recorded_by": "project-lead", "result": "done"}
    states = [claim(before(NOW, 1), note="#339 done"),
              claim(before(utc(CLOSED[106]), 3), note="#106 done", completion=delivered),
              held(107, "project-lead", before(utc(CLOSED[107]), 10)),
              held(101, "developer", before(utc(CLOSED[101]), 10))]
    lock = [{"sha": str(k), "html_url": WEB + "commit/lock%d" % k, "commit": {"message": json.dumps(s)}} for k, s in enumerate(states)]
    newest = lambda rows, key: sorted(rows, key=lambda x: x[key], reverse=True)
    return {"lock": lock, "issues": newest(issues, "updated_at"), "pulls": newest(pulls, "created_at"), "comments": newest(comments, "created_at")}


# GitHub for office/ledger.js, preloaded with `node -r`.
ANSWER = """const w=JSON.parse(require('fs').readFileSync(__dirname+'/world.json'));
globalThis.fetch=async a=>{const p=+/&page=(\\d+)/.exec(a)[1],all=a.includes('/commits?')?w.lock:a.includes('/issues/comments?')?w.comments:a.includes('/issues?')?w.issues:w.pulls;
  return{ok:true,json:async()=>all.slice(p*100-100,p*100)}};"""

# The published page: reads the two files beside it, presses the button for the older entries, and reads back all three views.
DRIVE = """const fs=require('fs'),dir=__dirname,open=require(dir+'/page_stub.js'),d=JSON.parse(fs.readFileSync(0)),w=JSON.parse(fs.readFileSync(dir+'/world.json'));
const file=f=>JSON.parse(fs.readFileSync(dir+'/board/'+f));
const kept={ledger:file('ledger.json'),older:file('ledger-older.json')},recent=new Set(d.recent);
const github=url=>url.startsWith('https://raw.')?{body:d.cfg}:url.includes('/commits?')?{body:w.lock.slice(0,1)}:url.includes('/issues/comments?')?{body:[]}
  :url.includes('/issues?')?{body:w.issues.filter(i=>recent.has(i.number))}:url.includes('/pulls?')?{body:w.pulls.filter(p=>recent.has(p.number-100))}:{body:{workflow_runs:[]}};
const entry=li=>{const [head,why,who,proof]=li.kids,[what,time]=head.kids,p=proof.kids[1];
  return{what:what.textContent,at:time.dateTime,time:time.textContent,why:why.textContent,who:who.textContent,links:p.all('a').map(a=>[a.textContent,a.href]),proof:p.textContent}};
const group=g=>({tag:g.tag,open:!!g.open,title:g.kids[0].textContent,entries:g.kids[1].kids.map(entry)});
(async()=>{const p=open(Date.parse(d.now),github,kept);await p.settle();const button=p.ids.ledger.all('button')[0];if(button){button.onclick();await p.settle()}
  const out={older:kept.older.entries.map(e=>e.n),views:{}};
  for(const [k,s] of ['day','week','month'].entries()){p.ids.spans.all('button')[k].onclick();await p.settle();out.views[s]=p.ids.history.kids.map(group)}
  console.log(JSON.stringify(out))})().catch(e=>{console.error(e);process.exit(1)});"""


def build(changes=()):
    """The three views of the page built from a copy of office/. changes: (file, old text, new text), each to be found in the file."""
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp) / "office"
        shutil.copytree(OFFICE, d, ignore=shutil.ignore_patterns("__pycache__", "ledger.json", "ledger-older.json"))
        for name, old, new in changes:
            text = (d / name).read_text(encoding="utf-8")
            if old not in text:
                raise LookupError("%s no longer holds: %s" % (name, old))
            (d / name).write_text(text.replace(old, new), encoding="utf-8")
        (d / "world.json").write_text(json.dumps(world()))
        (d / "answer.js").write_text(ANSWER)
        (d / "drive.js").write_text(DRIVE)
        subprocess.run(["node", "-r", str(d / "answer.js"), str(d / "ledger.js")], check=True, capture_output=True, text=True)
        data = {"now": NOW, "cfg": CFG, "recent": FILLERS[-5:] + [104, 107]}
        r = subprocess.run(["node", str(d / "drive.js")], input=json.dumps(data), check=True, capture_output=True, text=True)
        return json.loads(r.stdout)


def number(e):
    return int(e["links"][0][0][1:]) if e["links"] and e["links"][0][0].startswith("#") else None


def entries(view):
    return [e for g in view for e in g["entries"]]


def each(t, page):
    """(view name, number, entry) of every entry of every view; the daily view is never empty."""
    for s in SPANS:
        found = entries(page["views"][s])
        t.assertTrue(found, s)
        for e in found:
            yield s, number(e), e


def check_places(t, page, span):
    view = page["views"][span]
    t.assertEqual([(g["title"], [number(e) for e in g["entries"]]) for g in view],
                  [("%s (%d)" % (title, len(ns)) if k else title, ns) for k, (title, ns) in enumerate(VIEWS[span])])


def check_day(t, page):
    check_places(t, page, "day")


def check_week(t, page):
    check_places(t, page, "week")


def check_month(t, page):
    check_places(t, page, "month")


def check_once(t, page):
    for s in SPANS:
        t.assertEqual(sorted(number(e) for e in entries(page["views"][s])), sorted(TIMES), s)


def check_newest_first(t, page):
    for s in SPANS:
        times = [e["at"] for e in entries(page["views"][s])]
        t.assertEqual(times, sorted(times, reverse=True), s)


def check_folded(t, page):
    for s in SPANS:
        t.assertEqual([(g["tag"], g["open"]) for g in page["views"][s]], [("section", False)] + [("details", False)] * (len(page["views"][s]) - 1), s)


def check_what(t, page):
    for s, n, e in each(t, page):
        want = "Tidy the synthetic shelves" if n == OFFICE_PULL else "Synthetic task %d" % n
        t.assertEqual(e["what"], want, (s, n))


def check_why(t, page):
    for s, n, e in each(t, page):
        t.assertEqual(e["why"], WHY[n], (s, n))


def check_who(t, page, want=WHO):
    seen = set()
    for s, n, e in each(t, page):
        if n in want:
            seen.add((s, n))
            t.assertEqual(e["who"], want[n], (s, n))
    t.assertEqual(len(seen), len(SPANS) * len(want))


def check_who_ghost(t, page):
    check_who(t, page, WHO_GHOST)


def check_who_delivery(t, page):
    check_who(t, page, WHO_DELIVERY)


def check_older(t, page):
    """Published apart from the first file, and shown."""
    apart = {101, 102, 103, 105, 106, 108, 109, 110}
    t.assertLessEqual(apart, set(page["older"]))
    for s in SPANS:
        t.assertLessEqual(apart, {number(e) for e in entries(page["views"][s])}, s)


def check_when(t, page):
    for s, n, e in each(t, page):
        t.assertEqual(e["at"], utc(TIMES[n]), (s, n))
        clock, day = SHOWN[n]
        t.assertEqual(e["time"].replace("\u202f", " "), clock if s == "day" else day + ", " + clock, (s, n))


def check_links(t, page):
    """The issue and the pull requests of that task, and no link to another task's."""
    for s, n, e in each(t, page):
        head = ["#%d" % n, pull_url(n) if n == OFFICE_PULL else issue_url(n)]
        want = [head] + sorted(["pull request #%d" % k, pull_url(k)] for k in PULLS[n] if k != n)
        got = [x for x in e["links"] if "/commit/" not in x[1]]
        t.assertEqual(got[:1] + sorted(got[1:]), want, (s, n))


def check_commits_named(t, page):
    for s, n, e in each(t, page):
        named = [part.split(",")[0] for part in e["proof"].split("commit ")[1:]]
        t.assertEqual(sorted(named), sorted(sha(k)[:10] for k in PULLS[n]), (s, n))


def check_commits_linked(t, page):
    for s, n, e in each(t, page):
        linked = sorted(url for _, url in e["links"] if url.startswith(WEB + "commit/"))
        want = sorted(WEB + "commit/" + sha(k)[:10] for k in PULLS[n])
        t.assertEqual([u[:len(WEB) + 17] for u in linked], want, "%s view, entry %d: no link to its commit" % (s, n))


NODE = unittest.skipUnless(shutil.which("node") or os.environ.get("GITHUB_ACTIONS"), "node is not installed")


@NODE
class History(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = build()

    def test_the_older_part_of_the_history_is_published_apart_and_shown(self):
        check_older(self, self.page)

    def test_daily_view_in_singapore_days(self):
        check_day(self, self.page)

    def test_weekly_view_from_monday_in_singapore(self):
        check_week(self, self.page)

    def test_monthly_view_in_singapore_months(self):
        check_month(self, self.page)

    def test_every_entry_stands_exactly_once(self):
        check_once(self, self.page)

    def test_newest_first(self):
        check_newest_first(self, self.page)

    def test_older_periods_are_folded(self):
        check_folded(self, self.page)

    def test_what(self):
        check_what(self, self.page)

    def test_what_for_or_that_it_is_not_recorded(self):
        check_why(self, self.page)

    def test_who_has_a_record_for_that_task_or_that_it_is_not_recorded(self):
        check_who(self, self.page)

    def test_who_left_only_a_ghost_verdict(self):
        check_who_ghost(self, self.page)

    def test_who_is_named_only_by_the_record_of_the_delivery(self):
        check_who_delivery(self, self.page)

    def test_when(self):
        check_when(self, self.page)

    def test_links_to_the_issue_and_pull_requests_of_that_task(self):
        check_links(self, self.page)

    def test_commits_of_that_task_are_named(self):
        check_commits_named(self, self.page)

    def test_links_to_the_commit_of_that_task(self):
        check_commits_linked(self, self.page)


M, P = "board/model.js", "board/page.js"
# check -> the one thing changed in a copy: (file, old, new)
CHANGES = [
    (check_day, (M, "const SGT = 8 * 3600000", "const SGT = 0")),
    (check_week, (M, "(n + 3) % 7", "(n + 4) % 7")),
    (check_month, (M, "date(n, { month: \"long\"", "date(n - 1, { month: \"long\"")),
    (check_once, (M, "for (const e of older) {", "for (const e of []) {")),
    (check_once, ("ledger.js", "entries: Board.history(data)", "entries: Board.history(data).slice(0, 30)")),
    (check_once, (M, "last.entries.push(e)", "last.entries.push(e, e)")),
    (check_newest_first, (M, "filter(e => parsed(e.at)).sort(byTime)", "filter(e => parsed(e.at)).sort(byTime).reverse()")),
    (check_folded, (P, "el(\"details\", { id },", "el(\"details\", { id, open: true },")),
    (check_folded, (P, "k ? fold(\"past-\"", "k < 0 ? fold(\"past-\"")),
    (check_what, (M, "what: titled(x)", "what: x.title")),
    (check_why, (M, "why, about, who:", "why: why || \"Upkeep\", about, who:")),
    (check_why, (P, "What for: not recorded.", "What for: upkeep.")),
    (check_who, (P, "\"Who: not recorded\"", "\"ACE\"")),
    (check_who, (M, "seen = new Set([", "seen = new Set([\"project-lead\", ")),
    (check_who, (M, "s.issue === n).map", "s.issue).map")),
    (check_when, (M, "enter(i, i.closed || last", "enter(i, last || i.closed")),
    (check_when, (P, "when(e.at, span === \"day\")", "when(e.at, true)")),
    (check_links, (P, "link(e.url, \"#\" + e.n)", "link(e.url + \"0\", \"#\" + e.n)")),
    (check_links, (P, "link(p.url, \"pull request #\" + p.n)", "link(e.url, \"pull request #\" + p.n)")),
    (check_links, (M, "p.ref === branch(i.n) || p.goal === i.n", "p.ref.startsWith(\"claude/\") || p.goal === i.n")),
    (check_commits_named, (P, "\"commit \" + p.sha", "\"commit \" + e.pulls[0].sha")),
    (check_commits_linked, (P, "\"/commit/\" + p.sha", "\"/commit/\" + e.pulls[0].sha")),
    (check_who_ghost, (M, "seen.add(\"security-cost-auditor\")", "seen.add(\"nobody\")")),
    (check_who_delivery, (M, "seen.add(r.completion.by)", "seen.add(\"nobody\")")),
    (check_who, (M, "r.completion.task === n", "r.completion.task")),
    (check_older, ("ledger.js", "const CAP = 11000", "const CAP = 1e9")),
]


@NODE
class Changed(unittest.TestCase):
    def test_each_check_fails_when_the_one_thing_it_holds_is_changed(self):
        sound = build()
        for check, change in CHANGES:
            with self.subTest(check=check.__name__, change=change):
                check(self, sound)  # passes unchanged, so that the failure below is the change's
                changed = build([change])
                with self.assertRaises(AssertionError):
                    check(self, changed)


if __name__ == "__main__":
    unittest.main()
