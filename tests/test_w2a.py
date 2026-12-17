"""W2-A acceptance (docs/W2A_ACCEPTANCE.md): Production Office foundations through the real server (`python3 -m cw`).

Workspaces are FICTIONAL. AI replies are pasted through the manual bridge or come from the TEST FIXTURE runtime; neither is
AI. Nothing here calls a model or an external service.
"""
import json
import shutil
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import approve_via_preview  # noqa: E402  F4-D.4 I5d
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import harness  # noqa: E402
from fictional import HALDEN, HALDEN_BRIEF, NORTHBOUND  # noqa: E402
from harness import REPO, Client, Server  # noqa: E402
from test_w1_5 import table_hashes  # noqa: E402
from test_w1f import FixtureEnv  # noqa: E402

from cw import office as om  # noqa: E402

FIX = "Test fixture (not AI)"
SCENES = [
    {"id": "sc_w2a00001", "title": "Clay", "voiceover": "Wet clay.", "on_screen_text": "", "visual": "Hands.", "duration_s": 6,
     "origin": "founder", "locked": True},
    {"id": "sc_w2a00002", "title": "Wheel", "voiceover": "By hand.", "on_screen_text": "", "visual": "Wheel.", "duration_s": 6,
     "origin": "founder"},
    {"id": "sc_w2a00003", "title": "Coffee", "voiceover": "First pour.", "on_screen_text": "", "visual": "Pour.", "duration_s": 6,
     "origin": "founder"},
]
TASKS = [{"id": "tk_w2a00001", "title": "Shoot day", "date": None, "depends_on": [], "footage": [], "done": False, "origin": "founder"}]
INCLUDE_NONE = {"brand": False, "brief": False, "direction": False, "annotations": False}
D1 = (date.today() + timedelta(days=30)).isoformat()
D2 = (date.today() + timedelta(days=40)).isoformat()
PAST = (date.today() - timedelta(days=3)).isoformat()


def upd(oid, target, **ch):
    return {"id": oid, "op": "update", "section": "scenes", "target": target, "changes": ch}


def add_scene(oid, title="New"):
    return {"id": oid, "op": "add", "section": "scenes", "item": {"title": title, "voiceover": "", "on_screen_text": "", "visual": "",
                                                                    "duration_s": 3}}


class Env(FixtureEnv):
    @classmethod
    def seed(cls):
        c = cls.c
        cls.A = c.call("POST", "/api/brands", HALDEN)[1]["id"]
        cls.B = c.call("POST", "/api/brands", NORTHBOUND)[1]["id"]
        cls.pA = c.call("POST", f"/api/brands/{cls.A}/projects", {"name": "Clay reel (fictional)"})[1]["id"]
        cls.pA2 = c.call("POST", f"/api/brands/{cls.A}/projects", {"name": "Empty project (fictional)"})[1]["id"]
        cls.pB = c.call("POST", f"/api/brands/{cls.B}/projects", {"name": "Northbound winter (fictional)"})[1]["id"]
        pl = c.call("POST", f"/api/brands/{cls.A}/projects/{cls.pA}/planning/plans", {"from": "new"})[1]
        ct = pl["content"]
        ct["script"]["scenes"] = json.loads(json.dumps(SCENES))
        ct["schedule"]["tasks"] = json.loads(json.dumps(TASKS))
        st, cls.plan = c.call("PUT", f"/api/brands/{cls.A}/projects/{cls.pA}/planning/plans/{pl['id']}",
                              {"revision": pl["revision"], "deliverables": pl["deliverables"], "content": ct})
        assert st == 200, cls.plan
        cls.plan_url = f"/api/brands/{cls.A}/projects/{cls.pA}/planning/plans/{pl['id']}"
        cls.pbase = f"/api/brands/{cls.A}/projects/{cls.pA}/proposals"
        plB = c.call("POST", f"/api/brands/{cls.B}/projects/{cls.pB}/planning/plans", {"from": "new"})[1]
        cls.planB = plB["id"]

    # helpers
    def plan_now(self):
        return self.call("GET", self.plan_url)[1]

    def delegate(self, resp="script", ops=("update",), scope=None, mode="delegated", kind="role", who="copywriting", project=True,
                 b=None, p=None, **extra):
        body = {"responsibility": resp, "mode": mode, "task": f"{resp} work (fictional)", **extra}
        if mode != "retained":
            body.update(assignee_kind=kind, assignee=who)
        if ops:
            body["operations"] = list(ops)
        if scope:
            body["scope"] = scope
        if project:
            body["project_id"] = p or self.pA
        return self.call("POST", f"/api/brands/{b or self.A}/delegations", body)

    def end(self, d):
        cur = self.call("GET", f"/api/brands/{self.A}/delegations/{d['id']}")[1]
        if cur["status"] == "active":
            st, _ = self.call("POST", f"/api/brands/{self.A}/delegations/{d['id']}/end", {"version": cur["version"]})
            assert st == 200

    def request(self, task="script", text="Revise the script (fictional).", delegation=None, scope=None):
        pl = self.plan_now()
        body = {"task": task, "request": text, "plan_id": pl["id"], "plan_revision": pl["revision"], "include": INCLUDE_NONE,
                "references": []}
        if delegation:
            body["delegation_id"] = delegation
        if scope:
            body["scope"] = scope
        return self.call("POST", f"{self.pbase}/requests", body)

    def imp(self, rq, *ops):
        st, p = self.call("POST", f"{self.pbase}/requests/{rq['id']}/import",
                          {"text": json.dumps({"request_id": rq["id"], "summary": "fixture", "ops": list(ops)}),
                           "declared_runtime": FIX})
        assert st in (201, 409), (st, p)
        return p

    def accept(self, p, ops):
        return self.call("POST", f"{self.pbase}/{p['id']}/accept",
                         {"plan_revision": p["request"]["plan_revision"], "selected": [{"op": o} for o in ops]})

    def count(self, table):
        con = sqlite3.connect(f"file:{self.tmp / 'data' / 'cw.sqlite3'}?mode=ro", uri=True)
        try:
            return con.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
        finally:
            con.close()

    def task(self, p=None, **body):
        body.setdefault("responsibility", "editing")
        body.setdefault("title", "Task (fictional)")
        return self.call("POST", f"/api/brands/{self.A}/projects/{p or self.pA}/office/tasks", body)

    def act(self, t, action, p=None, **kw):
        cur = self.call("GET", f"/api/brands/{self.A}/projects/{p or self.pA}/office/tasks/{t['id']}")[1]
        return self.call("POST", f"/api/brands/{self.A}/projects/{p or self.pA}/office/tasks/{t['id']}/action",
                         {"action": action, "version": cur["version"], **kw})


class W2aOffice(Env, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.start()
        cls.seed()

    @classmethod
    def tearDownClass(cls):
        cls.stop()

    # ---------------------------------------------------------------- A1 isolation
    def test_a1_isolation(self):
        st, d = self.delegate("editing", ops=(), who="video_editing")
        self.assertEqual(st, 201, d)
        try:
            n0 = (self.count("delegations"), self.count("delegation_revisions"), self.count("office_tasks"))
            # another workspace's id in the URL, or another workspace's project in the body: 404, nothing changes
            for m, path, body in (
                    ("GET", f"/api/brands/{self.B}/delegations/{d['id']}", None),
                    ("PUT", f"/api/brands/{self.B}/delegations/{d['id']}", {"mode": "retained", "version": 1}),
                    ("POST", f"/api/brands/{self.B}/delegations/{d['id']}/reclaim", {"version": 1}),
                    ("POST", f"/api/brands/{self.B}/delegations/{d['id']}/end", {"version": 1}),
                    ("POST", f"/api/brands/{self.A}/delegations", {"responsibility": "sound", "mode": "retained", "project_id": self.pB}),
                    ("GET", f"/api/brands/{self.A}/delegations?project={self.pB}", None),
                    ("GET", f"/api/brands/{self.B}/projects/{self.pA}/office", None),
                    ("GET", f"/api/brands/{self.A}/projects/{self.pB}/office/state", None),
                    ("POST", f"/api/brands/{self.B}/projects/{self.pA}/office/tasks", {"responsibility": "sound", "title": "x"})):
                self.assertEqual(self.call(m, path, body)[0], 404, (m, path))
            st, tA = self.task(title="A task (fictional)")
            self.assertEqual(st, 201, tA)
            # a task of project pA addressed through pA2, or named as a dependency/input/deliverable elsewhere: 404
            self.assertEqual(self.call("GET", f"/api/brands/{self.A}/projects/{self.pA2}/office/tasks/{tA['id']}")[0], 404)
            self.assertEqual(self.task(p=self.pA2, depends_on=[tA["id"]])[0], 404)
            self.assertEqual(self.task(p=self.pA2, inputs=[{"kind": "task", "id": tA["id"]}])[0], 404)
            self.assertEqual(self.task(inputs=[{"kind": "asset", "id": "as_0123456789abcdef"}])[0], 404)
            self.assertEqual(self.act(tA, "start")[0], 200)
            self.assertEqual(self.act(tA, "handoff", deliverables=[{"kind": "plan", "id": self.planB}])[0], 404)
            self.assertEqual(self.call("GET", f"/api/brands/{self.A}/projects/{self.pA}/office/tasks/{tA['id']}")[1]["status"],
                             "in_progress")
            self.act(tA, "cancel")
            self.assertEqual((self.count("delegations"), self.count("delegation_revisions")), n0[:2])
            # the state of play and the partner's state section name nothing from workspace B or project pA2
            for blob in (json.dumps(self.call("GET", f"/api/brands/{self.A}/projects/{self.pA}/office")[1]),):
                for bad in (self.B, self.pB, NORTHBOUND["name"], "Northbound winter", self.pA2, "Empty project"):
                    self.assertNotIn(bad, blob)
            # the delegation list of B is empty; B's state of play has nothing from A
            self.assertEqual(self.call("GET", f"/api/brands/{self.B}/delegations")[1]["delegations"], [])
            sB = json.dumps(self.call("GET", f"/api/brands/{self.B}/projects/{self.pB}/office")[1])
            for bad in (self.A, self.pA, HALDEN["name"], "Clay reel", d["id"], tA["id"]):
                self.assertNotIn(bad, sB)
        finally:
            self.end(d)

    # ---------------------------------------------------------------- A2 persistence and provenance
    def test_a2_delegation_history(self):
        st, d = self.delegate("storyboard", ops=("add", "update"), who="production_planning",
                              deliverables=["Storyboard v1"], inputs=[{"kind": "brief"}, {"kind": "info", "label": "Location"}])
        self.assertEqual(st, 201, d)
        self.assertEqual((d["version"], d["source"], d["status"], d["assignee_label"]),
                         (1, "founder", "active", "Production planning (role)"))
        # a second active record for the same responsibility and project is refused
        self.assertEqual(self.delegate("storyboard", ops=("add",), who="research")[0], 409)
        base = f"/api/brands/{self.A}/delegations/{d['id']}"
        st, d2 = self.call("PUT", base, {"version": 1, "mode": "shared", "assignee_kind": "collaborator", "assignee": "Ana (fictional)",
                                          "approval": "deliverable"})
        self.assertEqual(st, 200, d2)
        self.assertEqual((d2["version"], d2["mode"], d2["assignee_label"], d2["operations"]),
                         (2, "shared", "Ana (fictional) (collaborator)", []))
        self.assertEqual(self.call("PUT", base, {"version": 1, "mode": "retained"})[0], 409)  # stale version
        self.assertEqual(self.call("PUT", base, {"version": 2, "mode": "delegated", "responsibility": "script",
                                                 "assignee_kind": "role", "assignee": "research"})[0], 400)
        st, d3 = self.call("POST", f"{base}/reclaim", {"version": 2, "note": "Taking it back (fictional)"})
        self.assertEqual((st, d3["mode"], d3["assignee_kind"], d3["version"]), (200, "retained", "founder", 3))
        st, d4 = self.call("POST", f"{base}/end", {"version": 3})
        self.assertEqual((st, d4["status"]), (200, "ended"))
        self.assertEqual(self.call("PUT", base, {"version": 4, "mode": "retained"})[0], 409)
        self.assertEqual([h["action"] for h in d4["history"]], ["created", "revised", "reclaimed", "ended"])
        self.assertEqual([h["version"] for h in d4["history"]], [1, 2, 3, 4])
        self.assertEqual(d4["history"][1]["snapshot"]["assignee"], "Ana (fictional)")
        self.assertTrue(all(h["actor"] == "founder" for h in d4["history"]))
        # rules that cannot be bypassed
        self.assertEqual(self.delegate("final_approval", ops=(), who="quality_review")[0], 400)
        self.assertEqual(self.delegate("script", who="copywriting", approval="deliverable")[0], 400)
        self.assertEqual(self.delegate("editing", ops=("update",), who="video_editing")[0], 400)  # no plan items
        self.assertEqual(self.delegate("script", ops=("add",), scope={"targets": [{"section": "scenes", "id": "sc_w2a00002",
                                                                                   "fields": ["duration_s"]}]})[0], 400)
        # the history is immutable in the database itself
        con = sqlite3.connect(self.tmp / "data" / "cw.sqlite3")
        try:
            for sql in ("UPDATE delegation_revisions SET detail='x'", "DELETE FROM delegation_revisions",
                        "DELETE FROM delegations", "UPDATE delegations SET source='ai'",
                        f"UPDATE delegations SET mode='delegated' WHERE id='{d['id']}'"):
                with self.assertRaises(sqlite3.DatabaseError, msg=sql):
                    con.execute(sql)
        finally:
            con.close()

    # ---------------------------------------------------------------- A3 authority enforcement
    def test_a3_authority(self):
        st, d = self.delegate("script", ops=("update",))
        self.assertEqual(st, 201, d)
        try:
            n = self.count("ai_requests")
            st, r = self.request("schedule", delegation=d["id"])
            self.assertEqual(st, 409, r)
            self.assertIn("outside this delegation", r["error"])
            self.assertEqual(self.request("revision", delegation=d["id"])[0], 409)  # compound task widens
            self.assertEqual(self.count("ai_requests"), n)
            # a collaborator or retained responsibility cannot be worked by an AI request
            st, dc = self.delegate("shot_list", ops=("update",), kind="collaborator", who="Ben (fictional)")
            self.assertEqual(st, 201, dc)
            self.assertEqual(self.request("shot_list", delegation=dc["id"])[0], 409)
            st, dr = self.delegate("treatment", ops=(), mode="retained")
            self.assertEqual(self.request("treatment", delegation=dr["id"])[0], 409)
            self.end(dc), self.end(dr)
            self.assertEqual(self.request("shot_list", delegation=dc["id"])[0], 409)  # ended
            self.assertEqual(self.count("ai_requests"), n)
            # inside the delegation: the package states it; ops outside its operations make the reply invalid
            st, rq = self.request("script", delegation=d["id"])
            self.assertEqual(st, 201, rq)
            self.assertIn("DELEGATION recorded by the founder", rq["package"])
            self.assertEqual(rq["selection"]["delegation"]["id"], d["id"])
            p = self.imp(rq, add_scene("op1"))
            self.assertEqual(p["status"], "invalid")
            self.assertIn("does not permit", " ".join(p["errors"]))
            p = self.imp(self.request("script", delegation=d["id"])[1], upd("op1", "sc_w2a00002", voiceover="Shaped by hand."))
            self.assertEqual(p["status"], "proposed", p["errors"])
            before = self.plan_now()["revision"]
            self.assertEqual(self.plan_now()["revision"], before)  # nothing applied without accept
            st, out = self.accept(p, ["op1"])
            self.assertEqual(st, 200, out)
            self.assertEqual(next(s for s in out["plan"]["content"]["script"]["scenes"] if s["id"] == "sc_w2a00002")["voiceover"],
                             "Shaped by hand.")
            # a request without a delegation has an unchanged package (no delegation line, no selection key)
            st, rq = self.request("script")
            self.assertNotIn("DELEGATION", rq["package"])
            self.assertNotIn("delegation", rq["selection"])
        finally:
            self.end(d)

    # ---------------------------------------------------------------- A4 locks and rejections still hold
    def test_a4_locks_and_rejections(self):
        st, d = self.delegate("script", ops=("add", "update", "remove"))
        self.assertEqual(st, 201, d)
        try:
            p = self.imp(self.request("script", delegation=d["id"])[1], upd("op1", "sc_w2a00001", voiceover="Rewritten."))
            self.assertEqual(p["status"], "invalid")
            self.assertIn("locked", " ".join(p["errors"]))
            p = self.imp(self.request("script", delegation=d["id"])[1], {"id": "op1", "op": "remove", "section": "scenes",
                                                                         "target": "sc_w2a00001"})
            self.assertEqual(p["status"], "invalid")
            op = upd("op1", "sc_w2a00003", visual="Steam rising (fictional).")
            p = self.imp(self.request("script", delegation=d["id"])[1], op)
            self.assertEqual(p["status"], "proposed")
            self.assertEqual(self.call("POST", f"{self.pbase}/{p['id']}/reject", {})[0], 200)
            p2 = self.imp(self.request("script", delegation=d["id"])[1], op)
            self.assertEqual(p2["status"], "invalid")
            self.assertIn("rejected", " ".join(p2["errors"]))
            # revising, reclaiming or ending the delegation after import makes accept fail
            for change in ("revise", "reclaim"):
                cur = self.call("GET", f"/api/brands/{self.A}/delegations/{d['id']}")[1]
                p = self.imp(self.request("script", delegation=d["id"])[1], upd("op1", "sc_w2a00003", title=f"Pour {change}"))
                self.assertEqual(p["status"], "proposed", p["errors"])
                if change == "revise":
                    st, _ = self.call("PUT", f"/api/brands/{self.A}/delegations/{d['id']}",
                                      {"version": cur["version"], "mode": "delegated", "assignee_kind": "role", "assignee": "copywriting",
                                       "operations": ["update"]})
                else:
                    st, _ = self.call("POST", f"/api/brands/{self.A}/delegations/{d['id']}/reclaim", {"version": cur["version"]})
                self.assertEqual(st, 200)
                rev = self.plan_now()["revision"]
                st, e = self.accept(p, ["op1"])
                self.assertEqual(st, 409, e)
                self.assertIn("delegation", e["error"])
                self.assertEqual(self.plan_now()["revision"], rev)
            scenes = {s["id"]: s for s in self.plan_now()["content"]["script"]["scenes"]}
            self.assertEqual(scenes["sc_w2a00001"], SCENES[0])  # the locked scene is byte-identical
        finally:
            self.end(d)

    # ---------------------------------------------------------------- A5 narrow and compound boundaries
    def test_a5_narrow_and_compound(self):
        scope = {"targets": [{"section": "scenes", "id": "sc_w2a00002", "fields": ["duration_s"]}]}
        st, d = self.delegate("script", ops=("update",), scope=scope)
        self.assertEqual(st, 201, d)
        try:
            self.assertEqual(d["scope_text"], "scenes sc_w2a00002 (duration_s)")
            st, e = self.request("script", "Only scene 2's duration (fictional).", delegation=d["id"])
            self.assertEqual(st, 409, e)
            self.assertIn("confirm that scope", e["error"])
            wider = {"targets": [{"section": "scenes", "id": "sc_w2a00002", "fields": ["duration_s", "voiceover"]}]}
            self.assertEqual(self.request("script", "Only scene 2 (fictional).", delegation=d["id"], scope=wider)[0], 409)
            other = {"targets": [{"section": "scenes", "id": "sc_w2a00003", "fields": ["duration_s"]}]}
            self.assertEqual(self.request("script", "Only scene 3's duration.", delegation=d["id"], scope=other)[0], 409)
            st, rq = self.request("script", "Only scene 2's duration (fictional).", delegation=d["id"], scope=scope)
            self.assertEqual(st, 201, rq)
            self.assertEqual(self.imp(rq, upd("op1", "sc_w2a00002", voiceover="x"))["status"], "invalid")
            rq = self.request("script", "Only scene 2's duration (fictional).", delegation=d["id"], scope=scope)[1]
            p = self.imp(rq, upd("op1", "sc_w2a00002", duration_s=4))
            self.assertEqual(p["status"], "proposed", p["errors"])
            self.call("POST", f"{self.pbase}/{p['id']}/reject", {})
        finally:
            self.end(d)
        # compound reply under an update-only delegation (no scope): one bad op refuses all, every violation listed
        st, d = self.delegate("script", ops=("update",))
        try:
            p = self.imp(self.request("script", delegation=d["id"])[1], upd("op1", "sc_w2a00002", duration_s=5), add_scene("op2"),
                         {"id": "op3", "op": "remove", "section": "scenes", "target": "sc_w2a00003"})
            self.assertEqual(p["status"], "invalid")
            err = " ".join(p["errors"])
            self.assertIn("op2 is an 'add'", err)
            self.assertIn("op3 is an 'remove'", err)
            self.assertEqual(self.accept(p, ["op1"])[0], 409)
        finally:
            self.end(d)

    # ---------------------------------------------------------------- A7 dependencies and handoffs; A8 founder approval
    def test_a7_a8_tasks(self):
        st, d = self.delegate("shot_list", ops=("add", "update"), who="cinematography")
        self.assertEqual(st, 201, d)
        try:
            st, t1 = self.task(responsibility="shot_list", title="Shot list v1 (fictional)", deliverables=["Shot list"])
            self.assertEqual(st, 201, t1)
            self.assertEqual(t1["holder"]["assignee_label"], "Cinematography guidance (role)")
            st, t2 = self.task(responsibility="footage_capture", title="Film the wheel (fictional)", depends_on=[t1["id"]],
                               inputs=[{"kind": "task", "id": t1["id"]}, {"kind": "info", "label": "Shoot date"}])
            self.assertEqual(st, 201, t2)
            self.assertTrue(t2["blocked"])
            self.assertEqual(t2["missing"], [f"Deliverables of “Shot list v1 (fictional)”", "Shoot date"])
            # a cycle is refused
            st, e = self.call("PUT", f"/api/brands/{self.A}/projects/{self.pA}/office/tasks/{t1['id']}", {"version": 1, "depends_on": [t2["id"]]})
            self.assertEqual(st, 400, e)
            st, e = self.act(t2, "start")
            self.assertEqual(st, 409)
            self.assertIn("waiting for", e["error"])
            self.assertEqual(self.act(t1, "start")[0], 200)
            st, e = self.act(t1, "complete")  # a role-held task is handed off and reviewed, never completed directly
            self.assertEqual(st, 409)
            self.assertEqual(self.act(t1, "handoff")[0], 400)  # no deliverable
            self.assertEqual(self.act(t1, "handoff", deliverables=[{"kind": "proposal", "id": "pp_0123456789abcdef"}])[0], 404)
            self.assertEqual(self.act(t1, "approve")[0], 409)  # not handed off yet
            st, h = self.act(t1, "handoff", deliverables=[{"kind": "plan", "id": self.plan["id"]}], note="Draft shots (fictional)")
            self.assertEqual((st, h["status"]), (200, "handed_off"), h)
            self.assertEqual(h["handoff"]["deliverables"][0]["label"][:6], "Plan 1")
            # reads, reloads and time do not change status
            for _ in range(3):
                self.assertEqual(self.call("GET", f"/api/brands/{self.A}/projects/{self.pA}/office")[1]["tasks"][-2]["status"], "handed_off")
            state = self.call("GET", f"/api/brands/{self.A}/projects/{self.pA}/office/state")[1]
            self.assertIn({"kind": "task_review", "label": f"Review the handoff of “Shot list v1 (fictional)” from Cinematography guidance (role)",
                           "ref": {"kind": "task", "id": t1["id"]}}, state["pending"])
            self.assertEqual(self.act(t1, "request_changes")[0], 400)  # needs a note
            st, h = self.act(t1, "request_changes", note="Add a top-down shot (fictional)")
            self.assertEqual(h["status"], "changes_requested")
            self.act(t1, "start")
            self.act(t1, "handoff", deliverables=[{"kind": "plan", "id": self.plan["id"]}])
            st, h = self.act(t1, "approve", note="Good (fictional)")
            self.assertEqual((st, h["status"]), (200, "approved"))
            self.assertEqual([e["action"] for e in h["events"]], ["created", "started", "handed_off", "changes_requested", "started",
                                                                  "handed_off", "approved"])
            self.assertTrue(all(e["actor"] == "founder" for e in h["events"]))
            # the handoff makes the downstream input available; the missing info still blocks
            t2 = self.call("GET", f"/api/brands/{self.A}/projects/{self.pA}/office/tasks/{t2['id']}")[1]
            self.assertEqual(t2["missing"], ["Shoot date"])
            st, e = self.act(t2, "start")
            self.assertIn("missing inputs: Shoot date", e["error"])
            st, t2 = self.call("POST", f"/api/brands/{self.A}/projects/{self.pA}/office/tasks/{t2['id']}/input",
                               {"version": t2["version"], "label": "Shoot date", "value": D1})
            self.assertEqual((st, t2["missing"], t2["blocked"]), (200, [], False))
            self.assertEqual(self.act(t2, "start")[0], 200)
            # footage capture is held by the founder (no record): complete directly, then the task is locked
            st, t2 = self.act(t2, "complete")
            self.assertEqual((st, t2["status"]), (200, "approved"))
            self.assertEqual(self.call("PUT", f"/api/brands/{self.A}/projects/{self.pA}/office/tasks/{t2['id']}",
                                       {"version": t2["version"], "title": "Changed"})[0], 409)
            self.assertEqual(self.act(t2, "cancel")[0], 409)
            con = sqlite3.connect(self.tmp / "data" / "cw.sqlite3")
            try:
                for sql in (f"UPDATE office_tasks SET status='open' WHERE id='{t2['id']}'", "UPDATE office_task_events SET detail='x'",
                            "DELETE FROM office_task_events", "DELETE FROM office_tasks"):
                    with self.assertRaises(sqlite3.DatabaseError, msg=sql):
                        con.execute(sql)
            finally:
                con.close()
        finally:
            self.end(d)

    # ---------------------------------------------------------------- A10 Creative Partner compatibility
    def test_a10_state_in_partner_context(self):
        st, cv = self.call("POST", f"/api/brands/{self.A}/conversations", {"project_id": self.pA})
        self.assertEqual(st, 201, cv)
        self.queue("Fixture reply (not AI).")
        before = len(self.payloads())
        st, d = self.call("POST", f"/api/brands/{self.A}/conversations/{cv['id']}/messages",
                          {"text": "Where are we on this project?", "assistance": "discuss"})
        self.assertEqual(st, 201, d)
        sent = self.payloads()[before:]
        self.assertEqual(len(sent), 1)
        system = sent[0][0]["content"]
        ctx = json.loads(system[system.index(">>>\n") + 4:system.index("\n<<< END")])
        sop = ctx["project"]["state_of_play"]
        self.assertLessEqual(len(json.dumps(sop, ensure_ascii=False).encode()), 2048)
        self.assertTrue(any(x.startswith("Script: available, locked") for x in sop), sop)
        self.assertEqual(sop, om.Office(_StoreAt(self.tmp / "data")).compact(self.A, self.pA))
        for bad in (self.B, NORTHBOUND["name"], "Empty project"):
            self.assertNotIn(bad, system)
        # a workspace conversation (no project) carries no state of play
        cw_ = self.call("POST", f"/api/brands/{self.A}/conversations", {})[1]
        self.queue("Fixture reply (not AI).")
        self.call("POST", f"/api/brands/{self.A}/conversations/{cw_['id']}/messages", {"text": "Hello", "assistance": "discuss"})
        self.assertNotIn("state_of_play", self.payloads()[-1][0]["content"])

    def test_a10_conversation_propose_with_delegation(self):
        st, d = self.delegate("script", ops=("update",))
        try:
            cv = self.call("POST", f"/api/brands/{self.A}/conversations", {"project_id": self.pA})[1]
            n_msg = self.count("messages")
            st, e = self.call("POST", f"/api/brands/{self.A}/conversations/{cv['id']}/messages",
                              {"text": "Propose two shoot days.", "assistance": "propose", "task": "schedule", "delegation_id": d["id"]})
            self.assertEqual(st, 409, e)
            self.assertEqual(self.count("messages"), n_msg)  # refused before anything was stored or sent
            self.queue(json.dumps({"request_id": "{request_id}", "summary": "fixture", "ops": [add_scene("op1")]}))
            st, out = self.call("POST", f"/api/brands/{self.A}/conversations/{cv['id']}/messages",
                                {"text": "Add a closing scene.", "assistance": "propose", "task": "script", "delegation_id": d["id"],
                                 "widen": None})
            self.assertEqual(st, 201, out)
            p = self.call("GET", f"{self.pbase}/{out['messages'][-1]['proposal_id']}")[1]
            self.assertEqual(p["status"], "invalid")
            self.assertIn("does not permit", " ".join(p["errors"]))
            self.assertIn("DELEGATION recorded by the founder", self.payloads()[-1][-1]["content"])
        finally:
            self.end(d)

    # ---------------------------------------------------------------- A11 no mandatory sequence
    def test_a11_no_mandatory_sequence(self):
        base = f"/api/brands/{self.A}/projects/{self.pA2}/office"
        s = self.call("GET", f"{base}/state")[1]
        self.assertEqual({i["key"]: i["states"] for i in s["items"] if i["key"] in ("brief", "creative_direction", "plan", "script")},
                         {"brief": ["missing"], "creative_direction": ["missing"], "plan": ["missing"], "script": ["missing"]})
        self.assertEqual(s["pending"], [])
        # a narrow specialist task alone, with nothing else recorded, starts and completes
        st, t = self.task(p=self.pA2, responsibility="colour", title="Grade one clip (fictional)")
        self.assertEqual(st, 201, t)
        self.assertEqual(self.act(t, "start", p=self.pA2)[0], 200)
        self.assertEqual(self.act(t, "complete", p=self.pA2)[1]["status"], "approved")
        st, d = self.delegate("sound", ops=(), kind="collaborator", who="Sam (fictional)", p=self.pA2, approval="deliverable")
        self.assertEqual(st, 201, d)
        s = self.call("GET", f"{base}/state")[1]
        snd = next(i for i in s["items"] if i["key"] == "sound")
        self.assertEqual((snd["states"], snd["holder"]["assignee_label"]), (["delegated"], "Sam (fictional) (collaborator)"))
        self.call("POST", f"/api/brands/{self.A}/delegations/{d['id']}/end", {"version": 1})

    # ---------------------------------------------------------------- A12 schedule-date grounding
    def test_a12_schedule_dates(self):
        def tk(oid, dt, ref="n1"):
            return {"id": oid, "op": "add", "section": "tasks", "ref": ref,
                    "item": {"title": f"Shoot {oid} (fictional)", "date": dt, "depends_on": [], "footage": [], "done": False}}
        # an unprovided date: warned, reviewed as a suggestion, stored as suggested_date with date null
        st, rq = self.request("schedule", "Add a shoot day task (fictional).")
        p = self.imp(rq, tk("op1", D1))
        self.assertEqual(p["status"], "proposed", p["errors"])
        self.assertIn("suggested date", " ".join(p["warnings"]))
        self.assertEqual(p["review"][0]["date_suggested"], D1)
        st, out = self.accept(p, ["op1"])
        self.assertEqual(st, 200, out)
        new = [t for t in out["plan"]["content"]["schedule"]["tasks"] if t["title"] == "Shoot op1 (fictional)"][0]
        self.assertEqual((new["date"], new["suggested_date"]), (None, D1))
        state = self.call("GET", f"/api/brands/{self.A}/projects/{self.pA}/office/state")[1]
        sched = next(i for i in state["items"] if i["key"] == "schedule")
        self.assertIn("proposed", sched["states"])
        self.assertTrue(any(x["kind"] == "suggested_date" and x["ref"]["item"] == new["id"] for x in state["pending"]))
        # a date the founder gave in the request is established
        st, rq = self.request("schedule", f"Add the shoot on {D2} (fictional).")
        p = self.imp(rq, tk("op1", D2))
        self.assertNotIn("date_suggested", p["review"][0])
        out = self.accept(p, ["op1"])[1]
        given = [t for t in out["plan"]["content"]["schedule"]["tasks"] if t["date"] == D2][0]
        self.assertNotIn("suggested_date", given)
        # an update with an invented date keeps the existing date and holds the suggestion
        st, rq = self.request("schedule", "Move the shoot day (fictional).")
        p = self.imp(rq, {"id": "op1", "op": "update", "section": "tasks", "target": given["id"], "changes": {"date": D1}})
        out = self.accept(p, ["op1"])[1]
        upd_ = next(t for t in out["plan"]["content"]["schedule"]["tasks"] if t["id"] == given["id"])
        self.assertEqual((upd_["date"], upd_["suggested_date"]), (D2, D1))
        # past dates stay refused
        st, rq = self.request("schedule", "Add a shoot (fictional).")
        self.assertEqual(self.imp(rq, tk("op1", PAST))["status"], "invalid")
        # a founder save cannot invent or change a suggestion; it can approve (move into date) or dismiss it
        pl = self.plan_now()
        ct = pl["content"]
        def save(mut):
            c2 = json.loads(json.dumps(ct))
            mut(c2)
            return self.call("PUT", self.plan_url, {"revision": pl["revision"], "deliverables": pl["deliverables"], "content": c2})
        def find(c2, tid):
            return next(t for t in c2["schedule"]["tasks"] if t["id"] == tid)
        self.assertEqual(save(lambda c2: find(c2, "tk_w2a00001").update(suggested_date=D1))[0], 400)
        self.assertEqual(save(lambda c2: find(c2, new["id"]).update(suggested_date=D2))[0], 400)
        def approve(c2):
            t = find(c2, new["id"])
            t["date"] = t.pop("suggested_date")
        st, saved = save(approve)
        self.assertEqual(st, 200, saved)
        done = find(saved["content"], new["id"])
        self.assertEqual((done["date"], "suggested_date" in done, done["origin"]), (D1, False, "ai_proposal_edited"))

    # ---------------------------------------------------------------- A13 no automatic external inference
    def test_a13_no_model_requests(self):
        before = len(self.payloads())
        st, d = self.delegate("graphics", ops=(), who="motion_graphics")
        self.call("GET", f"/api/brands/{self.A}/delegations?project={self.pA}")
        self.call("PUT", f"/api/brands/{self.A}/delegations/{d['id']}", {"version": 1, "mode": "delegated", "assignee_kind": "role",
                                                                            "assignee": "motion_graphics", "task": "Titles"})
        st, t = self.task(responsibility="graphics", title="Lower thirds (fictional)")
        self.act(t, "start")
        self.act(t, "handoff", deliverables=[{"kind": "plan", "id": self.plan["id"]}])
        self.act(t, "approve")
        for path in ("office", "office/state", f"office/tasks/{t['id']}"):
            self.call("GET", f"/api/brands/{self.A}/projects/{self.pA}/{path}")
        self.call("GET", "/api/office/options")
        self.call("POST", f"/api/brands/{self.A}/delegations/{d['id']}/end", {"version": 2})
        self.assertEqual(len(self.payloads()), before)

    # ---------------------------------------------------------------- A14 capability and honest labels
    def test_a14_capability(self):
        caps = {c["key"]: c for c in self.call("GET", "/api/capabilities")[1]["capabilities"]}
        self.assertEqual(caps["office"]["status"], "available")
        st, opt = self.call("GET", caps["office"]["api"])
        self.assertEqual(st, 200)
        self.assertIn("Nothing here runs on its own", opt["notice"])
        self.assertEqual([r["key"] for r in opt["roles"]], om.ROLE_KEYS)
        self.assertTrue(next(r for r in opt["responsibilities"] if r["key"] == "final_approval")["founder_only"])


class _StoreAt:
    """Read-only access to the test server's database for recomputing the compact state of play (same code path)."""

    def __init__(self, data):
        from cw.store import Store
        self._s = Store(data / "cw.sqlite3")

    def __getattr__(self, k):
        return getattr(self._s, k)


class W2aStateOfPlay(Env, unittest.TestCase):
    """A6: fixed fixture states → pre-written expected states (vocabulary: available, missing, proposed, approved, locked,
    delegated, rejected, superseded)."""

    @classmethod
    def setUpClass(cls):
        cls.start()
        cls.seed()

    @classmethod
    def tearDownClass(cls):
        cls.stop()

    def states(self, p):
        s = self.call("GET", f"/api/brands/{self.A}/projects/{p}/office/state")[1]
        return s, {i["key"]: i["states"] for i in s["items"]}

    def test_a6_fixture_states(self):
        c, A = self.c, self.A
        p = c.call("POST", f"/api/brands/{A}/projects", {"name": "State fixture (fictional)"})[1]["id"]
        s, st = self.states(p)
        self.assertEqual(st, {"brief": ["missing"], "creative_direction": ["missing"], "plan": ["missing"], "treatment": ["missing"],
                              "script": ["missing"], "storyboard": ["missing"], "shot_list": ["missing"], "schedule": ["missing"],
                              "references": ["missing"], "proposals": [], "footage_capture": [], "b_roll_selection": [],
                              "editing": [], "sound": [], "colour": [], "graphics": [], "final_approval": []})
        self.assertEqual((s["pending"], s["missing"], sum(s["tasks"].values())), ([], [], 0))
        # brief only
        c.call("POST", f"/api/brands/{A}/projects/{p}/briefs", {**HALDEN_BRIEF, "base_version": 0})
        s, st = self.states(p)
        self.assertEqual((st["brief"], next(i["detail"] for i in s["items"] if i["key"] == "brief")), (["available"], "version 1"))
        # draft direction → proposed; approved → approved+locked; a second approval supersedes the first
        cb = f"/api/brands/{A}/projects/{p}/consultation/directions"
        d1 = c.call("POST", cb, {"from": "brand_records"})[1]
        s, st = self.states(p)
        self.assertEqual(st["creative_direction"], ["missing", "proposed"])
        self.assertIn("direction_draft", [x["kind"] for x in s["pending"]])
        approve_via_preview(c.call, f"{cb}/{d1['id']}/approve", {"revision": d1["revision"]})
        self.assertEqual(self.states(p)[1]["creative_direction"], ["available", "approved", "locked"])
        d2 = c.call("POST", cb, {"from": "approved"})[1]
        approve_via_preview(c.call, f"{cb}/{d2['id']}/approve", {"revision": d2["revision"]})
        s, st = self.states(p)
        self.assertEqual(st["creative_direction"], ["available", "approved", "locked", "superseded"])
        self.assertEqual(next(i["detail"] for i in s["items"] if i["key"] == "creative_direction"),
                         "direction 2 approved; 1 earlier direction superseded")
        # draft plan with a locked scene and an AI-accepted scene
        pb = f"/api/brands/{A}/projects/{p}/planning/plans"
        pl = c.call("POST", pb, {"from": "new"})[1]
        ct = pl["content"]
        ct["script"]["scenes"] = json.loads(json.dumps(SCENES))
        pl = c.call("PUT", f"{pb}/{pl['id']}", {"revision": pl["revision"], "deliverables": [{"key": "script"}], "content": ct})[1]
        base = f"/api/brands/{A}/projects/{p}/proposals"
        rq = c.call("POST", f"{base}/requests", {"task": "script", "request": "Revise the script (fictional).", "plan_id": pl["id"],
                                                 "plan_revision": pl["revision"], "include": INCLUDE_NONE, "references": []})[1]
        pp = c.call("POST", f"{base}/requests/{rq['id']}/import", {"text": json.dumps({"request_id": rq["id"], "ops": [
            upd("op1", "sc_w2a00003", voiceover="Warm pour.")]}), "declared_runtime": FIX})[1]
        s, st = self.states(p)
        self.assertEqual((st["plan"], st["script"], st["proposals"]),
                         (["available", "proposed"], ["available", "locked"], ["proposed"]))
        self.assertIn({"kind": "proposal", "label": f"Review AI proposal {pp['id']}", "ref": {"kind": "proposal", "id": pp["id"]}},
                      s["pending"])
        c.call("POST", f"{base}/{pp['id']}/accept", {"plan_revision": pl["revision"], "selected": [{"op": "op1"}]})
        s, st = self.states(p)
        self.assertEqual(next(i["detail"] for i in s["items"] if i["key"] == "script"),
                         "3 scenes; 1 locked by you; 1 from accepted AI proposals")
        self.assertEqual(st["proposals"], [])
        rq = c.call("POST", f"{base}/requests", {"task": "script", "request": "Revise the script again (fictional).", "plan_id": pl["id"],
                                                 "plan_revision": pl["revision"] + 1, "include": INCLUDE_NONE, "references": []})[1]
        pp = c.call("POST", f"{base}/requests/{rq['id']}/import", {"text": json.dumps({"request_id": rq["id"], "ops": [
            upd("op1", "sc_w2a00002", title="Turn")]}), "declared_runtime": FIX})[1]
        c.call("POST", f"{base}/{pp['id']}/reject", {})
        s, st = self.states(p)
        self.assertEqual(st["proposals"], ["rejected"])
        self.assertEqual(next(i["detail"] for i in s["items"] if i["key"] == "proposals"),
                         "1 accepted, 1 rejected; 1 rejected change remembered")
        # delegated responsibility, tasks blocked and awaiting review
        d = c.call("POST", f"/api/brands/{A}/delegations", {"responsibility": "storyboard", "project_id": p, "mode": "delegated",
                                                            "assignee_kind": "role", "assignee": "production_planning",
                                                            "operations": ["add"]})[1]
        t1 = c.call("POST", f"/api/brands/{A}/projects/{p}/office/tasks", {"responsibility": "storyboard", "title": "Boards (fictional)"})[1]
        t2 = c.call("POST", f"/api/brands/{A}/projects/{p}/office/tasks", {"responsibility": "editing", "title": "Cut (fictional)",
                                                                           "depends_on": [t1["id"]]})[1]
        tb = f"/api/brands/{A}/projects/{p}/office/tasks"
        c.call("POST", f"{tb}/{t1['id']}/action", {"action": "start", "version": 1})
        c.call("POST", f"{tb}/{t1['id']}/action", {"action": "handoff", "version": 2, "deliverables": [{"kind": "plan", "id": pl["id"]}]})
        s, st = self.states(p)
        self.assertEqual(st["storyboard"], ["missing", "delegated"])
        self.assertEqual(next(i for i in s["items"] if i["key"] == "storyboard")["holder"]["assignee_label"], "Production planning (role)")
        self.assertEqual({k: n for k, n in s["tasks"].items() if n}, {"open": 1, "handed_off": 1, "blocked": 1})
        self.assertEqual([x["kind"] for x in s["pending"]], ["plan_draft", "task_review"])
        # approved plan → approved + locked in every filled section
        c.call("POST", f"{tb}/{t1['id']}/action", {"action": "approve", "version": 3})
        cur = c.call("GET", f"{pb}/{pl['id']}")[1]
        self.assertEqual(approve_via_preview(c.call, f"{pb}/{pl['id']}/approve", {"revision": cur["revision"]})[0], 200)
        s, st = self.states(p)
        self.assertEqual((st["plan"], st["script"], st["schedule"]),
                         (["available", "approved", "locked"], ["available", "approved", "locked"], ["missing"]))
        self.assertEqual({k: n for k, n in s["tasks"].items() if n}, {"open": 1, "approved": 1})
        # same records → byte-identical output; nothing changes on read
        a = self.call("GET", f"/api/brands/{A}/projects/{p}/office/state")[1]
        b = self.call("GET", f"/api/brands/{A}/projects/{p}/office/state")[1]
        self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))
        c.call("POST", f"/api/brands/{A}/delegations/{d['id']}/end", {"version": 1})
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / "state_of_play_example.json").write_text(json.dumps(a, indent=1, ensure_ascii=False))


OUT = REPO / "evidence" / "w2a"


class W2aRestart(Env, unittest.TestCase):
    """A9: reload and restart persistence; v7 → v8 migration keeps every existing row."""

    @classmethod
    def setUpClass(cls):
        cls.start()
        cls.seed()

    @classmethod
    def tearDownClass(cls):
        cls.stop()

    def test_a9_restart(self):
        st, d = self.delegate("script", ops=("update",))
        st, t = self.task(responsibility="script", title="Script pass (fictional)", inputs=[{"kind": "info", "label": "Tone", "value": "Calm"}])
        self.act(t, "start")
        url = f"/api/brands/{self.A}/projects/{self.pA}/office"
        before = self.call("GET", url)[1]
        hist = self.call("GET", f"/api/brands/{self.A}/delegations/{d['id']}")[1]
        events = self.call("GET", f"{url}/tasks/{t['id']}")[1]
        self.server.stop()
        self.__class__.server = Server(self.tmp / "data")
        self.__class__.c = Client(self.server)
        self.c.login()
        self.assertEqual(self.call("GET", url)[1], before)
        self.assertEqual(self.call("GET", f"/api/brands/{self.A}/delegations/{d['id']}")[1], hist)
        self.assertEqual(self.call("GET", f"{url}/tasks/{t['id']}")[1], events)

    def test_a9_v7_to_v8_migration(self):
        tmp = Path(tempfile.mkdtemp(prefix="cw-w2a-mig-"))
        old_src, data = tmp / "v7", tmp / "data"
        old_src.mkdir()
        data.mkdir()
        try:
            arch = subprocess.run(["git", "archive", "312fc36", "cw"], cwd=REPO, capture_output=True, check=True).stdout
            (tmp / "v7.tar").write_bytes(arch)
            with tarfile.open(tmp / "v7.tar") as tf:
                tf.extractall(old_src, filter="data")
            saved = harness.REPO
            harness.REPO = old_src  # the baseline (schema v7) server itself writes the data through its API
            try:
                s = Server(data)
            finally:
                harness.REPO = saved
            try:
                c = Client(s)
                c.login()
                A = c.call("POST", "/api/brands", HALDEN)[1]["id"]
                pA = c.call("POST", f"/api/brands/{A}/projects", {"name": "Migrated (fictional)"})[1]["id"]
                c.call("POST", f"/api/brands/{A}/projects/{pA}/briefs", {**HALDEN_BRIEF, "base_version": 0})
                pl = c.call("POST", f"/api/brands/{A}/projects/{pA}/planning/plans", {"from": "new"})[1]
                ct = pl["content"]
                ct["script"]["scenes"] = json.loads(json.dumps(SCENES))
                pl = c.call("PUT", f"/api/brands/{A}/projects/{pA}/planning/plans/{pl['id']}",
                            {"revision": 1, "deliverables": pl["deliverables"], "content": ct})[1]
                base = f"/api/brands/{A}/projects/{pA}/proposals"
                rq = c.call("POST", f"{base}/requests", {"task": "script", "request": "x (fictional)", "plan_id": pl["id"],
                                                         "plan_revision": pl["revision"], "include": INCLUDE_NONE, "references": []})[1]
                pp = c.call("POST", f"{base}/requests/{rq['id']}/import", {"text": json.dumps({"request_id": rq["id"], "ops": [
                    upd("op1", "sc_w2a00002", title="T")]}), "declared_runtime": FIX})[1]
                c.call("POST", f"{base}/{pp['id']}/reject", {})
                c.call("POST", f"/api/brands/{A}/conversations", {"project_id": pA})
                pkg_old = c.call("GET", f"{base}/requests/{rq['id']}/package.txt")[1]
            finally:
                s.stop()
            db = data / "cw.sqlite3"
            con = sqlite3.connect(db)
            self.assertEqual(con.execute("PRAGMA user_version").fetchone()[0], 7)
            con.close()
            before, cols = table_hashes(db)
            s = Server(data)
            try:
                c = Client(s)
                c.login()
                self.assertEqual(c.call("GET", f"{base}/requests/{rq['id']}/package.txt")[1], pkg_old)  # old package reproduces
                self.assertEqual(c.call("GET", f"/api/brands/{A}/projects/{pA}/office/state")[0], 200)
            finally:
                s.stop()
            con = sqlite3.connect(db)
            self.assertEqual(con.execute("PRAGMA user_version").fetchone()[0], 28)  # F4-D.4: v28 edit receipts; F4-D.3R: v27 history and saved-here indexes; F4-D.3: v26 made_in, record_refs, restore receipts; F4-D.2: v25 history action "restored"; F4-C.3: v24 links, stills; F4-C.1: v23 pictures, sources, moodboards; F4-A: v22 footage inspections and timeline marks; F3-E.1: v21 call ledger; F3-E: v20 specialist runs; F3-C: v19 premise holds and marks; F2-C: v18 bridge turns/imports; F2-B: v17 workspace facts and message grounding; W4-C.1: v16 retry keys and wiring; W4-C: v15 work requests; W4-B closeout: v14 format-scoped output decisions; W4-B: v13 production records; W3-B/W3-C contract change: v7 migrates through v8-v10 to v12; v12: W3-C closeout acknowledgement
            self.assertEqual(con.execute("PRAGMA foreign_key_check").fetchall(), [])
            con.close()
            after, _ = table_hashes(db, cols)
            new = {k: x for k, x in after.items() if x[1] == "new table"}
            self.assertEqual(set(new), {"delegations", "delegation_revisions", "office_tasks", "office_task_events",
                                        "edit_bindings", "edit_snapshots", "edit_revision_log", "edit_ops", "edit_deliverables", "edit_events",
                                        "edit_uid_maps", "edit_locks", "edit_assist_requests", "edit_proposals",
                                        "edit_rejected_ops",
                                "footage_links", "production_assemblies", "output_decisions",
                        "work_requests", "work_request_tasks", "office_task_keys", "workspace_facts", "bridge_turns", "bridge_imports", "premise_holds", "premise_marks",
                        "specialist_batches", "specialist_runs", "specialist_run_without", "ai_calls", "footage_inspections", "timeline_marks",
                        "pictures", "picture_files", "media_sources", "picture_deletions", "moodboards", "moodboard_revisions", "moodboard_decisions", "moodboard_links", "picture_stills", "record_refs", "restore_receipts", "edit_receipts"})  # F4-D.4: v28 edit_receipts; F4-D.3: v26 tables; F4-C.1: v23 tables; F4-A: v22 tables; F3-E.1: v21 ai_calls; F3-E A1: v20 tables; F3-C.1 Q5: v19 premise_holds, premise_marks; W3-B: v9 tables; v10 (W3-B closeout) uid maps; v11 (W3-C); W4-B v13; W4-C v15 contract change; W4-C.1 v16 office_task_keys; F2-B v17 workspace_facts; F2-C v18 bridge_turns, bridge_imports
            self.assertTrue(all(n == 0 for n, _ in new.values()), new)
            self.assertEqual({k: x for k, x in after.items() if k not in new}, before)
            OUT.mkdir(parents=True, exist_ok=True)
            (OUT / "migration_v7_v8.json").write_text(json.dumps({"tables": {k: {"rows": n, "sha256": h} for k, (n, h) in before.items()},
                                                                  "identical_after_v8": True, "new_tables": sorted(new)}, indent=1))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
