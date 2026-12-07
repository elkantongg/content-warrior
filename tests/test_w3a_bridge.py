"""W3-A fixture tests (docs/W3A_ACCEPTANCE.md F1-F10) inside the regression suite.

Runs bridge v2.2 (experiments/008-editing-engine) against the FAKE in-memory Resolve, and exp 004's v2.1 fault-injection
tests against both v2.1 and v2.2. Bridge logic only: nothing here says anything about Resolve's behaviour.
"""
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXP8 = ROOT / "experiments" / "008-editing-engine"


class W3ABridgeFixtures(unittest.TestCase):
    def test_v22_editing_primitives_and_v21_on_v22(self):
        p = subprocess.run([sys.executable, "test_editing.py", "--v21"], cwd=EXP8, capture_output=True, text=True,
                           timeout=600)
        self.assertEqual(p.returncode, 0, p.stdout[-4000:] + p.stderr[-2000:])
        self.assertIn("passed (F: ", p.stdout)

    def test_v21_unchanged(self):
        # exp 004's own runner writes out/v21-tests.json; run the tests in-process instead so the kept record is untouched.
        code = ("import sys; sys.path.insert(0, '.'); import test_corrections as T\n"
                "[T.run_test(t) for t in T.TESTS]\n"
                "bad = [r for r in T.RESULTS if not r['pass']]\n"
                "print(len(T.RESULTS), len(bad)); sys.exit(1 if bad or len(T.RESULTS) != 30 else 0)")
        p = subprocess.run([sys.executable, "-c", code], cwd=ROOT / "experiments" / "004-real-footage",
                           capture_output=True, text=True, timeout=600)
        self.assertEqual(p.returncode, 0, p.stdout[-3000:] + p.stderr[-2000:])


if __name__ == "__main__":
    unittest.main()
