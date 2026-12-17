"""W1.5 acceptance tests, server side (criteria: docs/W1_5_ACCEPTANCE.md, fixed before implementation).

Runs the real server process. Workspaces are FICTIONAL; media is SYNTHETIC. Replies imported here are
TEST FIXTURES (declared runtime "test fixture (not a model)"), not model output. This is single-founder
workspace isolation; nothing here tests or claims multi-user security.
"""
import hashlib
import json
import re
import shutil
import sqlite3
import statistics
import subprocess
import sys
import tarfile
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import harness  # noqa: E402
from fictional import HALDEN, HALDEN_BRIEF, NORTHBOUND  # noqa: E402
from harness import REPO, Client, Server  # noqa: E402
from test_w1b import Base  # noqa: E402
from test_w1c import T2  # noqa: E402
from test_w1c import files  # noqa: E402
from test_w1d import PlanSeed, png_bytes  # noqa: E402
import test_w1e  # noqa: E402  (module import: its TestCases must not be collected here)
FIXTURE = test_w1e.FIXTURE
two_scenes = test_w1e.W1eBridge.two_scenes

sys.path.insert(0, str(REPO))
from cw import server as cw_server  # noqa: E402
from cw.consultation import CONFIRM_PHRASE  # noqa: E402

OUT = REPO / "evidence" / "w1_5"
SKIP_TABLES = {"sessions", "launch_codes", "ui_state", "workspace_ui", "sqlite_sequence"}
GLOBAL_MARK = "GLOBAL-FOUNDER-NOTE-W15 (fictional)"


def counts(d):
    c = sqlite3.connect(f"file:{d}/cw.sqlite3?mode=ro", uri=True)
    try:
        names = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        return {n: c.execute(f'SELECT count(*) FROM "{n}"').fetchone()[0] for n in names if n not in SKIP_TABLES}
    finally:
        c.close()


def table_hashes(db, columns=None):
    """sha256 of every row of every table (only `columns[t]` when given), ordered by rowid."""
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        out, cols = {}, {}
        for (t,) in c.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall():
            if t in SKIP_TABLES:
                continue
            if columns and t not in columns:  # W1f: a table the migration added (v7); it must start empty
                out[t] = (c.execute(f'SELECT count(*) FROM "{t}"').fetchone()[0], "new table")
                continue
            cs = columns[t] if columns else [r[1] for r in c.execute(f'PRAGMA table_info("{t}")')]
            cols[t] = cs
            rows = c.execute(f'SELECT {", ".join(chr(34) + x + chr(34) for x in cs)} FROM "{t}" ORDER BY rowid').fetchall()
            out[t] = (len(rows), hashlib.sha256(repr(rows).encode()).hexdigest())
        return out, cols
    finally:
        c.close()


class W15Isolation(unittest.TestCase, PlanSeed):
    """Two fictional workspaces (A, B) with briefs, analysed references, approved directions, plans,
    annotations, decisions, board images and an imported AI proposal in A."""

    @classmethod
    def setUpClass(cls):
        cls.seed_plans()
        c = cls.c
        cls.plans = {}
        for b, p in ((cls.A, cls.pA), (cls.B, cls.pB)):
            st, d = c.call("POST", f"/api/brands/{b}/projects/{p}/planning/plans", {"from": "new"})
            assert st == 201, d
            cls.plans[b] = d
        R = cls.ref["A"]
        st, cls.annot = c.call("POST", f"/api/brands/{cls.A}/projects/{cls.pA}/assets/{R['asset']}/annotations",
                               {"job_id": R["job"], "t_s": 0.2, "kind": "keep", "text": "Keep this opening hold (fictional)."})
        assert st == 201, cls.annot
        st, cls.decision = c.call("POST", f"/api/brands/{cls.A}/decisions", {"title": "Daylight only (fictional)", "decision": "No studio strobes."})
        assert st == 201, cls.decision
        st, cls.board = cls.upload_image(cls, cls.A, cls.pA, png_bytes())
        assert st == 201, cls.board
        c.call("PUT", "/api/founder-preferences", {"working_style": GLOBAL_MARK, "taste_notes": GLOBAL_MARK, "review_preferences": ""})
        base = f"/api/brands/{cls.A}/projects/{cls.pA}/proposals"
        draft = c.call("GET", base)[1]["draft"]
        st, cls.req = c.call("POST", f"{base}/requests", {
            "task": "script", "request": "Two short scenes (fictional test).", "plan_id": draft["id"], "plan_revision": draft["revision"],
            "include": {"brand": True, "brief": True, "direction": True, "annotations": True}, "references": [cls.ref["A"]["asset"]]})
        assert st == 201, cls.req
        st, imp = c.call("POST", f"{base}/requests/{cls.req['id']}/import",
                         {"text": json.dumps(two_scenes(cls.req["id"])), "declared_runtime": FIXTURE})
        assert st == 201, imp
        cls.proposal = imp["proposal"]["id"] if "proposal" in imp else imp["id"]
        cls.conv = c.call("POST", f"/api/brands/{cls.A}/conversations", {"project_id": cls.pA})[1]["id"]  # W1f
        frame = next(e for e in cls.ref["A"]["view"]["analysis"]["evidence"] if e["type"] == "frame_image")
        cls.frame = frame["value"]["jpg"]
        cls.dirA = c.call("GET", f"/api/brands/{cls.A}/projects/{cls.pA}/consultation")[1]["directions"][0]
        st, cls.mboard = c.call("POST", f"/api/brands/{cls.A}/projects/{cls.pA}/moodboards", {"content": {"title": "W7 board (fictional)"}})  # F4-C.1
        assert st == 201, cls.mboard
        st, cls.mlink = c.call("POST", f"/api/brands/{cls.A}/projects/{cls.pA}/moodboard-links", {  # F4-C.3 contract change
            "board": cls.mboard["id"], "revision": 1, "target": {"kind": "direction", "id": cls.dirA["id"]}})
        assert st == 201, cls.mlink
        # W2-A: one delegation and one office task in workspace A, so the W7 sweep covers the new routes
        st, cls.dlg = c.call("POST", f"/api/brands/{cls.A}/delegations", {
            "responsibility": "script", "mode": "delegated", "task": "Script work (fictional)", "assignee_kind": "role",
            "assignee": "copywriting", "operations": ["update"], "project_id": cls.pA})
        assert st == 201, cls.dlg
        st, cls.otask = c.call("POST", f"/api/brands/{cls.A}/projects/{cls.pA}/office/tasks", {"responsibility": "sound", "title": "Sound (fictional)"})
        cls.fact = c.call("POST", f"/api/brands/{cls.A}/facts", {"category": "other", "subject": "W7 fact (fictional)",
                                                                  "statement": "Fictional."})[1]  # F2-B contract change: workspace facts
        cls.bturn = c.call("POST", f"/api/brands/{cls.A}/conversations/{cls.conv}/bridge",
                           {"text": "W7 bridge message (fictional)."})[1]["turn"]["id"]  # F2-C contract change: bridge turns
        assert st == 201, cls.otask
        # W4-C contract change: a REAL work request of workspace A for the agency routes
        st, cls.wreq = c.call("POST", f"/api/brands/{cls.A}/projects/{cls.pA}/agency/requests", {"text": "Add music (fictional)", "responsibilities": ["sound"]})
        assert st == 201, cls.wreq
        # F3-C.1 Q5: REAL F3-C records of workspace A (a held bridge reply, its hold, a placeholder and a marked work request)
        cls.conv2 = c.call("POST", f"/api/brands/{cls.A}/conversations", {"project_id": cls.pA})[1]["id"]
        cbase = f"/api/brands/{cls.A}/conversations/{cls.conv2}"
        t2 = c.call("POST", cbase + "/bridge", {"text": "Write an Instagram caption for our new winter menu (fictional)."})[1]["turn"]
        st, d = c.call("POST", f"{cbase}/bridge/{t2['id']}/reply", {"raw": "Caption: soups for cold days (fictional).",
                                                                     "declared_runtime": FIXTURE, "acknowledge_unbound": True})
        assert st in (200, 201), d
        cls.amsg = d["messages"][-1]
        cls.hold = cls.amsg["hold"]["premises"][0]["hold_id"]
        assert c.call("POST", f"/api/brands/{cls.A}/premise-holds/{cls.hold}/resolve", {"action": "placeholder"})[0] == 200
        st, wr2 = c.call("POST", f"/api/brands/{cls.A}/projects/{cls.pA}/agency/requests",
                         {"conversation_id": cls.conv2, "message_id": d["messages"][-2]["id"], "responsibilities": ["sound"]})
        assert st == 201, wr2
        cls.mark = c.call("GET", f"/api/brands/{cls.A}/projects/{cls.pA}/premise-marks")[1]["marks"][0]["id"]

    @classmethod
    def tearDownClass(cls):
        cls.server.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def call(self, *a, **k):
        return self.c.call(*a, **k)

    def a_ids(self):
        R = self.ref["A"]
        return {"br": self.A, "pr": self.pA, "as": R["asset"], "jb": R["job"], "frame": self.frame, "dc": self.decision["id"],
                "cd": self.dirA["id"], "an": self.annot["id"], "pl": self.plans[self.A]["id"], "board": self.board["id"],
                "rq": self.req["id"], "pp": self.proposal, "cv": self.conv,
                "dl": self.dlg["id"], "ot": self.otask["id"],
                # W3-B contract change: editing routes. This sweep runs without a Resolve bridge, so these ids are well formed
                # but exist nowhere; cross-workspace refusal with REAL editing records is tests/test_w3b.py F2.
                "rev": "0123456789abcdef" * 4, "eo": "eo_0123456789abcdef", "still": "still-0123456789ab.png", "ed": "ed_0123456789abcdef",
                # W3-C contract change: editing-assistance routes (same no-bridge rule; real records: tests/test_w3c.py C13)
                "xr": "xr_0123456789abcdef", "xp": "xp_0123456789abcdef",
                # W4-B contract change: production routes (same no-bridge rule; real records: tests/test_w4b.py J9)
                "fl": "fl_0123456789abcdef",
                "wr": self.wreq["id"],  # W4-C contract change: agency work requests (real record)
                "wf": self.fact["id"], "bt": self.bturn,  # F2-B/F2-C contract change: workspace facts, bridge turns (real records)
                "ml": self.mlink["id"],  # F4-C.3
                "rr": "rr_" + "a" * 16, "ro": "ro_" + "a" * 16,  # F4-D.3: well-formed ids; A's conversation is in the same path
                "mb": self.mboard["id"],  # F4-C.1 contract change: moodboards (real record)
                "ms": self.amsg["id"], "ph": self.hold, "pm": self.mark}  # F3-C.1 Q5: message, premise hold, premise mark (real records)

    # ---------------------------------------------------------------- W7 every scoped route
    KIND = {"brands": "br", "projects": "pr", "assets": "as", "jobs": "jb", "frames": "frame", "decisions": "dc",
            "directions": "cd", "annotations": "an", "plans": "pl", "board-images": "board", "requests": "rq", "proposals": "pp",
            "conversations": "cv", "delegations": "dl", "tasks": "ot", "facts": "wf", "bridge": "bt",  # F2-B; F2-C
            "snapshots": "rev", "ops": "eo", "stills": "still", "deliverables": "ed",  # W3-B
            "links": "fl", "outputs": "ed",  # W4-B contract change: production links and outputs
            "messages": "ms", "premise-holds": "ph", "premise-marks": "pm",  # F3-C.1 Q5: F3-C routes
            "moodboards": "mb", "moodboard-links": "ml",  # F4-C.1; F4-C.3 contract change: links (real record)
            "record-refs": "rr", "operations": "ro",  # F4-D.3: record references and restore operation receipts
            "pinned-context": "rr",  # F4-D.3R: one pinned reference's content
            "edit-receipts": "eo"}  # F4-D.4: inline save receipts (a well-formed eo_ id; A's conversation is in the same path)

    def bodies(self):
        pl = self.plans[self.A]
        return {"project_update": {"version": 1, "name": "Moved (fictional)"}, "brief_create": {**HALDEN_BRIEF, "base_version": 1},
                "asset_analyse": {}, "job_cancel": {}, "decision_update": {"title": "x"}, "decision_transition": {"action": "approve"},
                "direction_create": {"from": "brand_records"}, "direction_save": {"revision": self.dirA["revision"], "choices": self.dirA["choices"]},
                "direction_approve": {"revision": 1}, "direction_discard": {"revision": 1},
                "direction_promote": {"direction_id": self.dirA["id"], "item": "palette", "brand_version": 1, "confirm": CONFIRM_PHRASE},
                "annotation_create": {"job_id": self.ref["A"]["job"], "t_s": 0.1, "kind": "keep", "text": "x"}, "annotation_retract": {},
                "plan_create": {"from": pl["id"]}, "plan_save": {"revision": pl["revision"], "deliverables": pl["deliverables"], "content": pl["content"]},
                "plan_approve": {"revision": 1}, "plan_repin": {"revision": 1}, "plan_discard": {"revision": 1},
                "bridge_request": {"task": "script", "request": "x", "plan_id": pl["id"], "plan_revision": pl["revision"],
                                   "include": {"brand": True, "brief": True, "direction": True, "annotations": True}, "references": []},
                "bridge_import": {"text": "{}", "declared_runtime": FIXTURE}, "proposal_accept": {"plan_revision": 1, "selected": [{"op": "op1"}]}, "proposal_reject": {},
                "message_send": {"text": "x", "assistance": "discuss"},
                "conv_bridge_export": {"text": "x"}, "conv_bridge_import": {"raw": "x", "declared_runtime": FIXTURE},  # F2-C
                "hold_resolve": {"action": "placeholder"}, "conv_retry": {}, "conv_discard": {}, "mark_clear": {},  # F3-C.1 Q5: valid bodies
                "rr_create": {"kind": "plan", "record": pl["id"]}}  # F4-D.3

    def scoped_paths(self, keep_b_project):
        """Every brand-scoped route, with workspace B and A's ids for everything else (or B's own project)."""
        ids, out = self.a_ids(), []
        for method, rx, handler in cw_server.ROUTES:
            pat = rx.pattern[:-2] if rx.pattern.endswith(r"\Z") else rx.pattern
            if not pat.startswith("/api/brands/") or cw_server.SEG not in pat:
                continue
            parts = pat.split(cw_server.SEG)
            path = ""
            for i, lit in enumerate(parts[:-1]):
                seg = lit.rstrip("/").split("/")[-1]
                kind = self.KIND[seg]
                if "/assist/" in lit and seg in ("requests", "proposals"):  # W3-C: editing-assistance ids
                    kind = {"requests": "xr", "proposals": "xp"}[seg]
                if "/agency/" in lit and seg == "requests":  # W4-C contract change: agency work-request ids
                    kind = "wr"
                val = self.B if kind == "br" else (self.pB if kind == "pr" and keep_b_project else ids[kind])
                path += lit + val
            path += parts[-1].replace("\\.", ".")
            if handler != "brand_get" and path.count("/") <= 3 and method == "GET" and handler in ("brand_get", "revisions_list"):
                pass
            out.append((method, path, handler))
        return out

    def test_w7_mismatched_ids_rejected_on_every_route(self):
        before = counts(self.tmp)
        bodies, results, bad = self.bodies(), [], []
        for keep in (False, True):
            for method, path, handler in self.scoped_paths(keep):
                if not any(x in path for k, x in self.a_ids().items() if k != "br"):
                    continue  # no id of workspace A in the request: B's own records, not a mismatch
                if handler == "asset_upload":
                    st, _, _ = self.c.raw("POST", path, T2.read_bytes()[:4096], {"Origin": self.server.origin, "X-CW-CSRF": self.c.csrf,
                                                                                 "Content-Type": "application/octet-stream", "X-CW-Filename": "x.mp4",
                                                                                 "X-CW-Authorisation": "confirmed"})
                elif method == "GET":
                    st = self.c.raw("GET", path)[0]
                else:
                    st = self.call(method, path, bodies.get(handler, {}))[0]
                results.append({"method": method, "path": path.replace(self.B, "<B>"), "handler": handler, "b_project": keep, "status": st})
                if st != 404:
                    bad.append(results[-1])
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / "w7_route_sweep.json").write_text(json.dumps({"requests": len(results), "non_404": bad, "results": results}, indent=1))
        self.assertGreater(len(results), 60)
        self.assertEqual(bad, [])
        self.assertEqual(counts(self.tmp), before)

    # ---------------------------------------------------------------- W3/W4/W5/W13 nothing of A in B
    def test_w3_w4_w5_w13_b_responses_contain_nothing_of_a(self):
        B, pB = self.B, self.pB
        st, dB = self.call("GET", f"/api/brands/{B}/projects/{pB}/proposals")
        draft = dB["draft"] or self.call("POST", f"/api/brands/{B}/projects/{pB}/planning/plans", {"from": "new"})[1]
        st, rq = self.call("POST", f"/api/brands/{B}/projects/{pB}/proposals/requests", {
            "task": "script", "request": "Two short scenes (fictional test).", "plan_id": draft["id"], "plan_revision": draft["revision"],
            "include": {"brand": True, "brief": True, "direction": True, "annotations": True}, "references": [self.ref["B"]["asset"]]})
        self.assertEqual(st, 201, rq)
        texts = [json.dumps(self.call("GET", p)[1]) for p in (
            f"/api/brands/{B}", f"/api/brands/{B}/projects", f"/api/brands/{B}/decisions", f"/api/brands/{B}/revisions",
            f"/api/brands/{B}/projects/{pB}", f"/api/brands/{B}/projects/{pB}/briefs", f"/api/brands/{B}/projects/{pB}/assets",
            f"/api/brands/{B}/projects/{pB}/uploads", f"/api/brands/{B}/projects/{pB}/consultation", f"/api/brands/{B}/projects/{pB}/planning",
            f"/api/brands/{B}/projects/{pB}/proposals", f"/api/storage?workspace={B}")]
        texts.append(self.c.raw("GET", f"/api/brands/{B}/projects/{pB}/proposals/requests/{rq['id']}/package.txt")[2].decode())
        blob = "\n".join(texts)
        ids = self.a_ids()
        for k in ("pr", "as", "jb", "dc", "cd", "an", "pl", "board", "rq", "pp"):
            self.assertNotIn(ids[k], blob, k)
        for s in (HALDEN["tone_of_voice"], HALDEN["creative_preferences"][:40], HALDEN["audience"][:40], HALDEN_BRIEF["objective"][:40],
                  "Keep this opening hold", "Daylight only"):
            self.assertNotIn(s, blob, s)
        # storage: A appears only as a name with byte totals, no projects or filenames
        stg = self.call("GET", f"/api/storage?workspace={B}")[1]
        a_row = next(x for x in stg["brands"] if x["id"] == self.A)
        self.assertEqual(a_row["projects"], [])
        # W13: global founder notes are in no AI context package (A's or B's) and in no workspace response
        self.assertNotIn(GLOBAL_MARK, blob)
        pkgA = self.c.raw("GET", f"/api/brands/{self.A}/projects/{self.pA}/proposals/requests/{self.req['id']}/package.txt")[2].decode()
        self.assertNotIn(GLOBAL_MARK, pkgA)
        self.assertNotIn(NORTHBOUND["name"], pkgA)
        self.assertNotIn(self.B, pkgA)
        # the removed cross-workspace listing
        self.assertEqual(self.call("GET", "/api/projects")[0], 404)

    def test_w4_media_of_a_unreachable_under_b(self):
        R = self.ref["A"]
        for p in (self.pA, self.pB):
            base = f"/api/brands/{self.B}/projects/{p}/assets/{R['asset']}"
            for path in (base, base + "/video", f"{base}/jobs/{R['job']}/evidence", f"{base}/jobs/{R['job']}/frames/{self.frame}",
                         f"/api/brands/{self.B}/projects/{p}/board-images/{self.board['id']}"):
                st, _, data = self.c.raw("GET", path, headers={"Range": "bytes=0-99"} if path.endswith("/video") else None)
                self.assertEqual(st, 404, path)
                self.assertNotIn(b"ftyp", data)

    # ---------------------------------------------------------------- W2/W9 identity + UI state persist
    def test_w2_w9_identity_and_state_persist_across_restart(self):
        c = self.c
        st, ws = c.call("POST", "/api/brands", {"name": "Trading Content (fictional)", "ws_color": "#1f7a8c", "ws_icon": "chart"})
        self.assertEqual(st, 201, ws)
        self.assertEqual((ws["ws_color"], ws["ws_icon"]), ("#1F7A8C", "chart"))
        n = len(c.call("GET", "/api/brands")[1]["brands"])
        for bad in ({"name": "x", "ws_color": "red"}, {"name": "x", "ws_color": "#12345"}, {"name": "x", "ws_icon": "rocket"},
                    {"name": "x", "ws_color": "#12345G"}):
            self.assertEqual(c.call("POST", "/api/brands", bad)[0], 400, bad)
        self.assertEqual(len(c.call("GET", "/api/brands")[1]["brands"]), n)
        st, ws2 = c.call("PUT", f"/api/brands/{ws['id']}", {"version": 1, "name": "Markets Daily (fictional)", "ws_color": "#7A4E9E", "ws_icon": "bolt"})
        self.assertEqual(st, 200, ws2)
        self.assertEqual(c.call("PUT", f"/api/brands/{ws['id']}", {"version": 2, "ws_icon": "nope"})[0], 400)
        revs = c.call("GET", f"/api/brands/{ws['id']}/revisions")[1]["revisions"]
        self.assertTrue(any("name" in r["changed_fields"] for r in revs), revs)
        # UI state: active/previous + last route; a route naming another workspace is refused
        st, s1 = c.call("PUT", "/api/workspace-state", {"active": self.A, "route": f"#/consult?brand={self.A}&project={self.pA}"})
        self.assertEqual(st, 200, s1)
        st, s2 = c.call("PUT", "/api/workspace-state", {"active": ws["id"], "route": "#/projects"})
        self.assertEqual((s2["active"], s2["previous"]), (ws["id"], self.A))
        self.assertEqual(c.call("PUT", "/api/workspace-state", {"active": ws["id"], "route": f"#/partner?brand={self.A}"})[0], 400)
        self.assertEqual(c.call("PUT", "/api/workspace-state", {"active": ws["id"], "route": "javascript:alert(1)"})[0], 400)
        self.assertEqual(c.call("PUT", "/api/workspace-state", {"active": "br_0000000000000000"})[0], 404)
        before = c.call("GET", "/api/workspace-state")[1]
        self.server.stop()
        type(self).server = Server(self.tmp)
        type(self).c = Client(self.server)
        self.c.login()
        after = self.c.call("GET", "/api/workspace-state")[1]
        self.assertEqual(after, before)
        self.assertEqual(after["last_routes"][self.A], f"#/consult?brand={self.A}&project={self.pA}")
        got = self.c.call("GET", f"/api/brands/{ws['id']}")[1]
        self.assertEqual((got["name"], got["ws_color"], got["ws_icon"]), ("Markets Daily (fictional)", "#7A4E9E", "bolt"))

    def test_w13_examples_not_hardcoded(self):
        for f in (REPO / "cw").rglob("*"):
            if f.suffix in (".py", ".js", ".html", ".css"):
                t = f.read_text()
                for name in ("Personal Branding", "Trading Content", "Inspirational Content", "Product Advertisements"):
                    self.assertNotIn(name, t, f.name)


class W15Limits(unittest.TestCase, Base):
    def test_w15_cap_and_list_latency_and_idle_resources(self):
        tmp = tempfile.mkdtemp(prefix="cw-w15-lim-")
        s = Server(tmp)
        try:
            c = Client(s)
            c.login()
            for i in range(50):
                assert c.call("POST", "/api/brands", {"name": f"Workspace {i:03d} (fictional)"})[0] == 201
            lat = []
            for _ in range(40):
                t0 = time.perf_counter()
                st, r = c.call("GET", "/api/brands")
                lat.append((time.perf_counter() - t0) * 1000)
                assert st == 200 and len(r["brands"]) == 50
            med = statistics.median(lat)
            for i in range(50, 200):
                assert c.call("POST", "/api/brands", {"name": f"Workspace {i:03d} (fictional)"})[0] == 201
            st, r = c.call("POST", "/api/brands", {"name": "One too many (fictional)"})
            self.assertEqual(st, 409, r)
            self.assertIn("workspace limit", r["error"])
            time.sleep(3)
            rss_kb = int(subprocess.run(["ps", "-o", "rss=", "-p", str(s.pid)], capture_output=True, text=True).stdout)
            def cpu_s():
                t = subprocess.run(["ps", "-o", "time=", "-p", str(s.pid)], capture_output=True, text=True).stdout.strip()
                m, sec = t.split(":")[-2:]
                return int(m) * 60 + float(sec)
            c0, t0 = cpu_s(), time.time()
            time.sleep(10)
            idle_cpu = (cpu_s() - c0) / (time.time() - t0) * 100
            res = {"workspaces_for_latency": 50, "list_brands_median_ms": round(med, 2), "list_brands_max_ms": round(max(lat), 2),
                   "cap": 200, "cap_status": st, "server_rss_mb_with_200_workspaces": round(rss_kb / 1024, 1),
                   "idle_cpu_percent_10s": round(idle_cpu, 2)}
            OUT.mkdir(parents=True, exist_ok=True)
            (OUT / "resources_server.json").write_text(json.dumps(res, indent=1))
            print("\nW15 server resources:", res)
            self.assertLessEqual(med, 20)
            self.assertLessEqual(rss_kb / 1024, 60)
            self.assertLessEqual(idle_cpu, 1.0)
        finally:
            s.stop()
            shutil.rmtree(tmp, ignore_errors=True)


class W15Migration(unittest.TestCase, Base):
    """W10: a schema-v5 database written by the real W1e server (commit 3facdcf) through its own API
    migrates to v6 with every pre-existing row unchanged."""

    def test_w10_v5_data_intact(self):
        tmp = Path(tempfile.mkdtemp(prefix="cw-w15-mig-"))
        old_src, data = tmp / "w1e", tmp / "data"
        old_src.mkdir()
        data.mkdir()
        try:
            arch = subprocess.run(["git", "archive", "3facdcf", "cw"], cwd=REPO, capture_output=True, check=True).stdout
            (tmp / "w1e.tar").write_bytes(arch)
            with tarfile.open(tmp / "w1e.tar") as t:
                t.extractall(old_src, filter="data")
            saved = harness.REPO
            harness.REPO = old_src  # run the W1e code itself
            try:
                s = Server(data)
            finally:
                harness.REPO = saved
            try:
                c = Client(s)
                c.login()
                A = c.call("POST", "/api/brands", HALDEN)[1]["id"]
                B = c.call("POST", "/api/brands", NORTHBOUND)[1]["id"]
                pA = c.call("POST", f"/api/brands/{A}/projects", {"name": "Glaze test (fictional)"})[1]["id"]
                c.call("POST", f"/api/brands/{B}/projects", {"name": "Winter (fictional)"})
                c.call("POST", f"/api/brands/{A}/projects/{pA}/briefs", {**HALDEN_BRIEF, "base_version": 0})
                c.call("POST", f"/api/brands/{A}/decisions", {"title": "Daylight (fictional)", "decision": "x", "status": "approved"})
                c.call("PUT", "/api/founder-preferences", {"working_style": "Mornings (fictional)", "taste_notes": "", "review_preferences": ""})
                st, r = self.upload(c, A, pA, T2)
                assert st == 201, r
                assert self.wait_job(c, A, pA, r["job"]["id"])["state"] == "completed"
                st, d = c.call("POST", f"/api/brands/{A}/projects/{pA}/consultation/directions", {"from": "brand_records"})
                assert st == 201, d
                assert c.call("POST", f"/api/brands/{A}/projects/{pA}/consultation/directions/{d['id']}/approve", {"revision": 1})[0] == 200  # the old W1e server: no preview route (F4-D.4 adaptation reverted here)
                st, pl = c.call("POST", f"/api/brands/{A}/projects/{pA}/planning/plans", {"from": "new"})
                assert st == 201, pl
                base = f"/api/brands/{A}/projects/{pA}/proposals"
                st, rq = c.call("POST", f"{base}/requests", {"task": "script", "request": "x (fictional)", "plan_id": pl["id"], "plan_revision": pl["revision"],
                                                             "include": {"brand": True, "brief": True, "direction": True, "annotations": True}, "references": []})
                assert st == 201, rq
                assert c.call("POST", f"{base}/requests/{rq['id']}/import", {"text": json.dumps(two_scenes(rq["id"])), "declared_runtime": FIXTURE})[0] == 201
            finally:
                s.stop()
            db = data / "cw.sqlite3"
            con = sqlite3.connect(db)
            self.assertEqual(con.execute("PRAGMA user_version").fetchone()[0], 5)
            con.close()
            before, cols = table_hashes(db)
            files_before = files(data)
            s = Server(data)  # current code: migrates to v6
            try:
                c = Client(s)
                c.login()
                ws = c.call("GET", "/api/brands")[1]["brands"]
                self.assertEqual(len(ws), 2)
                self.assertTrue(all(re.fullmatch(r"#[0-9A-F]{6}", w["ws_color"]) and w["ws_icon"] == "monogram" for w in ws))
                self.assertEqual(len({w["ws_color"] for w in ws}), 2)
            finally:
                s.stop()
            con = sqlite3.connect(db)
            self.assertEqual(con.execute("PRAGMA user_version").fetchone()[0], 28)  # F4-D.4: v28 edit receipts; F4-D.3R: v27 history and saved-here indexes; F4-D.3: v26 made_in, record_refs, restore receipts; F4-D.2: v25 history action "restored"; F4-C.3: v24 links, stills; F4-C.1: v23 pictures, sources, moodboards; F4-A: v22 footage inspections and timeline marks; F3-E.1: v21 call ledger; F3-E: v20 specialist runs; F3-C: v19 premise holds and marks; F2-C: v18 bridge turns/imports; F2-B: v17 workspace facts and message grounding; W4-C.1: v16 retry keys and wiring; W4-C: v15 work requests; W4-B closeout: v14 format-scoped output decisions; W4-B: v13 production records; W1f/W2-A/W3-B/W3-C contract change: v5 migrates through v6-v10 to v12 (v10: W3-B closeout uid maps; v11: W3-C); v12: W3-C closeout acknowledgement
            con.close()
            after, _ = table_hashes(db, cols)
            new = {t: x for t, x in after.items() if x[1] == "new table"}  # W1f: v7 tables, W2-A: v8 tables, empty after migration
            self.assertEqual(set(new), {"conversations", "messages", "rejected_ops",
                                        "delegations", "delegation_revisions", "office_tasks", "office_task_events",
                                        "edit_bindings", "edit_snapshots", "edit_revision_log", "edit_ops", "edit_deliverables", "edit_events",
                                        "edit_uid_maps", "edit_locks", "edit_assist_requests", "edit_proposals",
                                        "edit_rejected_ops",
                                "footage_links", "production_assemblies", "output_decisions",
                        "work_requests", "work_request_tasks", "office_task_keys", "workspace_facts", "bridge_turns", "bridge_imports", "premise_holds", "premise_marks",
                        "specialist_batches", "specialist_runs", "specialist_run_without", "ai_calls", "footage_inspections", "timeline_marks",
                        "pictures", "picture_files", "media_sources", "picture_deletions", "moodboards", "moodboard_revisions", "moodboard_decisions", "moodboard_links", "picture_stills", "record_refs", "restore_receipts", "edit_receipts"})  # F4-D.4 v28  # F4-D.3: v26 tables; F4-C.1: v23 tables; F4-A: v22 tables; F3-E.1: v21 ai_calls; F3-E A1: v20 tables; F3-C.1 Q5: v19 premise_holds, premise_marks; W3-B: v9 tables; v10 (W3-B closeout) uid maps; v11 (W3-C); W4-B v13; W4-C v15 contract change; W4-C.1 v16 office_task_keys; F2-B v17 workspace_facts; F2-C v18 bridge_turns, bridge_imports
            self.assertTrue(all(n == 0 for n, _ in new.values()), new)
            after = {t: x for t, x in after.items() if t not in new}
            self.assertEqual(after, before)
            self.assertEqual({k: v for k, v in files(data).items() if not k.startswith(("cw.lock", "logs"))},
                             {k: v for k, v in files_before.items() if not k.startswith(("cw.lock", "logs"))})
            OUT.mkdir(parents=True, exist_ok=True)
            (OUT / "w10_migration.json").write_text(json.dumps({"tables": {t: {"rows": n, "sha256": h} for t, (n, h) in before.items()},
                                                                "identical_after_v6": after == before}, indent=1))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
