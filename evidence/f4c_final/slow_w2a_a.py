"""test_w2a_browser test_a with every request slowed by 300 ms (docs/F4C_FINAL_ACCEPTANCE.md, after the regression). Run: python3 evidence/f4c_final/slow_w2a_a.py"""
import sys, unittest
from pathlib import Path
R = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(R), str(R / "tests")]
import test_w2a_browser as W
C = W.W2aClickThrough
old = C.test_a_office_workflow
def slow(self):
    self.br.send("Network.emulateNetworkConditions", {"offline": False, "latency": 300, "downloadThroughput": -1, "uploadThroughput": -1})
    old(self)
C.test_a_office_workflow = slow
unittest.main(argv=["x", "-v", "W2aClickThrough.test_a_office_workflow"], module=W)
