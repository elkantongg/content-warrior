"""Reproduces the closeout findings on the supervisor of 1caa2b0 (docs/F4C_FINAL_ACCEPTANCE.md, Closeout). Run on that version only. Stand-ins; everything is started and ended here."""
import json, os, signal, subprocess, sys, tempfile, time
from pathlib import Path
R = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(R / "tests")]
import supervise as S
d = Path(tempfile.mkdtemp())
kid = [sys.executable, "-c", "import subprocess,sys,time; p=subprocess.Popen(['/bin/sleep','60'],start_new_session=True); open(sys.argv[1],'w').write(str(p.pid)); time.sleep(60)", str(d / "id")]
ok = lambda limit: ({}, "made up" if (d / "id").exists() and (d / "id").read_text() else None)
K = dict(every=0.2, steps=((S.INT, .4), (S.KILL, 2)), soft=.5)
r = S.run(kid, d, d / "o", ok, lambda x: None, 30, d / "g1", **K)
print("1. a program the tests do not own, below the child, was ended:", r["ending"]["ended"])
told = []
real = S.Guard.tell
S.Guard.tell = lambda self, **x: (told.append(x), real(self, **x))[1]
(d / "id").unlink(); n = [0]
def list_():
    n[0] += 1
    if n[0] > 1: raise OSError("made up")
    return S.listing()
r = S.run(kid, d, d / "o", ok, lambda x: None, 30, d / "g2", list_=list_, list_every=99, **K)
print("2. ending checked:", r["ending"]["checked"], "| watchdog dismissed as done:", any(x.get("done") for x in told))
os.kill(int((d / "id").read_text()), signal.SIGKILL)  # started by this script
child = "import os, time; open(%r, 'w').write(str(os.getpid())); time.sleep(60)" % str(d / "boundary")
code = "import sys, os, signal; sys.path.insert(0, %r); import supervise as S\nreal = S.subprocess.Popen\ndef tell(self, **x):\n  __import__('time').sleep(1); os.kill(os.getpid(), signal.SIGKILL)\nS.Guard.tell = tell\nS.run([sys.executable, '-c', %r], '.', %r, lambda l: ({}, None), lambda x: None, 30, %r)" % (str(R / "tests"), child, str(d / "o"), str(d / "g3"))
subprocess.run([sys.executable, "-c", code]); time.sleep(3)
pid = int((d / "boundary").read_text()) if (d / "boundary").exists() else None
alive = pid in S.listing()
print("3. monitor killed between start and registration: child runs without a watchdog:", alive)
if alive: os.kill(pid, signal.SIGKILL)  # started by this script
