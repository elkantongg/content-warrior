"""One monitored run of the offline regression (docs/F4B1R1_REGRESSION.md). Not a test, and not part of discovery.

  python3 tests/run_regression.py check                      preconditions only
  python3 tests/run_regression.py run <empty output folder>  both suites, one after the other, once

The same discovery and order as `python3 -m unittest discover -s tests -v`, then `-s autoeval`. A fresh reading is taken immediately before every
test; a second process (this one) reads every 2 s. A problem, a failed or late reading, or a founder application that appears ends the run: no further
test starts, the running one may end for 20 s, then the child started here (and only it) gets an interrupt. Nothing is retried.
"""
import json
import os
import signal
import subprocess
import sys
import time
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
from cw import resources as rs  # noqa: E402

G, EVERY, GAP = rs.GIB, 2.0, 10.0
START_SWAP, STOP_SWAP, MIN_FREE = 2 * G, 3 * G, 20 * G
LIMIT_S = {"tests": 30 * 60, "autoeval": 15 * 60}
SUITES = (("tests", 700), ("autoeval", 66))
read, timed = rs.readings, rs.timed  # taken before any test can replace them


def problem(swap):
    """(reading, why not to go on). Any pressure above normal, any thermal level above 0, and anything unreadable."""
    try:
        r = timed(lambda: read(REPO), GAP)
    except Exception as e:  # noqa: BLE001
        return {}, "a resource reading failed (%s)" % type(e).__name__
    why = rs.start_problem(r, swap)
    return r, why or ("less than 20 GiB of disk is free" if r["free"] < MIN_FREE else None)


def founder_apps():
    """Resolve, its script host and Ollama, by the name of the program. They are only named, never ended. None: could not be listed."""
    p = subprocess.run(["/bin/ps", "-axo", "pid=,comm="], capture_output=True, text=True, timeout=10)
    if p.returncode:
        return None
    names = {"resolve", "ollama", "fuscript"}
    return [x.strip() for x in p.stdout.splitlines() if x.strip().split(None, 1)[-1].rsplit("/", 1)[-1].lower() in names]


def check():
    r, why = problem(START_SWAP)
    apps = founder_apps()
    return r, [x for x in (why, "the programs cannot be listed" if apps is None else "running: " + "; ".join(apps) if apps else None) if x]


class Result(unittest.TextTestResult):
    log = stop_file = None  # set in child()

    def startTest(self, test):
        r, why = problem(STOP_SWAP)
        why = why or (self.stop_file.read_text() if self.stop_file.exists() else None)
        self.log.write(json.dumps({"t": time.time(), "before": test.id(), "why": why, **r}) + "\n")
        self.log.flush()
        if why:  # this test is recorded as skipped with the reason, and unittest begins no other
            self.stop()
            setattr(test, test._testMethodName, unittest.skip("the run was stopped: %s" % why)(lambda: None))
        super().startTest(test)


def child(suite, out):
    Result.log, Result.stop_file = open(out / (suite + "_before_each_test.jsonl"), "w"), out / "STOP"
    tests = unittest.TestLoader().discover(str(REPO / suite))
    n = tests.countTestCases()
    if n != dict(SUITES)[suite]:
        sys.exit("inventory: %d tests, expected %d" % (n, dict(SUITES)[suite]))
    r = unittest.TextTestRunner(verbosity=2, resultclass=Result, durations=0).run(tests)
    (out / (suite + "_summary.json")).write_text(json.dumps({
        "expected": n, "run": r.testsRun, "failures": [t.id() for t, _ in r.failures], "errors": [t.id() for t, _ in r.errors],
        "skipped": [[t.id(), w] for t, w in r.skipped], "unexpected": [t.id() for t in r.unexpectedSuccesses], "stopped_early": r.shouldStop,
        "durations": sorted(([round(d, 3), x] for x, d in r.collectedDurations), reverse=True)}, indent=1))
    sys.exit(0 if r.wasSuccessful() and not r.shouldStop else 1)


def main(out):
    out.mkdir(parents=True)
    log, done = open(out / "readings.jsonl", "w"), []
    for suite, _ in SUITES:
        r, bad = check()
        log.write(json.dumps({"t": time.time(), "suite": suite, "at": "start", "problems": bad, **r}) + "\n")
        if bad:
            done.append([suite, "not started", bad])
            break
        t0 = last = time.monotonic()
        with open(out / (suite + "_output.txt"), "w") as f:
            p = subprocess.Popen([sys.executable, "-W", "ignore", __file__, "child", suite, str(out)], cwd=REPO, stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
            why, asked, n = None, None, 0
            while p.poll() is None:
                time.sleep(EVERY)
                r, bad = problem(STOP_SWAP)
                now = time.monotonic()
                n += 1
                if not bad and now - last > GAP:
                    bad = "no reading for %.0f s" % (now - last)
                if not bad and n % 15 == 0:
                    apps = founder_apps()
                    bad = "running: %s" % apps if apps or apps is None else None
                if not bad and now - t0 > LIMIT_S[suite]:
                    bad = "the time limit of %d minutes was reached" % (LIMIT_S[suite] // 60)
                log.write(json.dumps({"t": time.time(), "suite": suite, "gap_s": round(now - last, 2), "problem": bad, **r}) + "\n")
                log.flush()
                last = now
                if bad and not why:
                    why, asked = bad, now
                    (out / "STOP").write_text(bad)
                if why and asked and now - asked > 20:
                    p.send_signal(signal.SIGINT)
                    asked = now + 40  # at the earliest a minute later again
        done.append([suite, "exit %d" % p.returncode, why, round(time.monotonic() - t0, 1)])
        if why:
            break
    (out / "run.json").write_text(json.dumps(done, indent=1))
    print(json.dumps(done))


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["check"]:
        r, bad = check()
        print({k: round(v / G, 2) if k in ("swap", "free") else v for k, v in r.items()}, bad or "ready")
        sys.exit(bool(bad))
    elif a[:1] == ["run"] and len(a) == 2:
        main(Path(a[1]).resolve())
    elif a[:1] == ["child"] and len(a) == 3:
        child(a[1], Path(a[2]))
    else:
        sys.exit(__doc__)
