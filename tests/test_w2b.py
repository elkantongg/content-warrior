"""W2-B acceptance (docs/W2B_ACCEPTANCE.md): specialist coordination and production handoffs, through the real server.

Workspaces are FICTIONAL. AI replies are pasted through the manual bridge as TEST FIXTURES (not AI), or come from the TEST
FIXTURE runtime, whose request log proves no W2-B route causes a model request. Nothing here calls a model or an external
service.
"""
import json
import sqlite3
import sys
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import approve_via_preview  # noqa: E402  F4-D.4 I5d
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from fictional import HALDEN_BRIEF  # noqa: E402
from harness import Client, Server  # noqa: E402
from test_w2a import FIX, INCLUDE_NONE, Env, upd  # noqa: E402

from cw import office as om  # noqa: E402

LONG = ("Slow hands at the wheel, clay turning under wet fingers. " * 36)[:1900]  # under the 2000-character limit


def fill_plan(c, A, p, scenes=3, text="Wheel turning (fictional).", shots=2, extra=None):
    """A draft plan with treatment, scenes, cards, shots and schedule tasks (all founder-written fixtures)."""
    pb = f"/api/brands/{A}/projects/{p}/planning/plans"
    pl = c.call("POST", pb, {"from": "new"})[1]
    ct = pl["content"]
    ct["treatment"]["fields"]["objective"] = {"text": "Announce three glazes (fictional).", "source": None}
    ct["treatment"]["fields"]["colour"] = {"text": "Warm daylight, salt glaze whites (fictional).", "source": None}
    ct["script"]["scenes"] = [{"id": f"sc_w2b{k:05d}", "title": f"Scene {k}", "voiceover": text, "on_screen_text": "", "visual": "Hands.",
                               "duration_s": 5, "origin": "founder"} for k in range(1, scenes + 1)]
    ct["storyboard"]["cards"] = [{"id": "sb_w2b00001", "scene_id": "sc_w2b00001", "caption": "Opening frame (fictional)", "image": {"kind": "none"}, "origin": "founder"}]
    ct["shot_list"]["shots"] = [{"id": f"sh_w2b{k:05d}", "scene_id": "sc_w2b00001", "framing": "close", "movement": "static",
                                 "subject": f"Hands {k}", "duration_s": 3, "assets": "", "notes": "", "origin": "founder"} for k in range(1, shots + 1)]
    ct["schedule"]["tasks"] = [{"id": "tk_w2b00001", "title": "Shoot day (fictional)", "date": None, "depends_on": [], "footage": [],
                                "done": False, "origin": "founder"}]
    if extra:
        extra(ct)
    st, pl = c.call("PUT", f"{pb}/{pl['id']}", {"revision": pl["revision"], "deliverables": pl["deliverables"], "content": ct})
    assert st == 200, pl
    return pl


class W2bBase(Env):
    @classmethod
    def setUpClass(cls):
        cls.start()
        cls.seed()

    @classmethod
    def tearDownClass(cls):
        cls.stop()

    def project(self, name="W2-B project (fictional)", plan=True, brief=True, **kw):
        p = self.call("POST", f"/api/brands/{self.A}/projects", {"name": name})[1]["id"]
        if brief:
            self.call("POST", f"/api/brands/{self.A}/projects/{p}/briefs", {**HALDEN_BRIEF, "base_version": 0})
        pl = fill_plan(self.c, self.A, p, **kw) if plan else None
        return p, pl

    def obase(self, p):
        return f"/api/brands/{self.A}/projects/{p}/office"

    def mk_task(self, p, **body):
        body.setdefault("title", "Task (fictional)")
        st, t = self.call("POST", f"{self.obase(p)}/tasks", body)
        self.assertEqual(st, 201, t)
        return t

    def do(self, p, t, action, expect=200, **kw):
        cur = self.call("GET", f"{self.obase(p)}/tasks/{t['id']}")[1]
        st, out = self.call("POST", f"{self.obase(p)}/tasks/{t['id']}/action", {"action": action, "version": cur["version"], **kw})
        self.assertEqual(st, expect, out)
        return out

    def pkg(self, p, t):
        st, out = self.call("GET", f"{self.obase(p)}/tasks/{t['id']}/package")
        self.assertEqual(st, 200, out)
        return out

    def dl(self, p, resp, expect=201, **kw):
        st, d = self.delegate(resp, p=p, **kw)
        self.assertEqual(st, expect, d)
        return d

    def save_plan(self, p, fn):
        pb = f"/api/brands/{self.A}/projects/{p}/planning/plans"
        pl = next(x for x in self.call("GET", f"/api/brands/{self.A}/projects/{p}/planning")[1]["plans"] if x["status"] == "draft")
        pl = self.call("GET", f"{pb}/{pl['id']}")[1]
        ct = pl["content"]
        fn(ct)
        st, out = self.call("PUT", f"{pb}/{pl['id']}", {"revision": pl["revision"], "deliverables": pl["deliverables"], "content": ct})
        self.assertEqual(st, 200, out)
        return out

    def coord(self, p):
        st, out = self.call("GET", f"{self.obase(p)}/coordination")
        self.assertEqual(st, 200, out)
        return {r["key"]: r for r in out["responsibilities"]}


class W2bDelegation(W2bBase, unittest.TestCase):
    # ---------------------------------------------------------------- B2 narrow scope validated against the plan
    def test_b2_scope_validation(self):
        n0 = self.count("delegations")
        ok = {"targets": [{"section": "scenes", "id": "sc_w2a00003", "fields": ["duration_s"]}]}
        bad = [({"targets": [{"section": "scenes", "id": "sc_w2a00001", "fields": ["title"]}]}, ("update",), 409, "locked"),
               ({"targets": [{"section": "scenes", "id": "sc_nothere01", "fields": ["title"]}]}, ("update",), 400, "not a scene"),
               ({"targets": [{"section": "scenes", "id": "sc_w2a00003", "fields": ["caption"]}]}, ("update",), 400, "fields"),
               (ok, ("add", "update"), 400, "only updates")]
        for scope, ops, code, words in bad:
            st, e = self.delegate("script", ops=ops, scope=scope)
            self.assertEqual(st, code, (scope, e))
            self.assertIn(words, e["error"])
        st, e = self.delegate("script", ops=("update",), scope=ok, project=False)  # item scope on a workspace-wide record
        self.assertEqual(st, 400, e)
        self.assertIn("whole-workspace", e["error"])
        st, e = self.delegate("script", ops=("update",), scope=ok, p=self.pA2)  # a project without a plan
        self.assertEqual(st, 400, e)
        self.assertEqual(self.count("delegations"), n0)  # nothing stored
        st, w = self.delegate("treatment", ops=("update",), scope={"targets": [{"section": "treatment", "field": "pacing"}]}, project=False)
        self.assertEqual(st, 201, w)  # treatment fields may narrow a whole-workspace record
        self.end(w)
        d = self.dl(self.pA, "script", ops=("update",), scope=ok)
        self.assertEqual(d["scope"], ok)
        # revising to a locked item is refused; a stale version is refused; nothing changes
        st, e = self.call("PUT", f"/api/brands/{self.A}/delegations/{d['id']}", {"version": d["version"], "mode": "delegated",
                          "assignee_kind": "role", "assignee": "copywriting", "operations": ["update"],
                          "scope": {"targets": [{"section": "scenes", "id": "sc_w2a00001", "fields": ["title"]}]}})
        self.assertEqual(st, 409, e)
        st, e = self.call("PUT", f"/api/brands/{self.A}/delegations/{d['id']}", {"version": d["version"] + 5, "mode": "delegated",
                          "assignee_kind": "role", "assignee": "copywriting", "operations": ["update"], "scope": ok})
        self.assertEqual(st, 409, e)
        self.assertEqual(self.call("GET", f"/api/brands/{self.A}/delegations/{d['id']}")[1]["version"], 1)
        # A5 still holds: an op outside the scope makes the reply invalid
        st, rq = self.request(delegation=d["id"], scope=ok, text="Shorten the coffee scene (fictional).")
        self.assertEqual(st, 201, rq)
        p = self.imp(rq, upd("op1", "sc_w2a00003", title="Coffee, later (fictional)"))
        self.assertEqual(p["status"], "invalid")
        self.end(d)

    # ---------------------------------------------------------------- B3 effective precedence, B4 history
    def test_b3_precedence_and_b4_history(self):
        p, _ = self.project("Precedence (fictional)")
        self.assertEqual(self.coord(p)["script"]["holder"]["recorded"], False)  # no record: the founder holds it
        w = self.dl(None, "script", ops=("update",), project=False)
        s = self.coord(p)["script"]
        self.assertEqual((s["holder"]["level"], s["holder"]["delegation_id"], s["overridden_workspace_record"]), ("workspace", w["id"], None))
        r = self.dl(p, "script", ops=(), mode="retained")
        s = self.coord(p)["script"]
        self.assertEqual((s["holder"]["level"], s["holder"]["mode"]), ("project", "retained"))
        self.assertEqual(s["overridden_workspace_record"]["id"], w["id"])
        lst = {x["id"]: x["effective"] for x in self.call("GET", f"/api/brands/{self.A}/delegations?project={p}")[1]["delegations"]}
        self.assertEqual((lst[w["id"]], lst[r["id"]]), (False, True))  # API list agrees
        self.end(r)
        n = self.dl(p, "script", ops=("update",), scope={"targets": [{"section": "scenes", "id": "sc_w2b00002", "fields": ["voiceover"]}]})
        s = self.coord(p)["script"]
        self.assertEqual((s["holder"]["delegation_id"], s["holder"]["scope_text"]), (n["id"], "scenes sc_w2b00002 (voiceover)"))
        self.end(n)
        s = self.coord(p)["script"]
        self.assertEqual((s["holder"]["level"], s["overridden_workspace_record"]), ("workspace", None))  # workspace effective again
        # B4: revise holder → collaborator, then reclaim; history names the changed fields per version
        url = f"/api/brands/{self.A}/delegations/{w['id']}"
        st, w2 = self.call("PUT", url, {"version": 1, "mode": "shared", "assignee_kind": "role", "assignee": "content_strategy",
                                        "operations": ["update", "add"], "task": w["task"]})
        self.assertEqual(st, 200, w2)
        st, w3 = self.call("PUT", url, {"version": 2, "mode": "delegated", "assignee_kind": "collaborator", "assignee": "Ana (fictional)",
                                        "approval": "deliverable", "task": w["task"]})
        self.assertEqual(st, 200, w3)
        st, w4 = self.call("POST", f"{url}/reclaim", {"version": 3})
        h = self.call("GET", url)[1]["history"]
        self.assertEqual([x["action"] for x in h], ["created", "revised", "revised", "reclaimed"])
        self.assertEqual(h[0]["changes"], [])
        self.assertEqual(set(h[1]["changes"]), {"mode", "assignee", "operations"})
        self.assertEqual(set(h[2]["changes"]), {"mode", "assignee_kind", "assignee", "operations", "approval"})
        self.assertEqual(set(h[3]["changes"]), {"mode", "assignee_kind", "assignee", "approval"})
        con = sqlite3.connect(self.tmp / "data" / "cw.sqlite3")
        with self.assertRaises(sqlite3.DatabaseError):
            con.execute("UPDATE delegation_revisions SET action='x' WHERE delegation_id=?", (w["id"],))
        con.close()
        self.end(w)

    # ---------------------------------------------------------------- B5 authority continuity (D1)
    def test_b5_authority_continuity(self):
        w = self.dl(None, "script", ops=("update",), project=False)
        def override_then_end():
            r = self.dl(self.pA, "script", ops=(), mode="retained")
            self.end(r)
        # (a) prepared → override created and ended → import: invalid, with the reason
        st, rq = self.request(delegation=w["id"])
        self.assertEqual(st, 201, rq)
        override_then_end()
        p = self.imp(rq, upd("op1", "sc_w2a00002", title="Wheel, slowly (fictional)"))
        self.assertEqual(p["status"], "invalid")
        self.assertIn("changed after this request was prepared", " ".join(p["errors"]))
        # (b) imported → override created and ended → accept: 409, nothing applied
        st, rq = self.request(delegation=w["id"])
        p = self.imp(rq, upd("op1", "sc_w2a00002", title="Wheel, slowly (fictional)"))
        self.assertEqual(p["status"], "proposed", p.get("errors"))
        rev = self.plan_now()["revision"]
        override_then_end()
        st, e = self.accept(p, ["op1"])
        self.assertEqual(st, 409, e)
        self.assertEqual(self.plan_now()["revision"], rev)
        # (c) a record of ANOTHER project does not interrupt this project's authority; no interruption → W2-A behaviour
        st, rq = self.request(delegation=w["id"])
        other = self.dl(self.pA2, "script", ops=(), mode="retained")
        p = self.imp(rq, upd("op1", "sc_w2a00002", title="Wheel, slowly (fictional)"))
        self.assertEqual(p["status"], "proposed", p.get("errors"))
        st, out = self.accept(p, ["op1"])
        self.assertEqual(st, 200, out)
        self.end(other)
        # accepted proposals are historical records: later authority changes do not touch them
        override_then_end()
        self.assertEqual(self.call("GET", f"{self.pbase}/{p['id']}")[1]["status"], "accepted")
        # snapshots prepared before W2-B (no authority_seq) fall back to the request time
        con = sqlite3.connect(self.tmp / "data" / "cw.sqlite3")
        con.row_factory = sqlite3.Row
        snap = om.snapshot(om._drow(con.execute("SELECT * FROM delegations WHERE id=?", (w["id"],)).fetchone()))
        self.assertNotIn("authority_seq", snap)
        with self.assertRaises(om.DelegationChanged):
            om.check_current(con, self.A, self.pA, snap, since="2000-01-01T00:00:00.000+00:00")
        om.check_current(con, self.A, self.pA, snap, since="2999-01-01T00:00:00.000+00:00")  # nothing later: allowed
        con.close()
        self.end(w)


class W2bPackages(W2bBase, unittest.TestCase):
    # ---------------------------------------------------------------- B6 relevance, B16 labelling
    def test_b6_relevance_and_b16_labels(self):
        p, pl = self.project("Relevance (fictional)")
        cb = f"/api/brands/{self.A}/projects/{p}/consultation/directions"
        d1 = self.call("POST", cb, {"from": "brand_records"})[1]
        self.assertEqual(approve_via_preview(self.call, f"{cb}/{d1['id']}/approve", {"revision": d1["revision"]})[0], 200)
        self.dl(p, "script", ops=("update",), task="Tighten every voiceover to one sentence (fictional).")
        script = self.mk_task(p, responsibility="script", title="Voiceover pass (fictional)", description="Keep the tone calm.",
                              inputs=[{"kind": "brief"}, {"kind": "plan"}, {"kind": "info", "label": "Narrator", "value": "Founder (fictional)"}],
                              deliverables=["Script v2"])
        colour = self.mk_task(p, responsibility="colour", title="Grade look (fictional)",
                              inputs=[{"kind": "direction"}, {"kind": "info", "label": "Monitor calibration"}])
        editing = self.mk_task(p, responsibility="editing", title="Rough cut (fictional)", inputs=[{"kind": "task", "id": script["id"]}])
        ps = self.pkg(p, script)
        self.assertEqual(set(ps["plan"]["sections"]), {"treatment", "scenes"})
        self.assertTrue({"tone_of_voice", "audience"} <= set(ps["brand"]))
        self.assertNotIn("palette", ps["brand"])
        fi = ps["founder_instructions"]
        self.assertEqual((fi["delegation_task"], fi["task_description"]), ("Tighten every voiceover to one sentence (fictional).", "Keep the tone calm."))
        self.assertEqual(fi["provided_information"], [{"label": "Narrator", "value": "Founder (fictional)"}])
        self.assertEqual((ps["holder"]["runs_nothing"], ps["authority"]["operations"], ps["authority"]["plan_sections_changeable"]),
                         (True, ["update"], ["scenes"]))
        self.assertIn("No AI was involved", ps["capability"])
        pc = self.pkg(p, colour)
        self.assertEqual(set(pc["plan"]["sections"]), {"treatment", "shots"})
        self.assertIn("palette", pc["brand"])
        self.assertNotIn("tone_of_voice", pc["brand"])
        self.assertIsNotNone(pc["decisions"]["approved_direction"])
        self.assertEqual(pc["missing"], ["Monitor calibration"])
        self.assertEqual(pc["authority"]["plan_sections_changeable"], [])
        # upstream: approve the script task with a plan handoff; the editing package names the exact plan revision
        self.do(p, script, "start")
        self.do(p, script, "handoff", deliverables=[{"kind": "plan", "id": pl["id"]}], note="Voiceover done (fictional)")
        self.do(p, script, "request_changes", note="Scene 2 is still two sentences.")
        self.assertEqual(self.pkg(p, script)["founder_instructions"]["change_requests"], ["Scene 2 is still two sentences."])
        self.do(p, script, "start")
        self.do(p, script, "handoff", deliverables=[{"kind": "plan", "id": pl["id"]}])
        self.do(p, script, "approve")
        pe = self.pkg(p, editing)
        self.assertEqual(set(pe["plan"]["sections"]), {"scenes", "cards", "shots"})
        up = pe["upstream"][0]
        self.assertEqual((up["task"], up["status"], up["deliverables"][0]["kind"], up["deliverables"][0]["revision"]),
                         ("Voiceover pass (fictional)", "approved", "plan", pl["revision"]))
        self.assertEqual(up["moved_since_approval"], [])
        self.save_plan(p, lambda ct: ct["script"]["scenes"][0].update(title="Scene one (fictional)"))
        self.assertEqual(len(self.pkg(p, editing)["upstream"][0]["moved_since_approval"]), 1)  # drift is shown, not hidden
        st, _, txt = self.c.raw("GET", f"{self.obase(p)}/tasks/{editing['id']}/package.txt", headers={"Cookie": f"cw_session={self.c.cookie}"})
        self.assertEqual(st, 200)
        self.assertIn(b"runs nothing", txt)
        self.assertIn(b"It is not an instruction", txt)

    # ---------------------------------------------------------------- B7 isolation and size
    def test_b7_isolation_and_size(self):
        p, _ = self.project("Big plan (fictional)", scenes=60, text=LONG, shots=60)
        self.dl(p, "editing", ops=(), mode="delegated", kind="collaborator", who="Rui (fictional)", approval="deliverable")
        t = self.mk_task(p, responsibility="editing", title="Assembly (fictional)", description=LONG[:1900])
        a = self.call("GET", f"{self.obase(p)}/tasks/{t['id']}/package")
        b = self.call("GET", f"{self.obase(p)}/tasks/{t['id']}/package")
        raw = json.dumps({k: x for k, x in a[1].items() if k != "delivery_record"}, sort_keys=True, ensure_ascii=False,
                         separators=(",", ":")).encode()  # F2-D.1 A1: the AI-facing package is measured
        self.assertLessEqual(len(raw), om.PACKAGE_LIMIT)
        self.assertTrue(a[1]["omitted"])
        self.assertEqual(a, b)  # same DB → identical
        blob = json.dumps(a[1]) + json.dumps(self.call("GET", f"{self.obase(p)}/coordination")[1])
        for other in ("Northbound", self.B, self.pB, self.pA, self.pA2, "Clay reel"):
            self.assertNotIn(other, blob)
        for url in (f"/api/brands/{self.B}/projects/{p}/office/tasks/{t['id']}/package",
                    f"/api/brands/{self.A}/projects/{self.pA2}/office/tasks/{t['id']}/package",
                    f"/api/brands/{self.A}/projects/{self.pA2}/office/tasks/{t['id']}/package.txt",
                    f"/api/brands/{self.B}/projects/{p}/office/coordination"):
            self.assertEqual(self.call("GET", url)[0], 404, url)

    # ---------------------------------------------------------------- B8 manual bridge, B9 no inference
    def test_b8_bridge_and_b9_no_inference(self):
        n_payloads = len(self.payloads())
        p, pl = self.project("Bridge (fictional)")
        d = self.dl(p, "script", ops=("update",), task="Shorten the voiceover (fictional).")
        t = self.mk_task(p, responsibility="script", title="Shorter voiceover (fictional)", inputs=[{"kind": "info", "label": "Length", "value": "20 s"}])
        base = f"/api/brands/{self.A}/projects/{p}/proposals"
        def req(task_id, task="script"):
            pl_ = self.call("GET", f"/api/brands/{self.A}/projects/{p}/planning/plans/{pl['id']}")[1]
            return self.call("POST", f"{base}/requests", {"task": task, "request": "Tighten the voiceover across the script (fictional).", "plan_id": pl["id"],
                                                         "plan_revision": pl_["revision"], "include": INCLUDE_NONE, "references": [],
                                                         "office_task_id": task_id})
        st, rq = req(t["id"])
        self.assertEqual(st, 201, rq)
        self.assertEqual((rq["selection"]["delegation"]["id"], rq["selection"]["office_task"]), (d["id"], {"id": t["id"]}))
        self.assertIn('"assignment":{', rq["package"])
        self.assertIn("- ASSIGNMENT:", rq["package"])
        self.assertIn("Shorten the voiceover (fictional).", rq["package"])
        # refusals: nothing stored
        n = self.count("ai_requests")
        ed = self.mk_task(p, responsibility="editing", title="Cut (fictional)")
        self.assertEqual(req(ed["id"])[0], 409)  # no plan items
        sb = self.mk_task(p, responsibility="storyboard", title="Boards (fictional)")
        self.assertEqual(req(sb["id"], "storyboard")[0], 409)  # founder-held
        cancelled = self.mk_task(p, responsibility="script", title="Old (fictional)")
        self.do(p, cancelled, "cancel")
        self.assertEqual(req(cancelled["id"])[0], 409)  # closed
        self.assertEqual(req("ot_" + "0" * 16)[0], 404)
        self.assertEqual(self.count("ai_requests"), n)
        # a request without office_task_id carries no assignment
        pl_ = self.call("GET", f"/api/brands/{self.A}/projects/{p}/planning/plans/{pl['id']}")[1]
        st, plain = self.call("POST", f"{base}/requests", {"task": "script", "request": "Tighten the voiceover across the script (fictional).", "plan_id": pl["id"],
                                                           "plan_revision": pl_["revision"], "include": INCLUDE_NONE, "references": []})
        self.assertNotIn("assignment", plain["package"])
        self.assertNotIn("ASSIGNMENT", plain["package"])
        # starting the task does not make the request stale; changing what the specialist was told does
        self.do(p, t, "start")
        reply = {"request_id": rq["id"], "summary": "fixture", "ops": [upd("op1", "sc_w2b00001", voiceover="Clay turns (fictional).")]}
        st, ok = self.call("POST", f"{base}/requests/{rq['id']}/import", {"text": json.dumps(reply), "declared_runtime": FIX})
        self.assertEqual((st, ok["status"]), (201, "proposed"), ok)
        st, rq2 = req(t["id"])
        cur = self.call("GET", f"{self.obase(p)}/tasks/{t['id']}")[1]
        self.assertEqual(self.call("POST", f"{self.obase(p)}/tasks/{t['id']}/input", {"version": cur["version"], "label": "Length", "value": "15 s"})[0], 200)
        st, bad = self.call("POST", f"{base}/requests/{rq2['id']}/import",
                            {"text": json.dumps({**reply, "request_id": rq2["id"]}), "declared_runtime": FIX})
        self.assertEqual(st, 409)
        self.assertIn("assignment", bad["error"])
        self.assertEqual(self.call("GET", f"{self.obase(p)}/tasks/{t['id']}")[1]["requests"][0]["id"], rq["id"])
        # B9: no W2-B route caused a model request
        for url in (f"{self.obase(p)}", f"{self.obase(p)}/coordination", f"{self.obase(p)}/tasks/{t['id']}/package"):
            self.assertEqual(self.call("GET", url)[0], 200)
        self.assertEqual(len(self.payloads()), n_payloads)


class W2bHandoffs(W2bBase, unittest.TestCase):
    # ---------------------------------------------------------------- B10 input integrity (D2)
    def test_b10_input_integrity(self):
        p, pl = self.project("Inputs (fictional)")
        cb = f"/api/brands/{self.A}/projects/{p}/consultation/directions"
        d1 = self.call("POST", cb, {"from": "brand_records"})[1]
        approve_via_preview(self.call, f"{cb}/{d1['id']}/approve", {"revision": d1["revision"]})
        t = self.mk_task(p, responsibility="script", title="Script (fictional)",
                         inputs=[{"kind": "brief"}, {"kind": "plan"}, {"kind": "direction"}, {"kind": "info", "label": "Narrator", "value": "A"}])
        def handoff():
            self.do(p, t, "handoff", deliverables=[{"kind": "brief", "id": 1}])
        self.do(p, t, "start")
        handoff()
        # an irrelevant plan section (schedule) changes: shown, not blocking
        self.save_plan(p, lambda ct: ct["schedule"]["tasks"][0].update(title="Shoot day moved (fictional)"))
        sh = self.call("GET", f"{self.obase(p)}/tasks/{t['id']}")[1]["since_handoff"]
        self.assertEqual((sh["blocking"], [x["material"] for x in sh["inputs"]]), (False, [False]))
        self.assertIn("not relied on", sh["inputs"][0]["detail"])
        self.do(p, t, "approve")
        # each material change blocks approval until a refreshed handoff
        t2 = self.mk_task(p, responsibility="script", title="Script 2 (fictional)",
                          inputs=[{"kind": "brief"}, {"kind": "plan"}, {"kind": "direction"}, {"kind": "info", "label": "Narrator", "value": "A"}])
        t = t2
        self.do(p, t, "start")
        changes = [
            ("Production plan", lambda: self.save_plan(p, lambda ct: ct["script"]["scenes"][1].update(voiceover="New line (fictional)."))),
            ("Brief", lambda: self.call("POST", f"/api/brands/{self.A}/projects/{p}/briefs", {**HALDEN_BRIEF, "notes": "v2 (fictional)",
                                                                                           "base_version": 1})),
            ("Narrator", lambda: self.call("POST", f"{self.obase(p)}/tasks/{t['id']}/input",
                                           {"version": self.call("GET", f"{self.obase(p)}/tasks/{t['id']}")[1]["version"], "label": "Narrator", "value": "B"})),
            ("Approved creative direction", lambda: self._new_direction(cb)),
        ]
        for label, change in changes:
            handoff()
            change()
            e = self.do(p, t, "approve", expect=409)
            self.assertIn(label, e["error"])
            self.assertEqual(self.call("GET", f"{self.obase(p)}/tasks/{t['id']}")[1]["status"], "handed_off")
            self.assertTrue(self.call("GET", f"{self.obase(p)}/tasks/{t['id']}")[1]["since_handoff"]["blocking"])
            self.do(p, t, "request_changes", note=f"Re-check against the new {label} (fictional).")
            self.do(p, t, "start")
        handoff()
        handoff()  # refreshed handoff of the same state
        self.do(p, t, "approve")
        ev = self.call("GET", f"{self.obase(p)}/tasks/{t['id']}")[1]["events"]
        self.assertEqual(sum(e["action"] == "handed_off" for e in ev), 6)  # every handoff kept in history
        # a handoff recorded before W2-B (no input identities) needs a refresh
        t3 = self.mk_task(p, responsibility="sound", title="Sound (fictional)", inputs=[{"kind": "brief"}])
        self.do(p, t3, "start")
        self.do(p, t3, "handoff", deliverables=[{"kind": "brief", "id": 2}])
        con = sqlite3.connect(self.tmp / "data" / "cw.sqlite3")
        h = json.loads(con.execute("SELECT handoff FROM office_tasks WHERE id=?", (t3["id"],)).fetchone()[0])
        h.pop("inputs")
        con.execute("UPDATE office_tasks SET handoff=? WHERE id=?", (json.dumps(h), t3["id"]))
        con.commit()
        con.close()
        self.assertIn("before input revisions were kept", self.do(p, t3, "approve", expect=409)["error"])
        self.do(p, t3, "handoff", deliverables=[{"kind": "brief", "id": 2}])
        self.do(p, t3, "approve")

    def _new_direction(self, cb):
        d = self.call("POST", cb, {"from": "approved"})[1]
        st, out = approve_via_preview(self.call, f"{cb}/{d['id']}/approve", {"revision": d["revision"]})
        self.assertEqual(st, 200, out)

    # ---------------------------------------------------------------- B12 review, B13 coordination, B15 flexible
    def test_b12_b13_b15_review_coordination_flexible(self):
        p, pl = self.project("Coordination (fictional)")
        self.dl(p, "script", ops=("update",))
        self.dl(p, "shot_list", ops=("update",), who="cinematography")
        script = self.mk_task(p, responsibility="script", title="Script (fictional)")
        shots = self.mk_task(p, responsibility="shot_list", title="Shots (fictional)", inputs=[{"kind": "task", "id": script["id"]}])
        info = self.mk_task(p, responsibility="schedule", title="Schedule (fictional)", inputs=[{"kind": "info", "label": "Shoot date"}])
        review = self.mk_task(p, responsibility="treatment", title="Treatment (fictional)")
        cr = self.mk_task(p, responsibility="storyboard", title="Boards (fictional)")
        done = self.mk_task(p, responsibility="colour", title="Look (fictional)")
        # B12: role-held work is handed off and reviewed, never completed directly; request changes needs a note
        self.do(p, script, "start")
        self.assertIn("handed off and reviewed", self.do(p, script, "complete", expect=409)["error"])
        self.do(p, review, "start")
        self.do(p, review, "handoff", deliverables=[{"kind": "plan", "id": pl["id"]}])
        self.do(p, cr, "start")
        self.do(p, cr, "handoff", deliverables=[{"kind": "plan", "id": pl["id"]}])
        self.assertEqual(self.do(p, cr, "request_changes", expect=400)["error"], "say what needs to change")
        self.do(p, cr, "request_changes", note="Add the glaze close-up (fictional).")
        self.do(p, done, "start")
        self.do(p, done, "complete")  # founder-held: completed directly by the founder
        g = {k: {gk: [x["title"] for x in gv] for gk, gv in r["groups"].items() if gv} for k, r in self.coord(p).items() if r["tasks"]}
        self.assertEqual(g, {"script": {"in_progress": ["Script (fictional)"]},
                             "shot_list": {"blocked": ["Shots (fictional)"]},
                             "schedule": {"blocked": ["Schedule (fictional)"]},
                             "treatment": {"review_ready": ["Treatment (fictional)"]},
                             "storyboard": {"changes_requested": ["Boards (fictional)"]},
                             "colour": {"approved": ["Look (fictional)"]}})
        c = self.coord(p)
        self.assertEqual(c["shot_list"]["groups"]["blocked"][0]["reasons"], ["missing: Deliverables of “Script (fictional)”"])
        self.assertEqual(c["schedule"]["groups"]["blocked"][0]["reasons"], ["missing: Shoot date"])
        self.assertEqual(c["shot_list"]["holder"]["assignee_label"], "Cinematography guidance (role)")
        # upstream approval unblocks downstream, which names the exact record and revision relied upon
        self.do(p, script, "handoff", deliverables=[{"kind": "plan", "id": pl["id"]}])
        self.do(p, script, "approve")
        c = self.coord(p)
        row = c["shot_list"]["groups"]["available"][0]
        self.assertEqual(row["upstream"][0]["deliverables"][0]["revision"], pl["revision"])
        self.assertEqual(row["relies_on"], ["Deliverables of “Script (fictional)” (approved handoff)"])
        # B15: a project with nothing else and no specialist; a narrow task alone; any order
        empty = self.call("POST", f"/api/brands/{self.A}/projects", {"name": "Bare (fictional)"})[1]["id"]
        t = self.mk_task(empty, responsibility="sound", title="Room tone (fictional)")
        pk = self.pkg(empty, t)
        self.assertEqual((pk["plan"], pk["brief"], pk["holder"]["label"], pk["upstream"]), (None, None, "You (founder)", []))
        self.do(empty, t, "start")
        self.do(empty, t, "complete")
        self.assertEqual(self.coord(empty)["sound"]["groups"]["approved"][0]["title"], "Room tone (fictional)")


class W2bPersistence(W2bBase, unittest.TestCase):
    # ---------------------------------------------------------------- B14 persistence and concurrency
    def test_b14_restart_and_concurrency(self):
        p, pl = self.project("Persist (fictional)")
        d = self.dl(p, "script", ops=("update",))
        t = self.mk_task(p, responsibility="script", title="Script (fictional)", inputs=[{"kind": "plan"}])
        self.do(p, t, "start")
        self.do(p, t, "handoff", deliverables=[{"kind": "plan", "id": pl["id"]}])
        urls = [self.obase(p), f"{self.obase(p)}/coordination", f"{self.obase(p)}/tasks/{t['id']}", f"{self.obase(p)}/tasks/{t['id']}/package",
                f"/api/brands/{self.A}/delegations/{d['id']}"]
        before = [self.call("GET", u)[1] for u in urls]
        self.server.stop()
        self.__class__.server = Server(self.tmp / "data")
        self.__class__.c = Client(self.server)
        self.c.login()
        self.assertEqual([self.call("GET", u)[1] for u in urls], before)
        # concurrency: two revisions at the same version → one 200, one 409
        def race(fn):
            out, gate = [], threading.Barrier(2)
            def run():
                c = Client(self.server)
                c.cookie, c.csrf = self.c.cookie, self.c.csrf
                gate.wait()
                out.append(fn(c)[0])
            th = [threading.Thread(target=run) for _ in range(2)]
            [x.start() for x in th]
            [x.join() for x in th]
            return sorted(out)
        body = {"version": d["version"], "mode": "shared", "assignee_kind": "role", "assignee": "content_strategy", "operations": ["update"]}
        self.assertEqual(race(lambda c: c.call("PUT", f"/api/brands/{self.A}/delegations/{d['id']}", body)), [200, 409])
        v = self.call("GET", f"{self.obase(p)}/tasks/{t['id']}")[1]["version"]
        self.assertEqual(race(lambda c: c.call("POST", f"{self.obase(p)}/tasks/{t['id']}/action",
                                               {"action": "request_changes", "version": v, "note": "Again (fictional)."})), [200, 409])
        self.assertEqual(len(self.call("GET", f"/api/brands/{self.A}/delegations/{d['id']}")[1]["history"]), 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
