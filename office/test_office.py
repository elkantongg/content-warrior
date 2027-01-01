"""python3 -m unittest office/test_office.py  — decisions only; no network. The claim race uses two real clones of a local repository."""
import concurrent.futures
import argparse
import ast
import base64
import contextlib
import difflib
import datetime as dt
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.parse
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import control as O  # noqa: E402
import jsread  # noqa: E402

NOW = dt.datetime(2026, 12, 22, 12, 0, tzinfo=dt.timezone.utc)
SHA = "a" * 40


def ago(m):
    return (NOW - dt.timedelta(minutes=m)).isoformat()


def body(files="none", stream="office", lead="NEO", more="", deps="none"):
    line = "" if deps is None else "Depends on: %s\n" % deps
    return "Stream: %s\n\n**Goal.** g\n**Done when**\n1. d\n\n**Lead:** %s\n%s%sFiles: %s\n" % (stream, lead, line, more, files)


def issue(n, *labels, who=O.FOUNDER, **k):
    return {"number": n, "user": {"login": who}, "labels": [{"name": x} for x in ("cw:task",) + labels], "title": "t", "body": body(), **k}


def lock(**k):
    return {**json.loads(json.dumps(O.EMPTY)), "at": ago(0), **k}


def held(n, idle, used=1):
    return lock(state="held", issue=n, run="r", at=ago(idle), attempts={str(n): used})


OWN_TASK = "Your task is only the message that the agent which started you wrote to you."


class Claims(unittest.TestCase):
    def test_outsider_issue_is_never_a_task_whatever_its_labels(self):
        self.assertIsNone(O.plan_claim(lock(), [issue(1, "cw:go", who="stranger")], NOW)[0])
        self.assertEqual(O.plan_watch(lock(), [issue(1, "cw:queued", who="stranger")], NOW)[0], "none")

    def test_pull_request_is_not_a_task(self):
        self.assertIsNone(O.plan_claim(lock(), [issue(1, "cw:go", pull_request={})], NOW)[0])

    def test_one_task_at_a_time(self):
        self.assertIsNone(O.plan_claim(held(1, 5), [issue(2, "cw:go")], NOW)[0])

    def test_limits(self):
        go = [issue(2, "cw:go")]
        self.assertEqual(O.plan_claim(lock(), go, NOW)[0]["number"], 2)
        for h, n in O.LIM["runs"]:  # each window of the allowance alone
            for claims, ok in [([ago(h * 60 - 1)] * n, False), ([ago(h * 60 - 1)] * (n - 1), True), ([ago(h * 60)] * n, True)]:
                with self.subTest(hours=h, claims=len(claims), at=claims[0]):
                    self.assertEqual(O.plan_claim(lock(claims=claims), go, NOW)[0] is not None, ok)
                    self.assertEqual(O.plan_watch(lock(claims=claims), [issue(2, "cw:queued")], NOW)[0], "start" if ok else "none")
        self.assertIsNone(O.plan_claim(lock(attempts={"2": O.LIM["attempts"]}), go, NOW)[0])

    def test_next_free_run_is_named(self):
        h, n = O.LIM["runs"][0]
        self.assertIsNone(O.spent(lock(), NOW))
        self.assertIn("next from 22 Dec 13:00 UTC", O.spent(lock(claims=[ago(h * 60 - 60)] + [ago(9)] * (n - 1)), NOW))
        mixed = [ago(9)] * (n - 2) + [ago(h * 60 - 60), ago(h * 60 - 30), ago(9)]  # one claim too many, and not in order
        self.assertIn("next from 22 Dec 13:00 UTC", O.spent(lock(claims=mixed), NOW))
        day, many = O.LIM["runs"][1]  # two windows full: the later one decides
        self.assertIn("in %d h used" % day, O.spent(lock(claims=[ago(9)] * many), NOW))
        both = [ago(60 * 23)] * (many - n) + [ago(5)] * n  # the longer window frees up first
        self.assertEqual("%d runs in %d h used, next from 22 Dec 16:55 UTC" % (n, h), O.spent(lock(claims=both), NOW))

    def test_claims_are_kept_for_the_longest_window(self):
        with mock.patch.object(O, "utcnow", return_value=NOW), mock.patch.object(O, "run", return_value=mock.Mock(stdout="x", returncode=0)):
            s = lock(claims=[ago(60 * 167), ago(60 * 169)])
            O.write_lock(None, s)
        self.assertEqual(s["claims"], [ago(60 * 167)])

    def test_race_has_one_winner_and_a_lost_claim_cannot_write(self):
        with tempfile.TemporaryDirectory() as d:
            subprocess.run(["git", "init", "-q", "--bare", d + "/o"], check=True)
            for x in "ab":
                subprocess.run(["git", "clone", "-q", d + "/o", d + "/" + x], check=True, capture_output=True)
            here = os.getcwd()
            try:
                os.chdir(d + "/a")
                tip, s = O.read_lock()
                first = O.write_lock(tip, {**s, "state": "held", "run": "a"})
                os.chdir(d + "/b")
                with self.assertRaises(O.Lost):
                    O.write_lock(tip, {**s, "state": "held", "run": "b"})  # both read an empty lock
                t2, s2 = O.read_lock()
                self.assertEqual((t2, s2["run"]), (first, "a"))
                O.write_lock(t2, {**s2, "state": "free", "run": None})
                os.chdir(d + "/a")
                with self.assertRaises(O.Lost):
                    O.write_lock(first, {**s, "run": "a"})  # stale holder
                with self.assertRaises(O.Lost):
                    O.mine("a")
            finally:
                os.chdir(here)


class Settings(unittest.TestCase):
    """The approved values themselves. The other tests follow whatever is configured, so they cannot notice a value that changed."""
    ROOT = Path(O.__file__).parent.parent

    def test_approved_limits_and_streams(self):
        self.assertEqual(O.LIM, {"attempts": 2, "stale_min": 60, "unclaimed_min": 20, "max_wait_min": 120, "open_reviews": 3, "runs": [[5, 6], [24, 16], [168, 66]]})
        self.assertEqual(set(O.C["streams"]), {"backlog", "product", "office"})
        for x in ("live AI", "Resolve run", "founder data", "stored-data change", "F4-E"):
            self.assertIn(x, O.C["streams"]["product"])

    def test_workflows(self):
        watch, notice = ((self.ROOT / ".github/workflows" / f).read_text() for f in ("cw-watch.yml", "cw-notice.yml"))
        self.assertIn("contains(fromJSON('[\"cw:review\", \"cw:blocked\", \"cw:active\"]'), github.event.label.name)", notice)
        code = "\n".join(x for x in notice.splitlines() if not x.startswith("#"))
        self.assertEqual(code, """name: cw-notice
on:
  issues:
    types: [labeled]
permissions:
  actions: read
  contents: read
  issues: write
  pull-requests: read
  checks: read
jobs:
  notice:
    if: vars.CW_OFFICE == 'on' && github.event.repository.private != true && contains(fromJSON('["cw:review", "cw:blocked", "cw:active"]'), github.event.label.name)
    concurrency: {group: "cw-notice-${{ github.event.issue.number }}"}
    runs-on: ubuntu-latest
    timeout-minutes: 5
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with: {ref: main, persist-credentials: false, sparse-checkout: office}
      - run: python3 office/control.py notify "$ISSUE"
        env:
          GH_TOKEN: ${{ github.token }}
          CW_AUTOMERGE: ${{ vars.CW_AUTOMERGE }}
          ISSUE: ${{ github.event.issue.number }}""")
        for part in ['    - cron: "', "types: [closed, labeled]", "  workflow_dispatch:", "permissions:\n  actions: write  # only to start cw-timer, which calls the next check\n  contents: write\n  issues: write\n  pull-requests: read\n  checks: read\njobs:", "github.event.action == 'closed'",
                     "github.event.label.name == 'cw:queued'", "run: python3 office/control.py watch\n        env:\n          GH_TOKEN: ${{ github.token }}"]:
            self.assertIn(part, watch)
        self.assertIn("    concurrency: {group: \"cw-notice-${{ github.event.issue.number }}\"}", notice)
        self.assertIn("\n    concurrency: {group: cw-watch}", watch)
        for text in (watch, notice):
            self.assertNotIn("\nconcurrency", text)  # for the whole workflow, a skipped event would cancel a waiting run
            self.assertIn("vars.CW_OFFICE == 'on' &&", text)
            self.assertIn("ref: main", text)

    def test_strangers_and_private_repositories_start_nothing(self):
        gate, watch, notice, tests, timer = ((self.ROOT / ".github/workflows" / ("cw-%s.yml" % f)).read_text() for f in ("gate", "watch", "notice", "tests", "timer"))
        self.assertIn("(github.event.action == 'closed' && github.event.sender.login == github.repository_owner)", watch)
        self.assertIn("\n    concurrency: {group: cw-gate}", gate)
        self.assertNotIn("\nconcurrency", gate)
        for text in (gate, watch, notice, timer):
            self.assertIn("github.event.repository.private != true &&", text)
        own = "github.event.repository.private == false && (github.actor == github.repository_owner || github.event_name == 'workflow_dispatch')"
        self.assertEqual(re.findall(r"^    if: (.*)$", tests, re.M), [own, "always() && " + own + "  # as in plan: a stranger's pull request starts no machine"])
        self.assertTrue(tests.endswith('      - run: test "${{ needs.plan.result }}/${{ needs.part.result }}" = "success/success"\n'))  # a red, skipped or cancelled part is no pass
        self.assertEqual(tests.count("fetch-depth: 0"), 2)
        self.assertIn("timeout-minutes: 10 ", tests)
        self.assertIn("select ${{ github.event_name != 'pull_request' && !inputs.pr && '--all' || '' }}", tests)
        for rule in ("github.event.issue.pull_request && github.event.comment.user.login == github.repository_owner && startsWith(github.event.comment.body, 'CW-')",
                     "(github.event_name == 'issues' && github.event.label.name == 'cw:review' && github.event.sender.login == github.repository_owner)",
                     "PR: ${{ github.event_name == 'issue_comment' && github.event.issue.number || github.event.workflow_run.pull_requests[0].number || '' }}",  # a task's number is no pull request
                     "(github.event_name == 'workflow_run' && github.event.workflow_run.pull_requests[0]))\n"):  # a fork's run names no pull request
            self.assertIn(rule, gate)

    def test_a_pull_request_is_tested_with_the_present_main(self):
        """Runs the workflow's own merge lines in a repository where main moved on after the pull request was made."""
        text = (self.ROOT / ".github/workflows/cw-tests.yml").read_text()
        self.assertNotRegex(text, r"refs/pull/[^ ]*/merge")  # GitHub's own merge may be old
        self.assertEqual(text.count('ref: "${{ github.event.pull_request.head.sha || github.sha }}"'), 2)
        self.assertEqual(text.count("if: github.event_name == 'pull_request' || inputs.pr\n"), 2)
        self.assertIn("main: ${{ steps.m.outputs.main }}", text)
        self.assertIn('MAIN: "${{ needs.plan.outputs.main }}"', text)
        self.assertIn('env: {PR: "${{ inputs.pr }}"}', text)  # without it a run by hand is not compared with its pull request
        plan = re.search(r"- id: m .*?run: \|\n(.*?)\n      - ", text, re.S)[1]
        part = re.search(r"- name: The same main as in the plan.*?run: (.*?)\n", text, re.S)[1]
        with tempfile.TemporaryDirectory() as d:
            def sh(cmd, cwd, **env):
                return subprocess.run(["bash", "-e", "-c", cmd], cwd=cwd, capture_output=True, text=True, env={**os.environ, "GIT_CONFIG_GLOBAL": "/dev/null", **env})
            me = "git -c user.name=t -c user.email=t@localhost commit -qm x"
            self.assertEqual(sh("git init -q -b main o && cd o && echo 1 > a && echo 1 > same && git add . && %s && git switch -qc pr && echo 1 > b && git add . && %s"
                                " && git switch -q main && echo 2 > a && git add . && %s && git switch -qc clash pr && echo 3 > a && git add . && %s && git switch -q main" % (me, me, me, me), d).returncode, 0)
            for n, branch in ((7, "pr"), (8, "clash")):
                sh("git update-ref refs/pull/%d/head %s" % (n, branch), d + "/o")
            self.assertEqual(sh("git clone -q o hand && cd hand && git checkout -q origin/pr", d).returncode, 0)
            for pr, ok in (("7", True), ("8", False), ("9", False)):  # by hand on another branch: nothing of that pull request would be in it
                self.assertEqual(sh(plan, d + "/hand", PR=pr, GITHUB_OUTPUT=d + "/hand.out").returncode == 0, ok, pr)
                sh("git checkout -q origin/pr", d + "/hand")
            for branch, fits in (("pr", True), ("clash", False)):
                self.assertEqual(sh("git clone -q o %s-1 && git clone -q o %s-2" % (branch, branch), d).returncode, 0)
                one, two, out = d + "/%s-1" % branch, d + "/%s-2" % branch, d + "/%s.out" % branch
                for c in (one, two):
                    sh("git checkout -q origin/" + branch, c)
                self.assertEqual(sh(plan, one, PR="", GITHUB_OUTPUT=out).returncode == 0, fits)
                if not fits:  # a pull request that does not fit main is not tested, and never reported as tested
                    self.assertFalse(Path(out).exists())
                    continue
                main = Path(out).read_text().strip().removeprefix("main=")
                sh("echo 9 > a && git add . && " + me, d + "/o")  # main moves again between the plan and a part
                sh("git fetch -q", two)
                self.assertEqual(sh(part, two, MAIN=main).returncode, 0)
                for c in (one, two):
                    self.assertEqual([(Path(c) / f).read_text().strip() for f in "ab"], ["2", "1"])

    def test_guarded_files_are_as_approved(self):
        """Permissions, the machines (paid ones exist), the code that runs, the stop for a private repository, the guard of cloud runs, the founder's account, what may
        merge, what counts as a failed test. A change here is a decision: read the difference for those points, then record the new value (the first 16 characters
        of `shasum -a 256 FILE`) in the same pull request, which the founder approves."""
        approved = {
            ".github/workflows/cw-board.yml": "2296190707068f1e",
            ".github/workflows/cw-timer.yml": "5055ede77f3ae6b1",
            ".github/workflows/cw-gate.yml": "ca261ca92961f883",
            ".github/workflows/cw-notice.yml": "e2bf2103705750fe",
            ".github/workflows/cw-tests.yml": "629bab75ef6c2bcf",
            ".github/workflows/cw-watch.yml": "bea019d4b016e54d",
            ".claude/settings.json": "83e30b56103c9ed5",
            ".claude/hooks/cloud_guard.py": "6288bfba185c108f",
            "office/office.json": "ae565ae2788d0792",
            "office/ruleset.json": "72dd2d3b844b9e9e",
            "office/ci/run.py": "de079663b50052be",
            "office/ci/known_linux.json": "c45abd109c750319",
            "office/ci/sitecustomize.py": "fe2b70311d164dab",
        }
        self.assertEqual({p.name for p in (self.ROOT / ".github/workflows").iterdir()}, {Path(f).name for f in approved if f.startswith(".github")})
        for f, want in approved.items():
            self.assertEqual(hashlib.sha256((self.ROOT / f).read_bytes()).hexdigest()[:16], want, f)
        self.assertEqual((O.FOUNDER, O.REPO, O.C["lock_branch"]), ("elkantongg", "elkantongg/content-warrior", "claude/cw-lock"))

    def test_silent_work_is_in_every_agent(self):
        found = sorted((self.ROOT / ".claude/agents").glob("*.md"))
        self.assertEqual({p.stem for p in found}, set(O.TEAM))
        for p in found:
            self.assertEqual(p.read_text().count("**Silent work (founder, permanent).** Message another agent only to instruct or delegate."), 1, p.name)

    def test_pulse_reports_the_real_allowance_where_it_can(self):
        text = (self.ROOT / ".claude/skills/pulse/SKILL.md").read_text()
        self.assertIn("`get_usage`", text)
        self.assertIn("Credits on means the office could cost money", text)


class Recovery(unittest.TestCase):
    def test_table(self):
        L, a, q, g = O.LIM, issue(1, "cw:active"), issue(2, "cw:queued"), issue(1, "cw:go")
        kick = lambda n, m: lock(kicks={"1": {"n": n, "at": ago(m)}})
        for name, state, todo, want in [
            ("running", held(1, L["stale_min"] - 1), [a, q], "none"),
            ("stalled", held(1, L["stale_min"]), [a, q], "restart"),
            ("stalled twice", held(1, L["stale_min"], L["attempts"]), [a, q], "block"),
            ("finished but claim kept", held(1, L["stale_min"]), [issue(1, "cw:review"), q], "free"),
            ("active without a run", lock(), [a, q], "restart"),
            ("go, never seen", lock(), [g], "note"),
            ("go, fresh", kick(0, L["unclaimed_min"] - 1), [g], "none"),
            ("go, not picked up", kick(0, L["unclaimed_min"]), [g], "kick"),
            ("go, backs off", kick(2, L["unclaimed_min"]), [g], "none"),
            ("go, wait is capped", kick(9, L["max_wait_min"]), [g], "kick"),
            ("go, not picked up, no run left", {**kick(0, L["unclaimed_min"]), "claims": [ago(9)] * L["runs"][0][1]}, [g], "none"),
            ("queue waits, nothing runs", lock(), [q], "start"),
            ("reviews full", lock(), [q] + [issue(n, "cw:review") for n in range(5, 5 + L["open_reviews"])], "none"),
            ("empty", lock(), [], "none"),
        ]:
            with self.subTest(name):
                self.assertEqual(O.plan_watch(state, todo, NOW)[0], want)

    def test_founder_priority_label_goes_first(self):
        self.assertEqual(O.plan_watch(lock(), [issue(2, "cw:queued"), issue(9, "cw:queued", "cw:first")], NOW)[1], 9)


class FounderDesk(unittest.TestCase):
    """/ace and /pulse: the founder's sessions can queue, decide and read, but never run a task."""

    def test_where_commands_run(self):
        self.assertIsNone(O.refusal("claim", True))
        self.assertIsNone(O.refusal("decide", False))
        self.assertIsNone(O.refusal("watch", False, "on"))
        for x in [("claim", False), ("decide", True), ("watch", False, "off"), ("watch", False, None), ("watch", True, "off")]:
            with self.subTest(x):
                self.assertTrue(O.refusal(*x))

    def test_refused_commands_stop_before_any_call(self):
        env = {k: v for k, v in os.environ.items() if k not in ("CLAUDE_CODE_REMOTE", "GITHUB_ACTIONS")}
        for extra, cmd in [({}, ["claim"]), ({"CLAUDE_CODE_REMOTE": "true"}, ["decide", "1", "--result", "done", "--note", "x"]), ({}, ["watch"])]:
            with self.subTest(cmd), tempfile.TemporaryDirectory() as d:
                (Path(d) / "gh").write_text("#!/bin/sh\necho \"$@\" >> '%s/calls'\nexit 1\n" % d)
                (Path(d) / "gh").chmod(0o755)
                r = subprocess.run([sys.executable, O.__file__, *cmd], cwd=d, env={**env, **extra, "PATH": d + os.pathsep + env["PATH"]}, text=True, capture_output=True)
                self.assertEqual(r.returncode, 3, r.stderr)
                calls = (Path(d) / "calls").read_text().splitlines() if (Path(d) / "calls").exists() else []
                self.assertEqual([c for c in calls if "variables/CW_OFFICE" not in c], [])

    def test_deferred_tasks_never_start_by_themselves(self):
        held_ = issue(1, "cw:held")
        self.assertEqual(O.plan_watch(lock(), [held_], NOW)[0], "none")
        self.assertIsNone(O.plan_claim(lock(), [held_], NOW)[0])
        self.assertFalse(O.goes_on(lock(), [held_]))
        for other in ("cw:queued", "cw:go"):  # deferred wins over any other label
            both = issue(1, "cw:held", other)
            self.assertEqual((O.plan_watch(lock(), [both], NOW)[0], O.plan_claim(lock(), [both], NOW)[0]), ("none", None))
        self.assertEqual(O.plan_decide(held_, "queued"), ("cw:queued", None))
        self.assertIn("Deferred by the founder: 1", O.plan_report(lock(), [held_], [], [], "on", None, NOW))

    def test_decisions(self):
        D = O.plan_decide
        self.assertEqual(D(issue(1, "cw:review"), "done"), ("cw:done", None))
        self.assertEqual(D(issue(1, "cw:blocked"), "queued"), ("cw:queued", None))
        for bad in [issue(1, "cw:active"), issue(1, "cw:queued"), issue(1, "cw:go"), issue(1, "cw:review", who="stranger"),
                    issue(1, "cw:review", state="closed"), issue(1, "cw:review", pull_request={})]:
            self.assertIsNone(D(bad, "done")[0])

    def test_report(self):
        rep = lambda s, todo, sw="on", w=ago(5): O.plan_report(s, todo, [issue(8, "cw:done", closed_at=ago(60)), issue(9, "cw:done", closed_at=ago(1500))], [], sw, w, NOW)
        run_ = [issue(1, "cw:active"), issue(2, "cw:queued"), issue(3, "cw:blocked")]
        out = "\n".join(rep(held(1, 5), run_))
        for x in ["Health: OK", "Running: #1, attempt 1, last sign of life 5 min ago", "Runs: 0 of 6 in 5 h, 0 of 16 in 24 h, 0 of 66 in 168 h", "Queued: 1", "Blocked: 1", "  #3 t", "Finished in 24 h: 1 ", "  #8 t"]:
            self.assertIn(x, out)
        self.assertIn("Runs: 1 of 6 in 5 h, 3 of 16 in 24 h, 4 of 66 in 168 h", rep(lock(claims=[ago(60 * 100), ago(60 * 20), ago(60 * 10), ago(9)]), []))
        for want, got in [("NEEDS RECOVERY", rep(held(1, O.LIM["stale_min"]), run_)), ("OFF", rep(lock(), [], "off")), ("UNKNOWN", rep(lock(), [], None)),
                          ("CHECK", rep(lock(), [], "on", ago(121))), ("CHECK", rep(lock(), [], "on", None)),
                          ("WAITING FOR FOUNDER", rep(lock(), [issue(n, "cw:review") for n in range(5, 5 + O.LIM["open_reviews"])]))]:
            self.assertTrue(got[0].startswith("Health: %s (" % want), got[0])

    def test_departments_show_only_what_was_recorded(self):
        h = [held(4, 5) | {"agent": "qa-engineer", "note": "checking"}, held(4, 30) | {"agent": "developer", "note": "building"},
             held(4, 40) | {"agent": "qa-engineer", "note": "older"}, lock(note="kick #4")]
        out = O.plan_team(h, NOW)
        self.assertEqual(len(out), 8)
        self.assertIn("  ECHO (qa-engineer): working, 5 min ago, #4: checking", out)
        self.assertIn("  NEO (developer): last recorded, 30 min ago, #4: building", out)
        self.assertIn("  LUNA (ui-ux-designer): no recorded activity", out)
        self.assertIn("  ECHO (qa-engineer): last recorded, 60 min ago, #4: checking", O.plan_team([held(4, O.LIM["stale_min"]) | {"agent": "qa-engineer", "note": "checking"}], NOW))
        self.assertEqual([x for x in O.plan_team([], NOW) if "no recorded" not in x], [])

    def test_history_is_read_from_the_claim_branch(self):
        with tempfile.TemporaryDirectory() as d:
            subprocess.run(["git", "init", "-q", "--bare", d + "/o"], check=True)
            subprocess.run(["git", "clone", "-q", d + "/o", d + "/a"], check=True, capture_output=True)
            here = os.getcwd()
            try:
                os.chdir(d + "/a")
                tip = None
                for k in ("project-lead", "developer"):
                    tip = O.write_lock(tip, lock(agent=k))
                self.assertEqual([s["agent"] for s in O.lock_history(tip)], ["developer", "project-lead"])
                self.assertEqual(O.lock_history(None), [])
            finally:
                os.chdir(here)

    def test_founder_is_told_once_per_result(self):
        c = lambda who, body: {"user": {"login": who}, "body": body}
        res, note = c(O.FOUNDER, "CW-RESULT review\n\nx"), c("github-actions[bot]", "CW-NOTICE @x")
        self.assertTrue(O.needs_notice([res]))
        self.assertTrue(O.needs_notice([res, note, res]))
        self.assertTrue(O.needs_notice([res, note, c(O.FOUNDER, "CW-RESULT blocked\n\nx")]))
        for quiet in [[], [res, note], [c("stranger", "CW-RESULT review")], [c(O.FOUNDER, "CW-RESULT done")]]:
            self.assertFalse(O.needs_notice(quiet))
        self.assertTrue(O.needs_notice([res, c(O.FOUNDER, "CW-NOTICE @x")]))
        self.assertTrue(O.needs_notice([res, c("stranger", "CW-NOTICE @x")]))
        for label, words in [("cw:review", "waits for your decision"), ("cw:blocked", "is blocked"), ("cw:queued", None)]:
            with mock.patch.object(O, "issues", return_value=[issue(4, label)]), mock.patch.object(O, "api", return_value=[res]), mock.patch.object(O, "comment") as sent:
                O.notify()
            self.assertEqual([x.args[0] for x in sent.call_args_list], [4] if words else [])
            self.assertEqual([words in x.args[1] and "@" + O.FOUNDER in x.args[1] for x in sent.call_args_list], [True] if words else [])

    def test_notify_command_mentions_once_per_result(self):
        """The real command line against a gh that keeps each task's comments apart and answers only the calls that GitHub has."""
        gh = """#!%s
import json, re, sys
from pathlib import Path
f, a = Path(__file__).parent / "tasks", sys.argv[1:]
tasks = json.loads(f.read_text())
m = re.fullmatch(r"repos/%s/issues/(\\d+)(/comments)?(\\?per_page=100)?", a[1])
if a[0] != "api" or not m or m[1] not in tasks:
    sys.exit("404 " + a[1])
t = tasks[m[1]]
if "POST" in a:
    t["comments"].append({"user": {"login": "github-actions[bot]"}, "body": json.load(sys.stdin)["body"]})
    f.write_text(json.dumps(tasks))
print(json.dumps([t["comments"]] if m[2] else t["issue"]))
""" % (sys.executable, O.REPO)
        by = lambda who, body: {"user": {"login": who}, "body": body}
        for label, words, extra in [("cw:review", "waits for your decision", {}), ("cw:blocked", "is blocked", {}), ("cw:queued", None, {}),
                                    ("cw:review", None, {"who": "stranger"}), ("cw:review", None, {"state": "closed"})]:
            with self.subTest(label, **extra), tempfile.TemporaryDirectory() as d:
                d = Path(d)
                (d / "gh").write_text(gh)
                (d / "gh").chmod(0o755)
                result = by(O.FOUNDER, "CW-RESULT %s\n\nx" % label[3:])
                # the neighbours wait too: 1 and 5 have not been noticed, 3 has. None of them may be touched
                every = {str(n): {"issue": issue(n, "cw:review"), "comments": [result] + ([by("github-actions[bot]", "CW-NOTICE @x")] if n == 3 else [])} for n in (1, 3, 5)}
                every["4"] = {"issue": issue(4, label, **extra), "comments": [result]}
                sent = []
                for later in (False, False, True):  # twice for one result, then after a new result and an unrelated comment by the same account
                    if later:
                        every["4"]["comments"] += [result, by("github-actions[bot]", "something else")]
                    (d / "tasks").write_text(json.dumps(every))
                    r = subprocess.run([sys.executable, O.__file__, "notify", "4"], capture_output=True, text=True, env={**os.environ, "PATH": str(d) + os.pathsep + os.environ["PATH"]})
                    self.assertEqual((r.returncode, json.loads(r.stdout or "null")), (0, {"ok": True}), r.stderr)
                    after = json.loads((d / "tasks").read_text())
                    self.assertEqual({n: x for n, x in after.items() if n != "4"}, {n: x for n, x in every.items() if n != "4"})
                    every = after
                    sent.append([x["body"] for x in every["4"]["comments"] if x["body"].startswith("CW-NOTICE")])
                self.assertEqual([len(x) for x in sent], [1, 1, 2] if words else [0, 0, 0])
                for body in sent[-1]:
                    self.assertEqual(body, "CW-NOTICE @%s this task %s. The result is in the comment above." % (O.FOUNDER, words))

    def test_switch_as_last_seen(self):
        r = lambda event, conclusion: {"event": event, "conclusion": conclusion}
        self.assertEqual(O.seen_switch([r("issues", "skipped"), r("schedule", "success")]), "on")
        self.assertEqual(O.seen_switch([r("schedule", "failure"), r("workflow_dispatch", "skipped"), r("schedule", "success")]), "off")
        self.assertIsNone(O.seen_switch([r("issues", "success")]))

    def watch(self, github, todo, dry=False, **more):
        """cmd_watch with a switch that cannot be read, as with the workflow's own token. Returns its result and the calls in order."""
        A, calls = mock.patch.object, []
        with mock.patch.dict(os.environ, {"GITHUB_ACTIONS": github}), A(O, "switch", return_value=None), A(O, "read_lock", return_value=("x", lock())), A(O, "issues", return_value=todo), \
                A(O, "utcnow", return_value=NOW), A(O, "write_lock"), A(O, "move", side_effect=lambda n, x: calls.append((n, x))), \
                A(O, "next_check", side_effect=lambda: calls.append("timer")), A(O, "tell_finished"), A(O, "tell_refused"), A(O, "tell_standstill"), A(O, "settle"), A(O, "content", return_value="{}"), \
                A(O, "notify", side_effect=more.get("notify", lambda: calls.append("notice"))):
            try:
                return O.cmd_watch(argparse.Namespace(dry=dry)), calls
            except RuntimeError:
                return None, calls

    def test_recovery_on_github_does_not_ask_for_the_switch(self):
        q = [issue(2, "cw:queued")]
        out, calls = self.watch("true", q)
        self.assertEqual((out["action"], out["issue"]), ("start", 2))
        self.assertEqual(calls, [(2, "cw:go"), "notice", "timer"])
        out, calls = self.watch("", q)  # by hand the switch must read "on"
        self.assertEqual((out[1], calls), (3, []))
        self.assertEqual(self.watch("true", q, dry=True)[1], [])

    def test_a_failed_notice_does_not_stop_recovery(self):
        def fail():
            raise RuntimeError
        self.assertEqual(self.watch("true", [issue(2, "cw:queued")], notify=fail), (None, [(2, "cw:go"), "timer"]))  # and the next check is still called

    def test_beat_records_the_agent(self):
        with mock.patch.object(O, "mine", return_value=("x", held(4, 5))), mock.patch.object(O, "write_lock") as w:
            O.cmd_beat(argparse.Namespace(run="r", agent="qa-engineer", note="checking", stage=None))
        self.assertEqual((w.call_args.args[1]["agent"], w.call_args.args[1]["note"], w.call_args.args[1]["issue"]), ("qa-engineer", "checking", 4))

    def test_decision_is_written_down_and_priority_is_a_label(self):
        A = mock.patch.object
        with A(O, "cloud", return_value=False), A(O, "api", return_value=issue(4, "cw:review")) as api, A(O, "comment") as said_, A(O, "move") as move:
            O.cmd_decide(argparse.Namespace(issue=4, result="queued", note="once more"))
            said_.assert_called_once_with(4, "CW-DECISION queued\n\nonce more")
            move.assert_called_once_with(4, "cw:queued")
        written = body().split("\n", 2)[2]
        for first in (True, False):
            with tempfile.NamedTemporaryFile("w") as t, A(O, "api", side_effect=[[], {"number": 5}, []]) as api, A(O, "content", return_value="{}"):
                t.write(written), t.flush()
                O.cmd_add(argparse.Namespace(stream="office", title="t", body_file=t.name, first=first))
                self.assertEqual(api.call_args_list[1].args[2]["labels"], ["cw:task", "cw:queued"] + ["cw:first"] * first)
        with tempfile.NamedTemporaryFile("w") as t, A(O, "api", side_effect=[[], {"number": 5}, []]) as api, mock.patch.dict(O.C, on_hold=["product"]), A(O, "content", return_value="{}"):
            t.write(written), t.flush()
            O.cmd_add(argparse.Namespace(stream="product", title="t", body_file=t.name, first=False))  # whoever adds it: a stream on hold waits for the founder
            self.assertEqual(api.call_args_list[1].args[2]["labels"], ["cw:task", "cw:held"])

    def test_a_run_takes_the_next_queued_task_only_when_the_queue_stands_still(self):
        def claim(state, todo, sw=("on", True)):
            A = mock.patch.object
            with A(O, "cloud", return_value=True), A(O, "read_lock", return_value=("x", state)), A(O, "issues", return_value=todo), A(O, "utcnow", return_value=NOW), \
                    A(O, "office_switch", return_value=sw), A(O, "write_lock") as write, A(O, "move") as move, A(O, "run"), A(O, "content", return_value="{}"):
                r = O.cmd_claim(None)
            if isinstance(r, dict):
                move.assert_called_once_with(r["issue"], "cw:active")
                return r["issue"]
            self.assertEqual((r[1], write.called, move.called), (3, False, False))
        q = [issue(2, "cw:queued"), issue(9, "cw:queued", "cw:first")]
        self.assertEqual(claim(lock(), q), 9)
        self.assertEqual(claim(lock(), q + [issue(3, "cw:go")]), 3)
        used = lambda k: lock(attempts={"9": k})
        self.assertEqual(claim(used(O.LIM["attempts"] - 1), q), 9)
        self.assertIsNone(claim(used(O.LIM["attempts"]), q))  # the attempts limit holds on this path too
        for off in ("off", None):
            self.assertIsNone(claim(lock(), q, (off, True)))
        for state, todo in [(held(1, 5), q), (lock(), q + [issue(1, "cw:active")]), (lock(claims=[ago(9)] * O.LIM["runs"][0][1]), q),
                            (lock(), q + [issue(n, "cw:review") for n in range(5, 5 + O.LIM["open_reviews"])]), (lock(), [issue(2, "cw:queued", who="stranger")])]:
            self.assertIsNone(claim(state, todo))

    def test_approved_team(self):
        root = Path(O.__file__).parent.parent
        team = {"project-lead": "ACE", "developer": "NEO", "qa-engineer": "ECHO", "systems-architect": "ORION", "ui-ux-designer": "LUNA",
                "product-strategist": "NOVA", "security-cost-auditor": "GHOST", "operations": "PULSE"}
        files = {p.stem: p.read_text() for p in (root / ".claude/agents").glob("*.md")}
        self.assertEqual(set(files), set(team))
        for k, name in team.items():
            self.assertIn("\nname: %s\n" % k, files[k])  # the identifier the automation uses
            self.assertIn("You are %s, " % name, files[k])
            self.assertIn(OWN_TASK, files[k])
        self.assertEqual(team, O.TEAM)
        for text in (files["project-lead"], (root / ".claude/skills/office/SKILL.md").read_text()):  # the caller's side of the same rule
            self.assertRegex(text, r"reply answers the .*use none of it.*once more")
        for k in ("ace", "pulse", "office"):
            self.assertIn("\nname: %s\n" % k, (root / ".claude/skills" / k / "SKILL.md").read_text())


class GitHub:
    """Stands in for GitHub behind the `gh` command. It answers only the calls listed here. Git itself is real, with a local remote."""

    def __init__(self, *found):
        self.issues = {i["number"]: {"state": "open", **i} for i in found}
        self.comments, self.statuses, self.merges, self.pr, self.files, self.checks = {}, [], [], None, [], []
        self.tests, self.changed, self.fails = [{}], "cw", None  # fails: the start of a path that GitHub answers with an error, `left` times
        self.left = 10**6
        self.pulls, self.calls, self.main, self.tested = [], [], "2026-12-20T09:00:00Z", "2026-12-20T10:05:00Z"
        self.switch, self.runs, self.timers, self.pages, self.no_page, self.full = "on", [], [], [], False, -1  # switch None: the setting cannot be read
        self.committed = {}
        self.events, self.blobs, self.author = {}, {("office/grants.json", "main"): "{}"}, None  # blobs: (path, commit) -> text; author: who writes comments, the founder unless a test says so
        self.real = O.run

    def labels(self, n):
        return sorted(x["name"] for x in self.issues[n]["labels"] if x["name"] != "cw:task")

    def run(self, *a, data=None, ok=False):
        if a[0] != "gh":
            return self.real(*a, data=data, ok=ok)
        path = next(x for x in a if x.startswith("repos/"))[len("repos/" + O.REPO) + 1:]
        if path == "actions/variables/CW_OFFICE":
            return subprocess.CompletedProcess(a, 0 if self.switch else 1, (self.switch or '{"message": "Resource not accessible"}') + "\n", "")
        if self.fails and path.startswith(self.fails) and self.left:
            self.left -= 1
            raise RuntimeError("HTTP 502")
        missing = re.fullmatch(r"issues/(\d+)", path)
        if missing and int(missing[1]) not in self.issues:
            if not ok:
                raise RuntimeError("Not Found (HTTP 404)")
            return subprocess.CompletedProcess(a, 1, '{"message": "Not Found"}', "")
        r = self.call(a[a.index("--method") + 1] if "--method" in a else "GET", path, json.loads(data) if data else None)
        if isinstance(r, list):  # GitHub gives a list in pages of 100
            r = [r[i:i + 100] for i in range(0, len(r) or 1, 100)] if "--slurp" in a else r[:100]
        return subprocess.CompletedProcess(a, 0, json.dumps(r), "")

    def call(self, method, path, body):
        m = re.fullmatch(r"issues/(\d+)(?:/(labels|comments))?(?:/([\w:]+))?(\?per_page=100)?", path)
        n = int(m[1]) if m else None
        if method == "GET":
            if path == "issues?state=closed&labels=cw:task,cw:review&creator=%s&per_page=100" % O.FOUNDER:
                return [i for i in self.issues.values() if i["state"] == "closed" and "cw:review" in [x["name"] for x in i["labels"]]]
            if path == "issues?state=closed&labels=cw:task,cw:done&creator=%s&sort=updated&per_page=50" % O.FOUNDER:
                return [i for i in self.issues.values() if i["state"] == "closed" and "cw:done" in [x["name"] for x in i["labels"]]]
            e = re.fullmatch(r"issues/(\d+)/events\?per_page=100", path)
            if e:
                return self.events.get(int(e[1]), [])
            if path == "compare/%s...%s?per_page=1" % ("b" * 40, SHA):
                return {"merge_base_commit": {"sha": "m" * 40}}
            c = re.fullmatch(r"contents/(.+)\?ref=(\w+)", path)
            if c:
                data = self.blobs[urllib.parse.unquote(c[1]), c[2]]
                data = data if isinstance(data, bytes) else data.encode()
                return {"type": "file", "encoding": "base64", "sha": blob(data), "size": len(data), "content": base64.encodebytes(data).decode()}
            if path.startswith("issues?state=open&labels=cw:task&creator=%s&" % O.FOUNDER):
                return [i for i in self.issues.values() if i["state"] == "open"]  # an outsider's too: the code must not rely on the query
            if m and m[2] == "comments":
                return self.comments.get(n, [])
            if m and not m[2]:
                return self.issues[n]
            k = re.fullmatch(r"issues/comments/(\d+)", path)
            if k:
                return next(c for some in self.comments.values() for c in some if c.get("id") == int(k[1]))
            for e in ("schedule", "workflow_dispatch"):
                if path == "actions/workflows/cw-watch.yml/runs?event=%s&per_page=5" % e:
                    return {"workflow_runs": [r for r in self.runs if r["event"] == e]}
            if path == "actions/workflows/cw-timer.yml/runs?status=waiting&per_page=1":
                return {"workflow_runs": self.timers[-1:]}
            p = re.fullmatch(r"pulls\?state=all&head=%s:claude/cw-task-(\d+)&per_page=20" % O.FOUNDER, path)
            if p:
                return [x for x in self.pulls if x["head"]["ref"] == "claude/cw-task-" + p[1]]
            if re.fullmatch(r"commits\?sha=main&path=(cw|tests|autoeval|office/ci)&per_page=1", path):
                return [{"commit": {"committer": {"date": self.main if "=%s&" % self.changed in path else "2026-12-01T00:00:00Z"}}}]
            if path.startswith("commits/head") and "/" not in path[len("commits/"):]:
                return {"commit": {"committer": {"date": self.committed[path[len("commits/"):]]}}}
            if path == "commits/" + SHA:
                return {"commit": {"committer": {"date": "2026-12-20T10:00:00Z"}}}
            if path == "actions/workflows/cw-tests.yml/runs?head_sha=%s&per_page=20" % SHA:
                return {"workflow_runs": [{"id": 55, "event": "pull_request", "display_title": "T", "status": "completed", "created_at": self.tested, **x} for x in self.tests]}
            if path == "pulls?state=open&per_page=100":
                return [x for x in self.pulls if x["state"] == "open"]
            if path == "pulls/7":
                return self.pr
            one = re.fullmatch(r"pulls/(7[0-9])", path)
            if one:
                return next(x for x in self.pulls if x["number"] == int(one[1]))
            if path == "pulls/7/files?per_page=100":
                return self.files
            if path == "commits/%s/check-runs?per_page=100" % SHA:
                return {"check_runs": self.checks}
        if method == "DELETE" and m and m[2] == "labels":
            self.issues[n]["labels"] = [x for x in self.issues[n]["labels"] if x["name"] != m[3]]
            return []
        if method == "POST" and m and m[2] == "labels":
            self.issues[n]["labels"] += [{"name": x} for x in body["labels"]]
            self.events.setdefault(n, []).extend({"event": "labeled", "label": {"name": x}, "created_at": O.utcnow().isoformat()} for x in body["labels"])
            return []
        if method == "POST" and m and m[2] == "comments":
            return self.comments.setdefault(n, []).append({"id": 100 + sum(map(len, self.comments.values())), "user": {"login": self.author or O.FOUNDER}, "created_at": O.utcnow().isoformat(), "updated_at": O.utcnow().isoformat(), **body})
        k = re.fullmatch(r"issues/comments/(\d+)", path)
        if method == "PATCH" and k:
            return next(c for some in self.comments.values() for c in some if c.get("id") == int(k[1])).update(body)
        if method == "PATCH" and m and not m[2]:
            if body.get("state") == "closed":
                self.events.setdefault(n, []).append({"event": "closed"})
            return self.issues[n].update(body)
        if method == "GET" and path == "issues?state=all&labels=cw:task&creator=%s&per_page=100" % O.FOUNDER:
            return list(self.issues.values())
        if method == "POST" and path == "issues":
            if self.full == 0:
                raise RuntimeError("HTTP 502")
            self.full -= 1
            new = max(self.issues, default=0) + 1
            self.issues[new] = {"number": new, "state": "open", "user": {"login": O.FOUNDER}, **body, "labels": [{"name": x} for x in body["labels"]]}
            return self.issues[new]
        if method == "POST" and path == "actions/workflows/cw-timer.yml/dispatches":
            return self.timers.append(body)
        if method == "POST" and path == "actions/workflows/cw-board.yml/dispatches":
            if self.no_page:
                raise RuntimeError("refused")
            return self.pages.append(body)
        for w in ("gate", "tests", "watch"):
            if method == "POST" and path == "actions/workflows/cw-%s.yml/dispatches" % w:
                return self.calls.append((w, body))
        if method == "POST" and path == "statuses/" + SHA:
            return self.statuses.append(body)
        if method == "PUT" and path == "pulls/7/merge":
            return self.merges.append(body)
        raise AssertionError("GitHub was asked for %s %s" % (method, path))


def blob(data):
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def change(before, after, name="cw/web/app.js", status="modified"):
    """A file of a pull request as GitHub lists it, with the whole texts the gate reads."""
    patch = list(difflib.unified_diff(before.split("\n")[:-1], after.split("\n")[:-1], lineterm=""))[2:]
    plus, minus = (sum(x.startswith(k) for x in patch) for k in "+-")
    return {"filename": name, "status": status, "additions": plus, "deletions": minus, "patch": "\n".join(patch), "sha": blob(after.encode()), "before": before, "after": after}


def listed(x):
    return {k: v for k, v in x.items() if k not in ("before", "after")}


# The two real false alarms, the lines of cw/web/app.js as they were in ff69396 (#185) and 5460e27 (#187), cut down to a small file that stands by itself.
WORDS_185 = '''const brfSavedWords = hs => !hs.ok ? "Saved versions could not be read."  // #184: only what was just read
  : hs.rows.length ? `Current: version ${hs.rows[0].version}, saved ${fmtDate(hs.rows[0].created_at)}` : "No brief saved yet.";
'''
BEFORE_185 = '''function briefForm(brandId, project, briefs) {
  const scope = { brand: brandId, project: project.id };
  const foot = h("span", { class: "small muted", text: !hist.ok ? "Saved versions could not be read." : latest ? `Current: version ${latest.version}, saved ${fmtDate(latest.created_at)}` : "No brief saved yet." });
  return foot;
}
'''
AFTER_185 = WORDS_185 + BEFORE_185.replace(BEFORE_185.split("\n")[2], '  const foot = h("span", { class: "small muted", text: brfSavedWords(hist) });')
BEFORE_187 = AFTER_185
AFTER_187 = BEFORE_187.replace(WORDS_185, WORDS_185 + '''const brfAddressWords = hs => !hs.ok ? ""  // #186: the ?saved=N sentence; after a failed read the line below says so alone
  : hs.rows.length ? `The current saved version is ${hs.rows[0].version}.` : "No brief saved yet.";
''')


class Reader(unittest.TestCase):
    def test_what_each_character_is(self):
        for code, want in [("a='x//y';//z", "ccsssssscl" + "ll"), ('"\\"//";x', "ssssss" + "cc"), ("'a\\\nb'+1", "ssssss" + "cc"), ("'a\\\r\nb'", "sssssss"), ("a/*b*/c", "cbbbbbc"),
                           ("x=/a\\/[/]b/g;y", "ccrrrrrrrrrrcc"), ("a/b//c", "ccclll"), ("(a)/b//c", "ccccclll"), ("`a${`b${1}`}c`//d", ""),
                           ("//a\nb", "lllcc"), ("//a\rb", "lllcc"), ("//a\u2028b", "lllcc"), ("//a\u2029b", "lllcc"), ("return /'/", "cccccccrrr"), ("a.in/2//x", "cccccclll")]:
            with self.subTest(code):
                got, why = jsread.read(code)
                if "`" in code:  # nested templates: what is code between them is what matters
                    self.assertEqual((got[code.index("1")], got[-3:], got[0], got[code.index("b")], why), ("c", "lll", "t", "t", ""))
                else:
                    self.assertEqual((got, why), (want, ""))

    def test_where_it_is_not_sure(self):
        for code in ["a='x\n'", "a='x", "`x", "`${a`", "a=/x", "a=/x\n/", "a=/x/q", "/*x", "(a", "a)", "[a}", "x={}\n/a/.test(s)", "if (a) /x/.test(s)", "while (a) /x/.test(s)", "for (;;) /x/.test(s)",
                     "for await (x of y) /x/.test(s)", "a = 1\n/2", "a\r/2", "a\u2028/2", "a\u2029/2", "a /*\n*/ / 2", "a /*\u2028*/ / 2", "a // b\n/2", "f(x)\n/2", "x[0]\n/2", '"s"\n/2', "`t`\n/2", "1\n/2", "/r/\n/2", "`${a\n/2}`", "a\n/= 2", "a++ /2", "a-- /2", "a++ /2/ 1", "a-- /2/ 1", "x = yield /2/", "a = of /2", "<!-- x", "x --> y", "#!x", "@a", "//# sourceURL=x", "//@ x", "/*# x */", "a\\u0062=1", "\u00e9=1",
                     "a=1\x00", "a='\u202e'", "\ufeffa=1", "a='\u200b'", "// \u2066", "a\x0c=1", "a = 1 \u00a0"]:
            with self.subTest(code=code):
                got, why = jsread.read(code)
                self.assertIsNone(got, code)
                self.assertRegex(why, r", line \d+$")

    def test_every_page_script_is_read_to_its_end_or_reported(self):
        found = sorted((Path(O.__file__).parent.parent / "cw/web").glob("*.js"))
        read = [jsread.read(p.read_bytes().decode()) for p in found]
        for p, (got, why) in zip(found, read):
            self.assertTrue(len(got) == len(p.read_bytes().decode()) if got is not None else why, p.name)
        print("\npage scripts: %d, read to the end: %d, not sure: %s" % (len(found), sum(c is not None for c, _ in read), [p.name for p, (c, _) in zip(found, read) if c is None]))
        self.assertTrue(found)


class Rule(unittest.TestCase):
    def why(self, *files):
        return [x for x in O.risk(list(files)) if "touches" in x or "lines (limit" in x]

    def added(self, line, before="const a = 1;\n", **k):
        return self.why(change(before, before + line + "\n", **k))

    def test_the_two_real_false_alarms_are_low_risk(self):
        for before, after in ((BEFORE_185, AFTER_185), (BEFORE_187, AFTER_187)):
            x = change(before, after)
            self.assertEqual(O.risk([x]), [])
            self.assertIn('touches ""  //', O.risk([listed(x)])[0])  # by the raw lines it is still the false alarm

    def test_words_of_comments_touch_nothing(self):
        for line in ["// fetch the list again", "x(); // see https://example.org/a", "/* approve: POST /api/x/approve */", 'y = "a";  // then fetch', "y = 'a' // b", "y = `a` /* b */ // c",
                     '// an address like "//x.example"', "/* localStorage, innerHTML */ x = 1;", 'x("a") // "//b"', "/*\n  import the thing\n  eval(x)\n*/", 'x = "a"//b']:
            with self.subTest(line):
                self.assertEqual(self.added(line), [])

    def test_what_a_comment_excuses(self):
        """The rule itself, on one match: classes are of the line behind its sign."""
        self.assertIn(O.ADDRESS, O.C["merge"]["risky"])
        for name, pattern, classes, i, j, want in [
            ("in a comment", "x", "ccllll", 3, 6, True), ("partly code", "x", "ccllll", 2, 6, False), ("the sign alone", "x", "llll", 0, 1, False), ("sign and code", "x", "cccccc", 0, 5, False),
            ("sign and comment", "x", "bbbbbb", 0, 5, True), ("an address before a comment", O.ADDRESS, "sssccll", 3, 8, True), ("an address in text", O.ADDRESS, "sssss", 1, 4, False),
            ("not where the comment begins", O.ADDRESS, "clll", 1, 5, False), ("another pattern at a comment", "x", "sssccll", 3, 8, False), ("a block comment", O.ADDRESS, "sccbb", 1, 6, False)]:
            with self.subTest(name):
                self.assertEqual(O.excused(pattern, classes, i, j), want)

    def test_code_and_text_stay_consequential(self):
        for line in ['u = "//x";', 'u = "// x.example";', 'u = "//\tx";', 'u = "  //x";', 'u = "//" +', 'u = "// " + v;', 'u = "// x@y";', "u = `//x`;", "u = `a ${`//x`} b`;", 'u = `${v ? `${"//y"}` : 1}`;',
                     's = "/*"; fetch(u); // */', 's = "*/"; fetch(u);', "/['\"]/.test(s); u = '//x';", "/\\/\\//.test(s); fetch(u);", 'r = a / b / "//x";', "/* c */ fetch(u);", "// c\u2028fetch(u);",
                     "// c\rfetch(u);", "x = 1; // c\u2029eval(v)", "// fetch \u0041\nf\\u0065 = 1;", "// fetch\nu = 'x", "u = '//x' // c", "x = /* c */ location;", "/* c */ import x from './a.js'",
                     "  import x from './a.js'", '"//x" /* c */', 'x = api(/* c */ "u");', "// fetch" + " " * O.LONG]:
            with self.subTest(line):
                self.assertTrue(self.added(line))

    def test_a_line_end_may_stand_for_a_semicolon(self):
        """GHOST on 93f464f: JavaScript ends "var x" at the line end, so the "/" that follows opens a regular expression and what comes after it runs."""
        inside = "function f(s, u, nav) {\n%s\n}\n"
        for name, body in [("var", "var x\n/[/*]/.test(s); fetch(u) // */]"), ("let", "let x\n/[/*]/.test(s); fetch(u) // */]"), ("break to a label", "L: for (;;) { break L\n/[/*]/.test(s); fetch(u) // */]\n}"),
                           ("continue to a label", "L: for (;;) { continue L\n/[/*]/.test(s); fetch(u) // */]\n}"), ("over several lines", "var x\n/[/*]/.test(s)\nfetch(u)\nlocalStorage.setItem(u, s)\n// */]"),
                           ("a line end in a comment", "var x /*\n*/ /[/*]/.test(s); fetch(u) // */]"), ("another line end", "var x\u2028/[/*]/.test(s); fetch(u) // */]"),
                           ("an address", 'var x\n/"/.test(s); nav("//evil.example/p")')]:
            with self.subTest(name):
                code = inside % body
                self.assertIsNone(jsread.read(code)[0])
                self.assertTrue(self.why(change(inside % "", code)))
                self.assertTrue(self.why(change("", code, status="added")))

    def test_every_risky_line_stays_consequential_beside_a_comment(self):
        tree = ast.parse(Path(__file__).read_text())
        old = next(x for x in ast.walk(tree) if isinstance(x, ast.FunctionDef) and x.name == "test_lines_that_reach_further_than_the_page_need_the_founder")
        lines = ast.literal_eval(next(x for x in old.body if isinstance(x, ast.For)).iter)
        self.assertGreater(len(lines), 40)
        for line in lines:
            for text in (line, "/* a note */ " + line, line + " // a note", line + " /* a note */"):
                for before, after in (("x = 1;\n", "x = 1;\n" + text + "\n"), ("x = 1;\n" + text + "\n", "x = 1;\n")):  # added and removed
                    with self.subTest(text, removed=len(after) < len(before)):
                        self.assertTrue(self.why(change(before, after)))

    def test_a_comment_mark_changes_lines_nobody_touched(self):
        gap = "a = 1;\n" * 9
        for name, before, after in [("opens code", "/*\n" + gap + "fetch(u);\n" + gap + "*/\n", gap + "fetch(u);\n" + gap),
                                    ("takes code out", "x = 1;\n" + gap + "  state: 'approved',\n" + gap, "x = 1;\n/*\n" + gap + "  state: 'approved',\n" + gap + "*/\n"),
                                    ("one mark", "// /*\n" + gap + "fetch(u);\n" + gap + "// */\n", "/*\n" + gap + "fetch(u);\n" + gap + "// */\n"),
                                    ("into a template", "// x\n" + gap + 'u = "//h";\n', "x = `\n" + gap + 'u = "//h";`;\n')]:
            with self.subTest(name):
                self.assertTrue(self.why(change(before, after)))
        most = O.C["merge"]["max_lines"]
        many = "".join("a%d = 1;\n" % i for i in range(most))  # all different, so that the difference is only the two marks
        self.assertEqual(self.why(change("/*\n" + many + "*/\n", many)), ["%d changed lines (limit %d)" % (most + 2, most)])

    def test_what_does_not_fit_is_judged_raw(self):
        x = change("a = 1;\n" * 20, "a = 1;\n" * 2 + "// fetch\n" + "a = 1;\n" * 16 + "// fetch\n" + "a = 1;\n" * 2)
        self.assertEqual(O.risk([x]), [])
        lines = x["after"].split("\n")
        other = lambda side, i, text: "\n".join(x[side].split("\n")[:i] + [text] + x[side].split("\n")[i + 1:])
        for name, k in [("no before", {"before": None}), ("no after", {"after": None}), ("another added line", {"after": other("after", 2, "// eval")}), ("another context line", {"after": other("after", 1, "b = 2;"), "before": other("before", 1, "b = 2;")}),
                        ("another line between", {"after": other("after", 9, "b = 2;")}), ("a line more", {"after": "\n".join(lines) + "b\n"}), ("counts", {"additions": x["additions"] + 1}),
                        ("a header that lies", {"patch": x["patch"].replace("@@ -1,", "@@ -2,", 1)}),
                        ("a new side that lies", {"patch": x["patch"].replace(" +1,", " +2,", 1)}), ("a count that lies", {"patch": x["patch"].replace("-1,3 ", "-1,4 ", 1)}), ("a short hunk", {"patch": x["patch"].rsplit("\n", 1)[0]}), ("no hunk", {"patch": "+// fetch"}),
                        ("another kind of line", {"patch": x["patch"] + "\n?"}), ("not sure after", {"after": x["after"] + "`\n", "before": x["before"] + "`\n"}), ("not sure before", {"before": x["before"] + "(\n"})]:
            with self.subTest(name):
                self.assertEqual(len(self.why({**x, **k})), 1)
        x2 = change("a\nb\n", "a\nb\n// fetch\n")
        self.assertEqual(O.risk([x2]), [])  # the next one: the difference shows another untouched line than the files have
        self.assertEqual(len(self.why({**x2, "patch": x2["patch"].replace(" b", " d")})), 1)
        self.assertEqual(O.risk([change("a\n", "a\nb\n")]), [])
        self.assertEqual(O.risk([change("", "// fetch\n", status="added")]), [])
        self.assertTrue(self.why(change("a {}\n", "a {}\n// fetch\n", "cw/web/style.css")))  # CSS has no such comment
        self.assertEqual(self.why({**x, "before": x["before"] + "(\n"})[0], 'cw/web/app.js:3 touches "fetch" (\\bfetch\\b) in "// fetch" (not read as code: a bracket or template is left open, line 22)')
        long = change("a\n", "a\nfetch(u); // " + "x" * 300 + "\n")
        self.assertEqual(self.why(long), ['cw/web/app.js:2 touches "fetch" (\\bfetch\\b) in "%s"' % ("fetch(u); // " + "x" * 67)])


class Commands(unittest.TestCase):
    """The real commands, one after another, with a real claim branch: what one command writes down is what the next one decides by."""

    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        subprocess.run(["git", "init", "-q", "--bare", d.name + "/o"], check=True)
        subprocess.run(["git", "clone", "-q", d.name + "/o", d.name + "/a"], check=True, capture_output=True)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(d.name + "/a")
        self.now = NOW
        p = mock.patch.object(O, "utcnow", lambda: self.now)
        p.start()
        self.addCleanup(p.stop)

    def world(self, *found):
        self.hub = GitHub(*found)
        p = mock.patch.object(O, "run", self.hub.run)
        p.start()
        self.addCleanup(p.stop)

    def do(self, *a, **env):
        """(exit code, answer). claim, beat and finish run in the cloud, watch and gate in GitHub Actions."""
        env = {**({"GITHUB_ACTIONS": "true", "CW_OFFICE": "on"} if a[0] in ("watch", "gate") else {"CLAUDE_CODE_REMOTE": "true"}), **env}
        clean = {k: v for k, v in os.environ.items() if k not in ("GITHUB_ACTIONS", "CLAUDE_CODE_REMOTE", "CW_AUTOMERGE", "CW_OFFICE")}
        out = io.StringIO()
        with mock.patch.dict(os.environ, {**clean, **env}, clear=True), mock.patch.object(sys, "argv", ["control.py", *map(str, a)]), contextlib.redirect_stdout(out):
            code = O.main()
        return code, json.loads(out.getvalue())

    def later(self, **k):
        self.now += dt.timedelta(**k)

    def deliver(self, n, text="Delivered.", who=O.FOUNDER):
        """A comment on task n, as the founder's account writes it."""
        some = self.hub.comments.setdefault(n, [])
        i = 900 + sum(map(len, self.hub.comments.values()))
        some.append({"id": i, "user": {"login": who}, "body": text, "created_at": self.now.isoformat(), "updated_at": self.now.isoformat(),
                     "issue_url": "https://api.github.com/repos/%s/issues/%d" % (O.REPO, n)})
        return "https://github.com/%s/issues/%d#issuecomment-%d" % (O.REPO, n, i)

    def delivery(self, n, run_, text="Delivered.", who=O.FOUNDER):
        """The one form of a comment that counts, for a task that changes nothing."""
        return self.deliver(n, O.DELIVERY % (n, run_) + "\n\n" + text, who)

    def finish(self, run_, result="done"):
        s = O.read_lock()[1]
        if result != "blocked" and s["state"] == "held" and s["run"] == run_:  # there is something to show for it
            self.delivery(s["issue"], run_)
        return self.do("finish", "--run", run_, "--result", result, "--note", "n")

    def test_only_the_run_that_holds_the_claim_can_write(self):
        self.world(issue(1, "cw:go"), issue(2, "cw:queued"), issue(3, "cw:go", who="stranger"))
        code, a = self.do("claim")
        self.assertEqual((code, a["issue"], a["attempt"], self.hub.labels(1)), (0, 1, 1, ["cw:active"]))
        self.assertEqual(self.do("claim")[0], 3)
        self.assertEqual(self.do("beat", "--run", a["run"], "--agent", "developer")[0], 0)
        self.assertEqual((O.read_lock()[1]["state"], O.read_lock()[1]["agent"], O.read_lock()[1]["run"]), ("held", "developer", a["run"]))
        self.later(minutes=O.LIM["stale_min"])  # it falls silent; recovery starts the task again and another run takes it
        self.assertEqual(self.do("watch")[1]["action"], "restart")
        self.assertEqual((self.hub.labels(1), O.read_lock()[1]["state"]), (["cw:go"], "free"))
        code, b = self.do("claim")
        self.assertEqual((code, b["issue"], b["attempt"]), (0, 1, 2))
        before = O.read_lock(), json.dumps(self.hub.issues), json.dumps(self.hub.comments)
        self.assertEqual(self.finish(a["run"])[0], 3)
        self.assertEqual(self.do("beat", "--run", a["run"])[0], 3)
        self.assertEqual((O.read_lock(), json.dumps(self.hub.issues), json.dumps(self.hub.comments)), before)
        self.assertEqual(self.finish(b["run"]), (0, {"finished": 1, "next": 2, "why": "next in the queue"}))
        self.assertEqual((self.hub.issues[1]["state"], self.hub.labels(1), self.hub.labels(2), O.read_lock()[1]["state"]), ("closed", ["cw:done"], ["cw:go"], "free"))
        self.assertEqual(self.hub.comments[1][-1]["body"], "CW-RESULT done\n\nn")
        self.assertEqual(self.finish(b["run"])[0], 3)  # nothing is held any more

    def test_records_are_short(self):
        self.world(issue(1, "cw:go"))
        run_ = self.do("claim")[1]["run"]
        self.do("beat", "--run", run_, "--note", " ".join(["w"] * 25))
        self.do("beat", "--run", run_, "--note", "two\nlines")
        self.assertEqual(O.read_lock()[1]["note"], "two lines")
        for a in (("beat", "--note", " ".join(["w"] * 26)), ("beat", "--note", " "), ("finish", "--result", "done", "--note", " ".join(["w"] * 151))):
            with self.assertRaises(SystemExit) as e:
                self.do(a[0], "--run", run_, *a[1:])
            self.assertIn("facts only", str(e.exception))
        self.assertEqual((O.read_lock()[1]["state"], self.hub.labels(1)), ("held", ["cw:active"]))
        self.finish(run_)

    def test_a_silent_task_is_tried_twice_then_blocked(self):
        self.world(issue(1, "cw:go"))
        for k in range(1, O.LIM["attempts"] + 1):
            self.assertEqual(self.do("claim")[1].get("attempt"), k)
            self.later(minutes=O.LIM["stale_min"])
            self.assertEqual(self.do("watch")[1]["action"], "restart" if k < O.LIM["attempts"] else "block")
        self.assertEqual((self.hub.labels(1), self.do("claim")[0]), (["cw:blocked"], 3))
        self.assertIn("@%s this task is blocked" % O.FOUNDER, [c["body"] for c in self.hub.comments[1] if not c["body"].startswith(("CW-NOTICE", "CW-IDLE"))][-1])
        self.hub.issues[1]["labels"][1]["name"] = "cw:go"  # the founder tries again: the count starts anew
        self.assertEqual(self.do("claim")[1]["attempt"], 1)

    def test_no_run_starts_beyond_the_window(self):
        hours, most = O.LIM["runs"][0]
        self.world(issue(1, "cw:go"), *[issue(n, "cw:queued") for n in range(2, most + 4)])
        for n in range(1, most + 1):
            code, a = self.do("claim")
            self.assertEqual((code, a["issue"]), (0, n))
            before = O.read_lock()[1]
            self.assertEqual(self.do("beat", "--run", a["run"], "--agent", "developer", "--note", "x")[0], 0)
            self.assertEqual(O.read_lock()[1], {**before, "agent": "developer", "note": "x"})  # a sign of life changes nothing else
            self.assertEqual(self.finish(a["run"])[1]["next"], n + 1 if n < most else None)
        self.assertEqual((self.do("claim")[0], self.do("watch")[1]["action"], self.hub.labels(most + 1)), (3, "none", ["cw:queued"]))
        self.later(hours=hours)
        self.assertEqual(self.do("watch")[1]["action"], "start")
        self.assertEqual(self.do("claim")[1]["issue"], most + 1)

    def test_signs_of_life_keep_the_claim(self):
        self.world(issue(1, "cw:go"))
        r = self.do("claim")[1]["run"]
        for _ in range(5):
            self.later(minutes=O.LIM["stale_min"] - 1)
            self.assertEqual((self.do("watch")[1]["action"], self.do("claim")[0]), ("none", 3))
            self.assertEqual(self.do("beat", "--run", r)[0], 0)
        self.later(minutes=O.LIM["stale_min"])
        self.assertEqual(self.do("watch")[1]["action"], "restart")

    def test_a_stage_is_recorded_and_never_carried_over(self):
        self.world(issue(1, "cw:go"))
        r = self.do("claim")[1]["run"]
        self.do("beat", "--run", r, "--agent", "developer", "--stage", "testing", "--note", "x")
        self.assertEqual(O.read_lock()[1]["stage"], "testing")
        self.do("beat", "--run", r, "--agent", "developer", "--note", "y")
        self.assertNotIn("stage", O.read_lock()[1])
        self.do("beat", "--run", r, "--stage", "recording")
        self.finish(r)
        self.assertNotIn("stage", O.read_lock()[1])
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            self.do("beat", "--run", r, "--stage", "pretending")

    def test_the_founder_hears_once_when_the_office_works_again(self):
        """After a pause and after a stall, not when one task follows the other."""
        self.world(issue(1, "cw:go"), issue(2, "cw:queued"), issue(3, "cw:go", who="stranger"))
        bot = lambda n, body: self.hub.comments.setdefault(n, []).append({"user": {"login": "github-actions[bot]"}, "body": body, "created_at": self.now.isoformat().replace("+00:00", "Z")})
        mock.patch.object(O, "comment", bot).start()
        self.addCleanup(mock.patch.stopall)
        told = lambda n: [c["body"] for c in self.hub.comments.get(n, []) if c["body"].startswith("CW-RESUME")]
        self.do("claim"), self.do("notify", 1)
        self.assertEqual(told(1), [])  # the first run ever ends no pause
        self.finish(O.read_lock()[1]["run"], "blocked")
        self.later(minutes=O.PAUSE_MIN - 1)
        r = self.do("claim")[1]["run"]
        self.do("notify", 2)
        self.assertEqual(told(2), [])
        self.later(minutes=O.LIM["stale_min"])
        self.do("watch"), self.do("claim"), self.do("notify", 2), self.do("notify", 2), self.do("watch")
        self.assertEqual(told(2), ["CW-RESUME @%s the office works again, after recovery. It took up this task." % O.FOUNDER])
        self.finish(O.read_lock()[1]["run"], "blocked")
        self.later(minutes=130)
        self.hub.issues[2]["labels"] = [{"name": "cw:task"}, {"name": "cw:go"}]
        r = self.do("claim")[1]["run"]
        self.later(minutes=5)
        self.do("beat", "--run", r)
        self.do("notify", 3), self.do("notify", 2), self.do("watch")
        self.assertEqual(told(2)[1:], ["CW-RESUME @%s the office works again, after a pause of 2 h 10 min%s. It took up this task." % (O.FOUNDER, "")])
        self.assertEqual((told(3), told(1)), ([], []))
        self.finish(r, "blocked")  # another active task does not hold the claim, and words of others do not silence the mention
        self.later(minutes=40)
        self.hub.issues.update({n: {"state": "open", **issue(n, "cw:active" if n == 7 else "cw:go")} for n in (6, 7)})
        self.do("claim")
        for who in ("stranger", O.FOUNDER):
            self.hub.comments.setdefault(6, []).append({"user": {"login": who}, "body": "CW-RESUME @x", "created_at": self.now.isoformat()})
        self.do("notify", 7), self.do("notify", 6), self.do("notify", 6)
        self.assertEqual((told(7), len(told(6))), ([], 3))

    def test_what_counts_as_working_again(self):
        mine_ = lambda m, **k: held(4, m) | {"run": "new", **k}
        old = held(3, 200) | {"run": "old"}
        for name, history, want in [("next in line", [mine_(5), mine_(20), lock(at=ago(21), note="#3 review"), old], None), ("29 minutes", [mine_(5), mine_(20), lock(at=ago(49), note="#3 review"), old], None),
                                    ("30 minutes", [mine_(5), mine_(20), lock(at=ago(50), note="#3 review"), old], "after a pause of 0 h 30 min"), ("one repeated call", [mine_(20), lock(at=ago(22), note="kick #4: x"), lock(at=ago(43), note="#3 done"), old], None),
                                    ("calls for an hour", [mine_(20), lock(at=ago(22), note="kick #4: x"), lock(at=ago(82), note="#3 done"), old], "after a pause of 1 h 2 min"),
                                    ("stalled", [mine_(20), lock(at=ago(21), note="restart #4: x"), old], "after recovery"), ("nothing runs", [lock(), old], None), ("no history", [], None), ("first run", [mine_(5)], None)]:
            with self.subTest(name):
                got = O.resumed(history)
                self.assertEqual(got and got[0], want)
                self.assertTrue(got is None or got[1] == ago(20))

    def test_a_pause_names_its_cause(self):
        """The twelve hours before #193, a late start, a start nobody answered, a used share: each is told apart."""
        me, old = held(4, 1) | {"run": "new"}, held(3, 900) | {"run": "old"}
        free, start = lock(at=ago(731), note="#3 blocked"), lambda m, n=0, why="start #4: x": lock(at=ago(m), note=why, kicks={"4": {"n": n, "at": ago(m)}})
        full = lock(at=ago(731), note="#3 done", claims=[ago(735)] * O.LIM["runs"][0][1])
        for name, history, queued, want in [
                ("empty queue", [me, start(1), free, old], ago(2), "12 h 9 min without a task in the queue"),
                ("late start", [me, start(1), free, old], ago(731), "12 h 10 min queued but not started: a late check"),
                ("share used", [me, start(1), full, old], ago(800), "12 h 10 min queued but not started: the office's share of runs was used"),
                ("nobody answered", [me, start(91, 2, "kick #4: x"), start(151, 1, "kick #4: x"), start(171), free, old], ago(171), "9 h 20 min without a task in the queue; 2 h 50 min until a cloud run answered 3 calls: allowance used up or a late start"),
                ("queue time unknown", [me, start(1), free, old], None, None)]:
            with self.subTest(name):
                self.assertEqual(O.resumed(history, queued)[0], "after a pause of 12 h 10 min" + (" (%s)" % want if want else ""))
        self.assertIn("(12 h 10 min queued but not started: too many reviews were open)", O.resumed([me, start(1), free, old], ago(731), True)[0])

    def test_the_notice_after_a_pause_uses_the_records(self):
        """The newest queue label counts, and GitHub's own word that reviews were full, not a stranger's."""
        for who, words in [("github-actions[bot]", "too many reviews were open"), ("stranger", "a late check")]:
            with self.subTest(who):
                self.world(issue(1, "cw:go"))
                self.now = NOW
                self.finish(self.do("claim")[1]["run"])
                self.later(minutes=5)
                self.hub.comments[1].append({"user": {"login": who}, "body": "CW-IDLE reviews", "created_at": self.now.isoformat()})
                self.later(minutes=95)
                self.hub.issues[2] = {"state": "open", **issue(2, "cw:go")}
                at = lambda m: (self.now - dt.timedelta(minutes=m)).isoformat().replace("+00:00", "Z")
                self.hub.events = {2: [{"event": "labeled", "label": {"name": "cw:queued"}, "created_at": at(m)} for m in (300, 90)] + [{"event": "labeled", "label": {"name": "cw:active"}, "created_at": at(0)}]}
                self.do("claim")
                self.do("notify", 2, GITHUB_ACTIONS="true")
                self.assertEqual([c["body"] for c in self.hub.comments[2] if c["body"].startswith("CW-RESUME")],
                                 ["CW-RESUME @%s the office works again, after a pause of 1 h 40 min (0 h 10 min without a task in the queue; 1 h 30 min queued but not started: %s). It took up this task." % (O.FOUNDER, words)])
                O.run("git", "push", "-q", "origin", ":refs/heads/" + O.C["lock_branch"])

    def test_a_refused_start_is_named_as_the_cause(self):
        """#221, 29 December: refused at 09:22:15 for a missing permission and taken up at 10:26:44. The notice said "a late check"."""
        t = lambda x: "2026-12-29T%s+00:00" % x
        history = [held(221, 0) | {"at": t("10:26:44"), "run": "new"}, lock(at=t("02:10:44"), note="#218 done"), held(218, 0) | {"at": t("02:00:00"), "run": "old"}]
        said_ = lambda refused: O.resumed(history, t("09:21:50"), refused=refused)[0]
        self.assertIn("(7 h 11 min without a task in the queue; 1 h 4 min queued but not started: it had been refused for a missing file permission)", said_(O.refused_for(["grant"])))
        self.assertIn("1 h 4 min queued but not started: a late check", said_(""))
        self.assertEqual(O.refused_for(["dep:7", "depends:missing", "goal", "grant", "grants", "unread"]), "a dependency that is not met, a task text that does not pass the rules and a missing file permission")
        self.assertEqual([O.refused_for([c]) for c in ("circle:4", "depends:form", "never:x/y")], ["a dependency that is not met"] + ["a task text that does not pass the rules"] * 2)

    def test_the_notice_after_a_pause_names_a_recorded_refusal(self):
        """Only GitHub's own refusal, posted since the task's last assignment, counts; none of its text is repeated."""
        bot = "github-actions[bot]"
        for who, minutes_, words in [(bot, 90, "it had been refused for a missing file permission"), ("stranger", 90, "a late check"), (bot, 200, "a late check")]:
            with self.subTest((who, minutes_)):
                self.world(issue(1, "cw:go"))
                self.now = NOW
                self.finish(self.do("claim")[1]["run"])
                self.later(minutes=100)
                self.hub.issues[2] = {"state": "open", **issue(2, "cw:go")}
                at = lambda m: (self.now - dt.timedelta(minutes=m)).isoformat().replace("+00:00", "Z")
                self.hub.comments[2] = [{"user": {"login": who}, "body": "CW-REFUSED grant\n\n@x this task is not started: SECRET.", "created_at": at(minutes_ - 1)}]
                self.hub.events = {2: [{"event": "labeled", "label": {"name": n}, "created_at": at(m)} for n, m in (("cw:active", 150), ("cw:queued", 90))]}
                self.do("claim")
                self.do("notify", 2, GITHUB_ACTIONS="true")
                self.assertEqual([c["body"] for c in self.hub.comments[2] if c["body"].startswith("CW-RESUME")],
                                 ["CW-RESUME @%s the office works again, after a pause of 1 h 40 min (0 h 10 min without a task in the queue; 1 h 30 min queued but not started: %s). It took up this task." % (O.FOUNDER, words)])
                O.run("git", "push", "-q", "origin", ":refs/heads/" + O.C["lock_branch"])

    def test_notices_come_from_github_once_and_only_when_due(self):
        bot = "github-actions[bot]"
        put = lambda n, who, body: self.hub.comments.setdefault(n, []).append({"user": {"login": who}, "body": body, "created_at": self.now.isoformat()})
        told = lambda n, word: sum(c["user"]["login"] == bot and c["body"].startswith(word) for c in self.hub.comments.get(n, []))
        watch = lambda: self.do("watch")
        with mock.patch.object(O, "comment", lambda n, body: put(n, bot, body)):
            self.world(issue(1, "cw:go"))
            r = self.do("claim")[1]["run"]
            self.finish(r, "review")
            with mock.patch.object(O, "merges_itself", lambda n: True):
                watch()
            self.assertEqual(told(1, "CW-IDLE"), 0)  # its change may still merge by itself
            put(1, "stranger", "CW-IDLE empty"), put(1, O.FOUNDER, "CW-IDLE empty")
            watch(), watch()
            self.assertEqual(told(1, "CW-IDLE empty"), 1)  # others cannot silence it, and it is told once
            q = [issue(n, "cw:review") for n in range(20, 20 + O.LIM["open_reviews"])] + [issue(30, "cw:queued")]
            self.hub.issues.update({i["number"]: {"state": "open", **i} for i in q})
            watch(), watch()
            self.assertEqual((told(1, "CW-IDLE empty"), told(1, "CW-IDLE reviews")), (1, 1))  # another cause is told too
            for i in q:
                del self.hub.issues[i["number"]]
            self.hub.issues[1] = {"state": "open", **issue(1, "cw:go")}
            self.later(minutes=60)
            self.finish(self.do("claim")[1]["run"], "review")
            watch()
            self.assertEqual(told(1, "CW-IDLE empty"), 2)  # the next pause is told again
            # finished without a change to merge
            z = lambda h: (self.now - dt.timedelta(hours=h)).isoformat().replace("+00:00", "Z")
            for n, who, hours, by, want in [(41, O.FOUNDER, 1, None, 1), (42, "stranger", 1, None, 0), (43, O.FOUNDER, 25, None, 0), (44, O.FOUNDER, 23, "stranger", 1), (45, O.FOUNDER, 1, bot, 1)]:
                self.hub.issues[n] = {**issue(n, "cw:done"), "state": "closed", "closed_at": z(hours)}
                put(n, who, "CW-RESULT done")
                if by:
                    put(n, by, "CW-DONE @x")
                watch()
                self.assertEqual(told(n, "CW-DONE"), want, n)
            # one notice in trouble does not stop the others
            self.hub.issues[46] = {**issue(46, "cw:done"), "state": "closed", "closed_at": z(1)}
            put(46, O.FOUNDER, "CW-RESULT done")
            with mock.patch.object(O, "notify", side_effect=RuntimeError("GitHub")), self.assertRaises(RuntimeError):
                watch()
            self.assertEqual(told(46, "CW-DONE"), 1)

    def test_an_unanswered_start_is_told_after_an_hour(self):
        self.world(issue(1, "cw:queued"))
        said_ = lambda: sum("No cloud run answered" in c["body"] for c in self.hub.comments.get(1, []))
        at = []
        for m in range(0, 181, 5):
            self.do("watch")
            at.append(said_())
            self.later(minutes=5)
        first = 5 * at.index(1)
        self.assertTrue(55 <= first <= 65, first)
        self.assertEqual(at[-1], 1)

    def test_a_standstill_is_told_once_with_its_cause(self):
        bot = lambda n, body: self.hub.comments.setdefault(n, []).append({"user": {"login": "github-actions[bot]"}, "body": body, "created_at": self.now.isoformat()})
        self.world(issue(1, "cw:go"), issue(2, "cw:held"))
        told = lambda n: [c["body"] for c in self.hub.comments.get(n, []) if c["body"].startswith(("CW-IDLE", "CW-DONE"))]
        r = self.do("claim")[1]["run"]
        with mock.patch.object(O, "comment", bot):
            self.do("watch")
            self.assertEqual(told(1), [])  # it works
        self.finish(r, "done")
        self.hub.issues[1]["closed_at"] = self.now.isoformat().replace("+00:00", "Z")
        with mock.patch.object(O, "comment", bot):
            self.do("watch"), self.do("watch")
        self.assertEqual(told(1), ["CW-DONE @%s this task is finished. The result is in the comment above." % O.FOUNDER,
                                   "CW-IDLE empty\n\n@%s the office stands still: no task is queued and 1 are on hold. It starts again when one is." % O.FOUNDER])
        q, most = issue(8, "cw:queued"), O.LIM["open_reviews"]
        full = lock(claims=[ago(1)] * O.LIM["runs"][0][1])
        for name, state, todo, want in [("works", held(1, 5), [], None), ("starts", lock(), [q], None), ("called", lock(kicks={"8": {"n": 0, "at": ago(1)}}), [], None), ("goes", lock(), [issue(8, "cw:go")], None), ("called, then put on hold", lock(kicks={"8": {"n": 0, "at": ago(O.LIM["unclaimed_min"])}}), [issue(8, "cw:go", "cw:held")], "empty"),
                                        ("empty", lock(), [issue(8, "cw:blocked")], "empty"), ("share", full, [q], "share"), ("reviews", lock(), [q] + [issue(n, "cw:review") for n in range(20, 20 + most)], "reviews"),
                                        ("a stranger's", lock(), [issue(8, "cw:queued", who="stranger")], "empty")]:
            with self.subTest(name):
                self.assertEqual((O.standstill(state, todo, NOW) or [None])[0], want)

    def test_work_outside_the_queue_is_one_record_renewed_in_place(self):
        self.world(issue(1, "cw:queued"))
        self.hub.comments[196] = [{"id": 1, "user": {"login": "stranger"}, "body": 'OFFICE-WORK {"agent": "qa-engineer", "state": "working"}', "created_at": ago(1)}, {"id": 2, "user": {"login": O.FOUNDER}, "body": "OFFICE-WORK broken", "created_at": ago(1)}]
        say = lambda who, state, note="n": self.do("work", "--on", 196, "--agent", who, "--state", state, "--note", note)[1]["renewed"]
        self.assertEqual([say("qa-engineer", "reviewing"), say("developer", "working"), say("qa-engineer", "testing"), say("qa-engineer", "done"), say("qa-engineer", "reviewing")], [False, False, True, True, False])
        mine_ = [json.loads(c["body"][12:]) for c in self.hub.comments[196][2:]]
        for c in self.hub.comments[196][2:]:  # what a cloud session adds to every comment
            c["body"] += "\n\n---\n_Generated by [Claude Code](https://claude.ai/code)_"
        self.assertEqual((say("qa-engineer", "done"), len(self.hub.comments[196])), (True, 5))
        self.assertEqual([(w["agent"], w["state"]) for w in mine_], [("qa-engineer", "done"), ("developer", "working"), ("qa-engineer", "reviewing")])
        self.assertIsNone(O.read_lock()[0])  # the claim is never touched
        with self.assertRaises(SystemExit):
            say("developer", "working", "word " * (O.C["silent"]["beat_words"] + 1))
        with self.assertRaises(SystemExit):
            say("developer", "working", "for @somebody")
        for f in (Path(O.__file__).parent.parent / ".claude/agents").glob("*.md"):
            self.assertIn("control.py work --agent %s --on" % f.stem, f.read_text())

    def test_the_next_check_is_called_only_while_time_matters(self):
        most = O.LIM["open_reviews"]
        for name, todo, wanted in [("nothing", [], 0), ("starts the queue", [issue(1, "cw:queued")], 1), ("waits for a run", [issue(1, "cw:go")], 1), ("blocked", [issue(1, "cw:blocked")], 0),
                                   ("reviews full", [issue(1, "cw:queued")] + [issue(n, "cw:review") for n in range(5, 5 + most)], 0), ("stranger", [issue(1, "cw:go", who="stranger")], 0)]:
            with self.subTest(name):
                self.world(*todo)
                self.do("watch", "--dry")
                self.assertEqual(self.hub.timers, [])
                self.do("watch"), self.do("watch")
                self.assertEqual(self.hub.timers, [{"ref": "main"}] * wanted)  # one timer at a time
                O.run("git", "push", "-q", "origin", ":refs/heads/" + O.C["lock_branch"], ok=True)
        self.assertTrue(O.goes_on(held(1, 5), []))
        full = lock(claims=[ago(1)] * O.LIM["runs"][0][1])
        self.assertTrue(O.goes_on(full, [issue(1, "cw:queued")]))  # the window frees up by itself

    def test_long_discussions_are_read_to_the_end(self):
        talk = [{**said("x"), "id": n} for n in range(100)]
        self.world(issue(1, "cw:review"))
        self.hub.comments = {1: [said("CW-RESULT review")] + talk + [said("CW-NOTICE @x", who="github-actions[bot]")]}
        self.do("notify", 1)
        self.assertEqual(len(self.hub.comments[1]), 102)
        self.world()
        self.hub.pr, self.hub.files, self.hub.checks = pr(title="T"), [f("docs/NEW_ACCEPTANCE.md")], [check()]
        self.hub.comments = {7: [QA] + talk + [said("CW-QA FAIL " + SHA)]}
        self.assertEqual(self.do("gate", 7, "--dry")[1]["state"], "failure")

    def test_the_office_switch_decides(self):
        seen = lambda event, conclusion, at: {"event": event, "conclusion": conclusion, "created_at": at}
        on, off = seen("schedule", "success", "1"), seen("workflow_dispatch", "skipped", "2")
        for switch, runs, starts in [("on", [], True), ("on", [off], True), ("off", [on], False), ("paused", [on], False), (None, [on], True), (None, [on, off], False),
                                     (None, [off, {**on, "created_at": "3"}], True), (None, [seen("schedule", "failure", "1")], False), (None, [], False)]:
            with self.subTest(switch=switch, runs=runs):
                self.world(issue(1, "cw:queued"))
                self.hub.switch, self.hub.runs = switch, runs
                code, r = self.do("claim")
                if starts:
                    self.assertEqual((code, r["issue"], self.hub.labels(1)), (0, 1, ["cw:active"]))
                    O.run("git", "push", "-q", "origin", ":refs/heads/" + O.C["lock_branch"])
                else:
                    self.assertEqual((code, self.hub.labels(1), O.read_lock()[0]), (3, ["cw:queued"], None))
                    self.assertIn("switched off", r["why"])
                self.world(issue(1, "cw:queued"))
                self.hub.switch, self.hub.runs = switch, runs
                code, r = self.do("watch", GITHUB_ACTIONS="")  # by hand, only the setting itself counts
                self.assertEqual((code, r["action"], self.hub.labels(1)), (0, "start", ["cw:go"]) if switch == "on" else (3, "none", ["cw:queued"]))
                O.run("git", "push", "-q", "origin", ":refs/heads/" + O.C["lock_branch"], ok=True)

    def test_a_command_that_is_overtaken_changes_nothing(self):
        """Another run takes the claim after this command has read it and before it writes."""
        def overtaken(*command):
            real, done = O.issues, []
            earlier = 1 if command[0] == "watch" else 0  # watch first looks for merged work, which writes no claim

            def late():
                found = real()
                done.append(1)
                if len(done) == earlier + 1:
                    tip, s = O.read_lock()
                    O.write_lock(tip, {**s, "state": "held", "issue": 1, "run": "other"})
                return found
            with mock.patch.object(O, "issues", late):
                return self.do(*command)
        for command, label in (("claim", "cw:go"), ("claim", "cw:queued"), ("watch", "cw:queued")):
            with self.subTest(command, label=label):
                self.world(issue(1, label))
                self.assertEqual(overtaken(command)[0], 3)
                self.assertEqual((O.read_lock()[1]["run"], self.hub.labels(1)), ("other", [label]))
                O.run("git", "push", "-q", "origin", ":refs/heads/" + O.C["lock_branch"])
        self.world(issue(1, "cw:go"), issue(2, "cw:queued"))
        r = self.do("claim")[1]["run"]
        self.delivery(1, r)
        self.assertIsNone(overtaken("finish", "--run", r, "--result", "done", "--note", "n")[1]["next"])
        self.assertEqual((O.read_lock()[1]["run"], self.hub.labels(2)), ("other", ["cw:queued"]))

    def test_other_tasks_keep_their_attempts(self):
        self.world(issue(1, "cw:go"), issue(2, "cw:queued"))
        O.write_lock(None, {**json.loads(json.dumps(O.EMPTY)), "attempts": {"9": 1}})
        tries = lambda: O.read_lock()[1]["attempts"]
        r = self.do("claim")[1]["run"]
        self.do("beat", "--run", r)
        self.assertEqual(tries(), {"1": 1, "9": 1})
        self.later(minutes=O.LIM["stale_min"])
        self.assertEqual((self.do("watch")[1]["action"], tries()), ("restart", {"1": 1, "9": 1}))
        self.assertEqual(self.finish(self.do("claim")[1]["run"], "blocked")[1]["next"], 2)
        self.assertEqual((tries(), self.hub.labels(1), self.hub.issues[1]["state"]), ({"9": 1}, ["cw:blocked"], "open"))

    def test_recovery_does_not_forget_the_runs(self):
        most = O.LIM["runs"][0][1]
        self.world(issue(1, "cw:go"))
        O.write_lock(None, {**json.loads(json.dumps(O.EMPTY)), "claims": [NOW.isoformat()] * (most - 1)})
        self.assertEqual(self.do("claim")[0], 0)
        self.later(minutes=O.LIM["stale_min"])
        self.assertEqual(self.do("watch")[1]["action"], "restart")
        self.assertEqual((self.do("claim")[0], len(O.read_lock()[1]["claims"])), (3, most))

    def test_a_wake_up_nobody_took_is_repeated_ever_later(self):
        self.world(issue(1, "cw:go"))
        self.assertEqual(self.do("watch", "--dry")[1]["action"], "note")
        self.assertIsNone(O.read_lock()[0])  # --dry writes nothing
        self.assertEqual(self.do("watch")[1]["action"], "note")
        for wait in (20, 40, 80, 120, 120):
            self.later(minutes=wait - 1)
            self.assertEqual(self.do("watch")[1]["action"], "none")
            self.later(minutes=1)
            self.assertEqual((self.do("watch")[1]["action"], self.hub.labels(1)), ("kick", ["cw:go"]))
        self.assertEqual(len([c for c in self.hub.comments[1] if "No cloud run answered 3 calls" in c["body"]]), 1)

    def test_waiting_reviews_stop_the_queue(self):
        most = O.LIM["open_reviews"]
        self.world(issue(1, "cw:go"), *[issue(n, "cw:queued") for n in range(2, most + 2)])
        for n in range(1, most + 1):
            r = self.finish(self.do("claim")[1]["run"], "review")
            self.assertEqual(r[1]["next"], n + 1 if n < most else None)
        self.assertEqual((r[1]["next"], self.do("claim")[0], self.hub.labels(most + 1), self.hub.issues[1]["state"]), (None, 3, ["cw:queued"], "open"))

    def test_a_late_list_from_github_does_not_mislead_finish(self):
        for result, reviews, starts in [("done", 0, True), ("done", O.LIM["open_reviews"] - 1, True), ("blocked", O.LIM["open_reviews"] - 1, True), ("review", O.LIM["open_reviews"] - 2, True), ("review", O.LIM["open_reviews"] - 1, False)]:
            with self.subTest(result, reviews=reviews):
                self.world(issue(1, "cw:go"), issue(2, "cw:queued"), *[issue(n, "cw:review") for n in range(5, 5 + reviews)])
                run_ = self.do("claim")[1]["run"]
                late = json.loads(json.dumps(list(self.hub.issues.values())))
                with mock.patch.object(O, "issues", lambda: late):
                    self.assertEqual(self.finish(run_, result)[1]["next"], 2 if starts else None)

    def checked(self, files, comments, **k):
        """Task 9 with pull request 7, looked at by ECHO at 10:20 and passed at 10:30."""
        O.run("git", "push", "-q", "origin", ":refs/heads/" + O.C["lock_branch"], ok=True)
        self.world(task_issue(**k), issue(10, "cw:queued"))
        self.now = dt.datetime(2026, 12, 20, 10, 20, tzinfo=dt.timezone.utc)
        O.write_lock(None, lock(state="free", agent="qa-engineer", issue=9))
        self.now += dt.timedelta(minutes=15)
        at = lambda c: {**c, "created_at": "2026-12-20T10:30:00Z", "updated_at": "2026-12-20T10:30:00Z" if c["created_at"] == c["updated_at"] else "2026-12-20T10:31:00Z"}
        self.hub.pr = pr(title="T", number=7, state="open", merged_at=None, base={"ref": "main"})
        self.hub.pulls, self.hub.files, self.hub.checks = [self.hub.pr], files, [check()]
        self.hub.comments = {7: [at(c) for c in comments], 9: [at(said("CW-RESULT review\n\nn"))]}

    def merged(self):
        self.hub.pr.update(state="closed", merged_at="2026-12-20T10:36:00Z", merge_commit_sha="c" * 40)

    def test_after_a_merge_the_task_closes_and_the_next_one_starts(self):
        small = [f("docs/NEW_ACCEPTANCE.md")]
        self.checked(small, [QA])
        self.do("gate", 7, CW_AUTOMERGE="on")
        self.assertEqual(self.hub.calls, [("watch", {"ref": "main"})])
        self.merged()
        self.do("watch", CW_AUTOMERGE="on")
        self.assertEqual((self.hub.labels(9), self.hub.issues[9]["state"], self.hub.labels(10)), (["cw:done"], "closed", ["cw:go"]))
        self.assertEqual([c["body"] for c in self.hub.comments[9][1:]], ["CW-MERGED #7 as cccccccccccc"])
        self.do("watch", CW_AUTOMERGE="on")
        self.assertEqual(len(self.hub.comments[9]), 2)
        self.checked(small, [QA])  # a stranger's pull request or one closed without a merge settles nothing
        self.merged()
        for k in ({"user": {"login": "stranger"}}, {"merged_at": None}, {"base": {"ref": "other"}}):
            self.hub.pulls = [{**self.hub.pr, **k}]
            self.do("watch")
            self.assertEqual(self.hub.labels(9), ["cw:review"])

    def test_the_founder_is_asked_only_when_the_office_cannot_merge(self):
        small, big = [f("docs/NEW_ACCEPTANCE.md")], [f("cw/store.py", "modified")]
        for name, files, comments, switch, late, asked in [("merges itself", small, [QA], "on", 0, 0), ("checks still open", small, [], "on", 0, 0), ("open for too long", small, [], "on", 61, 1),
                                                           ("consequential", big, [QA], "on", 0, 1), ("QA failed", small, [said("CW-QA FAIL " + SHA)], "on", 0, 1), ("switched off", small, [QA], "off", 0, 1),
                                                           ("on for this task", small, [QA], "#9 until 2026-12-20T12:00Z", 0, 0), ("on for another task", small, [QA], "#10 until 2026-12-20T12:00Z", 0, 1),
                                                           ("its time is over", small, [QA], "#9 until 2026-12-20T10:30Z", 0, 1), ("too far ahead", small, [QA], "#9 until 2027-12-20T12:00Z", 0, 1)]:
            with self.subTest(name):
                self.checked(files, comments)
                self.later(minutes=late)
                self.do("notify", 9, GITHUB_ACTIONS="true", CW_AUTOMERGE=switch)
                self.assertEqual(sum(c["body"].startswith("CW-NOTICE") for c in self.hub.comments[9]), asked)
        self.checked(small, [QA])
        self.hub.pulls = []
        self.do("notify", 9, GITHUB_ACTIONS="true", CW_AUTOMERGE="on")
        self.assertEqual(sum(c["body"].startswith("CW-NOTICE") for c in self.hub.comments[9]), 1)

    def test_a_newer_main_is_tested_again_before_the_merge(self):
        for switch, wanted in (("on", [("tests", {"ref": "claude/cw-task-9", "inputs": {"pr": "7"}})]), ("off", [])):
            self.checked([f("docs/NEW_ACCEPTANCE.md")], [QA])
            self.hub.main = "2026-12-20T10:06:00Z"
            self.assertEqual(self.do("gate", 7, CW_AUTOMERGE=switch)[1]["state"], "pending")
            self.assertEqual((self.hub.calls, self.hub.merges), (wanted, []))
        for path in ("tests", "autoeval", "office/ci"):
            self.hub.changed = path
            self.assertEqual(self.do("gate", 7, CW_AUTOMERGE="off")[1]["test_again"], True, path)
        self.hub.changed = "cw"
        new = {"id": 56, "event": "workflow_dispatch", "display_title": "cw-tests with main: 7", "created_at": "2026-12-20T10:07:00Z"}
        self.hub.tests = [{**new, "status": "in_progress"}, {}]
        for _ in range(3):
            self.do("gate", 7, CW_AUTOMERGE="on")
        self.assertEqual((self.hub.calls, self.hub.merges), ([], []))  # one is under way: not started again
        self.hub.checks.append({**check(i=2), "details_url": "https://github.com/x/actions/runs/56/job/9"})
        for title in ("cw-tests with main: 8", "cw-tests"):  # a run by hand tested the branch alone
            self.hub.tests = [{**new, "display_title": title}, {}]
            self.do("gate", 7, CW_AUTOMERGE="on")
            self.assertEqual(self.hub.merges, [])
        self.hub.tests = [new, {}]
        self.do("gate", 7, CW_AUTOMERGE="on")
        self.assertEqual(len(self.hub.merges), 1)

    def test_recovery_does_not_depend_on_pull_requests(self):
        self.checked([f("docs/NEW_ACCEPTANCE.md")], [QA])
        self.hub.issues[1] = {"state": "open", **issue(1, "cw:active")}
        tip, s = O.read_lock()
        O.write_lock(tip, {**s, "state": "held", "issue": 1, "run": "r", "agent": "developer", "attempts": {"1": 1}})
        self.later(minutes=95)
        self.hub.fails = "pulls?"
        with self.assertRaises(RuntimeError):  # visible as a failed run, after the work
            self.do("watch", CW_AUTOMERGE="on")
        self.assertEqual((self.hub.labels(1), self.hub.timers), (["cw:go"], [{"ref": "main"}]))

    def test_a_failure_only_in_closing_merged_tasks_is_visible_and_costs_nothing(self):
        self.checked([f("docs/NEW_ACCEPTANCE.md")], [QA])
        self.hub.issues[8] = {"state": "open", **issue(8, "cw:review")}
        self.merged()
        self.hub.fails, self.hub.left = "pulls?state=all&head=%s:claude/cw-task-8" % O.FOUNDER, 1
        with self.assertRaises(RuntimeError):
            self.do("watch", CW_AUTOMERGE="on")
        self.assertEqual((self.hub.labels(9), self.hub.labels(10)), (["cw:done"], ["cw:go"]))  # the task beside it is closed and the next one starts

    def test_notices_do_not_depend_on_the_gate(self):
        for fails in ("pulls/7", "pulls?", "commits/", "commits?", "actions/workflows/cw-tests.yml", "issues/9/comments"):
            with self.subTest(fails):
                self.checked([f("docs/NEW_ACCEPTANCE.md")], [QA])
                self.hub.issues[12] = {"state": "open", **issue(12, "cw:blocked")}
                self.hub.comments[12] = [said("CW-RESULT blocked\n\nn")]
                self.hub.fails = fails
                with contextlib.suppress(RuntimeError):
                    self.do("watch", CW_AUTOMERGE="on")
                told = lambda n: sum(c["body"].startswith("CW-NOTICE") for c in self.hub.comments[n])
                self.assertEqual((told(12), told(9)), (1, 0 if "issues" in fails else 1))

    def test_an_unknown_merge_keeps_the_timer(self):
        self.checked([f("docs/NEW_ACCEPTANCE.md")], [QA])
        del self.hub.issues[10]
        self.hub.fails = "commits/"
        with self.assertRaises(RuntimeError):
            self.do("watch", CW_AUTOMERGE="on")
        self.assertEqual(self.hub.timers, [{"ref": "main"}])

    def test_one_pull_request_in_trouble_does_not_stop_the_others(self):
        self.checked([f("docs/NEW_ACCEPTANCE.md")], [QA])
        self.hub.issues[8] = {"state": "open", **issue(8, "cw:review")}
        self.hub.pulls.append({**self.hub.pr, "number": 6, "head": {**self.hub.pr["head"], "ref": "claude/cw-task-8"}})  # pulls/6 has no answer
        self.hub.fails = "pulls/6"
        with self.assertRaises(RuntimeError):
            self.do("gate", CW_AUTOMERGE="on")
        self.assertEqual(len(self.hub.merges), 1)

    def test_a_run_without_a_number_looks_at_open_office_changes_too(self):
        self.world()
        of = lambda n, ref, **k: {"number": n, "state": "open", "user": {"login": O.FOUNDER}, "head": {"ref": ref}, "base": {"ref": "main"}, "merged_at": None, **k}
        self.hub.pulls = [of(11, "office/x"), of(12, "office/y", user={"login": "stranger"}), of(13, "other"), of(14, "office/z")]
        with mock.patch.object(O, "look", side_effect=lambda n, dry: {"n": n}) as seen:
            self.do("gate")
        self.assertEqual([c.args[0] for c in seen.call_args_list], [11, 14])

    def test_a_late_failure_is_told_and_nothing_calls_itself_in_circles(self):
        self.checked([f("docs/NEW_ACCEPTANCE.md")], [QA])
        del self.hub.issues[10]
        self.hub.checks = []
        self.do("watch", CW_AUTOMERGE="on")
        self.assertEqual((self.hub.calls, len(self.hub.timers)), ([("gate", {"ref": "main"})], 1))  # the next look is sure while the merge is open
        self.hub.calls, self.hub.timers, self.hub.checks = [], [], [check("failure")]
        self.do("gate", 7, CW_AUTOMERGE="on")
        self.assertEqual(self.hub.calls, [("watch", {"ref": "main"})])
        self.hub.calls = []
        self.do("watch", CW_AUTOMERGE="on")
        self.assertEqual((sum(c["body"].startswith("CW-NOTICE") for c in self.hub.comments[9]), self.hub.calls, self.hub.timers), (1, [], []))
        self.do("gate", CW_AUTOMERGE="on")
        self.assertEqual(self.hub.calls, [])

    def test_a_second_pull_request_is_not_settled_by_the_first(self):
        self.checked([f("docs/NEW_ACCEPTANCE.md")], [QA])
        self.hub.pulls = [{**self.hub.pr, "number": 6, "state": "closed", "merged_at": "2026-12-19T10:36:00Z", "merge_commit_sha": "d" * 40}, self.hub.pr]
        self.do("watch", CW_AUTOMERGE="on")
        self.assertEqual((self.hub.labels(9), self.hub.issues[9]["state"]), (["cw:review"], "open"))

    def test_a_missed_event_is_made_up_for(self):
        self.checked([f("docs/NEW_ACCEPTANCE.md")], [QA])
        for switch in ("off", "#10 until 2026-12-20T12:00Z", "#9 until 2026-12-20T10:30Z"):
            self.do("watch", CW_AUTOMERGE=switch)
            self.assertEqual(self.hub.calls, [], switch)
        for switch in ("#9 until 2026-12-20T12:00Z", "on"):
            self.hub.calls.clear()
            self.do("watch", CW_AUTOMERGE=switch)
            self.assertEqual(self.hub.calls, [("gate", {"ref": "main"})], switch)
        self.do("gate", CW_AUTOMERGE="on")  # without a number: every finished task that waits
        self.assertEqual(len(self.hub.merges), 1)

    def test_the_gate_waits_for_github_to_compare_with_main(self):
        self.checked([f("docs/NEW_ACCEPTANCE.md")], [QA])
        self.hub.pr["mergeable"] = None
        naps = []
        with mock.patch.object(O.time, "sleep", naps.append):
            self.assertEqual(self.do("gate", 7, CW_AUTOMERGE="on")[1]["state"], "pending")
        self.assertEqual((naps, self.hub.merges), ([3, 3], []))

    def test_the_gate_merges_only_low_risk_and_only_when_switched_on(self):
        big, small, yes = [f("cw/store.py", "modified")], [f("docs/NEW_ACCEPTANCE.md")], said("CW-APPROVE " + SHA[:12], app=None)
        for name, files, comments, switch, state, merged in [
            ("low, on", small, [QA], "on", "success", 1), ("low, off", small, [QA], "off", "success", 0), ("low, not set", small, [QA], None, "success", 0),
            ("low, no QA", small, [], "on", "pending", 0), ("big, no approval", big, [QA], "on", "pending", 0), ("big, approved", big, [QA, yes], "on", "success", 0),
            ("QA failed", small, [QA, said("CW-QA FAIL " + SHA)], "on", "failure", 0),
        ]:
            with self.subTest(name):
                self.checked(files, comments)
                env = {"CW_AUTOMERGE": switch} if switch else {}
                self.do("gate", 7, "--dry", **env)
                self.assertEqual((self.hub.statuses, self.hub.merges), ([], []))
                self.do("gate", 7, **env)
                self.assertEqual([(x["context"], x["state"]) for x in self.hub.statuses], [("cw-gate", state)])
                self.assertEqual([(x["sha"], x["merge_method"]) for x in self.hub.merges], [(SHA, "squash")] * merged)
                self.assertEqual(self.hub.pages, [{"ref": "main"}] * merged)  # such a merge starts no push event: the page is published anew by name
        self.checked(small, [QA])
        self.hub.no_page = True  # a page that cannot be published undoes nothing
        self.assertTrue(self.do("gate", 7, CW_AUTOMERGE="on")[1]["merged"])
        self.assertIn(("watch", {"ref": "main"}), self.hub.calls)

    def test_the_switch_for_one_task_ends_by_itself(self):
        at = lambda h: (dt.datetime(2026, 12, 20, 10, 35) + dt.timedelta(hours=h)).strftime("%Y-%m-%dT%H:%MZ")
        for value, merged in [("#9 until " + at(2), 1), ("#9 until " + at(23), 1), ("#9 until " + at(-1), 0), ("#9 until " + at(25), 0), ("#10 until " + at(2), 0), ("#90 until " + at(2), 0),
                              ("#9", 0), ("#9 until 2026-13-45T99:99Z", 0), ("#9 until " + at(2) + " ", 0), ("x #9 until " + at(2), 0), ("#9 until %s\n" % at(2), 0), ("ON", 0), ("true", 0), ("", 0)]:
            with self.subTest(value):
                self.checked([f("docs/NEW_ACCEPTANCE.md")], [QA])
                self.do("gate", 7, CW_AUTOMERGE=value)
                self.assertEqual(len(self.hub.merges), merged)
        self.checked([f("cw/store.py", "modified")], [QA])  # the switch never replaces the founder
        self.do("gate", 7, CW_AUTOMERGE="#9 until " + at(2))
        self.assertEqual(self.hub.merges, [])

    ONE = "#9 until 2026-12-20T12:00Z"
    BOT = "github-actions[bot]"

    def ready(self):
        """A low-risk change of task 9 that may merge: ECHO's pass, green tests."""
        self.checked([f("docs/NEW_ACCEPTANCE.md")], [QA])

    def at(self, hm, text, who=O.FOUNDER, **k):
        day = "2026-12-20T%s:00Z" % hm
        return {**said(text, who), "created_at": day, "updated_at": day, **k}

    def gate7(self, switch=ONE):
        before = len(self.hub.merges)
        g = self.do("gate", 7, CW_AUTOMERGE=switch)[1]
        return g, len(self.hub.merges) - before

    def test_the_real_false_alarms_merge_in_the_stand_in(self):
        for before, after in ((BEFORE_185, AFTER_185), (BEFORE_187, AFTER_187)):
            x = change(before, after)
            for readable in (True, False):
                for passed in (True, False):
                    with self.subTest(readable=readable, passed=passed):
                        self.checked([listed(x)], [QA] if passed else [])
                        self.hub.pr["base"]["sha"] = "b" * 40
                        if readable:
                            self.hub.blobs = {("cw/web/app.js", "m" * 40): before, ("cw/web/app.js", SHA): after}
                        g, merged = self.gate7()
                        self.assertEqual((g["risk"], merged), ("low" if readable else "consequential", int(readable and passed)), g["risk_reasons"])

    def test_a_file_that_is_not_given_whole_stays_raw(self):
        x = change(BEFORE_185, AFTER_185)
        for name, wrong in [("another blob", {"sha": "0" * 40}), ("cut off", {"size": 1}), ("too large", {"encoding": "none", "content": ""}), ("no file", {"type": "symlink"}),
                            ("no text", {"content": base64.b64encode(b"\xff").decode(), "size": 1, "sha": x["sha"]})]:
            with self.subTest(name):
                self.checked([listed(x)], [QA])
                self.hub.pr["base"]["sha"] = "b" * 40
                self.hub.blobs = {("cw/web/app.js", "m" * 40): BEFORE_185, ("cw/web/app.js", SHA): AFTER_185}
                real = self.hub.call
                self.hub.call = lambda method, path, body: {**real(method, path, body), **wrong} if path.startswith("contents/") and path.endswith(SHA) else real(method, path, body)
                g, merged = self.gate7()
                self.assertEqual((g["risk"], merged), ("consequential", 0))

    def test_bytes_that_are_no_text_stay_raw(self):
        """Read with replacement signs this file would fit the difference: it must not be read at all."""
        old = b"// \xff\n" + b"".join(b"a%d = 1;\n" % i for i in range(9))
        new = old + b"// fetch\n"
        x = {**change(old.decode("utf-8", "replace"), new.decode("utf-8", "replace")), "sha": blob(new)}
        self.checked([listed(x)], [QA])
        self.hub.pr["base"]["sha"] = "b" * 40
        self.hub.blobs = {("cw/web/app.js", "m" * 40): old, ("cw/web/app.js", SHA): new}
        g, merged = self.gate7()
        self.assertEqual((g["risk"], merged), ("consequential", 0))

    def test_every_end_of_a_permission_for_one_task(self):
        """One gate run of the stand-in for each way; afterwards the variable still holds the text, the labels and verdicts look fine again, and nothing merges."""
        label = lambda n: {"event": "labeled", "label": {"name": n}}
        result, fail, passed = self.at("10:31", "CW-RESULT review\n\nn"), "CW-QA FAIL " + "b" * 40, "CW-QA PASS " + SHA
        merged_one = {"number": 6, "state": "closed", "merged_at": "2026-12-20T10:00:00Z", "merge_commit_sha": "d" * 40}

        def told(hub):
            hub.comments[9].append(self.at("10:31", "CW-NOTICE @x", self.BOT))

        def verdicts(*some, handed=result):
            def put(hub):
                hub.comments = {7: list(some), 9: [handed]}
            return put
        ways = [("merged", lambda hub: hub.pulls.append({**hub.pr, **merged_one})),
                ("blocked", lambda hub: hub.events.update({9: [label("cw:blocked"), label("cw:queued"), label("cw:review")]})),
                ("closed", lambda hub: hub.events.update({9: [{"event": "closed"}, {"event": "reopened"}]})),
                ("notice", told),
                ("failed at the hand-off", verdicts(self.at("10:20", fail), self.at("10:25", fail), self.at("10:40", passed))),
                ("failed after it", verdicts(self.at("10:30", passed), self.at("10:33", fail), self.at("10:34", passed))),
                ("edited after it", verdicts(self.at("10:30", passed, updated_at="2026-12-20T10:33:00Z"), self.at("10:34", passed))),
                ("failed on an earlier pull request", lambda hub: (hub.pulls.append({**hub.pr, "number": 6, "state": "closed"}),
                                                                   hub.comments.update({6: [self.at("10:33", fail)]})))]
        for name, happens in ways:
            with self.subTest(name):
                self.ready()
                happens(self.hub)
                if name == "merged":
                    self.hub.pulls.reverse()  # the open one is still the one that is looked at
                g, merged = self.gate7()
                self.assertEqual((merged, bool(g.get("ended")) or g["state"] != "success"), (0, True), g)
                self.assertEqual(self.gate7()[1], 0)  # and no later check revives it
                if g.get("ended"):
                    self.assertEqual((g["tell"], self.hub.calls[-1]), (True, ("watch", {"ref": "main"})))
                    self.assertEqual(self.hub.statuses[-1]["description"], "not merged by the gate: %s" % g["ended"])  # no "ready" is left standing
        self.ready()
        self.later(hours=3)
        self.assertEqual(self.gate7()[1], 0)

    def test_a_fail_the_founder_was_told_of_stays_when_the_comment_goes(self):
        self.ready()
        self.hub.author = self.BOT
        self.hub.comments[7].append(self.at("10:33", "CW-QA FAIL " + SHA))
        self.later(minutes=1)
        self.assertEqual(self.do("watch", CW_AUTOMERGE=self.ONE)[0], 0)
        del self.hub.comments[7][-1]
        self.assertEqual(self.gate7()[1], 0)

    def test_what_does_not_end_a_permission(self):
        for name, happens in [("nothing", lambda hub: None), ("failed once before the hand-off", lambda hub: hub.comments[7].insert(0, self.at("10:20", "CW-QA FAIL " + "b" * 40))),
                              ("others' words", lambda hub: (hub.comments[9].append(self.at("10:32", "CW-NOTICE @x", "stranger")), hub.comments[7].append(self.at("10:33", "CW-QA FAIL " + "b" * 40, "stranger")))),
                              ("other labels", lambda hub: hub.events.update({9: [{"event": "labeled", "label": {"name": "cw:review"}}, {"event": "mentioned"}]})),
                              ("fail without a hand-off", lambda hub: hub.comments.update({9: [], 7: [self.at("10:20", "CW-QA FAIL " + "b" * 40), QA_AT]})),
                              ("failed after a pass without a hand-off", lambda hub: hub.comments.update({9: [], 7: [QA_AT, self.at("10:32", "CW-QA FAIL " + "b" * 40)]}))]:
            QA_AT = self.at("10:30", "CW-QA PASS " + SHA)
            with self.subTest(name):
                self.ready()
                happens(self.hub)
                self.assertEqual(self.gate7()[1], 1)
        self.ready()
        self.hub.events = {9: [{"event": "closed"}]}
        self.assertEqual(self.gate7("on")[1], 0)  # "on" for every task ends the same way for this one
        for change, office in [("nothing", "off"), ("nothing", None), ("a pass, then a fail that names no commit", "on"), ("a pass, then an edited fail", "on"), ("a notice", "on"), ("nothing", "on")]:
            with self.subTest(change, office=office):
                self.ready()
                if "fail" in change:
                    self.hub.comments[7].append(self.at("10:36", "CW-QA FAIL") | ({"updated_at": "2026-12-20T10:37:00Z"} if "edited" in change else {}))
                if "notice" in change:
                    self.hub.comments[9].append(self.at("10:36", "CW-NOTICE @x", self.BOT))
                with mock.patch.object(O, "utcnow", lambda: self.now):
                    self.do("gate", 7, CW_AUTOMERGE="on", CW_OFFICE=office or "")
                self.assertEqual(len(self.hub.merges), int(change == "nothing" and office == "on"))

    def test_records_and_time_are_read_again_right_before_the_merge(self):
        """Between the first look of one command and the merge the time passes, or a record appears."""
        for name, meanwhile in [("a notice", lambda: self.hub.comments[9].append(self.at("10:36", "CW-NOTICE @x", self.BOT))),
                                ("blocked", lambda: self.hub.events.update({9: [{"event": "labeled", "label": {"name": "cw:blocked"}}]}))]:
            with self.subTest(name):
                self.ready()
                real = O.gate

                def slow(n):
                    g = real(n)
                    meanwhile()
                    return g
                with mock.patch.object(O, "gate", slow):
                    g, merged = self.gate7()
                self.assertEqual((g["auto_merge"], merged, bool(g["ended"])), (True, 0, True))
        with self.subTest("time runs out while the records are read"):
            self.ready()
            real_over = O.ended

            def long_reading(n):
                self.later(hours=2)
                return real_over(n)
            with mock.patch.object(O, "ended", long_reading):
                g, merged = self.gate7()
            self.assertEqual((merged, g["ended"]), (0, "its time is over"))

    def test_unreadable_records_stop_the_merge_and_the_founder_is_told(self):
        for fails in ("issues/9/events", "pulls?"):
            with self.subTest(fails):
                self.ready()
                self.hub.author = self.BOT
                self.hub.fails = fails if fails != "pulls?" else None
                if fails == "pulls?":
                    real = O.gate

                    def then_fail(n):
                        g = real(n)
                        self.hub.fails = "pulls?"
                        return g
                    with mock.patch.object(O, "gate", then_fail):
                        g, merged = self.gate7()
                else:
                    g, merged = self.gate7()
                self.assertEqual((merged, g["ended"], g["tell"]), (0, "GitHub's records cannot be read", True))
                self.do("notify", 9, GITHUB_ACTIONS="true", CW_AUTOMERGE=self.ONE)
                self.assertEqual(sum(c["body"].startswith("CW-NOTICE") for c in self.hub.comments[9]), 1)
                self.hub.fails = None
                self.assertEqual(self.gate7()[1], 0)  # told once: the permission is over

    def test_after_a_merge_by_the_gate_the_founder_is_told_once(self):
        mention = "CW-MERGED #7 as cccccccccccc\n\n@%s the gate merged this by itself." % O.FOUNDER
        for who, want in ((self.BOT, mention), (O.FOUNDER, "CW-MERGED #7 as cccccccccccc")):
            with self.subTest(who):
                self.ready()
                self.hub.author = self.BOT
                if who == self.BOT:
                    self.assertEqual(self.gate7()[1], 1)
                self.merged()
                self.hub.pr["merged_by"] = {"login": who}
                self.hub.fails, self.hub.left = "issues/9/labels", 1  # the task is not moved the first time round: the next one says nothing again
                with self.assertRaises(RuntimeError):
                    self.do("watch", CW_AUTOMERGE=self.ONE)
                self.do("watch", CW_AUTOMERGE=self.ONE)
                self.do("watch", CW_AUTOMERGE=self.ONE)
                self.assertEqual([c["body"] for c in self.hub.comments[9][1:]], [want])
                self.assertEqual((self.hub.labels(9), self.gate7()[0].get("merged")), (["cw:done"], None))  # and the permission is over

    def test_a_task_that_the_merge_itself_closed_is_still_reported(self):
        """ECHO on 1c6c08a: "Closes #9" in the pull request makes GitHub close the task at the merge, before cw-watch looks."""
        mention = "CW-MERGED #7 as cccccccccccc\n\n@%s the gate merged this by itself." % O.FOUNDER
        for name, who, closed, want, label in [("the gate, just now", self.BOT, "10:36", [mention], "cw:done"), ("the founder", O.FOUNDER, "10:36", [], "cw:review"),
                                               ("long ago", self.BOT, None, [], "cw:review")]:
            with self.subTest(name):
                self.ready()
                self.hub.author = self.BOT
                self.assertEqual(self.gate7()[1], 1)
                self.merged()
                self.hub.pr["merged_by"] = {"login": who}
                self.hub.issues[9].update(state="closed", closed_at="2026-12-20T%s:00Z" % closed if closed else "2026-12-12T10:36:00Z")
                self.hub.events[9] = [{"event": "closed"}]
                if want:
                    self.hub.fails, self.hub.left = "issues/9/labels", 1  # not moved the first time round: still told once only
                    with self.assertRaises(RuntimeError):
                        self.do("watch", CW_AUTOMERGE=self.ONE)
                for later in ("off", self.ONE):  # switched off right after the merge: the founder is told all the same
                    self.do("watch", CW_AUTOMERGE=later)
                self.assertEqual([c["body"] for c in self.hub.comments[9][1:]], want)
                self.assertEqual((self.hub.labels(9), self.hub.issues[9]["state"]), ([label], "closed"))

    def test_only_approved_streams_are_queued(self):
        with self.assertRaises(SystemExit) as e:
            self.do("add", "--stream", "f4-e", "--title", "t", "--body-file", "none")
        self.assertIn("not approved", str(e.exception))


class Assignments(unittest.TestCase):
    """Issue #218: an assignment is checked before it starts, and done is recorded only with proof."""
    setUp, world, do, later, deliver, delivery = Commands.setUp, Commands.world, Commands.do, Commands.later, Commands.deliver, Commands.delivery

    def task(self, n, *labels, **k):
        return {**issue(n, *labels), "body": body(**k)}

    def codes(self, text, n=None):
        return [c for c, _ in O.faults(text, n)]

    def finish(self, run_, result="done", *more):
        return self.do("finish", "--run", run_, "--result", result, "--note", "n", *more)

    def refused_finish(self, run_, result="done", *more, says="nothing delivered can be verified"):
        before = O.read_lock(), json.dumps(self.hub.issues), json.dumps(self.hub.comments)
        with self.assertRaises(SystemExit) as e:
            self.finish(run_, result, *more)
        self.assertIn(says, str(e.exception))
        self.assertEqual((O.read_lock(), json.dumps(self.hub.issues), json.dumps(self.hub.comments)), before)  # nothing written, the claim stays

    def pull(self, n, number=70, state="open", merged=None, who=O.FOUNDER, commit=None):
        head = "head%d" % number
        self.hub.committed[head] = commit or self.now.isoformat()
        p = {"number": number, "state": state, "merged_at": merged, "user": {"login": who}, "base": {"ref": "main"}, "head": {"ref": "claude/cw-task-%d" % n, "sha": head}}
        self.hub.pulls.append(p)
        self.hub.comments[number] = [{"user": {"login": O.FOUNDER}, "body": "GHOST PASS " + head, "created_at": "1", "updated_at": "1"}]  # #240: an office change goes to review only with it
        return "https://github.com/%s/pull/%d" % (O.REPO, number)

    def test_ghosts_verdict_is_asked_for_an_office_file_on_a_later_page_of_changed_files(self):
        """#240: GitHub lists 100 files a page. A product task whose only office file is the 101st needs the verdict too."""
        self.world(self.task(1, "cw:go", stream="product", files="cw/a.py"))
        r = self.do("claim")[1]["run"]
        self.pull(1)
        self.hub.comments[70] = []
        files = [{"filename": "cw/f%d.py" % i, "status": "modified"} for i in range(100)] + [{"filename": "office/control.py", "status": "modified"}]
        real = self.hub.call
        self.hub.call = lambda method, path, body_: files if path == "pulls/70/files?per_page=100" else real(method, path, body_)
        self.refused_finish(r, "review", says=O.FORM_GHOST)

    def test_a_refused_restart_keeps_the_texts_that_were_handed_over(self):
        """#240: the write that frees the claim of a task refused at its restart keeps `handed`."""
        self.world(self.task(8, "cw:active", deps=None))
        O.run("git", "push", "-q", "origin", ":refs/heads/" + O.C["lock_branch"], ok=True)
        O.write_lock(None, {**held(8, O.LIM["stale_min"]), "handed": {"5": "text"}})
        self.later(minutes=O.LIM["stale_min"])  # writing the claim is a sign of life
        self.assertEqual(self.do("watch")[1]["action"], "requeue")
        self.assertEqual(O.read_lock()[1].get("handed"), {"5": "text"})

    def record(self):
        """The completion in the record of the finish."""
        return next(s["completion"] for s in O.lock_history(O.read_lock()[0]) if "completion" in s)

    def test_an_incomplete_body_is_refused_with_every_reason(self):
        self.assertEqual(self.codes(body()), [])
        self.assertEqual(self.codes(""), ["stream", "goal", "done", "lead", "files", "depends:missing"])
        good = body()
        for name, old, new, code in [("no goal", "**Goal.** g", "", "goal"), ("empty goal", "**Goal.** g", "**Goal.**", "goal"), ("goal in prose", "**Goal.** g", "Goal is g", "goal"),
                                     ("no done", "**Done when**\n1. d", "", "done"), ("no item", "1. d", "it works", "done"), ("empty item", "1. d", "1. \n- [ ]", "done"),
                                     ("item of another field", "1. d", "**For.** x\n1. d", "done"), ("item under a heading", "1. d", "## Notes\n1. d", "done"), ("no lead", "**Lead:** NEO", "", "lead"), ("no such lead", "NEO", "Bob", "lead"),
                                     ("lead not first", "NEO", "ask NEO", "lead"), ("no stream", "Stream: office", "", "stream"), ("stream not approved", "office", "f4-e", "stream"),
                                     ("no files", "Files: none", "", "files"), ("two files lines", "Files: none", "Files: none\nFiles: a", "files")]:
            with self.subTest(name):
                self.assertEqual(self.codes(good.replace(old, new)), [code])
        for bad in ("a@b.py", "@someone", "cw/a.py, x/@y", "none, a.py", "/a.py", "a/", "../a.py", "a/../b", "./.github/x", "a//b", "cw/*.py", "a?.py", "a[1].py", "a b.py", "a.py,", "a.py and b.py"):
            with self.subTest(files=bad):
                self.assertEqual(self.codes(body(files=bad)), ["files"])
        for text in (body("cw/a.py, `tests/b.py`"), body().replace("\n", "\r\n"), body(lead="NEO, on ORION's design."),
                     "Stream: office\nGoal: g\nDone when:\n- [ ] d\nLead: ECHO\nDepends on: none\nFiles: none",
                     "Stream: office\n**Goal:**\ng\n**Done when:**\n\n2) d\n**Lead**: NEO\nDepends on: none\nFiles: none"):
            with self.subTest(text):
                self.assertEqual(self.codes(text), [])
        with mock.patch.dict(O.C, on_hold=["office"]):
            self.assertEqual(self.codes(body()), [])

    def test_blank_fields_are_no_goal_and_no_result(self):
        for name, old, new, code in [("blank goal and a blank line", "**Goal.** g\n", "**Goal.** \n\n", "goal"), ("empty box and a space", "1. d", "- [ ] ", "done"),
                                     ("box without a space in it", "1. d", "- []", "done"), ("ticked box alone", "1. d", "- [x]", "done"), ("number against the word", "1. d", "1.d", "done"),
                                     ("files inside a sentence", "Files: none", "See Files: none", "files"),
                                     ("goal inside a sentence", "**Goal.** g", "See **Goal.** g", "goal")]:
            with self.subTest(name):
                self.assertEqual(self.codes(body().replace(old, new)), [code])

    def test_a_result_may_use_another_bullet_or_be_indented(self):
        for line in ("* d", "+ d", "  - d"):
            with self.subTest(line):
                self.assertEqual(O.brief(body().replace("1. d", line))["done"], ["d"])

    def test_a_lead_on_the_next_line_and_an_empty_files_line_are_read(self):
        self.assertEqual(self.codes(body().replace("**Lead:** NEO", "**Lead:**\nNEO")), [])
        self.assertEqual(self.codes(body() + "Files: \n"), [])  # a line that names nothing is not a second Files line

    def test_a_number_sign_inside_a_line_does_not_end_done_when(self):
        self.assertEqual(self.codes(body().replace("1. d", "For #3, Files: and **this**:\n1. d")), [])

    def test_closed_paths_are_closed_at_any_depth(self):
        for path in ("cw/.github/x.yml", "cw/CLAUDE.md"):
            self.assertEqual(self.codes(body(path)), ["never:" + path], path)
        for folder in ("cw/.claude", "cw/docs/office"):
            self.assertEqual(self.codes(body(folder)), ["never:" + folder], folder)
        self.assertEqual(self.codes(body("cw/office/a.py", stream="backlog")), ["closed:cw/office/a.py"])

    def test_a_task_without_a_body_is_read_as_empty(self):
        """GitHub gives null for an issue without a body."""
        self.assertEqual((O.brief(None), O.faults(None)), (O.brief(""), O.faults("")))
        self.assertIsNone(O.brief(None)["goal"])
        self.world({**issue(1, "cw:done"), "state": "closed", "body": None})
        self.assertEqual(O.waits_for(1), ([], []))  # from before every task named its files
        self.world({**issue(1, "cw:queued"), "body": None})
        self.assertEqual([c for c, _ in O.waits_for(1)[0]], ["dep:1", "unready:1"])

    def test_files_mentioned_in_a_sentence_leave_a_task_from_before(self):
        self.world({**issue(1, "cw:done"), "state": "closed", "body": "Stream: office\nNo Files: line yet.\n"})
        self.assertEqual(O.waits_for(1), ([], []))

    def test_a_merge_without_a_named_merger_is_not_the_founders_acceptance(self):
        self.world({**issue(1, "cw:review"), "state": "closed", "body": body("cw/a.py")})
        self.pull(1, state="closed", merged="2026-12-20T00:00:00Z")
        self.hub.pulls[-1]["merged_by"] = None
        self.assertEqual([c for c, _ in O.waits_for(1)[0]], ["dep:1"])

    def test_review_takes_a_pull_request_that_is_merged_already(self):
        r = self.claimed("cw/a.py")
        self.pull(1, 70, "closed")  # an earlier one, closed without a merge
        url = self.pull(1, 71, "closed", self.now.isoformat())
        self.assertEqual(self.finish(r, "review")[0], 0)
        self.assertEqual((self.record()["link"], self.record()["result"]), (url, "review"))

    def test_done_takes_the_latest_of_two_merged_pull_requests(self):
        r = self.claimed("cw/a.py")
        self.pull(1, 70, "closed", (self.now - dt.timedelta(days=1)).isoformat())  # from before the claim, listed first
        url = self.pull(1, 71, "closed", self.now.isoformat())
        self.assertEqual(self.finish(r)[0], 0)
        self.assertEqual((self.record()["link"], self.record()["result"]), (url, "done"))

    def test_files_no_permission_can_open_are_refused(self):
        for path in (".github/workflows/x.yml", ".claude/agents/developer.md", "office/office.json", "office/grants.json", "office/ci/run.py", "CLAUDE.md", "docs/archive/a.md"):
            self.assertEqual(self.codes(body(path)), ["never:" + path], path)
        self.assertEqual(self.codes(body("office/control.py")), [])
        self.assertEqual(self.codes(body("office/control.py", stream="backlog")), ["closed:office/control.py"])
        for folder in (".github", ".claude", "office/ci", "docs/archive", "office", "docs/office"):
            for stream in ("office", "backlog"):
                self.assertEqual(self.codes(body(folder, stream=stream)), ["never:" + folder], folder)
        self.assertEqual(self.codes(body("cw/office.py, docs/a")), [])
        guard = (Path(O.__file__).parent.parent / ".claude/hooks/cloud_guard.py").read_text()
        for name in ("CLOSED", "NEVER"):
            self.assertIn('\n%s = r"%s"' % (name, getattr(O, name)), guard)

    def test_add_refuses_what_is_wrong_and_names_what_it_waits_for(self):
        def add(text, title="new"):
            Path("body").write_text(text)
            return self.do("add", "--stream", "office", "--title", title, "--body-file", "body")[1]
        self.world(self.task(1, "cw:queued"))
        with self.assertRaises(SystemExit) as e:
            add("**Goal.** g")
        for word in ("Done when", "Lead", "Files"):
            self.assertIn(word, str(e.exception))
        self.assertEqual(list(self.hub.issues), [1])
        written = body().split("\n", 2)[2]
        self.assertEqual(add(written), {"issue": 2})
        got = add(written.replace("Depends on: none", "Depends on: #1").replace("Files: none", "Files: office/control.py"), "other")
        self.assertEqual((got["issue"], self.hub.labels(3), len(got["waits"])), (3, ["cw:queued"], 2))
        self.assertIn("grants.json", got["waits"][0])
        self.assertIn("#1", got["waits"][1])

    def test_closed_files_need_exactly_their_grant_on_main(self):
        it = self.task(5, "cw:queued", files="office/control.py, cw/a.py")
        for grants, ok in [({"5": ["office/control.py"]}, True), ({}, False), ({"6": ["office/control.py"]}, False), ({"5": ["office/control.py", "office/test_office.py"]}, False),
                           ({"5": ["office/test_office.py"]}, False), ({"5": "office/control.py"}, False)]:
            with self.subTest(grants=grants):
                self.assertEqual([c for c, _ in O.unmet(it, grants)], [] if ok else ["grant"])
        self.assertEqual([c for c, _ in O.unmet(self.task(5, "cw:queued"), {"5": ["office/control.py"]})], ["grant"])  # opened but not named
        self.assertEqual([c for c, _ in O.unmet(it, None)], ["unread"])
        self.world(it)
        self.assertEqual(self.do("claim")[0], 3)
        self.hub.blobs["office/grants.json", "main"] = '{"5": ["office/control.py"]}'
        self.assertEqual(self.do("claim")[1]["issue"], 5)
        for broken in ("[]", "{"):
            self.hub.blobs["office/grants.json", "main"] = broken
            self.assertIsInstance(O.grants_now(), str)

    def test_a_dependency_is_finished_and_merged(self):
        dep = lambda state, *labels, files="cw/a.py": {**issue(1, *labels), "state": state, "body": body(files)}
        it = self.task(2, "cw:queued", deps="#1")
        old = {**issue(1, "cw:done"), "state": "closed", "body": "Stream: office\n"}
        lined = {**old, "body": "Stream: office\nDepends on: none\n"}  # an unfinished one needs the line
        T = "2026-12-20T00:00:00Z"
        unfinished = [("closed %s, merged" % label, dep("closed", "cw:" + label), [("closed", T)], False) for label in ("blocked", "active", "queued", "go", "held")]
        for name, other, pulls, ok in unfinished + [
                ("merged", dep("closed", "cw:done"), [("closed", T)], True), ("the founder's merge closed it", dep("closed", "cw:review"), [("closed", T, O.FOUNDER)], True),
                ("the gate merged, not settled yet", dep("closed", "cw:review"), [("closed", T, "github-actions[bot]")], False),
                ("in review, put on hold", dep("closed", "cw:review", "cw:held"), [("closed", T, O.FOUNDER)], False),
                ("in review, another open", dep("closed", "cw:review"), [("closed", T, O.FOUNDER), ("open", None)], False),
                ("no label, merged", dep("closed"), [("closed", T, O.FOUNDER)], False),
                ("not closed", dep("open", "cw:review"), [("closed", T)], False), ("another pull request open", dep("closed", "cw:done"), [("closed", T), ("open", None)], False),
                ("done, never merged", dep("closed", "cw:done"), [], False), ("closed unmerged", dep("closed", "cw:done"), [("closed", None)], False),
                ("changes nothing", dep("closed", "cw:done", files="none"), [], True), ("opened again", dep("open", "cw:done", files="none"), [], False),
                ("closed, not done", dep("closed", "cw:blocked", files="none"), [], False),
                ("from before", old, [], True), ("from before, pull request unmerged", lined, [("closed", None)], False),
                ("a stranger's", {**dep("closed", "cw:done", files="none"), "user": {"login": "stranger"}}, [], False),
                ("no task", {**dep("closed", "cw:done", files="none"), "labels": [{"name": "cw:done"}]}, [], False), ("missing", None, [], False)]:
            with self.subTest(name):
                self.world(*[other] if other else [])
                for k, (state, merged, *by) in enumerate(pulls):
                    self.pull(1, 70 + k, state, merged)
                    self.hub.pulls[-1]["merged_by"] = {"login": by[0]} if by else None
                self.assertEqual([c for c, _ in O.unmet(it, {})], [] if ok else ["gone:1" if name in ("a stranger's", "no task", "missing") else "dep:1"])
        for fails in ("issues/1", "pulls?"):
            self.world(dep("closed", "cw:done"))
            self.hub.fails = fails
            self.assertEqual([c for c, _ in O.unmet(it, {})], ["unread"], fails)
        self.assertEqual(O.brief(body(deps="#12, #15"))["depends"], [12, 15])

    def test_a_claim_takes_the_next_valid_task_and_a_refused_one_costs_nothing(self):
        self.world(self.task(1, "cw:go", files="x/"), self.task(2, "cw:queued", files="x/"), self.task(3, "cw:queued"))
        code, a = self.do("claim")
        self.assertEqual((code, a["issue"]), (0, 3))
        self.assertEqual((self.hub.labels(1), self.hub.labels(2), O.read_lock()[1]["attempts"], len(O.read_lock()[1]["claims"])), (["cw:queued"], ["cw:queued"], {"3": 1}, 1))
        self.world(self.task(1, "cw:go", files="x/"))
        O.run("git", "push", "-q", "origin", ":refs/heads/" + O.C["lock_branch"])
        code, a = self.do("claim")
        self.assertEqual((code, self.hub.labels(1), O.read_lock()[0]), (3, ["cw:queued"], None))
        self.assertIn("refused: #1 (files)", a["why"])

    def test_the_queue_starts_only_valid_tasks(self):
        """After a finish and in recovery; a task refused at a restart goes back and the next one starts."""
        self.world(self.task(1, "cw:go"), self.task(2, "cw:queued", files="x/"), self.task(3, "cw:queued"))
        r = self.do("claim")[1]["run"]
        self.delivery(1, r)
        self.assertEqual(self.finish(r)[1]["next"], 3)
        self.assertEqual(self.hub.labels(2), ["cw:queued"])
        self.world(self.task(2, "cw:queued", files="x/"), self.task(3, "cw:queued"))
        self.assertEqual(self.do("watch")[1]["issue"], 3)
        O.run("git", "push", "-q", "origin", ":refs/heads/" + O.C["lock_branch"])
        self.world(self.task(1, "cw:go", files="office/control.py"), self.task(3, "cw:queued"))
        self.hub.blobs["office/grants.json", "main"] = '{"1": ["office/control.py"]}'
        self.do("claim")
        self.hub.blobs["office/grants.json", "main"] = "{}"  # withdrawn
        self.later(minutes=O.LIM["stale_min"])
        got = self.do("watch")[1]
        self.assertEqual((got["action"], got["issue"], got["next"]), ("requeue", 1, 3))
        self.assertEqual((self.hub.labels(1), self.hub.labels(3), O.read_lock()[1]["state"], len(O.read_lock()[1]["claims"])), (["cw:queued"], ["cw:go"], "free", 1))

    def test_a_refusal_is_told_once_for_each_reason(self):
        bot = lambda n, text: self.deliver(n, text, "github-actions[bot]")
        told = lambda: [c["body"] for c in self.hub.comments.get(1, []) if c["body"].startswith("CW-REFUSED")]
        self.world(self.task(1, "cw:queued", files="x/"), self.task(2, "cw:queued"))
        self.deliver(1, "CW-REFUSED files", "stranger")
        with mock.patch.object(O, "comment", bot):
            self.do("watch"), self.do("watch")
            self.assertEqual([x.split("\n")[0] for x in told()][1:], ["CW-REFUSED files"])
            self.assertIn("@" + O.FOUNDER, told()[1])
            self.assertIn("Files: none", told()[1])
            self.hub.issues[1]["body"] = body("x/", lead="nobody")
            self.do("watch"), self.do("watch")
            self.assertEqual([x.split("\n")[0] for x in told()][2:], ["CW-REFUSED lead files"])
        self.assertFalse(O.needs_notice(self.hub.comments[1]))
        self.world(self.task(1, "cw:queued", deps="#9"))
        self.hub.fails = "issues/9"
        with mock.patch.object(O, "comment") as sent:
            O.tell_refused()
        sent.assert_not_called()

    def test_refused_tasks_neither_keep_the_timer_nor_empty_the_queue(self):
        self.world(self.task(1, "cw:queued", files="x/"))
        bot = lambda n, text: self.deliver(n, text, "github-actions[bot]")
        O.write_lock(None, lock(state="held", issue=8, run="r"))
        tip, s = O.read_lock()
        O.write_lock(tip, {**s, "state": "free"})
        with mock.patch.object(O, "comment", bot):
            self.do("watch"), self.do("watch")
        self.assertEqual(self.hub.timers, [])
        self.assertEqual([c["body"] for c in self.hub.comments.get(8, []) if c["body"].startswith("CW-IDLE")], [])
        self.world(self.task(1, "cw:queued", deps="#9"))
        self.hub.fails = "issues/9"  # it may start at the next look
        self.do("watch")
        self.assertEqual(self.hub.timers, [{"ref": "main"}])

    def test_the_report_names_refused_tasks(self):
        todo = [self.task(1, "cw:queued", files="x/")]
        out = O.plan_report(lock(), todo, [], [], "on", ago(5), NOW, {1: [("files", "why it is refused")]})
        self.assertIn("Next step of the office: none (the queue is empty)", out)
        self.assertEqual(out[out.index("Refused, not started: 1") + 1], "  #1 why it is refused")
        self.world(*todo)
        said_ = io.StringIO()
        with contextlib.redirect_stdout(said_), mock.patch.object(O, "api", side_effect=lambda path, *a, **k: {"workflow_runs": []} if "runs" in path else []), \
                mock.patch.object(O, "issues", return_value=todo), mock.patch.object(O, "content", return_value="{}"), mock.patch.object(O, "office_switch", return_value=("on", False)):
            O.cmd_report(None)
        self.assertIn("Refused, not started: 1\n  #1 it needs", said_.getvalue())

    def claimed(self, files="none", **k):
        self.world(self.task(1, "cw:go", files=files, **k))
        O.run("git", "push", "-q", "origin", ":refs/heads/" + O.C["lock_branch"], ok=True)
        return self.do("claim")[1]["run"]

    def test_done_is_recorded_only_with_a_result_on_github(self):
        r = self.claimed()
        line = "OFFICE-DELIVERY #1 run " + r
        self.refused_finish(r, says="first line is exactly `%s`" % line)
        self.refused_finish(r, "review")
        for text, who in [(line + "\nDelivered.", "stranger"), ("Delivered.", O.FOUNDER), ("CW-DECISION x", O.FOUNDER), ("OFFICE-WORK {}", O.FOUNDER),
                          ("Delivered.\n" + line, O.FOUNDER), (line, O.FOUNDER), (line + "\n\n---\n_Generated by [Claude Code](x)_", O.FOUNDER),
                          (line + " and more\nx", O.FOUNDER), ("OFFICE-DELIVERY #2 run %s\nx" % r, O.FOUNDER), ("OFFICE-DELIVERY #1 run 000000000000\nx", O.FOUNDER)]:
            said_ = self.deliver(1, text, who)
            self.refused_finish(r, "done", "--link", said_, says="--link does not show")
        self.later(minutes=-1)
        self.delivery(1, r, "from before the claim")
        self.later(minutes=2)
        self.refused_finish(r)
        self.refused_finish(r, "review")
        link = self.delivery(1, r, "Delivered.\r\n\r\n---\n_Generated by [Claude Code](x)_")
        self.deliver(1, "an ordinary comment")
        self.assertEqual(self.finish(r)[0], 0)
        self.assertEqual(self.record(), {"task": 1, "by": "developer", "recorded_by": "project-lead", "link": link, "result": "done"})
        self.assertFalse(O.DELIVERY.startswith("CW-"))  # cw-gate starts on a comment that begins so

    def test_files_are_done_only_when_merged_and_reviewed_with_a_pull_request(self):
        r = self.claimed("cw/a.py")
        said_ = self.delivery(1, r)
        self.refused_finish(r, says="merge the pull request")
        self.refused_finish(r, "review", says="open the pull request")  # a comment is never a delivery of files
        self.refused_finish(r, "done", "--link", said_, says="--link does not show")
        self.refused_finish(r, "review", "--link", said_, says="--link does not show")
        url = self.pull(1, state="closed")
        self.refused_finish(r, "review", "--link", url, says="--link does not show")
        url = self.pull(1, 71)
        self.refused_finish(r)
        self.refused_finish(r, "done", "--link", url, says="--link does not show")
        self.assertEqual(self.finish(r, "review")[0], 0)
        self.assertEqual((self.record()["link"], self.record()["result"]), (url, "review"))
        r = self.claimed("cw/a.py")
        url = self.pull(1, 72, "closed", self.now.isoformat())
        self.assertEqual(self.finish(r)[0], 0)
        self.assertEqual(self.record()["link"], url)

    def test_a_delivery_from_before_the_assignment_does_not_count(self):
        before = (NOW - dt.timedelta(minutes=1)).isoformat()
        r = self.claimed("cw/a.py")
        old = self.pull(1, commit=before)
        self.refused_finish(r, "review")
        self.refused_finish(r, "review", "--link", old, says="--link does not show")
        self.hub.pulls.clear()
        self.pull(1, 71, "closed", before, commit=self.now.isoformat())
        self.refused_finish(r)  # done: the merge itself is from before
        self.hub.pulls.clear()
        url = self.pull(1, 72, "closed", self.now.isoformat(), commit=before)
        self.assertEqual(self.finish(r)[0], 0)
        self.assertEqual(self.record()["link"], url)

    def test_done_with_a_pull_request_needs_the_merge_also_where_nothing_changes(self):
        r = self.claimed()
        url = self.pull(1)
        self.refused_finish(r)
        self.refused_finish(r, "done", "--link", url, says="--link does not show")
        self.assertEqual(self.finish(r, "review", "--link", url)[0], 0)
        r = self.claimed()
        url = self.pull(1, 72, "closed", self.now.isoformat())
        self.assertEqual(self.finish(r, "done", "--link", url)[0], 0)

    def test_an_open_pull_request_keeps_a_dependency_unfinished(self):
        dep = {**issue(1, "cw:done"), "state": "closed", "body": body("cw/a.py")}
        self.world(dep)
        self.pull(1, 70)  # older than the merged one, and still open
        self.pull(1, 71, "closed", "2026-12-20T00:00:00Z")
        self.assertEqual([c for c, _ in O.unmet(self.task(2, "cw:queued", deps="#1"), {})], ["dep:1"])

    def test_a_task_refused_here_only_for_a_read_error_is_called_ever_later(self):
        """The cloud cannot read what the recovery check can: the task stays marked, so that the calls for it back off."""
        self.world(self.task(1, "cw:go", deps="#9"), {**self.task(9, "cw:done", files="none"), "state": "closed"})
        calls = []
        for minute in (0, 20, 20, 20, 20):
            self.later(minutes=minute)
            self.hub.fails = "issues/9"
            self.assertEqual((self.do("claim")[0], self.hub.labels(1)), (3, ["cw:go"]))
            self.hub.fails = None
            calls.append((self.do("watch")[1]["action"], O.read_lock()[1]["kicks"]["1"]["n"]))
        self.assertEqual(calls, [("note", 0), ("kick", 1), ("none", 1), ("kick", 2), ("none", 2)])

    def test_each_dependency_is_read_once_in_one_look(self):
        waits = [self.task(n, "cw:queued", deps="#9") for n in (1, 2)]
        self.world(*waits, {**self.task(9, "cw:done", files="none"), "state": "closed"})
        with mock.patch.object(O, "waits_for", wraps=O.waits_for) as looked:
            O.vet(waits)
        self.assertEqual(looked.call_count, 1)

    def again(self):
        """The next run takes task 1, which waits as cw:go."""
        return self.do("claim")[1]["run"]

    def test_a_restarted_run_counts_what_its_first_attempt_delivered(self):
        r = self.claimed("cw/a.py")
        self.later(minutes=1)
        url = self.pull(1)
        self.later(minutes=O.LIM["stale_min"])
        self.assertEqual(self.do("watch")[1]["action"], "restart")
        r2 = self.again()
        self.assertNotEqual(r, r2)
        self.assertEqual(self.finish(r2, "review")[0], 0)
        self.assertEqual(self.record()["link"], url)
        r = self.claimed()
        self.delivery(1, r)  # the first run's line
        self.later(minutes=O.LIM["stale_min"])
        self.do("watch")
        r2 = self.again()
        self.assertEqual(self.do("finish", "--run", r2, "--result", "done", "--note", "n")[0], 0)

    def restarted(self, *earlier):
        """Task 1 delivers in its first run, recovery restarts it, the second run finishes. earlier: (moment, text, author) of comments on it."""
        self.world(self.task(1, "cw:go", files="cw/a.py"))
        O.run("git", "push", "-q", "origin", ":refs/heads/" + O.C["lock_branch"], ok=True)
        for when, text, who in earlier:
            if when == "before":
                self.deliver(1, text, who)
                self.later(minutes=5)
        self.do("claim")
        self.later(minutes=1)
        url = self.pull(1)
        for when, text, who in earlier:
            if when == "during":
                self.deliver(1, text, who)
        self.later(minutes=O.LIM["stale_min"])
        self.assertEqual(self.do("watch")[1]["action"], "restart")
        self.assertEqual(self.finish(self.again(), "review")[0], 0)
        self.assertEqual(self.record()["link"], url)

    def test_an_earlier_hand_off_does_not_end_the_present_assignment(self):
        for text in ("CW-RESULT review\n\nn", "CW-DECISION queued\n\nn"):
            with self.subTest(text):
                self.restarted(("before", text, O.FOUNDER))

    def test_a_strangers_result_or_decision_starts_no_new_assignment(self):
        for text in ("CW-RESULT done\n\nn", "CW-DECISION queued\n\nn"):
            with self.subTest(text):
                self.restarted(("during", text, "stranger"))

    def test_a_link_to_a_delivery_posted_on_another_task_is_refused(self):
        r = self.claimed()
        elsewhere = self.deliver(2, O.DELIVERY % (1, r) + "\n\nDelivered.")  # the right line, on the wrong task
        self.refused_finish(r, "done", "--link", elsewhere.replace("/issues/2#", "/issues/1#"), says="--link does not show")

    def test_recovery_and_finish_keep_what_could_not_be_read(self):
        since = {"1": ago(90)}
        for name, state, broken, action in (("restart", held(8, O.LIM["stale_min"]), False, "restart"), ("requeue", held(8, O.LIM["stale_min"]), True, "requeue"),
                                            ("a call", lock(), False, "kick")):
            with self.subTest(name):
                self.world(self.task(8, "cw:active" if state["state"] == "held" else "cw:go", deps=None if broken else "none"))
                O.run("git", "push", "-q", "origin", ":refs/heads/" + O.C["lock_branch"], ok=True)
                O.write_lock(None, {**state, "unread": since, **({} if state["state"] == "held" else {"kicks": {"8": {"n": 0, "at": ago(O.LIM["stale_min"])}}})})
                self.later(minutes=O.LIM["stale_min"])  # writing the claim is a sign of life
                with mock.patch.dict(os.environ, {"GITHUB_ACTIONS": "true"}):
                    got = O.recover(mock.Mock(dry=False))
                got = got[0] if isinstance(got, tuple) else got
                self.assertEqual((got["action"], O.read_lock()[1].get("unread")), (action, since))
        r = self.claimed()
        tip, s = O.read_lock()
        O.write_lock(tip, {**s, "unread": since})
        self.delivery(1, r)
        self.finish(r)
        self.assertEqual(O.read_lock()[1].get("unread"), since)

    def test_a_task_queued_again_starts_a_new_assignment(self):
        for how in ("hand-off", "block", "recovery"):
            with self.subTest(how):
                r = self.claimed("cw/a.py")
                self.pull(1, 70 + len(how))
                if how == "recovery":  # two silent runs: recovery blocks the task
                    self.later(minutes=O.LIM["stale_min"])
                    self.do("watch")
                    self.again()
                    self.later(minutes=O.LIM["stale_min"])
                    self.assertEqual(self.do("watch")[1]["action"], "block")
                else:
                    self.finish(r, "review" if how == "hand-off" else "blocked")
                self.assertNotIn("1", O.read_lock()[1]["assigned"])
                self.later(minutes=5)
                self.hub.issues[1]["labels"] = [{"name": "cw:task"}, {"name": "cw:go"}]
                self.hub.issues[1]["state"] = "open"
                self.refused_finish(self.again(), "review")

    def test_a_finish_that_stopped_half_way_does_not_keep_the_assignment(self):
        r = self.claimed("cw/a.py")
        self.pull(1)
        with mock.patch.object(O, "move", side_effect=RuntimeError("HTTP 502")), self.assertRaises(RuntimeError):
            self.finish(r, "review")  # CW-RESULT is written, the claim is not released
        self.later(minutes=O.LIM["stale_min"])
        self.hub.issues[1]["labels"] = [{"name": "cw:task"}, {"name": "cw:queued"}]
        self.assertEqual(self.do("watch")[1]["action"], "free")
        self.refused_finish(self.again(), "review")

    def test_a_given_link_belongs_to_the_task(self):
        r = self.claimed()
        other = self.delivery(2, r)
        self.pull(2, 80)
        for link in (other, other.replace("/issues/2#", "/issues/1#"), "https://github.com/%s/pull/80" % O.REPO, "https://github.com/%s/issues/1#issuecomment-5555" % O.REPO, "https://example.com/pull/1"):
            with self.subTest(link):
                self.hub.fails = None
                if link.endswith("5555"):
                    real = self.hub.call

                    def absent(method, path, data):
                        if path == "issues/comments/5555":
                            raise RuntimeError("Not Found (HTTP 404)")
                        return real(method, path, data)
                    self.hub.call = absent
                self.refused_finish(r, "done", "--link", link, says="--link does not show")
        first = self.delivery(1, r)
        self.delivery(1, r, "a later note")
        self.assertEqual(self.finish(r, "done", "--link", first)[0], 0)
        self.assertEqual(self.record()["link"], first)

    # ---------- guards of #218 that no test above held: each of these fails when its condition is removed ----------
    def test_another_tasks_pull_request_is_refused_beside_the_tasks_own_fitting_one(self):
        r = self.claimed("cw/a.py")
        own = self.pull(1, 70, "closed", self.now.isoformat())
        other = self.pull(2, 80, "closed", self.now.isoformat())
        for result in ("done", "review"):
            self.refused_finish(r, result, "--link", other, says="--link does not show")
        self.assertEqual(self.finish(r, "done", "--link", own)[0], 0)
        self.assertEqual(self.record()["link"], own)

    def test_a_link_to_another_repository_is_refused(self):
        r = self.claimed()
        mine_ = self.delivery(1, r)
        url = self.pull(1)
        for link in (url, mine_):
            with self.subTest(link):
                self.refused_finish(r, "review", "--link", link.replace(O.REPO, "stranger/other"), says="--link does not show")

    def test_a_linked_comment_that_cannot_be_read_is_an_error_not_a_refusal(self):
        r = self.claimed()
        link = self.delivery(1, r)
        self.hub.fails = "issues/comments/"
        before = O.read_lock()
        with self.assertRaises(RuntimeError):
            self.do("finish", "--run", r, "--result", "done", "--note", "n", "--link", link)
        self.assertEqual(O.read_lock(), before)

    def test_a_delivery_is_found_after_a_hundred_comments(self):
        r = self.claimed()
        for _ in range(100):
            self.deliver(1, "an ordinary comment")
        link = self.delivery(1, r)
        self.assertEqual(self.do("finish", "--run", r, "--result", "done", "--note", "n")[0], 0)
        self.assertEqual(self.record()["link"], link)

    def test_the_first_line_may_end_in_spaces_and_a_footer_in_crlf_is_no_result(self):
        r = self.claimed()
        line = O.DELIVERY % (1, r)
        self.deliver(1, line + "\r\n\r\n---\r\n_Generated by [Claude Code](x)_")
        self.refused_finish(r)
        self.deliver(1, line + "  \nDelivered.")
        self.assertEqual(self.do("finish", "--run", r, "--result", "done", "--note", "n")[0], 0)

    def test_a_claim_from_before_the_assignment_record_can_still_finish(self):
        self.world(self.task(1, "cw:active", files="cw/a.py"))
        O.write_lock(None, held(1, 0) | {"claims": []})  # no assigned, no claim time: there is no moment to count from
        url = self.pull(1)
        self.assertEqual(self.do("finish", "--run", O.read_lock()[1]["run"], "--result", "review", "--note", "n")[0], 0)
        self.assertEqual(self.record()["link"], url)

    def test_a_decision_and_a_late_hand_off_end_the_assignment(self):
        for text, others in (("CW-DECISION queued\n\nn", 0), ("CW-RESULT review\n\nn", 100)):
            with self.subTest(text):
                r = self.claimed("cw/a.py")
                self.pull(1, 70 + others)
                for _ in range(others):
                    self.deliver(1, "an ordinary comment")
                self.later(minutes=1)
                self.deliver(1, text)
                self.later(minutes=O.LIM["stale_min"])
                self.hub.issues[1]["labels"] = [{"name": "cw:task"}, {"name": "cw:queued"}]
                self.assertEqual(self.do("watch")[1]["action"], "free")
                self.assertNotEqual(self.again(), r)
                self.refused_finish(O.read_lock()[1]["run"], "review")

    def test_done_when_ends_at_the_next_field_or_label(self):
        for line in ("Files: none", "Depends on: none", "Stream: office", "**Notes**"):
            with self.subTest(line):
                text = body().replace("**Done when**\n1. d", "**Done when**\n%s\n1. d" % line)
                self.assertEqual(O.brief(text)["done"], [])

    def test_the_stream_line_and_each_path_are_read_exactly(self):
        self.assertEqual(self.codes("Note\n" + body()), ["stream"])
        self.assertEqual(self.codes(body("cw/a.py", stream="backlog")), [])
        self.assertEqual(O.brief(body("`cw/a.py`, `tests/b.py`"))["files"], ["cw/a.py", "tests/b.py"])
        for bad in ("a[.py", "a].py", "a\\b.py"):
            with self.subTest(files=bad):
                self.assertEqual(self.codes(body(files=bad)), ["files"])

    def test_a_grant_that_is_no_list_an_unmerged_review_and_a_wrong_line_further_on(self):
        it = self.task(5, "cw:queued", files="office/control.py")
        self.assertEqual([c for c, _ in O.unmet(it, {"5": {"office/control.py": True}})], ["grant"])
        self.world({**issue(1, "cw:review"), "state": "closed", "body": body("cw/a.py")})
        self.pull(1, state="closed")
        self.hub.pulls[-1]["merged_by"] = {"login": O.FOUNDER}  # a name without a merge is no acceptance
        self.assertEqual(self.got(), ["dep:1"])
        self.world(self.task(1, "cw:held", deps="none, #9"))  # #9 does not exist; the wrong line is not followed
        self.assertEqual(self.got(), ["dep:1", "unready:1"])

    def test_a_body_with_crlf_reads_the_same(self):
        text = body().replace("**Goal.** g", "**Goal.** g\nand h\nand i")
        self.assertEqual(O.brief(text.replace("\n", "\r\n")), O.brief(text))

    def test_both_names_are_kept(self):
        r = self.claimed(lead="ECHO")
        self.delivery(1, r)
        self.finish(r, "done", "--by", "operations", "--recorded-by", "qa-engineer")
        self.assertEqual((self.record()["by"], self.record()["recorded_by"]), ("operations", "qa-engineer"))
        r = self.claimed(lead="ECHO")
        self.hub.issues[1]["body"] = body(lead="nobody")
        self.delivery(1, r)
        self.refused_finish(r, says="--by")
        self.assertEqual(self.finish(r, "done", "--by", "developer")[0], 0)
        r = self.claimed()
        self.assertEqual(self.finish(r, "blocked")[0], 0)
        self.assertEqual([s for s in O.lock_history(O.read_lock()[0], 4) if "completion" in s], [])

    def test_the_record_of_a_finish_is_not_carried_over(self):
        self.world(self.task(1, "cw:go"), self.task(2, "cw:queued"))
        r = self.do("claim")[1]["run"]
        self.delivery(1, r)
        self.assertEqual(self.finish(r)[1]["next"], 2)
        history = O.lock_history(O.read_lock()[0])
        self.assertEqual(["completion" in s for s in history[:2]], [False, True])  # start_next, then finish
        tip, s = O.read_lock()
        O.write_lock(tip, {**s, "completion": history[1]["completion"]})
        self.do("claim")
        self.assertNotIn("completion", O.read_lock()[1])

    def test_who_records_is_kept_only_when_said(self):
        r = self.claimed()
        self.do("beat", "--run", r, "--agent", "developer", "--recorded-by", "project-lead")
        self.assertEqual(O.read_lock()[1]["recorded_by"], "project-lead")
        self.do("beat", "--run", r, "--agent", "developer")
        self.assertNotIn("recorded_by", O.read_lock()[1])
        for more, want in (((), None), (("--recorded-by", "project-lead"), "project-lead")):
            self.do("work", "--on", 1, "--agent", "developer", "--state", "done", "--note", "n", *more)
            self.assertEqual(json.loads(self.hub.comments[1][-1]["body"][len("OFFICE-WORK "):]).get("recorded_by"), want)

    def test_departments_show_a_delivery_and_older_records_still_read(self):
        done = {"task": 4, "by": "developer", "recorded_by": "project-lead", "link": "L", "result": "done"}
        older = held(3, 90) | {"agent": "developer", "note": "building"}  # no completion field
        out = O.plan_team([lock(agent="project-lead", note="#4 done", completion=done), older], NOW)
        self.assertIn("  NEO (developer): last recorded, 90 min ago, #3: building; delivered #4: L (recorded by ACE)", out)
        self.assertNotIn("delivered", "".join(O.plan_team([older], NOW)))
        self.assertIn("  NEO (developer): no recorded activity; delivered #4: L (recorded by ACE)", O.plan_team([lock(completion=done)], NOW))


    def told(self, n, word):
        return [c["body"] for c in self.hub.comments.get(n, []) if c["body"].startswith(word) and c["user"]["login"] == "github-actions[bot]"]

    def watch(self, times=2):
        with mock.patch.object(O, "comment", lambda n, text: self.deliver(n, text, "github-actions[bot]")):
            for _ in range(times):
                self.do("watch")

    def test_broken_permissions_are_announced_once_and_stop_only_the_tasks_that_need_them(self):
        for name, blob_ in (("missing", None), ("not JSON", "{"), ("not an object", "[]")):
            with self.subTest(name):
                O.run("git", "push", "-q", "origin", ":refs/heads/" + O.C["lock_branch"], ok=True)
                self.world(self.task(1, "cw:queued", files="office/control.py"))
                if blob_ is None:
                    real = self.hub.call

                    def absent(method, path, data, real=real):
                        if path.startswith("contents/"):
                            raise RuntimeError("Not Found (HTTP 404)")
                        return real(method, path, data)
                    self.hub.call = absent
                else:
                    self.hub.blobs["office/grants.json", "main"] = blob_
                self.watch()
                self.assertEqual([x.split("\n")[0] for x in self.told(1, "CW-REFUSED")], ["CW-REFUSED grants"])
                self.assertEqual(self.hub.timers, [])
                self.world(self.task(1, "cw:queued", files="office/control.py"), self.task(2, "cw:queued"))
                self.hub.blobs["office/grants.json", "main"] = blob_ or "{"
                self.assertEqual(self.do("claim")[1]["issue"], 2)

    def test_a_dependency_that_can_never_be_met_is_announced_once_and_keeps_no_timer(self):
        real = lambda: self.hub.call

        def deleted(call):
            def f_(method, path, data):
                if path == "issues/9":
                    raise RuntimeError("This issue was deleted (HTTP 410)")
                return call(method, path, data)
            return f_
        waits = lambda n, d: self.task(n, "cw:queued", deps="#%d" % d)
        for name, found, code in (("404", [waits(1, 9)], "gone:9"), ("410", [waits(1, 9), self.task(9, "cw:held")], "gone:9"),
                                  ("no task", [waits(1, 9), {**self.task(9), "labels": []}], "gone:9"),
                                  ("circle", [waits(1, 2), waits(2, 1)], "dep:2 circle:1"), ("circle further on", [waits(1, 2), waits(2, 3), waits(3, 2)], "dep:2 circle:1")):
            with self.subTest(name):
                self.world(*found, self.task(5, "cw:held"))
                if name == "410":
                    self.hub.call = deleted(real())
                self.watch()
                self.assertEqual([x.split("\n")[0] for x in self.told(1, "CW-REFUSED")], ["CW-REFUSED " + code])
                self.assertEqual(self.hub.timers, [])
        self.world(waits(1, 2), waits(2, 3), self.task(3, "cw:queued"))  # a chain is no circle
        self.assertEqual([c for c, _ in O.unmet(self.hub.issues[1], {})], ["dep:2"])
        self.assertEqual(self.do("claim")[1]["issue"], 3)

    def test_a_passing_read_error_is_tried_again_and_announced_once_after_an_hour(self):
        self.world(self.task(1, "cw:queued", deps="#9"), self.task(9, "cw:held"))
        self.hub.fails = "issues/9"
        self.watch()
        self.assertEqual((self.hub.comments, self.hub.timers, list(O.read_lock()[1]["unread"])), ({}, [{"ref": "main"}], ["1"]))
        written = O.read_lock()[0]
        self.later(minutes=59)
        self.watch(1)
        self.assertEqual((self.hub.comments, O.read_lock()[0]), ({}, written))  # nothing new, nothing written
        self.later(minutes=1)
        self.hub.timers.clear()
        self.watch()
        self.assertEqual((len(self.told(1, "CW-UNREAD")), self.hub.timers), (1, []))
        self.assertIn("@" + O.FOUNDER, self.told(1, "CW-UNREAD")[0])
        self.assertIn("#9 cannot be read", self.told(1, "CW-UNREAD")[0])
        self.hub.fails = None
        self.watch(1)
        self.assertEqual(O.read_lock()[1]["unread"], {})
        self.later(minutes=1)
        self.hub.fails = "issues/9"  # a new incident has its own hour
        self.watch()
        self.assertEqual(len(self.told(1, "CW-UNREAD")), 1)
        self.later(minutes=60)
        self.watch()
        self.assertEqual(len(self.told(1, "CW-UNREAD")), 2)

    def test_what_cannot_be_read_is_not_written_down_while_a_run_holds_the_claim(self):
        self.world(self.task(1, "cw:queued", deps="#9"), self.task(9, "cw:held"))
        O.write_lock(None, held(8, 0))
        before = O.read_lock()
        self.hub.fails = "issues/9"
        with mock.patch.object(O, "comment") as sent:
            O.tell_refused()
        sent.assert_not_called()
        self.assertEqual(O.read_lock(), before)

    def test_a_record_that_repeats_a_call_is_no_second_call(self):
        kicks = {"2": {"n": 0, "at": ago(20)}}
        idle = [lock(at=ago(10), kicks=kicks), lock(at=ago(30), kicks=kicks), lock(at=ago(60))]
        self.assertIn("answered 1 call:", O.causes(idle, ago(0), ago(60)))

    def test_add_refuses_a_dependency_that_is_not_there_before_it_creates_anything(self):
        self.world({**self.task(1), "labels": []})
        for number in (1, 9):
            Path("body").write_text(body(deps="#%d" % number).split("\n", 2)[2])
            with self.assertRaises(SystemExit) as e:
                self.do("add", "--stream", "office", "--title", "new", "--body-file", "body")
            self.assertIn("#%d, which does not exist or is not a task" % number, str(e.exception))
        self.hub.fails = "issues/9"
        with self.assertRaises(RuntimeError):
            self.do("add", "--stream", "office", "--title", "new", "--body-file", "body")
        self.assertEqual(list(self.hub.issues), [1])

    def test_a_dependency_counts_as_merged_only_by_its_latest_pull_request(self):
        dep = {**issue(1, "cw:done"), "state": "closed", "body": body("cw/a.py")}
        it = self.task(2, "cw:queued", deps="#1")
        for later_, ok in ((None, False), ("2026-12-21T00:00:00Z", True)):
            self.world(dep)
            self.pull(1, 70, "closed", "2026-12-20T00:00:00Z")
            self.pull(1, 71, "closed", later_)
            self.assertEqual([c for c, _ in O.unmet(it, {})], [] if ok else ["dep:1"])

    # ---------- #222: a refused report is no delivery; what ECHO wrote down on #218 ----------
    def test_a_report_the_guard_refused_is_no_delivery(self):
        """As on #204: the guard refused the report, so GitHub never got it. What is there only speaks of it."""
        r = self.claimed()
        line = O.DELIVERY % (1, r)
        self.refused_finish(r)  # absent
        for text in ["OFFICE-WORK " + json.dumps({"agent": "developer", "state": "done", "note": "report refused by guard"}),
                     "The guard refused this report:\n" + line + "\n\nDone.", "CW-REPORT NEO: PASS\n\nThe report itself was refused."]:
            with self.subTest(text):
                self.deliver(1, text)
                self.refused_finish(r)
                self.refused_finish(r, "review")
        self.assertEqual(self.finish(r, "blocked")[0], 0)
        self.assertEqual([s for s in O.lock_history(O.read_lock()[0]) if "completion" in s], [])  # nothing for the page to show as delivered

    def test_an_open_later_pull_request_asks_for_the_link_of_the_merged_one(self):
        r = self.claimed("cw/a.py")
        url = self.pull(1, 70, "closed", self.now.isoformat())
        self.pull(1, 71)
        self.refused_finish(r, says="merge the pull request")
        self.assertEqual(self.finish(r, "done", "--link", url)[0], 0)

    def test_without_an_assignment_record_the_count_begins_with_the_latest_claim(self):
        self.world(self.task(1, "cw:active", files="cw/a.py"))
        O.write_lock(None, held(1, 0) | {"claims": [ago(600), ago(5)]})
        run_ = O.read_lock()[1]["run"]
        self.pull(1, commit=ago(30))
        self.refused_finish(run_, "review")  # a commit from before the latest claim
        self.hub.pulls.clear()
        self.pull(1, 71, commit=ago(1))
        self.assertEqual(self.finish(run_, "review")[0], 0)

    def test_a_restart_that_requeues_keeps_the_assignment(self):
        self.claimed("cw/a.py")
        assigned = O.read_lock()[1]["assigned"]
        self.later(minutes=O.LIM["stale_min"])
        self.hub.issues[1]["body"] = body("cw/a.py", deps=None)  # the checks before a restart now fail
        self.assertEqual(self.do("watch")[1]["action"], "requeue")
        self.assertEqual(O.read_lock()[1].get("assigned"), assigned)

    def test_a_claim_that_changed_while_unread_times_were_kept_is_left_alone(self):
        self.world()
        O.run("git", "push", "-q", "origin", ":refs/heads/" + O.C["lock_branch"], ok=True)
        with mock.patch.object(O, "write_lock", side_effect=O.Lost("taken")):
            self.assertEqual(list(O.unread_since({8: [("unread", "x")]})), ["8"])

    # ---------- the one dependency line (added criterion 4 of #218) ----------
    def whys(self, text, n=None):
        return "; ".join(w for _, w in O.faults(text, n))

    def got(self, deps="#1", *more, n=20):
        """What keeps task n from starting, with the dependencies given."""
        return [c for c, _ in O.unmet(self.task(n, "cw:queued", deps=deps), {}, *more)]

    def refused_add(self, text):
        Path("body").write_text(text.split("\n", 2)[2])
        before = list(self.hub.issues)
        with self.assertRaises(SystemExit) as e:
            self.do("add", "--stream", "office", "--title", "new", "--body-file", "body")
        self.assertEqual(list(self.hub.issues), before)
        return str(e.exception)

    def test_the_accepted_forms_of_the_dependency_line(self):
        most = ", ".join("#%d" % k for k in range(1, 21))
        for line, numbers in (("Depends on: none", []), ("Depends on: #12", [12]), ("Depends on: #12, #15", [12, 15]), ("Depends on: #999999999   ", [999999999]),
                              ("Depends on: " + most, list(range(1, 21)))):
            for end in ("\n", "\r\n", "\r", "\u2028"):
                with self.subTest(line=line, end=end):
                    text = body(deps=None, more="x" + end + line + end + "y\n")
                    self.assertEqual((self.codes(text, 30), O.brief(text)["depends"]), ([], numbers))
        self.assertEqual(self.codes(body(deps=None, more="```\nDepends on: none\n```\n")), [])

    def test_a_line_outside_the_format_is_refused_with_its_number(self):
        for deps in ("#012", "#0", "#1234567890", "#1,#2", "#1,  #2", "#1, #2,", "1", "#1 and #2", "None", "none.", "none, none", "#1\t", "", "#1 (first)", "#\uff11"):
            with self.subTest(deps):
                text = body(deps=deps)
                self.assertEqual((self.codes(text), O.brief(text)["depends"]), (["depends:form"], None))
        line = body().split("\n").index("Depends on: none") + 1
        for text, code in ((body(deps="none, #3"), "mixed"), (body(deps="#3, none"), "mixed"), (body(deps="#3, #3"), "twice"),
                           (body(deps=", ".join("#%d" % k for k in range(1, 22))), "long"), (body(deps=" none"), "form")):
            with self.subTest(text):
                self.assertEqual(self.codes(text), ["depends:" + code])
                self.assertIn("line %d" % line, self.whys(text))
                self.assertIn(O.FORM, self.whys(text))
        self.assertEqual(self.codes(body(deps=None)), ["depends:missing"])
        self.assertIn(O.FORM, self.whys(body(deps=None)))
        for second in ("Depends on: none", "Depends on: #3"):
            text = body(more=second + "\n")
            self.assertEqual(self.codes(text), ["depends:many"])
            self.assertIn("lines %d, %d" % (line, line + 1), self.whys(text))
        self.assertEqual(self.codes(body(deps="#7"), 7), ["depends:self"])
        self.assertIn("line %d: the task names itself" % line, self.whys(body(deps="#7"), 7))
        secret = body(deps=None, more="Depends on the zebra\n")
        self.assertNotIn("zebra", self.whys(secret))

    def test_what_is_a_dependency_line(self):
        for line in ("depends on: none", "- Depends on: #3", "* [x] Depends on: #3", "[ ] [X] depends on: #3", "a) Depends on: #3", "| Depends on | #3 |", "| x | Depends on | #3 |",
                     "`Depends on: #3`", "**Depends on:** #3", "<b>Depends on:</b> #3", "Depends&nbsp;on: #3", "Depends<!>&#160;on #3", "x) De<i>pend</i>s on #3", "<Depends on: #3>", "- [x] Depends: #3", "[ ] [X] Dependencies", "[x] [ ] Depend",
                     "De&shy;pends: #3", "<b>Dep</b>ends", "Depends_on: #3", "Depends: #3", "Dependencies: #3", "Dependency-free", "Also depends on #3",
                     "\uff24\uff45\uff50\uff45\uff4e\uff44\uff53: #3", "Also depends on \uff03\uff13", "3. Depends #3", "> depend", "Depending on the result, see #3."):
            with self.subTest(line):
                self.assertTrue(O.declares(line))
                self.assertEqual(self.codes(body(more=line + "\n")), ["depends:many", "depends:form"])
        for text in (body(deps=None, more="x\rDepends_on: #3\n"), body(deps=None, more="```\n  Depends on: #3\n```\n")):
            self.assertEqual(self.codes(text), ["depends:form"])
        for line in ("Requires #3", "Blocked by: #3", "Waits for #3", "It depends on the founder, see #3.", "Also depends on 3", "D\u0435pends on: #3", "Independent", "| x | Depends | #3 |",
                     "e\u0301 [x] y", "", "Stream: office"):
            with self.subTest(line):
                self.assertFalse(O.declares(line))

    def test_add_and_every_start_refuse_each_fault_of_the_chain(self):
        closed = lambda n, **k: {**self.task(n, "cw:done", **k), "state": "closed"}
        wait = lambda n, deps, **k: self.task(n, "cw:held", deps=deps, **k)
        stranger = {**wait(9, "none"), "user": {"login": "stranger"}}
        for name, found, code, says in (
                ("missing", [], "gone:1", "#1, which does not exist"),
                ("a stranger's", [{**stranger, "number": 1}], "gone:1", "#1, which"),
                ("further along", [wait(1, "#9")], "dep:1 gone:9", "#9, which does not exist"),
                ("circle", [wait(1, "#2"), wait(2, "#1")], "dep:1 circle:20", "circle"),
                ("chain task names itself", [wait(1, "#1")], "dep:1 circle:20", "circle"),
                ("circle past the first", [wait(1, "#2"), wait(2, "#3"), wait(3, "#2")], "dep:1 circle:20", "circle"),
                ("unfinished without the line", [wait(1, None)], "dep:1 unready:1", "#1 is not finished"),
                ("unfinished further along", [wait(1, "#2"), wait(2, None)], "dep:1 unready:2", "#2 is not finished"),
                ("unfinished, wrong line", [wait(1, "#2, x")], "dep:1 unready:1", "#1 is not finished"),
                ("closed, never merged, without the line", [closed(1, deps=None, files="cw/a.py")], "dep:1 unready:1", "#1 is not finished")):
            with self.subTest(name):
                self.world(*found)
                self.assertEqual(" ".join(self.got()), code)
                why = self.refused_add(body(deps="#1"))
                self.assertIn(says, why)
                self.assertIn("line ", why)
                self.assertIn(O.FORM, why)
        self.world()
        for deps, word in ((None, "no dependency line"), ("none, #3", "together with numbers"), ("#3, #3", "twice"), ("x", "not in the format")):
            self.assertIn(word, self.refused_add(body(deps=deps)))
        for n, deps in enumerate((None, "x", "none, #3", "#3, #3", "#1"), 1):
            self.world(self.task(1, "cw:go", deps=deps))
            O.run("git", "push", "-q", "origin", ":refs/heads/" + O.C["lock_branch"], ok=True)
            self.assertEqual(self.do("claim")[0], 3, deps)
            self.assertEqual((self.do("watch")[1]["action"], O.read_lock()[0]), ("none", None), deps)  # no run, no attempt
        self.world(wait(1, "none"), closed(2, deps=None))  # finished needs no line; unfinished with it is only waited for
        self.assertEqual(self.got("#1, #2"), ["dep:1"])
        Path("body").write_text(body(deps="#1").split("\n", 2)[2])
        self.assertEqual(self.do("add", "--stream", "office", "--title", "waits", "--body-file", "body")[1]["issue"], 3)

    def test_a_restart_runs_the_same_dependency_checks(self):
        self.world(self.task(1, "cw:go"))
        self.do("claim")
        self.hub.issues[1]["body"] = body(deps=None)
        self.later(minutes=O.LIM["stale_min"])
        got = self.do("watch")[1]
        self.assertEqual((got["action"], self.hub.labels(1), O.read_lock()[1]["state"]), ("requeue", ["cw:queued"], "free"))
        self.world(self.task(1, "cw:go"), self.task(2, "cw:queued", deps=None), self.task(3, "cw:queued"))  # the next one after a finish
        O.run("git", "push", "-q", "origin", ":refs/heads/" + O.C["lock_branch"])
        r = self.do("claim")[1]["run"]
        self.delivery(1, r)
        self.assertEqual(self.finish(r)[1]["next"], 3)

    def test_chains_are_followed_to_fifty_tasks(self):
        chain = lambda k: [self.task(n, "cw:held", deps="#%d" % (n + 1) if n < k else "none") for n in range(1, k + 1)]
        self.world(*chain(50))
        self.assertEqual(self.got(n=200), ["dep:1"])
        self.world(*chain(51))
        with mock.patch.object(O, "waits_for", wraps=O.waits_for) as looked:
            self.assertEqual(self.got(n=200), ["dep:1", "chain"])
        self.assertEqual(looked.call_count, 50)
        self.assertIn("more than 50", self.refused_add(body(deps="#1")))

    def test_one_look_reads_each_task_once_in_add_report_and_restart(self):
        reads = []

        def read(call):
            def f_(method, path, data):
                if path == "issues/9":
                    reads.append(path)
                return call(method, path, data)
            return f_
        self.world(self.task(9, "cw:held"), self.task(8, "cw:held", deps="#9"), self.task(1, "cw:go", deps="none"))
        self.hub.call = read(self.hub.call)
        Path("body").write_text(body(deps="#8, #9").split("\n", 2)[2])
        self.do("add", "--stream", "office", "--title", "new", "--body-file", "body")
        self.assertEqual(len(reads), 1)
        self.hub.issues[2] = {**self.task(2, "cw:held", deps="#9"), "state": "open"}
        reads.clear()
        self.report()
        self.assertEqual(len(reads), 1)
        O.run("git", "push", "-q", "origin", ":refs/heads/" + O.C["lock_branch"], ok=True)
        self.world(self.task(9, "cw:held"), self.task(1, "cw:go"), self.task(2, "cw:queued", deps="#9"))
        self.do("claim")
        self.hub.issues[1]["body"] = body(deps="#9")
        self.later(minutes=O.LIM["stale_min"])
        reads.clear()
        self.hub.call = read(self.hub.call)
        with mock.patch.dict(os.environ, {"GITHUB_ACTIONS": "true"}):
            self.assertEqual(O.recover(mock.Mock(dry=False))["action"], "requeue")
        self.assertEqual(len(reads), 1)

    def report(self):
        """The text of the report, with the stand-in as GitHub."""
        real, out = O.api, io.StringIO()
        api = lambda path, *a, **k: {"workflow_runs": []} if path.startswith("actions/") else real(path, *a, **k)
        with contextlib.redirect_stdout(out), mock.patch.object(O, "api", api), mock.patch.object(O, "office_switch", return_value=("on", False)):
            O.cmd_report(None)
        return out.getvalue()

    def test_an_unreadable_task_further_along_stops_the_start_and_uses_nothing(self):
        self.world(self.task(1, "cw:queued", deps="#8"), self.task(8, "cw:held", deps="#9"), self.task(9, "cw:held"))
        self.hub.fails = "issues/9"
        self.assertEqual(self.got(n=1, deps="#8"), ["dep:8", "unread"])
        self.assertEqual((self.do("claim")[0], O.read_lock()[0]), (3, None))
        Path("body").write_text(body(deps="#8").split("\n", 2)[2])
        with self.assertRaises(RuntimeError) as e:
            self.do("add", "--stream", "office", "--title", "new", "--body-file", "body")
        self.assertIn("#9 cannot be read", str(e.exception))
        self.assertEqual(list(self.hub.issues), [1, 8, 9])
        self.watch()
        self.assertEqual(self.hub.timers, [{"ref": "main"}])

    def test_tasks_without_the_line_are_named_queued_and_held(self):
        self.world(self.task(1, "cw:queued", deps=None), self.task(2, "cw:held", deps=None), self.task(3, "cw:held", deps="#9"), self.task(4, "cw:held"),
                   self.task(5, "cw:held", deps="#4"), self.task(6, "cw:held", deps="#6"))
        before = json.dumps(self.hub.issues)
        said_ = self.report()
        self.assertIn("Refused, not started: 1\n  #1 it has no dependency line", said_)
        held_ = said_.split("Held, would be refused: 3\n")[1].split("\n")[:3]
        self.assertEqual([x.split()[0] for x in held_], ["#2", "#3", "#6"])
        self.assertIn("no dependency line", held_[0])
        self.assertIn("#9, which does not exist", held_[1])
        self.assertIn("names itself", held_[2])
        self.assertEqual((json.dumps(self.hub.issues), self.hub.comments, self.hub.timers, O.read_lock()[0]), (before, {}, [], None))
        self.hub.fails = "issues/9"
        self.assertIn("#9 cannot be read", O.held_back(list(self.hub.issues.values()), {})[3][0][1])
        self.hub.fails = None
        self.watch()
        self.assertEqual((list(self.hub.comments), [x.split("\n")[0] for x in self.told(1, "CW-REFUSED")]), ([1], ["CW-REFUSED depends:missing"]))

    def test_a_dependency_reason_is_told_once_beside_a_new_one(self):
        self.world(self.task(1, "cw:queued", deps=None))
        self.watch()
        self.hub.issues[1]["body"] = body(deps=None, lead="nobody")
        self.watch()
        told = self.told(1, "CW-REFUSED")
        self.assertEqual([x.split("\n")[0] for x in told], ["CW-REFUSED depends:missing", "CW-REFUSED lead"])
        self.assertNotIn("dependency line", told[1])

    def test_the_help_of_add_shows_the_line(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), mock.patch.object(sys, "argv", ["control.py", "add", "--help"]), mock.patch.dict(os.environ, {"COLUMNS": "300"}):
            with self.assertRaises(SystemExit):
                O.main()
        self.assertIn(O.FORM, out.getvalue())

    def test_any_long_body_is_read_in_under_two_seconds(self):
        n = 65536
        for text in ("<" * n, "&" * n, "<a" * (n // 2), "&a" * (n // 2), "&#" * (n // 2), "[" * n, "\u0301\u0316" * (n // 2), "a" + "\u0316\u0301" * (n // 2),
                     "\u0345\u0316" * (n // 2), "\ufdfa" * n, "Depends\n" * (n // 8), "\n" * n, "#" * n, "e\u0301" * (n // 2)):
            with self.subTest(ascii(text[:12])):
                start = time.perf_counter()
                O.brief(text), O.faults(text, 2)
                self.assertLess(time.perf_counter() - start, 2)

    def test_a_long_line_is_read_in_under_a_second(self):
        n = 65536
        lines = [c * n for c in " -0|*#`>[(."] + ["1." * (n // 2), "- " * (n // 2), "[ ]" * (n // 3), "| " * (n // 2), "- " + " " * n, "1. " + "-" * n]
        for start in ("Depends", "Depends on", "Depends on:", "Depends on: #1", "Depends on: #", "Dependencies:", "Blocked by", "Depends on https://github.com/",
                      "Files:", "Files: ", "Stream:", "**Goal", "**Done when**\n", "**Done when**\n1. ", "**Done when**\n- [", "**Lead:**", "Lead:"):
            lines += [start + c * n for c in " -0#,"]
        for start in ("Depends on issue", "Depends on issue #", "Requires #3", "Requires: #", "| Requires |", "Blocked on", "[Depends on](", "Depends on https://github.com/x"):
            lines += [start + c * n for c in " -0#(a"]
        lines += [c * n for c in ("<", "&", "]", "\ufeff")] + [c * (n // len(c)) for c in ("<a", "](", "&a", "a) ", "#3 ", "and ", "https://github.com/ ")]
        lines += ["Depends on: #" + "1" * n, "Depends on: #1, #" + "1" * n, "Depends on https://github.com/" + "/" * n, "Files: " + "a, " * (n // 3), "Depends" + " " * n + "on #1"]
        for line in lines:
            with self.subTest(line[:30]):
                text = body().replace("Files: none\n", "") + line + "\n"
                start = time.perf_counter()
                O.brief(text), O.faults(text, 2)
                self.assertLess(time.perf_counter() - start, 1)


def f(name, status="added", n=10):
    return {"filename": name, "status": status, "additions": n, "deletions": 0, "patch": "@@ -1 +1 @@\n+const a = 1;"}


def pr(**k):
    return {"head": {"sha": SHA, "ref": "claude/cw-task-9", "repo": {"full_name": O.REPO}}, "base": {"ref": "main"}, "mergeable": True, "user": {"login": O.FOUNDER}, "draft": False, **k}


def said(text, who=O.FOUNDER, app={"slug": "claude"}, edited=False):
    return {"body": text, "user": {"login": who}, "performed_via_github_app": app, "created_at": "1", "updated_at": "2" if edited else "1"}


def check(conclusion="success", slug="github-actions", i=1):
    return {"id": i, "name": "cw-tests", "status": "completed", "conclusion": conclusion, "app": {"slug": slug}, "details_url": "https://github.com/x/actions/runs/55/job/1"}


def task_issue(files="cw/web/office.js, cw/web/app.js", stream="product", n=9, label="cw:review", **k):
    return {"state": "open", **issue(n, label, **k), "body": "Stream: %s\n\nGoal.\nFiles: %s\n" % (stream, files)}


def context(**k):
    """Everything a merge without the founder needs, in order: commit 10:00, ECHO's check 10:20, verdict 10:30; main changed 09:00, tests created 10:05."""
    day = "2026-12-24T%s:00Z"
    return {"task": task_issue(), "history": [{"agent": "qa-engineer", "issue": 9, "state": "held", "at": day % "10:20"}], "pushed": day % "10:00", "main": day % "09:00",
            "tested": day % "10:05", **k}


QA, LOW = {**said("CW-QA PASS " + SHA), "created_at": "2026-12-24T10:30:00Z", "updated_at": "2026-12-24T10:30:00Z"}, [f("docs/NEW_ACCEPTANCE.md"), f("cw/web/office.js", "modified")]


class Gate(unittest.TestCase):
    def gate(self, files=LOW, comments=(QA,), checks=(check(),), p=None, **k):
        return O.plan_gate(p or pr(), files, list(comments), list(checks), context(**k))

    def test_before_the_hand_off_nobody_is_told_to_approve(self):
        for label, state, later in [("cw:active", "open", True), ("cw:go", "open", True), ("cw:queued", "open", True), ("cw:blocked", "open", False), ("cw:held", "open", False), ("cw:active", "closed", False)]:
            g = self.gate(task=task_issue(label=label, state=state))
            self.assertEqual((g["state"], g["auto_merge"], O.LATER in g["open"], "needs the founder" in "; ".join(g["open"])), ("pending", False, later, not later), (label, state))
        g = self.gate(files=[f("cw/store.py", "modified")], task=task_issue(label="cw:active"))  # another reason as well: that one is the founder's
        self.assertIn("needs the founder", "; ".join(g["open"]))

    def test_size_counts_the_product_apart_from_new_tests(self):
        for files, risk in [([f("cw/web/app.js", "modified", 400), f("tests/test_new.py", n=1500), f("docs/NEW_ACCEPTANCE.md", n=500)], "low"),
                            ([f("cw/web/app.js", "modified", 401)], "consequential"), ([f("cw/web/app.js", "modified", 200), f("cw/web/office.js", "modified", 201)], "consequential"),
                            ([f("tests/test_new.py", n=2001)], "consequential"), ([f("docs/PLAN.md", n=401)], "consequential")]:
            self.assertEqual(self.gate(files)["risk"], risk, files)

    def test_lines_that_reach_further_than_the_page_need_the_founder(self):
        for line in ["fetch('https://x.example')", 'fetch("//x.example")', "fetch(u)", "new EventSource(u)", "new Image()", "a.src = b", "navigator.serviceWorker.register('/x.js')", "api('POST', url)", "api(`PUT`, url)", "method: `DELETE`",
                     "send({ op: 'render' })", "{ action: 'approve' }", "{ verdict: \"approved\" }", "url + '/transition'", "url + '/lock'", "frame.srcdoc = x", "setTimeout('a()')", "Function('a')()", "el.setAttribute('onclick', x)", "import x from './a.js'", "location.assign(u)", "window.open(u)", "form.submit()", "background: url(//x.example/a)", "api(method, u)",
                     "eval('1')", "new Function('a')", "a.innerHTML = b", "a.outerHTML = b", "a.insertAdjacentHTML('x', b)", "document.write(a)",
                     "document.cookie = a", "localStorage.setItem('a', 1)", "sessionStorage.a = 1", "indexedDB.open('a')", "import('./a.js')", "new XMLHttpRequest()",
                     "new WebSocket(a)", "navigator.sendBeacon(a)", "'<script>'", "method: 'DELETE'", 'method: "DELETE"', "post(`/api/jobs/${id}/approve`)", "post('/api/x/deliver')"]:
            for sign in "+-":  # a removed guard matters as much as an added call
                g = self.gate([{**f("cw/web/app.js", "modified"), "patch": "@@ -1 +1 @@\n %s\n%s  %s" % ("same", sign, line)}])
                self.assertEqual((g["risk"], g["auto_merge"]), ("consequential", False), sign + line)
        self.assertEqual(self.gate([{**f("cw/web/app.js", "modified"), "patch": "@@ -1 +1 @@\n fetch('https://x')\n+const a = 1;"}])["risk"], "low")  # an unchanged line beside it
        for line in ["el.setAttribute('aria-label', name)", "text('Import a reply')", "text('Delivered, waiting for approval')", "const locked = item.locked", "setTimeout(show, 50)"]:
            self.assertEqual(self.gate([{**f("cw/web/app.js", "modified"), "patch": "@@ -1 +1 @@\n+" + line}])["risk"], "low", line)
        for p in ("docs/FUNCTIONAL_GAP_AUDIT.md", "docs/backlog/PRODUCT.md", "docs/backlog/ORDER.md", "docs/backlog/x.sh"):
            self.assertEqual(self.gate([f(p, "modified")])["risk"], "consequential", p)
        unread = f("cw/web/app.js", "modified")
        del unread["patch"]
        self.assertEqual(self.gate([unread])["risk"], "consequential")

    def test_only_what_the_task_names(self):
        for name, task in [("no task", None), ("another task", task_issue(n=8)), ("a stranger's", task_issue(who="stranger")), ("another file", task_issue("cw/web/app.js")),
                           ("part of a name", task_issue("cw/web/office.jsx")), ("names no files", {**task_issue(), "body": "Stream: product\n\nGoal."}), ("no body", {**task_issue(), "body": None}),
                           ("office stream", task_issue(stream="office")), ("unknown stream", task_issue(stream="other"))]:
            g = self.gate(task=task)
            self.assertEqual((g["risk"], g["state"], g["auto_merge"]), ("consequential", "pending", False), name)
        for label, state in [("cw:active", "open"), ("cw:blocked", "open"), ("cw:held", "open"), ("cw:queued", "open"), ("cw:review", "closed")]:
            self.assertFalse(self.gate(task=task_issue(label=label, state=state))["auto_merge"], label + state)
        for ref in ("office/x", "claude/cw-task-9-x", "claude/cw-task-", None):
            self.assertFalse(self.gate(p=pr(head={"sha": SHA, "ref": ref, "repo": {"full_name": O.REPO}}))["auto_merge"], ref)
        self.assertTrue(self.gate(task=task_issue("`cw/web/office.js`, cw/web/app.js\r"))["auto_merge"])

    def test_proof_beside_the_verdict(self):
        day, echo = "2026-12-24T%s:00Z", {"agent": "qa-engineer", "issue": 9, "state": "held", "at": "2026-12-24T10:20:00Z"}
        for name, k in [("no record", {"history": []}), ("another agent", {"history": [{**echo, "agent": "developer"}]}), ("another task", {"history": [{**echo, "issue": 8}]}),
                        ("before the commit", {"pushed": day % "10:25"}), ("after the verdict", {"history": [{**echo, "at": day % "10:31"}]})]:
            g = self.gate(**k)
            self.assertEqual((g["state"], g["auto_merge"], g["test_again"]), ("pending", False, False), name)
        for fits in (None, False):
            self.assertEqual(self.gate(p=pr(mergeable=fits))["state"], "pending")
        for k in ({"main": day % "10:06"}, {"tested": None}):  # main moved on: the old result proves nothing about the two together
            g = self.gate(**k)
            self.assertEqual((g["state"], g["auto_merge"], g["test_again"]), ("pending", False, True))
        self.assertFalse(self.gate(checks=[check("failure")], main=day % "10:06")["test_again"])
        self.assertFalse(self.gate(checks=[{**check(None), "status": "in_progress"}], main=day % "10:06")["test_again"])  # never two at once
        g = self.gate(comments=[QA, said("CW-APPROVE " + SHA, app=None)], history=[])
        self.assertEqual((g["state"], g["auto_merge"]), ("success", False))  # the founder may take the place of the proof, and then merges

    def test_low_risk_passes(self):
        g = self.gate()
        self.assertEqual((g["state"], g["risk"], g["auto_merge"]), ("success", "low", True))

    def test_consequential_changes(self):
        for x in [f("cw/store.py", "modified"), f(".github/workflows/x.yml"), f(".claude/settings.json"), f("CLAUDE.md", "modified"), f("office/office.json", "modified"),
                  f("tests/test_w1a.py", "modified"), f("docs/W1A_ACCEPTANCE.md", "modified"), f("docs/PROGRESS.md", "modified"), f("evidence/f2c/a.json"),
                  f("cw/web/office.js", "removed"), f("cw/web/office.js", "renamed"), f("cw/web/office.js", "modified", 401), f("cw/web/sub/x.js"),
                  f("cw/web/consult.js", "modified"), f("docs/office/CHARTER.md", "modified"), f("tests/harness.py"),
                  f("cw/web/inline.js", "modified"), f("cw/web/versions.js", "modified"), f("docs/SPECIFICATION.md", "modified"), f("docs/RUNTIME_CONTRACT.md", "modified"),
                  f("docs/VIDEO_REQUIREMENTS.md", "modified"), f("docs/archive/a.md"), f("docs/X_RESULTS.md", "modified"), f(".claude/hooks/cloud_guard.py", "modified"),
                  f(".claude/agents/developer.md", "modified"), f("office/ci/run.py", "modified"), {**f("cw/web/office.js", "modified", 0), "deletions": 401}]:
            with self.subTest(x["filename"], s=x["status"]):
                g = self.gate([x])
                self.assertEqual((g["risk"], g["state"], g["auto_merge"]), ("consequential", "pending", False))
        self.assertEqual(self.gate([f("docs/a%d.md" % i) for i in range(7)])["risk"], "consequential")
        self.assertEqual(self.gate([])["risk"], "consequential")

    def test_founder_approval_opens_the_gate_but_never_auto_merges(self):
        big = [f("cw/store.py", "modified")]
        g = self.gate(big, [QA, said("CW-APPROVE " + SHA[:12], app=None)])
        self.assertEqual((g["state"], g["auto_merge"]), ("success", False))
        for bad in [said("CW-APPROVE " + SHA[:12]), said("CW-APPROVE " + SHA[:12], who="stranger", app=None),
                    said("CW-APPROVE " + SHA[:12], app=None, edited=True), said("CW-APPROVE " + "b" * 12, app=None),
                    said("CW-APPROVE " + SHA[:12], who=O.FOUNDER + "x", app=None), said("CW-APPROVE " + SHA + "a", app=None),
                    said("CW-APPROVE " + SHA[:9], app=None), said("Not yet: CW-APPROVE " + SHA[:12], app=None)]:
            self.assertEqual(self.gate(big, [QA, bad])["state"], "pending")

    def test_evidence_is_required_for_the_exact_commit(self):
        for c in [[], [said("CW-QA PASS " + "b" * 40)], [said("CW-QA PASS " + SHA, who="stranger")]]:
            self.assertEqual(self.gate(comments=c)["state"], "pending")
        self.assertEqual(self.gate(comments=[QA, said("CW-QA FAIL " + SHA)])["state"], "failure")
        big = [f("cw/store.py", "modified")]
        self.assertEqual(self.gate(big, [said("CW-APPROVE " + SHA[:12], app=None)])["state"], "pending")  # the founder's approval does not take the place of QA
        self.assertEqual(self.gate(checks=[])["state"], "pending")
        self.assertEqual(self.gate(checks=[check(slug="other")])["state"], "pending")
        self.assertEqual(self.gate(checks=[check(), check("failure", i=2)])["state"], "failure")
        self.assertEqual(self.gate(checks=[{**check(), "name": "plan"}])["state"], "pending")  # another check proves nothing about the tests
        self.assertEqual(self.gate(checks=[check(), {**check(None, i=2), "status": "in_progress"}])["state"], "pending")
        for ended in ("cancelled", "timed_out", "skipped", "neutral", "action_required", "stale", None):
            self.assertEqual(self.gate(checks=[check(ended)])["state"], "failure", ended)
        self.assertEqual(self.gate(p=pr(draft=True))["state"], "pending")
        self.assertEqual(self.gate(p=pr(user={"login": "stranger"}))["state"], "failure")
        self.assertEqual(self.gate(p=pr(head={"sha": SHA, "repo": {"full_name": "stranger/fork"}}))["state"], "failure")
        self.assertEqual(self.gate(p=pr(head={"sha": SHA, "repo": None}))["state"], "failure")


class Select(unittest.TestCase):
    M = ["tests.test_w1a", "tests.test_x", "tests.test_x_browser", "autoeval.test_y"]

    def test_code_runs_everything_once_and_docs_run_smoke(self):
        s = O.shards(["cw/web/app.js"], self.M, 3)
        self.assertEqual(sorted(sum(s, [])), sorted(self.M))
        self.assertEqual(O.shards(["docs/a.md"], self.M), [["tests.test_w1a"]])
        self.assertEqual(sum(O.shards(["tests/test_x.py"], self.M), []), ["tests.test_w1a", "tests.test_x"])

    def test_the_real_command_sees_every_kind_of_change(self):
        root = Path(O.__file__).parent.parent
        every = sorted("%s.%s" % (d, p.stem) for d in ("tests", "autoeval") for p in (root / d).glob("test_*.py"))
        self.assertGreater(len([m for m in every if "browser" in m]), 10)
        self.assertGreater(len([m for m in every if m.startswith("autoeval.")]), 0)
        smoke, here = sorted(["tests.test_w1a", *(m for m in every if m.startswith("tests.test_office_"))]), os.getcwd()  # #240: the office's own tests run for every change
        with tempfile.TemporaryDirectory() as d:
            git = lambda *a: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=d, check=True, capture_output=True)
            git("init", "-q")
            for p in ("cw/a.py", "cw/web/inline.js", "autoeval/a.py", "docs/a.md", "tests/test_x.py"):
                (Path(d) / p).parent.mkdir(parents=True, exist_ok=True)
                (Path(d) / p).write_text("one\ntwo\nthree\n" + p)
            git("add", "-A"), git("commit", "-qm", "base"), git("branch", "base")
            try:
                os.chdir(d)
                for name, change, want in [
                    ("edited", lambda: Path("cw/a.py").write_text("x"), every), ("deleted", lambda: Path("cw/a.py").unlink(), every),
                    ("moved out", lambda: Path("cw/web/inline.js").rename("docs/inline.js"), every), ("moved in", lambda: Path("docs/a.md").rename("cw/a.md"), every),
                    ("accent", lambda: Path("cw/web/\u00e9.js").write_text("x"), every), ("space", lambda: Path("cw/web/a b.js").write_text("x"), every),
                    ("autoeval", lambda: Path("autoeval/a.py").write_text("x"), every), ("docs", lambda: Path("docs/a.md").write_text("x"), smoke),
                    ("a test", lambda: Path("tests/test_w1b.py").write_text("x"), smoke + ["tests.test_w1b"]), ("nothing", lambda: None, smoke),
                ]:
                    with self.subTest(name):
                        git("checkout", "-q", "--detach", "base")
                        change()
                        git("add", "-A"), git("commit", "-q", "--allow-empty", "-m", name)
                        for all_, expect in ((False, want), (True, every)):
                            jobs = O.cmd_select(argparse.Namespace(base="base", all=all_))["include"]
                            self.assertEqual(sorted(m for j in jobs for m in j["modules"].split()), expect)
                            self.assertEqual([j["n"] for j in jobs], list(range(1, len(jobs) + 1)))
            finally:
                os.chdir(here)


def traced(test, team, raw):
    """No row says more than a record shows: its link and its time are those of one record that was read, and "completed" points at a delivery."""
    records, delivery = set(), set()
    for c in raw["lock"]:
        try:
            x = json.loads(c["commit"]["message"])
            records.add((c["html_url"], x["at"]))
            if x.get("completion"):
                delivery.add((x["completion"]["link"], x["at"]))
        except (ValueError, KeyError, TypeError, AttributeError):
            pass
    for c in raw["comments"]:
        records.add((c["html_url"], c["updated_at"] if c["body"].startswith("OFFICE-WORK ") else c["created_at"]))
        if re.match(r"(CW-REPORT [A-Z]+|(CW-QA|GHOST) (PASS|FAIL) [0-9a-f]{10,40}|GHOST verdict: (pass|fail)\r?\ncommit: [0-9a-f]{10,40})\b", c["body"]) and c["user"]["login"] == O.FOUNDER:
            delivery.add((c["html_url"], c["created_at"]))
    for p in raw["pulls"]:
        delivery.add((p["html_url"], p["merged_at"] or p["created_at"]))
    named = {(i["html_url"], "") for i in raw["issues"]}  # a part that the task's text plans, or a block: the task itself, without a time
    for a in team:
        for x in [a, *a["also"], *([a["last"]] if a["last"] else [])]:
            if x["url"] or x["at"]:
                test.assertIn((x["url"], x["at"]), records | delivery | named, (a["call"], x))
        if a["state"] == "completed":
            test.assertIn((a["url"], a["at"]), delivery, a)


@unittest.skipUnless(shutil.which("node") or os.environ.get("GITHUB_ACTIONS"), "node is not installed")
class Dashboard(unittest.TestCase):
    """office/board/model.js with GitHub's own shapes: every state comes from a record, and nothing is shown as active without a recent one."""
    ROOT = Path(O.__file__).parent / "board"

    def js(self, code, **data):
        r = subprocess.run(["node", "-e", "const B=require(process.argv[1]),d=JSON.parse(require('fs').readFileSync(0));console.log(JSON.stringify((()=>{%s})()))" % code, str(self.ROOT / "model.js")],
                           input=json.dumps({"now": NOW.timestamp() * 1000, "cfg": O.C, **data}), text=True, capture_output=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def show(self, states, issues=(), pulls=(), comments=(), runs=(), read=0, sure=False, older=(), given=None, now=None):
        z = lambda t: t.replace("+00:00", "Z")
        raw = {"lock": [{"sha": str(k), "html_url": "https://github.com/lock/%d" % k, "commit": {"message": s if isinstance(s, str) else json.dumps(s)}} for k, s in enumerate(states)],
               "issues": [{"state": "open", "html_url": "https://github.com/i/%d" % i["number"], "closed_at": None, **i} for i in issues],
               "pulls": [{"number": n, "title": "p", "html_url": "https://github.com/p/%d" % n, "head": {"ref": ref}, "state": "open", "draft": False, "created_at": z(ago(50)), "merged_at": None, "user": {"login": O.FOUNDER}, **k} for n, ref, k in pulls],
               "comments": [{"created_at": z(ago(m)), "updated_at": z(ago(m)), "html_url": "https://github.com/c/%d" % n, "issue_url": "https://api.github.com/x/issues/%d" % n, "user": {"login": who}, "body": body, **dict(*more)} for n, m, who, body, *more in comments],
               "runs": [{"event": e, "conclusion": c, "updated_at": z(ago(5))} for e, c in runs]}
        m, self.timeline = self.js("const s=B.slim(d.raw,d.cfg);return [B.model(s,d.cfg,d.now,d.now-d.read*60000,d.sure,'',d.older,d.given),B.timeline(s)]", raw=raw, read=read, sure=sure, older=older, given=given, **({"now": dt.datetime.fromisoformat(now).timestamp() * 1000} if now else {}))
        traced(self, m["team"], raw)
        # in every reading that any test here makes: room, panel and briefing say the same of each person, and only who has nothing rests
        b, rows = m["brief"], {}
        for x in b["people"] + b["others"]:
            rows.setdefault(x["call"], []).append(x["state"])
            self.assertTrue(x["part"], x)  # every state comes with its reason
        for a in m["team"]:
            listed = a["state"] == "available" and not a.get("ended") and not a["also"]  # named in one line only where nothing at all is recorded
            self.assertEqual((a["call"] in b["free"], a["call"] in rows), (listed, not listed), (a["call"], a["state"], b))
            self.assertIn(a["state"], rows.get(a["call"], ["available"]))
        if m["office"]["title"] == "Not up to date":
            self.assertEqual({s for x in rows.values() for s in x}, {"unverified"})
        return m

    def states(self, m):
        return {a["call"]: a["state"] for a in m["team"]}

    def test_departments_are_the_offices_own(self):
        self.assertEqual([t[:2] for t in self.js("return B.TEAM")], [list(x) for x in O.TEAM.items()])
        charter = (Path(O.__file__).parent.parent / "docs/office/CHARTER.md").read_text()
        for key, call, role in self.js("return B.TEAM"):
            self.assertIn("| %s | %s | `%s` |" % (call, role, key), charter)

    def test_activity_needs_a_recent_record(self):
        a = issue(4, "cw:active")
        neo = lambda idle, **k: held(4, idle) | {"agent": "developer", "note": "building it", **k}
        quiet = {x: "available" for x in ("ORION", "LUNA", "NOVA", "GHOST", "PULSE")}
        for idle, stage, office, person, lead in [(5, None, "working", "working", "waiting"), (5, "building", "working", "working", "waiting"), (29, "testing", "working", "testing", "waiting"), (5, "checking", "working", "reviewing", "waiting"),
                                                  (31, "testing", "unverified", "unverified", "waiting"), (59, None, "unverified", "unverified", "waiting"), (60, "building", "stalled", "stalled", "waiting")]:
            with self.subTest(idle=idle, stage=stage):
                m = self.show([neo(idle, **({"stage": stage} if stage else {}))], [a])
                self.assertEqual((m["office"]["state"], self.states(m)), (office, {**quiet, "ACE": lead, "NEO": person, "ECHO": "available"}))
                self.assertEqual((m["attention"], m["brief"]["n"], [x["call"] for x in m["brief"]["people"]]), ([], 4, ["ACE", "NEO"]))  # the office repairs a stall itself: it stands in the briefing
        m = self.show([neo(5)], [a], read=16)  # the page itself is out of date
        self.assertEqual({*self.states(m).values(), m["office"]["state"]}, {"unverified"})
        good = neo(5)
        for name, states, todo in [("none", [], []), ("dated ahead", [neo(-3)], [a]), ("dated a year ahead", [neo(-525600)], [a]), ("free, dated ahead", [lock(at=ago(-9))], [])] + [
                ("unreadable: %s" % str(bad)[:40], [bad, good], [a]) for bad in ("not a record", "null", "7", "{}", {**good, "at": "garbage"}, {**good, "at": 5}, {**good, "note": 7}, {**good, "note": None}, {**good, "issue": "4"},
                                                                       {**good, "agent": None}, {**good, "state": "busy"}, {**good, "claims": "x"}, {**good, "claims": ["x"]}, {**good, "stage": {}})]:
            with self.subTest(name):
                m = self.show(states, todo)
                self.assertEqual((m["office"]["state"], {"working", "testing", "reviewing"} & set(self.states(m).values())), ("unverified", set()))
        # claim and label that do not fit: reported only when two readings in a row show it
        for todo in (issue(4, "cw:review"), issue(4, "cw:active", state="closed")):
            self.assertEqual([self.show([good], [todo], sure=x)["office"]["title"] for x in (False, True)], ["Working", "Contradictory record"])
        for sure, want in [(False, "Between two tasks"), (True, "Interrupted")]:
            m = self.show([lock(at=ago(5))], [a], sure=sure)
            self.assertEqual((m["office"]["title"], m["attention"]), (want, []))
        self.assertEqual(self.show([neo(-1)], [a])["office"]["state"], "working")  # two clocks may differ a little
        self.assertEqual(self.show([good, "broken", lock()], [a])["office"]["state"], "working")  # an old unreadable entry changes nothing

    def test_a_finished_record_beside_a_run_does_not_end_its_holders_work(self):
        """29 December, 18:33 UTC: NEO closed a record on #227, begun before the claim, after NEO's claim record, and was shown waiting for ACE."""
        work = lambda n, began: (n, 1, O.FOUNDER, "OFFICE-WORK " + json.dumps({"agent": "developer", "state": "done", "note": "w"}), {"created_at": ago(began).replace("+00:00", "Z")})
        named = issue(4, "cw:active") | {"body": "**Lead:** NEO"}
        for idle, n, began, want in [(2, 4, 13, "working"), (2, 196, 13, "working"), (2, 196, 3, "working"), (40, 4, 60, "unverified"), (60, 4, 90, "stalled")]:
            with self.subTest((idle, n, began)):
                claim = held(4, idle) | {"agent": "developer", "note": "planning", "assigned": {"4": {"since": ago(idle + 1), "runs": ["r"]}}}
                m = self.show([claim], [named], comments=[work(n, max(began, idle + 2) if n == 4 else began)])
                self.assertEqual(self.states(m)["NEO"], want)
        claim = held(4, 9) | {"agent": "developer", "note": "planning"}  # ACE closed a record on other work after the claim: still waiting for the holder
        for n, want in [(None, "waiting"), (199, "waiting")]:
            m = self.show([claim], [named], comments=[] if n is None else [(n, 1, O.FOUNDER, "OFFICE-WORK " + json.dumps({"agent": "project-lead", "state": "done", "note": "w"}), {"created_at": ago(2).replace("+00:00", "Z")})])
            ace = next(a for a in m["team"] if a["call"] == "ACE")
            self.assertEqual((ace["state"], ace["why"]), (want, "Waiting for NEO"), n)

    def test_a_record_that_closes_the_delivered_work_keeps_it_delivered(self):
        """29 December, 18:20 UTC, #228: the verdicts of GHOST and ECHO, then their "done" records a moment later. GHOST was shown available."""
        work = lambda n, m, who: (n, m, O.FOUNDER, "OFFICE-WORK " + json.dumps({"agent": who, "state": "done", "note": "w"}))
        said = [(228, 9, O.FOUNDER, "GHOST PASS " + SHA), (228, 8, O.FOUNDER, "CW-QA PASS " + SHA)]
        m = self.show([lock()], comments=said + [work(228, 7, "security-cost-auditor"), work(228, 6, "qa-engineer")])
        self.assertEqual([self.states(m)[x] for x in ("GHOST", "ECHO")], ["completed", "completed"])
        m = self.show([lock()], comments=said + [work(196, 7, "security-cost-auditor")])  # other work closed since: not the present state
        self.assertEqual(self.states(m)["GHOST"], "available")

    def test_what_the_office_waits_for(self):
        full = {"claims": [ago(9)] * O.LIM["runs"][0][1]}
        q, go, rev = issue(1, "cw:queued"), issue(1, "cw:go"), [issue(n, "cw:review") for n in range(5, 5 + O.LIM["open_reviews"])]
        for name, state, todo, want, ace in [
            ("empty", lock(), [], "idle", "available"), ("queued", lock(), [q], "waiting", "available"), ("starting", lock(kicks={"1": {"n": 0, "at": ago(3)}}), [go], "waiting", "available"), ("no answer", lock(kicks={"1": {"n": 2, "at": ago(3)}}), [go], "unverified", "available"),
            ("runs used", lock(**full), [q], "quota", "quota"), ("runs used, nothing to do", lock(**full), [], "idle", "available"), ("one run left", lock(claims=full["claims"][1:]), [q], "waiting", "available"),
            ("window over", lock(claims=[ago(60 * O.LIM["runs"][0][0])] * 6), [q], "waiting", "available"), ("reviews full", lock(), [q] + rev, "waiting", "available"), ("blocked", lock(), [issue(1, "cw:blocked")], "blocked", "available"),
            ("interrupted", lock(), [issue(1, "cw:active")], "unverified", "available"), ("a stranger's task", lock(), [issue(1, "cw:queued", who="stranger")], "idle", "available"), ("closed", lock(), [issue(1, "cw:queued", state="closed")], "idle", "available")]:
            with self.subTest(name):
                m = self.show([{**state, "at": ago(1)}], todo, sure=name == "interrupted")
                self.assertEqual((m["office"]["state"], self.states(m)["ACE"]), (want, ace))
        self.assertEqual(self.show([lock(at=ago(1))], [q] + rev)["office"]["title"], "Waiting for you")
        self.assertEqual(self.show([lock(at=ago(1))], [q], runs=[("issues", "success"), ("schedule", "skipped"), ("schedule", "success")])["office"]["title"], "Switched off")
        self.assertEqual(self.show([lock(at=ago(1))], [q], runs=[("schedule", "success"), ("schedule", "skipped")])["office"]["title"], "About to start")
        m = self.show([lock(at=ago(1), note="#4 blocked"), held(4, 9) | {"agent": "developer", "note": "x"}], [issue(4, "cw:blocked")])
        self.assertEqual((self.states(m)["NEO"], self.states(m)["ECHO"]), ("blocked", "available"))

    def test_work_outside_the_queue_is_seen(self):
        """The founder's finding of 27 December: everybody idle while an office change was built and checked."""
        rec = lambda who, state, note="x", **k: "OFFICE-WORK " + json.dumps({"agent": who, "state": state, "note": note, **k})
        pr, me = [(196, "office/continuous", {"head": {"ref": "office/continuous", "sha": SHA}})], O.FOUNDER
        free = lock(at=ago(600), note="#4 review")
        look = lambda comments, pulls=pr, states=(free,), todo=(): self.show(list(states), todo, pulls, comments)
        m = look([(196, 3, me, rec("qa-engineer", "reviewing", "reading the commit")), (196, 9, me, rec("project-lead", "waiting")), (196, 12, me, rec("security-cost-auditor", "testing"))])
        t = {a["call"]: a for a in m["team"]}
        self.assertEqual([(t[x]["state"], t[x]["doing"], t[x]["stage"]) for x in ("ECHO", "ACE", "GHOST")], [("reviewing", "Office work on #196", "reviewing: reading the commit"), ("waiting", "Office work on #196", "waiting: x"), ("testing", "Office work on #196", "testing: x")])
        self.assertEqual((m["office"]["state"], m["office"]["title"], m["attention"], t["NEO"]["state"]), ("working", "Office work", [], "available"))
        self.assertEqual(t["ECHO"]["last"]["at"], ago(3).replace("+00:00", "Z"))
        for name, comments, pulls, office, who, state in [
                ("nobody recorded", [], pr, "unverified", "ACE", "available"), ("written in a cloud session", [(196, 3, me, rec("qa-engineer", "testing") + "\n\n---\n_Generated by [Claude Code](https://claude.ai/code)_")], pr, "working", "ECHO", "testing"),
                ("only another works", [(196, 3, me, rec("developer", "working"))], pr, "working", "ACE", "available"), ("only another waits", [(196, 3, me, rec("security-cost-auditor", "waiting"))], pr, "waiting", "ACE", "available"), ("only another, long ago", [(196, 40, me, rec("developer", "working"))], pr, "unverified", "ACE", "available"), ("record grew old", [(196, 31, me, rec("developer", "working"))], pr, "unverified", "NEO", "unverified"), ("very old", [(196, 3000, me, rec("developer", "working"))], pr, "unverified", "NEO", "unverified"), ("abandoned", [(196, 3000, me, rec("developer", "working"))], [], "idle", "NEO", "available"),
                ("dated ahead", [(196, -9, me, rec("developer", "working"))], pr, "unverified", "NEO", "unverified"), ("finished", [(196, 5, me, rec("developer", "done"))], [], "idle", "NEO", "available"), ("finished long ago", [(196, 61, me, rec("developer", "done"))], [], "idle", "NEO", "available"),
                ("its change is merged", [(196, 5, me, rec("developer", "working"))], [(196, "office/x", {"state": "closed", "merged_at": ago(4)})], "idle", "NEO", "available"), ("newest counts", [(196, 2, me, rec("developer", "done")), (196, 9, me, rec("developer", "working"))], [], "idle", "NEO", "available"),
                ("a stranger", [(196, 3, "stranger", rec("developer", "working"))], [], "idle", "NEO", "available"), ("waits only", [(196, 3, me, rec("developer", "waiting"))], [], "waiting", "NEO", "waiting"),
                *[("not a record: " + bad, [(196, 3, me, bad)], [], "idle", "NEO", "available") for bad in ("OFFICE-WORK", "OFFICE-WORK {", "OFFICE-WORK null", rec("nobody", "working"), rec("developer", "asleep"), rec("developer", "working", 7))]]:
            with self.subTest(name):
                m = look(comments, pulls)
                self.assertEqual((m["office"]["state"], self.states(m)[who]), (office, state))
        c = (196, 40, me, rec("developer", "working", at=ago(1)))  # the writer's own time counts for nothing, GitHub's does
        self.assertEqual([self.states(look([(*c, more)]))["NEO"] for more in ({}, {"updated_at": ago(2)})], ["unverified", "working"])
        # beside a running task: a person's newest record counts, wherever it stands (#221 point 2)
        m = look([(196, 3, me, rec("security-cost-auditor", "reviewing")), (196, 3, me, rec("developer", "waiting"))], states=[held(4, 5) | {"agent": "developer", "note": "b", "stage": "building"}], todo=[issue(4, "cw:active")])
        self.assertEqual((m["office"]["title"], self.states(m)["NEO"], self.states(m)["GHOST"], self.states(m)["ACE"]), ("Working", "waiting", "reviewing", "waiting"))

    def test_the_founder_is_asked_only_when_it_is_the_founders_turn(self):
        me, bot, old = O.FOUNDER, "github-actions[bot]", "b" * 40
        rec = lambda state: "OFFICE-WORK " + json.dumps({"agent": "qa-engineer", "state": state, "note": "x"})
        pr = [(196, "office/x", {"head": {"ref": "office/x", "sha": SHA}})]
        for name, comments, asks in [("not checked", [], 0), ("being checked", [(196, 5, me, rec("reviewing"))], 0), ("passed, still at work", [(196, 5, me, "CW-QA PASS " + SHA), (196, 4, me, rec("reviewing"))], 0), ("passed", [(196, 5, me, "CW-QA PASS " + SHA), (196, 4, me, rec("done"))], 1),
                                     ("an earlier commit passed", [(196, 5, me, "CW-QA PASS " + old)], 0), ("failed after a pass", [(196, 5, me, "CW-QA FAIL " + SHA), (196, 9, me, "CW-QA PASS " + SHA)], 0), ("failed, then passed, one commit", [(196, 5, me, "CW-QA PASS " + SHA), (196, 9, me, "CW-QA FAIL " + SHA)], 0), ("an earlier commit failed", [(196, 5, me, "CW-QA PASS " + SHA), (196, 9, me, "CW-QA FAIL " + old)], 1), ("an edited pass", [(196, 5, me, "CW-QA PASS " + SHA, {"updated_at": ago(4)})], 0), ("a stranger's pass", [(196, 5, "stranger", "CW-QA PASS " + SHA)], 0),
                                     ("passed, a record was forgotten", [(196, 5, me, "CW-QA PASS " + SHA), (196, 40, me, rec("reviewing"))], 1)]:
            with self.subTest(name):
                self.assertEqual(len(self.show([lock(at=ago(600))], [], pr, comments)["attention"]), asks)
        for name, comments, asks in [("just handed over", [(4, 5, me, "CW-RESULT review")], 0), ("GitHub asked", [(4, 5, me, "CW-RESULT review"), (4, 4, bot, "CW-NOTICE @x")], 1), ("asked about an earlier result", [(4, 5, me, "CW-RESULT review"), (4, 9, bot, "CW-NOTICE @x")], 0),
                                             ("an hour without a word", [(4, 60, me, "CW-RESULT review")], 1), ("too old to be read", [], 1), ("a stranger asks", [(4, 5, me, "CW-RESULT review"), (4, 4, "stranger", "CW-NOTICE @x")], 0)]:
            with self.subTest(name):
                m = self.show([lock(at=ago(5))], [issue(4, "cw:review")], [], comments)
                self.assertEqual((len(m["attention"]), m["history"]), (asks, []))
        full = [issue(n, "cw:review") for n in range(5, 5 + O.LIM["open_reviews"])]
        self.assertEqual(self.show([lock(at=ago(1))], full, [], [(i["number"], 5, me, "CW-RESULT review") for i in full])["office"]["title"], "Finished work is being merged")

    def test_evidence_and_results(self):
        states = [lock(note="#4 review"), held(4, 20) | {"agent": "qa-engineer", "note": "checking"}, held(4, 40) | {"agent": "developer", "note": "building"}, held(4, 60) | {"agent": "project-lead", "note": "claimed"}]
        comments = [(4, 5, O.FOUNDER, "CW-RESULT review\n\nfine"), (9, 15, O.FOUNDER, "CW-QA PASS " + SHA), (9, 14, "stranger", "CW-QA FAIL " + SHA), (4, 4, "github-actions[bot]", "CW-NOTICE @x"), (4, 3, O.FOUNDER, "just talk")]
        pulls = [(9, "claude/cw-task-4", {}), (8, "claude/cw-task-3", {"state": "closed", "merged_at": ago(90)}), (7, "claude/cw-task-2", {"user": {"login": "stranger"}, "merged_at": ago(9)}), (6, "other", {})]
        m = self.show(states, [issue(4, "cw:review"), issue(3, "cw:review", state="closed"), issue(2, "cw:done", state="closed", closed_at=ago(80)), issue(1, "cw:review", state="closed", closed_at=ago(70))], pulls, comments)
        t = {a["call"]: a for a in m["team"]}
        self.assertEqual((t["LUNA"]["last"], t["NEO"]["last"]["text"]), (None, "building"))
        self.assertEqual([e["n"] for e in m["history"]], [2, 3])  # merged, or closed as done; a task that was given up is no accomplishment
        self.assertEqual([(a["url"]) for a in m["attention"]], ["https://github.com/p/9"])
        m["timeline"] = self.timeline
        text = " | ".join(x["text"] for x in m["timeline"])
        for x in ("ACE took up task #4", "NEO on #4: building", "ACE handed over #4 review", "#9: CW-QA PASS", "Pull request #8 merged"):
            self.assertIn(x, text)
        for x in ("CW-QA FAIL", "just talk", "#7", "#6"):
            self.assertNotIn(x, text)
        at = [dt.datetime.fromisoformat(x["at"].replace("Z", "+00:00")) for x in m["timeline"]]
        self.assertEqual(at, sorted(at, reverse=True))

    def test_chats(self):
        url = self.js("return B.chat('operations',' Is it & <b> done?\\n\\n- Really?  é😀 ',d.cfg.repo)")
        parts = urllib.parse.urlsplit(url)
        q = urllib.parse.parse_qs(parts.query)
        self.assertEqual((parts.netloc, parts.path, q["repositories"]), ("claude.ai", "/code", [O.REPO]))
        self.assertTrue(q["prompt"][0].startswith("PULSE, Is it & <b> done?\n\n- Really?  é😀\n\n(The founder is speaking to PULSE"))
        self.assertIn("do not claim", q["prompt"][0])
        self.assertEqual(self.js("return [B.chat('developer','x'.repeat(B.LONGEST),'r').includes('x'.repeat(B.LONGEST)),B.chat('developer','x'.repeat(B.LONGEST+1),'r')]"), [True, None])

    def test_the_page_can_only_read(self):
        page, html, model, scene, css = ((self.ROOT / f).read_text() for f in ("page.js", "index.html", "model.js", "scene.js", "board.css"))
        self.assertLess(sum(len(x.encode()) for x in (page, html, model, scene, css)), 150_000)
        for f, text in (("page.js", page), ("scene.js", scene), ("board.css", css)):
            self.assertNotRegex(text.replace("http://www.w3.org/2000/svg", ""), r"http://|@import|url\(", f)
        self.assertNotIn("setInterval", scene)
        self.assertNotIn("fetch", scene + model)
        self.assertEqual({p.name for p in self.ROOT.iterdir()}, {"index.html", "board.css", "model.js", "scene.js", "page.js"} | {f for f in ("ledger.json", "ledger-older.json") if (self.ROOT / f).exists()})
        self.assertIn("""<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'self'; style-src 'self'; img-src data:; connect-src 'self' https://api.github.com https://raw.githubusercontent.com; base-uri 'none'; form-action 'none'">\n""", html)
        self.assertLess(html.index("Content-Security-Policy"), html.index("<link"))
        for bad in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "Authorization", "method:"):
            self.assertNotIn(bad, page + model + scene)
        self.assertEqual(page.count("fetch("), 1)
        ids = set(re.findall(r'\$\("([\w-]+)"\)', page))
        self.assertEqual({x for x in ids if 'id="%s"' % x not in html}, set())
        self.assertIn('const REPO = "%s"' % O.REPO, page)

    def page(self, code):
        """The real page.js against a made-up GitHub. `hub` holds its answers; z(m) is the time m minutes before the start."""
        setup = """
const open=require(process.argv[1]),d=JSON.parse(require('fs').readFileSync(0)),z=m=>new Date(d.now-m*60000).toISOString();
const by={login:d.cfg.founder};
const claim=(at,more)=>({sha:String(at),html_url:'https://github.com/lock/'+at,commit:{message:JSON.stringify({state:'held',issue:4,run:'r',agent:'developer',note:'building',claims:[],attempts:{},kicks:{},at,...more})}});
const task={number:4,title:'t',user:by,state:'open',html_url:'https://github.com/i/4',closed_at:null,body:'Depends on: none',labels:[{name:'cw:task'},{name:'cw:active'}]};
const together=open.together;const hub={lock:()=>[claim(z(5))],issues:[task],pulls:[],comments:[],fail:null};
const github=(url,now)=>{ if(hub.fail){const f=hub.fail(url,now);if(f)return f;}
  if(url.startsWith('https://raw.'))return{body:d.cfg}; if(url.includes('/commits?'))return{body:hub.lock(now)}; if(url.includes('/issues/comments?'))return{body:hub.comments};
  if(url.includes('/issues?'))return{body:hub.issues}; if(url.includes('/pulls?'))return{body:hub.pulls}; if(url.includes('/runs?'))return{body:{workflow_runs:[]}}; throw new Error(url); };
const api=p=>p.calls.filter(c=>c.url.startsWith('https://api.github.com/')), busiest=p=>Math.max(...api(p).map(c=>api(p).filter(x=>x.at>c.at-3600000&&x.at<=c.at).length));
(async()=>{%s})().then(r=>console.log(JSON.stringify(r)),e=>{console.error(e);process.exit(1)});"""
        r = subprocess.run(["node", "-e", setup % code, str(self.ROOT.parent / "page_stub.js")], input=json.dumps({"now": NOW.timestamp() * 1000, "cfg": O.C}), text=True, capture_output=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_the_page_refreshes_by_itself_and_only_reads(self):
        r = self.page("""const p=open(d.now,github);await p.settle();const out=[p.state()];await p.pass(27);out.push(p.state());
          hub.lock=now=>[claim(new Date(now).toISOString(),{agent:'qa-engineer',stage:'testing'})];await p.pass(7);out.push(p.state(),p.text('parts').includes('ECHOtesting: building'));
          return [out,[...new Set(p.calls.map(c=>c.method+c.credentials+c.headers.length))],p.calls.map(c=>new URL(c.url).host).filter((x,i,a)=>a.indexOf(x)===i).sort(),p.text('source')]""")
        self.assertEqual(r[0], ["working", "unverified", "working", True])  # the old sign of life ages on screen without a new one
        self.assertEqual(r[1:3], [["GETomit0"], ["api.github.com", "raw.githubusercontent.com"]])
        self.assertRegex(r[3], r"^GitHub read at .*\. Office switch read .*\. Singapore time\. Next reading by itself at .*, then every 3 minutes for the claim and 6 for the rest\.$")
        r = self.page("""const p=open(d.now,github);await p.settle();p.ids.tags.kids.find(x=>x.value==='see-developer').onclick();const b=()=>p.ids.person.all('button')[0];b().focus();const old=b();await p.pass(3);
          return [p.calls.every(c=>c.ends),b()!==old&&p.focus()===b()]""")
        self.assertEqual(r, [True, True])  # no request can hang for ever, and the keyboard keeps its place

    def test_a_normal_day_raises_no_false_alarm(self):
        """Three hours of tasks, 20 s apart. The label follows the claim by 4 s and leaves 4 s before it. Tasks are read some seconds before or after the claim. Signs of life at any pace; one page, three pages, or a reload every minute."""
        day = """const T=43*60000,GAP=20000,iso=t=>new Date(t).toISOString(),bad=[];let n=0,most=0,ends=0;
          for(const beat of [5,20])for(const how of [HOW])for(const late of LATE)for(let shift=0;shift<360;shift+=how==='one'?15:60){
            const t0=d.now-shift*1000-20*60000,at=now=>{const k=Math.floor((now-t0)/T);return[k,now-t0-k*T,t0+k*T]};
            hub.lock=now=>{const[k,x,b]=at(now);return x>T-GAP?[claim(iso(b+T-GAP),{state:'free',issue:undefined,run:undefined,note:'#'+(100+k)+' done'})]:[claim(iso(b+Math.floor(x/(beat*60000))*beat*60000),{issue:100+k,run:'r'+k})]};
            const g=(u,now)=>{const[k,x]=at(now+late),over=x>T-GAP-4000;hub.issues=[0,1,2,3,4,5,6].map(j=>({...task,number:100+j,state:j<k||(j===k&&over)?'closed':'open',labels:[{name:'cw:task'},{name:j<k||(j===k&&over)?'cw:done':j===k&&x>4000?'cw:active':'cw:queued'}]}));return github(u,now)};
            const box=how==='blocked'?{blocked:1}:{};let pages=[open(d.now,g,box)],gone=[];await pages[0].settle();if(how==='three')for(let i=0;i<2;i++){pages.push(open(d.now,g,box));await pages[i+1].settle();}
            const look=()=>pages.forEach(p=>{const t=p.ids.banner.kids[0].textContent,asks=p.text('attention');if(t==='Between two tasks')ends++;if(!['Working','Between two tasks','About to start'].includes(t)||asks!=='Nothing needs you.')bad.push([beat,how,late,shift,t,asks])});
            for(let m=0;m<180;m++){await together(pages,1);look();if(how==='reload'){gone.push(...api(pages[0]));pages[0].close();pages=[open(pages[0].now(),g,box)];await pages[0].settle();look();}}
            const calls=[...gone,...pages.flatMap(api)];most=Math.max(most,...calls.map(c=>calls.filter(x=>x.at>c.at-3600000&&x.at<=c.at).length));n++}
          return [bad.slice(0,5),n,most,ends>0]"""
        parts = [(how, late) for how in ("'one'", "'three'", "'reload'", "'blocked'") for late in ("[-10000,0]", "[2000,10000]")]
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            r = list(pool.map(lambda x: self.page(day.replace("HOW", x[0]).replace("LATE", x[1])), parts))
        self.assertEqual(([x[0] for x in r], sum(x[1] for x in r), {x[2] for x in r}, any(x[3] for x in r)), ([[]] * 8, 336, {55}, True))  # claim every 3 minutes, the rest every 6; the worst hour stays under 58

    def test_real_trouble_is_shown_soon(self):
        """The label is gone although the run goes on, or a run is gone although the label stays: shown after two readings, and for as long as it lasts."""
        for beat in (5, 10, 15, 25):
            for pages in (1, 2):
                r = self.page("""hub.lock=now=>[claim(new Date(now-(now-d.now)%%(%d*60000)).toISOString())];const s={},ps=[];for(let i=0;i<%d;i++){ps.push(open(d.now,github,s));await ps[i].settle();}
                  hub.issues=[{...task,labels:[{name:'cw:task'},{name:'cw:review'}]}];const seen=[];await together(ps,60,async()=>{seen.push(ps.map(p=>p.ids.banner.kids[0].textContent))});return seen""" % (beat, pages))
                with self.subTest(beat=beat, pages=pages):
                    self.assertEqual({t for minute in r[13:] for t in minute}, {"Contradictory record"})
        r = self.page("""const p=open(d.now,github);await p.settle();hub.lock=()=>[claim(z(0),{state:'free',issue:undefined,run:undefined})];const seen=[];await p.pass(30,async()=>{seen.push([p.ids.banner.kids[0].textContent,p.text('objective').length>0])});return seen""")
        self.assertEqual({tuple(x) for x in r[13:]}, {("Interrupted", True)})
        # two readings in a row that do not fit, but each in its own way (another run, another task): nothing is reported
        for other in ("run:'r'+k", "issue:4+k%2"):
            r = self.page("""const p=open(d.now,github),seen={};await p.settle();const L=[{name:'cw:task'},{name:'cw:review'}];hub.issues=[{...task,labels:L},{...task,number:5,labels:L}];let k=0;hub.lock=now=>{k++;return[claim(new Date(now).toISOString(),{%s})]};
              await p.pass(60,async()=>{seen[p.ids.banner.kids[0].textContent]=1});return [Object.keys(seen),k>8]""" % other)
            self.assertEqual(r, [["Working"], True])
        # one odd reading alone, then a fitting one, then another odd one: nothing is reported
        r = self.page("""const p=open(d.now,github),seen={};await p.settle();const odd=[{...task,labels:[{name:'cw:task'},{name:'cw:review'}]}],good=hub.issues;hub.lock=now=>[claim(new Date(now).toISOString())];
          let k=0;const g=hub.fail=u=>{if(u.includes('/issues?'))hub.issues=k++%2?good:odd;return null};await p.pass(60,async()=>{seen[p.ids.banner.kids[0].textContent]=1});return Object.keys(seen)""")
        self.assertEqual(r, ["Working"])

    def test_a_failed_reading_is_on_the_banner_and_unread_lists_say_unknown(self):
        r = self.page("""const lists=p=>['attention','parts','objective','history','plan'].map(i=>p.text(i));
          hub.fail=()=>'down';const q=open(d.now,github);await q.settle();const never=lists(q);
          hub.fail=null;hub.lock=now=>[claim(new Date(now).toISOString())];const p=open(d.now,github);await p.settle();const see=()=>[p.state(),p.text('banner'),p.text('parts').includes('working'),p.text('attention'),p.text('history')];
          const good=see();hub.fail=()=>'down';await p.pass(6);const bad=see();let green=0;hub.fail=()=>{if(p.state()!=='unverified')green++;return 'down'};await p.pass(6);
          hub.fail=null;await p.pass(6);return [never,good,bad,green,see()]""")
        never, good, bad, green, after = r
        self.assertEqual(never, ["Unknown"] * 5)
        self.assertEqual((good[0], good[2:]), ("working", [True, "Nothing needs you.", "Nothing is recorded yet."]))
        self.assertEqual((bad[0], bad[2:]), ("unverified", [False, "Unknown", "Unknown"]))
        self.assertIn("The last reading failed: GitHub could not be reached.", bad[1])
        self.assertEqual(green, 0)  # also while the next reading is under way
        self.assertEqual((after[0], after[2:]), ("working", good[2:]))

    def test_the_page_stays_within_githubs_hour(self):
        r = self.page("""const s={},ps=[];for(let i=0;i<3;i++){ps.push(open(d.now,github,s));await ps[i].settle();}await together(ps,130,async()=>{ps.forEach(p=>p.listeners.visibilitychange())});
          const all=ps.flatMap(api),worst=Math.max(...all.map(c=>all.filter(x=>x.at>c.at-3600000&&x.at<=c.at).length));return [worst,new Set(ps.map(p=>p.text('source'))).size]""")
        self.assertEqual(r, [52, 1])  # three pages, also when they are looked at every minute, read once for all and show the same reading
        # storage refused, full, or without any way for tabs to speak: one, two or three tabs, and a reload every minute
        for box, tabs, reload, want in [("{blocked:1}", 1, 0, 52), ("{blocked:1}", 2, 0, 52), ("{blocked:1}", 3, 0, 52), ("{blocked:1,tab:{}}", 1, 1, 52), ("{full:1}", 3, 0, 52), ("{blocked:1,mute:1}", 3, 0, 30), ("{blocked:1,mute:1,tab:{}}", 1, 1, 52), *[("{room:%d,tab:{}}" % n, 1, 1, 52) for n in (0, 30, 60, 130, 300, 500, 3000)], ("{room:60}", 3, 0, 52), ("{'office.try':'1',room:11,tab:{}}", 1, 1, 52)]:
            with self.subTest(box, tabs=tabs):
                r = self.page("""const box=%s,gone=[];let ps=[];for(let i=0;i<%d;i++){ps.push(open(d.now,github,box));await ps[i].settle();}
                  for(let m=0;m<130;m++){await together(ps,1);if(%d){gone.push(...api(ps[0]));ps[0].close();ps=[open(ps[0].now(),github,box)];await ps[0].settle();}}
                  const all=[...gone,...ps.flatMap(api)];return [Math.max(...all.map(c=>all.filter(x=>x.at>c.at-3600000&&x.at<=c.at).length)),ps.map(p=>p.text('banner')!=='Reading GitHub…'),/claude\\.ai/.test(ps[0].kept())]""" % (box, tabs, reload))
                self.assertLessEqual(r[0], want)
                self.assertEqual((all(r[1]), r[2]), (True, False))
        # three tabs reloaded every minute, with room for a letter but not for a record, and with room for everything
        for box in ("{room:30}", "{}"):
            r = self.page("""const box=%s,tabs=[{},{},{}],gone=[];let t=d.now;const start=async i=>{box.tab=tabs[i];const p=open(t,github,box);await p.settle();return p};let ps=[];for(let i=0;i<3;i++)ps.push(await start(i));
              for(let m=0;m<70;m++){await together(ps,1);t=ps[0].now();for(let i=0;i<3;i++){box.tab=tabs[i];gone.push(...api(ps[i]));ps[i].close();}ps=[];for(let i=0;i<3;i++)ps.push(await start(i));for(const p of ps)await p.seconds(2);for(const p of ps)p.set(t+2000);}
              const all=[...gone,...ps.flatMap(api)];return Math.max(...all.map(c=>all.filter(x=>x.at>c.at-3600000&&x.at<=c.at).length))""" % box)
            self.assertEqual(r, 52, box)
        # without storage and channel a tab reads again after half an hour, by itself or when it is reloaded
        r = self.page("""const box={blocked:1,mute:1,tab:{}};let p=open(d.now,github,box);await p.settle();const n=[api(p).length];for(const m of [29,31]){p.close();const q=open(d.now+m*60000,github,box);await q.settle();n.push(api(q).length);}await p.pass(31);return [...n,api(p).length,p.text('source').includes('every 30 minutes')]""")
        self.assertEqual(r, [5, 0, 5, 10, True])
        # while another tab reads, a tab that is opened in the same instant does not
        r = self.page("""const s={locks:{held:true}},p=open(d.now,github,s);await p.settle();const n=[api(p).length];s.locks.held=false;await p.pass(1);n.push(api(p).length,s.locks.held);return n""")
        self.assertEqual(r, [0, 5, False])
        # a page that is closed while it reads: the next one says so and reads again after 40 seconds, not at once
        r = self.page("""const s={'office.attempt':JSON.stringify({at:d.now-20000})},p=open(d.now,github,s);await p.settle();const n=p.calls.length,t=p.text('banner');await p.pass(1);return [n,t,p.state()]""")
        self.assertEqual(r, [0, "Reading GitHub…", "working"])

    def test_what_the_browser_keeps_is_not_trusted(self):
        j = json.dumps
        now = NOW.timestamp() * 1000
        # a record of attempts that is none: its noted calls cannot be read and count as used up (#227 point 4): no call for an hour
        for name, kept in [("junk", {"snap": "7", "attempt": "\"x\""}), ("not JSON", {"snap": "{", "attempt": "{"})]:
            with self.subTest(name):
                r = self.page("const s=%s,p=open(d.now,github,s);await p.settle();await p.pass(58);const a=api(p).length;await p.pass(5);return [a,p.text('fresh')]" % j({"office." + k: v for k, v in kept.items()}))
                self.assertEqual(r, [0, "Live"])
        for name, kept in [("ahead of the clock", {"snap": j({"at": now + 9e5}), "attempt": j({"at": now + 9e5, "done": True, "until": now + 9e9})}),
                           ("a wait that is no time", {"attempt": j({"at": now - 4e5, "done": True, "until": "x"})}), ("no time", {"snap": j({"data": {}}), "attempt": j({"done": True})}), ("broken reading", {"snap": j({"at": now - 1000, "data": {"lock": 5}, "cfg": {}}), "attempt": j({"at": now - 4e5, "done": True})})]:
            with self.subTest(name):
                r = self.page("const s=%s,p=open(d.now,github,s);await p.settle();return [p.state(),api(p).length]" % j({"office." + k: v for k, v in kept.items()}))
                self.assertEqual(r, ["working", 5])
        # a stop of any length ends within GitHub's hour
        r = self.page("const s={'office.attempt':JSON.stringify({at:d.now,done:true,until:d.now+9e9})},p=open(d.now,github,s);await p.settle();const a=p.calls.length;await p.pass(61);return [a,p.state()]")
        self.assertEqual(r, [0, "stalled"])  # read again: the claim of 5 minutes ago is 66 minutes old by now
        # a complete reading dated ahead (the clock was put right since) says nothing about now, for a free and a held claim
        for free in ("{}", "{state:'free',issue:undefined,run:undefined}"):
            r = self.page("""hub.issues=%s;hub.lock=now=>[claim(new Date(now-60000).toISOString(),%s)];const p=open(d.now+2*3600000,github,{});await p.settle();const was=p.state(),q=open(d.now,()=>'down',p.store),seen={};await q.settle();
              await q.pass(60,async()=>{seen[q.state()+q.text('banner')]=1});return [was,Object.keys(seen)]""" % ("[]" if "free" in free else "[task]", free))
            self.assertEqual(r, ["idle" if "free" in free else "working", ["unverifiedNothing can be shown: GitHub could not be reached."]])
        # an old reading keeps its age: never healthy, whatever the page does
        r = self.page("""const p=open(d.now,github);await p.settle();const q=open(d.now+20*60000,()=>'down',p.store);const first=[q.state(),q.ids.banner.kids[0].textContent,q.text('fresh')];await q.settle();return [p.text('fresh'),...first,q.state(),q.ids.banner.kids[0].textContent,q.text('fresh')]""")
        self.assertEqual(r, ["Live", "unverified", "Not up to date", "Delayed", "unverified", "Not up to date", "Disconnected"])
        # a stored reading with a part of another shape is read anew; it never stops the page
        for bad in ("short=[null]", "short=[{}]", "short=[{call:'NEO',n:4,from:'x',to:'y'}]", "short=7", "times.sw=null", "times.sw=d.now+9e6", "data.lock=[{}]", "data.lock=[7]",
                    "short=[{call:'NEO',n:4,from:'x',to:'2026-01-01T00:00:00Z'}]", "short=[{call:'NEO',n:4,from:'2026-01-01T00:00:00Z',to:'y'}]", "data.lock=[null]", "data.lock=[{at:'y'}]",
                    "data.lock=[{at:{toString:1,valueOf:1}}]", "short=[{call:'NEO',n:4,from:{toString:1,valueOf:1},to:'2026-01-01T00:00:00Z'}]", "short=[{call:'NEO',n:4,from:'2026-01-01T00:00:00Z',to:{toString:1,valueOf:1}}]"):
            with self.subTest(bad):
                r = self.page("""const a=open(d.now,github);await a.settle();const x=JSON.parse(a.store['office.snap']);x.%s;const p=open(d.now+4*60000,github,{'office.snap':JSON.stringify(x),'office.told':'7'});await p.settle();await p.pass(1);return [p.state(),p.text('fresh'),api(p).length>0]""" % bad)
                self.assertEqual(r, ["working", "Live", True])
        # with GitHub away only the stored reading could be shown: one whose switch has no read time is not
        r = self.page("""const a=open(d.now,github);await a.settle();const x=JSON.parse(a.store['office.snap']);x.times.sw=null;const p=open(d.now+60000,()=>'down',{'office.snap':JSON.stringify(x)});await p.settle();return [p.state(),p.text('banner')]""")
        self.assertEqual(r, ["unverified", "Nothing can be shown: GitHub could not be reached."])
        # alerts allowed and something to report: a stored list of what was told that is no list is replaced, without an alert
        r = self.page("""const said=[];Object.prototype.Notification=class{static permission='granted';constructor(){said.push(1)}};hub.issues=[{...task,labels:[{name:'cw:task'},{name:'cw:blocked'}]}];
          const p=open(d.now,github,{'office.told':'7'});await p.settle();return [p.text('count'),said.length,Array.isArray(JSON.parse(p.store['office.told']))]""")
        self.assertEqual(r[1:], [0, True])
        self.assertRegex(r[0], "^[1-9]")
        # a store that is full keeps its old content; the page must not read again and again because of that
        r = self.page("""const p=open(d.now,github);await p.settle();p.store.full=1;await p.pass(130);return [busiest(p),p.text('source')]""")
        self.assertEqual(r[0], 52)

    # ---------- #227: an empty hand, silence, and what the browser kept ----------
    def queue(self, todo, pulls=(), comments=(), lock_=None, **k):
        m = self.show([lock(at=ago(1))] if lock_ is None else lock_, todo, pulls, comments, **k)
        return m, (m["office"]["title"], m["office"]["text"], m["brief"]["title"], m["brief"]["why"])

    def queued(self, n, deps="none", **k):
        return issue(n, "cw:queued", body=body(deps=deps), updated_at=k.pop("updated_at", ago(60)), **k)

    def refused(self, n, codes, m=60):
        return (n, m, "github-actions[bot]", "CW-REFUSED %s\n\n@x this task is not started: words." % codes)

    def test_about_to_start_is_said_only_of_a_task_that_can_start(self):
        done = lambda n, *labels, **k: issue(n, *(labels or ["cw:done"]), state="closed", closed_at=ago(90), body=body(files=k.pop("files", "a.py")), **k)
        merged = lambda n, num=50, **k: (num, "claude/cw-task-%d" % n, {"state": "closed", "merged_at": ago(95), **k})
        can = [("none", "none", [], []), ("done and merged", "#3", [done(3)], [merged(3)]), ("done, needs no file", "#3", [done(3, files="none")], []), ("merged in review", "#3", [done(3, "cw:review")], [merged(3)])]
        for name, deps, others, pulls in can:
            with self.subTest(name):
                m, said = self.queue([self.queued(1, deps), *others], pulls)
                self.assertEqual(said[0:3], ("About to start", "Task #1 is next. Recovery starts it at its next check.", "The next assignment is starting"))
                self.assertEqual(said[3], said[1])  # the objective says it too
        cannot = [("open", "#3", [issue(3)], [], "waits for #3, which is not finished."), ("in review", "#3", [issue(3, "cw:review")], [], "waits for #3, which waits for you (the founder)."),
                  ("blocked", "#3", [issue(3, "cw:blocked")], [], "waits for #3, which is blocked."), ("done, not merged", "#3", [done(3)], [(50, "claude/cw-task-3", {"state": "closed"})], "waits for #3, which is not finished."),
                  ("done, a later pull request unmerged", "#3", [done(3)], [merged(3), (51, "claude/cw-task-3", {"state": "closed"})], "waits for #3, which is not finished."),
                  ("done, a pull request open", "#3", [done(3)], [merged(3), (49, "claude/cw-task-3", {})], "waits for #3, which is not finished."),
                  ("merged in review and active", "#3", [done(3, "cw:review", "cw:active")], [merged(3)], "waits for #3, which is not finished."),
                  ("no such task", "#3", [], [], "waits for #3, which is not finished: it is not a task of the office."), ("no line", None, [], [], "has no single readable `Depends on:` line."),
                  ("unreadable line", "soon", [], [], "has no single readable `Depends on:` line."), ("two lines", "none\nDepends on: none", [], [], "has no single readable `Depends on:` line.")]
        for name, deps, others, pulls, why in cannot:
            with self.subTest(name):
                task = self.queued(1, deps) if deps else issue(1, "cw:queued", body="**Goal.** No line.", updated_at=ago(60))
                m, said = self.queue([task, *others], pulls)
                want = "No queued task can start. Task #1, the first, " + why
                self.assertEqual(said, ("Queued task waits", want, "The next task waits", want))
                self.assertNotIn("about to start", json.dumps([m["office"], m["brief"]]).lower())
        # the order is the dispatcher's: cw:first, then number; the first that can start is named
        three = [self.queued(1, "#3"), self.queued(5), self.queued(9), issue(3, "cw:blocked")]
        self.assertIn("Task #5 is next", self.queue(three)[1][1])
        three[2] = issue(9, "cw:queued", "cw:first", body=body(), updated_at=ago(60))
        self.assertIn("Task #9 is next", self.queue(three)[1][1])
        self.assertIn("Task #9, the first, waits for #3", self.queue([self.queued(1, "#3"), issue(9, "cw:queued", "cw:first", body=body(deps="#3")), issue(3, "cw:blocked")])[1][1])

    def test_a_refusal_newer_than_the_task_keeps_it_from_being_about_to_start(self):
        task = self.queued(1)
        m, said = self.queue([task], comments=[self.refused(1, "goal")])
        self.assertEqual(said[1], "No queued task can start. Task #1, the first, was refused at the last check.")
        self.assertEqual(self.queue([task], comments=[self.refused(1, "goal", 61)])[1][0], "Queued task waits")  # #230, point 5: a later change does not end it
        self.assertEqual(self.queue([task], comments=[(1, 60, O.FOUNDER, "CW-REFUSED goal")])[1][0], "About to start")  # only GitHub's account refuses

    def test_a_refusal_for_dependencies_alone_is_judged_as_they_stand_now(self):
        """#257: #252 read "was refused" although its only refusal, a dependency, had been met."""
        done = lambda n: issue(n, "cw:done", state="closed", closed_at=ago(30), body=body(files="a.py"))
        merged = lambda n: (50 + n, "claude/cw-task-%d" % n, {"state": "closed", "merged_at": ago(31)})
        nxt = ("About to start", "Task #1 is next. Recovery starts it at its next check.")
        waits = lambda why: ("Queued task waits", "No queued task can start. Task #1, the first, " + why)
        unknown = "waits for #3, and whether that one is finished is not known: not all of its records were read."
        cases = [("met", "#3", "dep:3", [done(3)], [merged(3)], nxt),
                 ("unmet", "#3", "dep:3", [issue(3)], [], waits("waits for #3, which is not finished.")),
                 ("partly met", "#3, #4", "dep:3 dep:4", [done(3), issue(4, "cw:blocked")], [merged(3)], waits("waits for #4, which is blocked.")),
                 ("all met", "#3, #4", "dep:3 dep:4", [done(3), done(4)], [merged(3), merged(4)], nxt),
                 ("gone, then taken off the line", "none", "gone:3", [], [], nxt),
                 ("gone", "#3", "gone:3", [], [], waits("waits for #3, which is not finished: it is not a task of the office.")),
                 ("a circle or a chain behind it", "#3", "circle:1 chain unready:3 dep:3", [done(3)], [merged(3)], nxt),
                 ("unreadable line", "soon", "dep:3", [done(3)], [merged(3)], waits("has no single readable `Depends on:` line."))]
        cases += [("beside " + c, "#3", "dep:3 " + c, [done(3)], [merged(3)], waits("was refused at the last check."))
                  for c in ("goal", "files", "never:x/y", "depends:form", "grants")]
        cases += [("beside grant", "#3", "grant dep:3", [done(3)], [merged(3)], waits("was refused at the last check: it needs your permission for files."))]
        for name, deps, codes, others, pulls, (title, text) in cases:
            with self.subTest(name):
                m, said = self.queue([self.queued(1, deps), *others], pulls, [self.refused(1, codes)])
                self.assertEqual(said[:2], (title, text))
                if title == "Queued task waits":
                    self.assertEqual(said[3], text)
                self.assertEqual("refused" in json.dumps([m["office"], m["brief"]]), "refused" in text)
        # a dependency of which not every record was read
        full = [issue(n, "cw:held") for n in range(100, 200)]
        self.assertEqual(self.queue([self.queued(1, "#3"), *full], comments=[self.refused(1, "dep:3")])[1][:2], waits(unknown))

    def test_the_records_of_252_at_1710_on_31_december(self):
        """#199, comment 8262756570: refused at 14:09:46 for #244, merged 14:57:11 and closed 14:57:42; started 17:28:43."""
        at = lambda t: "2026-12-31T%s+00:00" % t
        claims = [at(t) for t in ("12:04:04", "13:13:04", "13:39:21", "13:54:32", "14:09:57", "14:25:01")]
        files = "office/board/model.js, office/test_office.py, tests/test_office_states.py"
        todo = [issue(252, "cw:queued", updated_at=at("14:09:46"), body=body(deps="#244", files=files)),
                issue(244, "cw:done", state="closed", closed_at=at("14:57:42"), updated_at=at("14:57:42"), body=body(files="office/control.py"))]
        pulls = [(249, "claude/cw-task-244", {"state": "closed", "created_at": "2026-12-31T13:17:33Z", "merged_at": "2026-12-31T14:57:11Z"})]
        no = (252, 0, "github-actions[bot]", "CW-REFUSED dep:244\n\n@elkantongg this task is not started: line 13: it depends on #244, which is not finished and merged.",
              {"created_at": "2026-12-31T14:09:46Z", "updated_at": "2026-12-31T14:09:46Z"})
        m = self.show([lock(at=at("14:33:06"), claims=claims, note="#248 review")], todo, pulls, [no], now=at("17:10:00"))
        want = "Task #252 is next. Recovery starts it at its next check."
        self.assertEqual((m["office"]["title"], m["office"]["text"], m["brief"]["title"]), ("About to start", want, "The next assignment is starting"))
        self.assertNotIn("refused", json.dumps([m["office"], m["brief"], m["team"], m["attention"]]))

    def test_a_refusal_stays_until_the_task_starts_or_a_newer_one_replaces_it(self):
        """#230, 30 December: refused at 10:19:18, a comment at 10:21:02, and shown as next from 11:45 although the permission was missing."""
        task = issue(230, "cw:queued", body=body(files="office/control.py", stream="office"), updated_at=ago(84))
        no, note = self.refused(230, "grant", 86), (230, 84, O.FOUNDER, "ACE, for the run of #230: a trial exists, see https://github.com/p/230")
        m, said = self.queue([task], comments=[no, note])
        self.assertEqual((said[0], len(m["attention"])), ("Queued task waits", 1))
        m, said = self.queue([task], comments=[no, note, self.refused(230, "goal", 50)])  # the newer one replaces it
        self.assertEqual((said[0], m["attention"]), ("Queued task waits", []))
        ran = held(230, 40) | {"agent": "developer"}
        for name, lock_, more in [("a claim record", [lock(at=ago(1)), ran], []), ("the assignment", [lock(at=ago(1), assigned={"230": {"since": ago(40), "runs": ["r"]}})], []),
                                  ("a result", None, [(230, 30, O.FOUNDER, "CW-RESULT blocked")])]:
            with self.subTest(name):
                m, said = self.queue([task], comments=[no, *more], lock_=lock_)
                self.assertEqual((said[0], m["attention"]), ("About to start", []))
        self.assertEqual(self.queue([task], comments=[no], lock_=[lock(at=ago(1)), held(230, 90) | {"agent": "developer"}])[1][0], "Queued task waits")  # a start before the refusal

    def test_a_refusal_does_not_come_back_once_a_record_proves_a_start(self):
        """#230: refused, granted, started, blocked by recovery, queued again, the claim records of the run no longer read. The refusal was shown anew."""
        task = issue(230, "cw:queued", body=body(files="office/control.py", stream="office"), updated_at=ago(5))
        no, bot = self.refused(230, "grant", 600), "github-actions[bot]"
        said_ = lambda who, words, m=300: (230, m, who, words)
        blocked = "@x this task is blocked: two attempts ended without a result. It will not be retried. Remove `cw:blocked` and add `cw:queued` to try again."
        free = lambda note, m=300: lock(at=ago(m), note=note)
        pull = lambda m: (50, "claude/cw-task-230", {"created_at": ago(m).replace("+00:00", "Z")})
        look = lambda comments=(), lock_=None, pulls=(): self.queue([task], pulls, [no, *comments], lock_ or [free("#9 done", 1)])
        started = [("blocked by recovery", {"comments": [said_(bot, blocked)]}), ("started again", {"comments": [said_(bot, "@x recovery: silent. The task was started again.")]}),
                   ("taken up", {"comments": [said_(bot, "CW-RESUME @x the office works again")]}), ("told", {"comments": [said_(bot, "CW-NOTICE @x this task is blocked.")]}),
                   ("finished", {"comments": [said_(bot, "CW-DONE @x this task is finished.")]}), ("merged", {"comments": [said_(bot, "CW-MERGED #50 as abc")]}),
                   ("a pull request", {"pulls": [pull(300)]})] + [(note, {"lock_": [free("#9 done", 1), free(note), free("start #230: x", 400)]})
                   for note in ("block #230: silent", "restart #230: silent", "refused #230: grant", "free #230: closed", "#230 blocked")]
        for name, k in started:
            with self.subTest(name):
                m, said = look(**k)
                self.assertEqual((said[0], m["attention"]), ("About to start", []))
        not_started = [("nothing", {}), ("a kick", {"comments": [said_(bot, "@x recovery: silent. No cloud run answered 3 calls.")]}),
                       ("not GitHub's account", {"comments": [said_(O.FOUNDER, blocked)]}), ("before the refusal", {"comments": [said_(bot, blocked, 700)], "pulls": [pull(700)]}),
                       ("another task's end", {"lock_": [free("block #23: silent"), free("#2300 done", 400)]}),
                       ("an old note written anew", {"lock_": [free("#230 blocked", 1), free("#230 blocked", 700)]})]
        for name, k in not_started:
            with self.subTest(name):
                m, said = look(**k)
                self.assertEqual((said[0], len(m["attention"])), ("Queued task waits", 1))

    def test_a_finished_record_ends_only_its_own_work(self):
        """30 December, 11:51 UTC: ECHO was shown available. Its record "reviewing" on #199 was open; it had passed #233 and closed that record."""
        work = lambda n, m, state: (n, m, O.FOUNDER, "OFFICE-WORK " + json.dumps({"agent": "qa-engineer", "state": state, "note": "observation"}), {"created_at": ago(93).replace("+00:00", "Z")})
        open_, shut = work(199, 11, "reviewing"), work(233, 4, "done")
        echo = lambda comments, lock_=None: next(a for a in self.show(lock_ or [lock(at=ago(60))], comments=comments)["team"] if a["call"] == "ECHO")
        a = echo([open_, shut])
        self.assertEqual((a["state"], a["n"]), ("reviewing", 199))
        self.assertEqual(echo([open_, shut, (233, 4, O.FOUNDER, "CW-QA PASS " + SHA)])["state"], "completed")  # the 60 minutes after a delivery stay
        self.assertEqual(echo([work(199, 3, "reviewing"), shut, (233, 4, O.FOUNDER, "CW-QA PASS " + SHA)])["n"], 199)  # renewed since: it decides again
        self.assertEqual(echo([work(199, 40, "reviewing"), shut])["state"], "available")  # not fresh
        self.assertEqual(echo([open_, work(199, 4, "done")])["state"], "available")  # its own work, ended
        # beside a run too, and a closed record that is left out brings no older one back
        claim = held(233, 2) | {"agent": "qa-engineer", "note": "checking"}
        a = echo([work(9, 11, "working"), work(9, 4, "done")], [claim])
        self.assertEqual((a["state"], a["n"], a["also"]), ("working", 233, []))

    # Records of 30 December 2026 (#199, #227, #230 to #235): ids, times and first lines as GitHub holds them.
    T = staticmethod(lambda t: "2026-12-30T%s+00:00" % t)

    def record(self, n, comment, time, body, who=O.FOUNDER, updated=None):
        return (n, 0, who, body, {"created_at": self.T(time), "updated_at": self.T(updated or time), "html_url": "https://github.com/elkantongg/content-warrior/issues/%d#issuecomment-%d" % (n, comment)})

    GHOST_235 = (235, 8226833328, "16:09:03", "GHOST verdict: pass\ncommit: 35f54efc4c0876a66fa23141868619474b72e62f\nscope: privacy and cost, issue #232 point 5")

    def test_ghosts_verdict_with_a_commit_line_is_read(self):
        """Point 1. #234 and #235: "GHOST verdict: pass", then "commit: <sha>". The refused forms are made from them."""
        for now, records in [("15:16:00", [(234, 8225342075, "15:15:02", "GHOST verdict: pass\ncommit: c4f35ab1389bc48bd26908e410d197e79ed2ca81\npoint 8: met.")]),
                             ("15:36:00", [(234, 8225893272, "15:34:55", "GHOST verdict: pass\ncommit: 19b32f094181cddbb7e35706dc9a572350de98ee\nchanges since c4f35ab")]),
                             ("16:10:00", [(235, 8226801295, "16:07:52", "CW-QA PASS 35f54efc4c0876a66fa23141868619474b72e62f"), self.GHOST_235])]:
            m = self.show([lock(at=self.T("15:00:00"))], comments=[self.record(*r) for r in records], now=self.T(now))
            ghost = next(a for a in m["team"] if a["call"] == "GHOST")
            self.assertEqual((ghost["state"], ghost["url"].split("-")[-1]), ("completed", str(records[-1][1])), now)
        ghost = lambda body, who=O.FOUNDER: self.states(self.show([lock(at=self.T("15:00:00"))], comments=[self.record(235, 8226833328, "16:09:03", body, who)], now=self.T("16:10:00")))["GHOST"]
        sha = "35f54efc4c0876a66fa23141868619474b72e62f"
        self.assertEqual(ghost("GHOST verdict: fail\r\ncommit: %s\r\n" % sha), "completed")
        for body in ("GHOST verdict: pass commit: " + sha, "GHOST verdict: pass\n\ncommit: " + sha, "GHOST verdict: pass \ncommit: " + sha, "GHOST verdict: pass\ncommit: " + sha + " ", "GHOST verdict: pass\ncommit: " + sha + " and more", "GHOST verdict: passed\ncommit: " + sha,
                     "**GHOST (Security & Cost Auditor): PASS** for `%s`" % sha, "note\nGHOST verdict: pass\ncommit: " + sha):
            self.assertEqual(ghost(body), "available", body)
        self.assertEqual(ghost(self.GHOST_235[3], "stranger"), "available")

    def real_queue(self, now, given, state230="cw:queued", only232=False):
        task = lambda n, label, deps, files, **k: issue(n, label, title="Task %d" % n, updated_at=self.T(k.pop("updated", "10:19:51")), body=body(deps=deps, files=files, stream="office"), **k)
        t227 = task(227, "cw:review", "none", "none", state="closed", updated="10:16:51", closed_at=self.T("10:16:51"))
        t231 = task(231, "cw:done", "#227", "none", state="closed", updated="11:43:40", closed_at=self.T("11:43:40"))
        t230 = task(230, state230, "#227", "office/control.py, office/board/model.js, office/board/page.js, office/test_office.py", updated="10:18:44", state="closed" if state230 == "closed" else "open", closed_at=self.T("15:51:08") if state230 == "closed" else None)
        if state230 == "closed":
            t230["labels"] = [{"name": "cw:task"}, {"name": "cw:review"}]
        t232 = task(232, "cw:queued", "#231, #230", "docs/office/ACCEPTANCE.md")
        pulls = [(229, "claude/cw-task-227", {"state": "closed", "created_at": self.T("09:00:00"), "merged_at": self.T("10:16:50")}),
                 (234, "claude/cw-task-230", {"state": "closed" if state230 == "closed" else "open", "created_at": self.T("15:05:14"), "merged_at": self.T("15:51:06") if state230 == "closed" else None})]
        comments = [self.record(230, 8217694043, "10:19:18", "CW-REFUSED grant\n\n@elkantongg this task is not started: office/grants.json on main must open exactly ...", "github-actions[bot]"),
                    self.record(232, 8217726952, "10:20:39", "CW-REFUSED grant dep:231 dep:230\n\n@elkantongg this task is not started: office/grants.json on main must open exactly docs/office/ACCEPTANCE.md", "github-actions[bot]")]
        todo = [t227, t231, t232] + ([] if only232 and state230 == "cw:queued" else [t230])
        m = self.show([lock(at=self.T("12:00:00"))], todo, pulls[:1] if state230 == "cw:queued" else pulls, comments, given=given, now=self.T(now))
        return m, m["office"]["text"]

    GRANT_233 = {"made": "2026-12-30T14:43:42Z", "grants": {"230": ["office/board/model.js", "office/board/page.js", "office/control.py", "office/test_office.py"], "232": ["docs/office/ACCEPTANCE.md"]}}  # #233, merged 14:42:56

    def test_a_permission_that_is_on_main_is_not_asked_for_again(self):
        """Point 2. #232: refused "grant dep:231 dep:230", granted by #233, listed until 15:53 because it also waited for #230."""
        asks = lambda m: [a["text"].split(" cannot")[0] for a in m["attention"] if "permission" in a["text"]]
        m, said = self.real_queue("15:45:00", self.GRANT_233, "cw:review")
        self.assertEqual((asks(m), said), ([], "No queued task can start. Task #232, the first, waits for #230, which waits for you (the founder)."))
        m, said = self.real_queue("15:51:30", self.GRANT_233, "closed")
        self.assertEqual((asks(m), said), ([], "Task #232 is next. Recovery starts it at its next check."))
        m, said = self.real_queue("14:44:00", self.GRANT_233)
        self.assertEqual((asks(m), said), ([], "Task #230 is next. Recovery starts it at its next check."))
        grants = lambda x, made="2026-12-30T14:43:42Z": {"made": made, "grants": x}
        for name, g in [("no ledger", None), ("the ledger before #233", grants({}, "2026-12-30T10:16:55Z")), ("made before the refusal", {**self.GRANT_233, "made": "2026-12-30T10:19:00Z"}),
                        ("partial", grants({"232": []})), ("another file", grants({"232": ["office/control.py"]})), ("one too many", grants({"232": ["docs/office/ACCEPTANCE.md", "office/control.py"]})), ("no list", grants({"232": "docs/office/ACCEPTANCE.md"})), ("no grants read", {"made": "2026-12-30T14:43:42Z", "grants": {}})]:
            with self.subTest(name):
                m, said = self.real_queue("15:45:00", g, "cw:review")
                self.assertEqual((asks(m)[-1:], said.endswith("it needs your permission for files.")), (["Task #232"], True))

        # a refusal for a permission too many ends when the file opens nothing; a ledger without the file's content gives nothing
        none = issue(232, "cw:queued", updated_at=self.T("10:19:51"), body=body(deps="none"))
        refused = self.record(232, 8217726952, "10:20:39", "CW-REFUSED grant\n\n@elkantongg this task is not started", "github-actions[bot]")
        for g, asked in [(grants({}), []), (grants({"232": ["office/control.py"]}), ["Task #232"]), (grants(None), ["Task #232"])]:
            self.assertEqual(asks(self.show([lock(at=self.T("12:00:00"))], [none], comments=[refused], given=g, now=self.T("15:45:00"))), asked, g)
        self.assertEqual(self.js("return [{made:d.t},{made:d.t,grants:[]},{made:d.t,grants:{}},{grants:{}}].map(x=>B.given(x))", t=self.T("12:00:00")),
                         [{"made": self.T("12:00:00"), "grants": None}] * 2 + [{"made": self.T("12:00:00"), "grants": {}}, None])

    def test_every_open_tab_follows_the_new_ledger(self):
        """Point 2, "every open tab follows at its next reading": two tabs, with storage and without."""
        for blocked in (False, True):
            with self.subTest(blocked=blocked):
                r = self.page("""const T=t=>'2026-12-30T'+t+'Z';hub.lock=()=>[claim(T('14:40:00'),{state:'free',issue:undefined,run:undefined})];
                  hub.issues=[{...task,number:232,body:'Depends on: none\\nFiles: docs/office/ACCEPTANCE.md',updated_at:T('10:19:51'),labels:[{name:'cw:task'},{name:'cw:queued'}]}];
                  hub.comments=[{user:{login:'github-actions[bot]'},created_at:T('10:20:39'),updated_at:T('10:20:39'),html_url:'https://github.com/c/1',issue_url:'https://api.github.com/x/issues/232',body:'CW-REFUSED grant dep:231 dep:230'}];
                  const kept={blocked:%s,ledger:{made:T('10:16:55'),entries:[],grants:{}}},at=Date.parse(T('14:41:00'));const a=open(at,github,kept);await a.settle();const b=open(at,github,kept);await b.settle();await together([a,b],1);
                  const asks=()=>[a,b].map(p=>p.text('attention').includes('#232 cannot start without your permission'));const before=asks();
                  kept.ledger={made:T('14:43:42'),entries:[],grants:{232:['docs/office/ACCEPTANCE.md']}};await together([a,b],%d);return [before,asks()]""" % (("true", 32) if blocked else ("false", 7)))
                self.assertEqual(r, [[True, True], [False, False]])

    ECHO_199 = (199, 8217674740, "10:18:30", 'OFFICE-WORK {"agent": "qa-engineer", "state": "reviewing", "note": "observation for assignment 9"}')

    def test_a_record_that_lapsed_reads_the_same_everywhere(self):
        """Point 3. ECHO's record on #199, "reviewing" at 11:38 (ECHO's report of #231, D2); read later with its later renewals left out. #230 and #232 were queued and refused."""
        rec = lambda: self.record(*self.ECHO_199, updated="11:38:00")
        look = lambda now, comments, todo=(), pulls=(): self.show([lock(at=self.T("11:30:00"))], todo, pulls, comments, now=self.T(now))
        echo = lambda m: next(a for a in m["team"] if a["call"] == "ECHO")
        m = look("13:08:00", [rec()])
        self.assertEqual((m["office"]["title"], echo(m)["state"], "ended without proof" in echo(m)["why"]), ("Unknown", "unverified", True))
        self.assertIn("ECHO reviewing on #199, last recorded 1 h 30 min ago. Nobody can say whether it goes on. It ended without proof.", m["office"]["text"])
        row = next(r for r in m["brief"]["people"] + m["brief"]["others"] if r["call"] == "ECHO")
        self.assertEqual((row["state"], "ended without proof" in row["part"]), ("unverified", True))
        queued = [issue(n, "cw:queued", updated_at=self.T("10:19:51"), body=body(deps="none")) for n in (230, 232)]
        m = look("13:08:00", [rec()], queued)  # a queued task keeps the banner
        self.assertEqual((m["office"]["title"], "ECHO" in m["office"]["text"], echo(m)["state"]), ("About to start", False, "unverified"))
        # its end: a newer record of the owner, the item closed, or 24 hours
        later = self.record(233, 8219830595, "11:46:42", 'OFFICE-WORK {"agent": "qa-engineer", "state": "done", "note": "PASS 09ed583"}', updated="11:47:18")
        closed = [(199, "office/p", {"state": "closed", "created_at": self.T("10:00:00")})]
        for name, m in [("newer record", look("13:08:00", [rec(), later])), ("closed", look("13:08:00", [rec()], pulls=closed))]:
            with self.subTest(name):
                self.assertEqual((echo(m)["state"], m["office"]["title"]), ("available", "Idle"))
        day = self.show([lock(at=self.T("11:30:00"))], comments=[rec()], now="2026-12-31T11:39:00+00:00")
        self.assertEqual((echo(day)["state"], day["office"]["title"]), ("available", "Idle"))
        verdict = self.record(199, 8218000000, "11:50:00", "CW-QA PASS 09ed5834500850922b69f3c1336daf1af65606ff")  # a delivery after it closes the record
        self.assertNotIn("ended without proof", echo(look("13:08:00", [rec(), verdict]))["why"])
        # the briefing is about the record that the banner names, also beside a newer one whose owner has moved on
        moved = [self.record(300, 1, "11:40:00", 'OFFICE-WORK {"agent": "developer", "state": "working", "note": "n"}', updated="11:55:00"),
                 self.record(301, 2, "12:00:00", 'OFFICE-WORK {"agent": "developer", "state": "done", "note": "n"}')]
        m = look("13:08:00", [rec(), *moved], [issue(199, "cw:direct"), issue(300, "cw:direct")])
        self.assertEqual((m["office"]["title"], "on #199" in m["office"]["text"], m["brief"]["n"]), ("Unknown", True, 199))
        # an open office change on which nobody is recorded stays unknown (F11)
        m = look("13:08:00", [rec(), later], pulls=[(217, "office/x", {"created_at": self.T("10:00:00")})])
        self.assertEqual((m["office"]["title"], "nobody is recorded" in m["office"]["text"]), ("Unknown", True))

    def test_the_ledger_carries_the_grants(self):
        with tempfile.TemporaryDirectory() as d:
            self.ledger_of(d, "[]", grants='{"232": ["docs/office/ACCEPTANCE.md"]}')
            self.assertEqual(json.loads((Path(d) / "board/ledger.json").read_text())["grants"], {"232": ["docs/office/ACCEPTANCE.md"]})

    def ledger_of(self, d, tasks, grants="{}"):
        """office/ledger.js run as cw-board runs it, against a GitHub whose task list is the JavaScript expression `tasks` (page number: p)."""
        for f in ("ledger.js", "office.json", "board/model.js"):
            (Path(d) / f).parent.mkdir(exist_ok=True)
            shutil.copy(self.ROOT.parent / f, Path(d) / f)
        (Path(d) / "grants.json").write_text(grants)
        (Path(d) / "answer.js").write_text("const me={login:'%s'};globalThis.fetch=async a=>({ok:true,json:async()=>{const p=+/&page=(\\d+)/.exec(a)[1];return a.includes('/issues?')?%s:[]}})" % (O.FOUNDER, tasks))
        r = subprocess.run(["node", "-r", d + "/answer.js", d + "/ledger.js"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)

    def history_of(self, count, why):
        return ("p>%d?[]:Array.from({length:100},(_,k)=>{const n=p*1000+k;return{number:n,title:'T',body:%s,user:me,state:'closed',closed_at:new Date(Date.UTC(2026,0,1)+n*60000).toISOString(),"
                "html_url:'https://github.com/i/'+n,labels:[{name:'cw:task'},{name:'cw:done'}]}})") % (count // 100, why)

    def page_bytes(self):
        return sum((self.ROOT / f).stat().st_size for f in ("page.js", "index.html", "model.js", "scene.js", "board.css"))

    def test_the_first_load_stays_small_however_long_the_history_is(self):
        with tempfile.TemporaryDirectory() as d:
            self.ledger_of(d, self.history_of(600, "'**Goal.** '+'é'.repeat(200)"))
            first, older = Path(d) / "board/ledger.json", Path(d) / "board/ledger-older.json"
            self.assertLessEqual(self.page_bytes() + first.stat().st_size, 144_000)
            a, b = json.loads(first.read_text()), json.loads(older.read_text())
            self.assertEqual((a["more"], len({e["n"] for e in a["entries"] + b["entries"]})), (len(b["entries"]), 600))
            self.assertGreater(min(e["at"] for e in a["entries"]), max(e["at"] for e in b["entries"]))

    def test_older_entries_are_read_when_asked_for(self):
        e = lambda n: {"n": n, "what": "Entry %d" % n, "why": "w", "who": [], "at": ago(60 * 24 * n), "url": "https://github.com/i/%d" % n, "pulls": []}
        r = self.page("""const p=open(d.now,github,{ledger:{entries:[%s],more:1},older:{entries:[%s]}});await p.settle();const b=p.ids.ledger.all('button')[0],out=[p.text('history').includes('Entry 9'),b&&b.textContent,api(p).length];
          if(b){b.onclick();await p.settle();await p.pass(7)}return [...out,p.text('history').includes('Entry 9'),p.ids.ledger.all('button').length]""" % (json.dumps(e(2)), json.dumps(e(9))))
        self.assertEqual(r, [False, "Show 1 older entry", 5, True, 0])

    def test_older_entries_that_cannot_be_read_are_named(self):
        e = {"n": 9, "what": "Entry 9", "why": "w", "who": [], "at": ago(60 * 24 * 9), "url": "https://github.com/i/9", "pulls": []}
        r = self.page("""const kept={ledger:{entries:[],more:1}},p=open(d.now,github,kept);await p.settle();const L=p.ids.ledger,press=async()=>{const b=L.all('button')[0];if(b){b.onclick();await p.settle()}return [L.textContent,p.text('history').includes('Entry 9')]};
          const out=[await press()];kept.older={entries:'broken'};out.push(await press());kept.older={entries:[%s]};out.push(await press());return out""" % json.dumps(e))
        said = "Older entries could not be read. Show 1 older entry"
        self.assertEqual(r, [[said, False], [said, False], ["", True]])

    def test_the_page_and_its_ledger_leave_room(self):
        """Point 4. The five files with the largest ledger.json that office/ledger.js writes: many small entries fill its bound closest; a ledger.json beside the page counts when it is larger."""
        with tempfile.TemporaryDirectory() as d:
            self.ledger_of(d, self.history_of(2000, "''"), grants='{"232": ["docs/office/ACCEPTANCE.md"]}')
            most = (Path(d) / "board/ledger.json").stat().st_size
        ledger = self.ROOT / "ledger.json"
        self.assertLessEqual(self.page_bytes() + max(most, ledger.stat().st_size if ledger.exists() else 0), 150_000 - 6_000)

    def test_what_was_not_read_is_said_to_be_not_known(self):
        many = [issue(n, "cw:held") for n in range(100, 200)]
        self.assertIn("whether that one is finished is not known", self.queue([self.queued(1, "#3"), *many])[1][1])
        done = issue(3, "cw:done", state="closed", body=body(files="a.py"))
        pulls = [(n, "office/p%d" % n, {"state": "closed"}) for n in range(200, 250)]
        self.assertIn("whether that one is finished is not known", self.queue([self.queued(1, "#3"), done], pulls)[1][1])
        comments = [(900, 30, O.FOUNDER, "hello")] * 100
        self.assertIn("that is not known, comments that old were not read", self.queue([self.queued(1)], comments=comments)[1][1])

    def test_a_refusal_for_a_missing_permission_needs_your_attention(self):
        task = issue(1, "cw:queued", title="Board", body=body(files="office/board/page.js, cw/web/app.js, office/test_office.py", stream="office"), updated_at=ago(60))
        m, _ = self.queue([task], comments=[self.refused(1, "grant dep:3")])
        a = m["attention"]
        self.assertEqual((len(a), a[0]["text"], a[0]["more"]), (1, "Task #1 cannot start without your permission for files: Board",
                                                               ["Files to open in office/grants.json on main: office/board/page.js, office/test_office.py."]))
        self.assertTrue(a[0]["url"])
        self.assertEqual(len(self.queue([task], comments=[self.refused(1, "grant", 90)])[0]["attention"]), 1)  # #230, point 5: a later change does not end it
        for name, todo, comments in [("started", [{**task, "labels": [{"name": "cw:task"}, {"name": "cw:active"}]}], [self.refused(1, "grant")]),
                                     ("another reason", [task], [self.refused(1, "goal")])]:
            with self.subTest(name):
                self.assertEqual(self.queue(todo, comments=comments)[0]["attention"], [])

    def test_an_empty_queue_says_what_is_held_and_what_waits_for_you(self):
        todo = [issue(2, "cw:held"), issue(3, "cw:held"), issue(5, "cw:blocked"), issue(6, "cw:review")]
        m, said = self.queue(todo, comments=[(196, 30, O.FOUNDER, "CW-QA PASS " + SHA)], pulls=[(196, "office/x", {"head": {"ref": "office/x", "sha": SHA}})], lock_=[lock(at=ago(600))])
        want = "Nothing is queued. 2 tasks are on hold until you release them. Waiting for your decision: task #5, task #6 and office pull request #196."
        self.assertEqual((said[1], said[3]), (want, want))
        self.assertEqual(self.queue([], lock_=[lock(at=ago(600))])[1][1], "Nothing is queued. No task is on hold. No decision waits for you.")

    def test_an_open_office_pull_request_follows_at_the_review_limit_too(self):
        reviews = [issue(n, "cw:review") for n in range(5, 5 + O.LIM["open_reviews"])]
        pulls = [(196, "office/x", {"head": {"ref": "office/x", "sha": SHA}})]
        note = "Office pull request #196 is open and not ready, and nobody is recorded at work on it."
        for title, comments in [("Waiting for you", []), ("Finished work is being merged", [(i["number"], 5, O.FOUNDER, "CW-RESULT review") for i in reviews])]:
            with self.subTest(title):
                m, said = self.queue(reviews, pulls, comments, lock_=[lock(at=ago(600))])
                self.assertEqual((m["office"]["state"], said[0], m["brief"]["n"], m["brief"]["then"]), ("unverified", title, 0, note))
                self.assertTrue(said[1].startswith("Nothing is queued.") and said[1].endswith(note), said)
                self.assertTrue(said[3].startswith("Nothing is queued."), said)
                m, said = self.queue(reviews, comments=comments, lock_=[lock(at=ago(600))])  # no such pull request: as before
                self.assertEqual((m["office"]["state"], said[1].startswith("Nothing is queued."), m["brief"]["then"]), ("waiting", True, ""))

    def test_an_open_office_pull_request_without_a_record_follows_and_is_not_the_objective(self):
        m, said = self.queue([], [(196, "office/x", {"head": {"ref": "office/x", "sha": SHA}})], lock_=[lock(at=ago(600))])
        note = "Office pull request #196 is open and not ready, and nobody is recorded at work on it."
        self.assertEqual((m["office"]["state"], said[1].endswith(note), m["brief"]["n"], m["brief"]["title"], m["brief"]["then"]), ("unverified", True, 0, "No eligible assignment is queued", note))
        self.assertTrue(said[3].startswith("Nothing is queued."), said)

    def test_work_recorded_outside_the_queue_is_the_present_objective(self):
        rec = lambda n, m, who="developer": (n, m, O.FOUNDER, "OFFICE-WORK " + json.dumps({"agent": who, "state": "working", "note": "x"}))
        pulls = [(196, "office/x", {"title": "Office: a change", "head": {"ref": "office/x", "sha": SHA}})]
        free = [lock(at=ago(600))]
        for todo, second in [([self.queued(1, "#3"), issue(3, "cw:blocked")], "No queued task can start. Task #1, the first, waits for #3, which is blocked."), ([self.queued(1)], "Task #1 is next."), ([], "Nothing is queued.")]:
            with self.subTest(second):
                m, _ = self.queue(todo, pulls, [rec(196, 5), rec(777, 2, "operations")], lock_=free)
                b = m["brief"]  # the newest record's piece was not read: the newest one that was is named
                self.assertEqual((b["n"], b["title"], b["url"]), (196, "A change", "https://github.com/p/196"))
                self.assertTrue(b["then"].startswith(second), b["then"])
        m, _ = self.queue([self.queued(1)], comments=[rec(777, 2)], lock_=free)
        b = m["brief"]
        self.assertEqual((b["n"], b["title"], b["url"]), (777, "Office work on #777", "https://github.com/c/777"))
        self.assertEqual([p["url"] for p in b["people"] if p["call"] == "NEO"], ["https://github.com/c/777"])  # the row links to the record
        m, _ = self.queue([], pulls, [rec(196, 5)], lock_=free)
        self.assertEqual([p["url"] for p in m["brief"]["people"] if p["call"] == "NEO"], ["https://github.com/p/196"])
        m, _ = self.queue([self.queued(1)], pulls, [rec(196, 31)], lock_=free)  # older than 30 minutes: not the present objective
        self.assertEqual((m["brief"]["n"], m["office"]["title"]), (0, "About to start"))
        m, _ = self.queue([issue(4, "cw:active")], pulls, [rec(196, 5)], lock_=[held(4, 5) | {"agent": "developer", "note": "b"}])
        self.assertEqual(m["brief"]["n"], 4)  # a held claim comes first

    def test_the_page_draws_the_second_fact(self):
        r = self.page("""hub.issues=[];hub.pulls=[{number:68,title:'p',user:by,html_url:'https://github.com/p/68',state:'open',draft:false,created_at:z(9),merged_at:null,head:{ref:'office/x',sha:'a'.repeat(40)}}];
          hub.lock=()=>[claim(z(600),{state:'free',issue:undefined,run:undefined,agent:'project-lead',note:'#4 done'})];const p=open(d.now,github);await p.settle();return p.text('objective')""")
        self.assertIn("Office pull request #68 is open and not ready", r)

    def test_silence_names_no_cause(self):
        m = self.show([held(4, 45) | {"agent": "developer", "note": "b"}], [issue(4, "cw:active")])
        self.assertEqual(m["office"]["text"], "Task #4. Last sign of life 45 min ago.")

    def test_a_single_unknown_stands_on_one_line(self):
        r = self.page("""const p=open(d.now,()=>'down');await p.settle();return p.ids.parts.kids.map(x=>[x.textContent,x.className])""")
        self.assertEqual(r, [["Unknown", "rest"]])
        self.assertRegex((self.ROOT / "board.css").read_text(), r"#parts \.rest \{ display: block;")

    # Point 4. GOOD: a page that has read, and what it kept.
    GOOD = """const a=open(d.now,github);await a.settle();const snap=()=>JSON.parse(a.store['office.snap']),att=()=>JSON.parse(a.store['office.attempt']),odd={toString:1,valueOf:1};
      const see=async(kept,hours)=>{const p=open(d.now+60000,github,kept);await p.settle();await p.pass(1);return p};"""

    def test_a_stored_value_that_fails_the_drawing_is_thrown_away(self):
        for bad in ("const s=snap();s.short=[{call:'NEO',n:4,from:z(9),to:z(8),url:odd}];", "const s=snap();s.data.issues[0].url=odd;", "const s=snap();s.data.issues[0].why=odd;"):
            with self.subTest(bad):
                r = self.page(self.GOOD + bad + "const p=await see({'office.snap':JSON.stringify(s),'office.attempt':JSON.stringify(att())});return [p.text('fresh'),p.state(),api(p).length,p.store['office.snap'].includes('toString')]")
                self.assertEqual(r, ["Live", "working", 5, False])

    def test_a_stored_value_that_fails_the_replay_is_thrown_away(self):
        r = self.page("""hub.lock=()=>[claim(z(1)),claim(z(2),{agent:'qa-engineer'}),claim(z(5))];""" + self.GOOD + """const s=snap();s.data.lock[2].note='claimed';s.data.lock[2].issue=odd;const p=await see({'office.snap':JSON.stringify(s),'office.attempt':JSON.stringify(att())});
          p.ids.moment.value='0';p.ids.moment.oninput();await p.pass(1);return [p.state(),p.text('fresh'),p.store['office.snap'].includes('toString'),api(p).length]""")
        self.assertEqual(r, ["working", "Live", False, 5])

    def test_ghosts_findings_on_226_stop_nothing(self):
        r = self.page("""hub.lock=()=>[claim(z(1)),claim(z(2),{agent:'qa-engineer'}),claim(z(5))];""" + self.GOOD + """const out=[];
          for(const k of [1,2]){const s=snap();s.data.lock[k].agent=odd;const p=await see({'office.snap':JSON.stringify(s),'office.attempt':JSON.stringify(att())});await p.pass(90);out.push([p.text('fresh'),api(p).length>0]);}
          const p=await see({'office.snap':JSON.stringify(snap()),'office.attempt':JSON.stringify(att()),'office.seen':JSON.stringify(odd)});await p.pass(90);out.push([p.text('fresh'),api(p).length>0]);return out""")
        self.assertEqual(r, [["Live", True]] * 3)

    def test_live_never_stands_without_a_drawn_reading(self):
        r = self.page(self.GOOD + """const s=snap();s.data.issues[0].url=odd;const p=open(d.now+60000,()=>'down',{'office.snap':JSON.stringify(s),'office.attempt':JSON.stringify(att())});await p.settle();await p.pass(2);return [p.text('fresh'),p.text('parts')]""")
        self.assertNotEqual(r[0], "Live")
        self.assertEqual(r[1], "Unknown")

    def test_a_stored_value_that_fails_the_reading_is_thrown_away(self):
        for bad in ("s.data.lock[0].state=odd;", "s.data.lock[0].run=odd;"):
            with self.subTest(bad):
                r = self.page(self.GOOD + "const s=snap();" + bad + "const p=await see({'office.snap':JSON.stringify(s),'office.attempt':JSON.stringify({...att(),at:d.now-7*60000})});await p.pass(8);return [p.text('fresh'),p.store['office.snap'].includes('toString'),busiest(p)]")
                self.assertEqual(r[:2], ["Live", False])
                self.assertLessEqual(r[2], 58)

    def test_a_time_or_list_of_another_form_is_thrown_away(self):
        for bad in ("t.full='x'", "t.full=odd", "t.early=[odd]", "t.early=7", "t.until='x'", "t.sw=null", "s.times.claim='x'", "s.data.comments=[{at:7}]"):
            with self.subTest(bad):
                r = self.page(self.GOOD + "const s=snap(),t=att();" + bad + ";const p=await see({'office.snap':JSON.stringify(s),'office.attempt':JSON.stringify(t)});return [p.text('fresh'),api(p).length]")
                self.assertEqual(r, ["Live", 5])
        r = self.page(self.GOOD + "const p=await see({'office.snap':'{','office.attempt':JSON.stringify(att())});return [p.text('fresh'),api(p).length]")  # checking it throws
        self.assertEqual(r, ["Live", 5])
        for key, bad in (("seen", "'x'"), ("told", "7"), ("told", "[7]")):
            with self.subTest(key + bad):
                r = self.page(self.GOOD + "const p=await see({'office.snap':JSON.stringify(snap()),'office.attempt':JSON.stringify(att()),'office.%s':JSON.stringify(%s)});return api(p).length" % (key, bad))
                self.assertEqual(r, 5)

    def test_the_reading_of_the_earlier_page_is_read_again_at_once(self):
        """What the page of 7ee6fd1 stored 60 seconds before: no times of its own, no list of past work, no log of calls."""
        r = self.page("""const s={'office.attempt':JSON.stringify({at:d.now-60000,done:true,until:0}),'office.snap':JSON.stringify({at:d.now-60000,cfg:{limits:d.cfg.limits,founder:d.cfg.founder},data:{lock:[],broken:false,issues:[],pulls:[],work:[],comments:[],runs:[],since:''},misfit:null,sure:false})};
          const p=open(d.now,github,s);await p.settle();return [p.text('fresh'),api(p).length]""")
        self.assertEqual(r, ["Live", 5])

    def test_what_is_thrown_away_keeps_the_noted_calls_and_githubs_hold(self):
        seed = """const s={'office.attempt':JSON.stringify({at:d.now-60000,done:true,full:'x',log:%s,until:%s}),'office.snap':'7'},p=open(d.now,github,s);await p.settle();const a=api(p).length,log=JSON.parse(p.store['office.attempt']).log.length;await p.pass(%d);return [a,log,api(p).length]"""
        calls = "Array.from({length:%d},(_,i)=>(d.now-60000)+'/other/'+i)"
        r = self.page(seed % (calls % 58, "0", 58))
        self.assertEqual(r, [0, 58, 0])  # the calls of the last hour still count
        self.assertGreater(self.page(seed % (calls % 58, "0", 62))[2], 0)
        for log, sent in [("'x'", 0), ("7", 0), ("[...%s,7,{}]" % (calls % 56), 0), ("[...%s,7]" % (calls % 50), 5)]:  # what cannot be read counts as used
            with self.subTest(log):
                self.assertEqual(self.page(seed % (log, "0", 1))[0], sent)
        whole = "JSON.stringify({at:d.now-60000,done:true,log:%s})" % (calls % 52)  # a real record, cut off
        for attempt in ("'{'", "'\"x\"'", "'7'", "'[1]'", "'null'", whole + ".slice(0,-9)"):
            with self.subTest(attempt):
                r = self.page("""const s={'office.attempt':%s},p=open(d.now,github,s);await p.settle();await p.pass(58);const a=api(p).length;await p.pass(5);return [a,p.text('fresh')]""" % attempt)
                self.assertEqual(r, [0, "Live"])
        for attempt in ("7", "null", "'x'", "[1]"):  # the same in memory, here restored from the history entry
            with self.subTest("memory " + attempt):
                r = self.page("""const p=open(d.now,github,{blocked:1,tab:{state:{office:{attempt:%s}}}});await p.seconds(3);await p.pass(58);return api(p).length""" % attempt)
                self.assertEqual(r, 0)
        r = self.page(seed % ("[]", "d.now+20*60000", 18))
        self.assertEqual((r[0], r[2]), (0, 0))  # GitHub's hold stays
        self.assertGreater(self.page(seed % ("[]", "d.now+20*60000", 25))[2], 0)

    def test_what_is_thrown_away_leaves_memory_and_history_entry_too(self):
        r = self.page(self.GOOD + """const s=snap();s.data.issues[0].url=odd;const out=[];
          for(const box of [{blocked:1,tab:{state:{office:{snap:s,attempt:att(),seen:0,told:[]}}}},{room:0,tab:{state:{office:{snap:s,attempt:att()}}}},{tab:{state:{office:{snap:s,attempt:att()}}}}]){
            const p=open(d.now+60000,()=>'down',box);await p.settle();await p.pass(2);out.push(p.kept().includes('toString'));}
          return out""")
        self.assertEqual(r, [False, False, False])

    def test_after_a_discard_one_tab_reads_at_most_once_at_once(self):
        r = self.page(self.GOOD + """const s=snap();s.data.issues[0].url=odd;const out=[];
          for(const box of [{'office.snap':JSON.stringify(s),'office.attempt':JSON.stringify({...att(),log:[]}),locks:{}},{'office.snap':JSON.stringify(s),'office.attempt':JSON.stringify({...att(),log:[]})}]){
            const two=[open(d.now+60000,github,box),open(d.now+60000,github,box)];for(const p of two)await p.settle();await together(two,2);const reloaded=open(two[0].now(),github,box);await reloaded.settle();out.push([...two,reloaded].map(p=>api(p).length));}
          return out""")
        self.assertEqual(r, [[5, 0, 0]] * 2)
        # a value that fails every drawing, fresh from GitHub each time: one reading at once, then the usual schedule
        r = self.page("""hub.issues=[{...task,html_url:{toString:1,valueOf:1}}];const p=open(d.now,github);await p.settle();await p.pass(5);const five=api(p).length;await p.pass(60);return [five,busiest(p),p.text('fresh')]""")
        self.assertEqual(r[0], 10)
        self.assertLessEqual(r[1], 58)
        self.assertNotEqual(r[2], "Live")

    def test_a_failed_call_to_github_discards_nothing(self):
        r = self.page(self.GOOD + """const s=snap();s.data.issues[0].title='kept';const keep=JSON.stringify(s);const out=[];
          for(const answer of ['down',{status:500},{status:403,headers:{'x-ratelimit-remaining':'0'}},{text:1},{body:{}}]){
            const p=open(d.now+7*60000,(u)=>u.startsWith('https://raw.')?github(u,0):answer,{'office.snap':keep,'office.attempt':JSON.stringify(att())});await p.settle();await p.pass(2);out.push([p.store['office.snap']===keep,p.text('parts').includes('NEO')]);}
          const bad=snap();bad.data.lock[0].state=odd;const p=open(d.now+7*60000,()=>'down',{'office.snap':JSON.stringify(bad),'office.attempt':JSON.stringify(att())});await p.settle();out.push(p.store['office.snap']===JSON.stringify(bad));
          const u=snap();u.data.issues[0].url=odd;const q=open(d.now+7*60000,()=>'down',{'office.snap':JSON.stringify(u),'office.attempt':JSON.stringify(att())});await q.settle();out.push(q.store['office.snap']===undefined);return out""")
        self.assertEqual(r, [[True, True]] * 5 + [True, True])  # a value that fails the drawing is thrown away all the same

    def test_records_of_others_never_reach_the_page(self):
        r = self.page("""const who={login:'stranger'},t='STRANGE';hub.issues.push({...task,number:66,title:t,user:who},{...task,number:67,title:t,user:null});
          hub.pulls=[{number:68,title:t,user:who,html_url:'https://github.com/p/68',state:'open',draft:false,created_at:z(9),merged_at:null,head:{ref:'office/x'}}];
          hub.comments=['CW-RESUME @x '+t,'CW-QA PASS '+t,'CW-RESULT done '+t].map(body=>({user:who,created_at:z(3),html_url:'https://github.com/c/1',issue_url:'https://api.github.com/x/issues/4',body}));
          const p=open(d.now,github);await p.settle();const all=()=>Object.values(p.ids).map(n=>n.textContent).join()+JSON.stringify(p.store);const a=all();
          for(const x of [...hub.issues,...hub.pulls,...hub.comments])x.user=by;await p.pass(7);const b=all();return [p.state(),a.includes(t),a.includes('stranger'),['#66','#68','CW-RESUME','CW-QA','CW-RESULT'].filter(x=>a.includes(x)),b.includes(t)]""")
        self.assertEqual(r, ["working", False, False, [], True])

    def test_trouble_is_named_and_never_looks_healthy(self):
        fresh = "hub.lock=now=>[claim(new Date(now).toISOString())];const p=open(d.now,github);await p.settle();"
        look = "const see=()=>[p.state(),p.text('source')];await p.pass(7);const a=see();await p.pass(12);const b=see();hub.fail=null;hub.lock=now=>[claim(new Date(now).toISOString())];hub.issues=[task];await p.pass(70);return [a,b,see()]"
        limit = "hourly limit for this connection is reached. "
        for name, what, words in [("no network", "hub.fail=()=>'down';", "GitHub could not be reached"), ("500", "hub.fail=()=>({status:500});", "GitHub refused or failed (500)"), ("403", "hub.fail=()=>({status:403});", "GitHub refused or failed (403)"),
                                  ("429", "hub.fail=()=>({status:429});", limit), ("not JSON", "hub.fail=()=>({text:true});", "could not be understood"), ("no settings", "hub.fail=u=>u.includes('raw.')?{body:{}}:null;", "settings could not be understood"),
                                  ("limit used up", "hub.fail=(u,n)=>({status:403,headers:{'x-ratelimit-remaining':'0','x-ratelimit-reset':String((d.now+3600000)/1000)}});", limit),
                                  ("an object for the claim", "hub.lock=()=>({message:'x'});", "could not be understood"), ("an object for the tasks", "hub.issues={};", "could not be understood")]:
            with self.subTest(name):
                soon, late, after = self.page(fresh + what + look.replace("p.text('source')]", "p.text('source'),p.text('fresh'),p.ids.banner.hidden,p.text('banner')]"))
                self.assertEqual((soon[2], late[2:4], after[2]), ("Disconnected", ["Disconnected", False], "Live"))
                self.assertRegex(late[4], "Reading failed|Not up to date")
                self.assertIn(words, soon[1])
                self.assertEqual(late[0], "unverified")
                self.assertEqual((after[0], after[1].startswith("GitHub read at ")), ("working", True))
                state, banner = self.page(what + "const p=open(d.now,github);await p.settle();return [p.state(),p.text('banner')]")
                self.assertEqual((state, "Nothing can be shown: " in banner), ("unverified", True))
        # the last permitted call succeeds: the reading counts, the page says why it stops, and goes on when GitHub does
        r = self.page("""hub.fail=u=>u.includes('/commits?')?{body:hub.lock(),headers:{'x-ratelimit-remaining':'0','x-ratelimit-reset':String((d.now+1800000)/1000)}}:null;
          const p=open(d.now,github);await p.settle();const a=[p.state(),p.text('source')];await p.pass(29);const n=api(p).length;hub.fail=null;await p.pass(2);return [...a,n,api(p).length,p.text('source')]""")
        self.assertEqual((r[0], r[2], r[3]), ("working", 5, 10))
        self.assertRegex(r[1], r"^GitHub's hourly limit for this connection is reached\. GitHub read at .* Singapore time\. Next reading by itself at ")
        self.assertTrue(r[4].startswith("GitHub read at "), r[4])
        # after hours asleep the old state is gone as soon as the page is looked at again
        self.assertEqual(self.page(fresh + "await p.sleep(300);hub.fail=()=>'down';p.listeners.visibilitychange();return p.state()"), "unverified")

    ROOM = """const spot=(k,p)=>p.where()[k],ace='project-lead',neo='developer',echo='qa-engineer';"""

    def test_everybody_has_a_place_that_says_the_state(self):
        r = subprocess.run(["node", "-e", """const S=require(process.argv[1]),keys=Object.keys(S.DESKS);
          const all=(state,more={},title='x')=>S.plan({office:{title},team:keys.map(key=>({key,state,recent:true,...more}))});
          console.log(JSON.stringify([keys,...['working','testing','available','unverified','stalled','blocked','quota'].map(s=>all(s).map(p=>[p.spot,p.pose,p.mark,p.screen])),
            all('waiting').map(p=>p.spot),all('waiting',{},'Waiting for you').map(p=>p.spot),all('available',{recent:false}).map(p=>[p.spot,p.x,p.y])]))""", str(self.ROOT / "scene.js")], text=True, capture_output=True)
        keys, working, testing, idle, unverified, stalled, blocked, quota, waiting, for_you, lounge = json.loads(r.stdout)
        self.assertEqual(sorted(keys), sorted(O.TEAM))
        for found, want in [(working, ["desk", "type", "sure", True]), (testing, ["desk", "check", "sure", True]), (idle, ["desk", "sit", "sure", False]), (unverified, ["desk", "sit", "unsure", False]),
                            (stalled, ["desk", "sit", "unsure", False]), (blocked, ["you", "stand", "sure", False]), (quota, ["clock", "stand", "sure", False]), (waiting, "meeting"), (for_you, "you")]:
            self.assertEqual(found, [want] * 8)
        self.assertEqual({x[0] for x in lounge}, {"lounge"})
        self.assertEqual(len({(x[1], x[2]) for x in lounge}), 8)

    def test_only_a_fresh_record_makes_somebody_walk(self):
        start = self.ROOM + "hub.lock=()=>[claim(z(5))];const p=open(d.now,github);await p.settle();const home=p.where();"
        # nothing new: nobody moves and no frame is drawn, however long the page is open
        r = self.page(start + "await p.pass(13);return [JSON.stringify(home.developer.slice(0,2))===JSON.stringify(spot(neo,p).slice(0,2)),p.frames.length,home[neo][2],home[neo][3]]")
        self.assertEqual(r, [True, 0, "person type sure", "NEOworking"])
        # NEO hands over to ECHO: NEO leaves the desk, stops at ECHO's and goes to the meeting table, now waiting for ECHO; then the drawing stops
        r = self.page(start + """hub.lock=now=>[claim(new Date(now-60000).toISOString(),{agent:echo,stage:'checking'}),claim(z(5))];await p.pass(6);let far=0,close=99,walked=false;const [x,y]=home[neo];
          for(let i=0;i<40;i++){await p.seconds(1);const w=spot(neo,p);far=Math.max(far,Math.hypot(w[0]-x,w[1]-y));close=Math.min(close,Math.hypot(w[0]-5.45,w[1]-7.35));walked=walked||w[2].includes('walk');}
          return [far>2,close<0.05,walked,spot(neo,p)[0]>7,spot(neo,p)[2],spot(echo,p)[2],p.frames.length]""")
        self.assertEqual(r, [True, True, True, True, "person stand sure", "person check sure", 0])
        # the same record never walks twice, an old one never does, and a page opened anew does not repeat it
        for name, code in [("again", "hub.lock=()=>[claim(z(1),{agent:echo}),claim(z(5))];const p=open(d.now,github);await p.settle();await p.seconds(40);const n=p.frames.length;const q=open(p.now(),github,p.store);await q.settle();return [n,q.frames.length]"),
                           ("old", "hub.lock=()=>[claim(z(16),{agent:echo}),claim(z(25))];const p=open(d.now,github);await p.settle();return [p.frames.length,0]")]:
            self.assertEqual(self.page(self.ROOM + code), [0, 0], name)

    def test_time_alone_moves_nobody(self):
        """ECHO's five cases of 24 December: each once walked people without a new record."""
        blocked = "hub.issues=[{...task,labels:[{name:'cw:task'},{name:'cw:blocked'}]}];hub.lock=()=>[claim(z(3),{state:'free',agent:ace,note:'#4 blocked'}),claim(z(20))];"
        three = "hub.issues=[5,6,7].map(n=>({...task,number:n,labels:[{name:'cw:task'},{name:'cw:review'}]}));hub.lock=()=>[claim(z(3),{state:'free',agent:ace,note:'#4 review'}),claim(z(20))];"
        for name, code, minutes, plate in [("GitHub not readable", three + "const later=()=>{hub.fail=()=>'down';};", 25, "ACEunknown"), ("the same with a blocked task", blocked + "const later=()=>{hub.fail=()=>'down';};", 25, "ACEunknown"),
                                           ("newest record unreadable", three + "const later=()=>{const old=hub.lock();hub.lock=()=>[{sha:'x',html_url:'x',commit:{message:'?'}},...old];};", 13, "ACEunknown"),
                                           ("record grows old", "hub.lock=()=>[claim(z(3)),claim(z(5),{agent:ace})];const later=()=>{};", 40, "ACEwaiting"), ("a day passes", three + "const later=()=>{};", 1500, None)]:
            with self.subTest(name):
                r = self.page(self.ROOM + code + """const p=open(d.now,github);await p.settle();await p.seconds(20);const at=()=>JSON.stringify(Object.values(p.where()).map(w=>w.slice(0,2)));const a=at(),spots=spot(ace,p);later();let moved=0;
                  await p.pass(%d,()=>{if(at()!==a||p.frames.length||Object.values(p.where()).some(w=>w[2].includes('walk')))moved++;});return [moved,spot(ace,p)[3],spots[2]]""" % minutes)
                self.assertEqual(r[0], 0)
                if plate:
                    self.assertEqual(r[1], plate)
        # the next record after a day: the others are in the lounge at once, without a walk
        r = self.page(self.ROOM + """hub.issues=[];hub.lock=()=>[claim(z(3),{state:'free',agent:ace,note:'#4 done'}),claim(z(20)),claim(z(30),{agent:echo})];const p=open(d.now,github);await p.settle();const a=spot(echo,p);await p.pass(1500);
          hub.lock=now=>[claim(new Date(now-1000).toISOString(),{state:'free',agent:ace,note:'start #5'}),claim(z(3),{state:'free',agent:ace,note:'#4 done'}),claim(z(20)),claim(z(30),{agent:echo})];await p.pass(7);const b=spot(echo,p);return [a[1]<8,b[1]>8,b[2].includes('walk')]""")
        self.assertEqual(r, [True, True, False])

    def test_a_replay_does_not_change_where_somebody_was_seen_last(self):
        r = self.page(self.ROOM + """hub.issues=[5,6,7].map(n=>({...task,number:n,labels:[{name:'cw:task'},{name:'cw:review'}]}));hub.lock=()=>[claim(z(3),{state:'free',agent:ace,note:'#4 review'}),claim(z(20)),claim(z(30),{agent:ace,note:'claimed'})];
          const p=open(d.now,github);await p.settle();const at=()=>JSON.stringify(Object.values(p.where()));hub.fail=()=>'down';await p.pass(20);const a=at();p.ids.moment.value='1';p.ids.moment.oninput();const b=at();p.ids.live.onclick();
          const c=at();hub.fail=null;await p.pass(7);return [spot(ace,p)[3],a===b,a===c,JSON.parse(a)[0][3],p.frames.length]""")
        self.assertEqual(r, ["ACEavailable", False, True, "ACEunknown", 0])

    def test_keeping_a_place(self):
        r = subprocess.run(["node", "-e", """const S=require(process.argv[1]),s=(state,mark,spot,pose,x)=>({state,mark,spot,pose,x,y:1}),v=k=>[k.x,k.spot,k.pose,k.walk],desk=s('unverified','unsure','desk','sit',1);
          console.log(JSON.stringify([S.keep(desk,s('waiting','sure','meeting','stand',8),false),S.keep(desk,s('working','sure','you','type',9),false),S.keep(desk,null,false),S.keep(s('working','sure','desk','type',1),s('available','sure','lounge','lounge',9),false),
            S.keep(s('available','sure','lounge','lounge',9),s('available','sure','desk','sit',1),false),S.keep(s('available','sure','desk','sit',1),s('working','sure','desk','type',1),true)].map(v)))""", str(self.ROOT / "scene.js")], text=True, capture_output=True)
        self.assertEqual(json.loads(r.stdout), [[8, "meeting", "stand", False], [9, "you", "sit", False], [1, "desk", "sit", False], [1, "desk", "type", True], [9, "lounge", "lounge", False], [1, "desk", "sit", False]])

    def test_the_past_knows_nothing_of_todays_labels(self):
        r = self.page(self.ROOM + """hub.issues=[{...task,body:'**Lead:** NEO',labels:[{name:'cw:task'},{name:'cw:blocked'}]}];hub.lock=()=>[claim(z(3),{state:'free',agent:ace,note:'#4 blocked'}),claim(z(20),{agent:echo}),claim(z(30))];
          const p=open(d.now,github);await p.settle();const a=spot(neo,p)[3];p.ids.moment.value='1';p.ids.moment.oninput();return [a,spot(neo,p)[3]]""")
        self.assertEqual(r, ["NEOblocked", "NEOwaiting"])

    def test_several_handovers_are_walked_in_turn(self):
        r = self.page(self.ROOM + """hub.lock=()=>[claim(z(5),{agent:ace})];const p=open(d.now,github);await p.settle();const t=(now,s,more)=>claim(new Date(now-s*1000).toISOString(),more);
          hub.lock=now=>[t(now,20,{agent:echo}),t(now,60),claim(z(5),{agent:ace})];await p.pass(6);const first=[];for(let i=0;i<60;i++){await p.seconds(1);for(const k of [ace,neo])if(spot(k,p)[2].includes('stand')&&!first.includes(k)&&k===neo||spot(k,p)[2].includes('walk')&&!first.includes(k))first.push(k);}
          return [first,p.frames.length]""")
        self.assertEqual(r, [["project-lead", "developer"], 0])
        for lock_ in ("[claim(z(1),{agent:'constructor'}),claim(z(5))]", "[claim(z(1),{agent:echo,run:'other'}),claim(z(5))]"):  # not a department; two different runs
            r = self.page(self.ROOM + "hub.lock=()=>%s;const p=open(d.now,github);await p.settle();return [p.frames.length,p.ids.tags.kids.length>8]" % lock_)
            self.assertEqual(r, [0, True])

    def test_movement_stops_when_nobody_looks(self):
        turn = self.ROOM + "hub.lock=()=>[claim(z(1),{agent:echo}),claim(z(5))];"
        r = self.page(turn + """const p=open(d.now,github);await p.settle();await p.seconds(1);const a=[p.frames.length,spot(neo,p)[2].includes('walk')];
          p.document.visibilityState='hidden';p.listeners.visibilitychange();await p.seconds(1);return [...a,p.frames.length,spot(neo,p)[2]]""")
        self.assertEqual(r, [1, True, 0, "person stand sure"])
        self.assertEqual(self.page(turn + "const p=open(d.now,github,{calm:true});await p.settle();return [p.frames.length,spot(neo,p)[2]]"), [0, "person stand sure"])  # less motion wished
        r = self.page(turn + """const p=open(d.now,github);await p.settle();for(let i=0;i<400&&!p.waits.length;i++)await p.seconds(0.05);const n=p.waits.length;
          p.document.visibilityState='hidden';p.listeners.visibilitychange();const m=p.waits.length;p.document.visibilityState='visible';await p.seconds(5);return [n,m,p.frames.length,spot(neo,p)[2]]""")
        self.assertEqual(r, [1, 0, 0, "person stand sure"])
        r = self.page(self.ROOM + "const p=open(d.now,github);await p.settle();const see=x=>{p.watched[0]([{isIntersecting:x}]);return p.ids.stage.className;};return [see(false),see(true)]")
        self.assertEqual(r, ["hushed", ""])
        r = self.page(self.ROOM + """hub.lock=()=>[claim(z(3)),claim(z(5),{agent:ace}),claim(z(9),{agent:echo})];const p=open(d.now,github);await p.settle();p.ids.moment.value='0';p.ids.moment.oninput();p.ids.play.onclick();
          p.document.visibilityState='hidden';p.listeners.visibilitychange();const a=p.text('moment-text');await p.seconds(9);return [p.waits.length,p.text('moment-text')===a]""")
        self.assertEqual(r, [0, True])
        css = (self.ROOT / "board.css").read_text()
        self.assertIn("prefers-reduced-motion: reduce) { .person * { animation: none !important; }", css)
        self.assertIn(".hushed * { animation-play-state: paused !important; }", css)

    def test_replay_shows_the_records_and_never_as_live(self):
        r = self.page(self.ROOM + """hub.lock=()=>[claim(z(3),{state:'free',agent:ace,note:'#4 review'}),claim(z(20),{agent:echo,stage:'checking',note:'tests'}),claim(z(40),{note:'code'}),claim(z(60),{agent:ace,note:'claimed'})];
          hub.issues=[{...task,labels:[{name:'cw:task'},{name:'cw:review'}]}];const p=open(d.now,github);await p.settle();const see=()=>[p.ids.floor.className,p.text('moment-text'),spot(neo,p)[3],spot(echo,p)[3]],you=()=>p.ids.tags.kids.at(-1).textContent;
          const out=[see()];const y=you();for(const n of [0,1,2,3]){p.ids.moment.value=String(n);p.ids.moment.oninput();out.push(see());}
          p.ids.moment.value='0';p.ids.moment.oninput();p.ids.play.onclick();const n1=p.text('play-text');await p.seconds(4);out.push(see());await p.seconds(5);out.push([p.ids.floor.className]);p.ids.play.onclick();const w=p.waits.length;p.ids.live.onclick();out.push([...see(),n1,w,p.waits.length]);p.ids.moment.value='1';p.ids.moment.oninput();out.push([y,you()]);return out""")
        self.assertEqual((r[0][0], r[0][1][:5]), ("", "Newes"))
        for k, words, neo, echo in [(1, "ACE took up task #4", "NEOunknown", "ECHOunknown"), (2, "NEO on #4: code", "NEOworking", "ECHOunknown"), (3, "ECHO on #4 (checking): tests", "NEOwaiting", "ECHOreviewing"), (4, "ACE handed over #4 review", "NEOunknown", "ECHOunknown")]:
            self.assertEqual((r[k][0], r[k][2], r[k][3]), ("past", neo, echo), words)
            self.assertTrue(r[k][1].startswith("Replay, not live. ") and r[k][1].endswith(words), r[k][1])
        self.assertEqual((r[5][0], r[5][2:]), ("past", ["NEOwaiting", "ECHOreviewing"]))
        self.assertEqual(r[6], [""])  # at the end the page is live again
        self.assertEqual((r[7][0], r[7][1][:5], *r[7][4:]), ("", "Newes", "Pause", 1, 0))
        self.assertEqual(r[8], ["You1 decision waits", "Younot on record"])

    def test_a_reading_during_a_replay_leaves_the_room_in_the_past(self):
        r = self.page(self.ROOM + """hub.lock=()=>[claim(z(3)),claim(z(40),{agent:echo,stage:'checking'})];hub.issues=[{...task,labels:[{name:'cw:task'},{name:'cw:active'}]},{...task,number:5,labels:[{name:'cw:task'},{name:'cw:blocked'}]}];
          const p=open(d.now,github);await p.settle();await p.seconds(20);p.ids.moment.value='0';p.ids.moment.oninput();const see=()=>[spot(neo,p)[3],spot(echo,p)[3],p.document.body.className];const a=see();await p.pass(7);const b=see();
          p.ids.live.onclick();return [a,b,p.frames.length,see()]""")
        self.assertEqual(r, [["NEOunknown", "ECHOreviewing", "past"]] * 2 + [0, ["NEOworking", "ECHOunknown", ""]])
        html, css = ((self.ROOT / x).read_text() for x in ("index.html", "board.css"))
        self.assertEqual(html.count('class="live-note"'), 1)
        self.assertIn(".past .live-note { display: block; }", css)

    def chats(self):
        return json.loads("{" + re.search(r"const CHATS = \{(.*?)\}", (self.ROOT / "page.js").read_text(), re.S)[1] + "}")

    def test_every_person_can_be_reached(self):
        r = self.page(self.ROOM + """const p=open(d.now,github);await p.settle();const out=[];
          for(const b of p.ids.tags.kids){if(b.value==='see-you')continue;b.onclick();p.ids.talk.onclick();out.push([b.kids[0].textContent,p.ids.person.all('h2')[0].textContent,p.ids.who.value===b.value.slice(4),p.opened.at(-1)[0],p.ids.person.all('dt').map(x=>x.textContent).join()]);p.ids.person.all('button')[0].onclick();}
          return [out,p.ids.tags.kids.every(b=>b.tag==='button'),p.ids.person.hidden]""")
        self.assertEqual(r, [[[n, n, True, "https://claude.ai/code/" + self.chats()[k], "Purpose,Status,Next action,Task,Last working time"] for k, n in O.TEAM.items()], True, True])

    def test_the_briefing_follows_the_objective(self):
        me, goal = O.FOUNDER, "Stream: product\r\n\r\n**Goal.** A `plain` page, see [this](http://x).\n**For.** The founder sees it.\n"
        rec = lambda who, state, note: "OFFICE-WORK " + json.dumps({"agent": who, "state": state, "note": note})
        direct = [issue(7, "cw:direct", title="Office: package one", body="**Goal.** One."), issue(8, "cw:direct", title="Package two"), issue(9, "cw:held", title="Later")]
        task = issue(4, "cw:active", title="A task", body=goal)
        neo = held(4, 5) | {"agent": "developer", "note": "building it", "stage": "building"}
        b = self.show([neo], [task, *direct])
        self.assertEqual([b["brief"][k] for k in ("title", "about", "why", "none", "n")], ["A task", "A plain page, see this.", "The founder sees it.", False, 4])
        self.assertEqual(([(p["call"], p["state"], p["part"]) for p in b["brief"]["people"]], b["brief"]["free"]), ([("ACE", "waiting", "Waiting for NEO"), ("NEO", "working", "building it")], ["ECHO", "ORION", "LUNA", "NOVA", "GHOST", "PULSE"]))
        self.assertEqual([(g["what"], [i["n"] for i in g["tasks"]]) for g in b["roadmap"]], [("Next", [7, 8]), ("On hold", [9])])
        # work beside the queue: the change names its package; then the package ends and stands in the history with everybody who left a record
        pull = lambda **k: [(20, "office/one", {"head": {"ref": "office/one", "sha": SHA}, "body": "Objective: #7\n\nWhat it does in one line, long enough.", **k})]
        work = [(20, 3, me, rec("qa-engineer", "reviewing", "reading")), (7, 9, me, rec("project-lead", "waiting", "for ECHO"))]
        b = self.show([lock(at=ago(600))], direct, pull(), work)["brief"]
        self.assertEqual((b["n"], b["title"], b["about"], [(p["call"], p["part"]) for p in b["people"]]), (7, "Package one", "One.", [("ACE", "for ECHO"), ("ECHO", "reading")]))
        over = [issue(7, "cw:direct", title="Office: package one", body="**Goal.** One.", state="closed", closed_at=ago(1)), *direct[1:]]
        m = self.show([lock(at=ago(600))], over, pull(state="closed", merged_at=ago(1)), work)
        self.assertEqual([(e["n"], e["what"], e["why"], e["who"], [p["n"] for p in e["pulls"]]) for e in m["history"]], [(7, "Package one", "One.", ["ACE", "ECHO"], [20])])
        self.assertEqual((m["brief"]["none"], m["brief"]["title"], m["brief"]["last"]["n"], m["roadmap"][0]["tasks"][0]["n"]), (True, "No eligible assignment is queued", 7, 8))
        self.assertIn("1 task is on hold", m["brief"]["why"])
        # who works on something else has no part in the objective: named apart, with the number (ECHO, #200)
        far = [(20, 3, me, rec("qa-engineer", "reviewing", "reading")), (8, 4, me, rec("project-lead", "working", "the next package")), (20, 5, me, rec("developer", "done", "built"))]
        b = self.show([lock(at=ago(600))], direct, pull(), far)["brief"]
        rows = lambda k: [(p["call"], p["n"], p["part"], p["state"]) for p in b[k]]
        self.assertEqual((b["n"], rows("people"), rows("others")), (7, [("NEO", 20, "no assignment recorded; ended without proof", "available"), ("ECHO", 20, "reading", "reviewing")], [("ACE", 8, "the next package", "working")]))
        b = self.show([neo], [task, *direct], pull(), far)["brief"]  # ACE's own record is newer than the holder's: at work beside the task, not waiting (#221 point 3)
        self.assertEqual((b["n"], rows("people"), rows("others")), (4, [("NEO", 4, "building it", "working")], [("ACE", 8, "the next package", "working"), ("ECHO", 20, "reading", "reviewing")]))
        b = self.show([neo], [task, *direct], [(21, "claude/cw-task-4", {})], [(21, 3, me, rec("qa-engineer", "testing", "tests")), (7, 3, me, rec("security-cost-auditor", "reviewing", "one")), (8, 3, me, rec("security-cost-auditor", "waiting", "two"))])["brief"]
        self.assertEqual((rows("people")[2:], sorted(rows("others"))), ([("ECHO", 21, "tests", "testing")], [("GHOST", 7, "one", "reviewing"), ("GHOST", 8, "two", "waiting")]))  # the task's own branch is its work; several works of one person all stand there
        b = self.show([neo], [task, *direct], pull(), far, read=16)["brief"]  # an old reading: nobody's part is certain any more
        self.assertEqual({(p["call"], p["state"]) for p in b["people"] + b["others"]}, {(n, "unverified") for n in O.TEAM.values()})
        # the queue's own state gives nobody a part: only a record or a task's text does (#221 point 3; before, ACE answered for the queue)
        for todo, want in [([issue(1, "cw:queued")], []), ([issue(1, "cw:blocked")], [("NEO", "blocked", "waits for a decision")]),
                           ([issue(k, "cw:review") for k in range(1, O.LIM["open_reviews"] + 1)], [("NEO", "waiting", "Waiting for you (the founder)")]), ([issue(1, "cw:active")], [("NEO", "waiting", "Waiting for ACE")])]:
            b = self.show([lock(at=ago(90))], todo)["brief"]
            self.assertEqual([(p["call"], p["state"], p["part"]) for p in b["people"] + b["others"]], want)
        b = self.show([{**lock(claims=[ago(9)] * O.LIM["runs"][0][1]), "at": ago(1)}], [issue(1, "cw:queued")])["brief"]
        self.assertEqual((b["people"][0]["state"], "runs in" in b["people"][0]["part"]), ("quota", True))
        both = [issue(7, "cw:direct", "cw:held", title="Parked"), issue(8, "cw:direct", title="Open one")]
        self.assertEqual([(g["what"], [i["n"] for i in g["tasks"]]) for g in self.show([lock()], both)["roadmap"]], [("Next", [8]), ("On hold", [7])])
        # nothing under way: the reason is the true one
        full = {"claims": [ago(9)] * O.LIM["runs"][0][1]}
        for state, todo, sure, title, n in [(lock(**full), [issue(1, "cw:queued")], False, "The office's share of runs is used", 0), (lock(kicks={"1": {"n": 2, "at": ago(3)}}), [issue(1, "cw:go")], False, "t", 1), (lock(), [issue(1, "cw:blocked")], False, "Awaiting your decision", 0),
                                      (lock(), [issue(1, "cw:queued")], False, "The next assignment is starting", 0), (lock(), [issue(1, "cw:review")], False, "Awaiting your decision", 0), (lock(), [], False, "No eligible assignment is queued", 0)]:
            b = self.show([{**state, "at": ago(1)}], todo, sure=sure)["brief"]
            self.assertEqual((b["title"], b["n"]), (title, n))
        # old or missing records are unknown in the briefing too, never resting
        b = self.show([lock(at=ago(600))], direct, pull(), [(20, 45, me, rec("developer", "working", "x"))])["brief"]
        self.assertEqual([(p["call"], p["state"]) for p in b["people"]], [("NEO", "unverified")])
        b = self.show([lock(at=ago(600))], direct, pull())["brief"]
        self.assertEqual((b["n"], b["people"], "ACE" in b["free"]), (0, [], True))  # a pull request nobody is on gives ACE no part, and is not the objective (#227 point 2)

    def test_work_history(self):
        me = O.FOUNDER
        done = lambda n, at, **k: issue(n, "cw:done", state="closed", closed_at=at, title="Task %d" % n, body="**Goal.** For %d." % n, **k)
        at = lambda *d: dt.datetime(*d, tzinfo=dt.timezone.utc).isoformat()
        # Singapore is 8 hours ahead: 16:30 UTC on Sunday is Monday there, and on 30 November it is December
        raw = {"issues": [done(1, at(2026, 12, 23, 3)), done(2, at(2026, 12, 20, 16, 30)), done(3, at(2026, 12, 20, 15, 30)), done(4, at(2026, 11, 30, 16, 30)), done(5, at(2026, 11, 30, 15, 30)), done(6, at(2025, 12, 23, 3))]}
        got = self.js("const h=B.history(B.slim({lock:[],pulls:[],comments:[],runs:[],issues:d.issues},d.cfg));return B.SPANS.map(s=>B.periods(h,s).map(g=>[g.title,g.entries.map(e=>e.n)]))", **raw)
        self.assertEqual(got, [[["23 December 2026", [1]], ["21 December 2026", [2]], ["20 December 2026", [3]], ["1 December 2026", [4]], ["30 November 2026", [5]], ["23 December 2025", [6]]],
                               [["Week of 21 December 2026", [1, 2]], ["Week of 14 December 2026", [3]], ["Week of 30 November 2026", [4, 5]], ["Week of 22 December 2025", [6]]],
                               [["December 2026", [1, 2, 3, 4]], ["November 2026", [5]], ["December 2025", [6]]]])
        # who: only from records. The ledger adds what the newest records no longer say, and never replaces them
        old = {"n": 4, "what": "Old words", "why": "Old", "who": ["LUNA", "ACE"], "at": ago(90), "url": "https://github.com/i/4", "pulls": []}
        m = self.show([lock(), held(4, 50) | {"agent": "developer"}], [done(4, ago(40))], [(9, "claude/cw-task-4", {"state": "closed", "merged_at": ago(41)})], [(9, 45, me, "CW-QA PASS " + SHA), (4, 44, me, "CW-REPORT NOVA\nx"), (4, 43, "stranger", "CW-REPORT GHOST")], older=[old, {**old, "n": 3, "what": "Older"}])
        e = {x["n"]: x for x in m["history"]}
        self.assertEqual((e[4]["what"], e[4]["why"], e[4]["who"], e[4]["pulls"][0]["n"], e[3]["what"]), ("Task 4", "For 4.", ["ACE", "NEO", "ECHO", "LUNA", "NOVA"], 9, "Older"))
        # what the newest records no longer say comes from the ledger; a text that names no purpose is not passed off as one
        gone = {**old, "n": 5, "why": "From the ledger"}
        e = {x["n"]: x for x in self.show([lock()], [{**done(5, ago(40)), "body": ""}, {**done(6, ago(39)), "body": "Goal: Written plainly."}], [(30, "office/x", {"state": "closed", "merged_at": ago(9), "head": {"ref": "office/x", "sha": SHA}, "body": "Details: docs/a.md and some more words.\n\nRecords the fifth trial and what came of it."})], older=[gone])["history"]}
        self.assertEqual([(e[n]["why"], e[n]["about"]) for n in (5, 6, 30)], [("From the ledger", ""), ("Written plainly.", ""), ("", "Records the fifth trial and what came of it.")])
        self.assertEqual(self.js("return [null,{},{entries:5},{entries:[null,{n:1},{...d.old,who:['X']},{...d.old,at:'x'},{...d.old,pulls:[{}]},d.old]}].map(x=>B.ledger(x).length)", old=old), [0, 0, 0, 1])

    def test_the_ledger_is_made_from_every_page_or_not_at_all(self):
        code = """const make=require(process.argv[1]),asked=[],me={login:'%s'},task=n=>({number:n,title:'T'+n,body:'**Goal.** G',user:me,state:'closed',closed_at:'2026-12-01T00:00:00Z',html_url:'https://github.com/i/'+n,labels:[{name:'cw:task'},{name:'cw:done'}]});
          const get=bad=>async a=>{asked.push(a);const page=+/&page=(\\d+)/.exec(a)[1];if(a.startsWith('issues?')){if(bad&&page===2)throw new Error('x');return Array.from({length:page===1?100:5},(_,k)=>task(page*1000+k))}return []};
          (async()=>{const l=await make(get(false),0);let failed=false;try{await make(get(true),0)}catch{failed=true}console.log(JSON.stringify([l.entries.length,failed,asked.length]))})()""" % O.FOUNDER
        r = subprocess.run(["node", "-e", code, str(self.ROOT.parent / "ledger.js")], text=True, capture_output=True)
        self.assertEqual((r.stdout.strip(), r.stderr), ("[105,true,8]", ""))  # pages asked for: the whole ledger, then until the second page of tasks failed

    def test_a_refused_ledger_writes_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            for f in ("ledger.js", "office.json", "board/model.js"):
                (Path(d) / f).parent.mkdir(exist_ok=True)
                shutil.copy(self.ROOT.parent / f, Path(d) / f)
            for answer, code in [("{ok:false,status:403,json:async()=>[]}", 1), ("{ok:true,json:async()=>({message:'x'})}", 1), ("{ok:true,json:async()=>[]}", 0)]:
                (Path(d) / "answer.js").write_text("globalThis.fetch=async()=>(%s)" % answer)
                r = subprocess.run(["node", "-r", d + "/answer.js", d + "/ledger.js"], capture_output=True, text=True)
                self.assertEqual((r.returncode, (Path(d) / "board/ledger.json").exists()), (code, not code), r.stderr)

    def test_the_briefing_on_the_page(self):
        """Each part under its own work, each state said once; the panel says that it is not part of a replay; entries say what is not recorded."""
        r = self.page("""const say=(n,agent,state,note)=>({user:by,created_at:z(3),updated_at:z(3),html_url:'https://github.com/c/'+n,issue_url:'https://api.github.com/x/issues/'+n,body:'OFFICE-WORK '+JSON.stringify({agent,state,note})});
          hub.comments=[say(4,'qa-engineer','reviewing','reads'),say(8,'security-cost-auditor','waiting','for a commit')];
          hub.lock=()=>[claim(z(5)),claim(z(6),{note:'earlier'}),claim(z(7),{note:'first'})];
          hub.issues=[task,{...task,number:8,title:'Other',html_url:'https://github.com/i/8',labels:[{name:'cw:task'},{name:'cw:direct'}]},{...task,number:3,title:'Old',state:'closed',closed_at:z(90),labels:[{name:'cw:task'},{name:'cw:done'}]}];hub.pulls=[{number:30,title:'Change',html_url:'https://github.com/p/30',head:{ref:'office/x',sha:'a'.repeat(40)},state:'closed',draft:false,created_at:z(95),merged_at:z(91),user:by,body:'Records what came of the fifth trial.'}];
          const p=open(d.now,github);await p.settle();const li=p.ids.parts.kids.map(x=>x.textContent),links=p.ids.parts.all('a').map(a=>[a.textContent,a.href]),past=p.text('history');
          p.ids.tags.kids.find(b=>b.value==='see-qa-engineer').onclick();const a=p.text('person');p.ids.moment.value='1';p.ids.moment.oninput();const b=p.text('person');p.ids.live.onclick();const c=p.text('person');
          hub.fail=()=>'down';await p.pass(7);return [li,links,past,[a,b,c].map(x=>x.includes('As of now, not of the replay.')),p.ids.parts.kids.map(x=>x.textContent)]""")
        self.assertEqual(r[0], ["ACEwaiting for NEO (#4) 22 Dec, 7:55 PM", "NEOwaiting for ECHO (#4) 22 Dec, 7:55 PM", "ECHOreviewing: reads (#4) 22 Dec, 7:57 PM", "Beside it:", "GHOSTwaiting: for a commit (#8) 22 Dec, 7:57 PM", "ORION, LUNA, NOVA and PULSE are available: no assignment recorded."])
        self.assertEqual(r[1], [["#4", "https://github.com/i/4"]] * 3 + [["#8", "https://github.com/i/8"]])
        self.assertIn("What for: not recorded.", r[2])
        self.assertIn("Its text begins: “Records what came of the fifth trial.”", r[2])
        self.assertIn("Who: not recorded", r[2])
        self.assertEqual(r[3], [False, True, False])
        self.assertTrue(all(x.count("unknown") == 1 for x in r[4] if not x.startswith("Beside")) and "ORIONunknown: the last reading failed: GitHub could not be reached" in "|".join(r[4]), r[4])

    def test_singapore_time_everywhere_and_long_words_break(self):
        for f in ("model.js", "page.js", "scene.js"):
            code = (self.ROOT / f).read_text()
            self.assertNotRegex(code, r"\.get(Hours|Minutes|Day|Date|Month)\(")
            for x in re.findall(r"toLocale\w*\([^)]*\)|DateTimeFormat\([^)]*\)", code):
                self.assertRegex(x, "timeZone|SGT")
        self.assertIn("+ 8 * 3600000)", (self.ROOT / "scene.js").read_text().split("const d = new Date(")[1].split("\n")[0])  # the clock on the wall
        css = (self.ROOT / "board.css").read_text()
        for part in ("#needs {", "main > section, main > details:not(#needs) {", "#person {"):
            self.assertIn("overflow-wrap: anywhere", css.split(part, 1)[1].split("}")[0])

    def test_the_ledger_on_the_page(self):
        entry = {"n": 3, "what": "<b>Old</b>", "why": "Reason", "who": ["NEO"], "at": ago(60 * 24 * 60), "url": "https://github.com/i/3", "pulls": [{"n": 5, "url": "javascript:alert(1)", "sha": "abc"}]}
        r = self.page("""const look=async kept=>{const p=open(d.now,github,kept);await p.settle();const h=p.ids.history,f=h.all('details').find(x=>x.id==='proof-3');const out=[p.text('ledger'),p.text('history'),h.all('a').map(a=>a.href),api(p).length];
            if(f){f.open=true;await p.pass(7);out.push(p.ids.history.all('details')[0]!==f&&p.ids.history.all('details')[0].open===true)}return out};return [await look({ledger:{entries:[%s]}}),await look({})]""" % json.dumps(entry))
        self.assertEqual((r[0][0], r[0][2:], re.search(r"^1 [\w ]+|<b>Old</b>.*ReasonNEOEvidence", r[0][1]) is not None), ("", [["https://github.com/i/3"], 5, True], True))  # what was unfolded stays so
        self.assertEqual((r[1][0], r[1][1]), ("Older entries could not be read; only recent ones are shown.", "Nothing is recorded yet."))

    def test_the_approved_layout(self):
        html = (self.ROOT / "index.html").read_text()
        order = [html.index('id="%s"' % x) for x in ("needs", "stage", "person", "replay", "now", "speak", "roadmap", "legend", "work")]
        self.assertEqual(order, sorted(order))
        self.assertLess(html.index("</details></details>"), html.index('<section id="work">'))  # Work History stands after the guide, directly before the footer (#221 point 10)
        self.assertRegex(html, r'(?s)<section id="work">(?:(?!<section|<details).)*?</section>\s*<footer>')
        for folded in ('<details id="roadmap">', '<details id="legend" open>', '<details id="needs">'):  # as in the founder's picture
            self.assertIn(folded, html)
        self.assertNotRegex(html, r"(?i)virtual office|operational|tap any|id=\"team\"")
        r = self.page("""hub.issues=[{...task,number:9,title:'Pay',labels:[{name:'cw:task'},{name:'cw:blocked'}]},task];const p=open(d.now,github);await p.settle();const P=p.ids.person,out=[[P.hidden,p.ids.room.className]];
          p.ids.tags.kids.find(b=>b.value==='see-qa-engineer').onclick();out.push([P.hidden,p.ids.room.className,p.ids.who.value]);await p.pass(7);out.push([P.hidden]);p.listeners.keydown({key:'Escape'});out.push([P.hidden,p.ids.room.className,p.focus().value]);
          p.ids.who.value='operations';p.ids.who.onchange();out.push([P.hidden]);p.ids.tags.kids.at(-1).onclick();out.push(p.focus().textContent,p.ids.needs.open,p.text('attention').includes('ACE then replaces it'));return out""")
        self.assertEqual(r, [[True, ""], [False, "open", "qa-engineer"], [False], [True, "", "see-qa-engineer"], [True], "Open on GitHub", True, True])

    def test_a_picked_person_comes_into_view_on_a_narrow_screen(self):
        r = self.page("""const p=open(d.now,github,{narrow:true});await p.settle();const P=p.ids.person,seen=()=>[p.scrolled.filter(x=>x===P).length,p.focus()===P];
          const out=[seen()];await p.pass(13);out.push(seen());p.ids.who.value='operations';p.ids.who.onchange();out.push(seen());
          p.ids.tags.kids.find(x=>x.value==='see-qa-engineer').onclick();out.push(seen(),P.all('h2')[0].textContent);await p.pass(13);out.push(seen());
          p.ids.tags.kids.find(x=>x.value==='see-developer').onclick();out.push(seen());
          const w=open(d.now,github,{});await w.settle();w.ids.tags.kids[0].onclick();return [...out,w.scrolled.length,w.focus()===w.ids.person]""")
        self.assertEqual(r, [[0, False], [0, False], [0, False], [1, True], "ECHO", [1, True], [2, True], 0, False])
        self.assertRegex((self.ROOT / "index.html").read_text(), r'<section id="person"[^>]* tabindex="-1"')

    def test_only_a_changed_state_is_read_out(self):
        live = re.findall(r'id="([\w-]+)"[^>]* aria-live="(?:polite|assertive)"', (self.ROOT / "index.html").read_text())
        r = self.page("""hub.lock=()=>[claim(z(1))];const p=open(d.now,github);await p.settle();const ids=d.cfg.live,was=()=>ids.map(i=>p.ids[i].kids);
          let last=was(),banner=p.text('banner');const said=[],note=()=>{was().forEach((k,n)=>{if(k!==last[n])said.push(p.text(ids[n]))});last=was()};
          await p.pass(13,note);const quiet=said.length,aged=p.text('banner')!==banner;await p.pass(30,note);return [quiet,aged,said]""".replace("d.cfg.live", json.dumps([i for i in live if i != "long"])))
        self.assertEqual(r, [0, True, ["Working, not confirmed lately"]])

    def test_a_persons_label_starts_with_the_name(self):
        r = self.page("""const p=open(d.now,github);await p.settle();return p.ids.tags.kids.filter(b=>b.value!=='see-you').map(b=>b.getAttribute('aria-label'))""")
        roles = {key: role for key, _, role in self.js("return B.TEAM")}
        self.assertEqual([x.rsplit(": ", 1)[0] for x in r], ["%s, %s" % (call, roles[key]) for key, call in O.TEAM.items()])

    def test_after_a_failed_reading_nothing_is_taken_for_known(self):
        r = self.page("""hub.issues=[];hub.lock=now=>[claim(new Date(now).toISOString(),{state:'free',issue:undefined,run:undefined})];const p=open(d.now,github);await p.settle();
          const you=()=>p.ids.tags.kids.at(-1).textContent,out=[you()];hub.fail=()=>'down';await p.pass(7);out.push(you());await p.pass(20);out.push(you());hub.fail=null;await p.pass(7);return [...out,you()]""")
        self.assertEqual(r, ["Younothing waits", "Youunknown", "Youunknown", "Younothing waits"])
        # while the next reading is under way the failure stays on show
        r = self.page("""const p=open(d.now,github);await p.settle();hub.fail=()=>'down';await p.pass(7);const during=[];
          hub.fail=u=>{if(u.startsWith('https://raw.')){p.listeners.visibilitychange();during.push(p.state())}return null};await p.pass(7);return [during,p.state()]""")
        self.assertEqual(r, [["unverified", "unverified"], "working"])  # a reading of the claim and a full one, both while it is still failed
        # nobody keeps a state that reads as known, and what waited before the failure is still listed
        r = self.page("""hub.issues=[{...task,number:9,body:'**Lead:** LUNA',labels:[{name:'cw:task'},{name:'cw:blocked'}]},task];hub.lock=()=>[claim(z(61)),claim(z(70),{agent:'qa-engineer',issue:9,run:'q'})];const p=open(d.now,github);await p.settle();
          const states=()=>p.ids.tags.kids.filter(b=>b.value!=='see-you').map(b=>b.className.split(' ')[1]),a=states(),n=p.text('attention');hub.fail=()=>'down';await p.pass(7);
          return [a.includes('available')&&a.includes('blocked'),[...new Set(states())],n.includes('is blocked'),p.text('attention')===n]""")
        self.assertEqual(r, [True, ["unverified"], True, True])

    def test_back_to_live_nobody_walks(self):
        r = self.page("""hub.lock=()=>[claim(z(5))];const p=open(d.now,github);await p.settle();p.ids.moment.value='0';p.ids.moment.oninput();
          hub.lock=now=>[claim(new Date(now-60000).toISOString(),{agent:'qa-engineer',stage:'checking'}),claim(z(5))];await p.pass(7);p.ids.live.onclick();
          return [Object.values(p.where()).filter(w=>w[2].includes('walk')).length,p.frames.length,p.where()['qa-engineer'][3]]""")
        self.assertEqual(r, [0, 0, "ECHOreviewing"])
        # a day passes with a replay in between: the records are the same, so everybody is where they were
        r = self.page("""hub.issues=[5,6,7].map(n=>({...task,number:n,labels:[{name:'cw:task'},{name:'cw:review'}]}));hub.lock=()=>[claim(z(3),{state:'free',agent:'project-lead',note:'#4 review'}),claim(z(20))];
          const p=open(d.now,github);await p.settle();await p.seconds(20);const at=()=>JSON.stringify(Object.values(p.where()).map(w=>w.slice(0,2))),a=at();
          await p.pass(1500);p.ids.moment.value='0';p.ids.moment.oninput();const moved=at()!==a;p.ids.live.onclick();const back=[at()===a,Object.values(p.where()).filter(w=>w[2].includes('walk')).length];await p.pass(7);return [moved,...back,at()===a,p.frames.length]""")
        self.assertEqual(r, [True, True, 0, True, 0])

    def test_hostile_text_stays_text(self):
        r = self.page("""const bad='<img src=x onerror=alert(1)>';hub.issues=[{...task,title:bad,html_url:'javascript:alert(1)',labels:[{name:'cw:task'},{name:'cw:review'}]},{...task,number:5,title:bad,html_url:'https://github.com.evil.com/x',labels:[{name:'cw:task'},{name:'cw:queued'}]}];
          hub.lock=()=>[{...claim(z(5),{state:'free',note:bad}),html_url:'https://evil.com'}];const p=open(d.now,github);await p.settle();
          return [Object.values(p.ids).flatMap(n=>n.all('a')).map(a=>a.href).filter(h=>h&&!h.startsWith('https://github.com/')),Object.values(p.ids).flatMap(n=>[...n.all('img'),...n.all('script')]).length,p.text('attention').includes(bad),p.text('plan').includes(bad)]""")
        self.assertEqual(r, [[], 0, True, True])

    def test_talking_from_the_page(self):
        """Every name leads to its own permanent conversation, the meeting to the boardroom, also when GitHub cannot be read."""
        r = self.page("""const p=open(d.now,()=>'down');await p.settle();for(const k of KEYS){p.ids.who.value=k;p.ids.who.onchange();p.ids.talk.onclick();}p.ids.meet.onclick();return [p.opened,p.ids.code.href]""".replace("KEYS", json.dumps(list(O.TEAM))))
        places = [x[0] for x in r[0]]
        self.assertEqual([x[1:] for x in r[0]], [["_blank", "noopener,noreferrer"]] * 9)
        self.assertEqual(places, ["https://claude.ai/code/" + self.chats()[k] for k in [*O.TEAM, "boardroom"]])
        self.assertEqual(len(set(places)), 9)
        for x in places:
            self.assertRegex(x, r"^https://claude\.ai/code/session_\w{20,40}$")  # nothing travels along
        self.assertTrue(urllib.parse.parse_qs(urllib.parse.urlsplit(r[1]).query)["prompt"][0].startswith("PULSE, How is the work going"))  # the way out when a conversation was removed

BOARD_BODY = "**Goal.** g\n\n**Lead:** NEO\n1. ECHO and GHOST pass the exact commit."


class Status(unittest.TestCase):
    """#221 point 3: the one rule for what an employee does, on constructed records (cases 1 to 44 of docs/backlog/OFFICE_A4_DESIGN.md) and on real ones (#204, #218)."""
    ROOT = Dashboard.ROOT
    js = Dashboard.js

    # q: a claim record; free: a released one; w: work beside the queue; say: a comment. Times are minutes before NOW.
    def q(self, agent, m, stage=None, n=218, note="x", **k):
        return {"state": "held", "issue": n, "run": "r1", "agent": agent, "note": note, "at": ago(m), "claims": [], "attempts": {str(n): 1}, "kicks": {}, **({"stage": stage} if stage else {}), **k}

    def free(self, m, note="#1 review", **k):
        return {"state": "free", "agent": "project-lead", "note": note, "at": ago(m), "claims": [], "attempts": {}, "kicks": {}, **k}

    def task(self, n, label, body=BOARD_BODY, **k):
        return {"number": n, "title": "Task %d" % n, "state": "open", "body": body, "labels": [{"name": "cw:task"}, {"name": "cw:" + label}], **k}

    def w(self, n, m, agent, state, note="x"):
        return (n, m, "OFFICE-WORK " + json.dumps({"agent": agent, "state": state, "note": note}))

    def pr(self, n, ref, **k):
        return (n, ref, k)

    def read(self, lock=None, issues=(), pulls=(), comments=(), read=0, sure=False, trouble=""):
        z = lambda t: t.replace("+00:00", "Z")
        raw = {"lock": [{"html_url": "https://github.com/lock/%d" % k, "commit": {"message": s if isinstance(s, str) else json.dumps(s)}} for k, s in enumerate([self.free(600)] if lock is None else lock)],
               "issues": [{"html_url": "https://github.com/i/%d" % i["number"], "closed_at": None, "user": {"login": O.FOUNDER}, **i} for i in issues],
               "pulls": [{"number": n, "title": "p", "html_url": "https://github.com/p/%d" % n, "head": {"ref": ref, "sha": k.get("sha", SHA)}, "state": k.get("state", "open"), "draft": False, "created_at": z(ago(50)), "merged_at": k.get("merged"), "user": {"login": O.FOUNDER}} for n, ref, k in pulls],
               "comments": [{"created_at": z(ago(m)), "updated_at": z(ago(m)), "html_url": "https://github.com/c/%d-%d" % (n, k), "issue_url": "https://api.github.com/x/issues/%d" % n, "user": {"login": O.FOUNDER}, "body": body} for k, (n, m, body) in enumerate(comments)], "runs": []}
        m = self.js("return B.model(B.slim(d.raw,d.cfg),d.cfg,d.now,d.now-d.read*60000,d.sure,d.trouble)", raw=raw, read=read, sure=sure, trouble=trouble)
        traced(self, m["team"], raw)
        return {a["call"]: a for a in m["team"]}

    def states(self, t, *who):
        return {x: t[x]["state"] for x in who or t}

    def everybody(self, state, t):
        self.assertEqual({a["state"] for a in t.values()}, {state}, {k: a["why"] for k, a in t.items()})

    def age(self, a):
        return round((NOW - dt.datetime.fromisoformat(a["at"].replace("Z", "+00:00"))).total_seconds() / 60)

    def test_design_cases_1_to_15(self):
        t218, neo = [self.task(218, "active")], self.q("developer", 5, "building", note="building it")
        pull, office = [self.pr(220, "claude/cw-task-218")], [self.pr(196, "office/x")]
        w, st = self.w, self.states
        self.assertEqual(st(self.read(pulls=office, comments=[w(196, 5, "developer", "working")]), "NEO"), {"NEO": "working"})  # 1
        self.assertEqual(st(self.read([self.q("developer", 35, "building")], t218), "NEO"), {"NEO": "unverified"})  # 2
        self.assertEqual(st(self.read(pulls=office, comments=[w(196, 40, "developer", "working")]), "NEO"), {"NEO": "unverified"})  # 3
        t = self.read(comments=[(9, 1 + k / 100, "CW-NOTE x") for k in range(100)])  # 4
        self.assertEqual((t["NEO"]["state"], [k for k, a in t.items() if a["state"] == "available"]), ("unverified", []))
        for lock in (None, [self.free(299), self.q("qa-engineer", 300, n=215)]):  # 5, 6
            t = self.read(lock, pulls=office, comments=[w(196, 3, "qa-engineer", "testing", "mutations")])
            self.assertEqual((t["ECHO"]["state"], self.age(t["ECHO"]), t["ECHO"]["why"]), ("testing", 3, "mutations"))
        t = self.read([self.q("qa-engineer", 3, "testing")], t218, comments=[w(218, 30, "qa-engineer", "done")])  # 7
        self.assertEqual((t["ECHO"]["state"], self.age(t["ECHO"]), t["ECHO"]["n"]), ("testing", 3, 218))
        self.assertEqual(st(self.read(pulls=office, comments=[w(196, 31, "qa-engineer", "testing")]), "ECHO"), {"ECHO": "unverified"})  # 8
        for lock, pulls, whom in [([neo], [], "NEO"), ([self.q("project-lead", 4, "planning")], pull, "ACE")]:  # 9, 10
            t = self.read(lock, t218, pulls)
            self.assertEqual([(t[x]["state"], t[x]["why"], t[x]["n"], t[x]["planned"]) for x in ("ECHO", "GHOST")], [("waiting", "Waiting for " + whom, 218, True)] * 2)
        t = self.read([self.q("project-lead", 2), self.q("qa-engineer", 6, "checking")], t218, pull, [(220, 4, "CW-QA PASS " + SHA)])  # 11
        self.assertEqual((st(t, "ECHO", "GHOST"), t["ECHO"]["url"]), ({"ECHO": "completed", "GHOST": "waiting"}, "https://github.com/c/220-0"))
        t = self.read(pulls=office, comments=[w(196, 5, "developer", "working"), w(196, 5, "qa-engineer", "waiting", "for NEO's commit")])  # 12
        self.assertEqual(st(t, "ECHO", "NEO"), {"ECHO": "waiting", "NEO": "working"})
        t = self.read([self.q("developer", 5, "building", attempts={"218": 2}, assigned={"218": {"since": ago(50), "runs": ["r0", "r1"]}}), self.free(20, "#218 blocked"), self.q("qa-engineer", 40, "checking", run="r0")], t218, pull, [(220, 35, "CW-QA FAIL " + SHA)])  # 13
        self.assertEqual(st(t, "ECHO", "NEO"), {"ECHO": "waiting", "NEO": "working"})
        t = self.read([neo], t218, comments=[w(196, 40, "developer", "done", "old work")])  # 14
        self.assertEqual((t["NEO"]["state"], t["NEO"]["n"], t["NEO"]["also"]), ("working", 218, []))
        done = {"task": 215, "by": "developer", "link": "https://github.com/p/215", "result": "done"}
        t = self.read([self.q("project-lead", 2, note="claimed"), self.free(30, "#215 done", completion=done)], t218)  # 15
        self.assertEqual((st(t, "NEO", "ACE"), t["NEO"]["n"]), ({"NEO": "waiting", "ACE": "working"}, 218))

    def test_design_cases_16_to_30(self):
        t218, pull = [self.task(218, "active")], [self.pr(220, "claude/cw-task-218")]
        st = self.states
        for who, stage, state in [("developer", "building", "working"), ("developer", "testing", "testing"), ("qa-engineer", "checking", "reviewing")]:  # 16-18
            t = self.read([self.q(who, 5, stage)], t218)
            self.assertEqual((t[O.TEAM[who]]["state"], t["ACE"]["state"], t["ACE"]["why"]), (state, "waiting", "Waiting for " + O.TEAM[who]))
        for m in (5, 25 * 60):  # 19, 20
            self.everybody("available", self.read([self.free(m)]))
        done = {"task": 218, "by": "developer", "link": "https://github.com/p/220", "result": "done"}
        t = self.read([self.free(10, "#218 done", completion=done)], [self.task(218, "done", state="closed")])  # 21
        self.assertEqual((t["NEO"]["state"], t["NEO"]["url"]), ("completed", "https://github.com/p/220"))
        t = self.read([self.free(5, "#218 done"), self.q("operations", 20)], [self.task(218, "review")], comments=[(218, 15, "CW-REPORT PULSE queue: 4")])  # 22
        self.assertEqual((t["PULSE"]["state"], t["PULSE"]["url"]), ("completed", "https://github.com/c/218-0"))
        t = self.read(pulls=[self.pr(196, "office/x")], comments=[self.w(196, 5, "qa-engineer", "done")])  # 23
        self.assertEqual((t["ECHO"]["state"], t["ECHO"]["why"]), ("available", "no assignment recorded; ended without proof"))
        t = self.read([self.free(5, "#218 blocked"), self.q("project-lead", 6), self.q("qa-engineer", 8, "checking"), self.q("developer", 20, "building")], [self.task(218, "blocked")])  # 24
        self.assertEqual([k for k, a in t.items() if a["state"] == "blocked"], ["NEO"])
        self.assertEqual(t["NEO"]["next"], "you (the founder) decide")
        t = self.read([self.free(2, "restart #218: no sign of life for 61 min", attempts={"218": 1}), self.q("developer", 63, "building")], [self.task(218, "go")])  # 25
        self.assertEqual(st(t, "ACE", "NEO"), {"ACE": "recovering", "NEO": "recovering"})
        for m, state in [(61, "stalled"), (45, "unverified")]:  # 26, 27
            self.assertEqual(st(self.read([self.q("developer", m, "building")], t218), "NEO"), {"NEO": state})
        t = self.read([self.q("qa-engineer", 2, "checking"), self.q("developer", 5, "building")], t218, pull)  # 28
        self.assertEqual((st(t, "ECHO", "NEO", "GHOST"), t["NEO"]["why"]), ({"ECHO": "reviewing", "NEO": "waiting", "GHOST": "waiting"}, "Waiting for ECHO"))
        t = self.read([self.q("developer", 2, "building"), self.q("qa-engineer", 6, "checking")], t218, pull, [(220, 4, "CW-QA FAIL " + SHA)])  # 29
        self.assertEqual((st(t, "NEO", "ECHO"), t["ECHO"]["why"]), ({"NEO": "working", "ECHO": "waiting"}, "Waiting for NEO"))
        t = self.read([self.q("developer", 5, "building")], t218, [self.pr(196, "office/x")], [self.w(196, 4, "security-cost-auditor", "reviewing")])  # 30
        self.assertEqual((st(t, "NEO", "GHOST"), t["NEO"]["n"], t["GHOST"]["n"]), ({"NEO": "working", "GHOST": "reviewing"}, 218, 196))

    def test_design_cases_31_to_44(self):
        t218, neo, office = [self.task(218, "active")], self.q("developer", 5, "building"), [self.pr(196, "office/x")]
        st, w = self.states, self.w
        self.everybody("unverified", self.read([neo], t218, read=8))  # 31
        self.everybody("unverified", self.read([], t218))  # 32
        self.everybody("unverified", self.read([neo], [self.task(218, "review", state="closed")], sure=True))  # 33
        t = self.read([neo], t218, comments=[w(218, 2, "developer", "done")])  # 34
        self.assertEqual((t["NEO"]["state"], t["NEO"]["planned"]), ("waiting", True))
        self.everybody("unverified", self.read([self.q("developer", -3, "building")], t218))  # 35
        self.assertEqual(st(self.read(pulls=office, comments=[w(196, -9, "developer", "working")]), "NEO"), {"NEO": "unverified"})  # 36
        self.assertEqual(st(self.read([self.free(5), self.q("operations", 20)], comments=[(218, -9, "CW-REPORT PULSE done")]), "PULSE"), {"PULSE": "unverified"})  # 37
        t = self.read(pulls=office, comments=[w(196, 2, "developer", "done"), w(196, 9, "developer", "working")])  # 38
        self.assertEqual((t["NEO"]["state"], "without proof" in t["NEO"]["why"]), ("available", True))
        lock = [self.free(10, "#204 blocked"), self.q("project-lead", 11, "recording", 204), self.q("qa-engineer", 12, "checking", 204), self.q("product-strategist", 28, "planning", 204, note="PULSE comment was refused by guard"), self.q("operations", 29, "planning", 204)]
        t = self.read(lock, [self.task(204, "blocked")], comments=[(204, 27, "CW-REPORT NOVA order")])  # 39, 40
        self.assertEqual((st(t, "PULSE", "ECHO", "NOVA", "NEO"), [k for k, a in t.items() if a["state"] == "blocked"]), ({"PULSE": "available", "ECHO": "available", "NOVA": "completed", "NEO": "blocked"}, ["NEO"]))
        self.everybody("unverified", self.read([neo], t218, trouble="GitHub could not be reached"))  # 41
        self.everybody("unverified", self.read([neo], t218, read=12, trouble="GitHub's hourly limit for this connection is reached"))  # 42
        self.everybody("unverified", self.read([{"state": "busy"}, neo], t218))  # 43
        self.assertEqual(st(self.read([neo], t218), "NEO"), {"NEO": "working"})  # 44

    def test_real_records_of_204(self):
        """#204, 27 December: the claim history, the comments and the task's own words (no Lead line, so ACE answers for it). PULSE's report was refused by a guard and never posted."""
        day = lambda t: (dt.datetime.fromisoformat("2026-12-27T%s+00:00" % t) - NOW).total_seconds() / -60
        now = day("11:46:00")
        at = lambda t: day(t) - now
        lock = [self.free(at("11:45:51"), "#204 blocked")] + [self.q(a, at(t), s, 204, note=x) for t, a, s, x in [
            ("11:45:42", "project-lead", "recording", "Second QA fail; recording task as blocked"), ("11:45:26", "qa-engineer", "checking", "posting second verdict on PR 207"), ("11:41:52", "developer", "building", "two lines corrected and pushed to 207"),
            ("11:33:20", "security-cost-auditor", "planning", "posting GHOST report on #204"), ("11:29:51", "product-strategist", "planning", "NOVA answers order of the four tasks; PULSE comment was refused by guard"),
            ("11:29:13", "operations", "planning", "collecting queue, held tasks, PRs, cw-tests runs"), ("11:28:50", "project-lead", None, "claimed")]]
        comments = [(204, at(t), "CW-REPORT " + x) for t, x in [("11:30:08", "NOVA"), ("11:31:40", "ORION"), ("11:32:35", "LUNA"), ("11:33:27", "GHOST"), ("11:39:46", "DASHBOARD")]] + [
            (207, at("11:41:10"), "CW-QA FAIL 835a3d7b069a9f605593bf5265d0b7bcfa592d2b"), (207, at("11:45:28"), "CW-QA FAIL fef8feb7f6580df2c126ab4ccb1ad3206bb05641"), (204, at("11:45:45"), "CW-RESULT blocked")]
        task = self.task(204, "blocked", body="**Goal.** Prepare the release of the four tasks on hold.\n**Work.** One new document, written by NEO from the reports below.")
        t = self.read(lock, [task], [self.pr(207, "claude/cw-task-204", sha="fef8feb7f6580df2c126ab4ccb1ad3206bb05641")], comments)
        self.assertEqual(self.states(t), {"ACE": "blocked", "NEO": "available", "ECHO": "completed", "ORION": "completed", "LUNA": "completed", "NOVA": "completed", "GHOST": "completed", "PULSE": "available"})
        self.assertIn("ended without proof", t["PULSE"]["why"])

    def test_real_records_of_218_at_14_36_30(self):
        """28 December: ECHO was testing while GHOST had written later. Before, only the newest holder was at work and ECHO showed an old time."""
        now = dt.datetime.fromisoformat("2026-12-28T14:36:30+00:00")
        at = lambda t: (now - dt.datetime.fromisoformat("2026-12-28T%s+00:00" % t)).total_seconds() / 60
        claims = ["2026-12-27T17:42:30+00:00", "2026-12-28T04:19:59+00:00", "2026-12-28T14:03:52+00:00"]
        lock = [self.q(a, at(t), s, note=x, run="824ae086b15a", claims=[ago((now - dt.datetime.fromisoformat(c)).total_seconds() / 60) for c in claims]) for t, a, s, x in [
            ("14:36:24", "security-cost-auditor", "checking", "verdict 6c9f0ab"), ("14:35:37", "security-cost-auditor", "checking", "probing 6c9f0ab"), ("14:33:15", "qa-engineer", "testing", "claim confirmed from the repository; reading tests and probing"),
            ("14:31:04", "developer", "recording", "Commit 6c9f0ab pushed, pull request 220 text updated"), ("14:03:52", "project-lead", None, "claimed")]]
        comments = [(220, at("14:36:27"), "CW-SECURITY PASS 6c9f0abcb1d704c847b4cd296499cd6d5fa91a4c")]
        t = self.read(lock, [self.task(218, "active")], [self.pr(220, "claude/cw-task-218", sha="6c9f0abcb1d704c847b4cd296499cd6d5fa91a4c")], comments)
        self.assertEqual((self.states(t, "ECHO", "GHOST", "NEO", "ACE"), round((NOW - dt.datetime.fromisoformat(t["ECHO"]["at"].replace("Z", "+00:00"))).total_seconds() / 60, 2)),
                         ({"ECHO": "testing", "GHOST": "reviewing", "NEO": "waiting", "ACE": "waiting"}, round(at("14:33:15"), 2)))

    # One test for each rule of #221 point 12: it fails when the rule is taken out.
    def test_rule_2_each_employees_own_newest_record(self):
        t = self.read([self.q("security-cost-auditor", 1, "checking"), self.q("qa-engineer", 3, "testing")], [self.task(218, "active")])
        self.assertEqual(self.states(t, "ECHO", "GHOST"), {"ECHO": "testing", "GHOST": "reviewing"})
        t = self.read([self.q("developer", 5, "building"), self.q("qa-engineer", 9, "testing", run="r0")], [self.task(218, "active")])  # an earlier attempt is past work
        self.assertEqual(t["ECHO"]["state"], "waiting")

    def test_rule_3a_nothing_is_said_without_sound_sources(self):
        lock, task = [self.q("developer", 5, "building")], [self.task(218, "active")]
        for name, k in [("failed", {"trouble": "x"}), ("old", {"read": 7.1}), ("unreadable", {"lock": ["?", *lock]}), ("missing", {"lock": []}), ("claim ahead", {"lock": [self.q("developer", -5)]}), ("contradiction", {"sure": True})]:
            with self.subTest(name):
                self.everybody("unverified", self.read(**{"lock": lock, "issues": task, **k}))
        self.assertEqual(self.read(lock, task, read=6.9)["NEO"]["state"], "working")
        self.assertEqual(self.read(comments=[self.w(196, -5, "operations", "working")])["PULSE"]["state"], "unverified")

    def test_rule_3b_a_delivery_is_completed(self):
        t = self.read(comments=[(9, 59, "CW-REPORT LUNA seen")])
        self.assertEqual((t["LUNA"]["state"], t["LUNA"]["url"]), ("completed", "https://github.com/c/9-0"))
        t = self.read([self.free(600)], [self.task(218, "review")], [self.pr(220, "claude/cw-task-218", merged=ago(5), state="closed")])
        self.assertEqual(t["NEO"]["state"], "completed")  # the Lead's: the merged pull request
        t = self.read([self.q("developer", 5, "building")], [self.task(218, "active")], [self.pr(220, "claude/cw-task-218")])
        self.assertEqual(t["NEO"]["state"], "working")  # an open one proves nothing
        t = self.read([self.q("developer", 5, "building", assigned={"218": {"since": ago(8), "runs": ["r1"]}})], [self.task(218, "active")], comments=[(218, 9, "CW-QA PASS " + SHA)])
        self.assertEqual(t["ECHO"]["state"], "waiting")  # from before the present assignment
        t = self.read([self.q("developer", 30, "building")], [self.task(218, "active")], comments=[(196, 2, "CW-REPORT ECHO elsewhere")])
        self.assertEqual(t["ECHO"]["state"], "waiting")  # named in the held task: a delivery elsewhere is past work
        t = self.read([self.free(600)], comments=[(218, 9, "GHOST FAIL " + SHA)])
        self.assertEqual(t["GHOST"]["state"], "completed")

    def test_rule_3b_completed_ends_after_60_minutes(self):
        self.assertEqual([self.read(comments=[(9, m, "CW-REPORT LUNA seen")])["LUNA"]["state"] for m in (59, 61)], ["completed", "available"])

    def test_rule_3c_the_lead_of_a_blocked_task(self):
        t = self.read(issues=[self.task(218, "blocked")])
        self.assertEqual((t["NEO"]["state"], t["NEO"]["n"]), ("blocked", 218))
        self.assertEqual(self.read(issues=[self.task(218, "blocked", body="x")])["ACE"]["state"], "blocked")
        t = self.read(issues=[self.task(218, "blocked")], comments=[self.w(196, 5, "developer", "working")])
        self.assertEqual(t["NEO"]["state"], "working")  # other work, recorded under 30 minutes ago

    def test_rule_3c_only_the_lead_is_blocked(self):
        t = self.read([self.free(40, "#218 blocked"), self.q("qa-engineer", 41, "checking"), self.q("developer", 50)], [self.task(218, "blocked")])
        self.assertEqual([k for k, a in t.items() if a["state"] == "blocked"], ["NEO"])

    def test_rule_3d_a_fresh_record_is_shown_as_written(self):
        for state in ("working", "testing", "reviewing", "waiting", "blocked"):
            self.assertEqual(self.read(comments=[self.w(196, 29, "operations", state)])["PULSE"]["state"], state)
        t = self.read([self.q("qa-engineer", 2, "checking"), self.q("developer", 5)], [self.task(218, "active")])
        self.assertEqual((t["NEO"]["state"], t["NEO"]["why"]), ("waiting", "Waiting for ECHO"))

    def test_rule_3e_recovery(self):
        lock = [self.free(2, "restart #218: silent", attempts={"218": 1}), self.q("developer", 10, "building")]
        task = [self.task(218, "go")]
        self.assertEqual(self.states(self.read(lock, task), "ACE", "NEO"), {"ACE": "recovering", "NEO": "recovering"})
        taken = [self.q("project-lead", 1, note="claimed", run="r2"), *lock[:1], self.q("developer", 70, "building")]
        self.assertEqual(self.states(self.read(taken, task), "ACE", "NEO"), {"ACE": "recovering", "NEO": "recovering"})
        going = [self.q("project-lead", 1, note="briefing NEO", run="r2"), *taken]
        self.assertEqual(self.read(going, task)["ACE"]["state"], "working")

    def test_rule_3f_silence(self):
        task = [self.task(218, "active")]
        self.assertEqual([self.read([self.q("developer", m)], task)["NEO"]["state"] for m in (29, 31, 59, 60)], ["working", "unverified", "unverified", "stalled"])
        self.assertEqual(self.read([self.q("developer", 45), self.q("qa-engineer", 45)], task)["ECHO"]["state"], "unverified")

    def test_rule_3g_a_planned_part(self):
        for label in ("go", "active", "review"):
            t = self.read(issues=[self.task(218, label)], pulls=[self.pr(220, "claude/cw-task-218")])
            self.assertEqual(self.states(t, "NEO", "ECHO", "GHOST", "ORION"), {"NEO": "waiting", "ECHO": "waiting", "GHOST": "waiting", "ORION": "available"})
            self.assertTrue(t["ECHO"]["planned"] and t["ECHO"]["next"])
        t = self.read(issues=[self.task(218, "review")], pulls=[self.pr(220, "claude/cw-task-218")], comments=[(220, 90, "CW-QA PASS " + SHA), (220, 90, "GHOST PASS " + "b" * 40)])
        self.assertEqual(self.states(t, "ECHO", "GHOST"), {"ECHO": "available", "GHOST": "waiting"})  # for the present commit

    def test_rule_3h_available(self):
        self.everybody("available", self.read())
        self.assertEqual({a["why"] for a in self.read().values()}, {"no assignment recorded"})

    def test_rule_3i_otherwise_unknown(self):
        self.everybody("unverified", self.read(comments=[(9, 60, "CW-NOTE x")] * 100))
        t = self.read(comments=[(9, 25 * 60, "CW-NOTE x")] * 100)
        self.everybody("available", t)


class Reading(unittest.TestCase):
    """#221 points 5 to 8: when the page reads, how many calls it sends, what it calls live, and what it lists as past."""
    ROOT = Dashboard.ROOT
    page = Dashboard.page

    def test_the_claim_every_3_minutes_the_rest_every_6_the_switch_every_30(self):
        r = self.page("""const p=open(d.now,github);await p.settle();await p.pass(60);const t=x=>api(p).filter(c=>c.url.includes(x)).map(c=>c.at-d.now);
          return [t('/commits?'),t('/issues?'),t('/pulls?'),t('/issues/comments?sort=updated&direction=desc'),t('/runs?')]""")
        gaps = [{b - a for a, b in zip(x, x[1:])} for x in r]
        for found, every in zip(gaps, (3, 6, 6, 6, 30)):
            self.assertTrue(found and all(every * 60000 <= g <= every * 60000 + 2000 for g in found), (every, found))  # due, and begun within 2 seconds

    def test_a_change_is_read_in_full_at_once_at_most_twice_an_hour(self):
        r = self.page("""let n=0;hub.lock=now=>[claim(new Date(now).toISOString(),{issue:4+(n++),run:'r'+n})];const p=open(d.now,github);await p.settle();await p.pass(59);
          const at=x=>api(p).filter(c=>c.url.includes(x)).map(c=>Math.round((c.at-d.now)/60000));return [at('/issues?'),api(p).length]""")
        self.assertEqual(r[0][:3], [0, 3, 6])  # at once after the change that the claim alone showed
        self.assertLessEqual(len(r[0]), 12)
        self.assertLessEqual(r[1], 58)

    def test_the_stop_at_58_calls(self):
        seed = """const log=(n,at)=>Array.from({length:n},(_,i)=>at+'/other/'+i),s={'office.attempt':JSON.stringify({at:d.now-7*60000,done:true,log:[%s]})},p=open(d.now,github,s);await p.settle();const a=api(p).length;"""
        for entries, sent in [("...log(57,d.now-60000)", 1), ("...log(58,d.now-60000)", 0), ("...log(70,d.now-60000)", 0), ("...log(58,d.now-3600000)", 5), ("...log(99,d.now+7200000),7,null,'junk'", 5)]:
            with self.subTest(entries):
                r = self.page(seed % entries + "return [a,p.text('source')+p.text('banner'),JSON.parse(p.store['office.attempt']).log.length]")
                self.assertEqual(r[0], sent)
                if sent < 5:
                    self.assertIn("own limit of 58 calls an hour", r[1])
                self.assertLessEqual(r[2], max(58, 70))
        r = self.page(seed % "...log(58,d.now-60000)" + "await p.pass(58);const b=api(p).length;await p.pass(2);return [b,api(p).length>0,p.text('fresh')]")
        self.assertEqual(r, [0, True, "Live"])  # a slot frees, and the page reads again

    def test_one_hour_of_returns_failures_and_refusals_stays_within_58(self):
        for name, box, tabs, fail in [("returns", "{}", 1, "null"), ("down", "{}", 2, "'down'"), ("500", "{}", 1, "{status:500}"), ("refused", "{}", 1, "{status:403}"), ("reset kept", "{}", 2, "{status:403,headers:{'x-ratelimit-remaining':'0','x-ratelimit-reset':String((now+600000)/1000)}}"),
                                      ("late channel", "{blocked:1,lag:100}", 3, "null"), ("late channel, locks", "{blocked:1,lag:100,locks:{}}", 3, "null")]:
            with self.subTest(name):
                r = self.page("""let n=0;hub.lock=now=>[claim(new Date(now).toISOString(),{issue:4+(n%%3),run:'r'+(n++)})];const box=%s,ps=[];for(let i=0;i<%d;i++){ps.push(open(d.now,github,box));await ps[i].settle();}
                  let k=0;hub.fail=(u,now)=>u.startsWith('https://api.')&&++k%%3===0?%s:null;
                  for(let m=0;m<60;m++){await together(ps,1);for(const p of ps){p.document.visibilityState='hidden';p.listeners.visibilitychange();p.document.visibilityState='visible';p.listeners.visibilitychange();p.ids.moment.value='0';p.ids.moment.oninput();p.ids.live.onclick();await p.seconds(1);}}
                  const all=ps.flatMap(api);return Math.max(...all.map(c=>all.filter(x=>x.at>c.at-3600000&&x.at<=c.at).length))""" % (box, tabs, fail))
                self.assertLessEqual(r, 58)

    def test_a_reading_of_the_claim_alone_clears_no_failure_and_no_reset_time(self):
        r = self.page("""const p=open(d.now,github);await p.settle();hub.fail=u=>u.includes('/pulls?')?{status:500}:null;await p.pass(7);const a=[p.text('fresh'),api(p).length];hub.fail=null;await p.pass(3);
          const b=[p.text('fresh'),p.state(),api(p).length-a[1]];await p.pass(3);return [a[0],...b,p.text('fresh')]""")
        self.assertEqual(r, ["Disconnected", "Disconnected", "unverified", 1, "Live"])
        r = self.page("""hub.fail=u=>u.includes('/runs?')?{body:{workflow_runs:[]},headers:{'x-ratelimit-remaining':'0','x-ratelimit-reset':String((d.now+1200000)/1000)}}:null;
          const p=open(d.now,github);await p.settle();hub.fail=null;await p.pass(19);const a=api(p).length;await p.pass(2);return [a,api(p).length>a]""")
        self.assertEqual(r, [5, True])

    def test_live_only_while_read_in_the_last_7_minutes(self):
        r = self.page("""const s={locks:{}},p=open(d.now,github,s);await p.seconds(1);s.locks.held=true;const see=()=>[p.text('fresh'),p.state()];await p.pass(7);const a=see();await p.pass(1);return [a,see(),p.text('source')]""")
        self.assertEqual(r[:2], [["Live", "working"], ["Delayed", "unverified"]])
        self.assertIn("GitHub was last read 7 min ago", r[2])
        r = self.page("""hub.lock=()=>['?'].map(x=>({sha:'x',html_url:'x',commit:{message:x}}));const p=open(d.now,github);await p.settle();return [p.text('fresh'),p.text('source')]""")
        self.assertEqual((r[0], r[1].startswith("Unreadable record. ")), ("Unverified", True))
        r = self.page("""const p=open(d.now,github,{blocked:1,mute:1});await p.settle();return [p.text('fresh'),p.text('source')]""")
        self.assertNotEqual(r[0], "Live")
        self.assertIn("More than six such tabs, or twelve newly opened in an hour, pass GitHub's limit.", r[1])
        html = (self.ROOT / "index.html").read_text()
        for words in ("Read every few minutes, not second by second.", "7 minutes", "over 30 minutes", "60 minutes"):
            self.assertIn(words, html)

    def test_what_the_earlier_page_stored_is_read_again(self):
        r = self.page("""const s={'office.attempt':JSON.stringify({at:d.now-7*60000,done:true,trouble:'GitHub could not be reached',until:0}),'office.snap':JSON.stringify({at:d.now-7*60000,cfg:{},data:{lock:[]}})},p=open(d.now,github,s);await p.settle();return [p.text('fresh'),p.state()]""")
        self.assertEqual(r, ["Live", "working"])

    def test_a_reading_of_the_claim_alone_does_not_move_the_time_of_the_rest(self):
        r = self.page("""const p=open(d.now,github);await p.settle();hub.fail=u=>/\\/(issues|pulls)/.test(u)?{status:500}:null;await p.pass(16);hub.fail=null;return p.text('source')""")
        self.assertIn("GitHub read at 8:00 PM, the claim alone ", r)
        self.assertIn("Office switch read 16 min ago", r)  # the full readings at 6 and 12 minutes failed

    def test_no_row_says_its_task_twice(self):
        r = self.page("""hub.issues=[task,{...task,number:9,body:'**Lead:** LUNA',labels:[{name:'cw:task'},{name:'cw:blocked'}]},{...task,number:7,body:'**Lead:** NOVA\\nECHO pass the exact commit.'}];
          hub.comments=[{user:by,created_at:z(3),updated_at:z(3),html_url:'https://github.com/c/1',issue_url:'https://api.github.com/x/issues/7',body:'CW-REPORT PULSE seen'}];
          const p=open(d.now,github);await p.settle();return p.ids.parts.kids.map(x=>x.textContent)""")
        rows = {x.split(" ")[0]: x for x in r}
        self.assertTrue(any("(#9)" in x for x in r) and any("(#7)" in x for x in r), r)
        for x in r:
            self.assertLessEqual(len(re.findall(r"#\d+", x)), 1, rows)
        self.assertTrue(any("waiting for " in x and ", planned (#7)" in x for x in r), r)

    def test_short_work_is_listed_as_past_only(self):
        r = self.page("""const p=open(d.now,github);await p.settle();const free=(at,note)=>claim(at,{state:'free',issue:undefined,run:undefined,agent:'project-lead',note});
          const list=[free(new Date(d.now+60000).toISOString(),'#4 review'),claim(new Date(d.now+45000).toISOString(),{agent:'qa-engineer',note:'checked'}),claim(new Date(d.now+30000).toISOString(),{agent:'qa-engineer',note:'checking',stage:'checking'}),claim(z(5))];
          hub.lock=()=>list;hub.issues=[];await p.pass(4);const a=p.text('short'),echo=p.ids.tags.kids.find(b=>b.value==='see-qa-engineer').textContent,links=p.ids.short.all('a').map(x=>x.textContent);
          await p.pass(13);const b=p.text('short');await p.pass(60);return [a,echo,links,b===a,p.text('short')]""")
        self.assertRegex(r[0], r"^Past: began and ended between two readingsECHO on #4, .+ to .+")
        self.assertNotRegex(r[1], "working|reviewing|testing")
        self.assertEqual((r[2], r[3], r[4]), (["#4"], True, ""))

    def test_the_panel_names_purpose_reason_next_action_task_and_evidence(self):
        r = self.page("""const p=open(d.now,github);await p.settle();const see=k=>{p.ids.tags.kids.find(b=>b.value==='see-'+k).onclick();const x=p.ids.person;return [x.all('dt').map(e=>e.textContent),x.all('dd').map(e=>e.textContent),x.all('a').map(a=>a.href)]};
          return [see('developer'),see('operations')]""")
        self.assertEqual(r[0][0], ["Purpose", "Status", "Next action", "Task", "Last working time"])
        self.assertRegex(r[0][1][1], r"^working: building .*(AM|PM)$")
        self.assertEqual((r[0][1][2:4], r[0][2]), (["Not recorded", "#4"], ["https://github.com/i/4", "https://github.com/lock/" + r[0][2][1].rsplit("/", 1)[1]]))
        self.assertEqual(r[1][1][1:], ["available: no assignment recorded", "Not recorded", "Not recorded", "Not recorded"])

    def test_the_keyboard_keeps_the_same_link_of_two(self):
        r = self.page("""const p=open(d.now,github);await p.settle();const get=()=>p.ids.parts.all('a')[1];get().focus();const old=get();await p.pass(4);return [get()!==old,p.focus()===get()]""")
        self.assertEqual(r, [True, True])


@unittest.skipUnless(shutil.which("node") or os.environ.get("GITHUB_ACTIONS"), "node is not installed")
class Proof(unittest.TestCase):
    """#222: the page claims no more than the records prove, also when GitHub answers badly, late or out of order."""
    ROOT = Dashboard.ROOT
    js, page, show = Dashboard.js, Dashboard.page, Dashboard.show
    read, q, free, task, w, pr = Status.read, Status.q, Status.free, Status.task, Status.w, Status.pr

    # Criterion 2: what the stand-ins answer, and the tests that do so. A new answer gets a row; no row is empty.
    COVERS = {
        "refused reading": ["Dashboard.test_trouble_is_named_and_never_looks_healthy"],
        "rate-limited reading": ["Dashboard.test_trouble_is_named_and_never_looks_healthy", "Reading.test_a_reading_of_the_claim_alone_clears_no_failure_and_no_reset_time"],
        "slow reading": ["Proof.test_a_slow_reading_is_waited_for_and_never_shown_as_read"],
        "partial reading": ["Proof.test_a_partial_reading_shows_nothing_new", "Status.test_rule_3i_otherwise_unknown"],
        "unreadable reading": ["Dashboard.test_trouble_is_named_and_never_looks_healthy", "Reading.test_live_only_while_read_in_the_last_7_minutes"],
        "stale records": ["Dashboard.test_activity_needs_a_recent_record", "Status.test_rule_3f_silence"],
        "missing records": ["Status.test_rule_3a_nothing_is_said_without_sound_sources"],
        "contradictory records": ["Dashboard.test_real_trouble_is_shown_soon", "Status.test_rule_3a_nothing_is_said_without_sound_sources"],
        "future-dated records": ["Status.test_design_cases_31_to_44"],
        "records out of order": ["Proof.test_records_out_of_order_say_the_same"],
        "past work between two readings": ["Reading.test_short_work_is_listed_as_past_only", "Proof.test_the_run_that_holds_the_claim_is_not_listed_as_past"],
        "two employees at once": ["Status.test_rule_2_each_employees_own_newest_record"],
        "handover and return after a fail": ["Proof.test_handover_and_return_after_a_fail"],
        "report refused by the guard": ["Proof.test_a_refused_or_absent_report_is_never_shown_as_delivered", "Assignments.test_a_report_the_guard_refused_is_no_delivery",
                                        "Status.test_real_records_of_204"]}

    def test_every_answer_of_criterion_2_has_its_tests(self):
        for what, tests in self.COVERS.items():
            self.assertTrue(tests, what)
            for name in tests:
                case, method = name.split(".")
                self.assertTrue(callable(getattr(globals()[case], method, None)), (what, name))

    def test_a_slow_reading_is_waited_for_and_never_shown_as_read(self):
        r = self.page("""let ms=15000;const late=(u,now)=>({...github(u,now),slow:ms});const p=open(d.now,late);await p.settle();
          const see=()=>[p.text('fresh'),p.text('parts')==='Unknown',api(p).length];const out=[see()];await p.seconds(10);out.push(see());await p.seconds(30);out.push(see());return out""")
        self.assertEqual([x[:2] for x in r[:2]], [["Reading", True]] * 2)  # nothing is said before the answer is there
        self.assertEqual(r[2], ["Live", False, 5])
        # an answer beyond the page's 20 seconds is given up: what was read before stays, and is not called live
        r = self.page("""let ms=0;const late=(u,now)=>({...github(u,now),slow:ms});const p=open(d.now,late);await p.pass(1);ms=25000;hub.lock=()=>[claim(z(0),{agent:'qa-engineer',note:'late news'})];
          await p.pass(7);return [p.text('fresh'),p.text('source'),p.text('parts').includes('late news'),busiest(p)]""")
        self.assertEqual((r[0], r[2]), ("Disconnected", False))
        self.assertTrue(r[1].startswith("GitHub could not be reached. "), r[1])
        self.assertLessEqual(r[3], 58)

    def test_a_partial_reading_shows_nothing_new(self):
        for part in ("/pulls?", "/issues?", "/issues/comments?", "/commits?"):
            with self.subTest(part):
                r = self.page("""const p=open(d.now,github);await p.settle();hub.issues=[{...task,labels:[{name:'cw:task'},{name:'cw:blocked'}]}];
                  hub.lock=now=>[claim(new Date(now).toISOString(),{agent:'qa-engineer',note:'fresh news'})];hub.comments=[{user:by,created_at:z(0),updated_at:z(0),html_url:'https://github.com/c/1',issue_url:'https://api.github.com/x/issues/4',body:'CW-REPORT PULSE seen'}];
                  hub.fail=u=>u.includes('%s')?{status:500}:null;await p.pass(7);return [p.text('fresh'),p.text('parts'),p.text('attention'),p.text('latest')+p.text('history'),p.ids.tags.kids.map(x=>x.textContent).join()]""" % part)
                self.assertEqual((r[0], r[2]), ("Disconnected", "Unknown"))
                self.assertNotRegex(r[1] + r[4], "completed|blocked|working|reviewing")
                if part != "/commits?":  # the claim is also read on its own, and then it is complete: its own news may show, nothing of a failed full reading
                    self.assertNotRegex(r[1] + r[3], "fresh news|delivered")

    def test_records_out_of_order_say_the_same(self):
        """GitHub orders comments by their last change, not by when they were written. The order of the list must not matter."""
        other = "b" * 40
        work = lambda n, m, agent, state, note: (n, m, "OFFICE-WORK " + json.dumps({"agent": agent, "state": state, "note": note}))
        comments = [(218, 50, "CW-REPORT NOVA first"), (218, 20, "CW-REPORT NOVA second"), (220, 30, "CW-QA FAIL " + SHA), (220, 10, "CW-QA PASS " + SHA), (220, 40, "CW-QA PASS " + other),
                    work(196, 25, "operations", "working", "older"), work(196, 5, "operations", "done", "newer"), work(197, 9, "ui-ux-designer", "reviewing", "newer"), work(198, 28, "ui-ux-designer", "working", "older"),
                    work(199, 25, "systems-architect", "reviewing", "older"), work(199, 8, "systems-architect", "testing", "newer")]
        issues = [self.task(218, "active")]
        pulls = [self.pr(220, "claude/cw-task-218"), self.pr(196, "office/x")]
        running = [self.q("developer", 45, "building")]
        said = lambda some: {k: (a["state"], a["why"], a["n"], a["at"], a["last"] and a["last"]["at"], [x["why"] for x in a["also"]])
                             for k, a in self.read(running, issues, pulls, some).items()}
        want = said(comments)
        self.assertEqual({k: want[k][0] for k in ("NOVA", "ECHO", "PULSE", "LUNA", "ORION")}, {"NOVA": "completed", "ECHO": "completed", "PULSE": "available", "LUNA": "reviewing", "ORION": "testing"})
        self.assertEqual((want["NOVA"][3], want["ECHO"][3], want["LUNA"][5]), (want["NOVA"][4], want["ECHO"][4], ["older"]))
        for name, some in [("reversed", comments[::-1]), ("turned", comments[5:] + comments[:5]), ("oldest first", sorted(comments, key=lambda c: -c[1])), ("newest first", sorted(comments, key=lambda c: c[1]))]:
            with self.subTest(name):
                self.assertEqual(said(some), want)  # not the links: they name the place in the list
        # the founder is asked by the newest verdict and by the newest result, wherever they stand
        me, office = O.FOUNDER, [(196, "office/x", {"head": {"ref": "office/x", "sha": SHA}})]
        for some, asks in [([(196, 30, me, "CW-QA PASS " + other), (196, 5, me, "CW-QA PASS " + SHA)], 1), ([(196, 5, me, "CW-QA PASS " + other), (196, 30, me, "CW-QA PASS " + SHA)], 0)]:
            for listed_ in (some, some[::-1]):
                self.assertEqual(len(self.show([lock(at=ago(600))], [], office, listed_)["attention"]), asks, listed_)
        results = [(4, 90, me, "CW-RESULT review"), (4, 5, me, "CW-RESULT review")]
        for listed_ in (results, results[::-1]):
            self.assertEqual(len(self.show([lock(at=ago(5))], [issue(4, "cw:review")], [], listed_)["attention"]), 0, listed_)
        # what goes on beside the queue: the newest record of each piece counts, and they are named newest first
        side = [work(196, 25, "operations", "working", "older"), work(196, 5, "operations", "done", "newer"), work(197, 9, "ui-ux-designer", "reviewing", "x"), work(198, 4, "systems-architect", "testing", "x")]
        for listed_ in (side, side[::-1], side[1:] + side[:1]):
            self.assertEqual(self.show([lock(at=ago(600))], [], [], [(n, m, me, text) for n, m, text in listed_])["office"]["text"], "Outside the queue: ORION testing on #198, LUNA reviewing on #197.")
        # and the history reads newest first
        ended = [issue(n, "cw:done", state="closed", closed_at=ago(m)) for n, m in ((2, 90), (3, 30), (4, 60))]
        self.assertEqual([e["n"] for e in self.show([lock(at=ago(600))], ended)["history"]], [3, 4, 2])

    def test_handover_and_return_after_a_fail(self):
        task, pull = [self.task(218, "active")], [self.pr(220, "claude/cw-task-218")]
        steps = [self.q("developer", 40, "building")]

        def see(*comments):
            t = self.read(steps, task, pull, list(comments))
            return tuple((t[k]["state"], t[k]["why"], t[k]["next"]) for k in ("NEO", "ECHO"))
        self.assertEqual([x[0] for x in see()], ["unverified", "waiting"])
        steps.insert(0, self.q("qa-engineer", 25, "checking"))
        self.assertEqual([x[0] for x in see()], ["unverified", "reviewing"])
        fail = (220, 20, "CW-QA FAIL " + SHA)
        self.assertEqual(see(fail)[1][0], "completed")
        steps.insert(0, self.q("developer", 10, "building", note="repair"))
        self.assertEqual(see(fail), (("working", "repair", ""), ("waiting", "Waiting for NEO", "check the repair")))  # the fail is no longer the checker's finished work
        steps.insert(0, self.q("qa-engineer", 6, "checking"))
        self.assertEqual([x[:2] for x in see(fail)], [("waiting", "Waiting for ECHO"), ("reviewing", "x")])
        self.assertEqual(see(fail, (220, 2, "CW-QA PASS " + SHA))[1][:2], ("completed", "delivered"))

    def test_a_refused_or_absent_report_is_never_shown_as_delivered(self):
        lock_ = [self.free(10, "#218 blocked"), self.q("project-lead", 11), self.q("operations", 29, "planning", note="PULSE comment was refused by guard")]
        task = [self.task(218, "blocked")]
        for name, comments in [("nothing posted", []), ("recorded as done", [self.w(218, 12, "operations", "done", "report refused by guard")]),
                               ("told by another", [(218, 9, "CW-RESULT blocked\n\nCW-REPORT PULSE was refused by the guard.")]),
                               ("quoted", [(218, 9, "The guard refused:\nCW-REPORT PULSE queue")]), ("in code marks", [(218, 9, "`CW-REPORT PULSE` was refused")]),
                               ("another first word", [(218, 9, "CW-REPORTED PULSE queue")]), ("no name", [(218, 9, "CW-REPORT refused")]), ("no commit", [(218, 9, "CW-QA FAIL refused")])]:
            with self.subTest(name):
                t = self.read(lock_, task, comments=comments)
                self.assertEqual([k for k, a in t.items() if a["state"] == "completed"], [])
        t = self.read(lock_, task, comments=[(218, 9, "CW-REPORT PULSE queue\n\n---\n_Generated by [Claude Code](x)_")])  # posted: delivered
        self.assertEqual(t["PULSE"]["state"], "completed")

    def test_the_run_that_holds_the_claim_is_not_listed_as_past(self):
        """#221 point 8: a stretch that began and ended between two readings is past. A handover inside the run that still holds the claim is that run's present work."""
        r = self.page("""const p=open(d.now,github);await p.settle();const t=s=>new Date(d.now+s*1000).toISOString();
          hub.lock=()=>[claim(t(60),{agent:'qa-engineer'}),claim(t(30),{note:'handing over'}),claim(z(5),{agent:'project-lead'})];await p.pass(4);return p.text('short')""")
        self.assertEqual(r, "")

    # Cause D of #215, "the other cases of a finding's kind": every part of what the browser keeps, altered, not only the parts that a finding named.
    # Nothing is known to stop the page (#227 point 4).
    KNOWN = set()

    def test_no_other_stored_value_stops_the_page(self):
        code = """hub.pulls=[{number:68,title:'p',user:by,html_url:'https://github.com/p/68',state:'open',draft:false,created_at:z(9),merged_at:null,head:{ref:'claude/cw-task-4',sha:'a'.repeat(40)}}];
          hub.comments=['CW-QA PASS '+'a'.repeat(40),'OFFICE-WORK {"agent":"operations","state":"working","note":"n"}'].map(body=>({user:by,created_at:z(3),updated_at:z(3),html_url:'https://github.com/c/1',issue_url:'https://api.github.com/x/issues/4',body}));
          const list=[claim(z(1),{state:'free',issue:undefined,run:undefined,note:'#4 review',agent:'project-lead'}),claim(z(2),{agent:'qa-engineer'}),claim(z(5))];
          hub.lock=()=>[claim(z(8))];const a=open(d.now-240000,github);await a.settle();hub.lock=()=>list;await a.pass(4);
          const good={snap:JSON.parse(a.store['office.snap']),attempt:JSON.parse(a.store['office.attempt'])};
          let threw=0;process.on('unhandledRejection',()=>{threw++});
          const paths=(x,pre)=>x&&typeof x==='object'?Object.keys(x).filter(k=>!Array.isArray(x)||k==='0').flatMap(k=>[pre.concat(k),...paths(x[k],pre.concat(k))]):[];
          const odd={toString:1,valueOf:1},bad=new Set();let n=0;
          for(const key of ['snap','attempt'])for(const path of paths(good[key],[]))for(const v of [null,7,'x',[null],{},odd,[odd]]){
            if(n++%4!==PART)continue;const x=JSON.parse(JSON.stringify(good));let o=x[key];for(const k of path.slice(0,-1))o=o[k];o[path.at(-1)]=v;threw=0;
            const unread=key==='attempt'&&path.join('.')==='log'&&v!==null&&!Array.isArray(v);  // calls that cannot be read count as used up (#227 point 4): no call for an hour
            try{const p=open(a.now()+60000,github,{'office.snap':JSON.stringify(x.snap),'office.attempt':JSON.stringify(x.attempt)});await p.settle();await p.pass(8);if(unread){if(api(p).length)bad.add('called while used up');await p.pass(55);}await new Promise(setImmediate);
              if(threw||p.text('fresh')!=='Live')bad.add(key+' '+path.join('.'))}catch(e){bad.add(key+' '+path.join('.'))}}
          return [n,good.snap.short.length,good.snap.data.work.length,[...bad]]"""
        with concurrent.futures.ThreadPoolExecutor(4) as pool:  # every fourth value in each: the plan job has four minutes
            parts = list(pool.map(lambda k: self.page(code.replace("PART", str(k))), range(4)))
        for r in parts:
            self.assertTrue(r[0] > 300 and r[1] and r[2], r[:3])  # there is something in each list to alter
        self.assertEqual(sorted({x for r in parts for x in r[3]} - self.KNOWN), [])


class FinishedCheck(unittest.TestCase):
    """#244: a verdict ends the checker's work, also when their last beat was written just after it."""
    ROOT = Dashboard.ROOT
    js = Dashboard.js
    read, q, free, task, w, pr, states = Status.read, Status.q, Status.free, Status.task, Status.w, Status.pr, Status.states

    def records(self, *more, verdict="CW-QA PASS " + SHA, head=SHA):
        """#240's order in seconds: ECHO's pass 12:49:39, ECHO's beat 12:49:40, GHOST holds from 12:49:53; read at 12:51. `more`: later claim records, newest first."""
        s = lambda sec: 2 - sec / 60  # minutes before NOW; second 0 is 12:49:00
        lock = [*more, self.q("security-cost-auditor", s(53), "checking"), self.q("qa-engineer", s(40), note="verdict posted"), self.q("qa-engineer", 6, "checking"), self.q("developer", 20, "building")]
        return {"lock": lock, "issues": [self.task(218, "active")], "pulls": [self.pr(220, "claude/cw-task-218", sha=head)], "comments": [(220, s(39), verdict)]}

    def test_the_records_of_240(self):
        t = self.read(**self.records())
        self.assertEqual(self.states(t, "ECHO", "GHOST"), {"ECHO": "completed", "GHOST": "reviewing"})
        self.assertEqual((t["ECHO"]["why"], t["ECHO"]["url"], t["ECHO"]["n"]), ("delivered", "https://github.com/c/220-0", 218))

    def test_completed_after_the_release(self):
        self.assertEqual(self.read(**self.records(self.free(0.5, "#218 review")))["ECHO"]["state"], "completed")

    def test_a_fail_and_a_later_repair_commit(self):
        repair = self.q("developer", 0.5, "building", note="repair")
        t = self.read(**self.records(repair, verdict="CW-QA FAIL " + SHA, head="b" * 40))
        self.assertEqual(self.states(t, "ECHO", "NEO"), {"ECHO": "waiting", "NEO": "working"})
        self.assertEqual(t["ECHO"]["why"], "Waiting for NEO")
        self.assertEqual(self.read(**self.records(repair, head="b" * 40))["ECHO"]["state"], "completed")

    def test_the_claim_comes_back_after_another_holder(self):
        again = self.q("qa-engineer", 0.5, "checking", note="again")
        t = self.read(**self.records(again))
        self.assertEqual((t["ECHO"]["state"], t["ECHO"]["why"]), ("reviewing", "again"))
        t = self.read(**self.records(self.free(0.2, "#218 review"), again))  # that second check has no verdict: it is not the finished one
        self.assertEqual(t["ECHO"]["state"], "available")
        self.assertEqual(self.read(**self.records(self.q("developer", 0.2, "building"), again))["ECHO"]["state"], "reviewing")

    def test_a_newer_commit(self):
        again = self.q("qa-engineer", 0.5, "checking", note="the new commit")
        t = self.read(**self.records(again, self.q("developer", 0.8, "building"), head="b" * 40))
        self.assertEqual((t["ECHO"]["state"], t["ECHO"]["why"]), ("reviewing", "the new commit"))
        lock = [self.q("security-cost-auditor", 1, "checking"), self.q("qa-engineer", 2, "checking", note="the new commit"), self.q("qa-engineer", 5, "checking")]
        t = self.read(lock, [self.task(218, "active")], [self.pr(220, "claude/cw-task-218", sha="b" * 40)], [(220, 3, "CW-QA PASS " + SHA)])  # ECHO kept the claim
        self.assertEqual(t["ECHO"]["state"], "reviewing")

    def test_no_other_state_changes(self):
        r = self.records()
        r["lock"] = r["lock"][1:]  # ECHO still holds the claim
        self.assertEqual(self.read(**r)["ECHO"]["state"], "working")
        r = self.records()
        r["comments"] = []  # no verdict
        self.assertEqual(self.read(**r)["ECHO"]["state"], "working")

    def test_the_briefing_says_the_same(self):
        out, js = [], self.js
        self.js = lambda code, **d: out.append(js(code, **d)) or out[-1]
        t = self.read(**self.records())
        brief = out[-1]["brief"]
        self.assertEqual([x["state"] for x in brief["people"] + brief["others"] if x["call"] == "ECHO"], [t["ECHO"]["state"]])
        self.assertEqual(t["ECHO"]["state"], "completed")


class Runner(unittest.TestCase):
    def test_outcome(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent / "ci"))
        import run as R
        text = "FAIL: test_a (tests.test_x.C.test_a) (n=1)\nERROR: setUpClass (tests.test_x.D)\nRan 5 tests in 1s\n\nFAILED (failures=1, errors=1, skipped=2)\n"
        self.assertEqual(R.outcome("tests.test_x", text), (5, 2, ["tests.test_x.C.test_a", "tests.test_x.D"]))
        self.assertEqual(R.outcome("tests.test_x", "Ran 5 tests in 1s\n\nOK (skipped=1)\n"), (5, 1, []))
        self.assertEqual(R.outcome("tests.test_x", "Traceback"), (0, 0, ["tests.test_x"]))
        self.assertEqual(R.outcome("tests.test_x", "Ran 0 tests in 0s\n\nFAILED\n"), (0, 0, ["tests.test_x"]))

    def test_a_failing_module_fails_the_check(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent / "ci"))
        import run as R
        ok, bad = "Ran 1 test in 1s\n\nOK\n", "FAIL: %s (tests.test_x.C.%s)\nRan 1 test in 1s\n\nFAILED (failures=1)\n"
        for name, texts, code in [("passes", [ok], 0), ("known", [bad % ("k", "k")], 0), ("new", [bad % ("n", "n")], 1), ("new, then passes", [bad % ("n", "n"), ok], 1),
                                  ("known and new", [bad % ("k", "k"), bad % ("n", "n")], 1), ("does not load", ["Traceback"], 1), ("too slow", [None], 1),
                                  ("no tests", ["Ran 0 tests in 0s\n\nOK\n"], 1), ("all skipped", ["Ran 0 tests in 0s\n\nOK (skipped=2)\n"], 0), ("crashes after its summary", [(ok, 134)], 1),
                                  ("known, then crashes", [(bad % ("k", "k"), 134)], 1), ("known, then killed", [(bad % ("k", "k"), -9)], 1), ("known, then code 3", [(bad % ("k", "k"), 3)], 1),
                                  ("good summary, code 1", [(ok, 1)], 1)]:
            def module(*a, **k):
                text = left.pop(0)
                if text is None:
                    raise subprocess.TimeoutExpired(a, 1)
                text, ended = text if isinstance(text, tuple) else (text, int("FAILED" in text))
                return subprocess.CompletedProcess(a, ended, "", text)
            left = list(texts)
            with self.subTest(name), mock.patch.object(R, "KNOWN", {"tests.test_x.C.k": "why"}), mock.patch.object(R.subprocess, "run", module), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual((R.main(["tests.test_x"] * len(texts)), left), (code, []))


class Guard(unittest.TestCase):
    ROOT = Path(O.__file__).resolve().parent.parent
    FILE = Path(os.environ.get("CW_GUARD") or ROOT / ".claude/hooks/cloud_guard.py").resolve()  # CW_GUARD: a proposed text, before the founder puts it in place
    PUSH = "git push -u origin HEAD"

    def ask(self, tool, remote="true", at=None, raw=None, say=False, **i):
        """The guard's answer (2: refused). `at` is a folder from repo(): its GitHub is a small stand-in for the `gh` command."""
        env = {**os.environ, "CLAUDE_CODE_REMOTE": remote, "CLAUDE_PROJECT_DIR": str(at or self.ROOT)}
        if at:
            env["PATH"] = "%s:%s" % (at.parent / "bin", env["PATH"])
        r = subprocess.run([sys.executable, str(self.FILE)], input=raw if raw is not None else json.dumps({"tool_name": tool, "tool_input": i, "cwd": str(at or self.ROOT)}), text=True, capture_output=True, env=env)
        return r.stderr if say else r.returncode

    def repo(self, grants, branch="claude/cw-task-4", labels=("cw:task", "cw:active"), state="open", stream="office", gh=""):
        """A clone on a task's branch, and what GitHub answers: these grants on main, this task, main's commit."""
        d = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        sh = lambda *a, at="c": subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@localhost", *a], cwd=d / at, check=True, capture_output=True, text=True).stdout.strip()
        for f in ("office/control.py", "office/office.json", "office/ruleset.json", "office/grants.json", "office/ci/run.py", ".claude/hooks/cloud_guard.py", "docs/archive/a.md", "cw/a.py", "AGENTS.md", "CLAUDE.md"):
            (d / "r" / f).parent.mkdir(parents=True, exist_ok=True)
            (d / "r" / f).write_text("1\n" * 9)
        sh("init", "-qb", "main", at="r"), sh("add", ".", at="r"), sh("commit", "-qm", "m", at="r"), sh("clone", "-q", "r", "c", at=".")
        sh("checkout", "-q", *(["-b", branch] if branch else ["--detach"]))
        (d / "bin").mkdir()
        for f, x in (("grants", grants if isinstance(grants, str) else json.dumps(grants)), ("main", json.dumps({"object": {"sha": sh("rev-parse", "HEAD")}})),
                                          ("task", json.dumps({"state": state, "user": {"login": "elkantongg"}, "labels": [{"name": x} for x in labels], "body": "Stream: %s\n\nx" % stream}))):
            (d / f).write_text(x)
        (d / "bin/gh").write_text('#!/bin/sh\n%s\nfor a; do :; done\ncase "$a" in */issues/4) cat "%s/task";; */contents/office/grants.json?ref=main) cat "%s/grants";; */git/ref/heads/main) cat "%s/main";; *) exit 1;; esac\n' % (gh, d, d, d))
        (d / "bin/gh").chmod(0o755)
        return d / "c", sh

    def test_cloud_only(self):
        for c in ["git push origin HEAD:main", "git push origin main", "git push --force origin claude/x", "git push -f", "git push origin +claude/x", "gh pr merge 3 --squash",
                  "gh api -X PUT repos/a/b/pulls/3/merge", "gh api repos/a/b/rulesets", "gh variable set CW_AUTOMERGE", "gh repo edit --visibility private", "echo CW-APPROVE abc", "git commit -m x -m 'Co-Authored-By: Claude <a@b>'", "git push origin :claude/x"]:
            with self.subTest(c):
                self.assertEqual(self.ask("Bash", command=c), 2)
                self.assertEqual(self.ask("Bash", remote="", command=c), 0)
        clean, _ = self.repo({})
        for c in ["git push -u origin claude/cw-task-4", "git push origin HEAD:claude/cw-task-4", "git push -q origin HEAD 2>&1 | tail -3", "git push origin HEAD > /dev/null 2>&1", "git push origin HEAD &>x; ls", "git add . && git commit -qm 'to push' && git push -u origin HEAD; git status",
                  "gh pr create --draft --base main --title x", "gh pr view 3", "python3 office/control.py claim", "git merge-base main HEAD", "git stash push"]:
            with self.subTest(c):
                self.assertEqual(self.ask("Bash", at=clean, command=c), 0)

    def test_protected_files(self):
        for p in [".github/workflows/a.yml", "/home/user/content-warrior/office/office.json", "/x/.claude/settings.json", "/x/CLAUDE.md", "/x/docs/archive/a.md"]:
            self.assertEqual(self.ask("Edit", file_path=p), 2, p)
        self.assertEqual(self.ask("Write", file_path="/home/user/content-warrior/cw/web/office.js"), 0)

    def test_a_grant_opens_only_its_files_on_its_branch(self):
        every = ["office/control.py", "office/new.py", "docs/office/CHARTER.md", "office/office.json", "office/ruleset.json", "office/grants.json", "office/ci/run.py", ".claude/hooks/cloud_guard.py", ".claude/settings.json",
                 ".github/workflows/a.yml", "AGENTS.md", "CLAUDE.md", "docs/office/FOUNDER.md", "docs/archive/a.md"]
        c, git = self.repo({"4": every})
        got = {p: self.ask("Edit", at=c, file_path=str(c / p)) for p in [*every, "office/other.py"]}
        self.assertEqual([p for p in got if got[p] == 0], every[:3])  # the rest no grant opens
        self.assertEqual(self.ask("Edit", at=c, file_path="office/control.py"), 0)
        for p in ("office/../.claude/hooks/cloud_guard.py", "office/x/../office.json"):
            self.assertEqual(self.ask("Edit", at=c, file_path=str(c) + "/" + p), 2, p)
        (c / "cw/link").symlink_to(c / ".claude/hooks")
        self.assertEqual(self.ask("Write", at=c, file_path=str(c / "cw/link/cloud_guard.py")), 2)
        task = json.loads((c.parent / "task").read_text())
        (c.parent / "task").write_text(json.dumps({**task, "body": "Stream: office\r\n\r\nx"}))  # saved in a browser
        self.assertEqual(self.ask("Edit", at=c, file_path=str(c / "office/control.py")), 0)
        inner = c / ".claude/hooks"  # a repository inside the repository opens nothing
        subprocess.run(["git", "init", "-qb", "claude/cw-task-4", str(inner)], check=True)
        for p in ("cloud_guard.py", "office/control.py"):
            self.assertEqual(self.ask("Edit", at=c, file_path=str(inner / p)), 2, p)
        for branch in ("claude/cw-task-5", "claude/cw-task-4-x", "office/x"):
            git("checkout", "-qB", branch)
            self.assertEqual(self.ask("Edit", at=c, file_path=str(c / "office/control.py")), 2, branch)
        self.assertEqual(self.ask("Edit", at=c, file_path=str(c / "cw/a.py")), 0)

    def test_only_the_founders_grant_on_github_counts_and_only_while_the_task_runs(self):
        own = json.dumps({"4": ["office/control.py"]})
        for name, k in [("none", {"grants": {}}), ("empty", {"grants": ""}), ("broken", {"grants": "{"}), ("a list", {"grants": "[]"}), ("no files", {"grants": {"4": []}}), ("another task", {"grants": {"5": ["office/control.py"]}}),
                        ("a text", {"grants": {"4": "office/control.py"}}), ("waiting", {"grants": own, "labels": ["cw:task", "cw:review"]}), ("closed", {"grants": own, "state": "closed"}), ("a product task", {"grants": own, "stream": "product\n\nStream: office"}),
                        ("no branch", {"grants": own, "branch": None}), ("GitHub fails", {"grants": own, "gh": "exit 1"})]:
            with self.subTest(name):
                c, git = self.repo(**k)
                (c / "office/grants.json").write_text(own)  # a run cannot grant itself: neither in the file, nor in a commit, nor by moving the name of main
                git("commit", "-qam", "x"), git("update-ref", "refs/remotes/origin/main", "HEAD")
                self.assertEqual(self.ask("Edit", at=c, file_path=str(c / "office/control.py")), 2)
                self.assertEqual(self.ask("Bash", at=c, command=self.PUSH), 2)

    def test_a_closed_file_is_not_pushed_however_it_was_changed(self):
        for name, want in [("office/control.py", 0), ("cw/a.py", 0), ("office/office.json", 2), (".claude/hooks/cloud_guard.py", 2), ("office/more.py", 2), ("AGENTS.md", 2)]:
            c, git = self.repo({"4": ["office/control.py"]})
            for stage in ("unstaged", "staged", "staged, the folder taken back", "committed", "committed, the folder taken back", "committed, all else taken back"):
                with self.subTest(name + " " + stage):
                    git("reset", "-q", "--hard", "origin/main"), git("clean", "-fdq")
                    self.assertEqual(self.ask("Bash", at=c, command=self.PUSH), 0)
                    (c / name).write_text("2\n")
                    if stage != "unstaged":
                        git("add", ".")
                    if stage.startswith("committed"):
                        git("commit", "-qm", "x")
                    if stage.endswith("back"):
                        (c / name).unlink() if name == "office/more.py" else (c / name).write_text("1\n" * 9)
                    if "all else" in stage:
                        git("add", "-A")
                    self.assertEqual(self.ask("Bash", at=c, command=self.PUSH), want)
        c, git = self.repo({})  # a closed file moved out of its place
        git("mv", "office/office.json", "cw/o.json"), git("commit", "-qm", "x")
        self.assertEqual(self.ask("Bash", at=c, command=self.PUSH), 2)

    def test_only_the_branch_that_was_looked_at_is_pushed(self):
        c, git = self.repo({"4": ["office/control.py"]})
        for a in ["origin claude/x", "origin claude/cw-task-5", "origin HEAD:claude/cw-task-5", "origin claude/x:claude/cw-task-4", "--all", "--tags origin", "origin abc123:refs/heads/claude/cw-task-4", "https://github.com/a/b HEAD", "", "origin", "origin HEAD claude/x", "-u origin HEAD 2>&1 claude/x", "origin HEAD >&2 --all", "origin HEAD > x claude/x", "origin claude/cw-task-49>x", "origin HEAD >'a;b' claude/x", "origin HEAD >\\\nf claude/x"]:
            self.assertEqual(self.ask("Bash", at=c, command="git push " + a), 2, a)
        for x in ["git -C /elsewhere push origin HEAD", "git -c a.b=c push origin HEAD", "%s && git push origin claude/x" % self.PUSH, "tee >(git push origin claude/x)", "echo > $(git push origin claude/x)", "# to >\ngit push origin claude/x", "sh <<E\n# <a@b>\ngit push origin claude/x\nE"]:
            self.assertEqual(self.ask("Bash", at=c, command=x), 2, x)
        (c / "AGENTS.md").write_text("2\n")
        for x in ["# to >\n%s", "# <a@b>\n%s", "tee >(%s)"]:
            self.assertEqual(self.ask("Bash", at=c, command=x % self.PUSH), 2, x)
        self.assertIn("Report it as blocked", self.ask("Bash", at=c, say=True, command=self.PUSH))
        c2, _ = self.repo({}, branch="other")
        subprocess.run(["git", "checkout", "-q", "main"], cwd=c2, check=True)
        self.assertEqual(self.ask("Bash", at=c2, command=self.PUSH), 2)
        (c.parent / "main").write_text(json.dumps({"object": {"sha": "0" * 40}}))  # main moved on and is not here yet
        advice = self.ask("Bash", at=c, say=True, command=self.PUSH)
        self.assertEqual(("git fetch origin main" in advice, "Report it as blocked" in advice), (True, False))

    def test_the_developers_instructions_lead_to_a_push_the_guard_can_check(self):
        """The fourth trial (#191) stopped here: the session's folder was on no branch and the work was in a second one."""
        said = (self.ROOT / ".claude/agents/developer.md").read_text()
        steps = [re.search("`(%s)`" % x, said)[1].replace("task-N", "task-4") for x in ("git fetch -q origin main && git switch -C [^`]*", "git switch claude/cw-task-N", "git fetch -q origin claude/cw-task-N && [^`]*")]
        c, git = self.repo({}, branch=None)
        do = lambda x: subprocess.run(x, shell=True, cwd=c, check=True, capture_output=True)
        git("worktree", "add", "-q", "-b", "claude/cw-task-4", "../w", "origin/main")
        self.assertIn("could not decide", self.ask("Bash", at=c, say=True, command="cd ../w; git push -u origin claude/cw-task-4"))
        git("worktree", "remove", "--force", "../w"), git("branch", "-qD", "claude/cw-task-4")
        do(steps[0])
        (c / "cw/a.py").write_text("2\n")
        self.assertEqual(self.ask("Bash", at=c, command="git add . && git commit -qm x && " + self.PUSH), 0)
        git("commit", "-qam", "x"), git("push", "-q", "-u", "origin", "HEAD")
        git("switch", "-q", "--detach")  # as QA leaves it
        self.assertEqual(self.ask("Bash", at=c, command=self.PUSH), 2)
        for x in steps[1:]:
            do(x)
            self.assertEqual((self.ask("Bash", at=c, command=self.PUSH), git("log", "-1", "--format=%s")), (0, "x"), x)

    def test_what_the_guard_cannot_decide_is_refused(self):
        for raw in ("", "{", "[]", '{"tool_name": "Bash", "tool_input": {}}', '{"tool_name": "Edit", "tool_input": {}}'):
            self.assertEqual((self.ask("", raw=raw), self.ask("", raw=raw, remote="")), (2, 0), raw)
        c, git = self.repo({"4": ["office/control.py"]}, gh="exec sleep 30")
        began = dt.datetime.now()
        self.assertIn("TimeoutError", self.ask("Edit", at=c, say=True, file_path=str(c / "office/control.py")))
        self.assertLess((dt.datetime.now() - began).total_seconds(), 9)  # the hook is cut off after 10 seconds, and would then let the call through
        (c / "office").rename(c / "x"), (c / ".git").rename(c / "g")
        self.assertEqual(self.ask("Bash", at=c, command=self.PUSH), 2)


if __name__ == "__main__":
    unittest.main()
