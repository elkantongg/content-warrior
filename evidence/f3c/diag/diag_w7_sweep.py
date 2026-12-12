"""Diagnostic only (not a regression test): W7 sweep with F3-C segments mapped."""
import sys, unittest, json
sys.path.insert(0, "tests"); sys.path.insert(0, ".")
import test_w1_5 as T
C = T.W15Isolation
C.KIND = {**C.KIND, "messages": "ms", "premise-holds": "ph", "premise-marks": "pm"}
orig = C.a_ids
def a_ids(self):
    d = orig(self)
    m = [x for x in self.c.call("GET", f"/api/brands/{self.A}/conversations/{self.conv}")[1]["messages"]]
    d.update(ms=m[-1]["id"] if m else "ms_0123456789abcdef", ph="ph_0123456789abcdef", pm="pm_0123456789abcdef")
    return d
C.a_ids = a_ids
T.OUT = T.Path(sys.argv[1])
s = unittest.TestSuite([C("test_w7_mismatched_ids_rejected_on_every_route")])
r = unittest.TextTestRunner(verbosity=2).run(s)
d = json.loads((T.OUT / "w7_route_sweep.json").read_text())
f3c = [x for x in d["results"] if any(k in x["path"] for k in ("/raw", "/retry", "/discard", "premise-"))]
print("requests", d["requests"], "non_404", len(d["non_404"]), "f3c routes", [(x["method"], x["handler"], x["status"]) for x in f3c])
