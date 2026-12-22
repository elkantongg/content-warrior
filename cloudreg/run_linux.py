"""CW-CLOUD-SUPPLEMENT-01: a supplementary Linux regression runner (docs/CLOUD_SUPPLEMENT_ACCEPTANCE.md L3-L10). Not a test and not part of discovery.
It is NOT the Mac regression (tests/run_regression.py, CW-F4D-REGRESSION-02), and its result never qualifies the Mac run.

  python3 cloudreg/run_linux.py check                      prerequisites and admission only
  python3 cloudreg/run_linux.py run <new empty folder>     both suites once, one after the other (only under a separately authorised task)

Same discovery, order, per-test reading, time caps and one-attempt rule as tests/run_regression.py, with Linux readings (linux_resources.py), the Linux
supervisor adapter (linux_supervise.py) and strict completion (L8): any skip, expected failure, unexpected success or count difference fails.
"""
import hashlib
import json
import os
import platform
import subprocess
import sys
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path[:0] = [str(HERE), str(REPO / "tests"), str(REPO)]
import linux_resources as LR  # noqa: E402
import linux_supervise  # noqa: E402

S = linux_supervise.load()
import run_regression as RR  # noqa: E402  (imports the adapted supervisor; its macOS readings are never used here)

EVERY, GAP = RR.EVERY, RR.GAP
LIMIT_S, SUITES = dict(RR.LIMIT_S), tuple(RR.SUITES)
FIXTURES = REPO / "experiments" / "005-reference-intelligence" / "media"
FIXTURE_NAMES = ("t1_cuts_25.mp4", "t2_hard_25.mp4", "t3_portrait_30.mp4", "t4_counter_2997.mp4", "t5_counter_vfr.mp4")


def reading(out, limit=GAP):
    """(values, error or None), cut off after `limit` seconds (L6)."""
    try:
        return RR.timed(lambda: LR.readings(str(out)), limit), None
    except Exception as e:  # noqa: BLE001
        return {}, "a resource reading failed or was late (%s)" % type(e).__name__


def version(cmd):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        return (p.stdout or p.stderr).splitlines()[0].strip() if p.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired, IndexError):
        return None


def prerequisites():
    """L9. (facts, problems). Reads versions and hashes only; starts no test, browser or render."""
    browser = S.BROWSER
    head = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "-C", str(REPO), "status", "--porcelain", "--untracked-files=no"], capture_output=True, text=True).stdout.strip()
    hashes = {}
    for n in FIXTURE_NAMES:
        p = FIXTURES / n
        hashes[n] = hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None
    f = {"sha": head, "tracked_changes": bool(dirty), "platform": platform.platform(), "python": sys.version.split()[0], "browser": browser,
         "browser_version": version([browser, "--version"]) if browser else None, "ffmpeg": version(["ffmpeg", "-version"]), "ffprobe": version(["ffprobe", "-version"]),
         "fixtures_sha256": hashes, "fixtures_note": "new synthetic fixtures; never byte-identical to the Mac originals", "thermal": LR.THERMAL}
    bad = [w for c, w in ((not head, "no commit"), (dirty, "tracked files differ from the commit"), (not browser, "no Linux browser binary (CW_LINUX_CHROME)"),
                          (browser and not f["browser_version"], "the browser version cannot be read"), (not f["ffmpeg"] or not f["ffprobe"], "ffmpeg or ffprobe missing"),
                          (None in hashes.values(), "fixtures missing: " + ", ".join(k for k, v in hashes.items() if v is None))) if c]
    return f, bad


def check(out, fresh=True):
    r, err = reading(out)
    why = err or LR.start_problem(r, fresh)
    apps = RR.founder_apps()
    return r, [x for x in (why, "the programs cannot be listed" if apps is None else "running: " + "; ".join(apps) if apps else None) if x]


def strict(summary):
    """L8: complete only with discovered = executed = expected and nothing failed, errored, skipped or expected to fail."""
    s = json.loads(summary.read_text()) if summary.exists() else None
    if not s:
        return False, "no summary"
    why = [w for c, w in ((s.get("stopped_early", True), "stopped early"), (s.get("load_errors"), "load errors"), (s["run"] != s["expected"], "run %s of %s" % (s["run"], s["expected"])),
                          (s["failures"], "failures"), (s["errors"], "errors"), (s["skipped"], "%d skipped" % len(s["skipped"])),
                          (s.get("expected_failures", None) != [], "expected failures present or not recorded"), (s["unexpected"], "unexpected successes")) if c]
    return not why, "; ".join(why) or None


def child(suite, out, root=None, expected=None):
    """Runs one suite in this process. The original Result class takes a Linux reading before every test."""
    base, err = reading(out)
    RR.problem = lambda swap, limit=GAP: (lambda r, e: (r, e or LR.stop_problem(r, base)))(*reading(out, limit))
    if S.BROWSER:
        import harness
        harness.CHROME = S.BROWSER
        try:
            import tests.harness as th
            th.CHROME = S.BROWSER
        except ImportError:
            pass
    RR.Result.log, RR.Result.stop_file = open(out / (suite + "_before_each_test.jsonl"), "w"), out / "STOP"
    loader = unittest.TestLoader()
    tests = loader.discover(str(root or REPO / suite))
    n = tests.countTestCases()
    want = expected if expected is not None else dict(SUITES)[suite]
    if loader.errors or n != want or err:
        (out / (suite + "_summary.json")).write_text(json.dumps({"expected": want, "discovered": n, "run": 0, "load_errors": loader.errors, "start_reading": err,
                                                                 "failures": [], "errors": [], "skipped": [], "expected_failures": [], "unexpected": [], "stopped_early": True}, indent=1))
        sys.exit("not started: load errors, inventory %d of %d, or %s" % (n, want, err))
    r = unittest.TextTestRunner(verbosity=2, resultclass=RR.Result, durations=0).run(tests)
    (out / (suite + "_summary.json")).write_text(json.dumps({
        "expected": want, "discovered": n, "run": r.testsRun, "load_errors": [], "failures": [t.id() for t, _ in r.failures], "errors": [t.id() for t, _ in r.errors],
        "skipped": [[t.id(), w] for t, w in r.skipped], "expected_failures": [t.id() for t, _ in r.expectedFailures], "unexpected": [t.id() for t in r.unexpectedSuccesses],
        "stopped_early": r.shouldStop, "durations": sorted(([round(d, 3), x] for x, d in r.collectedDurations), reverse=True)}, indent=1))
    ok, _ = strict(out / (suite + "_summary.json"))
    sys.exit(0 if ok else 1)


def main(out, suites=None, limits=None, command=None, need_prerequisites=True, **k):
    """One attempt. Returns 0 only when every suite is strictly complete with a verified ending. Nothing is retried."""
    out = Path(out)
    out.mkdir(parents=True)  # must be new: an existing folder raises
    suites, limits, done = suites or [x for x, _ in SUITES], limits or LIMIT_S, []
    command = command or (lambda suite: [sys.executable, "-W", "ignore", __file__, "child", suite, str(out)])
    k = {"grace": 20.0, "every": EVERY, "gap": GAP, **k}
    r0, why0 = check(out, fresh=True)  # L4 "output folder empty": read before this runner writes its own records into it
    f, bad = prerequisites()
    (out / "prerequisites.json").write_text(json.dumps({**f, "problems": bad, "adapter": S.ADAPTER_NOTE}, indent=1))
    if (need_prerequisites and bad) or why0:
        (out / "run.json").write_text(json.dumps([{"result": "not started", "why": (bad if need_prerequisites else []) + why0, "first_reading": r0, "complete": False}], indent=1))
        return 2
    with open(out / "readings.jsonl", "w") as log:
        for suite in suites:
            r, why = check(out, fresh=False)
            RR.recorder(log)({"t": time.time(), "suite": suite, "at": "start", "problem": why or None, **r})
            if why:
                done.append({"suite": suite, "result": "not started", "why": why, "complete": False})
            else:
                base = r
                read = lambda limit: (lambda r, e: (r, e or LR.stop_problem(r, base)))(*reading(out, limit))  # noqa: E731
                d = S.run(command(suite), REPO, out / (suite + "_output.txt"), read, RR.recorder(log, suite=suite), limits[suite], out / (suite + "_guard.json"),
                          stop_file=out / "STOP", **k)
                ok, why = strict(out / (suite + "_summary.json"))
                done.append({"suite": suite, "result": "exit %s" % d["exit"], "complete": S.complete(d) and ok, "strict": why, **d})
            (out / "run.json").write_text(json.dumps(done, indent=1))
            if not done[-1]["complete"]:
                break
    return 0 if len(done) == len(suites) and all(d["complete"] and d["exit"] == 0 for d in done) else 2


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["check"]:
        f, bad = prerequisites()
        r, why = check(Path(os.environ.get("TMPDIR", "/tmp")) / "cw-cloudreg-check-none")
        print(json.dumps({"prerequisites": f, "problems": bad + why}, indent=1))
        sys.exit(bool(bad or why))
    elif a[:1] == ["run"] and len(a) == 2:
        sys.exit(main(Path(a[1]).resolve()))
    elif a[:1] == ["child"] and len(a) == 3:
        child(a[1], Path(a[2]))
    elif a[:1] == ["child"] and len(a) == 5:  # stand-in suites for the harness's own checks: child <name> <out> <root> <expected>
        child(a[1], Path(a[2]), Path(a[3]), int(a[4]))
    else:
        sys.exit(__doc__)
