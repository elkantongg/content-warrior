"""The merge gate applies the founder's standing policy (issue #240). Synthetic data only; GitHub is the stand-in of office/test_office.py and git is a local remote."""
import argparse
import datetime as dt
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "office"))
import control as O  # noqa: E402
import test_office as T  # noqa: E402  (its classes are not imported by name, so that they do not run twice)

SHA, TASK = T.SHA, 9
PAGE, MODEL, NEW = "office/board/page.js", "office/board/model.js", "tests/test_office_new.py"
CHANGE, BEFORE, HEAD, LATER_COMMIT = "1" * 40, "0" * 40, "2" * 40, "3" * 40  # the commit on main that last changed the policy, the one before, the approved head
TODAY = dt.date(2026, 12, 20)


def policy(**k):
    return {"id": "office-1", "stream": "office", "routine": [PAGE, "office/board/scene.js", "office/board/board.css"],
            "approved": [MODEL, "office/ledger.js", "office/page_stub.js", "office/board/index.html", "office/test_office.py", "docs/office/DESIGN.md", "docs/office/TALK.md"],
            "max_files": 6, "max_lines": 400, "max_added": 2000, "max_merges_24h": 4, "until": "2026-12-30", **k}


def grants(entry, **k):
    return json.dumps({**({} if entry is None else {"standing": entry}), **k})


def file(name, status="modified", n=1, line="const a = 1;", **k):
    return {"filename": name, "status": status, "additions": n, "deletions": 0, "patch": "@@ -1 +1 @@\n+" + line, **k}


def task(*files, stream="office", label="cw:review", **k):
    return T.task_issue(", ".join(files or [PAGE]), stream=stream, label=label, **k)


def comment(text, at="10:30", who=O.FOUNDER, app={"slug": "claude"}, edited=None, n=None):
    day = "2026-12-20T%s:00Z"
    return {"id": n or abs(hash((text, at))) % 10**9, "body": text, "user": {"login": who}, "performed_via_github_app": app, "created_at": day % at, "updated_at": day % (edited or at)}


ECHO, GHOST = comment("CW-QA PASS " + SHA, n=501), comment("GHOST PASS " + SHA, "10:31", n=502)
APPROVE = comment("CW-APPROVE " + SHA[:12], "10:32", app=None, n=503)


class Hub(T.GitHub):
    def __init__(self, *found, entry=policy()):
        super().__init__(*found)
        self.main_head, self.recent, self.message, self.refuse_merge = "2026-12-20T09:00:00Z", [], "", False
        self.history = [CHANGE, BEFORE]
        self.merged_in = {CHANGE: [{"number": 242, "merged_at": "2026-12-19T00:00:00Z", "merge_commit_sha": CHANGE, "base": {"ref": "main"}, "head": {"sha": HEAD}}]}
        self.approval = [comment("CW-APPROVE " + HEAD, app=None)]
        self.blobs = {("office/grants.json", x): grants(entry) for x in ("main", CHANGE, HEAD)}
        self.blobs[("office/grants.json", BEFORE)] = "{}"
        self.changes = []  # the files of pull request 70

    def call(self, method, path, body):
        if "d" * 40 in path:  # a head that was pushed just now: no check and no test run yet
            return {"check_runs": []} if "check-runs" in path else {"workflow_runs": []} if "cw-tests" in path else {"commit": {"committer": {"date": "2026-12-20T10:34:00Z"}}}
        if path == "pulls/70/files?per_page=100":
            return self.changes
        if path == "commits/main":
            return {"commit": {"committer": {"date": self.main_head}}}
        if path == "commits?sha=main&path=office/grants.json&per_page=%d" % O.HISTORY:
            return [{"sha": x} for x in self.history[:O.HISTORY]]
        m = re.fullmatch(r"commits/(\w{40})/pulls", path)
        if m:
            return self.merged_in.get(m[1], [])
        if path == "issues/242/comments?per_page=100":
            return self.approval
        if re.fullmatch(r"commits\?sha=main&since=[\dT:Z-]+&per_page=100", path):
            return self.recent
        if path == "commits/" + "c" * 40:
            return {"commit": {"message": self.message}}
        if method == "PUT" and self.refuse_merge:
            raise RuntimeError("HTTP 405")
        return super().call(method, path, body)


class World(unittest.TestCase):
    setUp, later, world = T.Commands.setUp, T.Commands.later, T.Commands.world

    def do(self, *a, **env):
        return T.Commands.do(self, *a, **env)

    def hub_(self, *found, entry=policy()):
        self.hub = Hub(*found, entry=entry)
        p = mock.patch.object(O, "run", self.hub.run)
        p.start()
        self.addCleanup(p.stop)

    def ready(self, files=None, comments=(ECHO, GHOST), entry=policy(), named=None, records=("qa-engineer", "security-cost-auditor"), text=True, ref="claude/cw-task-9"):
        """Task 9 with pull request 7: claimed at 10:00, ECHO and GHOST at work at 10:20 and 10:22, verdicts 10:30 and 10:31, now 10:35."""
        files = [file(PAGE)] if files is None else files
        t = task(*(named or [f["filename"] for f in files]))
        O.run("git", "push", "-q", "origin", ":refs/heads/" + O.C["lock_branch"], ok=True)
        self.hub_(t, T.issue(10, "cw:queued"), entry=entry)
        tip = None
        claim = {"9": {"since": "2026-12-20T09:00:00Z", "runs": ["r"], **({"text": O.fingerprint(t["body"])} if text else {})}}
        for minute, agent in [(0, "developer")] + [(20 + 2 * i, a) for i, a in enumerate(records)]:
            self.now = dt.datetime(2026, 12, 20, 10, minute, tzinfo=dt.timezone.utc)
            tip = O.write_lock(tip, T.lock(state="held", issue=9, run="r", agent=agent, assigned=claim))
        self.now = dt.datetime(2026, 12, 20, 10, 35, tzinfo=dt.timezone.utc)
        self.hub.pr = T.pr(title="T", number=7, state="open", merged_at=None, base={"ref": "main"})
        self.hub.pr["head"]["ref"] = ref
        self.hub.pulls, self.hub.files, self.hub.checks = [self.hub.pr], files, [T.check()]
        self.hub.comments = {7: list(comments), 9: [comment("CW-RESULT review\n\nn", "10:33")]}

    def gate(self, switch="on+office", **env):
        before = len(self.hub.merges)
        g = self.do("gate", 7, CW_AUTOMERGE=switch, **env)[1]
        return g, len(self.hub.merges) - before

    def states(self):
        return [x["state"] for x in self.hub.statuses]

    def no_merge(self, **k):
        g, merged = self.gate(**k)
        self.assertEqual((merged, "success" in self.states()), (0, False), g["open"])
        return g

    def between(self, meanwhile):
        """Something happens between the gate's first look and its reading right before the merge."""
        real, seen = O.gate, []

        def gate(n):
            g = real(n)
            if not seen:
                seen.append(1)
                meanwhile()
            return g
        return mock.patch.object(O, "gate", gate)


class Policy(World):
    def test_each_malformed_or_stale_entry_is_none(self):
        self.assertIsNotNone(O.standing(policy(), TODAY))
        bad = [None, [], "x", {}, {**policy(), "extra": 1}, {k: v for k, v in policy().items() if k != "until"}]
        bad += [policy(id=""), policy(id=1), policy(id="a b"), policy(stream="product"), policy(routine="x"), policy(approved={}), policy(routine=[PAGE, 1]), policy(approved=[None]),
                policy(max_files=0), policy(max_files=True), policy(max_lines="400"), policy(max_added=1.5), policy(max_merges_24h=-1),
                policy(until="2026-12-19"), policy(until="2027-01-04"), policy(until="soon"), policy(until=5)]
        for x in bad:
            with self.subTest(x=x):
                self.assertIsNone(O.standing(x, TODAY))
        for until in ("2026-12-20", "2027-01-03"):  # today and 14 days ahead still count
            self.assertIsNotNone(O.standing(policy(until=until), TODAY), until)

    def test_the_code_caps_lists_and_limits(self):
        p = O.standing(policy(max_files=99, max_lines=10**6, max_added=10**6, max_merges_24h=99, routine=[PAGE, MODEL, "office/test_office.py", "office/control.py", NEW],
                              approved=["office/control.py", "docs/office/CHARTER.md", ".claude/hooks/cloud_guard.py", "office/grants.json", ".github/workflows/cw-gate.yml", "office/test_office.py"]), TODAY)
        self.assertEqual({k: p[k] for k in O.CAPS}, {"max_files": 6, "max_lines": 400, "max_added": 2000, "max_merges_24h": 4})
        self.assertEqual(p["routine"], [PAGE])
        self.assertEqual(set(p["approved"]), {PAGE, MODEL, "office/test_office.py"})
        self.assertEqual(O.standing(policy(max_files=1), TODAY)["max_files"], 1)
        for name, want in [(MODEL, "B"), ("office/test_office.py", "B"), ("office/control.py", "C"), ("docs/office/CHARTER.md", "C"), (".claude/hooks/cloud_guard.py", "C"), ("office/grants.json", "C")]:
            self.assertEqual(O.tier_of(p, T.pr(), [file(name)], task(name))[0], want, name)

    def test_the_founders_hand_on_the_change_that_last_touched_it(self):
        self.ready()
        self.assertEqual(self.gate()[1], 1)
        cases = [("no approval", lambda h: h.approval.clear()), ("by an app", lambda h: h.approval.__setitem__(0, comment("CW-APPROVE " + HEAD))),
                 ("edited", lambda h: h.approval.__setitem__(0, comment("CW-APPROVE " + HEAD, app=None, edited="10:40"))),
                 ("another commit", lambda h: h.approval.__setitem__(0, comment("CW-APPROVE " + BEFORE, app=None))),
                 ("a stranger", lambda h: h.approval.__setitem__(0, comment("CW-APPROVE " + HEAD, app=None, who="x"))),
                 ("the head held another policy", lambda h: h.blobs.__setitem__(("office/grants.json", HEAD), grants(policy(id="other")))),
                 ("main holds another than the newest change", lambda h: h.blobs.__setitem__(("office/grants.json", CHANGE), grants(policy(id="other")))),
                 ("no pull request", lambda h: h.merged_in.clear()),
                 ("a pull request into another branch", lambda h: h.merged_in[CHANGE][0]["base"].update(ref="x")),
                 ("not the commit that merged it", lambda h: h.merged_in[CHANGE][0].update(merge_commit_sha=BEFORE)),
                 ("never merged", lambda h: h.merged_in[CHANGE][0].update(merged_at=None)),
                 ("no history", lambda h: h.history.clear()),
                 ("changed too long ago to be seen", lambda h: (h.history.__setitem__(slice(None), [CHANGE] * O.HISTORY),))]
        for name, spoil in cases:
            with self.subTest(name):
                self.ready()
                spoil(self.hub)
                self.assertEqual(self.no_merge()["tier"], "C")

    def test_a_later_change_of_grants_alone_keeps_it_and_a_later_change_of_the_policy_needs_the_founder(self):
        self.ready()
        self.hub.history.insert(0, LATER_COMMIT)
        self.hub.blobs[("office/grants.json", LATER_COMMIT)] = self.hub.blobs[("office/grants.json", "main")] = grants(policy(), **{"9": []})
        self.assertEqual(self.gate()[1], 1)
        self.ready()
        self.hub.history.insert(0, LATER_COMMIT)
        self.hub.blobs[("office/grants.json", LATER_COMMIT)] = self.hub.blobs[("office/grants.json", "main")] = grants(policy(max_lines=1))
        self.assertEqual(self.no_merge()["tier"], "C")

    def test_without_a_policy_the_founder_merges_as_before(self):
        for name, entry in [("missing", None), ("expired", policy(until="2026-12-19")), ("unknown field", policy(extra=1))]:
            with self.subTest(name):
                self.ready(entry=entry, comments=(ECHO, GHOST))
                self.assertEqual(self.no_merge()["tier"], "C")
                self.hub.comments[7].append(APPROVE)
                self.assertEqual((self.gate()[1], self.states()[-1]), (0, "success"))  # the founder's approval opens the gate, and the founder merges
        self.ready()
        self.hub.blobs[("office/grants.json", "main")] = "not json"
        self.assertEqual(self.no_merge()["tier"], "C")


class Tiers(unittest.TestCase):
    P = O.standing(policy(), TODAY)

    def tier(self, files, named=None, **k):
        return O.tier_of(self.P, T.pr(), files, task(*(named or [f["filename"] for f in files]), **k))[0]

    def test_a(self):
        self.assertEqual(self.tier([file(PAGE), file("office/board/scene.js"), file("office/board/board.css", line="a { color: red }"), file(NEW, "added", 2000)]), "A")

    def test_b(self):
        for name, files in [("approved", [file(MODEL)]), ("page_stub.js", [file("office/page_stub.js")]), ("test_office.py", [file("office/test_office.py")]),
                            ("a changed existing test is never A", [file("office/test_office.py"), file(PAGE)]), ("a risky line", [file(PAGE, line="fetch(u)")]),
                            ("a risky removed line", [{**file(PAGE), "patch": "@@ -1 +1 @@\n-location.assign(u)"}]), ("risky css", [file("office/board/board.css", line="a { background: url(x) }")]),
                            ("unread", [{k: v for k, v in file(PAGE).items() if k != "patch"}]), ("too many lines", [file(PAGE, n=401)]),
                            ("too many test lines", [file(NEW, "added", 2001)]),
                            ("too many files", [file("tests/test_office_%d.py" % i, "added") for i in range(7)])]:
            with self.subTest(name):
                self.assertEqual(self.tier(files), "B")

    def test_c(self):
        for name, files, named in [("unnamed", [file(PAGE)], [MODEL]), ("unlisted", [file("office/control.py")], None), ("the charter", [file("docs/office/CHARTER.md")], None),
                                   ("unlisted beside listed", [file(PAGE), file("office/jsread.py")], None), ("removed", [file(PAGE, "removed")], None),
                                   ("renamed", [file(PAGE, "renamed", previous_filename=MODEL)], None), ("copied", [file(PAGE, "copied")], None),
                                   ("an existing new-style test", [file(NEW)], [PAGE]), ("a new test elsewhere", [file("tests/test_other.py", "added")], None),
                                   ("a test in a folder", [file("tests/test_office_a/b.py", "added")], None), ("no file", [], [PAGE])]:
            with self.subTest(name):
                self.assertEqual(self.tier(files, named), "C")
        self.assertEqual(self.tier([file(NEW)]), "B")  # #260, point 5: an existing office test that the task names
        for name, pr, t in [("another branch", {"ref": "office/x"}, task()), ("another task", {"ref": "claude/cw-task-8"}, task()), ("no task", {}, None),
                            ("a product task", {}, task(stream="product")), ("a stranger's", {}, task(who="stranger"))]:
            with self.subTest(name):
                p = T.pr()
                p["head"].update(pr)
                self.assertEqual(O.tier_of(self.P, p, [file(PAGE)], t)[0], "C")
        self.assertEqual(O.tier_of(None, T.pr(), [file(PAGE)], task())[0], "C")

    def test_what_is_an_office_change(self):
        for ref, files, t, want in [("office/x", [file("cw/a.py")], None, True), ("claude/cw-task-9", [file("cw/a.py")], task("cw/a.py"), True),
                                    ("claude/cw-task-9", [file("cw/a.py")], task(stream="product"), False), ("x", [file("cw/web/office.js")], None, False),
                                    ("x", [file("docs/archive/a.md")], None, False), ("x", [file("tests/test_w1a.py")], None, False), ("x", [file(NEW, "added")], None, True),
                                    ("x", [file("CLAUDE.md")], None, True), ("x", [file("docs/a.md", "renamed", previous_filename="office/control.py")], None, True),
                                    ("x", [file(".github/workflows/a.yml")], None, True)]:
            self.assertEqual(O.office_change(ref, files, t), want, (ref, files[0]["filename"]))


class Proof(World):
    def test_a_ready_change_of_tier_a_merges_and_turns_green_only_then(self):
        self.ready()
        g, merged = self.gate()
        self.assertEqual((g["tier"], merged, self.states()), ("A", 1, ["success"]))
        self.assertIn(("watch", {"ref": "main"}), self.hub.calls)

    def test_missing_failed_edited_or_other_commit_verdicts_block(self):
        other = "b" * 40
        cases = [("no ECHO", (GHOST,)), ("no GHOST", (ECHO,)), ("ECHO edited", (comment("CW-QA PASS " + SHA, edited="10:40"), GHOST)),
                 ("GHOST edited", (ECHO, comment("GHOST PASS " + SHA, edited="10:40"))), ("ECHO other commit", (comment("CW-QA PASS " + other), GHOST)),
                 ("GHOST other commit", (ECHO, comment("GHOST PASS " + other))), ("GHOST short commit", (ECHO, comment("GHOST PASS " + SHA[:12]))),
                 ("another form", (ECHO, comment("CW-SEC PASS " + SHA))),
                 ("ECHO edited before the hand-off", (comment("CW-QA PASS " + SHA, edited="10:32"), GHOST)), ("GHOST edited before the hand-off", (ECHO, comment("GHOST PASS " + SHA, edited="10:32"))),
                 ("ECHO from a stranger", (comment("CW-QA PASS " + SHA, who="stranger"), GHOST)), ("not the first line", (ECHO, comment("note\nGHOST PASS " + SHA))),
                 ("more on the line", (ECHO, comment("GHOST PASS %s but no" % SHA))), ("a stranger's", (ECHO, comment("GHOST PASS " + SHA, who="stranger"))),
                 ("ECHO failed", (ECHO, GHOST, comment("CW-QA FAIL " + SHA))), ("GHOST failed", (ECHO, GHOST, comment("GHOST FAIL " + SHA))),
                 ("GHOST failed, short", (ECHO, GHOST, comment("GHOST FAIL " + SHA[:8]))), ("GHOST failed, older form", (ECHO, GHOST, comment("GHOST verdict: fail\ncommit: " + SHA))),
                 ("an edited fail", (ECHO, GHOST, comment("GHOST FAIL " + SHA, edited="10:40"))), ("an edited ECHO fail", (ECHO, GHOST, comment("CW-QA FAIL " + SHA, edited="10:40")))]
        for name, comments in cases:
            with self.subTest(name):
                self.ready(comments=comments)
                g = self.no_merge()
                self.assertEqual(g["state"] == "failure", "fail" in name, g["open"])
        for form in ("GHOST PASS %s\n\nfine" % SHA, "GHOST verdict: pass\r\ncommit: %s\r\n" % SHA):
            with self.subTest(form=form):
                self.ready(comments=(ECHO, comment(form, "10:31")))
                self.assertEqual(self.gate()[1], 1)

    def test_github_must_say_that_it_fits_main(self):
        for fits in (None, False):
            self.ready()
            self.hub.pr["mergeable"] = fits
            with mock.patch.object(O.time, "sleep"):
                self.no_merge()

    def test_a_draft_waits_also_when_all_else_is_there(self):
        for files, comments in [([file(PAGE)], (ECHO, GHOST)), ([file("office/control.py")], (ECHO, GHOST, APPROVE))]:
            self.ready(files=files, comments=comments)
            self.hub.pr["draft"] = True
            g = self.no_merge()
            self.assertEqual((g["state"], g["open"]), ("pending", ["still a draft"]))

    def test_each_checker_needs_a_record_of_the_check(self):
        for name, records in [("no ECHO", ("security-cost-auditor",)), ("no GHOST", ("qa-engineer",)), ("neither", ())]:
            with self.subTest(name):
                self.ready(records=records)
                self.no_merge()
        self.ready(comments=(comment("CW-QA PASS " + SHA, "10:10"), GHOST))  # the verdict before ECHO was at work
        self.no_merge()

    def test_tests_must_be_newer_than_any_change_of_main(self):
        for switch in ("on+office", "on", "off"):
            with self.subTest(switch):
                self.ready()
                self.hub.main_head = "2026-12-20T10:06:00Z"  # an office file alone moved main: the old four product paths did not
                self.assertIn("tests are older than main", self.no_merge(switch=switch)["open"])
                self.assertEqual(self.hub.calls, [] if switch == "off" else [("tests", {"ref": "claude/cw-task-9", "inputs": {"pr": "7"}})])
        self.ready(comments=(ECHO, GHOST, APPROVE), files=[file("office/control.py")])
        self.hub.main_head = "2026-12-20T10:06:00Z"
        self.assertEqual(self.no_merge()["state"], "pending")  # an approval replaces no test
        for checks in ([], [T.check("failure")]):
            self.ready(comments=(ECHO, GHOST, APPROVE), files=[file("office/control.py")])
            self.hub.checks = checks
            self.no_merge()

    def test_the_founders_approval_replaces_neither_verdict_nor_record(self):
        for name, comments, records in [("no GHOST", (ECHO, APPROVE), ("qa-engineer", "security-cost-auditor")), ("no record", (ECHO, GHOST, APPROVE), ())]:
            with self.subTest(name):
                self.ready(files=[file(MODEL)], comments=comments, records=records)
                self.no_merge()

    def test_a_direct_c_branch_needs_no_claim_record_but_all_the_rest(self):
        self.ready(files=[file("office/control.py")], comments=(ECHO, GHOST, APPROVE), records=(), text=False, ref="office/fix")
        g, merged = self.gate()
        self.assertEqual((g["tier"], g["state"], merged, self.states()), ("C", "success", 0, ["success"]))
        self.ready(files=[file("office/control.py")], comments=(ECHO, APPROVE), records=(), ref="office/fix")
        self.assertEqual(self.no_merge()["state"], "pending")
        self.ready(files=[file("office/control.py")], comments=(ECHO, GHOST), records=(), ref="office/fix")
        self.assertEqual(self.no_merge()["state"], "pending")

    def test_a_c_change_without_echos_pass_stays_pending_also_with_ghost_and_the_approval(self):
        self.ready(files=[file("office/control.py")], comments=(GHOST, APPROVE), records=(), ref="office/fix")
        g = self.no_merge()
        self.assertEqual((g["tier"], g["state"], self.states()), ("C", "pending", ["pending"]))

    def test_approval_for_b_is_the_founders_own(self):
        for name, approval, merged in [("by hand", APPROVE, 1), ("by an app", comment("CW-APPROVE " + SHA), 0),
                                       ("edited", comment("CW-APPROVE " + SHA, app=None, edited="10:40"), 0), ("another commit", comment("CW-APPROVE " + "b" * 40, app=None), 0)]:
            with self.subTest(name):
                self.ready(files=[file(MODEL)], comments=(ECHO, GHOST, approval))
                self.assertEqual(self.gate()[1], merged)

    def test_before_the_hand_off_nothing_merges_and_nobody_is_asked(self):
        for label, later in (("cw:active", True), ("cw:blocked", False), ("cw:held", False)):
            with self.subTest(label):
                self.ready(files=[file(MODEL)], comments=(ECHO, GHOST, APPROVE))
                self.hub.issues[9]["labels"] = [{"name": "cw:task"}, {"name": label}]
                self.assertEqual(O.LATER in self.no_merge()["open"], later)
        self.ready()
        self.hub.issues[9]["state"] = "closed"
        self.no_merge()


class Switches(World):
    def test_office_changes_merge_only_with_both_switches(self):
        for name, switch, env, live, merged in [("on+office", "on+office", {}, "on", 1), ("on", "on", {}, "on", 0), ("off", "off", {}, "on", 0), ("one task", "#9 until 2026-12-20T12:00Z", {}, "on", 0),
                                                ("office off", "on+office", {"CW_OFFICE": "off"}, "on", 0), ("off at GitHub by now", "on+office", {}, "off", 0),
                                                ("not readable there", "on+office", {}, None, 1)]:
            with self.subTest(name):
                self.ready()
                self.hub.switch = live
                g, got = self.gate(switch, **env)
                self.assertEqual((got, "success" in self.states()), (merged, bool(merged)), name)
                if not merged:
                    self.assertEqual(self.states()[-1], "pending")

    def test_product_changes_are_as_before_under_every_switch(self):
        for switch, merged in [("on+office", 1), ("on", 1), ("off", 0)]:
            with self.subTest(switch):
                T.Commands.checked(self, [T.f("docs/NEW_ACCEPTANCE.md")], [T.QA])
                self.assertEqual((self.gate(switch)[1], self.states()), (merged, ["success"]))

    def test_the_fifth_merge_in_24_hours_waits(self):
        made = lambda hours, text="CW-POLICY office-1 tier A": {"commit": {"message": "t (#1)\n\n" + text, "committer": {"date": (dt.datetime(2026, 12, 20, 10, 35) - dt.timedelta(hours=hours)).isoformat() + "Z"}}}
        for name, recent, merged in [("three", [made(1)] * 3, 1), ("four", [made(1)] * 4, 0), ("four, one a day old", [made(1)] * 3 + [made(24)], 1),
                                     ("others do not count", [made(1, "plain")] * 9, 1), ("over a page", [made(1, "plain")] * 100 + [made(1)] * 4, 0)]:
            with self.subTest(name):
                self.ready()
                self.hub.recent = recent
                self.assertEqual((self.gate()[1], "success" in self.states()), (merged, bool(merged)))
        self.ready(entry=policy(max_merges_24h=1))
        self.hub.recent = [made(1)]
        self.no_merge()

    def test_everything_is_read_again_right_before_the_merge(self):
        cases = [("a late ECHO fail", lambda: self.hub.comments[7].append(comment("CW-QA FAIL " + SHA, "10:34"))),
                 ("a late GHOST fail", lambda: self.hub.comments[7].append(comment("GHOST FAIL " + SHA, "10:34"))),
                 ("main moved", lambda: setattr(self.hub, "main_head", "2026-12-20T10:34:00Z")),
                 ("the text changed", lambda: self.hub.issues[9].update(body=self.hub.issues[9]["body"] + "x")),
                 ("the policy ended", lambda: self.hub.approval.clear()),
                 ("the count filled", lambda: self.hub.recent.extend([{"commit": {"message": "CW-POLICY x", "committer": {"date": "2026-12-20T10:00:00Z"}}}] * 4)),
                 ("blocked", lambda: self.hub.events.update({9: [{"event": "labeled", "label": {"name": "cw:blocked"}}]})),
                 ("closed and reopened", lambda: self.hub.events.update({9: [{"event": "closed"}]})),
                 ("switched off", lambda: setattr(self.hub, "switch", "off")),
                 ("another head", lambda: self.hub.pr["head"].update(sha="d" * 40)),
                 ("unreadable records", lambda: setattr(self.hub, "fails", "commits/main")),
                 ("unreadable events", lambda: setattr(self.hub, "fails", "issues/9/events"))]
        for name, meanwhile in cases:
            with self.subTest(name):
                self.ready()
                self.hub.pr["head"]["sha"] = SHA
                with self.between(meanwhile):
                    g, merged = self.gate()
                self.assertEqual((merged, "success" in self.states(), bool(g["ended"])), (0, False, True), name)
                self.assertIn(self.states()[-1], ("pending", "failure"))

    def test_only_the_commit_that_was_checked_first_is_merged(self):
        self.ready()
        real, seen = O.gate, []

        def gate(n):
            seen.append(1)
            return {**real(n), **({"sha": "d" * 40} if len(seen) > 1 else {})}
        with mock.patch.object(O, "gate", gate):
            self.no_merge()

    def test_a_switch_turned_off_while_the_records_are_read_counts(self):
        self.ready()
        real, seen = O.gate, []

        def gate(n):
            g = real(n)
            seen.append(1)
            if len(seen) > 1:
                self.hub.switch = "off"
            return g
        with mock.patch.object(O, "gate", gate):
            self.no_merge()

    def test_a_failed_merge_call_takes_the_green_away(self):
        self.ready()
        self.hub.refuse_merge = True
        with self.assertRaises(RuntimeError):
            self.gate()
        self.assertEqual((self.states(), self.hub.merges), (["success", "pending"], []))


class Text(World):
    def test_a_claim_records_the_hash_of_the_text_and_a_restart_keeps_the_first(self):
        self.hub_({**T.issue(1, "cw:go"), "body": T.body()})
        a = self.do("claim")[1]
        first = O.read_lock()[1]["assigned"]["1"]["text"]
        self.assertEqual(first, O.fingerprint(T.body()))
        self.hub.issues[1]["body"] = T.body(more="more\n")
        self.later(minutes=O.LIM["stale_min"])
        self.do("watch")
        b = self.do("claim")[1]
        self.assertNotEqual(a["run"], b["run"])
        self.assertEqual(O.read_lock()[1]["assigned"]["1"]["text"], first)
        self.assertNotEqual(first, O.fingerprint(self.hub.issues[1]["body"]))

    def test_line_ends_are_no_change(self):
        self.assertEqual(O.fingerprint("a\r\nb"), O.fingerprint("a\nb"))
        self.assertNotEqual(O.fingerprint("a\nb"), O.fingerprint("a\nc"))

    def test_a_changed_text_stops_the_merge_and_is_told_once(self):
        self.ready()
        self.hub.issues[9]["body"] += "one more file\n"
        self.hub.author = "github-actions[bot]"
        self.no_merge()
        self.no_merge()
        told = [c["body"] for c in self.hub.comments[7] if c["body"].startswith("CW-CHANGED")]
        self.assertEqual(len(told), 1)
        self.assertIn("@" + O.FOUNDER, told[0])

    def test_a_changed_text_is_told_also_where_the_edit_made_the_change_c(self):
        self.ready()
        self.hub.issues[9]["body"] = self.hub.issues[9]["body"].replace(PAGE, MODEL)
        self.hub.author = "github-actions[bot]"
        self.assertEqual(self.no_merge()["tier"], "C")
        self.assertEqual(sum(c["body"].startswith("CW-CHANGED") for c in self.hub.comments[7]), 1)

    def test_no_recorded_text_no_merge(self):
        self.ready(text=False)
        g = self.no_merge()
        self.assertEqual((g["tier"], g["risk_reasons"]), ("C", ["no claim records the text of its task"]))
        self.hub.comments[7].append(APPROVE)
        self.assertEqual((self.gate()[1], self.states()[-1]), (0, "success"))


class Notices(World):
    def notice(self):
        self.hub.comments[9].append(comment("CW-NOTICE @x", "10:34", who="github-actions[bot]"))

    def test_a_notice_ends_neither_a_nor_b(self):
        self.ready(comments=(ECHO,))
        self.notice()
        self.no_merge()
        self.hub.comments[7].append(GHOST)  # notice before GHOST's verdict
        self.assertEqual(self.gate()[1], 1)
        self.ready(files=[file(MODEL)])
        self.notice()
        self.no_merge()
        self.hub.comments[7].append(APPROVE)  # notice, then approval
        self.assertEqual(self.gate()[1], 1)

    def test_closing_blocking_or_a_late_fail_end_it_for_good(self):
        for name, spoil in [("blocked", lambda: self.hub.events.update({9: [{"event": "labeled", "label": {"name": "cw:blocked"}}]})),
                            ("closed", lambda: self.hub.events.update({9: [{"event": "closed"}]})),
                            ("a later GHOST fail on another commit", lambda: self.hub.comments[7].append(comment("GHOST FAIL " + "b" * 40, "10:34"))),
                            ("a later ECHO fail on another commit", lambda: self.hub.comments[7].append(comment("CW-QA FAIL " + "b" * 40, "10:34"))),
                            ("GHOST's last word at the hand-off was a fail", lambda: self.hub.comments[7].append(comment("GHOST FAIL " + "b" * 40, "10:32")))]:
            with self.subTest(name):
                self.ready()
                spoil()
                self.assertIsNotNone(O.ended(9))
                self.no_merge()
        self.ready()
        self.assertIsNone(O.ended(9))

    def test_after_the_permission_ended_the_founder_still_approves_and_merges(self):
        self.ready(files=[file(MODEL)], comments=(ECHO, GHOST, APPROVE))
        self.hub.events[9] = [{"event": "closed"}]
        g, merged = self.gate()
        self.assertEqual(merged, 0)
        self.assertEqual((g["tier"], g["risk_reasons"]), ("C", ["its permission to merge by the gate ended: its task was blocked or closed"]))
        self.assertEqual(self.states()[-1], "success")

    def test_each_checkers_last_verdict_at_the_hand_off_counts_for_itself(self):
        self.ready(comments=(GHOST, comment("GHOST FAIL " + "b" * 40, "10:31"), comment("CW-QA PASS " + SHA, "10:32")))
        self.assertEqual(O.ended(9), "GHOST's last verdict at the hand-off was a fail")

    def test_a_product_task_still_ends_on_a_notice(self):
        T.Commands.checked(self, [T.f("docs/NEW_ACCEPTANCE.md")], [T.QA])
        self.hub.comments[9].append(comment("CW-NOTICE @x", "10:34", who="github-actions[bot]"))
        self.assertEqual(O.ended(9), "the founder was told")

    def test_an_approved_b_counts_as_merging_by_itself_and_an_unapproved_one_is_told(self):
        for name, comments, switch, itself in [("approved", (ECHO, GHOST, APPROVE), "on+office", True), ("not approved", (ECHO, GHOST), "on+office", False),
                                               ("approval by an app", (ECHO, GHOST, comment("CW-APPROVE " + SHA)), "on+office", False),
                                               ("switch on alone", (ECHO, GHOST, APPROVE), "on", False), ("failed", (ECHO, GHOST, APPROVE, comment("GHOST FAIL " + SHA)), "on+office", False)]:
            with self.subTest(name):
                self.ready(files=[file(MODEL)], comments=comments)
                O.LOOKED.clear()
                with mock.patch.dict(os.environ, {"CW_AUTOMERGE": switch}):
                    self.assertEqual(O.merges_itself(9), itself)
                self.hub.author = "github-actions[bot]"
                self.do("notify", 9, GITHUB_ACTIONS="true", CW_AUTOMERGE=switch)
                self.assertEqual(sum(c["body"].startswith("CW-NOTICE") for c in self.hub.comments[9]), 0 if itself else 1)

    def test_the_time_of_a_late_approval_counts_from_the_approval(self):
        self.ready(files=[file(MODEL)], comments=(ECHO, GHOST, comment("CW-APPROVE " + SHA, "13:00", app=None)))
        self.now = dt.datetime(2026, 12, 20, 13, 5, tzinfo=dt.timezone.utc)
        O.LOOKED.clear()
        with mock.patch.dict(os.environ, {"CW_AUTOMERGE": "on+office"}):
            self.assertTrue(O.merges_itself(9))
        self.later(hours=2)
        O.LOOKED.clear()
        with mock.patch.dict(os.environ, {"CW_AUTOMERGE": "on+office"}):
            self.assertFalse(O.merges_itself(9))


class Audit(World):
    def test_the_gates_commit_and_cw_merged_name_policy_tier_commit_verdicts_and_count(self):
        self.ready()
        self.hub.recent = [{"commit": {"message": "x\n\nCW-POLICY office-1 tier A", "committer": {"date": "2026-12-20T10:00:00Z"}}}]
        self.assertEqual(self.gate()[1], 1)
        line = self.hub.merges[0]["commit_message"]
        self.assertEqual(line, "CW-POLICY office-1 tier A commit %s ECHO pass 501 GHOST pass 502 merges used 2 of 4" % SHA)
        self.hub.message, self.hub.author = "T (#7)\n\n" + line, "github-actions[bot]"
        self.hub.pr.update(state="closed", merged_at="2026-12-20T10:36:00Z", merge_commit_sha="c" * 40, merged_by={"login": "github-actions[bot]"})
        self.do("watch", CW_AUTOMERGE="on+office")
        told = [c["body"] for c in self.hub.comments[9] if c["body"].startswith("CW-MERGED")]
        self.assertEqual(len(told), 1)
        self.assertIn("CW-MERGED #7 as cccccccccccc\n\n" + line, told[0])

    def test_before_an_approval_the_gates_word_names_the_files_and_changed_tests(self):
        self.ready(files=[file(MODEL), file("office/test_office.py")])
        self.hub.author = "github-actions[bot]"
        g = self.no_merge()
        self.no_merge()
        said = [c["body"] for c in self.hub.comments[7] if c["body"].startswith("CW-GATE " + SHA)]
        self.assertEqual(len(said), 1)
        for text in (said[0], "; ".join(g["open"])):
            self.assertIn("task names: %s, office/test_office.py; changed existing tests: office/test_office.py" % MODEL, text)


class Start(World):
    def unmet(self, files, opened=None, entry=policy(), spoil=None):
        self.hub_(entry=entry)
        if spoil:
            spoil()
        self.now = dt.datetime(2026, 12, 20, tzinfo=dt.timezone.utc)
        t = {**T.issue(9), "body": T.body(files=", ".join(files))}
        g = {**({} if entry is None else {"standing": entry}), **({} if opened is None else {"9": opened})}
        return [c for c, _ in O.unmet(t, g)]

    def test_a_and_b_start_without_a_grant_and_c_needs_its_exact_one(self):
        self.assertEqual(self.unmet([PAGE, MODEL, NEW, "docs/office/TALK.md"]), [])
        self.assertEqual(self.unmet([PAGE], opened=[PAGE]), [])
        self.assertEqual(self.unmet(["office/control.py", PAGE]), ["grant"])
        self.assertEqual(self.unmet(["office/control.py", PAGE], opened=["office/control.py"]), [])
        self.assertEqual(self.unmet(["office/control.py"], opened=["office/control.py", MODEL]), ["grant"])
        self.assertEqual(self.unmet(["docs/office/CHARTER.md"]), ["grant"])

    def test_without_a_policy_every_closed_file_needs_its_grant(self):
        for name, entry, spoil in [("none", None, None), ("expired", policy(until="2026-12-19"), None), ("not approved", policy(), lambda: self.hub.approval.clear())]:
            with self.subTest(name):
                self.assertEqual(self.unmet([PAGE], entry=entry, spoil=spoil), ["grant"])
                self.assertEqual(self.unmet([PAGE], opened=[PAGE], entry=entry, spoil=spoil), [])

    def test_a_policy_that_cannot_be_read_waits(self):
        self.assertEqual(self.unmet([PAGE], spoil=lambda: setattr(self.hub, "fails", "commits?sha=main&path=office")), ["unread"])


class Verdict(World):
    deliver, delivery = T.Commands.deliver, T.Commands.delivery

    def claimed(self, files=PAGE):
        """A task claimed at 09:00 with a pull request whose head is SHA, committed at 10:00."""
        self.now = dt.datetime(2026, 12, 20, 9, 0, tzinfo=dt.timezone.utc)
        O.run("git", "push", "-q", "origin", ":refs/heads/" + O.C["lock_branch"], ok=True)
        self.hub_({**T.issue(1, "cw:go"), "body": T.body(files=files)}, T.issue(2, "cw:queued"))
        a = self.do("claim")[1]
        self.hub.pulls = [{"number": 70, "state": "open", "merged_at": None, "user": {"login": O.FOUNDER}, "base": {"ref": "main"}, "head": {"ref": "claude/cw-task-1", "sha": SHA}}]
        self.now = dt.datetime(2026, 12, 20, 10, 40, tzinfo=dt.timezone.utc)
        return a["run"]

    def finish(self, run_, result="review"):
        return self.do("finish", "--run", run_, "--result", result, "--note", "n")

    def test_review_is_refused_without_ghosts_verdict_in_the_one_form(self):
        for name, c in [("none", None), ("another name", comment("CW-SEC PASS " + SHA)), ("another form", comment("GHOST verdict: pass\ncommit: " + SHA)),
                        ("short commit", comment("GHOST PASS " + SHA[:12])), ("another commit", comment("GHOST PASS " + "b" * 40)), ("edited", comment("GHOST PASS " + SHA, edited="10:40")),
                        ("a stranger", comment("GHOST PASS " + SHA, who="stranger")), ("not the first line", comment("x\nGHOST PASS " + SHA))]:
            with self.subTest(name):
                run_ = self.claimed()
                self.hub.comments[70] = [c] if c else []
                before = O.read_lock(), json.dumps(self.hub.issues), json.dumps(self.hub.comments)
                with self.assertRaises(SystemExit) as e:
                    self.finish(run_)
                self.assertIn(O.FORM_GHOST, str(e.exception))
                self.assertEqual((O.read_lock(), json.dumps(self.hub.issues), json.dumps(self.hub.comments)), before)

    def test_a_later_claim_keeps_the_text_that_was_handed_over(self):
        run_ = self.claimed()
        first = O.fingerprint(self.hub.issues[1]["body"])
        self.hub.comments[70] = [comment("GHOST PASS " + SHA)]
        self.assertEqual(self.finish(run_)[1]["next"], 2)
        other = self.do("claim")[1]  # another task runs and falls silent: the record outlives recovery and its finish
        self.later(minutes=O.LIM["stale_min"])
        self.do("watch")
        other = self.do("claim")[1]
        self.assertEqual(self.do("finish", "--run", other["run"], "--result", "blocked", "--note", "n")[0], 0)
        self.hub.issues[1].update(state="open", labels=[{"name": "cw:task"}, {"name": "cw:go"}], body=T.body(files=PAGE, more="more\n"))
        self.assertEqual(self.do("claim")[1]["issue"], 1)
        self.assertEqual(O.read_lock()[1]["assigned"]["1"]["text"], first)

    def test_a_finish_that_stopped_half_way_keeps_the_text(self):
        run_ = self.claimed()
        first = O.fingerprint(self.hub.issues[1]["body"])
        self.hub.comments.setdefault(1, []).append(comment("CW-RESULT review\n\nn", "10:30"))  # written, then the finish stopped: the claim was not freed
        self.later(minutes=O.LIM["stale_min"])
        self.do("watch")
        self.hub.issues[1]["body"] += "more\n"
        self.assertEqual(self.do("claim")[1]["issue"], 1)
        self.assertEqual(O.read_lock()[1]["assigned"]["1"]["text"], first)

    def test_the_right_one_is_accepted(self):
        for text in ("GHOST PASS " + SHA, "GHOST FAIL %s\n\nwhy" % SHA):
            with self.subTest(text):
                run_ = self.claimed()
                self.hub.comments[70] = [comment(text)]
                self.assertEqual(self.finish(run_)[1]["finished"], 1)

    def product(self, *changes):
        run_ = self.claimed("cw/a.py")
        self.hub.issues[1]["body"] = T.body(files="cw/a.py", stream="product")
        self.hub.changes = list(changes)
        return run_

    def refused(self, run_, link=()):
        before = O.read_lock(), json.dumps(self.hub.issues), json.dumps(self.hub.comments)
        with self.assertRaises(SystemExit) as e:
            self.do("finish", "--run", run_, "--result", "review", "--note", "n", *link)
        self.assertIn(O.FORM_GHOST, str(e.exception))
        self.assertEqual((O.read_lock(), json.dumps(self.hub.issues), json.dumps(self.hub.comments)), before)

    def test_every_office_change_of_the_gate_needs_the_verdict(self):
        for name, files in [("a document outside the office", "docs/DOCS_MAP.md"), ("a tool", "tools/x.py"), ("product files", "cw/a.py")]:
            with self.subTest("office stream, " + name):
                self.refused(self.claimed(files))
        for name, change in [("an office file", file("office/control.py")), ("a new office test", file(NEW, "added")),
                             ("an office file under its old name", file("docs/a.md", "renamed", previous_filename="office/jsread.py"))]:
            with self.subTest("a product task touches " + name):
                self.refused(self.product(file("cw/a.py"), change))

    def test_the_verdict_is_looked_for_on_a_merged_and_on_a_second_open_pull_request(self):
        run_ = self.claimed()
        self.hub.pulls[0].update(state="closed", merged_at="2026-12-20T10:30:00Z")
        self.refused(run_, ("--link", "https://github.com/%s/pull/70" % O.REPO))
        run_ = self.claimed("none")  # delivered by comment, with a pull request open beside it
        link = self.delivery(1, run_)
        self.refused(run_, ("--link", link))

    def test_a_product_change_and_a_blocked_one_need_none(self):
        run_ = self.product(file("cw/a.py"))
        self.assertEqual(self.finish(run_)[1]["finished"], 1)
        run_ = self.claimed()
        self.assertEqual(self.finish(run_, "blocked")[1]["finished"], 1)


class Selected(unittest.TestCase):
    def test_every_office_test_on_main_runs_for_every_change(self):
        with tempfile.TemporaryDirectory() as d:
            for p in ("office", "tests"):
                (Path(d) / p).mkdir()
            for name in ("test_w1a", "test_office_old", "test_x", "test_officex"):
                (Path(d) / "tests" / (name + ".py")).write_text("")
            with mock.patch.object(O, "__file__", d + "/office/control.py"), mock.patch.object(O, "run", return_value=mock.Mock(stdout="docs/a.md\0")):
                jobs = O.cmd_select(argparse.Namespace(base="base", all=False))["include"]
            self.assertEqual(sorted(m for j in jobs for m in j["modules"].split()), ["tests.test_office_old", "tests.test_w1a"])


class InstalledGuard(unittest.TestCase):
    """The guard that is in place, unchanged: what the standing policy opens to a run."""
    ROOT, FILE, PUSH, ask, repo = T.Guard.ROOT, T.Guard.ROOT / ".claude/hooks/cloud_guard.py", T.Guard.PUSH, T.Guard.ask, T.Guard.repo
    FILES = [PAGE, MODEL, "office/test_office.py", "docs/office/TALK.md", "office/control.py", "docs/office/CHARTER.md", "office/grants.json", ".claude/hooks/cloud_guard.py", "office/ledger.js"]

    def opened(self, entry, named, grant=None):
        c, _ = self.repo({**({} if entry is None else {"standing": entry}), **(grant or {})})
        task_file = c.parent / "task"
        t = json.loads(task_file.read_text())
        t["body"] = "Stream: office\n\nFiles: " + ", ".join(named)
        task_file.write_text(json.dumps(t))
        return [p for p in self.FILES if self.ask("Edit", at=c, file_path=str(c / p)) == 0]

    def live(self, **k):
        today = dt.datetime.now(dt.timezone.utc).date()
        return policy(**{"until": str(today + dt.timedelta(days=10)), "approved": [MODEL, "office/test_office.py", "docs/office/TALK.md", "office/control.py",
                                                                                   "docs/office/CHARTER.md", "office/grants.json", ".claude/hooks/cloud_guard.py"], **k})

    def test_only_files_both_named_and_listed_and_never_the_gates_code(self):
        self.assertEqual(self.opened(self.live(), self.FILES), [PAGE, MODEL, "office/test_office.py", "docs/office/TALK.md"])  # ledger.js is not listed
        self.assertEqual(self.opened(self.live(), [MODEL, "office/control.py"]), [MODEL])  # listed but not named
        self.assertEqual(self.opened(self.live(), ["office/control.py"], grant={"4": ["office/control.py"]}), ["office/control.py"])  # by grant only

    def test_nothing_when_expired_or_malformed(self):
        today = dt.datetime.now(dt.timezone.utc).date()
        for name, entry in [("missing", None), ("expired", self.live(until=str(today - dt.timedelta(days=1)))), ("too far", self.live(until=str(today + dt.timedelta(days=15)))),
                            ("unknown field", self.live(extra=1)), ("no list", self.live(routine="x")), ("limit", self.live(max_files=0)), ("stream", self.live(stream="product"))]:
            with self.subTest(name):
                self.assertEqual(self.opened(entry, self.FILES), [])


if __name__ == "__main__":
    unittest.main()
