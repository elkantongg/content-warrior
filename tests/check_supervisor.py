"""F4-C closeout O1-O8: which processes the supervisor ends, and when it calls an ending verified (docs/F4C_FINAL_ACCEPTANCE.md, Closeout).
Not collected by discovery; run with tests/run_targeted.py. Stand-ins only: no updater, service or founder application is started or signalled."""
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
import supervise as S  # noqa: E402
import test_f4c_final as F  # noqa: E402

LIB = os.path.expanduser("~/Library/")
UPDATER, UNFAMILIAR = LIB + "Application Support/Google/GoogleUpdater/1/GoogleUpdater.app/Contents/MacOS/GoogleUpdater", LIB + "Vendor/Some Agent.app/Contents/MacOS/agent-x"
MAIN = S.CHROME + "MacOS/Google Chrome"
HELPER = S.CHROME + "Frameworks/Google Chrome Framework.framework/Versions/1/Helpers/Google Chrome Helper (Renderer).app/Contents/MacOS/Google Chrome Helper (Renderer)"

# a child with: one deaf Python, and one program that is not the tests' own
MIXED = """
import os, subprocess, sys, time
a = subprocess.Popen([sys.executable, "-c", "import signal, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); print('up', flush=True); time.sleep(90)"], stdout=subprocess.PIPE)
a.stdout.readline()
b = subprocess.Popen(["/bin/sleep", "90"], start_new_session=True)
open(sys.argv[1] + ".new", "w").write("%d %d %d" % (os.getpid(), a.pid, b.pid)); os.replace(sys.argv[1] + ".new", sys.argv[1])
time.sleep(float(sys.argv[2]))
"""


class Base(unittest.TestCase):
    setUp, ids, cmd, go, bad_when_up, ended, command = F.Runner.setUp, F.Runner.ids, F.Runner.cmd, F.Runner.go, F.Runner.bad_when_up, F.Runner.ended, staticmethod(F.Runner.command)

    def sweep(self):  # what these tests started themselves
        for i in self.ids():
            c = self.command(i)
            if "signal.SIG" in c or str(self.d) in c or c.strip() == "/bin/sleep 90":
                os.kill(i, signal.SIGKILL)

    def facts(self, change):
        real = S.facts
        self.addCleanup(setattr, S, "facts", real)
        S.facts = lambda k: change(k, real(k))


class Ownership(Base):
    def test_o1_unknown_programs_are_spared_and_prevent_a_verified_ending(self):
        for stay, read in (("90", self.bad_when_up()), ("1", lambda limit: (F.OK, None))):
            self.ids_file.unlink(missing_ok=True)
            self.cmd = lambda how: [sys.executable, "-c", MIXED, str(self.ids_file), stay]
            d = self.go("")
            root, kid, other = self.ids()
            self.assertEqual(F.alive([root, kid, other]), [other])
            self.assertEqual(d["ending"]["spared"], [{"pid": other, "program": "/bin/sleep", "kind": "unknown"}])
            self.assertEqual((d["ending"]["checked"], d["ending"]["child_ended"], d["ending"]["left"], d["ending"]["verified"], S.complete(d)), (True, True, [], False, False))
            os.kill(other, signal.SIGKILL)

    def tree(self, *rows):
        return {k: S.Row(pp, pg, "S", "Thu Dec 17 08:00:00 2026", name) for k, pp, pg, name in rows}

    def own(self, exes, rows, args=None):
        start = S.seconds("Thu Dec 17 08:00:00 2026")
        o = S.Own(900001, rows, ask=lambda k: S.Facts(exes[k], (args or {}).get(k, []), start) if k in exes else None)
        real = S.exists
        self.addCleanup(setattr, S, "exists", real)
        S.exists = lambda k: True
        return o, set(o.look(rows)), {k: x[1] for k, x in o.other.items()}

    def test_o2_shared_services_and_what_they_start(self):
        py = S.facts(os.getpid()).exe
        for app in (UPDATER, UNFAMILIAR, "/System/Library/CoreServices/x", "/usr/libexec/y"):
            rows = self.tree((900001, 1, 900001, py), (900002, 900001, 900001, py), (900003, 900002, 900001, "innocent name"), (900004, 900003, 900001, py), (900005, 1, 900001, "left behind"), (900006, 1, 7, py))
            _, mine, other = self.own({900001: py, 900002: py, 900003: app, 900004: py, 900005: app, 900006: py}, rows)
            self.assertEqual((mine, other), ({900001, 900002}, {900003: "shared", 900004: "shared", 900005: "shared"}))
        # a familiar name proves nothing, and neither does a Python that was not reached through owned processes
        rows = self.tree((900001, 1, 900001, py), (900002, 900001, 900001, py), (900003, 900001, 900001, "ffmpeg"))
        _, mine, other = self.own({900001: py, 900002: "/Applications/Other.app/Contents/MacOS/python3", 900003: "/Applications/Other.app/ffmpeg"}, rows)
        self.assertEqual((mine, other), ({900001}, {900002: "unknown", 900003: "unknown"}))
        _, mine, other = self.own({900001: py, 900002: "/x/Resolve", 900003: None and py}, self.tree((900001, 1, 900001, py), (900002, 900001, 900001, "y")))
        self.assertEqual(other, {900002: "founder"})

    def test_o3_browser_needs_a_temporary_profile(self):
        py, tmp = S.facts(os.getpid()).exe, "--user-data-dir=" + tempfile.gettempdir() + "/cw-cdp-x"
        rows = self.tree((900001, 1, 900001, py), (900002, 900001, 900001, MAIN), (900003, 900002, 900001, HELPER), (900004, 900003, 900001, UPDATER))
        exes = {900001: py, 900002: MAIN, 900003: HELPER, 900004: UPDATER}
        for arg, mine_, other_ in ((tmp, {900001, 900002, 900003}, {900004: "shared"}), ("--user-data-dir=" + LIB + "Application Support/Google/Chrome", {900001}, {k: "unknown" for k in (900002, 900003, 900004)}),
                                   ("--user-data-dir=" + tempfile.gettempdir() + "/../../../../../../../Users", {900001}, {k: "unknown" for k in (900002, 900003, 900004)}), ("--headless", {900001}, {k: "unknown" for k in (900002, 900003, 900004)})):
            _, mine, other = self.own(exes, rows, {900002: [arg]})
            self.assertEqual((mine, other), (mine_, other_), arg)
        alone = self.tree((900001, 1, 900001, py), (900003, 1, 900001, HELPER))
        self.assertEqual(self.own(exes, alone)[2], {900003: "unknown"})
        self.assertEqual(self.own(exes, alone, {900003: [tmp]})[1], {900001, 900003})

    def test_o4_changed_between_the_list_and_the_signal(self):
        k = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(90)"])
        self.addCleanup(lambda: (k.kill(), k.wait()))
        time.sleep(0.3)
        rows = S.listing()
        for change in (lambda f: None, lambda f: f._replace(start=f.start + 5), lambda f: f._replace(exe=UPDATER), lambda f: f._replace(exe="/bin/sleep")):
            o = S.Own(999999, rows, {k.pid: rows[k.pid].start})
            o.ask = lambda p: change(S.facts(p))
            self.assertFalse(o.signal(k.pid, S.KILL, rows[k.pid]))
        time.sleep(0.2)
        self.assertIsNone(k.poll())
        # the same process runs another program by the next list: it and what it starts are spared
        o = S.Own(999999, rows, {k.pid: rows[k.pid].start}, ask=lambda p: S.facts(p)._replace(exe=UPDATER))
        self.assertEqual((o.look(rows), o.other[k.pid][1], o.seen), ({}, "shared", {}))
        self.assertTrue(S.Own(999999, rows, {k.pid: rows[k.pid].start}).signal(k.pid, S.TERM, rows[k.pid]))
        self.assertEqual(k.wait(5), -signal.SIGTERM)


class Endings(Base):
    def test_o5_what_is_not_a_verified_ending(self):
        good = {"child_ended": True, "checked": True, "left": [], "spared": [], "ended": [], "sent": [], "verified": True}
        run = {"why": None, "monitor_failed": False, "ending": good}
        self.assertTrue(S.complete(run))
        for k in ({"why": "x"}, {"monitor_failed": True}, {"ending": None}, {"ending": {**good, "verified": False}}):
            self.assertFalse(S.complete({**run, **k}), k)
        # lists: readable once, then not; never two good ones in a row
        rows = S.listing()
        for pattern in ("g!!!!!!!", "!" * 8, "g!" * 20):
            it = iter(pattern)

            def list_():
                if next(it, "!") == "!":
                    raise OSError("made up")
                return rows
            c = S.clean(S.Own(999999, {}), list_=list_, soft=0.6, hard=0.6)
            self.assertFalse(c["checked"], pattern)
            self.assertIn("could not be read", c["why"])
        # something owned that does not go away
        k = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(90)"])
        self.addCleanup(lambda: (k.kill(), k.wait()))
        time.sleep(0.2)
        rows = S.listing()
        o = S.Own(999999, rows, {k.pid: rows[k.pid].start})
        o.signal = lambda *a: True  # as if blocked inside the system
        c = S.clean(o, soft=0.5, hard=0.5)
        self.assertEqual((c["checked"], len(c["left"]), c["ended"]), (False, 1, []))

    def test_o5_o6_unchecked_ending_keeps_the_watchdog(self):
        n = [0]

        def list_():
            n[0] += 1
            if n[0] > 1:
                raise OSError("made up")
            return S.listing()
        d = self.go("int term kids", list_=list_, list_every=99, guard_steps=((S.KILL, 2.0),))
        ids = self.ids()
        self.assertEqual((d["ending"]["child_ended"], d["ending"]["checked"], d["ending"]["verified"], S.complete(d)), (True, False, False, False))
        self.assertTrue(d["watchdog"]["why"].startswith("the monitor is gone or could not finish"), d)
        self.assertEqual(d["watchdog"], json.loads((self.d / "guard.json").read_text()))
        self.assertEqual(len(ids), 3)
        left = F.alive(ids)  # their parent was gone before anyone could list them: the stated limit. Reported as not verified, never signalled by guess
        self.assertTrue(set(left) <= set(ids[1:]))

    BOUNDARY = """
import os, signal, sys
sys.path[:0] = [%r]
import supervise as S
at, real, tell, confirm = sys.argv[1], S.subprocess.Popen, S.Guard.tell, S.Guard.confirm
die = lambda: os.kill(os.getpid(), signal.SIGKILL)
def popen(cmd, **k):
    if at == "before the watchdog" and "guard" in cmd: die()
    p = real(cmd, **k)
    if "hold" in cmd: open("held", "w").write(str(p.pid))
    if at == "after the launch" and "hold" in cmd: die()
    return p
S.subprocess.Popen = popen
def tell_(self, **x):
    tell(self, **x)
    if at == "after telling" and "child" in x: die()
S.Guard.tell = tell_
def confirm_(self, what, limit=10.0):
    confirm(self, what, limit)
    if at == "before the release" and what == "registered": die()
S.Guard.confirm = confirm_
S.run([sys.executable, "-c", "import time; open('started', 'w'); time.sleep(90)"], ".", "out.txt", lambda limit: ({}, None), lambda x: None, 60, "guard.json", guard_steps=((S.INT, 0.5), (S.KILL, 2.0)))
"""

    def test_o7_monitor_dies_during_the_start(self):
        for at in ("before the watchdog", "after the launch", "after telling", "before the release"):
            with self.subTest(at):
                for f in ("held", "started", "guard.json"):
                    (self.d / f).unlink(missing_ok=True)
                m = subprocess.run([sys.executable, "-c", self.BOUNDARY % str(REPO_ / "tests"), at], cwd=self.d, timeout=30)
                self.assertEqual(m.returncode, -signal.SIGKILL)
                held = [int((self.d / "held").read_text())] if (self.d / "held").exists() else []
                self.assertEqual(len(held), at != "before the watchdog")
                end = time.monotonic() + 10
                while F.alive(held) and time.monotonic() < end:
                    time.sleep(0.1)
                time.sleep(0.5)
                self.assertEqual((F.alive(held), (self.d / "started").exists()), ([], False))

    def test_o8_watchdog_missing_silent_or_lost(self):
        real = subprocess.Popen
        self.addCleanup(setattr, S.subprocess, "Popen", real)
        confirm = S.Guard.confirm
        self.addCleanup(setattr, S.Guard, "confirm", confirm)
        S.Guard.confirm = lambda self, what, limit=1.0: confirm(self, what, limit)
        for name, code in (("ends at once", "pass"), ("never confirms", "import time; time.sleep(8)"), ("does not know the child", "import time; print('ready', flush=True); time.sleep(8)")):
            with self.subTest(name):
                S.subprocess.Popen = lambda cmd, **k: real([sys.executable, "-c", code] if "guard" in cmd else cmd, **k)
                d = self.go("plain", read=lambda limit: (F.OK, None), guard_steps=((S.KILL, 1.0),))
                self.assertEqual((self.ids(), d["monitor_failed"], S.complete(d)), ([], True, False))  # the test program never started
                self.assertIn("watchdog did not confirm", d["why"])
        S.subprocess.Popen = real
        guards = []
        S.subprocess.Popen = lambda cmd, **k: guards.append(real(cmd, **k)) or guards[-1]
        read = lambda limit: (self.ids_file.exists() and guards[0].kill(), (F.OK, None))[1]  # noqa: E731
        d = self.go("int term kids", read=read)
        self.assertEqual((F.alive(self.ids()), d["monitor_failed"], d["ending"]["verified"], S.complete(d)), ([], True, True, False))


if __name__ == "__main__":
    unittest.main()
