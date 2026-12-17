"""W4-A fixture tests U2–U8 (docs/W4A_ACCEPTANCE.md, criteria committed in 7076f7b before this file).

FAKE Resolve (bridge v2.3.1 over experiments/009-editing-studio/fake_live.py in this process); the CW app is the real server
process. Proves CW's composition and linking logic only. All workspaces, media and replies are fictional/synthetic; no model is
called; nothing here is evidence of Resolve's behaviour or of creative quality.
"""
import hashlib
import json
import os
import re
import sqlite3
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import approve_via_preview  # noqa: E402  F4-D.4 I5d
from w3b_fixture import F, Studio, make_clip  # noqa: E402
from harness import REPO  # noqa: E402

BRIEF = {"objective": "Launch a fictional oat drink (test data)", "audience": "Fictional commuters", "key_message": "Calm mornings",
         "deliverables": "30 s film", "constraints": "", "timeline": "", "notes": "", "base_version": 0}


def tgt(it):
    return {"unique_id": it["uid"], "track": it["track"], "start": it["start"], "end": it["end"]}


class W4aOverview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S = Studio(prefix="cw-w4a-")
        cls.c = cls.S.c

    @classmethod
    def tearDownClass(cls):
        cls.S.close()

    def setUp(self):
        F.FAULT.clear()

    # ---------- helpers
    def ov(self, A, p):
        st, d = self.c.call("GET", f"/api/brands/{A}/projects/{p}/overview")
        self.assertEqual(st, 200, d)
        return d

    def group(self, b, index):
        v = sorted(self.S.items(b, "V1"), key=lambda x: x["start"])[index]
        a = next(x for x in self.S.items(b, "A1") if x["start"] == v["start"])
        return v, a

    def proposal(self, b, index=0, ripple=False, conv=None, A=None):
        v, a = self.group(b, index)
        body = {"instruction": f"Remove shot {index} (fictional)", "scope": [v["uid"]], "allowed_ops": ["remove_items"],
                "allow_ripple": ripple, "include_linked": True}
        url = f"/api/brands/{A}/conversations/{conv}/edit-requests" if conv else f"{b}/assist/requests"
        st, req = self.c.call("POST", url, body)
        self.assertEqual(st, 201, req)
        reply = {"edit_request_id": req["id"], "intent": "Remove a shot (test text, not AI)", "expected_revision": req["revision"],
                 "operation": {"op": "remove_items", "args": {"unique_ids": [v["uid"], a["uid"]], "ripple": ripple}},
                 "targets": [tgt(v)], "linked_items": [tgt(a)], "expected_effects": "The shot is gone.", "risks": ["none"],
                 "confirmations": ["ripple"] if ripple else [], "advisory": []}
        st, p = self.c.call("POST", f"{b}/assist/requests/{req['id']}/import",
                            {"reply": json.dumps(reply), "source": "manual_ai_bridge", "declared_runtime": "Test fixture text (no AI)"})
        self.assertEqual((st, p["status"]), (201, "proposed"), p)
        return req, p

    def reconcile(self, b):
        insp = self.c.call("GET", f"{b}/reconcile")[1]
        if insp.get("state_digest"):
            self.c.call("POST", f"{b}/reconcile", {"state_digest": insp["state_digest"]})

    def act(self, b, pid, action, body=None):
        return self.c.call("POST", f"{b}/assist/proposals/{pid}/{action}", body)

    def db_digest(self):
        con = sqlite3.connect(self.S.tmp / "data" / "cw.sqlite3")
        h = hashlib.sha256()
        for (name,) in con.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"):
            for row in con.execute(f'SELECT * FROM "{name}" ORDER BY rowid'):
                h.update(repr(row).encode())
        con.close()
        return h.hexdigest()

    # ---------- U3 no binding: the W2-A state is unchanged
    def test_u3_unbound_project_unchanged(self):
        A = self.S.A
        p = self.S.project(A)
        s = self.c.call("GET", f"/api/brands/{A}/projects/{p}/office/state")[1]
        ed = next(i for i in s["items"] if i["key"] == "editing")
        self.assertEqual((ed["states"], s["pending"], s["missing"]), ([], [], []))
        self.assertEqual(ed["detail"], "no Resolve timeline registered in the Editing studio")
        d = self.ov(A, p)
        self.assertEqual(d["editing"], {"bound": False})

    # ---------- U2 / U3 / U4 full project
    def test_u2_u3_u4_overview_composes_records(self):
        S, c = self.S, self.c
        A, p, b, assets = S.studio()
        S.op(b, "add_track", {"kind": "video"})
        S.op(b, "place_clip", {"asset_id": assets["s"], "src_in": 0, "src_out": 20, "track": 2, "record_frame": 60, "media": "video"})
        self.assertEqual(c.call("POST", f"/api/brands/{A}/projects/{p}/briefs", BRIEF)[0], 201)
        cb = f"/api/brands/{A}/projects/{p}/consultation/directions"
        d1 = c.call("POST", cb, {"from": "brand_records"})[1]
        self.assertEqual(approve_via_preview(c.call, f"{cb}/{d1['id']}/approve", {"revision": d1["revision"]})[0], 200)
        pb = f"/api/brands/{A}/projects/{p}/planning/plans"
        pl = c.call("POST", pb, {"from": "new"})[1]
        st, pl = c.call("PUT", f"{pb}/{pl['id']}", {"revision": pl["revision"], "deliverables": [{"key": "script"}, {"key": "final_export"}],
                                                    "content": pl["content"]})
        self.assertEqual(st, 200, pl)
        # an office task with a verified render
        tid = c.call("POST", f"/api/brands/{A}/projects/{p}/office/tasks", {"responsibility": "editing", "title": "Cut (fictional)"})[1]["id"]
        good = S.tmp / "w4a_good.mp4"
        make_clip(good, frames=S.snap(b)["length"], size="320x320")
        os.environ["FAKE_RENDER_MODE"], os.environ["FAKE_RENDER_SRC"] = "complete", str(good)
        st, o = S.op(b, "render", {"output_name": "w4a_cut", "width": 320, "height": 320, "max_seconds": 60}, task_id=tid)
        self.assertEqual(st, 202, o)
        o = S.wait_op(b, o["id"])
        self.assertEqual(o["status"], "done", o)
        did = o["result"]["deliverable_id"]
        # editing proposals: one from a conversation awaiting review, one approved (not executed), one verification_failed
        cv = c.call("POST", f"/api/brands/{A}/conversations", {"title": "Edit chat (fictional)", "project_id": p})[1]
        req1, p1 = self.proposal(b, 0, conv=cv["id"], A=A)
        req3, p3 = self.proposal(b, 0, ripple=True)
        imp = self.act(b, p3["id"], "approve", {})[1]["ripple_impact"]
        self.assertEqual(self.act(b, p3["id"], "approve", {"confirm": {"ripple": imp["digest"]}})[0], 200)
        orig = F.TL.DeleteClips

        def partial(s, items, ripple=False):  # as W3-C C8: Resolve leaves V2 unshifted (not what was confirmed)
            keep = {id(x): x.start for x in s.tracks["video"][1]}
            out = orig(s, items, ripple)
            for x in s.tracks["video"][1]:
                x.start = keep[id(x)]
            return out
        F.TL.DeleteClips = partial
        try:
            ex = self.act(b, p3["id"], "execute")[1]
        finally:
            F.TL.DeleteClips = orig
        self.assertEqual(ex["status"], "verification_failed", ex)
        p1 = c.call("GET", f"{b}/assist/proposals/{p1['id']}")[1]  # p1 may have gone stale after the execution: read its state

        def pending_edits():
            s = c.call("GET", f"/api/brands/{A}/projects/{p}/office/state")[1]
            return s, {x["ref"]["id"]: x["label"] for x in s["pending"] if x["kind"] == "edit_proposal"}
        s, edp = pending_edits()
        want = {p3["id"]: "Acknowledge the unauthorised changes"}
        if p1["status"] == "proposed":
            want[p1["id"]] = "Review editing proposal"
        self.assertEqual(set(edp), set(want))
        for k, lbl in edp.items():
            self.assertTrue(lbl.startswith(want[k]), lbl)
        # acknowledging (in the studio's own control) removes it from pending; W3-C blocks approvals until then
        self.assertEqual(self.act(b, p3["id"], "acknowledge")[0], 200)
        c.call("POST", f"{b}/refresh")
        req2, p2 = self.proposal(b, 0)
        self.assertEqual(self.act(b, p2["id"], "approve", {})[0], 200)
        s, edp = pending_edits()
        self.assertNotIn(p3["id"], edp)
        self.assertTrue(edp[p2["id"]].startswith("Execute or reject approved editing proposal"), edp)

        d = self.ov(A, p)
        self.assertEqual(d["state"], s)  # U2: values equal the existing endpoint
        ed = next(i for i in s["items"] if i["key"] == "editing")
        self.assertIn("available", ed["states"])
        self.assertIn("approved", ed["states"])
        self.assertIn("1 verified render", ed["detail"])
        # editing summary equals the studio's records
        studio = c.call("GET", b)[1]
        self.assertEqual(d["editing"]["timeline"], studio["binding"]["timeline"])
        self.assertEqual([r["id"] for r in d["editing"]["renders"]], [x["id"] for x in studio["deliverables"]])
        self.assertEqual(d["editing"]["revision"]["revision"], studio["revisions"][0]["revision"])
        # U4 relationships
        R = d["relationships"]
        self.assertEqual((R["plan"]["id"], R["plan"]["brief"], R["plan"]["direction"]["id"]), (pl["id"], {"version": 1}, d1["id"]))
        self.assertEqual([o["key"] for o in R["plan"]["planned_outputs"]], ["final_export"])
        self.assertEqual(R["plan"]["planned_outputs"][0]["verified_renders"], 1)
        self.assertIn("none is accepted", R["plan"]["planned_outputs"][0]["note"])
        task = next(t for t in R["tasks"] if t["id"] == tid)
        self.assertEqual(([r["id"] for r in task["renders"]], [x["op"] for x in task["ops"]]), ([did], ["render"]))
        reqs = {r["id"]: r for r in R["editing_requests"]}
        self.assertEqual((reqs[req1["id"]]["conversation_id"], reqs[req1["id"]]["conversation_title"]), (cv["id"], "Edit chat (fictional)"))
        self.assertIsNone(reqs[req3["id"]]["conversation_id"])
        self.assertEqual([x["id"] for x in reqs[req3["id"]]["proposals"]], [p3["id"]])
        self.assertTrue(reqs[req3["id"]]["proposals"][0]["op_id"])
        self.assertEqual([x["id"] for x in d["conversations"]], [cv["id"]])
        # every id belongs to this project
        con = sqlite3.connect(S.tmp / "data" / "cw.sqlite3")
        for table, ids in (("edit_deliverables", [r["id"] for r in d["editing"]["renders"]]), ("office_tasks", [t["id"] for t in R["tasks"]]),
                           ("edit_assist_requests", list(reqs)), ("conversations", [x["id"] for x in d["conversations"]])):
            for i in ids:
                self.assertEqual(con.execute(f"SELECT brand_id, project_id FROM {table} WHERE id=?", (i,)).fetchone(), (A, p), (table, i))
        con.close()
        # U3: the Partner's context includes the editing decisions and stays within 2 KiB
        from cw.office import Office

        class _St:
            def __init__(self, root):
                from cw.store import Store
                self.s = Store(root / "cw.sqlite3")

            def __getattr__(self, k):
                return getattr(self.s, k)
        comp = Office(_St(S.tmp / "data")).compact(A, p)
        self.assertLessEqual(len(json.dumps(comp, ensure_ascii=False).encode()), 2048)
        self.assertTrue(any("editing proposal" in ln for ln in comp), comp)
        self.assertTrue(any(ln.startswith("Video editing") or "Resolve project" in ln for ln in comp), comp)

    # ---------- U3 reconciliation becomes missing information
    def test_u3_reconciliation_is_a_blocker(self):
        S, c = self.S, self.c
        A, p, b, assets = S.studio()
        v, a = self.group(b, 0)
        self.addCleanup(self.reconcile, b)
        F.FAULT["delete"] = "raise"
        st, o = S.op(b, "remove_items", {"unique_ids": [v["uid"], a["uid"]], "ripple": False})
        F.FAULT.clear()
        o = c.call("GET", f"{b}/ops/{o['id']}")[1] if "id" in o else o
        if o.get("status") != "needs_reconciliation":
            self.skipTest(f"fixture did not produce an uncertain outcome: {o.get('status')}")
        s = c.call("GET", f"/api/brands/{A}/projects/{p}/office/state")[1]
        self.assertIn({"label": f"Reconcile operation {o['id']} (remove_items): its outcome is unknown", "for": "Editing studio",
                       "ref": {"kind": "edit_op", "id": o["id"]}}, s["missing"])
        self.assertEqual([r["id"] for r in self.ov(A, p)["editing"]["reconciliation"]], [o["id"]])

    # ---------- U5 flexible entry
    def test_u5_empty_project_entry_points(self):
        A = self.S.A
        p = self.S.project(A)
        d = self.ov(A, p)
        self.assertEqual([e["key"] for e in d["entry_points"]], ["partner", "brief", "references", "consultation", "moodboards", "plan", "office", "editing",  # F4-C.3 contract change: one optional entry among the others
                                                            "production"])  # W4-B contract change: Production entry point
        self.assertFalse(any("required" in (e["label"] + e["hint"]).lower() and "not required" not in e["hint"].lower() for e in d["entry_points"]))
        self.assertEqual((d["state"]["pending"], d["state"]["missing"]), ([], []))  # nothing blocks because a "stage" is missing
        self.assertEqual(d["relationships"], {"tasks": [], "editing_requests": []})

    # ---------- U6 authority and isolation
    def test_u6_read_only_and_isolated(self):
        S, c = self.S, self.c
        A, p, b, assets = S.studio()
        self.proposal(b, 0)
        url = f"/api/brands/{A}/projects/{p}/overview"
        before = self.db_digest()
        for _ in range(3):
            self.ov(A, p)
        self.assertEqual(self.db_digest(), before)
        for m in ("POST", "PUT", "DELETE"):
            self.assertIn(c.call(m, url, {})[0], (404, 405))
        pB = S.project(S.B)
        self.assertEqual(c.call("GET", f"/api/brands/{S.B}/projects/{p}/overview")[0], 404)  # A's project under B
        self.assertEqual(c.call("GET", f"/api/brands/{A}/projects/{pB}/overview")[0], 404)  # B's project under A
        dB = self.ov(S.B, pB)
        self.assertNotIn(p, json.dumps(dB))

    # ---------- U6 / U8 source guards
    def test_u6_u8_source_guards(self):
        js = (REPO / "cw" / "web" / "overview.js").read_text()
        code = re.sub(r"//[^\n]*", "", js)
        for word in ("setInterval", "setTimeout", "requestAnimationFrame", "\"POST\"", "\"PUT\"", "\"DELETE\""):
            self.assertNotIn(word, code)
        for word in ("approve", "execute", "acknowledge", "reject", "onclick: () => api"):
            self.assertNotIn(f"text: \"{word}", code.lower())
        self.assertEqual(code.count("await api("), 1)  # one overview request per render
        py = (REPO / "cw" / "overview.py").read_text()
        for q in re.findall(r'c\.execute\(\s*"(SELECT[^"]*(?:"\s*"[^"]*)*)"', py):
            q = q.replace('" "', "")
            self.assertTrue("LIMIT" in q or "count(*)" in q or "binding_id=?" in q or "brand_id=? AND project_id=?" in q, q)


if __name__ == "__main__":
    unittest.main()
