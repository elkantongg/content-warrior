"""One monitored run of the offline regression (docs/F4C_FINAL_ACCEPTANCE.md; first used in docs/F4B1R1_REGRESSION.md). Not a test, and not part of discovery.

  python3 tests/run_regression.py check                      preconditions only
  python3 tests/run_regression.py run <empty output folder>  both suites, one after the other, once

The same discovery and order as `python3 -m unittest discover -s tests -v`, then `-s autoeval`. A fresh reading is taken immediately before every
test; a second process (this one) reads every 2 s. A problem, a failed or late reading, or a founder application that appears ends the run: no further
test starts, the running one may end for 20 s, then the child started here and what it started are ended within a fixed time (tests/supervise.py).
Nothing is retried. A run that ended early is incomplete, not passed.
"""
import json
import sys
import time
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
import supervise  # noqa: E402
from cw import resources as rs  # noqa: E402

G, EVERY, GAP = rs.GIB, 2.0, 10.0
START_SWAP, STOP_SWAP, MIN_FREE = 2 * G, 3 * G, 20 * G
LIMIT_S = {"tests": 45 * 60, "autoeval": 15 * 60}  # F4-D.4 §9: proposed, applied only on founder authorisation
SUITES = (("tests", 1012), ("autoeval", 66))  # counted by discovery at F4-D.4 amendment 3 (session 86: +6 test_f4d4c_browser); was 1006 (s85), 998 (s84), 821 before
read, timed = rs.readings, rs.timed  # taken before any test can replace them


def problem(swap, limit=GAP):
    """(reading, why not to go on). Any pressure above normal, any thermal level above 0, and anything unreadable."""
    try:
        r = timed(lambda: read(REPO), limit)
    except Exception as e:  # noqa: BLE001
        return {}, "a resource reading failed (%s)" % type(e).__name__
    why = rs.start_problem(r, swap)
    return r, why or ("less than 20 GiB of disk is free" if r["free"] < MIN_FREE else None)


def founder_apps():
    """Resolve, its script host and Ollama, by the name of the program. They are only named, never ended. None: could not be listed."""
    try:
        return ["%d %s" % (k, r.name) for k, r in supervise.listing().items() if supervise.short(r.name) in supervise.NEVER and not r.state.startswith("Z")]
    except Exception:  # noqa: BLE001
        return None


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
    loader = unittest.TestLoader()
    tests = loader.discover(str(REPO / suite))
    if loader.errors:  # a file that cannot be loaded still counts as one test
        sys.exit("not loaded:\n" + "\n".join(loader.errors))
    n = tests.countTestCases()
    if n != dict(SUITES)[suite]:
        sys.exit("inventory: %d tests, expected %d" % (n, dict(SUITES)[suite]))
    r = unittest.TextTestRunner(verbosity=2, resultclass=Result, durations=0).run(tests)
    (out / (suite + "_summary.json")).write_text(json.dumps({
        "expected": n, "run": r.testsRun, "failures": [t.id() for t, _ in r.failures], "errors": [t.id() for t, _ in r.errors],
        "skipped": [[t.id(), w] for t, w in r.skipped], "unexpected": [t.id() for t in r.unexpectedSuccesses], "stopped_early": r.shouldStop,
        "durations": sorted(([round(d, 3), x] for x, d in r.collectedDurations), reverse=True)}, indent=1))
    sys.exit(0 if r.wasSuccessful() and not r.shouldStop else 1)


def recorder(log, **more):
    """Stores one reading at once. An error here stops the run (supervise.run)."""
    def record(x):
        log.write(json.dumps({**more, **x}) + "\n")
        log.flush()
    return record


def finished(summary):
    """Did the suite run to its end? Without a summary it did not; it also stops by itself when a reading before a test fails."""
    s = json.loads(summary.read_text()) if summary.exists() else {"stopped_early": True}
    return not s["stopped_early"] and s["run"] == s["expected"]


def main(out, suites=None, limits=None, command=None, **k):
    out.mkdir(parents=True)
    suites, limits, done = suites or [x for x, _ in SUITES], limits or LIMIT_S, []
    command = command or (lambda suite: [sys.executable, "-W", "ignore", __file__, "child", suite, str(out)])
    k = {"grace": 20.0, "every": EVERY, "gap": GAP, **k}
    with open(out / "readings.jsonl", "w") as log:
        for suite in suites:
            r, bad = check()
            recorder(log)({"t": time.time(), "suite": suite, "at": "start", "problem": bad or None, **r})
            if bad:
                done.append({"suite": suite, "result": "not started", "why": bad, "complete": False})
            else:
                d = supervise.run(command(suite), REPO, out / (suite + "_output.txt"), lambda limit: problem(STOP_SWAP, limit), recorder(log, suite=suite), limits[suite],
                                  out / (suite + "_guard.json"), stop_file=out / "STOP", **k)
                ok = supervise.complete(d) and finished(out / (suite + "_summary.json"))
                done.append({"suite": suite, "result": "exit %s" % d["exit"], "complete": ok, **d})
            (out / "run.json").write_text(json.dumps(done, indent=1))
            if not done[-1]["complete"]:
                break
    print(json.dumps(done))
    return 0 if len(done) == len(suites) and all(d["complete"] and d["exit"] == 0 for d in done) else 2


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["check"]:
        r, bad = check()
        print({k: round(v / G, 2) if k in ("swap", "free") else v for k, v in r.items()}, bad or "ready")
        sys.exit(bool(bad))
    elif a[:1] == ["run"] and len(a) == 2:
        sys.exit(main(Path(a[1]).resolve()))
    elif a[:1] == ["child"] and len(a) == 3:
        child(a[1], Path(a[2]))
    else:
        sys.exit(__doc__)
