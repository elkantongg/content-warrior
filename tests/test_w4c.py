"""W4-C acceptance C1–C11 (docs/W4C_ACCEPTANCE.md, criteria committed in 4d5f904 before this file).

Real server process with the TEST FIXTURE runtime (its request log proves no W4-C route causes a model request). All
workspaces, projects and messages are FICTIONAL. Suggestions come from fixed word rules; nothing here is evidence of AI or of
creative quality. Validation refusals of suggest/confirm are HTTP 422 since W4-C.1 F6 (C2/C5 as written; 400 in session 39).
"""
import hashlib
import json
import re
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from fictional import HALDEN_BRIEF  # noqa: E402
from harness import REPO  # noqa: E402
from test_w2a import Env  # noqa: E402
from test_w2b import fill_plan  # noqa: E402

from cw import agency as ag  # noqa: E402
from cw import store as SM  # noqa: E402
from cw.store import Store  # noqa: E402

FIXTURES = [  # C1, fixed in the criteria
    ("Can you tighten the voiceover in scene 2?", ["script"]),
    ("I need a storyboard for the opening", ["storyboard"]),
    ("Plan the shoot day and the shot list", ["shot_list", "schedule"]),
    ("Pick b-roll from the footage and cut a rough edit", ["b_roll_selection", "editing"]),
    ("Add music and balance the audio levels", ["sound"]),
    ("Grade the colour to feel warmer", ["colour"]),
    ("Lower thirds and animated titles please", ["graphics"]),
    ("What should the creative direction be?", ["creative_direction"]),
    ("Rewrite the brief for a younger audience", ["brief"]),
    ("Find reference videos with a similar pace", ["references"]),
    ("We're filming on Tuesday; write the script, storyboard it and edit the final cut", ["script", "storyboard", "footage_capture", "editing"]),
    ("hello there", []),
    ("Is this approved for final release?", []),
    ("Develop the treatment and mood", ["treatment"]),
    ("Can you suggest a colour palette?", []),
]
PROTECTED = ("delegations", "delegation_revisions", "plans", "plan_revisions", "directions", "briefs", "rejected_ops", "edit_locks",
             "edit_rejected_ops")


class W4cBase(Env):
    @classmethod
    def setUpClass(cls):
        cls.start()
        cls.seed()

    @classmethod
    def tearDownClass(cls):
        cls.stop()

    # ---------- helpers
    def db(self):
        con = sqlite3.connect(self.tmp / "data" / "cw.sqlite3", isolation_level=None)
        con.row_factory = sqlite3.Row
        return con

    def digest(self, tables=None):
        con = self.db()
        h = hashlib.sha256()
        names = tables or [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
        for name in names:
            for row in con.execute(f'SELECT * FROM "{name}" ORDER BY rowid'):
                h.update(repr(tuple(row)).encode())
        con.close()
        return h.hexdigest()

    def count(self, table):
        con = self.db()
        n = con.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
        con.close()
        return n

    def project(self, name="W4-C project (fictional)", brief=True, plan=True):
        p = self.call("POST", f"/api/brands/{self.A}/projects", {"name": name})[1]["id"]
        if brief:
            self.call("POST", f"/api/brands/{self.A}/projects/{p}/briefs", {**HALDEN_BRIEF, "base_version": 0})
        pl = fill_plan(self.c, self.A, p) if plan else None
        return p, pl

    def ab(self, p, b=None):
        return f"/api/brands/{b or self.A}/projects/{p}/agency"

    def suggest(self, p, body, b=None):
        st, d = self.call("POST", f"{self.ab(p, b)}/suggest", body)
        self.assertEqual(st, 200, d)
        return d

    def confirm(self, p, body, code=201):
        st, d = self.call("POST", f"{self.ab(p)}/requests", body)
        self.assertEqual(st, code, d)
        return d

    def task(self, p, tid):
        return self.call("GET", f"/api/brands/{self.A}/projects/{p}/office/tasks/{tid}")[1]

    def mk_task(self, p, resp, title="Existing task (fictional)"):
        st, t = self.call("POST", f"/api/brands/{self.A}/projects/{p}/office/tasks", {"responsibility": resp, "title": title})
        self.assertEqual(st, 201, t)
        return t

    def act(self, p, tid, action, **extra):
        t = self.task(p, tid)
        st, d = self.call("POST", f"/api/brands/{self.A}/projects/{p}/office/tasks/{tid}/action", {"action": action, "version": t["version"], **extra})
        self.assertEqual(st, 200, d)
        return d

    def conversation(self, p, b=None):
        st, cv = self.call("POST", f"/api/brands/{b or self.A}/conversations", {"project_id": p} if p else {})
        self.assertEqual(st, 201, cv)
        return cv["id"]

    def say(self, cid, text, b=None):
        """A founder message (discussion) answered by the TEST FIXTURE runtime. Returns (user message id, assistant id)."""
        self.queue("Test fixture reply (not AI).")
        st, d = self.call("POST", f"/api/brands/{b or self.A}/conversations/{cid}/messages", {"text": text, "assistance": "discuss"})
        self.assertEqual(st, 201, d)
        msgs = self.call("GET", f"/api/brands/{b or self.A}/conversations/{cid}")[1]["messages"]
        u = [m for m in msgs if m["role"] == "user" and m["text"] == text][-1]
        a = [m for m in msgs if m["role"] == "assistant"][-1]
        return u["id"], a["id"]


class W4cRouting(W4cBase, unittest.TestCase):
    # ---------- C1
    def test_c1_fixtures_exact_and_deterministic(self):
        p, _ = self.project()
        for text, expected in FIXTURES:
            d = self.suggest(p, {"text": text})
            self.assertEqual([s["key"] for s in d["suggested"]], expected, text)
            for s in d["suggested"]:
                self.assertTrue(s["matched"], text)
                for w in s["matched"]:
                    self.assertIn(w, text.lower())
            again = self.suggest(p, {"text": text})
            self.assertEqual(json.dumps(again, sort_keys=False), json.dumps(d, sort_keys=False), text)
            self.assertIn("No AI", d["basis"])

    # ---------- C2
    def test_c2_upstream_statuses_and_no_guess(self):
        p, _ = self.project()  # brief recorded; draft plan (not approved, nothing locked)
        d = self.suggest(p, {"text": "What should the creative direction be?"})
        self.assertEqual([(u["key"], u["status"]) for u in d["upstream"]], [("brief", "satisfied")])
        d = self.suggest(p, {"text": "I need a storyboard for the opening"})
        self.assertEqual([(u["key"], u["status"]) for u in d["upstream"]], [("script", "not_started")])
        t = self.mk_task(p, "script")
        d = self.suggest(p, {"text": "I need a storyboard for the opening"})
        self.assertEqual([(u["key"], u["status"], u["tasks"]) for u in d["upstream"]], [("script", "in_progress", [t["id"]])])
        d = self.suggest(p, {"text": "cut a rough edit"})
        self.assertEqual([(u["key"], u["status"]) for u in d["upstream"]], [("footage_capture", "not_started")])
        d = self.suggest(p, {"text": "write the script and storyboard it"})
        self.assertEqual([s["key"] for s in d["suggested"]], ["script", "storyboard"])
        self.assertEqual([(u["key"], u["status"], u["for"]) for u in d["upstream"]],
                         [("treatment", "not_started", ["script"]), ("script", "in_request", ["storyboard"])])
        self.assertEqual(d["existing_active_tasks"], {"script": [t["id"]]})
        none = self.suggest(p, {"text": "hello there"})
        self.assertEqual((none["suggested"], none["upstream"]), ([], []))
        keys = [c["key"] for c in none["choosable"]]
        self.assertEqual(len(keys), 14)
        self.assertNotIn("final_approval", keys)
        for text, _ in FIXTURES:
            self.assertNotIn("final_approval", [s["key"] for s in self.suggest(p, {"text": text})["suggested"]])
        st, e = self.call("POST", f"{self.ab(p)}/requests", {"text": "approve it", "responsibilities": ["final_approval"]})
        self.assertEqual(st, 422, e)  # W4-C.1 F6 (was 400)

    # ---------- C3
    def test_c3_reads_and_messages_create_nothing(self):
        p, _ = self.project()
        cid = self.conversation(p)
        n_req, n_task = self.count("work_requests"), self.count("office_tasks")
        mid, _ = self.say(cid, "We're filming on Tuesday; write the script, storyboard it and edit the final cut")
        self.assertEqual((self.count("work_requests"), self.count("office_tasks")), (n_req, n_task))  # a message creates nothing
        before = self.digest()
        for _ in range(2):
            self.suggest(p, {"text": "write the script"})
            self.suggest(p, {"conversation_id": cid, "message_id": mid})
            self.call("GET", self.ab(p))
            self.call("GET", f"/api/brands/{self.A}/projects/{p}/overview")
            self.call("GET", f"/api/brands/{self.A}/conversations/{cid}")
        self.assertEqual(self.digest(), before)

    # ---------- C4
    def test_c4_partial_and_broad(self):
        p, _ = self.project()
        dl = self.delegate(resp="script", ops=("update",), p=p)
        self.assertEqual(dl[0], 201, dl[1])
        shot = self.mk_task(p, "shot_list", "Shot list draft (fictional)")
        cid = self.conversation(p)
        text = "Can you tighten the voiceover in scene 2?"
        mid, _ = self.say(cid, text)
        prot = self.digest(PROTECTED)
        holders_before = self.call("GET", f"/api/brands/{self.A}/projects/{p}/office/coordination")[1]
        # partial: one responsibility
        r = self.confirm(p, {"conversation_id": cid, "message_id": mid, "responsibilities": ["script"]})
        self.assertEqual([t["responsibility"] for t in r["tasks"]], ["script"])
        t = self.task(p, r["tasks"][0]["id"])
        self.assertEqual(t["description"], text)
        self.assertEqual(t["depends_on"], [])  # treatment: no active task
        self.assertEqual(t["holder"]["delegation_id"], dl[1]["id"])
        self.assertEqual((r["conversation"]["id"], r["conversation"]["message_id"]), (cid, mid))
        # broad: four, upstream-first, dependencies per the fixed rule
        text2 = "We're filming on Tuesday; write the script, storyboard it and edit the final cut"
        r2 = self.confirm(p, {"text": text2, "responsibilities": ["editing", "script", "storyboard", "footage_capture"]})
        got = {t["responsibility"]: t["id"] for t in r2["tasks"]}
        self.assertEqual(list(got), ["script", "storyboard", "footage_capture", "editing"])
        deps = {k: self.task(p, i)["depends_on"] for k, i in got.items()}
        # W4-C.1 F3 contract change: the fixture plan's shot list is available, so footage capture no longer waits for the
        # active shot-list task (session 39 asserted [shot["id"]]); the decision is stored and shown instead
        self.assertEqual(deps, {"script": [], "storyboard": [got["script"]], "footage_capture": [], "editing": [got["footage_capture"]]})
        self.assertEqual(self.task(p, got["footage_capture"])["work_request"]["wiring"]["shot_list"]["decision"], "uses_existing")
        self.assertTrue(shot["id"])
        for k, i in got.items():
            self.assertEqual(self.task(p, i)["description"], text2)
        self.assertIsNone(r2["conversation"])
        con = self.db()
        self.assertEqual(con.execute("SELECT count(*) FROM work_request_tasks WHERE request_id=?", (r2["id"],)).fetchone()[0], 4)
        self.assertEqual(json.loads(con.execute("SELECT chosen FROM work_requests WHERE id=?", (r2["id"],)).fetchone()[0]),
                         ["script", "storyboard", "footage_capture", "editing"])
        con.close()
        self.assertEqual(self.digest(PROTECTED), prot)  # no delegation, plan, direction, brief, lock or rejection changed
        after = self.call("GET", f"/api/brands/{self.A}/projects/{p}/office/coordination")[1]
        self.assertEqual([r["holder"] for r in after["responsibilities"]], [r["holder"] for r in holders_before["responsibilities"]])

    # ---------- C5
    def test_c5_validation_and_isolation(self):
        p, _ = self.project()
        p2, _ = self.project("Other project (fictional)", plan=False)
        cid = self.conversation(p)
        cid2 = self.conversation(p2)
        cws = self.conversation(None)  # workspace conversation: allowed (flexible entry)
        mid, aid = self.say(cid, "write the script")
        mid2, _ = self.say(cid2, "write the script")
        cB = self.conversation(self.pB, b=self.B)
        n = (self.count("work_requests"), self.count("office_tasks"), self.count("work_request_tasks"))
        url = f"{self.ab(p)}/requests"
        bad = [
            {"text": "x", "responsibilities": []},
            {"text": "x", "responsibilities": ["nonsense"]},
            {"text": "x", "responsibilities": ["script", "script"]},
            {"text": "x", "responsibilities": ["final_approval"]},
            {"text": "", "responsibilities": ["script"]},
            {"text": "   ", "responsibilities": ["script"]},
            {"text": "y" * 2001, "responsibilities": ["script"]},
            {"conversation_id": cid, "message_id": aid, "responsibilities": ["script"]},  # not a founder message
            {"conversation_id": cid, "message_id": mid2, "responsibilities": ["script"]},  # another conversation's message
            {"conversation_id": cid2, "message_id": mid2, "responsibilities": ["script"]},  # conversation of another project
            {"message_id": mid, "responsibilities": ["script"]},
            {"conversation_id": cid, "message_id": mid, "text": "different words", "responsibilities": ["script"]},
            {"text": "x", "responsibilities": ["script"], "extra": 1},
        ]
        for body in bad:
            st, e = self.call("POST", url, body)
            self.assertEqual(st, 422, (body, e))  # W4-C.1 F6 (was 400)
        for body in bad[4:12]:
            src = {k: v for k, v in body.items() if k != "responsibilities"}
            self.assertEqual(self.call("POST", f"{self.ab(p)}/suggest", src)[0], 422, src)  # W4-C.1 F6
        self.assertEqual(self.call("POST", url, {"conversation_id": cB, "responsibilities": ["script"], "text": "x"})[0], 404)
        self.assertEqual(self.call("POST", f"/api/brands/{self.A}/projects/{self.pB}/agency/requests", {"text": "x", "responsibilities": ["script"]})[0], 404)
        self.assertEqual(self.call("POST", f"/api/brands/{self.B}/projects/{p}/agency/suggest", {"text": "x"})[0], 404)
        self.assertEqual(self.call("GET", f"/api/brands/{self.B}/projects/{p}/agency")[0], 404)
        self.assertEqual((self.count("work_requests"), self.count("office_tasks"), self.count("work_request_tasks")), n)  # atomic: nothing
        ok = self.confirm(p, {"conversation_id": cws, "text": "write the script", "responsibilities": ["script"]})
        self.assertEqual(ok["conversation"]["id"], cws)
        con = self.db()
        for sql in ("UPDATE work_requests SET text='x'", "DELETE FROM work_requests", "UPDATE work_request_tasks SET responsibility='x'",
                    "DELETE FROM work_request_tasks"):
            with self.assertRaises(sqlite3.DatabaseError, msg=sql):
                con.execute(sql)
        con.close()

    # ---------- C6
    def test_c6_agency_view(self):
        p, pl = self.project()
        self.delegate(resp="sound", ops=None, mode="shared", who="sound_design", p=p)  # recorded holder, no task
        r = self.confirm(p, {"text": "Pick b-roll from the footage and cut a rough edit", "responsibilities": ["b_roll_selection", "editing"]})
        st, A = self.call("GET", self.ab(p))
        self.assertEqual(st, 200, A)
        coord = self.call("GET", f"/api/brands/{self.A}/projects/{p}/office/coordination")[1]
        state = self.call("GET", f"/api/brands/{self.A}/projects/{p}/office/state")[1]
        self.assertEqual([x["key"] for x in A["involved"]], ["b_roll_selection", "editing", "sound"])
        self.assertEqual(A["not_involved"], 15 - 3)
        byk = {x["key"]: x for x in coord["responsibilities"]}
        for x in A["involved"]:
            self.assertEqual(x, byk[x["key"]])
        self.assertEqual(A["pending"], state["pending"])
        self.assertEqual(A["missing"], state["missing"])
        self.assertEqual([q["id"] for q in A["requests"]], [r["id"]])
        q = A["requests"][0]
        self.assertEqual([t["id"] for t in q["tasks"]], [t["id"] for t in r["tasks"]])
        self.assertEqual(q["upstream"], [{"key": "footage_capture", "label": "Filming / footage capture", "status": "not_started", "tasks": []}])
        ov = self.call("GET", f"/api/brands/{self.A}/projects/{p}/overview")[1]
        self.assertEqual(ov["agency"], A)
        for m in ("POST", "PUT", "DELETE"):
            self.assertIn(self.call(m, self.ab(p), {})[0], (404, 405))
        AB = self.call("GET", self.ab(self.pB, self.B))[1]
        self.assertNotIn(p, json.dumps(AB))
        self.assertNotIn(r["id"], json.dumps(AB))

    # ---------- C7
    def test_c7_derived_status_follows_office_actions(self):
        p, pl = self.project()
        refs = [{"kind": "plan", "id": pl["id"]}]

        def status(rid):
            return self.call("GET", f"{self.ab(p)}/requests/{rid}")[1]["status"]
        r = self.confirm(p, {"text": "Rewrite the brief for a younger audience", "responsibilities": ["brief"]})
        rid, tid = r["id"], r["tasks"][0]["id"]
        self.assertEqual(status(rid), "open")
        self.assertEqual(self.call("GET", self.ab(p))[1], self.call("GET", self.ab(p))[1])  # no action: identical reads
        self.act(p, tid, "start")
        self.assertEqual(status(rid), "in_progress")
        self.act(p, tid, "handoff", deliverables=refs)
        self.assertEqual(status(rid), "waiting_for_you")
        self.act(p, tid, "request_changes", note="Shorter please (fictional).")
        self.assertEqual(status(rid), "changes_requested")
        self.act(p, tid, "start")
        self.act(p, tid, "handoff", deliverables=refs)
        self.act(p, tid, "approve")
        self.assertEqual(status(rid), "done")
        r2 = self.confirm(p, {"text": "write the script and storyboard it", "responsibilities": ["treatment", "script"]})
        self.assertEqual(status(r2["id"]), "blocked")  # script waits for the new treatment task
        for t in r2["tasks"]:
            self.act(p, t["id"], "cancel")
        self.assertEqual(status(r2["id"]), "cancelled")

    # ---------- C8
    def test_c8_traceability(self):
        p, _ = self.project()
        cid = self.conversation(p)
        mid, _ = self.say(cid, "Add music and balance the audio levels")
        r = self.confirm(p, {"conversation_id": cid, "message_id": mid, "responsibilities": ["sound"]})
        conv = self.call("GET", f"/api/brands/{self.A}/conversations/{cid}")[1]
        self.assertEqual([(w["id"], w["message_id"], [t["id"] for t in w["tasks"]]) for w in conv["work_requests"]],
                         [(r["id"], mid, [r["tasks"][0]["id"]])])
        t = self.task(p, r["tasks"][0]["id"])
        self.assertEqual((t["work_request"]["id"], t["work_request"]["conversation_id"], t["work_request"]["message_id"]), (r["id"], cid, mid))
        other = self.mk_task(p, "sound")
        self.assertIsNone(self.task(p, other["id"])["work_request"])

    # ---------- C9
    def test_c9_honest_labels(self):
        p, _ = self.project()
        s = self.call("GET", f"/api/brands/{self.A}/projects/{p}/office/state")[1]
        text = json.dumps(s)
        self.assertNotIn("production is not built", text)
        for it in s["items"]:
            if it["key"] in ("b_roll_selection", "sound", "colour", "graphics"):
                self.assertEqual(it["detail"], "no dedicated record type; tracked through Office tasks only")

    # ---------- C11
    def test_c11_resources_and_no_model_call(self):
        js = re.sub(r"//[^\n]*", "", (REPO / "cw" / "web" / "agency.js").read_text())
        for word in ("setInterval", "setTimeout", "requestAnimationFrame", "EventSource", "WebSocket"):
            self.assertNotIn(word, js)
        py = (REPO / "cw" / "agency.py").read_text()
        qs = re.findall(r'c\.execute\(\s*((?:f?"[^"]*"\s*)+)', py)
        self.assertTrue(qs)
        for q in qs:
            q = re.sub(r'"\s*f?"', "", q)
            if "SELECT" in q:
                self.assertTrue("LIMIT" in q or "count(*)" in q or "id=?" in q, q)
        p, _ = self.project()
        cid = self.conversation(p)
        mid, _ = self.say(cid, "write the script")
        n = len(self.payloads())
        self.suggest(p, {"conversation_id": cid, "message_id": mid})
        self.confirm(p, {"conversation_id": cid, "message_id": mid, "responsibilities": ["script"]})
        self.call("GET", self.ab(p))
        self.call("GET", f"/api/brands/{self.A}/projects/{p}/overview")
        self.assertEqual(len(self.payloads()), n)


class W4cMigration(unittest.TestCase):
    """C10: a v14 database migrates to v15 in one step; every existing row unchanged; the new tables empty."""

    def test_c10_v14_to_v15(self):
        d = Path(tempfile.mkdtemp(prefix="cw-w4cm-"))
        path = d / "cw.sqlite3"
        con = sqlite3.connect(path, isolation_level=None)
        V9 = SM.MIGRATION_V9 + SM.MIGRATION_V10 + SM.MIGRATION_V11 + SM.MIGRATION_V12 + SM.MIGRATION_V13 + SM.MIGRATION_V14
        con.executescript("BEGIN;" + SM.SCHEMA + SM.MIGRATION_V2 + SM.MIGRATION_V3 + SM.MIGRATION_V4 + SM.MIGRATION_V5 + SM.MIGRATION_V6
                          + SM.MIGRATION_V7 + SM.MIGRATION_V8 + V9 + "PRAGMA user_version=14; COMMIT;")
        B, P, T = "br_" + "2" * 16, "pr_" + "2" * 16, "2026-12-10T00:00:00.000+00:00"
        con.execute("INSERT INTO brands (id, name, created_at, updated_at) VALUES (?,?,?,?)", (B, "Legacy (fictional)", T, T))
        con.execute("INSERT INTO projects (id, brand_id, name, status, created_at, updated_at) VALUES (?,?,?,?,?,?)", (P, B, "Legacy (fictional)", "active", T, T))
        con.execute("INSERT INTO office_tasks (id, brand_id, project_id, responsibility, title, status, created_at, updated_at)"
                    " VALUES (?,?,?,?,?,?,?,?)", ("ot_" + "2" * 16, B, P, "script", "Legacy task (fictional)", "open", T, T))
        con.execute("INSERT INTO output_decisions (brand_id, project_id, deliverable_id, deliverable_key, kind, spec_digest, created_at)"
                    " VALUES (?,?,?,?,?,?,?)", (B, P, "ed_" + "2" * 16, "final_landscape", "assigned", "d", T))

        def dump(c):
            out = {}
            for (name,) in c.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall():
                out[name] = [tuple(r) for r in c.execute(f'SELECT * FROM "{name}" ORDER BY rowid')]
            return out
        con.execute("PRAGMA foreign_keys=OFF")
        before = dump(con)
        con.close()
        Store(path)
        con = sqlite3.connect(path)
        self.assertEqual(con.execute("PRAGMA user_version").fetchone()[0], 28)  # F4-D.4: v28 edit receipts; F4-D.3R: v27 history and saved-here indexes; F4-D.3: v26 made_in, record_refs, restore receipts; F4-D.2: v25 history action "restored"; F4-C.3: v24 links, stills; F4-C.1: v23 pictures, sources, moodboards; F4-A: v22 footage inspections and timeline marks; F3-E.1: v21 call ledger; F3-E: v20 specialist runs; F3-C.1 Q5: v19 premise holds/marks; F2-C: v18 bridge turns/imports; F2-B: migrates on through v17; W4-C.1: through v16
        after = dump(con)
        self.assertEqual({k: v for k, v in after.items() if k not in ("work_requests", "work_request_tasks", "office_task_keys", "workspace_facts", "bridge_turns", "bridge_imports", "premise_holds", "premise_marks", "specialist_batches", "specialist_runs", "specialist_run_without", "ai_calls", "footage_inspections", "timeline_marks",
                          "pictures", "picture_files", "media_sources", "picture_deletions", "moodboards", "moodboard_revisions", "moodboard_decisions", "moodboard_links", "picture_stills", "record_refs", "restore_receipts", "edit_receipts")}, before)  # F4-D.4 v28  # F4-D.3: v26 tables  # F4-C.1: v23 tables  # F4-A: v22 tables; F3-E A1: v20 tables; F3-C.1 Q5: v19 tables; F2-B: v17 table; F2-C: v18 tables
        self.assertEqual((after["work_requests"], after["work_request_tasks"]), ([], []))
        self.assertEqual([after[t] for t in ("specialist_batches", "specialist_runs", "specialist_run_without", "ai_calls", "footage_inspections", "timeline_marks")], [[], [], [], [], [], []])  # F3-E.1, F3-E A1
        con.close()


class W4cRules(unittest.TestCase):
    def test_rules_shape(self):
        """The fixed maps are acyclic upstream-first and never route final approval."""
        order = {k: i for i, k in enumerate(ag.RESP_KEYS)}
        for k, ups in ag.UPSTREAM.items():
            for u in ups:
                self.assertLess(order[u], order[k], (u, k))
        self.assertNotIn("final_approval", ag.ROUTABLE)
        self.assertNotIn("final_approval", ag.CUES)
        self.assertEqual(set(ag.CUES), set(ag.ROUTABLE))


if __name__ == "__main__":
    unittest.main()
