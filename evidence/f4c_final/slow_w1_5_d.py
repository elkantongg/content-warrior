"""test_w1_5_browser test_d with every request slowed by 300 ms (docs/F4C_FINAL_ACCEPTANCE.md P4). Run: python3 evidence/f4c_final/slow_w1_5_d.py"""
import sys, unittest
from pathlib import Path
R = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(R), str(R / "tests")]
import test_w1_5_browser as W
C = W.WorkspaceClickThrough
old = C.test_d_unsaved_work_guard_and_previous  # it needs the workspaces made by the tests before it; only this one is slowed
def slow(self):
    self.br.send("Network.emulateNetworkConditions", {"offline": False, "latency": 300, "downloadThroughput": -1, "uploadThroughput": -1})
    old(self)
C.test_d_unsaved_work_guard_and_previous = slow
unittest.main(argv=["x", "-v"] + ["WorkspaceClickThrough." + n for n in sorted(dir(C)) if n.startswith(("test_a", "test_b", "test_c", "test_d"))], module=W)
