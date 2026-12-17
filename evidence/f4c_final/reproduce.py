"""Reproduces the two review findings on the code before the corrections (docs/F4C_FINAL_ACCEPTANCE.md). Run: python3 evidence/f4c_final/reproduce.py <repo copy>
Synthetic. Every process is started here and ended here by its own handle or exact id."""
import os, signal, subprocess, sys, tempfile, time, unittest
from pathlib import Path
R = Path(sys.argv[1]).resolve()
sys.path[:0] = [str(R), str(R / "tests")]
from tests import test_f4c3 as T3


class Pinned(T3.Links):
    def runTest(self):
        a = self.a
        m = self.make(T3.text(1, "first"))
        pl = self.plan()
        l = self.link(m, "shot", pl["id"], "sh_one001")
        self.save(m, items=[T3.text(1, "second")])
        a.boards.decide(a.A, a.pA, m["id"], {"kind": "approved", "revision": 2})
        q = self.L.get(a.A, a.pA, l["id"])
        print("finding 1: link names revision", q["board"]["revision"], "| Production is told:", q["production"])


unittest.TextTestRunner(stream=open(os.devnull, "w")).run(Pinned())
d = Path(tempfile.mkdtemp())
(d / "stubborn.py").write_text("import signal, time, unittest\nsignal.signal(signal.SIGINT, signal.SIG_IGN)\nclass X(unittest.TestCase):\n def test(self): time.sleep(300)\n")
code = """
import sys, time; sys.path[:0] = [%r, %r]
import run_targeted as t, run_regression as rr
n = [0]
def problem(s):
    n[0] += 1
    return {}, None if n[0] < 3 else "made-up problem"
rr.problem = problem
rr.check = lambda: ({}, [])
rr.REPO = %r
t.one("stubborn.X", __import__("pathlib").Path(%r))
""" % (str(R), str(R / "tests"), str(d), str(d))
env = {**os.environ, "PYTHONPATH": str(d)}
p = subprocess.Popen([sys.executable, "-c", code], env=env)
time.sleep(35)
kids = [int(x.split()[0]) for x in subprocess.run(["/bin/ps", "-axo", "pid=,ppid="], capture_output=True, text=True).stdout.splitlines() if int(x.split()[1]) == p.pid]
print("finding 2a: 30 s after the stop the runner is", "still waiting" if p.poll() is None else "ended", "| its test process is", "still running" if kids else "gone")
p.kill(); p.wait(); time.sleep(1)
alive = [k for k in kids if subprocess.run(["/bin/ps", "-p", str(k)], capture_output=True).returncode == 0]
print("finding 2b: after the runner was killed, its test process is", "still running" if alive else "gone")
for k in alive:
    os.kill(k, signal.SIGKILL)  # started above, id taken from its parent's list
