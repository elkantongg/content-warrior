"""CW-CLOUD-SUPPLEMENT-01 criteria S1-S14 (docs/CLOUD_SUPPLEMENT_ACCEPTANCE.md §3). Linux only. Not collected by any discovery.
Stand-ins only: every process signalled here is one these checks started (each carries MARK in its arguments). No browser, ffmpeg or media.

  timeout 60 python3 cloudreg/check_cloudreg.py <TestClass> ...     one invocation; L11 caps each at 60 s and all at 300 s
"""
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path[:0] = [str(HERE), str(REPO / "tests"), str(REPO)]
import linux_resources as LR  # noqa: E402
import run_linux as RL  # noqa: E402

S = RL.S
MARK = "cwcloudreg-standin"
PY = sys.executable
BASELINE = "a9b7f0e"
GIB = LR.GIB


def standin(code):
    return [PY, "-c", code, MARK]


def alive(pid):
    try:
        with open("/proc/%d/stat" % pid) as f:
            st = f.read()
    except OSError:
        return False
    return st[st.rindex(")") + 2] != "Z"


def good():
    """A reading well inside every limit (L4 and L5)."""
    return {"mem_some10": 0.0, "mem_full10": 0.0, "cpu_some10": 0.0, "cpu_some60": 0.0, "cg_used": 1 * GIB, "cg_limit": 13 * GIB, "mem_total": 16 * GIB,
            "mem_avail": 15 * GIB, "swap_used": 0, "free": 60 * GIB, "out_bytes": 0, "thermal": LR.THERMAL, "note": LR.NOTE}


class S1Unchanged(unittest.TestCase):
    def test_original_blobs(self):
        p = subprocess.run(["git", "-C", str(REPO), "diff", "--name-only", BASELINE, "--", "cw/resources.py", "tests", "autoeval"], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(p.stdout.strip(), "", "original files changed since %s" % BASELINE)
        p = subprocess.run(["git", "-C", str(REPO), "status", "--porcelain", "--", "cw", "tests", "autoeval"], capture_output=True, text=True)
        self.assertEqual(p.stdout.strip(), "")


class S2Facts(unittest.TestCase):
    def lstart(self, pid):
        out = subprocess.run(["/bin/ps", "-o", "lstart=", "-p", str(pid)], capture_output=True, text=True, env={"LC_ALL": "C", "PATH": "/bin:/usr/bin"}).stdout.strip()
        return S.seconds(out)

    def test_self_child_and_gone(self):
        me = S.facts(os.getpid())
        self.assertEqual(os.path.realpath(me.exe), os.path.realpath(PY))
        self.assertEqual(me.start, self.lstart(os.getpid()))
        p = subprocess.Popen(standin("import time; time.sleep(20)"))
        try:
            f = S.facts(p.pid)
            self.assertEqual(f.argv[-1], MARK)
            self.assertEqual(f.start, self.lstart(p.pid))
            self.assertEqual(S.kind("python3", f), "owned")
        finally:
            p.kill()
            p.wait()
        self.assertIsNone(S.facts(p.pid))


class S3Missing(unittest.TestCase):
    def test_each_source_unreadable(self):
        out = tempfile.mkdtemp(prefix="cwcloudreg-")
        self.assertIsNone(LR.start_problem(LR.readings(out)), "the real container should be admitted at check time")
        for src, keys in (("psi_memory", "mem_some10"), ("psi_cpu", "cpu_some10"), ("meminfo", "mem_total"), ("cgroup", "cg_used"), ("disk", "free")):
            bad = ("/nonexistent/a", "/nonexistent/b") if src == "cgroup" else "/nonexistent/x"
            r = LR.readings(out, {src: bad})
            self.assertIsNone(r[keys], src)
            why = LR.start_problem(r)
            self.assertIn("unavailable", why)
            self.assertIn(keys, why)
            self.assertIn(keys, LR.stop_problem(r, good()))
        os.rmdir(out)

    def test_malformed_and_too_many_files(self):
        d = tempfile.mkdtemp(prefix="cwcloudreg-")
        bad = os.path.join(d, "psi")
        Path(bad).write_text("some avg10=x\n")
        self.assertIsNone(LR.readings(d, {"psi_memory": bad})["mem_some10"])
        os.remove(bad)
        self.assertIsNone(LR.folder_bytes(HERE.parent / "tests", cap=3))
        os.rmdir(d)


class S4Thresholds(unittest.TestCase):
    START = (("mem_some10", 1.0, 1.01), ("mem_full10", 0.5, 0.51), ("cpu_some10", 25.0, 25.01), ("cg_used", 0.25 * 13 * GIB, 0.25 * 13 * GIB + 1),
             ("mem_avail", 8 * GIB, 8 * GIB - 1), ("swap_used", GIB // 4, GIB // 4 + 1), ("free", 10 * GIB, 10 * GIB - 1), ("out_bytes", 0, 1))
    STOP = (("mem_some10", 10.0, 10.01), ("mem_full10", 5.0, 5.01), ("cpu_some60", 90.0, 90.01), ("cg_used", 0.6 * 13 * GIB, 0.6 * 13 * GIB + 1),
            ("mem_avail", 4 * GIB, 4 * GIB - 1), ("swap_used", GIB // 4, GIB // 4 + 1), ("free", 5 * GIB, 5 * GIB - 1), ("out_bytes", 256 << 20, (256 << 20) + 1))

    def test_start_limits(self):
        for k, inside, past in self.START:
            self.assertIsNone(LR.start_problem({**good(), k: inside}), k)
            self.assertIsNotNone(LR.start_problem({**good(), k: past}), k)
        self.assertIn("no limit", LR.start_problem({**good(), "cg_limit": 1 << 62}))
        self.assertIsNone(LR.start_problem({**good(), "out_bytes": 5}, fresh=False))
        self.assertIsNotNone(LR.start_problem({**good(), "out_bytes": (256 << 20) + 1}, fresh=False))

    def test_stop_limits(self):
        for k, inside, past in self.STOP:
            self.assertIsNone(LR.stop_problem({**good(), k: inside}, good()), k)
            self.assertIsNotNone(LR.stop_problem({**good(), k: past}, good()), k)
        self.assertIn("no limit", LR.stop_problem({**good(), "cg_limit": 1 << 62}, good()))


class S5Thermal(unittest.TestCase):
    def test_never_a_number(self):
        r = LR.readings(tempfile.gettempdir() + "/cwcloudreg-none")
        self.assertEqual(r["thermal"], "unavailable")
        self.assertIn("not equivalent", r["note"])
        for v in (0, 0.0, None, "0"):
            self.assertIn("thermal", LR.start_problem({**good(), "thermal": v}))
            self.assertIn("thermal", LR.stop_problem({**good(), "thermal": v}, good()))


class S11PidReuse(unittest.TestCase):
    def test_changed_start_gets_no_signal(self):
        p = subprocess.Popen(standin("import time; time.sleep(20)"))
        try:
            rows = S.listing()
            r = rows[p.pid]
            own = S.Own(p.pid, rows)
            old = S.Row(r.ppid, r.pgid, r.state, "Mon Jan  1 00:00:00 2024", r.name)  # as if the pid had been recorded for an earlier process
            self.assertFalse(own.signal(p.pid, signal.SIGTERM, old))
            time.sleep(0.3)
            self.assertTrue(alive(p.pid))
            self.assertTrue(own.signal(p.pid, signal.SIGTERM, r))  # the same process, recognised: it gets the signal
            p.wait(5)
        finally:
            p.kill()
            p.wait()


class S13Strict(unittest.TestCase):
    def check(self, **change):
        s = {"expected": 2, "discovered": 2, "run": 2, "load_errors": [], "failures": [], "errors": [], "skipped": [], "expected_failures": [], "unexpected": [], "stopped_early": False, **change}
        f = Path(tempfile.mkdtemp(prefix="cwcloudreg-")) / "x_summary.json"
        f.write_text(json.dumps(s))
        try:
            return RL.strict(f)[0]
        finally:
            f.unlink()
            f.parent.rmdir()

    def test_only_clean_passes(self):
        self.assertTrue(self.check())
        for c in ({"skipped": [["a", "no chrome"]]}, {"expected_failures": ["a"]}, {"run": 1}, {"stopped_early": True}, {"failures": ["a"]}, {"errors": ["a"]},
                  {"unexpected": ["a"]}, {"load_errors": ["x"]}):
            self.assertFalse(self.check(**c), c)
        s = {"expected": 2, "run": 2, "failures": [], "errors": [], "skipped": [], "unexpected": [], "stopped_early": False}  # the Mac summary, without expected failures
        f = Path(tempfile.mkdtemp(prefix="cwcloudreg-")) / "y_summary.json"
        f.write_text(json.dumps(s))
        self.assertFalse(RL.strict(f)[0])
        f.unlink()
        f.parent.rmdir()
        self.assertFalse(RL.strict(Path("/nonexistent/z_summary.json"))[0])


class Supervised(unittest.TestCase):
    """Runs one stand-in under the adapted original supervisor. Short steps keep each case within seconds."""
    STEPS = ((signal.SIGINT, 2.0), (signal.SIGTERM, 2.0), (signal.SIGKILL, 2.0))

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="cwcloudreg-"))
        self.t0 = time.monotonic()

    def tearDown(self):
        print(" [%s %.1f s]" % (self.id().rsplit(".", 1)[-1], time.monotonic() - self.t0), file=sys.stderr)

    def run_(self, code, read, limit_s=30.0, **k):
        lines = []
        k = {"every": 0.2, "gap": 2.0, "steps": self.STEPS, "list_every": 2, **k}
        d = S.run(standin(code), str(self.d), self.d / "out.txt", read, lines.append, limit_s, self.d / "guard.json", **k)
        return d, lines

    def real(self, limit):
        r, e = RL.reading(self.d / "o", limit)
        return r, e or LR.stop_problem(r, r)


class S6Late(Supervised):
    def test_late_reading_refuses_start(self):
        real = LR.readings
        LR.readings = lambda *a, **k: time.sleep(2) or real(*a, **k)
        try:
            r, err = RL.reading(self.d / "o", 0.5)
        finally:
            LR.readings = real
        self.assertIn("late", err)
        r, why = RL.check(self.d / "o")
        self.assertEqual(why, [])

    def test_late_reading_stops_run(self):
        n = [0]

        def read(limit):
            n[0] += 1
            if n[0] == 3:
                time.sleep(2.5)  # longer than the gap
            return self.real(limit)
        d, lines = self.run_("import time; time.sleep(30)", read)
        self.assertIn("no reading", d["why"])
        self.assertTrue(d["ending"]["verified"], d["ending"])


class S7Timeout(Supervised):
    def test_time_limit(self):
        d, lines = self.run_("import time; time.sleep(30)", self.real, limit_s=1.0)
        self.assertIn("time limit", d["why"])
        self.assertTrue(d["ending"]["child_ended"] and d["ending"]["checked"] and d["ending"]["verified"], d["ending"])
        self.assertFalse(S.complete(d))
        self.assertTrue(all("mem_some10" in x for x in lines))


class S8Crossing(Supervised):
    def test_stop_limit_crossed(self):
        n = [0]

        def read(limit):
            n[0] += 1
            r = {**good(), "mem_some10": 12.0} if n[0] >= 3 else good()
            return r, LR.stop_problem(r, good())
        d, lines = self.run_("import subprocess, sys, time; subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)', '%s']); time.sleep(30)" % MARK, read)
        self.assertIn("memory PSI some", d["why"])
        e = d["ending"]
        self.assertTrue(e["child_ended"] and e["checked"] and e["verified"], e)
        self.assertEqual(len(e["ended"]), 1, e)  # the grandchild Python, ended by the cleanup


MONITOR = r"""
import json, sys
sys.path.insert(0, %(here)r)
import linux_supervise
S = linux_supervise.load()
code = "import subprocess, sys, time, os; g = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)', %(mark)r]); open(%(ids)r + '.new', 'w').write('%%d %%d' %% (os.getpid(), g.pid)); os.replace(%(ids)r + '.new', %(ids)r); time.sleep(60)"
S.run([sys.executable, "-c", code, %(mark)r], %(d)r, %(d)r + "/out.txt", lambda limit: ({}, None), lambda x: None, 60.0, %(d)r + "/guard.json", every=0.2, gap=5.0, list_every=2,
      guard_steps=((2, 2.0), (15, 2.0), (9, 2.0)))
"""


class S9WatchdogLoss(Supervised):
    def test_monitor_killed(self):
        ids = str(self.d / "ids")
        m = subprocess.Popen([PY, "-c", MONITOR % {"here": str(HERE), "mark": MARK, "ids": ids, "d": str(self.d)}, MARK])
        end = time.monotonic() + 15
        while not os.path.exists(ids) and time.monotonic() < end:
            time.sleep(0.1)
        child, grand = map(int, Path(ids).read_text().split())
        time.sleep(1.0)  # one listing has recognised the grandchild and told the watchdog
        m.kill()  # the monitor is lost
        m.wait()
        report = self.d / "guard.json"
        end = time.monotonic() + 25
        while not report.exists() and time.monotonic() < end:
            time.sleep(0.2)
        self.assertTrue(report.exists(), "the watchdog left no report")
        g = json.loads(report.read_text())
        self.assertIn("gone", g["why"])
        self.assertTrue(g["checked"], g)
        time.sleep(0.5)
        self.assertFalse(alive(child))
        self.assertFalse(alive(grand))


class S10Unowned(Supervised):
    def test_foreign_program_is_spared(self):
        ids = str(self.d / "ids")
        code = "import subprocess, os, time; s = subprocess.Popen(['/bin/sleep', '30']); open(%r, 'w').write(str(s.pid)); time.sleep(30)" % ids
        d, lines = self.run_(code, self.real, limit_s=1.0)
        sleep = int(Path(ids).read_text())
        try:
            e = d["ending"]
            self.assertTrue(e["child_ended"], e)
            self.assertFalse(e["verified"], e)
            self.assertIn(sleep, [x["pid"] for x in e["spared"]])
            self.assertTrue(alive(sleep), "the supervisor signalled a program it does not own")
            self.assertFalse(S.complete(d))
        finally:
            if alive(sleep) and S.facts(sleep) and S.facts(sleep).argv[:1] == ["/bin/sleep"]:
                os.kill(sleep, signal.SIGKILL)  # the test's own stand-in
        time.sleep(0.2)
        self.assertFalse(alive(sleep))


class S12BoundedCleanup(Supervised):
    def test_deaf_owned_process(self):
        p = subprocess.Popen(standin("import signal, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); signal.signal(signal.SIGINT, signal.SIG_IGN); time.sleep(60)"))
        try:
            time.sleep(0.3)
            own = S.Own(p.pid, S.listing())
            t0 = time.monotonic()
            c = S.clean(own)
            took = time.monotonic() - t0
            self.assertTrue(c["checked"], c)
            self.assertLessEqual(took, S.SOFT + S.HARD + 2.0)
            self.assertEqual(p.wait(2), -signal.SIGKILL)
            print(" [clean %.2f s]" % took, file=sys.stderr)
        finally:
            if p.poll() is None:
                p.kill()
                p.wait()


SUITE = {"test_a.py": "import unittest\nclass A(unittest.TestCase):\n    def test_1(self): pass\n    def test_2(self): pass\n",
         "test_b.py": "import unittest\nclass B(unittest.TestCase):\n    @unittest.skip('stand-in skip')\n    def test_3(self): pass\n"}


class RunnerSmoke(Supervised):
    """Additional, not a criterion: the whole runner on a stand-in suite of two passing tests, and on one with a skip (must fail, L8)."""

    def suite(self, files):
        root = self.d / "suite"
        root.mkdir()
        for k in files:
            (root / k).write_text(SUITE[k])
        return root

    def go(self, files, expected):
        root, out = self.suite(files), self.d / "run"
        code = RL.main(out, suites=["standin"], limits={"standin": 30}, need_prerequisites=False,
                       command=lambda s: [PY, "-W", "ignore", str(HERE / "run_linux.py"), "child", s, str(out), str(root), str(expected)], grace=2.0)
        return code, json.loads((out / "run.json").read_text())[0], json.loads((out / "standin_summary.json").read_text())

    def test_clean_suite_passes(self):
        code, run, s = self.go(["test_a.py"], 2)
        self.assertEqual(code, 0, run)
        self.assertTrue(run["complete"] and run["ending"]["verified"])
        self.assertEqual(s["run"], 2)

    def test_skip_fails(self):
        code, run, s = self.go(["test_a.py", "test_b.py"], 3)
        self.assertEqual(code, 2)
        self.assertFalse(run["complete"])
        self.assertIn("skipped", run["strict"])


class S14Leftovers(unittest.TestCase):
    def test_no_standin_running(self):
        left = []
        for x in os.listdir("/proc"):
            if x.isdigit() and int(x) != os.getpid():
                try:
                    with open("/proc/%s/cmdline" % x, "rb") as f:
                        c = f.read()
                except OSError:
                    continue
                if MARK.encode() in c and alive(int(x)) and b"check_cloudreg" not in c:
                    left.append(x)
        self.assertEqual(left, [])

    def test_no_browser_or_ffmpeg(self):
        names = {S.short(r.name) for r in S.listing().values()}
        self.assertFalse(names & {"chrome", "chromium", "ffmpeg", "ffprobe", "chrome_crashpad"}, names)


if __name__ == "__main__":
    unittest.main(verbosity=2)
