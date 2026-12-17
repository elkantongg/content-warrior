"""F4-C consolidated acceptance, server side and runners: A1-A6, T1-T10 (docs/F4C_FINAL_ACCEPTANCE.md). Synthetic records and made-up programs only.
No program is given the name of a founder application here: such rows are put into the process list that the code under test reads."""
import contextlib
import io
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

REPO_ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO_), str(REPO_ / "tests")]
import run_regression as rr  # noqa: E402
import run_targeted as rt  # noqa: E402
import supervise as S  # noqa: E402
from cw.overview import Overview  # noqa: E402
from tests import test_f4c3 as F3  # noqa: E402

text = F3.text


class Authority(F3.Base):
    link, plan, save_plan, conversation = F3.Links.link, F3.Links.plan, F3.Links.save_plan, F3.Links.conversation

    def setUp(self):
        super().setUp()
        self.L = F3.moodlinks.Links(self.a.store)

    def prod(self, lid):
        return self.L.get(self.a.A, self.a.pA, lid)["production"]

    def decide(self, m, kind, n):
        return self.a.boards.decide(self.a.A, self.a.pA, m["id"], {"kind": kind, "revision": n})

    def test_a1_approval_elsewhere_does_not_move_the_link(self):
        a = self.a
        m, pl = self.make(text(1, "first")), self.plan()
        q = self.link(m, "shot", pl["id"], "sh_one001")
        row = a.q("SELECT * FROM moodboard_links")
        self.save(m, items=[text(1, "second")])
        self.decide(m, "approved", 2)
        want = {"revision": 1, "approved": False, "standing": "exploring", "label": "revision 1, exploring", "latest_approved": 2}
        self.assertEqual(self.prod(q["id"]), want)
        self.assertEqual([x["production"] for x in self.L.list(a.A, a.pA, plan=pl["id"])], [want])
        self.assertEqual([x["production"] for x in Overview(a.store).project(a.A, a.pA)["moodboards"]["links"]], [want])
        self.assertEqual(a.q("SELECT * FROM moodboard_links"), row)

    def test_a2_standing_of_the_linked_revision(self):
        m, pl = self.make(text(1, "first")), self.plan()
        q = self.link(m, "shot", pl["id"], "sh_one001")
        is_ = lambda s, ok, latest: self.assertEqual((self.prod(q["id"])["standing"], self.prod(q["id"])["approved"], self.prod(q["id"])["latest_approved"], self.prod(q["id"])["revision"]), (s, ok, latest, 1))  # noqa: E731
        is_("exploring", False, None)
        self.decide(m, "approved", 1)
        is_("approved", True, None)
        self.assertEqual(self.prod(q["id"])["label"], "approved revision 1")
        self.save(m, items=[text(1, "second")])  # edited since
        is_("approved", True, None)
        self.decide(m, "approved", 2)
        is_("approval_replaced", False, 2)
        self.decide(m, "approval_withdrawn", 2)
        is_("approval_replaced", False, None)
        m3 = self.make(text(1, "other"))
        q = self.link(m3, "card", pl["id"], "sb_card000")
        self.decide(m3, "approved", 1)
        self.decide(m3, "approval_withdrawn", 1)
        is_("approval_withdrawn", False, None)
        self.save(m3, items=[text(1, "newer")])
        self.decide(m3, "approved", 2)
        is_("approval_withdrawn", False, 2)

    def test_a3_a4_a5_renewal_is_the_only_way_and_history_stays(self):
        a = self.a
        m, pl, cv = self.make(text(1, "first"), language={"lighting": {"text": "one window"}}), self.plan(), self.conversation()
        pl = a.plans.approve(a.A, a.pA, pl["id"], pl["revision"])
        q, talk = self.link(m, "shot", pl["id"], "sh_one001", note="hands"), self.link(m, "conversation", cv)
        m2 = self.save(m, language={"lighting": {"text": "two windows"}})
        self.decide(m, "approved", 2)
        self.save(m2, language={"lighting": {"text": "three windows"}})
        others = lambda: [a.q(f"SELECT * FROM {t}") for t in ("plans", "plan_revisions", "messages", "conversations", "moodboard_revisions")]  # noqa: E731
        before, old = others(), a.q("SELECT id, board_revision, target_digest, target_label, note, created_at FROM moodboard_links WHERE id=?", q["id"])
        take = lambda n: self.L.adopt(a.A, a.pA, m["id"], {"revision": n, "note": "lighting"})  # noqa: E731
        self.assertEqual([(take(n)["text"], take(n)["from"]["revision"]) for n in (1, 2, 3)], [("one window", 1), ("two windows", 2), ("three windows", 3)])
        self.assertEqual((self.prod(q["id"])["revision"], self.prod(q["id"])["latest_approved"]), (1, 2))  # taking content moves no link
        new = self.link(m, "shot", pl["id"], "sh_one001", rev=2, note="hands", renews=q["id"])
        self.assertEqual(new["production"], {"revision": 2, "approved": True, "standing": "approved", "label": "approved revision 2", "latest_approved": None})
        self.assertEqual(a.q("SELECT id, board_revision, target_digest, target_label, note, created_at FROM moodboard_links WHERE id=?", q["id"]), old)
        self.assertEqual(self.L.get(a.A, a.pA, q["id"])["withdraw_reason"], "renewed at revision 2")
        self.assertEqual([x["id"] for x in self.L.list(a.A, a.pA, plan=pl["id"]) if x["target"]["kind"] == "shot"], [new["id"]])
        self.assertEqual(others(), before)
        self.assertEqual((self.prod(talk["id"])["revision"], self.L.get(a.A, a.pA, talk["id"])["board"]["revision"]), (1, 1))
        self.assertEqual(a.boards.get(a.A, a.pA, m["id"], 1)["content"]["language"]["lighting"]["text"], "one window")


# ---------------------------------------------------------------- runners
OK = {"pressure": 1, "thermal": 0, "swap": 1 << 20, "free": 100 << 30}
FAST = {"every": 0.2, "list_every": 2, "steps": ((S.INT, 0.4), (S.INT, 0.4), (S.TERM, 0.6), (S.KILL, 3.0)), "soft": 0.6}
BOUND = 20.0  # with the waits above: 0.4 + 0.4 + 0.6 + 3 + 8 below the child, and the readings and lists between

CHILD = """
import os, signal, subprocess, sys, time
how = sys.argv[1]
if "int" in how: signal.signal(signal.SIGINT, signal.SIG_IGN)
if "term" in how: signal.signal(signal.SIGTERM, signal.SIG_IGN)
deaf = "import signal, time; signal.signal(signal.SIGINT, signal.SIG_IGN); signal.signal(signal.SIGTERM, signal.SIG_IGN); print('up', flush=True); time.sleep(120)"
ids = [os.getpid()]
if "kids" in how:
    for own_group in (False, True):  # below the child, the second one in its own group
        k = subprocess.Popen([sys.executable, "-c", deaf], start_new_session=own_group, stdout=subprocess.PIPE)
        k.stdout.readline()
        ids.append(k.pid)
if "orphan" in how:  # its parent ends at once; it stays in the child's group
    k = subprocess.run([sys.executable, "-c", "import subprocess, sys; p = subprocess.Popen([sys.executable, '-c', %r], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); print(p.pid, flush=True)" % deaf.replace("print('up', flush=True); ", "")], capture_output=True, text=True)
    ids.append(int(k.stdout))
open(sys.argv[2] + ".new", "w").write(" ".join(map(str, ids)))
os.replace(sys.argv[2] + ".new", sys.argv[2])
if "suspend" in how: os.kill(os.getpid(), signal.SIGSTOP)
if "short" in how:
    time.sleep(1); sys.exit(0)
end = time.time() + 120
while time.time() < end: time.sleep(1)
"""


def alive(ids):
    rows = S.listing()
    return [i for i in ids if i in rows and not rows[i].state.startswith("Z")]


class Runner(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = Path(t.name).resolve()
        (self.d / "child.py").write_text(CHILD)
        self.ids_file, self.lines, self.strays = self.d / "ids", [], []
        self.addCleanup(self.sweep)

    def sweep(self):  # only for a failing test: what this test started itself, recognised by the start time it noted
        rows = S.listing()
        for i in self.ids():
            if i in rows and (str(self.d) in self.command(i) or "signal.SIG_IGN" in self.command(i)):
                os.kill(i, signal.SIGKILL)

    @staticmethod
    def command(pid):
        return subprocess.run(["/bin/ps", "-p", str(pid), "-o", "command="], capture_output=True, text=True).stdout

    def ids(self):
        return [int(x) for x in self.ids_file.read_text().split()] if self.ids_file.exists() else []

    def cmd(self, how):
        return [sys.executable, str(self.d / "child.py"), how, str(self.ids_file)]

    def bad_when_up(self, why="made-up problem"):
        """Readings are fine until the child has started everything."""
        return lambda limit: (OK, why if self.ids_file.exists() else None)

    def go(self, how, read=None, record=None, limit_s=60, **k):
        t = time.monotonic()
        d = S.run(self.cmd(how), self.d, self.d / "out.txt", read or self.bad_when_up(), record or self.lines.append, limit_s, self.d / "guard.json", **{**FAST, **k})
        self.took = time.monotonic() - t
        self.assertLess(self.took, BOUND)
        return d

    def ended(self, d, n=1):
        ids = self.ids()
        self.assertEqual(len(ids), n)
        self.assertEqual(alive(ids), [])
        self.assertEqual((d["ending"]["child_ended"], d["ending"]["checked"], d["ending"]["left"]), (True, True, []), d)
        self.assertFalse((self.d / "guard.json").exists())

    def test_t1_t2_deaf_and_suspended_children(self):
        for how, last in (("plain", "SIGINT"), ("int", "SIGTERM"), ("int term", "SIGKILL"), ("suspend", "SIGTERM"), ("suspend int term", "SIGKILL")):
            with self.subTest(how):
                self.ids_file.unlink(missing_ok=True)
                d = self.go(how)
                self.ended(d)
                self.assertEqual((d["ending"]["sent"][-1], d["why"], S.complete(d)), (last, "made-up problem", False))

    def stub(self, read):
        """Both runners with made-up readings, in a folder of their own."""
        for mod, name, new in ((rr, "check", lambda: (OK, [])), (rr, "problem", lambda swap, limit=10: read(limit)), (rr, "REPO", self.d)):
            old = getattr(mod, name)
            setattr(mod, name, new)
            self.addCleanup(setattr, mod, name, old)

    def test_t1_t9_t10_both_runners(self):
        read = self.bad_when_up()
        self.stub(read)
        (self.d / "stubborn.py").write_text("import runpy, sys, unittest\nclass X(unittest.TestCase):\n def test(self):\n  sys.argv = ['child.py', 'int term kids', %r]\n  runpy.run_path(%r)\n" % (str(self.ids_file), str(self.d / "child.py")))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = rt.main(self.d, ["stubborn.X", "stubborn.X"], **FAST)
        runs = [json.loads(x) for x in (self.d / "runs.jsonl").read_text().splitlines()]
        self.assertEqual((code, len(runs), runs[0]["complete"], runs[0]["why"]), (2, 1, False, "made-up problem"))  # the second one never started
        self.assertIn("INCOMPLETE", out.getvalue())
        self.ended(runs[0], 3)
        self.ids_file.unlink()
        with contextlib.redirect_stdout(io.StringIO()):
            code = rr.main(self.d / "reg", suites=["tests", "autoeval"], command=lambda s: self.cmd("int term kids"), **{**FAST, "grace": 0.5})
        done = json.loads((self.d / "reg/run.json").read_text())
        self.assertEqual((code, len(done), done[0]["complete"], done[0]["why"]), (2, 1, False, "made-up problem"))
        self.assertEqual((self.d / "reg/STOP").read_text(), "made-up problem")
        self.ended(done[0], 3)
        for f in ("readings.jsonl", "reg/readings.jsonl"):
            rows = [json.loads(x) for x in (self.d / f).read_text().splitlines()]
            rows = [x for x in rows if x.get("at") != "start"]
            self.assertTrue(rows and all({"t", "gap_s", "problem", *OK} <= set(x) for x in rows), rows)
            self.assertTrue(any(x.get("ending") for x in rows))
        self.assertEqual(len(rows), done[0]["readings"])

    def test_t3_below_the_child(self):
        d = self.go("kids orphan int term")
        self.ended(d, 4)
        self.assertEqual(len(d["ending"]["ended"]), 3)
        # the same after a normal end, when nothing asked for a stop
        self.ids_file.unlink()
        d = self.go("kids orphan short", read=lambda limit: (OK, None))
        self.ended(d, 4)
        self.assertEqual((d["why"], d["exit"], len(d["ending"]["ended"]), S.complete(d)), (None, 0, 3, True))

    def test_t4_strangers_are_left_alone(self):
        same = subprocess.Popen(self.cmd("int term")[:-1] + [str(self.d / "other")], start_new_session=True)  # the same program, not started by the runner
        self.addCleanup(lambda: (same.kill(), same.wait()))
        while not (self.d / "other").exists():
            time.sleep(0.05)
        self.ended(self.go("int term"))
        self.assertIsNone(same.poll())
        rows = S.listing()
        own = S.Own(999999, rows, {same.pid: "Thu Jan  1 00:00:00 1970"})  # the id was ours once; the start time says it is another process now
        self.assertEqual(own.look(rows), {})
        self.assertEqual(S.clean(own), {"ended": [], "left": [], "spared": [], "checked": True})
        self.assertIsNone(same.poll())
        for name in ("/Applications/DaVinci Resolve/DaVinci Resolve.app/Contents/MacOS/Resolve", "/x/fuscript", "/Applications/Ollama.app/Contents/Resources/ollama"):
            named = lambda: {k: r._replace(name=name) if k == same.pid else r for k, r in S.listing().items()}  # noqa: E731
            parent = S.Own(999999, {})
            parent.seen = {same.pid: named()[same.pid].start}  # even when it was once taken for ours
            out = S.clean(parent, list_=named, soft=0.5)
            self.assertEqual((out["ended"], out["spared"]), ([], [{"pid": same.pid, "program": name, "kind": "founder"}]))
        self.assertIsNone(same.poll())

    def test_t11_shared_updater_is_spared(self):
        other = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
        self.addCleanup(lambda: (other.kill(), other.wait()))
        app = os.path.expanduser("~/Library/Application Support/Google/GoogleUpdater/160.0/GoogleUpdater.app/Contents/MacOS/GoogleUpdater")
        real = S.facts
        self.addCleanup(setattr, S, "facts", real)
        S.facts = lambda k: real(k)._replace(exe=app) if k == other.pid else real(k)

        def list_():  # as if the child had started it
            rows, ids = S.listing(), self.ids()
            return {k: r._replace(name=app, ppid=ids[0]) if ids and k == other.pid else r for k, r in rows.items()}
        for how, read in (("int term kids", self.bad_when_up()), ("kids short", lambda limit: (OK, None))):
            self.ids_file.unlink(missing_ok=True)
            d = self.go(how, read=read, list_=list_)
            self.ended(d, 3)
            self.assertEqual((d["ending"]["spared"], len(d["ending"]["ended"])), ([{"pid": other.pid, "program": app, "kind": "shared"}], 2))
            self.assertIsNone(other.poll())
        self.assertTrue(S.complete(d))

    def test_t5_monitoring_failures(self):
        def up_then(fail):
            def f(*a):
                if self.ids_file.exists():
                    return fail(*a)
                return f.good(*a)
            return f

        def boom(*a):
            raise OSError("made up")
        for name in ("reading raises", "reading fails", "reading never returns", "list fails", "record fails"):
            with self.subTest(name):
                self.ids_file.unlink(missing_ok=True)
                k, list_calls = {}, []
                if name == "reading raises":
                    k["read"] = up_then(boom)
                    k["read"].good = lambda limit: (OK, None)
                elif name in ("reading fails", "reading never returns"):  # through the runner's own reading function
                    old = rr.read
                    self.addCleanup(setattr, rr, "read", old)
                    rr.read = up_then(boom if name == "reading fails" else lambda p: time.sleep(30))
                    rr.read.good = lambda p: OK
                    k["read"] = lambda limit: rr.problem(rr.STOP_SWAP, min(limit, 1.0))
                elif name == "list fails":
                    def list_():
                        if self.ids_file.exists():
                            list_calls.append(1)
                        if 0 < len(list_calls) < 3:
                            raise subprocess.TimeoutExpired("ps", 5)
                        return S.listing()
                    k.update(read=lambda limit: (OK, None), list_=list_, list_every=1)
                else:
                    k["record"] = up_then(boom)
                    k["record"].good = self.lines.append
                    k["read"] = lambda limit: (OK, None)
                d = self.go("int term kids", **k)
                self.ended(d, 3)
                self.assertFalse(S.complete(d))
                self.assertRegex(d["why"], "monitor failed|reading failed")
        # a list that never comes back: nothing is signalled below the child, and the record says that it was not checked
        self.ids_file.unlink()
        d = self.go("plain", read=self.bad_when_up(), list_every=99, list_=lambda n=[0]: n.__setitem__(0, n[0] + 1) or (S.listing() if n[0] == 1 else boom()))
        self.assertEqual((d["ending"]["child_ended"], d["ending"]["checked"], S.complete(d)), (True, False, False))

    MONITOR = """
import json, sys
sys.path[:0] = [%r]
import supervise as S
ok = {"pressure": 1}
d = S.run(json.loads(sys.argv[1]), ".", "out.txt", lambda limit: (ok, None), lambda x: None, 60, "guard.json", every=0.2, list_every=1, gap=1.0, steps=((S.INT, 0.4), (S.TERM, 0.4), (S.KILL, 3.0)), silence=2.0, guard_steps=((S.INT, 0.4), (S.TERM, 0.4), (S.KILL, 3.0)))
open("result.json", "w").write(json.dumps(d))
"""

    def test_t6_monitor_killed_suspended_or_asked_to_end(self):
        for sig in (signal.SIGKILL, signal.SIGSTOP, signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            with self.subTest(sig.name):
                for f in ("ids", "guard.json", "result.json"):
                    (self.d / f).unlink(missing_ok=True)
                m = subprocess.Popen([sys.executable, "-c", self.MONITOR % str(REPO_ / "tests"), json.dumps(self.cmd("int term kids"))], cwd=self.d)
                try:
                    while not self.ids_file.exists():
                        time.sleep(0.05)
                    time.sleep(0.8)  # at least one listing has seen the processes
                    t0, ids = time.monotonic(), self.ids()
                    self.assertEqual(len(alive(ids)), 3)
                    m.send_signal(sig)
                    while alive(ids) and time.monotonic() - t0 < BOUND:
                        time.sleep(0.2)
                    self.assertEqual(alive(ids), [])
                    if sig == signal.SIGSTOP:
                        while not (self.d / "guard.json").exists() and time.monotonic() - t0 < BOUND:
                            time.sleep(0.1)
                        m.send_signal(signal.SIGCONT)
                    m.wait(BOUND)
                    if sig in (signal.SIGKILL, signal.SIGSTOP):
                        while not (self.d / "guard.json").exists() and time.monotonic() - t0 < BOUND:
                            time.sleep(0.1)
                        time.sleep(0.1)
                        g = json.loads((self.d / "guard.json").read_text())
                        self.assertEqual((g["checked"], g["left"]), (True, []), g)
                    if sig != signal.SIGKILL:
                        d = json.loads((self.d / "result.json").read_text())
                        self.assertEqual((d["monitor_failed"], S.complete(d)), (True, False), d)  # woken up again, it does not call this a pass
                finally:
                    if m.poll() is None:
                        m.kill()
                        m.wait()

    def test_t7_time_limit(self):
        self.stub(lambda limit: (OK, None))
        (self.d / "long.py").write_text("import time, unittest\nclass X(unittest.TestCase):\n def test(self): time.sleep(60)\n")
        t = time.monotonic()
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(rt.main(self.d, ["long.X"], limit_s=1.0, **FAST), 2)
        self.assertLess(time.monotonic() - t, BOUND)
        r = json.loads((self.d / "runs.jsonl").read_text())
        self.assertEqual((r["why"], r["complete"]), ("the time limit of 1 s was reached", False))

    def test_t8_a_founder_application_appears(self):
        other = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
        self.addCleanup(lambda: (other.kill(), other.wait()))
        app = "/Applications/Ollama.app/Contents/Resources/ollama"
        named = lambda: {k: r._replace(name=app) if k == other.pid and self.ids_file.exists() else r for k, r in S.listing().items()}  # noqa: E731
        d = self.go("int", read=lambda limit: (OK, None), list_=named)
        self.ended(d)
        self.assertEqual(d["why"], "running: %d %s" % (other.pid, app))
        self.assertIsNone(other.poll())

    def test_t10_no_summary_is_no_pass(self):
        self.stub(lambda limit: (OK, None))
        (self.d / "dies.py").write_text("import os\nos._exit(0)\n")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(rt.main(self.d, ["dies.X", "dies.X"], **FAST), 2)
            self.assertEqual(len((self.d / "runs.jsonl").read_text().splitlines()), 1)
            for n, body in enumerate((None, {"stopped_early": True, "run": 1, "expected": 2}, {"stopped_early": False, "run": 1, "expected": 2}, {"stopped_early": False, "run": 2, "expected": 2})):
                out = self.d / ("r%d" % n)
                code = "pass" if body is None else "open(%r, 'w').write(%r)" % (str(out / "tests_summary.json"), json.dumps(body))
                self.assertEqual(rr.main(out, suites=["tests"], command=lambda s: [sys.executable, "-c", code], **FAST), 0 if n == 3 else 2)
                self.assertEqual(json.loads((out / "run.json").read_text())[0]["complete"], n == 3)


if __name__ == "__main__":
    unittest.main()
