"""W2-A independent review closeout (docs/W2A_ACCEPTANCE.md, criteria R1–R4), through the real server.

Each test first reproduces a review finding; the corrections make them pass. Workspaces are FICTIONAL. AI replies come from
the manual bridge or the TEST FIXTURE runtime; neither is AI. Nothing here calls a model or an external service.
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_w2a import Env, upd


class W2aCloseout(Env, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.start()
        cls.seed()

    @classmethod
    def tearDownClass(cls):
        cls.stop()

    def setUp(self):
        self.made = []

    def tearDown(self):
        for d in reversed(self.made):
            self.end(d)

    def dlg(self, *a, **k):
        st, d = self.delegate(*a, **k)
        self.assertEqual(st, 201, d)
        self.made.append(d)
        return d

    def tbase(self):
        return f"/api/brands/{self.A}/projects/{self.pA}/office/tasks"

    # ---------------------------------------------------------------- R1 effective delegation precedence
    def test_r1_workspace_delegation_inherited(self):
        w = self.dlg("script", ops=("update",), project=False)
        st, rq = self.request(delegation=w["id"])
        self.assertEqual(st, 201, rq)
        p = self.imp(rq, upd("op1", "sc_w2a00002", title="Wheel, slowly (fictional)"))
        self.assertEqual(p["status"], "proposed", p.get("errors"))
        st, out = self.accept(p, ["op1"])
        self.assertEqual(st, 200, out)

    def test_r1_project_retained_overrides_workspace(self):
        w = self.dlg("script", ops=("update",), project=False)
        self.dlg("script", ops=(), mode="retained")
        n_req, n_msg = self.count("ai_requests"), self.count("messages")
        st, e = self.request(delegation=w["id"])  # manual bridge
        self.assertEqual(st, 409, e)
        self.assertIn("project", e["error"])
        cv = self.call("POST", f"/api/brands/{self.A}/conversations", {"project_id": self.pA})[1]
        st, e = self.call("POST", f"/api/brands/{self.A}/conversations/{cv['id']}/messages",  # integrated conversation
                          {"text": "Tighten the wheel scene.", "assistance": "propose", "task": "script", "delegation_id": w["id"],
                           "widen": None})
        self.assertEqual(st, 409, e)
        self.assertEqual((self.count("ai_requests"), self.count("messages")), (n_req, n_msg))  # nothing stored or sent
        self.assertEqual(len([x for x in self.payloads() if "Tighten the wheel" in json.dumps(x)]), 0)

    def test_r1_project_narrower_overrides_workspace(self):
        w = self.dlg("script", ops=("add", "update"), project=False)
        scope = {"targets": [{"section": "scenes", "id": "sc_w2a00003", "fields": ["duration_s"]}]}
        pd = self.dlg("script", ops=("update",), scope=scope)
        n_req = self.count("ai_requests")
        st, e = self.request(delegation=w["id"], text="Add a closing scene (fictional).")
        self.assertEqual(st, 409, e)
        self.assertEqual(self.count("ai_requests"), n_req)
        st, rq = self.request(delegation=pd["id"], scope=scope, text="Shorten the coffee scene (fictional).")
        self.assertEqual(st, 201, rq)  # the effective (project) delegation still works

    def test_r1_effective_change_after_preparation_and_import(self):
        w = self.dlg("script", ops=("update",), project=False)
        # (a) a project record appears between preparation and import: the reply is stored as invalid
        st, rq = self.request(delegation=w["id"])
        self.assertEqual(st, 201, rq)
        pr = self.dlg("script", ops=(), mode="retained")
        p = self.imp(rq, upd("op1", "sc_w2a00002", title="Changed (fictional)"))
        self.assertEqual(p["status"], "invalid", p)
        self.assertIn("delegation", " ".join(p["errors"]))
        self.end(pr)
        # (b) a project record appears between import and accept: accept is refused, nothing changes
        st, rq = self.request(delegation=w["id"])
        p = self.imp(rq, upd("op1", "sc_w2a00002", title="Changed again (fictional)"))
        self.assertEqual(p["status"], "proposed", p.get("errors"))
        before = self.plan_now()
        pr = self.dlg("script", ops=("update",), who="research")
        st, e = self.accept(p, ["op1"])
        self.assertEqual(st, 409, e)
        self.assertEqual(self.plan_now()["revision"], before["revision"])
        # (c) the project record is ended -> workspace effective again. W2-B D1 (disclosed change): the authority was
        # interrupted after the request was prepared, so the older proposal is NOT revived (was 200 in W2-A)
        self.end(pr)
        self.assertEqual(self.accept(p, ["op1"])[0], 409)

    # ---------------------------------------------------------------- R2 handoff revision integrity
    def handed_off(self, ref):
        st, t = self.task(responsibility="shot_list", title="Shots for review (fictional)")
        self.assertEqual(st, 201, t)
        self.assertEqual(self.act(t, "start")[0], 200)
        st, t = self.act(t, "handoff", deliverables=[ref])
        self.assertEqual((st, t["status"]), (200, "handed_off"), t)
        return t

    def test_r2_plan_changed_after_handoff(self):
        t = self.handed_off({"kind": "plan", "id": self.plan["id"]})
        pl = self.plan_now()
        ct = pl["content"]
        ct["script"]["scenes"][2]["visual"] = "Pour, closer (fictional edit after handoff)."
        st, pl2 = self.call("PUT", self.plan_url, {"revision": pl["revision"], "deliverables": pl["deliverables"], "content": ct})
        self.assertEqual(st, 200, pl2)
        st, e = self.act(t, "approve", note="Looks right")
        self.assertEqual(st, 409, e)  # the reviewed revision is not the one now stored
        self.assertIn("changed since the handoff", e["error"])
        cur = self.call("GET", f"{self.tbase()}/{t['id']}")[1]
        self.assertEqual(cur["status"], "handed_off")
        st, t2 = self.act(t, "handoff", deliverables=[{"kind": "plan", "id": self.plan["id"]}], note="Refreshed (fictional)")
        self.assertEqual(st, 200, t2)
        self.assertEqual(t2["handoff"]["deliverables"][0]["revision"], pl2["revision"])
        st, t3 = self.act(t, "approve", note="Reviewed the new revision")
        self.assertEqual((st, t3["status"]), (200, "approved"), t3)
        ho = [e for e in t3["events"] if e["action"] == "handed_off"]
        self.assertEqual([e["snapshot"]["handoff"]["deliverables"][0]["revision"] for e in ho], [pl["revision"], pl2["revision"]])

    def test_r2_direction_changed_after_handoff(self):
        base = f"/api/brands/{self.A}/projects/{self.pA2}/consultation/directions"
        st, d = self.call("POST", base, {"from": "brand_records"})
        self.assertEqual(st, 201, d)
        st, t = self.task(p=self.pA2, responsibility="creative_direction", title="Direction for review (fictional)")
        self.assertEqual(st, 201, t)
        self.assertEqual(self.act(t, "start", p=self.pA2)[0], 200)
        st, t = self.act(t, "handoff", p=self.pA2, deliverables=[{"kind": "direction", "id": d["id"]}])
        self.assertEqual(st, 200, t)
        self.assertEqual(t["handoff"]["deliverables"][0]["revision"], d["revision"])
        st, d2 = self.call("PUT", f"{base}/{d['id']}", {"revision": d["revision"], "choices": d["choices"],
                                                         "note": "Edited after handoff (fictional)"})
        self.assertEqual(st, 200, d2)
        self.assertNotEqual(d2["revision"], d["revision"])
        st, e = self.act(t, "approve", p=self.pA2, note="ok")
        self.assertEqual(st, 409, e)

    def test_r2_immutable_kinds_unaffected(self):
        st, b = self.call("POST", f"/api/brands/{self.A}/projects/{self.pA2}/briefs", {**__import__("fictional").HALDEN_BRIEF,
                                                                                         "base_version": 0})
        self.assertIn(st, (200, 201), b)
        st, t = self.task(p=self.pA2, responsibility="brief", title="Brief for review (fictional)")
        self.assertEqual(st, 201, t)
        self.act(t, "start", p=self.pA2)
        st, t = self.act(t, "handoff", p=self.pA2, deliverables=[{"kind": "brief", "id": b["version"]}])
        self.assertEqual(st, 200, t)
        self.assertEqual(self.act(t, "approve", p=self.pA2, note="ok")[0], 200)

    # ---------------------------------------------------------------- R3 dependency integrity
    def test_r3_cycles_across_all_gating_edges(self):
        st, a = self.task(title="A (fictional)")
        st, b = self.task(title="B (fictional)", inputs=[{"kind": "task", "id": a["id"]}])
        self.assertEqual(st, 201, b)
        # direct, input edge only: A needs B's deliverables while B needs A's
        st, e = self.call("PUT", f"{self.tbase()}/{a['id']}", {"version": a["version"], "inputs": [{"kind": "task", "id": b["id"]}]})
        self.assertEqual(st, 400, e)
        self.assertIn("cycle", e["error"])
        # mixed edges: C depends_on B (explicit); A takes C as an input
        st, c = self.task(title="C (fictional)", depends_on=[b["id"]])
        self.assertEqual(st, 201, c)
        st, e = self.call("PUT", f"{self.tbase()}/{a['id']}", {"version": a["version"], "inputs": [{"kind": "task", "id": c["id"]}]})
        self.assertEqual(st, 400, e)
        st, e = self.call("PUT", f"{self.tbase()}/{a['id']}", {"version": a["version"], "depends_on": [c["id"]]})
        self.assertEqual(st, 400, e)  # indirect explicit cycle still refused
        a_now = self.call("GET", f"{self.tbase()}/{a['id']}")[1]
        self.assertEqual((a_now["version"], a_now["inputs"], a_now["depends_on"]), (a["version"], [], []))  # nothing changed
        # a non-cyclic input edge is still accepted
        st, d = self.task(title="D (fictional)", inputs=[{"kind": "task", "id": c["id"]}], depends_on=[a["id"]])
        self.assertEqual(st, 201, d)

    # ---------------------------------------------------------------- R4 inputs after start
    def test_r4_input_cleared_after_start_blocks_handoff_approval_and_complete(self):
        info = [{"kind": "info", "label": "Location", "value": "Studio 2 (fictional)"}]
        # founder-held task (no record for footage capture): complete
        st, t = self.task(responsibility="footage_capture", title="Film the kiln (fictional)", inputs=info)
        self.assertEqual(self.act(t, "start")[0], 200)
        cur = self.call("GET", f"{self.tbase()}/{t['id']}")[1]
        st, cur = self.call("POST", f"{self.tbase()}/{t['id']}/input", {"version": cur["version"], "label": "Location", "value": ""})
        self.assertEqual((st, cur["missing"]), (200, ["Location"]))
        st, e = self.act(t, "complete")
        self.assertEqual(st, 409, e)
        self.assertIn("missing inputs: Location", e["error"])
        # role-held task: handoff, and approval of an earlier handoff
        self.dlg("shot_list", ops=("update",), who="cinematography")
        st, r = self.task(responsibility="shot_list", title="Shots (fictional)", inputs=info)
        self.act(r, "start")
        st, r = self.act(r, "handoff", deliverables=[{"kind": "plan", "id": self.plan["id"]}])
        self.assertEqual(st, 200, r)
        st, r = self.call("POST", f"{self.tbase()}/{r['id']}/input", {"version": r["version"], "label": "Location", "value": ""})
        st, e = self.act(r, "approve", note="ok")
        self.assertEqual(st, 409, e)
        self.assertIn("missing inputs: Location", e["error"])
        st, r = self.call("POST", f"{self.tbase()}/{r['id']}/input", {"version": r["version"], "label": "Location",
                                                                      "value": "Studio 3 (fictional)"})
        # W2-B D2 (disclosed change): the information changed since the handoff (Studio 2 → Studio 3), so approval needs a
        # refreshed handoff first (W2-A approved the earlier handoff directly)
        self.assertEqual(self.act(r, "approve", note="ok")[0], 409)
        self.assertEqual(self.act(r, "handoff", deliverables=[{"kind": "plan", "id": self.plan["id"]}])[0], 200)
        self.assertEqual(self.act(r, "approve", note="ok")[0], 200)
        # handoff itself is also gated
        st, s = self.task(responsibility="shot_list", title="Shots 2 (fictional)", inputs=info)
        self.act(s, "start")
        s = self.call("GET", f"{self.tbase()}/{s['id']}")[1]
        self.call("POST", f"{self.tbase()}/{s['id']}/input", {"version": s["version"], "label": "Location", "value": ""})
        st, e = self.act(s, "handoff", deliverables=[{"kind": "plan", "id": self.plan["id"]}])
        self.assertEqual(st, 409, e)


if __name__ == "__main__":
    unittest.main()
