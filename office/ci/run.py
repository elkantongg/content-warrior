"""Runs test modules one after another on a cloud machine: python3 office/ci/run.py MODULE ...

Fails on any failure that is not listed in known_linux.json. That list holds tests which fail on main itself on this machine type, with the reason;
they are not covered here and are reported every time. Nothing is retried. Skipped tests are counted and are not passes.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

KNOWN = json.loads((Path(__file__).parent / "known_linux.json").read_text())
LIMIT_S = 1500


def outcome(module, text):
    """(run, skipped, failing test ids). A module without a summary counts as failed."""
    ran = re.search(r"^Ran (\d+) test", text, re.M)
    if not ran:
        return 0, 0, [module]
    skipped = re.search(r"^(?:OK|FAILED) \(.*?skipped=(\d+)", text, re.M)
    bad = re.findall(r"^(?:FAIL|ERROR): \S+ \(([\w.]+)", text, re.M) + re.findall(r"^UNEXPECTED SUCCESS: \S+ \(([\w.]+)", text, re.M)
    if not bad and re.search(r"^FAILED", text, re.M):
        bad = [module]
    return int(ran[1]), int(skipped[1]) if skipped else 0, sorted(set(bad))


def main(modules):
    total, new = [0, 0], []
    for m in modules:
        try:
            r = subprocess.run([sys.executable, "-m", "unittest", "-v", m], capture_output=True, text=True, timeout=LIMIT_S)
            text, code = r.stdout + r.stderr, r.returncode
        except subprocess.TimeoutExpired:
            text, code = "timed out after %d s" % LIMIT_S, "timeout"
        n, skipped, bad = outcome(m, text)
        if code not in (0, 1) or not bad and (code or not n + skipped):  # crashed, whatever else failed; or ended badly after a good summary; or had no test at all
            bad = bad + ["%s ended with %s after %d tests" % (m, code, n)]  # never the name of a known failure
        total = [total[0] + n, total[1] + skipped]
        fresh = [b for b in bad if b not in KNOWN]
        new += fresh
        print("RESULT", json.dumps({"module": m, "run": n, "skipped": skipped, "failed": bad, "unexpected": fresh}), flush=True)
        if fresh:
            print("::group::%s" % m, text[-9000:], "::endgroup::", sep="\n", flush=True)
    print("TOTAL", json.dumps({"run": total[0], "skipped": total[1], "unexpected": new}))
    return 1 if new else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
