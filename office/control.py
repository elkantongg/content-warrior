"""Deterministic controls of the development office: task claims, hand-offs, recovery and the merge gate. No model is called here.

  python3 office/control.py status
  python3 office/control.py add --stream backlog --title T --body-file F     queue a task inside an approved stream; an incomplete one is refused
                          [--replaces N]                                    it takes the place of the blocked task N, which is closed
  python3 office/control.py report                                           the same for people: state, blockers, what waits for the founder
  python3 office/control.py decide N --result queued|done --note T            the founder's decision on a task in review or blocked
  python3 office/control.py claim                                            take the one task labelled cw:go (exit 3: stop, nothing to do)
  python3 office/control.py beat --run R --agent A --stage S --note N        keep the claim alive and record who works on what (exit 3: the claim was lost, stop writing)
  python3 office/control.py finish --run R --result review|done|blocked --note N    check what was delivered, record it, release, then start the next task
                          [--link URL] [--by AGENT] [--recorded-by AGENT]
  python3 office/control.py watch [--dry]                                    recovery, run by GitHub Actions
  python3 office/control.py notify N                                         mention the founder if task N waits, is blocked or ends a pause, run by GitHub Actions
  python3 office/control.py gate PR [--dry]                                  merge gate, run by GitHub Actions
  python3 office/control.py select [--base REF | --all]                      test modules for the changed files, run by GitHub Actions

The claim is a branch whose commits only ever move forward. A push that is not a fast-forward is refused by GitHub, so of two runs that try to
claim at once exactly one succeeds. Nothing is force-pushed.
"""
import argparse
import base64
import datetime as dt
import fnmatch
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import unicodedata
import urllib.parse
import uuid
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent))  # last: nothing here may stand in for a module of Python's own
import jsread  # noqa: E402

C = json.loads((Path(__file__).parent / "office.json").read_text())
LIM, REPO, FOUNDER = C["limits"], C["repo"], C["founder"]
STATES = ("cw:queued", "cw:go", "cw:active", "cw:review", "cw:blocked", "cw:done", "cw:held")  # held: deferred by the founder, never started by itself
TEAM = {"project-lead": "ACE", "developer": "NEO", "qa-engineer": "ECHO", "systems-architect": "ORION", "ui-ux-designer": "LUNA",
        "product-strategist": "NOVA", "security-cost-auditor": "GHOST", "operations": "PULSE"}
DOING = ("working", "testing", "reviewing", "waiting", "blocked", "done")  # what somebody outside the queue is doing; shown on the dashboard
STAGES = ("planning", "building", "testing", "checking", "recording")  # what the holder of the claim says it does; shown on the dashboard (office/board)
CLOSED_DAYS = 7  # how long a task that a merge closed is still looked at: older ones are history
PAUSE_MIN = 30  # the office "works again" after at least this long without a run
RESULTS = {"review": "cw:review", "done": "cw:done", "blocked": "cw:blocked"}
EMPTY = {"state": "free", "claims": [], "attempts": {}, "kicks": {}}


# which files are closed to a run, and which no grant opens: copied from .claude/hooks/cloud_guard.py, which runs when imported and is not in the workflows' checkout
CLOSED = r"(^|/)(\.github|\.claude|office|docs/archive|docs/office)/|(^|/)(CLAUDE|AGENTS)\.md$"
NEVER = r"(^|/)(\.github|\.claude|office/ci|docs/archive)/|(^|/)office/((office|ruleset|grants)\.json|FOUNDER\.md)$|(^|/)(CLAUDE|AGENTS)\.md$"
# The founder's standing policy (`standing` in office/grants.json). These caps stand in code: no entry of the policy can move a file from tier C to A or B, or raise a limit.
ROUTINE = r"office/board/((page|scene)\.js|board\.css)"  # tier A may hold no other listed file
STANDING = r"office/(board/((model|page|scene)\.js|board\.css|index\.html)|(ledger|page_stub)\.js|test_office\.py)|docs/office/(DESIGN|ACCEPTANCE|CONTEXT|RECORDS|TALK|PILOT)\.md"  # as in the guard: tier B no other
NEW_TEST = r"tests/test_office_\w+\.py"  # tier A where added
FIELDS = {"id", "stream", "routine", "approved", "max_files", "max_lines", "max_added", "max_merges_24h", "until"}
CAPS = {"max_files": 6, "max_lines": 400, "max_added": 2000, "max_merges_24h": 4}
POLICY_DAYS = 14
HISTORY = 30  # how many changes of office/grants.json are looked at for the one that last changed the policy
# what makes a change an office change, besides its task's stream and an office/ branch
OFFICE = r"^(\.github|\.claude|office|docs/office)/|(^|/)(CLAUDE|AGENTS)\.md$|^tests/test_office_"
TESTS = r"(^|/)test_[^/]*\.py$|^(tests|autoeval)/"  # a change of an existing one is named before an approval
CHECKERS = {"ECHO": "qa-engineer", "GHOST": "security-cost-auditor"}
FORM_GHOST = "`GHOST PASS <full commit>` or `GHOST FAIL <full commit>`"
MARK = "CW-POLICY"  # begins the line of a squash commit that the gate made by the policy: what is counted and reported
# The only line that leaves a merge out of the count of 24 hours: tier B, exactly as the gate writes it. Anything else that begins with MARK counts.
UNCOUNTED = MARK + r" [\w.-]+ tier B commit [0-9a-f]{40} ECHO pass \S+ GHOST pass \S+ merges used \d+ of \d+"
TESTING = ("tests are older than main", "tests not finished")  # what a change lacks while only its tests are missing
UNSETTLED = "GitHub has not confirmed that it fits main"
WAIT_S, PAUSE_S = 150, 30  # how long one cw-gate run waits for tests it started, and how often it looks; its job ends after 5 minutes
NEVER_REPLACED = range(163, 167)  # the founder's tasks on hold
# The one line that declares what a task depends on, and what counts as such a line (declares). No other wording is looked for.
FORM = "`Depends on: none`, `Depends on: #12` or `Depends on: #12, #15`"
ITEM = r"(?:none|#[1-9][0-9]{0,8})"
LINE = r"Depends on: %s(?:, %s)* *" % (ITEM, ITEM)
TAG = r"</?[^\W\d_][^>]*(>?)"  # an HTML tag; without its ">" it is none, and the match still takes the rest, so that reading stays linear
ENTITY = r"&(?:[A-Za-z][A-Za-z0-9]*|#[0-9]+);"
BOXES = r"(?:\[[x ]\]|[\W\d_])*"  # everything before the first letter that is not the x of a box
CHAIN = 50  # how many tasks are followed along the dependencies of one task
DELIVERY = "OFFICE-DELIVERY #%d run %s"  # the first line of a delivery by comment; not "CW-", which starts the gate
UNREAD_MIN = 60  # after this long, something that could not be read is announced, and no timer waits for it
FIELD = r"(?:\*\*(Goal|For|Done when|Lead)[.:]?\*\*[.:]?|(Goal|For|Done when|Lead):)(.*)"  # a field of a task's body


class Lost(Exception):
    """Another run changed the claim first."""


# ---------- decisions (pure, tested in test_office.py) ----------
def minutes(now, t):
    return (now - dt.datetime.fromisoformat(t)).total_seconds() / 60


def trusted(issue):
    """Only the founder's own issues are tasks. GitHub sets the author; a title, body or label cannot change it."""
    return issue["user"]["login"] == FOUNDER and "pull_request" not in issue


def names(issue):
    return {x["name"] for x in issue["labels"]}


def tasks(issues, label):
    return sorted((i for i in issues if trusted(i) and "cw:task" in names(i) and label in names(i) and (label == "cw:held" or "cw:held" not in names(i))),
                  key=lambda i: ("cw:first" not in names(i), i["number"]))


def recent(state, now, hours):
    return sorted(t for t in state["claims"] if minutes(now, t) < hours * 60)


def spent(state, now):
    """Why the share of the plan's allowance set aside for the office is used, or None. The allowance itself cannot be read in the cloud, so runs are
    counted in the plan's own windows (hours, runs). When the real allowance is gone GitHub's wake-ups go unanswered and plan_watch backs off."""
    full = [(recent(state, now, h)[-n], h, n) for h, n in LIM["runs"] if len(recent(state, now, h)) >= n]
    if full:
        free, h, n = max((dt.datetime.fromisoformat(t) + dt.timedelta(hours=h), h, n) for t, h, n in full)
        return "%d runs in %d h used, next from %s" % (n, h, free.strftime("%d %b %H:%M UTC"))


def hold(state, issues, now):
    """Why no new task may start, or None."""
    if spent(state, now):
        return spent(state, now)
    if len(tasks(issues, "cw:review")) >= LIM["open_reviews"]:
        return "%d tasks wait for the founder" % LIM["open_reviews"]


def declares(line):
    """Is this a dependency line? It is judged as written and without HTML tags and entities."""
    def begins(text):
        text = unicodedata.normalize("NFKC", text).lower()
        k = re.match(BOXES, text).end()
        key = re.sub(r"[^a-z0-9#]+", "", text[:k].replace("[x]", "").replace("[ ]", "") + text[k:]).lstrip("0123456789")
        return key.startswith("depend") or "dependson#" in key
    bare = re.sub(ENTITY, "", re.sub(TAG, lambda m: "" if m[1] else m[0], line))
    return begins(line) or bare != line and begins(bare)


def why_not(words, line=None):
    """A dependency refusal: task and line numbers and fixed words only, never text of a body."""
    return "%s%s (the one dependency line, alone: %s)" % ("line %d: " % line if line else "", words, FORM)


def declared(body):
    """The dependency line of a body: (what is wrong with it, as [(code, words)], {task number: line number})."""
    lines = [(k, x) for k, x in enumerate((body or "").splitlines(), 1) if declares(x)]
    wrong, numbers = {}, {}
    for k, x in lines:
        items = x.rstrip(" ")[len("Depends on: "):].split(", ") if re.fullmatch(LINE, x) else []
        named = [int(v[1:]) for v in items if v != "none"]
        for n in named:
            numbers.setdefault(n, k)
        for code, is_so in (("form", not items or len(items) > 1 and "none" in items and not named), ("mixed", named and "none" in items),
                            ("twice", len(named) != len(set(named))), ("long", len(named) > 20)):
            if is_so:
                wrong.setdefault(code, []).append(k)
    said_ = {"form": "not in the format", "mixed": "`none` stands together with numbers", "twice": "the same number stands twice", "long": "more than 20 numbers"}
    out = [] if lines else [("depends:missing", why_not("it has no dependency line"))]
    listed = lambda some: ", ".join(map(str, some[:20])) + (" and more" if len(some) > 20 else "")
    if len(lines) > 1:
        out.append(("depends:many", why_not("it has more than one dependency line: lines %s" % listed([k for k, _ in lines]))))
    out += [("depends:" + c, why_not("line %s: %s" % (listed(some), said_[c]))) for c, some in wrong.items()]
    return out, numbers


def brief(body):
    """What a task's body says: goal (text), done (the listed results), lead (a name of the team), files ([] for none) and depends (task numbers).
    None stands for what is missing or cannot be read. dependency: of declared."""
    text = (body or "").replace("\r\n", "\n")
    parts, key = {}, None
    for x in text.split("\n"):
        m = re.match(FIELD, x)
        if m:
            key = m[1] or m[2]
            parts.setdefault(key, []).append(m[3].strip())
        elif re.match(r"(Files|Depends on|Stream):|#|\*\*", x):
            key = None
        elif key:
            parts[key].append(x)
    items = (re.match(r"\s*(?:\d+[.)]|[-*+])\s+(.*)", x) for x in parts.get("Done when", []))
    lead = re.match(r"[A-Za-z]*", " ".join(parts.get("Lead", [])).strip())[0]
    named = re.findall(r"^Files: (.+)$", text, re.M)
    files = [x.strip(" `\r") for x in named[0].split(",")] if len(named) == 1 else None
    if files == ["none"]:
        files = []
    elif files and not all(x != "none" and not re.search(r"[\s*?@\[\]\\]", x) and not {"", ".", ".."} & set(x.split("/")) for x in files):
        files = None
    wrong, numbers = declared(body)
    return {"goal": " ".join(parts.get("Goal", [])).strip() or None, "done": [m[1] for m in items if m and re.sub(r"^\[[ xX]?\]", "", m[1]).strip()],
            "lead": lead if lead in TEAM.values() else None, "files": files,
            "depends": None if wrong else list(numbers), "dependency": (wrong, numbers)}


def faults(body, n=None):
    """Everything that is wrong with the body of task n itself, as (code, words). A stream on hold is no fault: its tasks are held."""
    b, out = brief(body), []
    stream = re.match(r"Stream: (\S+)", body or "")
    stream = stream[1] if stream else None
    if stream not in C["streams"]:
        out.append(("stream", "its stream is not approved (office/office.json)"))
    if not b["goal"]:
        out.append(("goal", "it states no Goal"))
    if not b["done"]:
        out.append(("done", "Done when lists no checkable result"))
    if not b["lead"]:
        out.append(("lead", "Lead does not begin with a name of the team"))
    if b["files"] is None:
        out.append(("files", "it needs exactly one line `Files: a, b` with exact paths, or `Files: none`"))
    wrong, numbers = b["dependency"]
    out += wrong
    if n in numbers:
        out.append(("depends:self", why_not("the task names itself", numbers[n])))
    for f in b["files"] or []:
        if re.search(NEVER, f) or re.search(NEVER, f + "/"):  # a closed folder may be named without its "/"
            out.append(("never:" + f, "no permission can open %s" % f))
        elif re.search(CLOSED, f + "/") and not re.search(CLOSED, f):
            out.append(("never:" + f, "%s is a closed folder: name the files" % f))
        elif re.search(CLOSED, f) and stream != "office":
            out.append(("closed:" + f, "%s is closed outside the office stream" % f))
    return out


def plan_claim(state, issues, now):
    if state["state"] == "held":
        return None, "task #%s is already running" % state["issue"]
    ready = tasks(issues, "cw:go")
    if not ready:
        return None, "no task is marked cw:go"
    n = ready[0]["number"]
    if spent(state, now):
        return None, spent(state, now)
    if state["attempts"].get(str(n), 0) >= LIM["attempts"]:
        return None, "task #%d used its %d attempts" % (n, LIM["attempts"])
    return ready[0], None


def plan_watch(state, issues, now):
    """One recovery action: (action, issue number or None, reason)."""
    used = lambda n: state["attempts"].get(str(n), 0) >= LIM["attempts"]
    if state["state"] == "held":
        n, idle = state["issue"], minutes(now, state["at"])
        if idle < LIM["stale_min"]:
            return "none", n, "running, last sign of life %d min ago" % idle
        if n not in [i["number"] for i in tasks(issues, "cw:active")]:
            return "free", n, "the claim outlived its task"  # stopped between two steps of claim or finish
        return ("block" if used(n) else "restart"), n, "no sign of life for %d min" % idle
    lost = tasks(issues, "cw:active")
    if lost:
        n = lost[0]["number"]
        return ("block" if used(n) else "restart"), n, "marked active but no run holds it"
    go = tasks(issues, "cw:go")
    if go:
        n = go[0]["number"]
        if used(n):
            return "block", n, "attempts used"
        if spent(state, now):
            return "none", n, spent(state, now)
        k = state["kicks"].get(str(n))
        if not k:
            return "note", n, "first seen"
        wait = min(LIM["unclaimed_min"] * 2 ** k["n"], LIM["max_wait_min"])
        if minutes(now, k["at"]) >= wait:
            return "kick", n, "not picked up after %d min" % minutes(now, k["at"])
        return "none", n, "waiting to be picked up"
    why = hold(state, issues, now)
    if why:
        return "none", None, why
    queued = tasks(issues, "cw:queued")
    return ("start", queued[0]["number"], "next in the queue") if queued else ("none", None, "the queue is empty")


def refusal(cmd, cloud, switch=None):
    """Where a command may run, or the reason it may not. Keeps the founder's own sessions from becoming a second dispatcher."""
    if cmd == "claim" and not cloud:
        return "tasks are only claimed by cloud runs"
    if cmd == "decide" and cloud:
        return "a cloud run cannot record the founder's decision"
    if cmd == "watch" and switch != "on":
        return "the office is switched off or its switch cannot be read"


def plan_decide(issue, result):
    """The label a founder's decision leads to, or the reason it cannot be recorded."""
    if not trusted(issue) or "cw:task" not in names(issue) or issue.get("state", "open") != "open":
        return None, "not an open task of the founder"
    if not names(issue) & {"cw:review", "cw:blocked", "cw:held"}:
        return None, "only a task in review, blocked or held waits for a decision"
    return "cw:" + result, None


def plan_team(history, now):
    """One line per department from the claim's history, newest state first. It shows what the Lead recorded, not proof of the work itself."""
    out = []
    for k, name in TEAM.items():
        s = next((s for s in history if s.get("agent") == k), None)
        d = next((s["completion"] for s in history if (s.get("completion") or {}).get("by") == k), None)  # older records have none
        done = "; delivered #%s: %s (recorded by %s)" % (d["task"], d["link"], TEAM.get(d["recorded_by"], d["recorded_by"])) if d else ""
        if not s:
            out.append("  %s (%s): no recorded activity%s" % (name, k, done))
            continue
        busy = s is history[0] and s["state"] == "held" and minutes(now, s["at"]) < LIM["stale_min"]
        out.append("  %s (%s): %s, %d min ago%s: %s%s" % (name, k, "working" if busy else "last recorded", minutes(now, s["at"]),
                                                          ", #%s" % s["issue"] if s.get("issue") else "", s.get("note", ""), done))
    return out


def seen_switch(runs):
    """The switch as GitHub last acted on it, where the setting itself cannot be read (cloud sessions). Only the switch can skip these two kinds of run."""
    r = next((r for r in runs if r["event"] in ("schedule", "workflow_dispatch") and r["conclusion"] in ("success", "skipped")), None)
    return {"success": "on", "skipped": "off"}[r["conclusion"]] if r else None


def plan_report(state, issues, closed, prs, switch, watch_at, now, bad=None, later=None):
    """Plain lines for the founder. States facts only; what cannot be read is called unknown. bad: the queued tasks that are refused, as vet gives them.
    later: the held ones whose dependencies would have them refused."""
    bad, later = bad or {}, later or {}
    action, n, why = plan_watch(state, [i for i in issues if i["number"] not in bad], now)
    late = watch_at is None or minutes(now, watch_at) > 120
    review, blocked = tasks(issues, "cw:review"), tasks(issues, "cw:blocked")
    health = "OFF" if switch == "off" else "UNKNOWN" if switch is None else "NEEDS RECOVERY" if action in ("restart", "block", "free", "kick") else \
        "WAITING FOR FOUNDER" if len(review) >= LIM["open_reviews"] else "CHECK" if late else "OK"
    out = ["Health: %s (switch: %s; recovery check: %s)" % (health, switch or "unknown", "%d min ago" % minutes(now, watch_at) if watch_at else "unknown")]
    if state["state"] == "held":
        out.append("Running: #%s, attempt %d, last sign of life %d min ago: %s" % (
            state["issue"], state["attempts"].get(str(state["issue"]), 0), minutes(now, state["at"]), state.get("note", "")))
    else:
        out.append("Running: nothing")
    out.append("Next step of the office: %s%s (%s)" % (action, " #%s" % n if n else "", why))
    out.append("Runs: " + ", ".join("%d of %d in %d h" % (len(recent(state, now, h)), n, h) for h, n in LIM["runs"]))
    for title, some in (("Queued", tasks(issues, "cw:go") + tasks(issues, "cw:queued")), ("Waiting for the founder", review), ("Blocked", blocked), ("Deferred by the founder", tasks(issues, "cw:held"))):
        out.append("%s: %d" % (title, len(some)))
        out += ["  #%d %s" % (i["number"], i["title"]) for i in some]
    if bad:
        out.append("Refused, not started: %d" % len(bad))
        out += ["  #%d %s" % (n, "; ".join(w for _, w in bad[n])) for n in sorted(bad)]
    if later:
        out.append("Held, would be refused: %d" % len(later))
        out += ["  #%d %s" % (n, "; ".join(w for _, w in later[n])) for n in sorted(later)]
    done = [i for i in tasks(closed, "cw:done") if minutes(now, i["closed_at"].replace("Z", "+00:00")) < 1440]
    out.append("Finished in 24 h: %d (finished is not accepted or merged)" % len(done))
    out += ["  #%d %s" % (i["number"], i["title"]) for i in done]
    out.append("Office pull requests: %d" % len(prs))
    out += ["  #%d%s %s | gate: %s" % (p["number"], " (draft)" if p["draft"] else "", p["title"], p["gate"]) for p in prs]
    return out


def needs_notice(comments):
    """True when the latest result asks for the founder and GitHub's own account has not yet said so. A mention from the founder's own login sends no message."""
    last = max((i for i, c in enumerate(comments) if c["user"]["login"] == FOUNDER and c["body"].startswith(("CW-RESULT review", "CW-RESULT blocked"))), default=None)
    return last is not None and not any(c["user"]["login"] == "github-actions[bot]" and c["body"].startswith("CW-NOTICE") for c in comments[last:])


def length(m):
    return "%d h %d min" % divmod(m, 60)


def refused_for(codes):
    """What a start was refused for, in fixed words, from the codes of CW-REFUSED (vet). Never any text of a task."""
    kinds = ["a missing file permission" if c.startswith("grant") else "a dependency that is not met" if c.split(":")[0] in ("dep", "gone", "circle", "unready", "chain")
             else "a task text that does not pass the rules" for c in codes if c != "unread"]
    some = list(dict.fromkeys(kinds))
    return " and ".join(filter(None, [", ".join(some[:-1]), some[-1]])) if some else ""


def causes(idle, start, queued, full=False, refused=""):
    """What a pause was made of, from the records only: idle holds the free states of the claim, newest first; queued is when GitHub last saw the task
    queued; full: GitHub's account wrote during the pause that too many reviews were open; refused: of refused_for, for what GitHub's account refused
    the task since its last assignment. The allowance itself cannot be read, so a start that nobody answered names it as possible, not as fact."""
    end, out = idle[-1]["at"], []
    calls = [s["at"] for s, older in zip(idle, idle[1:] + [{}]) if s.get("kicks") and s["kicks"] != older.get("kicks")]  # a record that only repeats them is no call
    ready = max(end, min(queued, start)) if queued else None
    called = max(calls[-1], ready) if calls and ready else calls[-1] if calls else None
    span = lambda a, b: minutes(dt.datetime.fromisoformat(b), a)
    if ready and span(end, ready) >= 5:
        out.append("%s without a task in the queue" % length(span(end, ready)))
    if ready and span(ready, called or start) >= 5:
        why = spent(idle[-1], dt.datetime.fromisoformat(ready))
        out.append("%s queued but not started: %s" % (length(span(ready, called or start)), "it had been refused for " + refused if refused else "the office's share of runs was used" if why else "too many reviews were open" if full else "a late check"))
    if called and span(called, start) >= 5:
        out.append("%s until a cloud run answered %d call%s: allowance used up or a late start" % (length(span(called, start)), len(calls), "" if len(calls) == 1 else "s"))
    return "; ".join(out)


def standstill(state, issues, now):
    """(kind, words) if nothing runs and nothing can start until the founder or time changes it, else None."""
    if state["state"] == "held" or any(minutes(now, k["at"]) < LIM["unclaimed_min"] for k in (state.get("kicks") or {}).values()) or tasks(issues, "cw:go") or tasks(issues, "cw:active"):
        return None
    queued, held_ = len(tasks(issues, "cw:queued")), len(tasks(issues, "cw:held"))
    if not queued:
        return "empty", "no task is queued%s. It starts again when one is" % (" and %d are on hold" % held_ if held_ else "")
    if spent(state, now):
        return "share", "%d queued, but the office's share of runs is used: %s. It goes on by itself" % (queued, spent(state, now))
    if hold(state, issues, now):
        return "reviews", "%d queued, but %s. Decide one of them and it goes on" % (queued, hold(state, issues, now))


def resumed(history, queued=None, full=False, refused=""):
    """(why, since when) if the run that now holds the claim ended a pause or a stall, else None. history: states of the claim, newest first."""
    if not history or history[0]["state"] != "held":
        return None
    mine_ = [s for s in history if s.get("run") == history[0]["run"]]
    before = history[history.index(mine_[-1]) + 1:]
    idle = before[:next((k for k, s in enumerate(before) if s["state"] == "held"), len(before))]
    if not idle:
        return None
    start = mine_[-1]["at"]
    if any(s.get("note", "").startswith("restart ") for s in idle):
        return "after recovery", start
    gap = minutes(dt.datetime.fromisoformat(start), idle[-1]["at"])
    parts = causes(idle, start, queued, full, refused)
    return ("after a pause of %s%s" % (length(gap), " (%s)" % parts if parts else ""), start) if gap >= PAUSE_MIN else None


def goes_on(state, issues):
    """True while time alone can call for recovery or a start, so that the next check must not wait for GitHub's irregular schedule."""
    return state["state"] == "held" or any(tasks(issues, x) for x in ("cw:go", "cw:active")) or (
        bool(tasks(issues, "cw:queued")) and len(tasks(issues, "cw:review")) < LIM["open_reviews"])


def match(path, patterns):
    return any(fnmatch.fnmatchcase(path, p) and path.count("/") == p.count("/") for p in patterns)


ADDRESS = "[\"'`]\\s*//"  # the pattern of merge.risky for an address without a scheme, in quotes
LONG = 2000  # a longer line is judged raw


def excused(pattern, classes, i, j):
    """True when the match x[i:j] of a line with its sign is caused by comment text. classes: what each character behind the sign is."""
    start = max(i, 1)  # the sign belongs to the difference, not to the file
    if j <= start:
        return False
    if all(k in "lb" for k in classes[start - 1:j - 1]):
        return True
    p = j - 3  # where the match's "//" begins, in classes
    return pattern == ADDRESS and p >= 0 and classes[p] == "l" and (p == 0 or classes[p - 1] != "l")


def touched(x, classes):
    """The first match of a risky pattern in a line of the difference that no comment explains, as (match, pattern), or None. classes None: raw.
    A line read is also searched with its comments blanked, so that a comment in front cannot keep a pattern from the code behind it."""
    bare = None if classes is None else x[:1] + "".join(" " if k in "lb" else c for c, k in zip(x[1:], classes))
    for pattern in C["merge"]["risky"]:
        r = re.compile(pattern)
        if classes is None or len(x) > LONG:
            m = r.search(x)
        else:
            m = next((m for m in (r.match(x, i) for i in range(len(x))) if m and not excused(pattern, classes, m.start(), m.end())), None) or r.search(bare)
        if m:
            return m, pattern


def raw(patch):
    """(sign, line number, line, None) for every added or removed line."""
    old = new = 0
    for x in patch.split("\n"):
        head = re.match(r"@@ -(\d+)(?:,\d+)? \+(\d+)", x)
        if head:
            old, new = int(head[1]), int(head[2])
            continue
        if x.startswith(("+", "-")):
            yield x[0], new if x[0] == "+" else old, x[1:], None
        old, new = old + (not x.startswith("+")), new + (not x.startswith("-"))


def classed(text):
    """The lines of a whole file, each with what its characters are."""
    if text is None:
        raise ValueError("the whole file was not read")
    classes, why = jsread.read(text)
    if classes is None:
        raise ValueError(why)
    out, at = [], 0
    for line in text.split("\n"):
        out.append((line, classes[at:at + len(line)]))
        at += len(line) + 1
    return out[:-1] if text.split("\n")[-1] == "" else out


def aligned(f):
    """The lines of a script to judge, as (sign, number, line, classes), and how many untouched lines changed their meaning. An untouched line that is
    now code, or no longer code, is judged in both versions. Raises ValueError unless the two whole files and the difference fit line for line."""
    old, new = classed(f.get("before")), classed(f.get("after"))
    rows, turned, o, n, signs = [], 0, 0, 0, {"+": 0, "-": 0}

    def fits(ok):
        if not ok:
            raise ValueError("the difference does not fit the whole file")

    def same():
        nonlocal turned, o, n
        fits(o < len(old) and n < len(new) and old[o][0] == new[n][0])
        if old[o][1] != new[n][1]:
            turned += 1
            rows.extend([("-", o + 1, *old[o]), ("+", n + 1, *new[n])])
        o, n = o + 1, n + 1

    patch, i = f["patch"].split("\n"), 0
    while i < len(patch):
        head = re.match(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", patch[i])
        fits(head)
        a, b, c, d = (int(x) if x is not None else 1 for x in head.groups())
        a, c = a - bool(b), c - bool(d)  # a side without lines names the line before
        fits(a >= o and c >= n and a - o == c - n)
        while o < a:
            same()
        i += 1
        while i < len(patch) and not patch[i].startswith("@@"):
            sign, line, i = patch[i][:1], patch[i][1:], i + 1
            if sign == " ":
                fits(o < len(old) and old[o][0] == line)
                same()
                b, d = b - 1, d - 1
            elif sign in ("+", "-"):
                side, at = (new, n) if sign == "+" else (old, o)
                fits(at < len(side) and side[at][0] == line)
                rows.append((sign, at + 1, *side[at]))
                signs[sign] += 1
                o, n, b, d = o + (sign == "-"), n + (sign == "+"), b - (sign == "-"), d - (sign == "+")
            else:
                fits(sign == "\\")  # "No newline at end of file"
        fits(not b and not d)
    fits(len(old) - o == len(new) - n)
    while o < len(old):
        same()
    fits((signs["+"], signs["-"]) == (f["additions"], f["deletions"]))
    return rows, turned


def reads(f):
    """(the first reason to judge a product file's lines consequential, or None; how many untouched lines count as changed)."""
    name, rows, turned, unsure = f["filename"], None, 0, ""
    if name.endswith(".js"):  # CSS has no "//" comment: it stays raw, as everything else does
        try:
            rows, turned = aligned(f)
        except ValueError as e:
            unsure = " (not read as code: %s)" % e
    for sign, number, line, classes in raw(f["patch"]) if rows is None else rows:
        hit = touched(sign + line, classes)
        if hit:
            m, pattern = hit
            at = max(0, m.start() - 31)
            return '%s:%d touches "%s" (%s) in "%s"%s' % (name, number, m[0][:80], pattern, line[at:at + 80], unsure), turned
    return None, turned


def risk(files):
    """Reasons why a change is consequential. An empty list means low risk. Anything not listed as low risk is consequential.
    A script under cw/ that comes with its whole text "before" and "after" is judged by what its lines are; without, by the raw lines."""
    M, why = C["merge"], []
    read = {f["filename"]: reads(f) for f in files if f["filename"].startswith("cw/") and f.get("patch") is not None}
    for f in files:
        p = f["filename"]
        if f["status"] not in ("added", "modified"):
            why.append("%s is %s" % (p, f["status"]))
        if not match(p, M["low_risk"]) or match(p, M["never_low"]):
            why.append("%s is outside the low-risk area" % p)
        elif match(p, M["add_only"]) and f["status"] != "added":
            why.append("%s changes an existing test or acceptance record" % p)
    if not files or len(files) > M["max_files"]:
        why.append("%d files (limit %d)" % (len(files), M["max_files"]))
    own = [f for f in files if not match(f["filename"], M["add_only"]) or f["status"] != "added"]  # new tests and new acceptance records are counted apart
    for some, limit, what in ((own, M["max_lines"], "changed lines"), ([f for f in files if f not in own], M["max_added"], "lines of new tests and records")):
        lines = sum(f["additions"] + f["deletions"] + read.get(f["filename"], (None, 0))[1] for f in some)
        if lines > limit:
            why.append("%d %s (limit %d)" % (lines, what, limit))
    for f in files:
        if f["filename"].startswith("cw/"):
            if f.get("patch") is None:
                why.append("%s cannot be read line by line" % f["filename"])
            hit = read.get(f["filename"], (None, 0))[0]
            if hit:
                why.append(hit)
    return why


LATER = "its task is not handed over yet: the gate decides again after the hand-off"


def scope(pr, files, task):
    """Reasons why the change is not verifiably what a task asked for. The task names its product files in a line `Files: a, b`."""
    m = re.fullmatch(r"claude/cw-task-(\d+)", pr["head"].get("ref") or "")
    if not m or not task or str(task["number"]) != m[1] or not trusted(task) or "cw:task" not in names(task):
        return ["no task of the founder belongs to this branch"]
    if task.get("state") != "open" or not tasks([task], "cw:review"):
        running = task.get("state") == "open" and any(tasks([task], x) for x in ("cw:queued", "cw:go", "cw:active"))
        return [LATER if running else "its task does not wait for a review"]
    body = task.get("body") or ""
    stream, named = re.match(r"Stream: (\S+)", body), re.search(r"^Files: (.+)$", body, re.M)
    if not stream or stream[1] not in C["merge"]["streams"]:
        return ["the task's stream always needs the founder"]
    if not named:
        return ["the task names no files"]
    allowed = {x.strip(" `\r") for x in named[1].split(",")}
    return ["%s is not named in the task" % f["filename"] for f in files if f["filename"].startswith("cw/") and f["filename"] not in allowed]


def shards(files, modules, count=10):
    """Test modules per parallel job. Product code runs every module; anything else runs a small smoke set and every tests/test_office_*.py."""
    if any(f.split("/")[0] in ("cw", "autoeval") for f in files):
        pick = sorted(modules, key=lambda m: ("browser" not in m, m))
    else:
        pick = [m for m in modules if m == "tests.test_w1a" or m.startswith("tests.test_office_") or m.replace(".", "/") + ".py" in files]  # the office's own tests run for every change
    return [x for x in (pick[i::count] for i in range(count)) if x]


def stamp(t):
    return dt.datetime.fromisoformat(t.replace("Z", "+00:00"))


def standing(entry, today):
    """The founder's policy as this code applies it, or None: missing, malformed, with an unknown field, expired or too far ahead. Lists and limits are
    cut to the caps: a wrong entry can only narrow."""
    if not isinstance(entry, dict) or set(entry) != FIELDS or entry["stream"] != "office" or not isinstance(entry["id"], str) or not re.fullmatch(r"[\w.-]+", entry["id"]):
        return None
    if any(type(entry[k]) is not int or entry[k] < 1 for k in CAPS):
        return None
    if not all(isinstance(entry[k], list) and all(isinstance(x, str) for x in entry[k]) for k in ("routine", "approved")):
        return None
    try:
        left = (dt.date.fromisoformat(entry["until"]) - today).days
    except (TypeError, ValueError):
        return None
    if not 0 <= left <= POLICY_DAYS:
        return None
    listed = entry["routine"] + entry["approved"]
    return {"id": entry["id"], "routine": [f for f in entry["routine"] if re.fullmatch(ROUTINE, f)], "approved": [f for f in listed if re.fullmatch(STANDING, f)],
            **{k: min(entry[k], CAPS[k]) for k in CAPS}}


def stream_of(task):
    m = re.match(r"Stream: (\S+)", (task or {}).get("body") or "")
    return m[1] if m else None


def office_change(ref, files, task):
    return (ref or "").startswith("office/") or stream_of(task) == "office" or any(re.search(OFFICE, f[k]) for f in files for k in ("filename", "previous_filename") if f.get(k))


def fingerprint(body):
    return hashlib.sha256((body or "").replace("\r\n", "\n").encode()).hexdigest()


def tier_of(policy, pr, files, task):
    """(tier, why it is not A). A: merges by itself; B: merges after one approval by the founder; C: the founder approves and merges."""
    if not policy:
        return "C", ["no standing policy of the founder is in force"]
    m = re.fullmatch(r"claude/cw-task-(\d+)", pr["head"].get("ref") or "")
    if not m or not task or str(task["number"]) != m[1] or not trusted(task) or "cw:task" not in names(task) or stream_of(task) != "office":
        return "C", ["no office task of the founder belongs to this branch"]
    named, c, b = brief(task.get("body"))["files"] or [], [], []
    for f in files:
        p = f["filename"]
        if f["status"] not in ("added", "modified") or f.get("previous_filename"):
            c.append("%s is %s" % (p, f["status"]))
        elif p not in named:
            c.append("%s is not named in the task" % p)
        elif re.fullmatch(NEW_TEST, p) and f["status"] == "added" or p in policy["routine"]:
            pass
        elif re.fullmatch(NEW_TEST, p):
            b.append("%s is a changed existing test" % p)
        elif p in policy["approved"]:
            b.append("%s needs one approval" % p)
        else:
            c.append("%s is not opened by the policy" % p)
    if c or not files:
        return "C", c or ["no changed file"]
    tests = [f for f in files if f["status"] == "added" and re.fullmatch(NEW_TEST, f["filename"])]
    own = [f for f in files if f not in tests]
    if len(files) > policy["max_files"]:
        b.append("%d files (limit %d)" % (len(files), policy["max_files"]))
    for some, key, what in ((own, "max_lines", "changed lines"), (tests, "max_added", "lines of new tests")):
        lines = sum(f["additions"] + f["deletions"] for f in some)
        if lines > policy[key]:
            b.append("%d %s (limit %d)" % (lines, what, policy[key]))
    for f in own:
        if f.get("patch") is None:
            b.append("%s cannot be read line by line" % f["filename"])
        elif any(touched(sign + line, None) for sign, _, line, _ in raw(f["patch"])):
            b.append("%s has a risky line" % f["filename"])
    return ("B" if b else "A"), b


def ghost_says(comment):
    """GHOST's verdict in a comment of the founder's account: (True for a fail, commit), or None. A pass counts only in one of the two recorded forms, as the
    first lines of the comment; a fail is read more widely, so that none is missed."""
    if comment["user"]["login"] != FOUNDER:
        return None
    text = comment["body"].replace("\r\n", "\n")
    m = re.match(r"GHOST FAIL ([0-9a-f]{7,40})\b|GHOST verdict: fail\ncommit: ([0-9a-f]{7,40})\b", text)
    if m:
        return True, m[1] or m[2]
    m = re.match(r"GHOST PASS ([0-9a-f]{40})[ \t]*(?:\n|$)|GHOST verdict: pass\ncommit: ([0-9a-f]{40})[ \t]*(?:\n|$)", text)
    return (False, m[1] or m[2]) if m else None


def verdicts(comments, sha):
    """{"ECHO"/"GHOST": [failed, the unedited passes]} for the commit. A fail counts also where it was edited: it blocks."""
    out = {k: [False, []] for k in CHECKERS}
    for c in comments:
        m = re.match(r"CW-QA (PASS|FAIL) ([0-9a-f]{10,40})\b", c["body"])
        g = ghost_says(c)
        for who, failed, commit in ([("ECHO", m[1] == "FAIL", m[2])] if m and c["user"]["login"] == FOUNDER else []) + ([("GHOST", *g)] if g else []):
            if not sha.startswith(commit):
                continue
            if failed:
                out[who][0] = True
            elif c["created_at"] == c["updated_at"]:
                out[who][1].append(c)
    return out


def plan_office(pr, files, comments, t, ctx, wait, no):
    """The gate for an office change. Nothing is waived: tests together with the present main, ECHO's and GHOST's pass, and for A and B their records."""
    sha, task, policy = pr["head"]["sha"], ctx.get("task"), ctx.get("policy")
    tier, why = tier_of(policy, pr, files, task)
    claimed = next((x for x in ((s.get("assigned") or {}).get(str((task or {}).get("number")), {}).get("text") for s in ctx["history"]) if x), None)
    changed = bool(claimed) and claimed != fingerprint(task.get("body"))  # told at every tier: the edit itself may have made it C
    if tier != "C" and (ctx.get("ended") or not claimed or changed):  # no permission for the gate is left, or never was: the founder approves and merges
        tier, why = "C", ["its permission to merge by the gate ended: %s" % ctx["ended"] if ctx.get("ended") else
                          "the task's text changed since the claim" if changed else "no claim records the text of its task"]
    found = verdicts(comments, sha)
    for who, (failed, passed) in found.items():
        if failed:
            no.append("%s failed this commit" % who)
        elif not passed:
            wait.append("%s has not passed this commit" % who)
    newest = ctx.get("main_all")
    old = bool(t) and t["status"] == "completed" and (not ctx.get("tested") or not newest or stamp(ctx["tested"]) < stamp(newest))
    if old:
        wait.append("tests are older than main")
    approved = said(comments, "CW-APPROVE", sha, by_hand=True)
    full = None
    if tier != "C":
        if pr.get("mergeable") is not True:
            wait.append(UNSETTLED)
        for who, agent in CHECKERS.items():
            checked = [stamp(s["at"]) for s in ctx["history"] if s.get("agent") == agent and s.get("issue") == task["number"]]
            if not any(stamp(ctx["pushed"]) <= x <= stamp(c["created_at"]) for x in checked for c in found[who][1]):
                wait.append("no record that %s checked this commit before the verdict" % who)
        if task.get("state") != "open" or not tasks([task], "cw:review"):
            running = task.get("state") == "open" and any(tasks([task], x) for x in ("cw:queued", "cw:go", "cw:active"))
            wait.append(LATER if running else "its task does not wait for a review")
        if tier == "A" and (ctx.get("merges") is None or ctx["merges"] >= policy["max_merges_24h"]):  # a B change has the founder's own word for it
            full = "%s merges by the policy in 24 hours (limit %d)" % (ctx.get("merges"), policy["max_merges_24h"])
            wait.append(full)
    asks = None
    # what the gate's request says happens after the one comment, by tier. The page reads it from there (office/board/model.js).
    word = None if tier == "A" else "(tier C: you merge it after the comment)" if tier == "C" else \
        "(tier B, merging by the gate is off: you merge it after the comment)" if ctx.get("off") else "(tier B: this one comment is enough, GitHub then merges by itself)"
    if tier != "A" and not approved and LATER not in wait:
        named = brief(task.get("body"))["files"] if task else None
        tests = [f["filename"] for f in files if f["status"] != "added" and re.search(TESTS, f["filename"])]
        asks = "needs the founder: comment CW-APPROVE %s %s; task names: %s; changed existing tests: %s" % (
            sha[:12], word, ", ".join(named or []) or "no file", ", ".join(tests) or "none")
        wait.append(asks)
    if pr["draft"]:
        wait.append("still a draft")
    auto = tier != "C" and not (no or wait)
    audit = None
    if auto:
        echo, ghost = (found[w][1][-1].get("html_url") or found[w][1][-1].get("id") for w in ("ECHO", "GHOST"))
        used = (ctx.get("merges") or 0) + (tier == "A")
        audit = "%s %s tier %s commit %s ECHO pass %s GHOST pass %s merges used %d of %d" % (MARK, policy["id"], tier, sha, echo, ghost, used, policy["max_merges_24h"])
    return {"state": "failure" if no else "pending" if wait else "success", "risk": "low" if tier == "A" else "consequential", "risk_reasons": why,
            "open": no + wait, "sha": sha, "auto_merge": auto, "test_again": old and not no, "tier": tier, "approved": approved, "asks": asks, "changed_text": changed,
            "audit": audit, "word": word, "free_at": ctx.get("free_at") if tier == "A" and not no else None,
            "queued": bool(full) and not no and set(wait) <= {full, UNSETTLED, *TESTING}}  # it waits only for a free place among the merges


def proof(pr, comments, check, ctx):
    """What a merge without the founder needs beyond green tests and a QA pass: (open points, tests must run again)."""
    sha, out = pr["head"]["sha"], []
    if pr.get("mergeable") is not True:
        out.append("GitHub has not confirmed that it fits main")
    passed = [stamp(c["created_at"]) for c in comments if said([c], "CW-QA PASS", sha)]
    checked = [stamp(s["at"]) for s in ctx["history"] if s.get("agent") == "qa-engineer" and s.get("issue") == ctx["task"]["number"]]
    if not any(stamp(ctx["pushed"]) <= t <= p for t in checked for p in passed):
        out.append("no record that ECHO checked this commit before the verdict")
    old = bool(check) and check["status"] == "completed" and (not ctx["tested"] or stamp(ctx["tested"]) < stamp(ctx["main"]))  # also when the run did not test the pull request together with main
    if old:
        out.append("tests are older than main")
    return out, old


def said(comments, word, sha, by_hand=False):
    """An unedited comment by the founder's account naming the exact commit. by_hand: not written through any GitHub App, so not by an agent."""
    for c in comments:
        m = re.match(r"%s ([0-9a-f]{10,40})\b" % word, c["body"])
        if m and sha.startswith(m[1]) and c["user"]["login"] == FOUNDER and c["created_at"] == c["updated_at"]:
            if not by_hand or c.get("performed_via_github_app") is None:
                return True
    return False


def plan_gate(pr, files, comments, checks, ctx=None):
    """ctx: task (issue or None), history (states of the claim), pushed (time of the commit), main (time of main's last product or test change), tested (when the
    test run was created: a repeated run tests the same code again, so its own start proves nothing)."""
    sha, wait, no = pr["head"]["sha"], [], []
    if (pr["head"]["repo"] or {}).get("full_name") != REPO or pr["user"]["login"] != FOUNDER:
        no.append("not from the founder's repository and account")
    if (pr.get("base") or {}).get("ref") != "main":
        no.append("its base is not main")
    t = [c for c in checks if c["name"] == C["merge"]["tests_check"] and c["app"]["slug"] == "github-actions"]
    t = max(t, key=lambda c: c["id"]) if t else None
    if not t or t["status"] != "completed":
        wait.append("tests not finished")
    elif t["conclusion"] != "success":
        no.append("tests: %s" % t["conclusion"])
    if office_change(pr["head"].get("ref"), files, (ctx or {}).get("task")):
        return plan_office(pr, files, comments, t, ctx or {"history": []}, wait, no)
    if said(comments, "CW-QA FAIL", sha):
        no.append("QA failed this commit")
    elif not said(comments, "CW-QA PASS", sha):
        wait.append("QA has not passed this commit")
    why, more, again = risk(files) + scope(pr, files, (ctx or {}).get("task")), [], False
    approved = said(comments, "CW-APPROVE", sha, by_hand=True)
    if not why:
        more, again = proof(pr, comments, t, ctx)
    if more and not approved:  # the founder's own approval takes the place of this proof, and then the founder merges
        wait += more
    if why and not approved:
        wait.append(LATER if why == [LATER] else "needs the founder: comment CW-APPROVE %s" % sha[:12])
    if pr["draft"]:
        wait.append("still a draft")
    return {"state": "failure" if no else "pending" if wait else "success", "risk": "consequential" if why else "low", "risk_reasons": why,
            "open": no + wait, "sha": sha, "auto_merge": not (no or wait or why or more), "test_again": again and not no and not approved}


# ---------- GitHub and git ----------
def run(*a, data=None, ok=False):
    r = subprocess.run(a, capture_output=True, text=True, input=data)
    if r.returncode and not ok:
        raise RuntimeError("%s: %s" % (" ".join(a[:4]), r.stderr.strip()[:400]))
    return r


def api(path, method="GET", body=None, pages=False):
    a = ["gh", "api", "repos/%s/%s" % (REPO, path), "--method", method] + (["--paginate", "--slurp"] if pages else [])
    out = run(*a, *(["--input", "-"] if body is not None else []), data=json.dumps(body) if body is not None else None).stdout
    d = json.loads(out) if out.strip() else None
    return [x for page in d for x in page] if pages else d


def issues():
    return api("issues?state=open&labels=cw:task&creator=%s&per_page=100" % FOUNDER, pages=True)


def utcnow():
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0)


def read_lock():
    ref = "refs/heads/" + C["lock_branch"]
    line = run("git", "ls-remote", "origin", ref).stdout.split()
    if not line:
        return None, json.loads(json.dumps(EMPTY))
    run("git", "fetch", "-q", "--no-tags", "origin", ref)
    return line[0], json.loads(run("git", "log", "-1", "--format=%B", line[0]).stdout)


def lock_history(tip, n=200):
    """Past states of the claim, newest first. Each is a commit that GitHub accepted in order."""
    return [json.loads(x) for x in run("git", "log", "-%d" % n, "--format=%B%x00", tip).stdout.split("\0") if x.strip()] if tip else []


def write_lock(tip, state):
    state["at"] = utcnow().isoformat()
    state["claims"] = recent(state, utcnow(), max(h for h, _ in LIM["runs"]))
    tree = run("git", "mktree", data="").stdout.strip()
    who = ["-c", "user.name=" + FOUNDER, "-c", "user.email=%s@users.noreply.github.com" % FOUNDER]
    sha = run("git", *who, "commit-tree", tree, *(["-p", tip] if tip else []), data=json.dumps(state, sort_keys=True)).stdout.strip()
    if run("git", "push", "-q", "origin", "%s:refs/heads/%s" % (sha, C["lock_branch"]), ok=True).returncode:
        raise Lost("another run changed the claim first")
    return sha


def move(n, label):
    """Set exactly one state label. cw:go is added last, on its own, because adding it is what wakes the next run."""
    now = names(api("issues/%d" % n))
    for x in STATES:
        if x in now and (x != label or label == "cw:go"):
            run("gh", "api", "--method", "DELETE", "repos/%s/issues/%d/labels/%s" % (REPO, n, x), ok=True)
    api("issues/%d/labels" % n, "POST", {"labels": [label]})


def comment(n, text):
    api("issues/%d/comments" % n, "POST", {"body": text})


def gone(e):
    """GitHub's answer says that it is not there, as opposed to an answer that may be different next time."""
    return bool(re.search(r"HTTP (404|410)", str(e)))


def grants_now():
    """office/grants.json as it is on main; words if it is missing or is no JSON object; None if it cannot be read just now."""
    try:
        d = json.loads(content("office/grants.json", "main"))
    except RuntimeError as e:
        return "office/grants.json is missing on main" if gone(e) else None
    except (ValueError, KeyError, TypeError):
        d = None
    return d if isinstance(d, dict) else "office/grants.json on main is not a JSON object"


def standing_at(ref):
    """The `standing` entry of office/grants.json as it was at one commit; None if there is none that can be read as one."""
    try:
        d = json.loads(content("office/grants.json", ref))
    except (ValueError, KeyError, TypeError):
        return None
    except RuntimeError as e:
        if gone(e):
            return None
        raise
    return d.get("standing") if isinstance(d, dict) else None


def founders(entry):
    """Did the founder approve by hand the change that last touched the policy, and is the policy on main the one in the approved head? The change is the newest
    commit on main at which `standing` differs from the one before. Raises RuntimeError where GitHub does not answer."""
    past = api("commits?sha=main&path=office/grants.json&per_page=%d" % HISTORY)
    if not past or standing_at(past[0]["sha"]) != entry:
        return False
    for new, old in zip(past, past[1:] + [None]):
        if old is None and len(past) >= HISTORY:
            return False  # the change lies further back than is looked at
        if old is None or standing_at(old["sha"]) != entry:
            break
    pr = next((p for p in api("commits/%s/pulls" % new["sha"]) if p.get("merged_at") and p.get("merge_commit_sha") == new["sha"] and p["base"]["ref"] == "main"), None)
    if not pr:
        return False
    head = pr["head"]["sha"]
    return said(api("issues/%d/comments?per_page=100" % pr["number"], pages=True), "CW-APPROVE", head, by_hand=True) and standing_at(head) == entry


def policy_of(grants):
    """The standing policy in force, or None. grants: of grants_now."""
    entry = grants.get("standing") if isinstance(grants, dict) else None
    form = standing(entry, utcnow().date())
    return form if form and founders(entry) else None


def counts(message):
    """Does this commit of main use up one of the merges of 24 hours? Every line of the gate but one that reads exactly as a tier B merge."""
    lines = [x.rstrip() for x in message.split("\n") if x.startswith(MARK + " ")]
    return bool(lines) and not (len(lines) == 1 and re.fullmatch(UNCOUNTED, lines[0]))


def policy_merges(limit):
    """(how many merges of the last 24 hours count; when the count last fell, or next falls, below the limit, or None). History is never rewritten, so
    none drops out early. 48 hours are read, so that a place that has just opened is still seen."""
    now = utcnow()
    since = now - dt.timedelta(hours=48)
    some = api("commits?sha=main&since=%s&per_page=100" % since.strftime("%Y-%m-%dT%H:%M:%SZ"), pages=True)
    at = sorted((stamp(c["commit"]["committer"]["date"]) for c in some if counts(c["commit"]["message"])), reverse=True)
    day = dt.timedelta(hours=24)
    return sum(1 for t in at if t > now - day), (at[limit - 1] + day).isoformat() if len(at) >= limit else None


def other_task(n):
    """Task n of the founder, or None if it does not exist or is no task. Raises RuntimeError if it cannot be read just now."""
    try:
        d = api("issues/%d" % n)
    except RuntimeError as e:
        if gone(e):
            return None
        raise
    return d if trusted(d) and "cw:task" in names(d) else None


def waits_for(n):
    """Reads task n as a dependency: (why it holds a task back, as [(code, words)]; the numbers it waits for itself). Both empty when it is finished."""
    try:
        d = other_task(n)
        if not d:
            return [("gone:%d" % n, "it depends, directly or through others, on #%d, which does not exist or is not a task of the founder" % n)], []
        pulls = task_pulls(n) if d.get("state") == "closed" else []
        latest = max(pulls, key=lambda p: p["number"], default=None)
        merged = bool(latest and latest["merged_at"])  # an earlier merge says nothing about the pull request that came after it
        # The founder's own merge of a task in review is the acceptance: where it closes the task, nothing sets cw:done (settle leaves it). The gate's merge is settled there.
        accepted = names(d) & set(STATES) == {"cw:review"} and merged and (api("pulls/%d" % latest["number"]).get("merged_by") or {}).get("login") == FOUNDER
    except RuntimeError:
        return [("unread", "#%d cannot be read" % n)], []
    old = not re.search(r"^Files: ", d.get("body") or "", re.M)  # tasks from before every task named its files
    if d.get("state") == "closed" and not any(p["state"] == "open" for p in pulls) and (
            accepted or "cw:done" in names(d) and (merged or brief(d.get("body"))["files"] == [] or old and not pulls)):
        return [], []
    wrong, numbers = declared(d.get("body"))
    out = [("dep:%d" % n, "it depends on #%d, which is not finished and merged" % n)]
    if wrong:  # what it waits for is unknown, never taken for none
        out.append(("unready:%d" % n, "#%d is not finished and does not pass the rule for the dependency line" % n))
    return out, [] if wrong else list(numbers)


def along(n, numbers, look):
    """What the chains behind the dependencies of task n hold against it, as [(code, words)]. numbers: {dependency: line}. look: {task: waits_for} of
    this same look, so that each is read once."""
    found, met, path = {}, set(), {n}

    def add(code, words, line):
        found.setdefault(words if code == "unread" else code, (code, why_not(words, line)))

    def walk(d, line, direct):
        if d in path:
            if d != n or not direct:  # a task that names itself is told so by faults
                add("circle:%s" % n, "its dependencies close a circle: none of them can start", line)
            return
        new = d not in met
        if new:
            if len(met) >= CHAIN:
                return add("chain", "its chains of dependencies hold more than %d tasks" % CHAIN, line)
            met.add(d)
            if d not in look:
                look[d] = waits_for(d)
        why, more = look[d]
        for code, words in why:
            if direct or not code.startswith("dep:"):
                add(code, words, line)
        if new:
            path.add(d)
            for x in more:
                walk(x, line, False)
            path.remove(d)
    for d, line in numbers.items():
        walk(d, line, True)
    return list(found.values())


def unmet(issue, grants, look=None):
    """Everything that keeps a task from starting now, as (code, words). grants: of grants_now. The code "unread" says that GitHub did not answer.
    look: of along."""
    n, body = issue["number"], issue.get("body") or ""
    out, b = faults(body, n), brief(body)
    look = {} if look is None else look
    if b["files"] is not None:
        closed = {f for f in b["files"] if re.search(CLOSED, f)}
        if isinstance(grants, dict):
            opened = grants.get(str(n), [])
            free, unknown = set(), False  # closed files that the standing policy opens, so that no grant is needed for them
            if closed and stream_of(issue) == "office":
                try:
                    if "policy" not in look:
                        look["policy"] = policy_of(grants)
                    p = look["policy"]
                    free = closed & set(p["routine"] + p["approved"]) if p else set()
                except RuntimeError:
                    unknown = True
            if not isinstance(opened, list) or not closed - free <= set(map(str, opened)) <= closed:
                out.append(("unread", "the standing policy cannot be read") if unknown else
                           ("grant", "office/grants.json on main must open exactly %s for this task" % (", ".join(sorted(closed - free)) or "nothing")))
        elif closed:  # a task that needs no closed file does not wait for the permissions
            out.append(("grants", grants) if grants else ("unread", "office/grants.json on main cannot be read"))
    return out + along(n, b["dependency"][1], look)


def vet(todo, look=None):
    """(the tasks without the queued ones that may not start, {number: why} for those). A refused task stays queued, and the next one is taken."""
    some = tasks(todo, "cw:queued") + tasks(todo, "cw:go")
    grants, look = grants_now() if some else {}, {} if look is None else look
    bad = {i["number"]: no for i in some for no in [unmet(i, grants, look)] if no}
    return [i for i in todo if i["number"] not in bad], bad


def start_next(done, label, look=None):
    tip, s = read_lock()
    # GitHub's list can lag a few seconds behind a label change: the task just finished counts by its new label, so a third review stops the queue
    todo = [{**i, "labels": [{"name": "cw:task"}, {"name": label}]} if i["number"] == done else i for i in issues()]
    ok = todo if s["state"] == "held" else vet(todo, look)[0]
    if s["state"] == "held" or tasks(ok, "cw:go") or tasks(ok, "cw:active"):
        return {"next": None, "why": "a task is already under way"}
    action, n, why = plan_watch(s, ok, utcnow())
    if action != "start":
        return {"next": None, "why": why}
    s["kicks"] = {str(n): {"n": 0, "at": utcnow().isoformat()}}
    s.pop("completion", None)  # it belongs to the record of the finish
    write_lock(tip, s)
    move(n, "cw:go")
    return {"next": n, "why": why}


def cmd_status(a):
    _, s = read_lock()
    todo = issues()
    return {"lock": s, **{x: [i["number"] for i in tasks(todo, x)] for x in STATES}, "hold": hold(s, todo, utcnow())}


def cloud():
    return os.environ.get("CLAUDE_CODE_REMOTE") == "true"


def switch():
    r = run("gh", "api", "repos/%s/actions/variables/CW_OFFICE" % REPO, "--jq", ".value", ok=True)
    return r.stdout.strip() or None if r.returncode == 0 else None


def office_switch():
    """The switch, or its value at the last recovery run where it cannot be read: (value, taken from a run)."""
    sw = switch()
    if sw:
        return sw, False
    old = [r for e in ("schedule", "workflow_dispatch") for r in api("actions/workflows/cw-watch.yml/runs?event=%s&per_page=5" % e)["workflow_runs"]]
    return seen_switch(sorted(old, key=lambda r: r["created_at"], reverse=True)), True


def held_back(todo, look):
    """{number: why} for the held tasks whose dependencies do not pass. Only the report reads them for this; nothing is written."""
    out = {}
    for i in tasks(todo, "cw:held"):
        n, body = i["number"], i.get("body")
        no = [x for x in faults(body, n) if x[0].startswith("depends:")] + [x for x in along(n, brief(body)["dependency"][1], look) if not x[0].startswith("dep:")]
        if no:
            out[n] = no
    return out


def cmd_report(a):
    tip, s = read_lock()
    prs = [p for p in api("pulls?state=open&per_page=100", pages=True) if p["user"]["login"] == FOUNDER and re.match(r"claude/cw-task-|office/", p["head"]["ref"])]
    for p in prs:
        g = [x for x in api("commits/%s/status" % p["head"]["sha"])["statuses"] if x["context"] == "cw-gate"]
        p["gate"] = "%s, %s" % (g[0]["state"], g[0]["description"]) if g else "no result"
    closed = api("issues?state=closed&labels=cw:task,cw:done&creator=%s&sort=updated&per_page=50" % FOUNDER)
    w = api("actions/workflows/cw-watch.yml/runs?status=success&per_page=1")["workflow_runs"]
    sw, inferred = office_switch()
    if inferred:
        print("The switch cannot be read here; its value is taken from the last recovery run.")
    todo, look = issues(), {}
    bad = vet(todo, look)[1]
    print("\n".join(plan_report(s, todo, closed, prs, sw, w[0]["updated_at"].replace("Z", "+00:00") if w else None, utcnow(), bad, held_back(todo, look))
                    + ["Departments:"] + plan_team(lock_history(tip), utcnow())))


def cmd_decide(a):
    no = refusal("decide", cloud())
    label, why = (None, no) if no else plan_decide(api("issues/%d" % a.issue), a.result)
    if not label:
        return {"ok": False, "why": why}, 3
    comment(a.issue, "CW-DECISION %s\n\n%s" % (a.result, a.note))
    move(a.issue, label)
    if a.result == "done":
        api("issues/%d" % a.issue, "PATCH", {"state": "closed"})
    return {"ok": True, "issue": a.issue, "now": label}


def plain_title(title):
    """A title without what does not tell two tasks apart: case, spacing and final punctuation."""
    t = "".join(unicodedata.normalize("NFKC", title).casefold().split())
    while t and unicodedata.category(t[-1]).startswith("P"):
        t = t[:-1]
    return t


# what GitHub access from a cloud session adds below a stored body, once or more
FOOTER = r"(\s*\n-{3}[ \t]*\n_Generated by \[Claude Code\][^\n]*)+\s*\Z"


def plain_text(body):
    """The text of a task as its author wrote it, without what does not make it another one."""
    text = re.sub(FOOTER, "", (body or "").replace("\r\n", "\n"))
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", text).casefold())


def replaceable(n, stream):
    """The task that a new one of this stream may replace, or the run ends with the reason."""
    old = other_task(n)
    why = "it is not a task of the founder" if not old else "it is one of #163 to #166" if n in NEVER_REPLACED else \
        "it is not open" if old.get("state") != "open" else "it is held" if "cw:held" in names(old) else \
        "it is not blocked" if "cw:blocked" not in names(old) else "it is of another stream" if stream_of(old) != stream else None
    if why:
        sys.exit("task #%d cannot be replaced: %s" % (n, why))
    return old


def close_task(n):
    api("issues/%d" % n, "PATCH", {"state": "closed", "state_reason": "not_planned"})


def replaced(n, new):
    """The old task gives way: it keeps its comments and labels, and so its failures. Only the pull request of its own branch is closed; no branch is
    deleted, and no grant or approval is carried over, because each names the old number or the old commit."""
    comment(n, "CW-REPLACED by #%d\n\nThat task takes the place of this blocked one. What failed here stays on record above." % new)
    for p in task_pulls(n):
        if p["state"] == "open":
            api("pulls/%d" % p["number"], "PATCH", {"state": "closed"})
    close_task(n)


def cmd_add(a):
    if a.stream not in C["streams"]:
        sys.exit("stream %r is not approved: only the founder adds streams (office/office.json)" % a.stream)
    body = "Stream: %s\n\n%s" % (a.stream, Path(a.body_file).read_text())
    look = {}
    no = faults(body) + along(None, brief(body)["dependency"][1], look)
    refused = [w for c, w in no if c != "unread" and not c.startswith("dep:")]  # an unfinished dependency is waited for
    if refused:
        sys.exit("the task is refused: " + "; ".join(refused))
    unread = [w for c, w in no if c == "unread"]
    if unread:
        raise RuntimeError("; ".join(unread))  # nothing is created
    old = getattr(a, "replaces", None)
    if old:
        replaceable(old, a.stream)
    every = lambda: api("issues?state=all&labels=cw:task&creator=%s&per_page=100" % FOUNDER, pages=True)
    some = every()
    if any(plain_title(i["title"]) == plain_title(a.title) for i in some):
        sys.exit("a task with this title already exists")
    if old and any(plain_text(i.get("body")) == plain_text(body) for i in some):
        sys.exit("a replacement needs a text that differs: the attempts of the same text are not renewed")
    n = api("issues", "POST", {"title": a.title, "body": body, "labels": ["cw:task", "cw:held" if a.stream in C["on_hold"] else "cw:queued"] + (["cw:first"] if a.first else [])})["number"]
    first = [i["number"] for i in every() if i["number"] < n and plain_title(i["title"]) == plain_title(a.title)]
    if first:  # two hand-overs at the same moment: only the first task stays
        close_task(n)
        sys.exit("a task with this title already exists: #%d stays, #%d is closed again" % (min(first), n))
    if old:
        replaced(old, n)
    waits = [w for _, w in unmet({"number": n, "body": body}, grants_now(), look)]  # a grant or an open dependency may follow: it is queued and waits
    return {"issue": n, **({"replaces": old} if old else {}), **({"waits": waits} if waits else {})}


def handed_off(n, since):
    """Has task n been handed over or decided since that moment? A finish that stopped half way leaves this behind."""
    return any(c["user"]["login"] == FOUNDER and c["body"].startswith(("CW-RESULT ", "CW-DECISION ")) and stamp(c["created_at"]) >= stamp(since)
               for c in api("issues/%d/comments?per_page=100" % n, pages=True))


def cmd_claim(a):
    no = refusal("claim", cloud())
    if no:
        return {"claimed": False, "why": no}, 3
    tip, s = read_lock()
    todo = issues()
    ok, bad = (todo, {}) if s["state"] == "held" else vet(todo)

    def back():  # a refused task does not stay marked for a run; one that only could not be read here does, so that the calls for it back off
        for x in tasks(todo, "cw:go"):
            if any(c != "unread" for c, _ in bad.get(x["number"], [])):
                move(x["number"], "cw:queued")
    i, why = plan_claim(s, ok, utcnow())
    if not i and plan_watch(s, ok, utcnow())[0] == "start":  # the queue stopped and no recovery run came: this run takes the next task itself
        if office_switch()[0] != "on":
            return {"claimed": False, "why": "the office is switched off or its switch cannot be read"}, 3
        q = tasks(ok, "cw:queued")[0]
        i, why = plan_claim(s, [{**q, "labels": q["labels"] + [{"name": "cw:go"}]}], utcnow())  # every claim rule applies, the attempts limit included
    if not i:
        back()
        refused = ", ".join("#%d (%s)" % (n, " ".join(c for c, _ in bad[n])) for n in sorted(bad))
        return {"claimed": False, "why": why + ("; refused: %s" % refused if refused else "")}, 3
    n = str(i["number"])
    r = uuid.uuid4().hex[:12]
    k = s["attempts"].get(n, 0) + 1
    at = utcnow().isoformat()
    a_ = s.get("assigned", {}).get(n)
    text = s.get("handed", {}).get(n) or (a_ or {}).get("text") or fingerprint(i["body"])  # a text once recorded is not replaced by a later claim, also not after a hand-off
    if not a_ or handed_off(i["number"], a_["since"]):  # a restart keeps the assignment; after a hand-off or a block a new one begins
        a_ = {"since": at, "runs": []}
    s.update(state="held", issue=i["number"], run=r, agent="project-lead", note="claimed", claims=s["claims"] + [at], attempts={**s["attempts"], n: k},
             assigned={**s.get("assigned", {}), n: {"since": a_["since"], "runs": a_["runs"] + [r], "text": text}})
    s["kicks"].pop(n, None)
    s.pop("completion", None)
    write_lock(tip, s)
    move(i["number"], "cw:active")
    back()
    for k_, v in (("user.name", FOUNDER), ("user.email", "%s@users.noreply.github.com" % FOUNDER)):  # founder's rule: commits carry the founder's identity
        run("git", "config", k_, v)
    return {"claimed": True, "issue": i["number"], "run": r, "attempt": k, "title": i["title"], "body": i["body"], "branch": "claude/cw-task-%s" % n}


def mine(r):
    tip, s = read_lock()
    if s["state"] != "held" or s["run"] != r:
        raise Lost("this run no longer holds the claim")
    return tip, s


def terse(note, words):
    """The note as one short record, or a refusal: records are data, not conversation (charter, Silent work)."""
    if not note.strip() or len(note.split()) > words:
        sys.exit("a note has 1 to %d words: write the facts only" % words)
    return note


def cmd_beat(a):
    a.note = " ".join(terse(a.note, C["silent"]["beat_words"]).split())
    tip, s = mine(a.run)
    s.pop("stage", None)  # a stage that is not reported again is not known
    s.pop("recorded_by", None)
    by = getattr(a, "recorded_by", None)
    write_lock(tip, {**s, "agent": a.agent, "note": a.note, **({"stage": a.stage} if a.stage else {}), **({"recorded_by": by} if by else {})})
    return {"ok": True}


def cmd_work(a):
    """A sign of life for work outside the queue: one comment for each piece of work, renewed in place. It never touches the claim. The page takes its time from GitHub.
    It does not begin with CW-, so that it starts no gate run."""
    a.note = " ".join(terse(a.note, C["silent"]["beat_words"]).split())
    if "@" in a.note:
        sys.exit("a note names nobody with @: GitHub would call that person")
    by = getattr(a, "recorded_by", None)
    text = "OFFICE-WORK " + json.dumps({"agent": a.agent, "state": a.state, "note": a.note, "at": utcnow().isoformat(), **({"recorded_by": by} if by else {})}, sort_keys=True)
    old = None
    for c in api("issues/%d/comments?per_page=100" % a.on, pages=True):
        if c["user"]["login"] == FOUNDER and c["body"].startswith("OFFICE-WORK "):
            try:
                w = json.loads(c["body"].split("\n")[0][len("OFFICE-WORK "):])  # GitHub access in a cloud session adds a footer below
                old = c if w["agent"] == a.agent and w["state"] != "done" else None if w["agent"] == a.agent else old
            except (ValueError, KeyError, TypeError):
                pass
    if old:
        api("issues/comments/%d" % old["id"], "PATCH", {"body": text})
    else:
        comment(a.on, text)
    return {"ok": True, "renewed": bool(old)}


def task_pulls(n):
    return [p for p in api("pulls?state=all&head=%s:claude/cw-task-%d&per_page=20" % (FOUNDER, n)) if p["user"]["login"] == FOUNDER and p["base"]["ref"] == "main"]


def task_pull(n):
    """The pull request of a task's branch: the open one, else the last merged one."""
    some = task_pulls(n)
    return next((p for p in some if p["state"] == "open"), None) or max((p for p in some if p["merged_at"]), key=lambda p: p["merged_at"], default=None)


LOOKED = {}  # answers of merges_itself within one command, so that the gate is worked out once per task
PLACE = set()  # the tasks among them for which the gate has recorded a wait for a free place among the merges: nothing to look at before it opens


def automerge(n):
    """May the pull request of task n merge by itself? CW_AUTOMERGE is "on" for every product task, "on+office" for those and office changes,
    or "#184 until 2026-12-25T06:00Z" for one product task, at most 24 hours ahead. The second form ends by itself: nobody, and no computer, has to switch it off. A time further
    ahead counts from 24 hours before it. Anything else is off."""
    v = os.environ.get("CW_AUTOMERGE") or ""
    m = re.fullmatch(r"#([1-9][0-9]{0,8}) until ([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}Z)", v)
    if not m:
        return v in ("on", "on+office")
    try:
        left = (stamp(m[2]) - utcnow()).total_seconds()
    except ValueError:  # no such date
        return False
    return n == int(m[1]) and 0 < left <= 86400


def ended(n):
    """Why task n can never merge by itself again, or None. It holds for a permission for one task and for "on" alike. Nothing is stored and nothing is written to the variable: GitHub's records are
    read each time, and what they show once they show ever after. Records that cannot be read raise RuntimeError. A CW-NOTICE ends no office change (the founder's
    standing policy): closing, cw:blocked or a late fail do, and GHOST's verdicts count beside ECHO's."""
    office = stream_of(api("issues/%d" % n)) == "office"
    pulls = task_pulls(n)
    if any(p["merged_at"] for p in pulls):
        return "its change was merged"
    for e in api("issues/%d/events?per_page=100" % n, pages=True):
        if e["event"] == "closed" or e["event"] == "labeled" and e["label"]["name"] == "cw:blocked":
            return "its task was blocked or closed"
    talk = api("issues/%d/comments?per_page=100" % n, pages=True)
    if not office and any(c["user"]["login"] == "github-actions[bot]" and c["body"].startswith("CW-NOTICE") for c in talk):
        return "the founder was told"
    handed = next((stamp(c["created_at"]) for c in talk if c["user"]["login"] == FOUNDER and c["body"].startswith("CW-RESULT review")), None)
    if not handed:
        return None  # before the hand-off QA may fail a commit and pass the next one
    last = {}
    for p in pulls:
        for c in api("issues/%d/comments?per_page=100" % p["number"], pages=True):
            m = re.match(r"CW-QA (PASS|FAIL)\b", c["body"])
            g = ghost_says(c) if office else None
            if c["user"]["login"] != FOUNDER or not (m or g):
                continue
            who, failed = ("QA", m[1] == "FAIL") if m else ("GHOST", g[0])
            at, edited = stamp(c["created_at"]), c["updated_at"] != c["created_at"] and stamp(c["updated_at"]) > handed
            if edited or at > handed and failed:
                return "%s failed it after the hand-off" % who
            if at <= handed:
                last.setdefault(who, []).append((at, failed))
    for who, some in last.items():
        if max(some)[1]:
            return "%s's last verdict at the hand-off was a fail" % who


def merges_itself(n):
    """True while the open pull request of a task in review may still merge without the founder."""
    if n not in LOOKED:
        LOOKED[n] = may_merge(n)
    return LOOKED[n]


def may_merge(n):
    if not automerge(n):
        return False
    p = task_pull(n)
    if p and p["merged_at"]:
        return True
    if not p or ended(n):
        return False
    if os.environ.get("CW_AUTOMERGE") == "on+office":
        until = place_told(p["number"], p["head"]["sha"])
        if until and stamp(until) > utcnow():  # nothing to read again before the place opens
            PLACE.add(n)
            return True
    result = [c for c in api("issues/%d/comments?per_page=100" % n, pages=True) if c["user"]["login"] == FOUNDER and c["body"].startswith("CW-RESULT review")]
    g = gate(p["number"])
    if "tier" not in g:
        return g["risk"] == "low" and g["state"] != "failure" and bool(result) and (utcnow() - stamp(result[-1]["created_at"])).total_seconds() < 60 * C["merge"]["wait_min"]
    if os.environ.get("CW_AUTOMERGE") != "on+office" or g["state"] == "failure" or g["tier"] == "C" or g["asks"] or g["changed_text"] or not result:
        return False
    if g["queued"]:  # no record yet: the watch starts cw-gate, which writes it
        return True
    since = [stamp(result[-1]["created_at"])]
    if g["free_at"] and stamp(g["free_at"]) <= utcnow():  # the time runs from the place that opened, however long the wait was
        since.append(stamp(g["free_at"]))
    if g["approved"]:  # the time runs from the approval, however late it came
        since += [stamp(c["created_at"]) for c in api("issues/%d/comments?per_page=100" % p["number"], pages=True) if said([c], "CW-APPROVE", g["sha"], by_hand=True)]
    return (utcnow() - max(since)).total_seconds() < 60 * C["merge"]["wait_min"]


def each(items, do):
    """do(item) for every item. One that fails does not stop the others; the error is raised at the end."""
    out, trouble = [], None
    for x in items:
        try:
            out.append(do(x))
        except RuntimeError as e:
            trouble = e
    if trouble:
        raise trouble
    return out


def settle():
    """A task in review whose pull request is on main is done. Nobody has to say so again. A pull request that says "Closes #N" closes its task at the
    merge itself: such a task, closed lately and still marked as in review, is settled too where the gate merged, so that the founder is told."""
    def one(i):
        p = task_pull(i["number"])
        if not p or not p["merged_at"]:
            return
        closed = i.get("state") == "closed"
        said_ = "CW-MERGED #%d as %s" % (p["number"], p["merge_commit_sha"][:12])
        if not any(c["user"]["login"] == "github-actions[bot]" and c["body"].startswith(said_) for c in api("issues/%d/comments?per_page=100" % i["number"], pages=True)):
            gate_did = (api("pulls/%d" % p["number"]).get("merged_by") or {}).get("login") == "github-actions[bot]"  # the gate may not write here itself
            if closed and not gate_did:
                return  # the founder's own merge closed it: nothing more to say or do
            audit = None
            if gate_did and stream_of(i) == "office":  # policy, tier, commit, both verdicts and merges used, as the gate wrote them into the commit
                audit = re.search("^%s .*$" % MARK, api("commits/%s" % p["merge_commit_sha"])["commit"]["message"], re.M)
            comment(i["number"], said_ + ("\n\n" + audit[0] if audit else "") + ("\n\n@%s the gate merged this by itself." % FOUNDER if gate_did else ""))
        move(i["number"], "cw:done")
        if not closed:
            api("issues/%d" % i["number"], "PATCH", {"state": "closed"})
    shut = []
    if os.environ.get("CW_AUTOMERGE"):  # the gate has merged nothing where the variable was never set; "off" or a past time is still looked at
        shut = api("issues?state=closed&labels=cw:task,cw:review&creator=%s&per_page=100" % FOUNDER, pages=True)
    shut = [i for i in tasks(shut, "cw:review") if i.get("closed_at") and (utcnow() - stamp(i["closed_at"])).days < CLOSED_DAYS]
    waiting = tasks(issues(), "cw:review")
    each(waiting + [i for i in shut if i["number"] not in [x["number"] for x in waiting]], one)


def delivered(n, link, since, run_, runs, result):
    """(the link to what task n delivered, the agent its Lead names). Read from GitHub: without such a result this run records nothing and keeps the claim.
    Only what was made since the first claim of the assignment counts: a pull request of the task's branch with a commit since, or merged since where the
    task is done. A comment counts only for a task that changes nothing, and only in the form of DELIVERY."""
    b = brief(api("issues/%d" % n).get("body"))
    pulls = task_pulls(n)
    pull = next((p for p in pulls if p["state"] == "open"), None) or max((p for p in pulls if p["merged_at"]), key=lambda p: p["merged_at"], default=None)
    merged = result == "done" and b["files"] != []
    new = lambda t: not since or stamp(t) >= stamp(since)

    def fits(p):
        if result == "done":  # also where nothing has to be merged: a pull request that is not on main delivers nothing yet
            return bool(p["merged_at"]) and new(p["merged_at"])
        return (p["state"] == "open" or bool(p["merged_at"])) and new(api("commits/%s" % p["head"]["sha"])["commit"]["committer"]["date"])
    by_comment = b["files"] == []

    def counts(c):
        first, _, rest = c["body"].replace("\r\n", "\n").partition("\n")
        rest = rest.split("---\n_Generated by [Claude Code]")[0]  # GitHub access in a cloud session adds this below
        return c["user"]["login"] == FOUNDER and first.rstrip() in [DELIVERY % (n, r) for r in runs] and bool(rest.strip()) and new(c["created_at"])
    url = "https://github.com/%s/" % REPO
    how = "merge the pull request of claude/cw-task-%d first" % n if merged else "open the pull request of claude/cw-task-%d, with a commit of this assignment" % n
    if by_comment:
        how = "post a comment on #%d whose first line is exactly `%s`, with the result below it" % (n, DELIVERY % (n, run_))
    no = "nothing delivered can be verified: %s, then finish again (--link takes its address)" % how
    if link:
        m = re.fullmatch(re.escape(url) + r"pull/([0-9]+)", link)
        k = re.fullmatch(re.escape(url) + r"issues/%d#issuecomment-([0-9]+)" % n, link)
        good = False
        if m:
            good = any(p["number"] == int(m[1]) and fits(p) for p in pulls)
        elif k and by_comment:
            try:
                c = api("issues/comments/%s" % k[1])
                good = c["issue_url"].endswith("/issues/%d" % n) and counts(c)
            except RuntimeError as e:
                if not gone(e):
                    raise
        if not good:
            sys.exit("--link does not show a result of task #%d; %s" % (n, no))
    elif pull and fits(pull):
        link = url + "pull/%d" % pull["number"]
    else:
        some = [c for c in api("issues/%d/comments?per_page=100" % n, pages=True) if counts(c)] if by_comment else []
        if not some:
            sys.exit(no)
        link = url + "issues/%d#issuecomment-%d" % (n, some[-1]["id"])
    return link, next((k for k, v in TEAM.items() if v == b["lead"]), None)


def ghost_first(n, link):
    """An office change goes to review only with GHOST's verdict on its head, in the one form for new verdicts. It is an office change where the gate counts it
    as one (office_change: stream, branch, changed files). Looked at: the open pull requests of the task's branch and the one that --link shows."""
    task = api("issues/%d" % n)
    for p in task_pulls(n):
        if p["state"] != "open" and not link.endswith("/pull/%d" % p["number"]):
            continue
        ref, head = p["head"]["ref"], p["head"]["sha"]
        if not (office_change(ref, [], task) or office_change(ref, api("pulls/%d/files?per_page=100" % p["number"], pages=True), task)):
            continue
        firsts = {c["body"].replace("\r\n", "\n").split("\n")[0].rstrip() for c in api("issues/%d/comments?per_page=100" % p["number"], pages=True)
                  if c["user"]["login"] == FOUNDER and c["created_at"] == c["updated_at"]}
        if not {"GHOST PASS " + head, "GHOST FAIL " + head} & firsts:
            sys.exit("GHOST has given no verdict on %s: it needs its own comment on pull request #%d whose first line is %s, with the full commit" % (head, p["number"], FORM_GHOST))


def cmd_finish(a):
    terse(a.note, C["silent"]["result_words"])
    tip, s = mine(a.run)
    n = s["issue"]
    completion = None
    if a.result != "blocked":  # checked before anything is written
        a_ = s.get("assigned", {}).get(str(n)) or {"since": s["claims"][-1] if s["claims"] else None, "runs": [a.run]}  # none: claimed before this record
        link, lead = delivered(n, a.link, a_["since"], a.run, a_["runs"], a.result)
        if not (a.by or lead):
            sys.exit("task #%d names no readable Lead: say who did the work with --by" % n)
        if a.result == "review":
            ghost_first(n, link)
        completion = {"task": n, "by": a.by or lead, "recorded_by": a.recorded_by, "link": link, "result": a.result}
    comment(n, "CW-RESULT %s\n\n%s" % (a.result, a.note))
    move(n, RESULTS[a.result])
    if a.result == "done":
        api("issues/%d" % n, "PATCH", {"state": "closed"})
    recorded = s.get("assigned", {}).get(str(n), {}).get("text")
    if a.result == "review" and recorded:  # kept for the claims that follow this hand-off
        s.setdefault("handed", {})[str(n)] = recorded
    s["attempts"].pop(str(n), None)
    s.get("assigned", {}).pop(str(n), None)
    write_lock(tip, {k: s[k] for k in ("claims", "attempts", "kicks", "assigned", "unread", "handed") if k in s} | {"state": "free", "agent": "project-lead", "note": "#%d %s" % (n, a.result)}
               | ({"completion": completion} if completion else {}))
    try:
        return {"finished": n, **start_next(n, RESULTS[a.result])}
    except Lost as e:
        return {"finished": n, "next": None, "why": str(e)}


def notify(only=None):
    todo = [i for i in ([api("issues/%d" % only)] if only else issues()) if i.get("state", "open") == "open"]  # one task is read directly: GitHub's list can lag

    def waits(x):
        i, what = x
        if needs_notice(api("issues/%d/comments?per_page=100" % i["number"], pages=True)):
            try:
                itself = what.startswith("waits") and merges_itself(i["number"])
            except RuntimeError:
                itself = False  # unknown: the founder is told
            if not itself:
                comment(i["number"], "CW-NOTICE @%s this task %s. The result is in the comment above." % (FOUNDER, what))

    def works(i):
        tip, s = read_lock()
        again = None
        if s["state"] == "held" and s["issue"] == i["number"]:
            events = [(e["label"]["name"], e["created_at"].replace("Z", "+00:00")) for e in api("issues/%d/events?per_page=100" % i["number"], pages=True) if e["event"] == "labeled"]
            put = [at for name, at in events if name == "cw:queued"]
            past = lock_history(tip)
            k = next((k for k, x in enumerate(past) if x["state"] == "held" and x["run"] != past[0]["run"]), None)
            full = bool(k) and past[k - 1]["state"] == "free" and by_bot(past[k]["issue"], "CW-IDLE reviews", past[k - 1]["at"])
            worked = [stamp(at) for name, at in events if name == "cw:active"]  # the last is this assignment's own
            no = [c for c in api("issues/%d/comments?per_page=100" % i["number"], pages=True) if c["user"]["login"] == "github-actions[bot]" and c["body"].startswith("CW-REFUSED ")
                  and (len(worked) < 2 or stamp(c["created_at"]) > worked[-2])]
            again = resumed(past, put[-1] if put else None, full, refused_for([x for c in no for x in c["body"].split("\n")[0].split()[1:]]))
        if again and not any(c["user"]["login"] == "github-actions[bot]" and c["body"].startswith("CW-RESUME") and minutes(dt.datetime.fromisoformat(c["created_at"].replace("Z", "+00:00")), again[1]) >= 0
                             for c in api("issues/%d/comments?per_page=100" % i["number"], pages=True)):
            comment(i["number"], "CW-RESUME @%s the office works again, %s. It took up this task." % (FOUNDER, again[0]))

    each([(waits, (i, "is blocked")) for i in tasks(todo, "cw:blocked")] + [(waits, (i, "waits for your decision")) for i in tasks(todo, "cw:review")] + [(works, i) for i in tasks(todo, "cw:active")], lambda t: t[0](t[1]))


def by_bot(n, word, since=""):
    """Has GitHub's own account already said this on the task, at or after a moment?"""
    return any(c["user"]["login"] == "github-actions[bot]" and c["body"].startswith(word) and (not since or stamp(c["created_at"]) >= dt.datetime.fromisoformat(since))
               for c in api("issues/%d/comments?per_page=100" % n, pages=True))


def tell_finished():
    """A task that ended as done without a change to merge is told once too. A merge has its own message (settle)."""
    def one(i):
        said_ = [c for c in api("issues/%d/comments?per_page=100" % i["number"], pages=True) if c["user"]["login"] == FOUNDER and c["body"].startswith("CW-RESULT ")]
        if said_ and said_[-1]["body"].startswith("CW-RESULT done") and not by_bot(i["number"], "CW-DONE"):
            comment(i["number"], "CW-DONE @%s this task is finished. The result is in the comment above." % FOUNDER)
    shut = api("issues?state=closed&labels=cw:task,cw:done&creator=%s&sort=updated&per_page=50" % FOUNDER)
    each([i for i in tasks(shut, "cw:done") if i.get("closed_at") and (utcnow() - stamp(i["closed_at"])).total_seconds() < 86400], one)


def tell_standstill():
    """Once per pause and cause, on the task that ran last: why the office stands still. Not while a finished change may still merge by itself."""
    tip, s = read_lock()
    todo = issues()
    ok, bad = (todo, {}) if s["state"] == "held" else vet(todo)
    why = standstill(s, ok, utcnow())
    if bad and not tasks(ok, "cw:queued"):
        return  # the queue is not empty: what keeps it is told on each refused task
    if not why or any(merges_itself(i["number"]) for i in tasks(todo, "cw:review")):
        return
    past = lock_history(tip)
    k = next((k for k, x in enumerate(past) if x["state"] == "held"), None)
    if k and not by_bot(past[k]["issue"], "CW-IDLE %s" % why[0], past[k - 1]["at"]):
        comment(past[k]["issue"], "CW-IDLE %s\n\n@%s the office stands still: %s." % (why[0], FOUNDER, why[1]))


def unread_since(bad):
    """{number: since when} for the tasks that wait for something that cannot be read. Kept on the claim while no run holds it, and started anew once it was read."""
    tip, s = read_lock()
    old = s.get("unread", {})
    if s["state"] == "held":  # a write here would pass for the run's sign of life, and could cost it the claim
        return old
    now = {str(n): old.get(str(n)) or utcnow().isoformat() for n, no in bad.items() if any(c == "unread" for c, _ in no)}
    if now != old:
        s.pop("completion", None)
        try:
            write_lock(tip, {**s, "unread": now})
        except Lost:
            pass  # whoever changed the claim goes on; the next check looks again
    return now


def tell_refused():
    """A queued task that may not start is named on the task, once for each reason. What only cannot be read is named after UNREAD_MIN, once."""
    bad = vet(issues())[1]
    since = unread_since(bad)

    def one(n):
        no = [(c, w) for c, w in bad[n] if c != "unread"]
        told = {x for c in api("issues/%d/comments?per_page=100" % n, pages=True) if c["user"]["login"] == "github-actions[bot]" and c["body"].startswith("CW-REFUSED ")
                for x in c["body"].split("\n")[0].split()[1:]}
        if {c for c, _ in no} - told:  # a dependency reason already told is not told again beside a new one
            no = [(c, w) for c, w in no if c not in told or not (c == "chain" or c.startswith(("depends:", "gone:", "circle:", "dep:", "unready:")))]
            comment(n, "CW-REFUSED %s\n\n@%s this task is not started: %s." % (" ".join(c for c, _ in no), FOUNDER, "; ".join(w for _, w in no)))
        at = since.get(str(n))
        if at and minutes(utcnow(), at) >= UNREAD_MIN and not by_bot(n, "CW-UNREAD", at):
            why = "; ".join(w for c, w in bad[n] if c == "unread")
            comment(n, "CW-UNREAD\n\n@%s this task is not started: for %s, %s. It is still looked at when a check runs." % (FOUNDER, length(int(minutes(utcnow(), at))), why))
    each(sorted(bad), one)


def cmd_notify(a):
    LOOKED.clear(), PLACE.clear()
    notify(a.issue)
    return {"ok": True}


def cmd_watch(a):
    LOOKED.clear(), PLACE.clear()
    trouble = None
    if not a.dry and os.environ.get("GITHUB_ACTIONS") == "true":
        try:
            settle()
        except Exception as e:  # recovery must not depend on it: everything below still runs, then the run fails visibly
            trouble = e
    out = recover(a)
    if not a.dry and os.environ.get("GITHUB_ACTIONS") == "true":
        try:
            each([notify, tell_finished, tell_refused, tell_standstill], lambda do: do())  # after recovery: a failed notice must not stop it, nor the others
        finally:
            next_check()
        if any(merges_itself(i["number"]) and i["number"] not in PLACE for i in tasks(issues(), "cw:review")):
            api("actions/workflows/cw-gate.yml/dispatches", "POST", {"ref": "main"})  # a missed event must not leave a finished change lying
    if trouble:
        raise trouble
    return out


def next_check():
    """While work is under way, start the timer that calls the next recovery check (cw-timer.yml), unless one is already waiting."""
    try:
        s, todo = read_lock()[1], issues()
        ok, bad = (todo, {}) if s["state"] == "held" else vet(todo)
        since = s.get("unread", {})  # it may start at the next look, for a while
        unknown = any(any(c == "unread" for c, _ in no) and all(c == "unread" or c.startswith("dep:") for c, _ in no) and (str(n) not in since or minutes(utcnow(), since[str(n)]) < UNREAD_MIN) for n, no in bad.items())
        on = unknown or goes_on(s, ok) or any(merges_itself(i["number"]) for i in tasks(issues(), "cw:review"))
    except RuntimeError:
        on = True  # unknown: better one check too many
    if on and not api("actions/workflows/cw-timer.yml/runs?status=waiting&per_page=1")["workflow_runs"]:
        api("actions/workflows/cw-timer.yml/dispatches", "POST", {"ref": "main"})


def recover(a):
    if not a.dry and os.environ.get("GITHUB_ACTIONS") != "true":  # the workflow checks the switch itself
        no = refusal("watch", cloud(), switch())
        if no:
            return {"action": "none", "issue": None, "why": no}, 3
    tip, s = read_lock()
    todo = issues()
    now = utcnow()
    look = {}
    action, n, why = plan_watch(s, todo if s["state"] == "held" else vet(todo, look)[0], now)
    out = {"action": action, "issue": n, "why": why}
    if a.dry or action == "none":
        return out
    if action == "restart":  # the same checks as before the first start
        no = unmet(next(i for i in todo if i["number"] == n), grants_now(), look)
        if no:
            write_lock(tip, {k: s[k] for k in ("claims", "attempts", "assigned", "unread", "handed") if k in s}
                       | {"kicks": {}, "state": "free", "note": "refused #%d: %s" % (n, " ".join(c for c, _ in no))})
            move(n, "cw:queued")
            return {"action": "requeue", "issue": n, "why": "; ".join(w for _, w in no), "next": start_next(n, "cw:queued", look)["next"]}
    free = {k: s[k] for k in ("claims", "attempts", "kicks", "assigned", "unread", "handed") if k in s} | {"state": "free", "note": "%s #%d: %s" % (action, n, why)}
    old = s["kicks"].get(str(n), {"n": -1})["n"]
    free["kicks"] = {str(n): {"n": old + 1 if action == "kick" else 0, "at": now.isoformat()}}
    if action in ("block", "free"):
        free["kicks"] = {}
    if action == "block":
        free["attempts"].pop(str(n), None)
        free.get("assigned", {}).pop(str(n), None)
    write_lock(tip, free)
    if action == "block":
        move(n, "cw:blocked")
        comment(n, "@%s this task is blocked: %s. It will not be retried, and no label of it needs you: ACE replaces it with a changed task (`add --replaces %d`), or you close it to end it." % (FOUNDER, why, n))
    elif action not in ("note", "free"):
        move(n, "cw:go")
        if action == "restart":
            comment(n, "@%s recovery: %s. The task was started again." % (FOUNDER, why))
        elif old + 1 == 2:  # an hour without an answer
            comment(n, "@%s recovery: %s. No cloud run answered 3 calls. Your plan's allowance is probably used up, or the scheduled task is off; neither can be read here. It is called again by itself, at no cost." % (FOUNDER, why))
    return out


def content(path, ref, blob=None):
    """A file of one commit as text, only if GitHub gave all of it."""
    d = api("contents/%s?ref=%s" % (urllib.parse.quote(path), ref))
    if d["type"] != "file" or d["encoding"] != "base64" or blob and d["sha"] != blob:
        raise ValueError(path)
    data = base64.b64decode(d["content"])
    if len(data) != d["size"]:
        raise ValueError(path)
    return data.decode("utf-8")


def texts(pr, files):
    """Adds the whole file before and after to each changed script of the product, read from GitHub as text; nothing of it is run or checked out.
    A file that cannot be read exactly stays without, and is then judged by its raw lines."""
    scripts = [f for f in files if f["filename"].startswith("cw/") and f["filename"].endswith(".js") and f["status"] in ("added", "modified") and f.get("patch") is not None]
    if not scripts or len(files) > C["merge"]["max_files"]:
        return files
    for f in scripts:
        try:
            base = api("compare/%s...%s?per_page=1" % (pr["base"]["sha"], pr["head"]["sha"]))["merge_base_commit"]["sha"]  # the difference starts there
            after = content(f["filename"], pr["head"]["sha"], f["sha"])
            f.update(before="" if f["status"] == "added" else content(f["filename"], base), after=after)
        except (RuntimeError, ValueError, KeyError, TypeError):
            pass
    return files


def gate(n):
    for wait in (3, 3, 0):  # GitHub works out in the background whether a pull request fits main
        pr = api("pulls/%d" % n)
        if pr.get("mergeable") is not None or not wait:
            break
        time.sleep(wait)
    checks = api("commits/%s/check-runs?per_page=100" % pr["head"]["sha"])["check_runs"]
    runs = api("actions/workflows/cw-tests.yml/runs?head_sha=%s&per_page=20" % pr["head"]["sha"])["workflow_runs"]
    last = max((c for c in checks if c["name"] == C["merge"]["tests_check"] and c["app"]["slug"] == "github-actions"), key=lambda c: c["id"], default={})
    ran = re.search(r"/actions/runs/(\d+)/", last.get("details_url") or "")
    m = re.fullmatch(r"claude/cw-task-(\d+)", pr["head"]["ref"])
    r = run("gh", "api", "repos/%s/issues/%s" % (REPO, m[1]), ok=True) if m else None
    newest = [c["commit"]["committer"]["date"] for p in ("cw", "tests", "autoeval", "office/ci") for c in api("commits?sha=main&path=%s&per_page=1" % p)]
    ctx = {"task": json.loads(r.stdout) if r and r.returncode == 0 else None, "history": lock_history(read_lock()[0]),
           "pushed": api("commits/%s" % pr["head"]["sha"])["commit"]["committer"]["date"], "main": max(newest),
           "tested": next((r["created_at"] for r in runs if ran and str(r["id"]) == ran[1] and (r["event"] == "pull_request" or r["display_title"] == "cw-tests with main: %d" % n)), None)}
    files = texts(pr, api("pulls/%d/files?per_page=100" % n, pages=True))
    if office_change(pr["head"]["ref"], files, ctx["task"]):  # office files are part of main: any commit there makes a test old
        ctx["main_all"] = api("commits/main")["commit"]["committer"]["date"]
        ctx["policy"] = policy_of(grants_now())
        ctx["merges"], ctx["free_at"] = policy_merges(ctx["policy"]["max_merges_24h"]) if ctx["policy"] else (None, None)
        ctx["off"] = os.environ.get("CW_AUTOMERGE") not in (None, "on+office") or os.environ.get("CW_OFFICE") not in (None, "on")
        if ctx["policy"] and m and ctx["task"]:
            ctx["ended"] = ended(int(m[1]))
    mine_ = with_main(runs, n)
    newest_ = stamp(ctx.get("main_all") or ctx["main"])
    return {**plan_gate(pr, files, api("issues/%d/comments?per_page=100" % n, pages=True), checks, ctx),
            "title": pr["title"], "branch": pr["head"]["ref"], "testing": any(r["status"] != "completed" for r in runs),
            "running": any(r["status"] != "completed" for r in mine_), "over": [r["id"] for r in mine_ if r["status"] == "completed"], "retested": any(stamp(r["created_at"]) >= newest_ for r in mine_)}


def with_main(runs, n):
    """The test runs that were started to test pull request n together with main."""
    return [r for r in runs if r.get("display_title") == "cw-tests with main: %d" % n]


def cmd_gate(a):
    began = time.monotonic()
    waits = os.environ.get("GITHUB_WORKFLOW") == "cw-gate" and not a.dry  # only there may a run wait for tests and start its successor
    if a.pr is None:  # every finished task that waits, and every other open pull request of the founder that is no draft
        some = [task_pull(i["number"]) for i in tasks(issues(), "cw:review")]
        some += [p for p in api("pulls?state=open&per_page=100", pages=True) if p["user"]["login"] == FOUNDER  # this run may have displaced theirs
                 and (p["head"]["ref"].startswith("office/") or not p.get("draft", True) and (p.get("base") or {}).get("ref") == "main")]
        numbers = list(dict.fromkeys(p["number"] for p in some if p and p["state"] == "open"))
        out = each(numbers, lambda n: look(n, a.dry))  # one in trouble must not stop the others
        if waits:
            follow(dict(zip(numbers, out)), began)
        return out
    g = look(a.pr, a.dry)
    if g.get("tell"):  # only after an event of this pull request, so that gate and cw-watch cannot call each other in turn
        api("actions/workflows/cw-watch.yml/dispatches", "POST", {"ref": "main"})
    if waits and not follow({a.pr: g}, began) and others_tested(a.pr):  # this run may have displaced the one that waited for them
        api("actions/workflows/cw-gate.yml/dispatches", "POST", {"ref": "main"})
    return g


def others_tested(n):
    """Is a test run with main still under way for another pull request?"""
    runs = api("actions/workflows/cw-tests.yml/runs?event=workflow_dispatch&per_page=20")["workflow_runs"]
    return any(r["status"] != "completed" and re.fullmatch(r"cw-tests with main: (?!%d$)\d+" % n, r.get("display_title") or "") for r in runs)


def follow(looked, began):
    """GitHub starts nothing when tests end that a workflow started. So this run looks again at each change that lacks nothing but them, and hands on to
    a new run of cw-gate while one of those test runs is under way. It ends with them. A reading that fails ends it: nothing turns green unread.
    True: a successor was started."""
    waiting = {n: g for n, g in looked.items() if g.get("follow")}
    under = set()
    while waiting:
        under = set()
        for n, last in list(waiting.items()):
            runs = with_main(api("actions/workflows/cw-tests.yml/runs?head_sha=%s&per_page=20" % last["sha"])["workflow_runs"], n)
            some = [r for r in runs if r["id"] not in last["over"]]  # a run that was over at the last look says nothing about the one waited for
            if any(r["status"] != "completed" for r in some):
                under.add(n)
            elif some:
                g = look(n, False)
                if g.get("tell"):
                    api("actions/workflows/cw-watch.yml/dispatches", "POST", {"ref": "main"})
                if g.get("follow"):
                    waiting[n] = g  # main moved on meanwhile: a new run tests the two together
                    under.add(n)
                else:
                    del waiting[n]
        if not waiting or time.monotonic() - began >= WAIT_S:
            break
        time.sleep(PAUSE_S)
    if under:
        api("actions/workflows/cw-gate.yml/dispatches", "POST", {"ref": "main"})
    return bool(under)


def status(g, state, words=None):
    what = "tier %s" % g["tier"] if "tier" in g else "%s risk" % g["risk"]
    api("statuses/" + g["sha"], "POST", {"state": state, "context": "cw-gate", "description": ("%s. %s" % (what, words or "; ".join(g["open"]) or "ready"))[:140]})


def office_on():
    """Office changes merge only with both switches as this run has them, which is as they were when it started. A workflow's token cannot read repository
    variables, so neither switch is read again in cw-gate (charter). Where GitHub does answer for CW_OFFICE (switch), an "off" still stops the merge."""
    return (os.environ.get("CW_AUTOMERGE"), os.environ.get("CW_OFFICE")) == ("on+office", "on") and switch() in (None, "on")


def tell_pull(n, word, text):
    """One comment of GitHub's account on the pull request for one commit."""
    if not any(c["user"]["login"] == "github-actions[bot]" and c["body"].startswith(word) for c in api("issues/%d/comments?per_page=100" % n, pages=True)):
        comment(n, "%s\n\n%s" % (word, text))


def tell_gate(n, sha, word, asks):
    """The gate's own record of one commit: what it asks of the founder and what happens then. Written again only where what happens then has changed."""
    head = "CW-GATE %s" % sha
    told = [c["body"] for c in api("issues/%d/comments?per_page=100" % n, pages=True) if c["user"]["login"] == "github-actions[bot]" and c["body"].startswith(head)]
    if asks and not told or told and word not in told[-1]:
        comment(n, "%s\n\n%s" % (head, asks or "approved %s" % word))


def place_told(n, sha):
    """The time of the gate's newest record that this commit waits only for a free place among the merges, or None."""
    told = [c["body"].split("\n")[0].split(" ")[-1] for c in api("issues/%d/comments?per_page=100" % n, pages=True)
            if c["user"]["login"] == "github-actions[bot]" and c["body"].startswith("CW-PLACE %s " % sha)]
    return told[-1] if told else None


def tell_place(n, sha, free_at):
    """Written by cw-gate when it finds a change waiting, so that the checks until then need not read the whole gate again."""
    if place_told(n, sha) != free_at:
        comment(n, "CW-PLACE %s %s" % (sha, free_at))


def merge_office(n, g):
    """The merge of an office change of tier A or B. Everything is read again right before it; green stands only for this moment and is withdrawn where the merge fails."""
    if not office_on():
        g.update(ended="office merges are switched off (CW_AUTOMERGE on+office, CW_OFFICE on)", state="pending")
        status(g, "pending", g["ended"])
        return g
    now, no = g, None
    try:
        now = gate(n)
        if not (now.get("auto_merge") and now["sha"] == g["sha"]):
            no = "; ".join(now.get("risk_reasons", []) + now["open"]) or "the pull request changed"
        if not no and not office_on():
            no = "office merges are switched off"
    except RuntimeError:
        no = "GitHub's records cannot be read"
    if no:
        g.update(ended=no, tell=True, state="failure" if now["state"] == "failure" else "pending")  # never green from here, also where a C change is approved
        status(g, g["state"], "not merged by the gate: %s" % no)
        return g
    status(now, "success")
    try:
        api("pulls/%d/merge" % n, "PUT", {"merge_method": "squash", "sha": now["sha"], "commit_title": "%s (#%d)" % (now["title"], n), "commit_message": now["audit"]})
    except RuntimeError:
        status(now, "pending", "the merge failed: the next look tries again")
        raise
    g["merged"] = True
    return g


def look(n, dry):
    g = gate(n)
    if dry:
        return g
    office = "tier" in g
    if not (office and g["auto_merge"]):  # an A or B change that is ready turns green only in merge_office
        status(g, g["state"])
    if office and g["queued"] and g["free_at"] and stamp(g["free_at"]) > utcnow():
        tell_place(n, g["sha"], g["free_at"])
    if office and g["word"] and g["state"] != "failure":
        tell_gate(n, g["sha"], g["word"], g["asks"])
    if office and g["changed_text"]:
        tell_pull(n, "CW-CHANGED %s" % g["sha"], "@%s the gate does not merge this: the text of its task changed since the claim." % FOUNDER)
    own = re.fullmatch(r"claude/cw-task-(\d+)", g["branch"])
    on = automerge(int(own[1]) if own else None) and os.environ.get("CW_OFFICE") == "on"  # "stopping everything" stops merges too
    if on and g["state"] == "failure" and own:
        g["tell"] = True
    again = g["test_again"] and on and not g["testing"] and not g["retested"] and not g.get("queued")  # one test run for each state of main
    if again:
        api("actions/workflows/cw-tests.yml/dispatches", "POST", {"ref": g["branch"], "inputs": {"pr": str(n)}})
    lacks = set(g["open"])
    g["follow"] = bool(on and g["state"] != "failure" and lacks & set(TESTING) and lacks <= {UNSETTLED, *TESTING} and (again or g["running"]))
    if office and g["auto_merge"]:
        g = merge_office(n, g)
        if not g.get("merged"):
            return g
    elif g["auto_merge"] and on:
        task = int(own[1])
        try:  # read afresh, right before the merge: the time may have passed and the records may have changed since this command started
            g["ended"] = ended(task) or (None if automerge(task) else "its time is over")
        except RuntimeError:
            g["ended"] = "GitHub's records cannot be read"
        if g["ended"]:
            g["tell"] = True  # cw-watch looks whether the founder has been told
            api("statuses/" + g["sha"], "POST", {"state": g["state"], "context": "cw-gate", "description": ("not merged by the gate: %s" % g["ended"])[:140]})  # in place of "ready"
            return g
        api("pulls/%d/merge" % n, "PUT", {"merge_method": "squash", "sha": g["sha"], "commit_title": "%s (#%d)" % (g["title"], n), "commit_message": ""})
        g["merged"] = True
    if g.get("merged"):
        api("actions/workflows/cw-watch.yml/dispatches", "POST", {"ref": "main"})  # it closes the task and starts the next one
        try:
            api("actions/workflows/cw-board.yml/dispatches", "POST", {"ref": "main"})  # a merge by GitHub's account starts no push event: the page's ledger would grow old
        except RuntimeError as e:  # the merge stands; the next one publishes the page
            g["page"] = str(e)[:200]
    return g


def cmd_select(a):
    files = ["cw/"] if a.all else run("git", "diff", "--name-only", "--no-renames", "-z", a.base + "...HEAD").stdout.split("\0")  # a moved file counts at both places
    root = Path(__file__).resolve().parent.parent
    mods = sorted("%s.%s" % (d, f.stem) for d in ("tests", "autoeval") for f in (root / d).glob("test_*.py"))
    return {"include": [{"n": i + 1, "modules": " ".join(x)} for i, x in enumerate(shards([f for f in files if f], mods))]}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    q = p.add_subparsers(dest="cmd", required=True)
    q.add_parser("status")
    q.add_parser("report")
    q.add_parser("claim")
    x = q.add_parser("decide")
    x.add_argument("issue", type=int), x.add_argument("--result", choices=("queued", "done"), required=True), x.add_argument("--note", required=True)
    x = q.add_parser("add", description="The body of the task holds exactly one dependency line, alone, from the first column: %s." % FORM)
    for f in ("--stream", "--title", "--body-file"):
        x.add_argument(f, required=True)
    x.add_argument("--first", action="store_true", help="ahead of the rest of the queue, only when the founder asks")
    x.add_argument("--replaces", type=int, metavar="N", help="this task takes the place of the blocked task N of the same stream")
    x = q.add_parser("beat")
    x.add_argument("--run", required=True), x.add_argument("--note", default="working"), x.add_argument("--agent", choices=TEAM, default="project-lead"), x.add_argument("--stage", choices=STAGES)
    x.add_argument("--recorded-by", choices=TEAM, help="who records it for the agent")
    x = q.add_parser("work", help="work given directly, outside the queue: who does what on which issue or pull request")
    x.add_argument("--on", type=int, required=True), x.add_argument("--agent", choices=TEAM, required=True), x.add_argument("--state", choices=DOING, required=True), x.add_argument("--note", required=True)
    x.add_argument("--recorded-by", choices=TEAM, help="who records it for the agent")
    x = q.add_parser("finish")
    x.add_argument("--run", required=True), x.add_argument("--result", choices=RESULTS, required=True), x.add_argument("--note", required=True)
    x.add_argument("--link", help="the delivered result on GitHub"), x.add_argument("--by", choices=TEAM, help="who did the work; the task's Lead if not said")
    x.add_argument("--recorded-by", choices=TEAM, default="project-lead")
    q.add_parser("notify").add_argument("issue", type=int)
    q.add_parser("watch").add_argument("--dry", action="store_true")
    x = q.add_parser("select")
    x.add_argument("--base", default="origin/main"), x.add_argument("--all", action="store_true")
    x = q.add_parser("gate")
    x.add_argument("pr", type=int, nargs="?"), x.add_argument("--dry", action="store_true")
    a = p.parse_args()
    try:
        out = globals()["cmd_" + a.cmd](a)
    except Lost as e:
        out = {"ok": False, "why": str(e)}, 3
    out, code = out if isinstance(out, tuple) else (out, 0)
    if out is not None:
        print(json.dumps(out, indent=1))
    return code


if __name__ == "__main__":
    sys.exit(main())
