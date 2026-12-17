"""W4-C.1 functional closeout F1–F7 (docs/W4C_ACCEPTANCE.md, criteria written before this file and before any fix).

Real server process with the TEST FIXTURE runtime. All data is FICTIONAL. Routing stays fixed word rules plus the founder's
choice; nothing here is evidence of AI, of understanding or of creative quality.
"""
import json
import sqlite3
import sys
import tempfile
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from test_w4c import W4cBase  # noqa: E402

from cw import store as SM  # noqa: E402
from cw.store import Store  # noqa: E402

WORDS11 = "We're filming on Tuesday; write the script, storyboard it and edit the final cut"
COUNTED = ("work_requests", "work_request_tasks", "office_tasks")


class W4c1(W4cBase, unittest.TestCase):
    def counts(self):
        return {t: self.count(t) for t in COUNTED}

    def post(self, p, body):
        return self.call("POST", f"{self.ab(p)}/requests", body)

    def otask_url(self, p):
        return f"/api/brands/{self.A}/projects/{p}/office/tasks"

    # ---------------------------------------------------------------- F1
    def test_f1_retry_key(self):
        p, _ = self.project("F1 key (fictional)")
        body = {"text": "Write the script for the launch", "responsibilities": ["script"], "request_key": "rk-f1-aaaaaaaa"}
        first = self.confirm(p, body)
        before = self.counts()
        st, again = self.post(p, body)
        self.assertEqual(st, 200, again)
        self.assertTrue(again.get("replayed"))
        self.assertEqual(again["id"], first["id"])
        self.assertEqual(self.counts(), before)
        st, d = self.post(p, {**body, "text": "Write a different script"})
        self.assertEqual(st, 409, d)
        self.assertEqual(self.counts(), before)

    def test_f1_concurrent_keyed(self):
        p, _ = self.project("F1 concurrent (fictional)")
        body = {"text": "Plan the shot list", "responsibilities": ["shot_list"], "request_key": "rk-f1-concurrent"}
        before = self.counts()
        codes = []

        def go():
            codes.append(self.c.call("POST", f"{self.ab(p)}/requests", body)[0])
        th = [threading.Thread(target=go) for _ in range(8)]
        for t in th:
            t.start()
        for t in th:
            t.join(30)
        self.assertEqual(sorted(codes), [200] * 7 + [201], codes)
        after = self.counts()
        self.assertEqual(after["work_requests"] - before["work_requests"], 1)
        self.assertEqual(after["office_tasks"] - before["office_tasks"], 1)

    def test_f1_duplicate_message(self):
        p, _ = self.project("F1 dup (fictional)")
        cid = self.conversation(p)
        mid, _ = self.say(cid, "Tighten the voiceover and add music")
        src = {"conversation_id": cid, "message_id": mid}
        first = self.confirm(p, {**src, "responsibilities": ["script"]})
        before = self.counts()
        st, d = self.post(p, {**src, "responsibilities": ["script"]})
        self.assertEqual(st, 409, d)
        self.assertIn(first["tasks"][0]["id"], d["error"])
        self.assertEqual(self.counts(), before)
        st, d = self.post(p, {**src, "responsibilities": ["script", "sound"]})  # one duplicate refuses the whole request
        self.assertEqual(st, 409, d)
        self.assertEqual(self.counts(), before)
        sound = self.confirm(p, {**src, "responsibilities": ["sound"]})
        self.assertEqual([t["responsibility"] for t in sound["tasks"]], ["sound"])
        self.act(p, first["tasks"][0]["id"], "cancel")
        again = self.confirm(p, {**src, "responsibilities": ["script"]})
        self.assertEqual(len(again["tasks"]), 1)

    def test_f1_duplicate_free_text(self):
        p, _ = self.project("F1 dup text (fictional)")
        self.confirm(p, {"text": "Add music to the opening", "responsibilities": ["sound"]})
        before = self.counts()
        st, d = self.post(p, {"text": "  add MUSIC to the   opening ", "responsibilities": ["sound"]})
        self.assertEqual(st, 409, d)
        self.assertEqual(self.counts(), before)
        self.confirm(p, {"text": "Add music to the closing", "responsibilities": ["sound"]})  # different words: allowed

    def test_f1_office_task_key(self):
        p, _ = self.project("F1 task key (fictional)", brief=False, plan=False)
        body = {"responsibility": "script", "title": "Keyed task (fictional)", "request_key": "rk-task-0001"}
        st, t1 = self.call("POST", self.otask_url(p), body)
        self.assertEqual(st, 201, t1)
        n = self.count("office_tasks")
        st, t2 = self.call("POST", self.otask_url(p), body)
        self.assertEqual(st, 200, t2)
        self.assertEqual((t2["id"], t2.get("replayed")), (t1["id"], True))
        st, d = self.call("POST", self.otask_url(p), {**body, "title": "Other (fictional)"})
        self.assertEqual(st, 409, d)
        self.assertEqual(self.count("office_tasks"), n)
        plain = {"responsibility": "script", "title": "Unkeyed (fictional)"}
        self.assertEqual(self.call("POST", self.otask_url(p), plain)[0], 201)
        self.assertEqual(self.call("POST", self.otask_url(p), plain)[0], 201)  # contract unchanged without a key

    # ---------------------------------------------------------------- F2
    def test_f2_scope(self):
        p, _ = self.project("F2 scope (fictional)")
        d = self.confirm(p, {"text": WORDS11, "responsibilities": ["script", "storyboard", "editing"]})
        ids = {t["responsibility"]: t["id"] for t in d["tasks"]}
        for k, tid in ids.items():
            t = self.task(p, tid)
            self.assertEqual(t["description"], WORDS11)
            sc = t["work_request"]["scope"]
            self.assertEqual(sc["responsibility"], k)
            self.assertTrue(sc["matched"])
            self.assertEqual({o["responsibility"]: o["task_id"] for o in sc["other_parts"]}, {x: i for x, i in ids.items() if x != k})
            self.assertEqual([x["key"] for x in sc["not_routed"]], ["footage_capture"])
            pkg = self.call("GET", f"{self.otask_url(p)}/{tid}/package")[1]
            self.assertTrue(pkg["task"]["scope"]["statement"].startswith("This task covers only"), pkg["task"]["scope"])
        con = self.db()
        self.assertEqual(con.execute("SELECT text FROM work_requests WHERE id=?", (d["id"],)).fetchone()[0], WORDS11)
        con.close()

    # ---------------------------------------------------------------- F3
    def test_f3_no_unnecessary_dependency(self):
        p, _ = self.project("F3 usable (fictional)")  # fixture plan: script scenes available
        self.mk_task(p, "script", "Script polish (fictional)")
        d = self.confirm(p, {"text": "I need a storyboard for the opening", "responsibilities": ["storyboard"]})
        t = self.task(p, d["tasks"][0]["id"])
        self.assertEqual(t["depends_on"], [])
        self.assertEqual(t["work_request"]["wiring"]["script"]["decision"], "uses_existing")
        q, _ = self.project("F3 skip (fictional)", plan=False)  # script missing; founder skips the stage
        d = self.confirm(q, {"text": "I need a storyboard for the opening", "responsibilities": ["storyboard"],
                             "skip_upstream": ["script"]})
        t = self.task(q, d["tasks"][0]["id"])
        self.assertEqual((t["depends_on"], t["inputs"], t["blocked"]), ([], [], False))
        self.assertEqual(t["work_request"]["wiring"]["script"]["decision"], "skipped")
        d = self.confirm(q, {"text": "Write the script and storyboard it", "responsibilities": ["script", "storyboard"]})
        ids = {x["responsibility"]: x["id"] for x in d["tasks"]}
        self.assertEqual(self.task(q, ids["storyboard"])["depends_on"], [ids["script"]])
        st, e = self.post(q, {"text": "Add music", "responsibilities": ["sound"], "skip_upstream": ["brief"]})
        self.assertEqual(st, 422, e)

    # ---------------------------------------------------------------- F4
    def test_f4_missing_upstream_blocks(self):
        p, _ = self.project("F4 footage (fictional)", plan=False)
        before = self.count("office_tasks")
        d = self.confirm(p, {"text": "Cut a rough edit", "responsibilities": ["editing"]})
        self.assertEqual(self.count("office_tasks"), before + 1)
        tid = d["tasks"][0]["id"]
        t = self.task(p, tid)
        info = [i for i in t["inputs"] if i["kind"] == "info"]
        self.assertEqual(len(info), 1, t["inputs"])
        self.assertIn("footage", info[0]["label"].lower())
        self.assertTrue(t["blocked"])
        self.assertIn(info[0]["label"], t["missing"])
        st, e = self.call("POST", f"{self.otask_url(p)}/{tid}/action", {"action": "start", "version": t["version"]})
        self.assertEqual(st, 409, e)
        st, t = self.call("POST", f"{self.otask_url(p)}/{tid}/input",
                          {"version": t["version"], "label": info[0]["label"], "value": "Shot on my own phone; files on drive (fictional)"})
        self.assertEqual(st, 200, t)
        self.assertFalse(t["blocked"])
        self.act(p, tid, "start")
        q, _ = self.project("F4 brief (fictional)", brief=False, plan=False)
        d = self.confirm(q, {"text": "What should the creative direction be?", "responsibilities": ["creative_direction"]})
        t = self.task(q, d["tasks"][0]["id"])
        self.assertEqual([i["kind"] for i in t["inputs"]], ["brief"])
        self.assertTrue(t["blocked"])
        from fictional import HALDEN_BRIEF
        self.call("POST", f"/api/brands/{self.A}/projects/{q}/briefs", {**HALDEN_BRIEF, "base_version": 0})
        self.assertFalse(self.task(q, d["tasks"][0]["id"])["blocked"])

    # ---------------------------------------------------------------- F5
    def test_f5_truncation_persisted(self):
        p, _ = self.project("F5 truncation (fictional)", plan=False)
        made = [self.mk_task(p, "shot_list", f"Shot list {i} (fictional)")["id"] for i in range(21)]
        sug = self.suggest(p, {"text": "Plan the shoot day"})
        sl = [u for u in sug["upstream"] if u["key"] == "shot_list"][0]
        self.assertEqual((len(sl["tasks"]), sl.get("more_tasks")), (20, 1))
        d = self.confirm(p, {"text": "Plan the shoot day", "responsibilities": ["schedule"]})
        tid, rid = d["tasks"][0]["id"], d["id"]
        self.assertEqual(self.task(p, tid)["depends_on"], made[:20])
        type(self).server.stop()
        type(self).spawn()
        w = self.task(p, tid)["work_request"]["wiring"]["shot_list"]
        self.assertEqual((w["decision"], w["omitted"]), ("depends", [made[20]]))
        r = self.call("GET", f"{self.ab(p)}/requests/{rid}")[1]
        self.assertEqual(r["tasks"][0]["wiring"]["shot_list"]["omitted"], [made[20]])
        view = self.call("GET", self.ab(p))[1]
        vr = [x for x in view["requests"] if x["id"] == rid][0]
        self.assertTrue(any(made[20] in n for n in vr["notes"]), vr["notes"])

    # ---------------------------------------------------------------- F6
    def test_f6_status_codes(self):
        p, _ = self.project("F6 codes (fictional)")
        bad = [{"responsibilities": []}, {"text": "x", "responsibilities": ["nope"]}, {"text": "x", "responsibilities": ["script", "script"]},
               {"text": "x", "responsibilities": ["final_approval"]}, {"text": "", "responsibilities": ["script"]},
               {"text": "x" * 2001, "responsibilities": ["script"]}]
        for body in bad:
            self.assertEqual(self.post(p, body)[0], 422, body)
        self.assertEqual(self.call("POST", f"{self.ab(p)}/suggest", {"text": ""})[0], 422)
        self.assertEqual(self.call("POST", self.otask_url(p), {"responsibility": "script"})[0], 400)
        self.assertEqual(self.call("POST", f"/api/brands/{self.A}/projects", {"name": ""})[0], 400)


class W4c1Migration(unittest.TestCase):
    """F7: a v15 database with W4-C rows migrates to v16 in one step; every v15 row unchanged."""

    def test_f7_v15_to_v16(self):
        d = Path(tempfile.mkdtemp(prefix="cw-w4c1m-"))
        path = d / "cw.sqlite3"
        con = sqlite3.connect(path, isolation_level=None)
        V9 = SM.MIGRATION_V9 + SM.MIGRATION_V10 + SM.MIGRATION_V11 + SM.MIGRATION_V12 + SM.MIGRATION_V13 + SM.MIGRATION_V14 + SM.MIGRATION_V15
        con.executescript("BEGIN;" + SM.SCHEMA + SM.MIGRATION_V2 + SM.MIGRATION_V3 + SM.MIGRATION_V4 + SM.MIGRATION_V5 + SM.MIGRATION_V6
                          + SM.MIGRATION_V7 + SM.MIGRATION_V8 + V9 + "PRAGMA user_version=15; COMMIT;")
        B, P, T = "br_" + "3" * 16, "pr_" + "3" * 16, "2026-12-10T00:00:00.000+00:00"
        TID, WR = "ot_" + "3" * 16, "wr_" + "3" * 16
        con.execute("INSERT INTO brands (id, name, created_at, updated_at) VALUES (?,?,?,?)", (B, "Legacy (fictional)", T, T))
        con.execute("INSERT INTO projects (id, brand_id, name, status, created_at, updated_at) VALUES (?,?,?,?,?,?)", (P, B, "Legacy (fictional)", "active", T, T))
        con.execute("INSERT INTO office_tasks (id, brand_id, project_id, responsibility, title, status, created_at, updated_at)"
                    " VALUES (?,?,?,?,?,?,?,?)", (TID, B, P, "script", "Legacy task (fictional)", "open", T, T))
        con.execute("INSERT INTO work_requests (id, brand_id, project_id, text, chosen, created_at) VALUES (?,?,?,?,?,?)",
                    (WR, B, P, "Write the script (fictional)", '["script"]', T))
        con.execute("INSERT INTO work_request_tasks (request_id, task_id, brand_id, project_id, responsibility) VALUES (?,?,?,?,?)",
                    (WR, TID, B, P, "script"))

        def dump(c, cols=None):
            out = {}
            for (name,) in c.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall():
                sel = ", ".join(f'"{x}"' for x in cols[name]) if cols and name in cols else "*"
                out[name] = [tuple(r) for r in c.execute(f'SELECT {sel} FROM "{name}" ORDER BY rowid')]
            return out
        cols = {n: [r[1] for r in con.execute(f'PRAGMA table_info("{n}")')]
                for (n,) in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        before = dump(con)
        con.close()
        Store(path)
        con = sqlite3.connect(path)
        self.assertEqual(con.execute("PRAGMA user_version").fetchone()[0], 28)  # F4-D.4: v28 edit receipts; F4-D.3R: v27 history and saved-here indexes; F4-D.3: v26 made_in, record_refs, restore receipts; F4-D.2: v25 history action "restored"; F4-C.3: v24 links, stills; F4-C.1: v23 pictures, sources, moodboards; F4-A: v22 footage inspections and timeline marks; F3-E.1: v21 call ledger; F3-E: v20 specialist runs; F3-C.1 Q5: v19 premise holds/marks; F2-C: v18 bridge turns/imports; F2-B: migrates on through v17
        after = dump(con, cols)
        self.assertEqual({k: x for k, x in after.items() if k in before}, before)
        row = con.execute("SELECT request_key, skipped, wiring FROM work_requests").fetchone()
        self.assertEqual(row, (None, "[]", "{}"))
        con.close()


if __name__ == "__main__":
    unittest.main()
