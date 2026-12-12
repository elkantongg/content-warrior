"""F3-C R5 (docs/F3C_ACCEPTANCE.md P5): an editing request prepared from a conversation is refused while that conversation has a
held reply; a placeholder travels as a mark on the edit request and then blocks deliverable downloads (R8).

FAKE Resolve (tests/w3b_fixture.py) and the manual bridge with pasted fixture text; fictional data; no model is called.
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from w3b_fixture import F, Studio  # noqa: E402

MENU = "Write an Instagram caption for our new winter menu."


class F3cStudio(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S = Studio(prefix="cw-f3c-")
        cls.c = cls.S.c

    @classmethod
    def tearDownClass(cls):
        cls.S.close()

    def setUp(self):
        F.FAULT.clear()

    def test_r5_edit_request_from_a_held_conversation(self):
        S, c = self.S, self.c
        A, p, b, _ = S.studio()
        cv = c.call("POST", f"/api/brands/{A}/conversations", {"title": "Edit chat (fictional)", "project_id": p})[1]
        base = f"/api/brands/{A}/conversations/{cv['id']}"
        st, t = c.call("POST", base + "/bridge", {"text": MENU})
        self.assertEqual(st, 201, t)
        st, d = c.call("POST", f"{base}/bridge/{t['turn']['id']}/reply",
                       {"raw": "Caption: soups for cold days (fictional).", "declared_runtime": "fixture chat (fictional test)",
                        "acknowledge_unbound": True})
        self.assertIn(st, (200, 201), d)
        m = d["messages"][-1]
        self.assertEqual(m["hold"]["state"], "held")
        v = sorted(S.items(b, "V1"), key=lambda x: x["start"])[0]
        body = {"instruction": "Cut the slow opening (fictional)", "scope": [v["uid"]], "allowed_ops": ["remove_items"],
                "allow_ripple": False, "include_linked": True}
        jrn, reqs = len(S.bridge.ns["JRN"]), S.bridge.requests
        st, e = c.call("POST", base + "/edit-requests", body)
        self.assertEqual(st, 409, e)
        self.assertIn("held reply", e["error"])
        self.assertEqual((len(S.bridge.ns["JRN"]), S.bridge.requests), (jrn, reqs))  # refused before Resolve is read
        st, r = c.call("POST", f"/api/brands/{A}/premise-holds/{m['hold']['premises'][0]['hold_id']}/resolve", {"action": "placeholder"})
        self.assertEqual(st, 200, r)
        st, req = c.call("POST", base + "/edit-requests", body)
        self.assertEqual(st, 201, req)
        mk = c.call("GET", f"/api/brands/{A}/projects/{p}/premise-marks")[1]
        self.assertEqual([(x["ref_table"], x["ref_id"], x["state"]) for x in mk["marks"]], [("edit_assist_requests", req["id"], "placeholder")])
        self.assertEqual(len(mk["blocking"]), 1)
        st, e = c.call("GET", f"/api/brands/{A}/projects/{p}/editing/deliverables/ed_{'0' * 16}/download")
        self.assertEqual(st, 409, e)
        self.assertIn("unconfirmed details", e["error"])


if __name__ == "__main__":
    unittest.main()
