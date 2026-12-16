"""Targeted test files, one after the other, under the limits of run_regression.py. Not a test, and not part of discovery.

  python3 tests/run_targeted.py <output folder> <module> [<module> ...]

Readings before every file and every 2 s while it runs. A problem (pressure above normal, any thermal level, swap, disk, an unreadable or late
reading, Resolve or Ollama running) stops at once: the running test gets an interrupt and may end for 10 s, then a second one; no further file starts.
Only programs started by that file are ever ended, by exact PID. Output files are never overwritten. Nothing is retried.
"""
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_regression as rr  # noqa: E402


def below(pid):
    """{pid: (start, command)} of everything started under `pid`."""
    out = subprocess.run(["/bin/ps", "-axo", "pid=,ppid=,lstart=,comm="], capture_output=True, text=True, timeout=10).stdout
    rows = [x.split(None, 7) for x in out.splitlines()]
    kids, todo = {}, [pid]
    while todo:
        p = todo.pop()
        for r in rows:
            if int(r[1]) == p and int(r[0]) not in kids:
                kids[int(r[0])] = (" ".join(r[2:7]), r[7])
                todo.append(int(r[0]))
    return kids


def one(module, out):
    f = next(x for x in (out / ("resumed_%s%s.txt" % (module, "" if n == 1 else "_run%d" % n)) for n in range(1, 99)) if not x.exists())
    r, bad = rr.check()
    if bad:
        return {"module": module, "result": "not started", "why": bad, "before": r}
    t0 = last = time.monotonic()
    why = asked = None
    seen, n = {}, 0
    with open(f, "w") as o:
        p = subprocess.Popen([sys.executable, "-m", "unittest", "-c", "-v", module if "." in module else "tests." + module], cwd=rr.REPO, stdout=o,
                             stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
        while p.poll() is None:
            time.sleep(rr.EVERY)
            x, bad = rr.problem(rr.STOP_SWAP)
            now = time.monotonic()
            n += 1
            if not bad and now - last > rr.GAP:
                bad = "no reading for %.0f s" % (now - last)
            last = now
            if bad and not why:
                why, asked = bad, now
                seen = below(p.pid)
                p.send_signal(signal.SIGINT)
            elif why and asked and now - asked > 10:
                p.send_signal(signal.SIGINT)
                asked = None
    left = {}
    if why:  # what an interrupted file could not close itself
        now = {int(a[0]): (" ".join(a[1:6]), a[6]) for a in (y.split(None, 6) for y in subprocess.run(
            ["/bin/ps", "-axo", "pid=,lstart=,comm="], capture_output=True, text=True, timeout=10).stdout.splitlines())}
        left = {k: v for k, v in seen.items() if now.get(k) == v}
        for k in left:
            os.kill(k, signal.SIGTERM)
    tail = [y for y in f.read_text().splitlines() if y.startswith(("Ran ", "OK", "FAILED", "FAIL:", "ERROR:"))]
    return {"module": module, "result": "exit %d" % p.returncode, "why": why, "before": r, "readings": n, "seconds": round(time.monotonic() - t0, 1),
            "file": f.name, "summary": tail, "ended_after_a_stop": [v[1] for v in left.values()]}


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    folder = Path(sys.argv[1]).resolve()
    for m in sys.argv[2:]:
        d = one(m, folder)
        with open(folder / "resumed_runs.jsonl", "a") as j:
            j.write(json.dumps({"t": time.strftime("%Y-%m-%d %H:%M:%S"), **d}) + "\n")
        print(m, d["result"], d["why"] or "", *d.get("summary", []), sep=" | ", flush=True)
        if d["result"] == "not started" or d["why"]:
            sys.exit(2)
