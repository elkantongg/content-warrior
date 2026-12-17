"""Targeted test files, one after the other, under the limits of run_regression.py. Not a test, and not part of discovery.

  python3 tests/run_targeted.py <output folder> <module> [<module> ...]

Readings before every file and every 2 s while it runs, each stored with its values. A problem (pressure above normal, any thermal level, swap, disk, an unreadable
or late reading, Resolve or Ollama running, the time limit, a failing monitor) stops the file within a fixed time (tests/supervise.py) and no
further file starts. Only processes started by that file are ever ended, by exact process id. Output files are never overwritten. Nothing is retried.
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_regression as rr  # noqa: E402
import supervise  # noqa: E402

LIMIT_S = 15 * 60


def one(module, out, **k):
    f = next(x for x in (out / ("%s%s.txt" % (module, "" if n == 1 else "_run%d" % n)) for n in range(1, 99)) if not x.exists())
    r, bad = rr.check()
    if bad:
        return {"module": module, "result": "not started", "why": bad, "before": r, "complete": False}
    with open(out / "readings.jsonl", "a") as log:
        d = supervise.run([sys.executable, "-m", "unittest", "-c", "-v", module if "." in module else "tests." + module], rr.REPO, f, lambda limit: rr.problem(rr.STOP_SWAP, limit),
                          rr.recorder(log, module=module, run=f.stem), k.pop("limit_s", LIMIT_S), f.with_suffix(".guard.json"), **k)
    lines = f.read_text(errors="replace").splitlines() if f.exists() else []
    tail = [y for y in lines if y.startswith(("Ran ", "OK", "FAILED", "FAIL:", "ERROR:"))]
    ok = supervise.complete(d) and any(y.startswith("Ran ") for y in tail)  # no summary: the file did not finish, whatever its exit code
    return {"module": module, "result": "exit %s" % d["exit"], "complete": ok, "before": r, "file": f.name, "summary": tail, **d}


def main(folder, modules, **k):
    code = 0
    for m in modules:
        d = one(m, folder, **k)
        with open(folder / "runs.jsonl", "a") as j:
            j.write(json.dumps({"t": time.strftime("%Y-%m-%d %H:%M:%S"), **d}) + "\n")
        print(m, d["result"], d["why"] or "", *d.get("summary", []), "" if d["complete"] else "INCOMPLETE", sep=" | ", flush=True)
        if not d["complete"]:
            return 2
        code = code or int(d["exit"] != 0)
    return code


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    sys.exit(main(Path(sys.argv[1]).resolve(), sys.argv[2:]))
