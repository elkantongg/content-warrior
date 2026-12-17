"""W4-B fixture journeys P1–P12 (docs/W4B_ACCEPTANCE.md, criteria committed in 3cb9782 before this file).

FAKE Resolve (bridge v2.3.1 over experiments/009-editing-studio/fake_live.py in this process); the CW app is the real server
process. Proves CW's production logic only. All workspaces, plans and media are fictional/synthetic (ffmpeg test patterns); no
model is called; nothing here is evidence of Resolve's behaviour, of footage content or of creative quality.
"""
import hashlib
import json
import os
import re
import sqlite3
import sys
import time
import unittest
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import approve_via_preview  # noqa: E402  F4-D.4 I5d
from w3b_fixture import FL, F, Studio, make_clip, rid  # noqa: E402
from harness import REPO  # noqa: E402

SCENES = [{"id": "sc_open01", "title": "Opening (fictional)"}, {"id": "sc_close1", "title": "Close (fictional)"}]


def shot(i, scene, subject, dur=2):
    return {"id": i, "scene_id": scene, "framing": "Wide", "movement": "Static (tripod)", "subject": subject, "duration_s": dur,
            "assets": "", "notes": "", "origin": "founder"}


SHOTS = [shot("sh_close1", "sc_close1", "Mug on table (fictional)"), shot("sh_open01", "sc_open01", "Kiln door (fictional)"),
         shot("sh_open02", "sc_open01", "Hands on clay (fictional)")]


class W4bProduction(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S = Studio(prefix="cw-w4b-")
        cls.c = cls.S.c

    @classmethod
    def tearDownClass(cls):
        for k in ("FAKE_RENDER_MODE", "FAKE_RENDER_SRC"):
            os.environ.pop(k, None)
        cls.S.close()

    def setUp(self):
        F.FAULT.clear()

    # ---------- helpers
    def db(self):
        return closing(sqlite3.connect(self.S.tmp / "data" / "cw.sqlite3", isolation_level=None))

    def pb(self, A, p):
        return f"/api/brands/{A}/projects/{p}/production"

    def call(self, method, url, body=None, status=200):
        st, d = self.c.call(method, url, body)
        self.assertEqual(st, status, (method, url, d))
        return d

    def plan(self, A, p, shots=SHOTS, aspect="16:9", length=4, src="new", footage=("sh_close1",)):
        pb = f"/api/brands/{A}/projects/{p}/planning/plans"
        pl = self.call("POST", pb, {"from": src}, 201)
        ct = pl["content"]
        ct["script"]["scenes"] = [dict(s, voiceover="", on_screen_text="", visual="", duration_s=None, origin="founder") for s in SCENES]
        ct["shot_list"]["shots"] = [dict(s) for s in shots]
        ct["schedule"]["tasks"] = [{"id": "tk_shoot1", "title": "Shoot the close (fictional)", "date": None, "depends_on": [],
                                    "footage": list(footage), "done": False, "origin": "founder"}]
        pl = self.call("PUT", f"{pb}/{pl['id']}", {"revision": pl["revision"], "content": ct, "deliverables": [
            {"key": "shot_list"}, {"key": "final_export", "aspect": aspect, "target_length_s": length}]})
        st, d = approve_via_preview(self.c.call, f"{pb}/{pl['id']}/approve", {"revision": pl["revision"]})
        self.assertEqual(st, 200, d)
        return d

    def render(self, b, name, w=640, hgt=360, frames=None, mode="complete"):
        src = self.S.tmp / f"{name}.mp4"
        make_clip(src, frames=frames or self.S.snap(b)["length"], size=f"{w}x{hgt}")
        os.environ["FAKE_RENDER_MODE"], os.environ["FAKE_RENDER_SRC"] = mode, str(src)
        st, o = self.S.op(b, "render", {"output_name": name, "width": w, "height": hgt, "max_seconds": 60})
        self.assertEqual(st, 202, o)
        return self.S.wait_op(b, o["id"])

    def decide(self, A, p, did, action, body=None, status=200):
        return self.call("POST", f"{self.pb(A, p)}/outputs/{did}/{action}", body if body is not None else {}, status)

    def accept_flow(self, A, p, did):
        self.decide(A, p, did, "assign", {"deliverable": "final_export"})
        self.decide(A, p, did, "review", {"verdict": "approved"})
        return self.decide(A, p, did, "accept")

    def download(self, A, p, did):
        return self.c.raw("GET", f"{self.pb(A, p)}/outputs/{did}/download", headers={"Cookie": f"cw_session={self.c.cookie}"})

    def file_of(self, A, p, did):
        return self.S.tmp / "data" / "editing" / A / p / f"{did}.mp4"

    # ---------- J1 plan first: P1 P2 P3 P4 P8
    def test_j1_plan_first_full_journey(self):
        S, c = self.S, self.c
        A, p, b, assets = S.studio()
        pl = self.plan(A, p)
        base = self.pb(A, p)
        # P4: out-of-order decisions on a render are refused before any production record exists
        st = self.call("GET", base)
        self.assertEqual([s["shot_id"] for s in st["shots"]], ["sh_open01", "sh_open02", "sh_close1"])  # script order, then shot order
        self.assertEqual(st["coverage_totals"], {"covered": 0, "missing": 3, "stale": 0, "unavailable": 0, "out_of_range": 0, "shots": 3})
        self.assertTrue(all(a["source"].startswith("Resolve import metadata") for a in st["footage"]))
        # P2: links are declarations
        l1 = self.call("POST", f"{base}/links", {"shot_id": "sh_open01", "asset_id": assets["a"], "src_in": 0, "src_out": 40}, 201)
        self.assertIn("has not looked at the footage", l1["label"])
        self.call("POST", f"{base}/links", {"shot_id": "sh_close1", "asset_id": assets["b"], "src_in": 10, "src_out": 60}, 201)
        self.call("POST", f"{base}/links", {"shot_id": "sh_close1", "asset_id": assets["b"], "src_in": 0, "src_out": 60}, 409)  # explicit replace only
        st = self.call("GET", base)
        cov = {s["shot_id"]: s["coverage"] for s in st["shots"]}
        self.assertEqual(cov, {"sh_open01": "covered", "sh_open02": "missing", "sh_close1": "covered"})
        self.assertEqual([t["id"] for t in next(s for s in st["shots"] if s["shot_id"] == "sh_close1")["schedule_tasks"]], ["tk_shoot1"])
        blob = json.dumps(st).lower()
        for claim in ("matches the shot", "shows the", "detected", "recognised", "recognized"):
            self.assertNotIn(claim, blob)
        # P3: deterministic preview with gaps
        pv1, pv2 = self.call("GET", f"{base}/assembly"), self.call("GET", f"{base}/assembly")
        self.assertEqual(pv1, pv2)
        self.assertEqual([s["shot_id"] for s in pv1["segments"]], ["sh_open01", "sh_close1"])
        self.assertEqual([(g["shot_id"], g["coverage"]) for g in pv1["gaps"]], [("sh_open02", "missing")])
        with self.db() as con:
            n_ops = con.execute("SELECT count(*) FROM edit_ops WHERE project_id=?", (p,)).fetchone()[0]
        bad = self.call("POST", f"{base}/assembly", {"timeline": "assembly-1", "preview_digest": "0" * 64, "request_id": rid()}, 409)
        self.assertEqual(bad["preview"]["digest"], pv1["digest"])
        self.call("POST", f"{base}/assembly", {"timeline": "main", "preview_digest": pv1["digest"], "request_id": rid()}, 409)
        with self.db() as con:
            self.assertEqual(con.execute("SELECT count(*) FROM edit_ops WHERE project_id=?", (p,)).fetchone()[0], n_ops)  # nothing sent
        res = self.call("POST", f"{base}/assembly", {"timeline": "assembly-1", "preview_digest": pv1["digest"], "request_id": rid()})
        self.assertEqual((res["op"]["op"], res["op"]["status"]), ("build_timeline", "done"))
        self.assertEqual(c.call("GET", b)[1]["binding"]["timeline"], "main")  # the selected timeline is untouched
        self.call("POST", f"{base}/assembly", {"timeline": "assembly-1", "preview_digest": pv1["digest"], "request_id": rid()}, 409)
        self.assertEqual([s["src_in"] for s in res["op"]["args"]["segments"]], [0, 10])
        # select the assembled timeline in the studio and render it
        self.assertEqual(c.call("POST", f"{b}/timeline", {"timeline": "assembly-1"})[0], 200)
        self.assertEqual(S.snap(b)["length"], 40 + 50)
        o = self.render(b, "j1_cut")
        self.assertEqual(o["status"], "done", o)
        did = o["result"]["deliverable_id"]
        # P4 order
        self.decide(A, p, did, "review", {"verdict": "approved"}, 409)
        self.decide(A, p, did, "accept", {}, 409)
        self.assertEqual(self.download(A, p, did)[0], 409)
        a = self.decide(A, p, did, "assign", {"deliverable": "final_export"})
        self.assertTrue(a["spec_check"]["aspect_matches"])
        self.decide(A, p, did, "assign", {"deliverable": "final_export"}, 409)
        self.decide(A, p, did, "accept", {}, 409)
        r = self.decide(A, p, did, "review", {"verdict": "approved", "note": "Good pacing (test text)"})
        self.assertEqual((r["review"], r["acceptance"]), ("approved", "not accepted"))
        r = self.decide(A, p, did, "accept")
        self.assertEqual(r["acceptance"], "current")
        acc = next(x for x in r["decisions"] if x["kind"] == "accepted")["detail"]
        self.assertEqual(acc["editable_source"]["timeline"], "assembly-1")
        self.assertEqual(acc["editable_source"]["revision"], r["editing_source"]["revision"])
        # P8 local delivery
        stc, hd, body = self.download(A, p, did)
        self.assertEqual(stc, 200)
        self.assertIn("attachment", hd["Content-Disposition"])
        self.assertEqual(hashlib.sha256(body).hexdigest(), r["sha256"])
        for _ in range(50):  # closeout S6 (disclosed): the outcome is recorded after the last byte; bounded wait in the test only
            if self.call("GET", f"{base}/outputs/{did}")["delivery"]["completed"]:
                break
            time.sleep(0.05)
        st = self.call("GET", base)
        rr = next(x for x in st["renders"] if x["id"] == did)
        for k in ("editing_source", "rendering", "technical_verification", "intended", "review", "acceptance", "deliveries"):
            self.assertIn(k, rr)
        self.assertEqual((rr["deliveries"], st["current_output"]), (1, did))
        # P1 traceability: every id exists in its table for this project
        asm = st["assemblies"][0]
        with self.db() as con:
            q = lambda sql, *a: con.execute(sql, a).fetchone()
            self.assertEqual(q("SELECT op, status, timeline FROM edit_ops WHERE id=? AND project_id=?", asm["op_id"], p), ("build_timeline", "done", "assembly-1"))
            self.assertEqual(q("SELECT number FROM plans WHERE id=? AND project_id=?", asm["plan_id"], p)[0], pl["number"])
            for s in asm["segments"]:
                self.assertEqual(q("SELECT shot_id, asset_id FROM footage_links WHERE id=? AND project_id=?", s["link_id"], p), (s["shot_id"], s["asset_id"]))
            self.assertEqual(q("SELECT op_id FROM edit_deliverables WHERE id=? AND project_id=?", did, p)[0], rr["rendering"]["op_id"])
            kinds = [x[0] for x in con.execute("SELECT kind FROM output_decisions WHERE deliverable_id=? ORDER BY id", (did,))]
        # closeout S6 (disclosed): P8's single `delivered` record is now a start and a server-side completion
        self.assertEqual(kinds, ["assigned", "review_approved", "accepted", "download_started", "download_completed"])
        # state of play and overview show it (only now that records exist)
        sop = self.call("GET", f"/api/brands/{A}/projects/{p}/office/state")
        items = {i["key"]: i for i in sop["items"]}
        self.assertEqual(items["final_approval"]["states"], ["approved"])
        self.assertEqual(items["footage_capture"]["states"], ["available", "missing"])
        self.assertTrue(any("sh_open02" in m["label"] for m in sop["missing"]))
        ov = self.call("GET", f"/api/brands/{A}/projects/{p}/overview")
        self.assertEqual((ov["production"]["current_output"], ov["production"]["coverage"]["covered"]), (did, 2))

    # ---------- J2 footage first, no plan (flexible entry)
    def test_j2_footage_first_without_plan(self):
        A, p, b, assets = self.S.studio()
        st = self.call("GET", self.pb(A, p))
        # closeout S1 (disclosed): the single `intended` became `deliverables`, one entry per intended deliverable
        fe = next(x for x in st["deliverables"] if x["key"] == "final_export")
        self.assertEqual((st["reference_plan"], st["shots"], fe["spec"]), (None, [], None))
        self.call("POST", f"{self.pb(A, p)}/links", {"shot_id": "sh_open01", "asset_id": assets["a"], "src_in": 0, "src_out": 9}, 404)
        o = self.render(self.S.base(A, p), "j2_cut", 320, 320)
        r = self.accept_flow(A, p, o["result"]["deliverable_id"])
        self.assertEqual(r["acceptance"], "current")
        self.assertIsNone(r["spec_check"].get("aspect_matches"))
        sop = self.call("GET", f"/api/brands/{A}/projects/{p}/office/state")
        self.assertNotIn("footage_capture", [i["key"] for i in sop["items"] if i["states"]])  # no link: unchanged (A6 rule)

    # ---------- J3 missing / stale / unavailable / out-of-range footage (P2, P5 for links)
    def test_j3_coverage_states(self):
        A, p, b, assets = self.S.studio()
        pl = self.plan(A, p)
        base = self.pb(A, p)
        self.call("POST", f"{base}/links", {"shot_id": "sh_open01", "asset_id": assets["a"], "src_in": 0, "src_out": 40}, 201)
        w = self.call("POST", f"{base}/links", {"shot_id": "sh_open02", "asset_id": assets["b"], "src_in": 100, "src_out": 300}, 201)
        self.assertTrue(w["warnings"])
        self.call("POST", f"{base}/links", {"shot_id": "sh_close1", "asset_id": "eaffffffffffff", "src_in": 0, "src_out": 9}, 409)
        cov = {s["shot_id"]: s["coverage"] for s in self.call("GET", base)["shots"]}
        self.assertEqual(cov, {"sh_open01": "covered", "sh_open02": "out_of_range", "sh_close1": "missing"})
        # the shot changes in a new approved plan: its link is stale and excluded from assembly
        changed = [dict(s, subject="Kiln door, closer (fictional)") if s["id"] == "sh_open01" else s for s in SHOTS]
        self.plan(A, p, shots=changed, src=pl["id"])
        st = self.call("GET", base)
        self.assertEqual({s["shot_id"]: s["coverage"] for s in st["shots"]}["sh_open01"], "stale")
        pv = self.call("GET", f"{base}/assembly")
        self.assertEqual(pv["segments"], [])
        self.call("POST", f"{base}/assembly", {"timeline": "asm-x", "preview_digest": pv["digest"], "request_id": rid()}, 409)
        # unavailable: a link whose asset CW has no import record for (coverage logic, checked directly on the store)
        from cw.production import Production
        from cw.store import Store
        pr = Production(Store(self.S.tmp / "data" / "cw.sqlite3"))
        with pr.store._conn() as con:
            shots, _ = pr._coverage(con, A, p, pr._ref_plan(con, A, p), pr._binding(con, A, p), {})
        self.assertEqual({s["shot_id"]: s["coverage"] for s in shots}, {"sh_open01": "stale", "sh_open02": "unavailable", "sh_close1": "missing"})
        self.assertEqual(sorted({s["coverage"] for s in shots} | {"covered", "out_of_range"}), sorted(["covered", "missing", "stale", "unavailable", "out_of_range"]))
        # re-confirming replaces the stale link explicitly
        self.call("POST", f"{base}/links", {"shot_id": "sh_open01", "asset_id": assets["a"], "src_in": 0, "src_out": 40, "replace": True}, 201)
        self.assertEqual({s["shot_id"]: s["coverage"] for s in self.call("GET", base)["shots"]}["sh_open01"], "covered")
        self.assertEqual(len(self.call("GET", base)["withdrawn_links"]), 1)

    # ---------- J4 manual revision in Resolve -> new render -> new review; J8 preservation (P5, P7)
    def test_j4_j8_revision_and_preservation(self):
        S = self.S
        A, p, b, assets = S.studio()
        self.plan(A, p)
        r1 = self.render(b, "j4_v1")["result"]["deliverable_id"]
        self.accept_flow(A, p, r1)
        f1 = self.file_of(A, p, r1)
        h1 = hashlib.sha256(f1.read_bytes()).hexdigest()
        FL.gui_clip_color("V1", 0, "Teal")  # FAKE stand-in for a manual edit in Resolve's GUI
        self.assertTrue(self.c.call("POST", f"{b}/refresh")[1]["changed"])
        r2 = self.render(b, "j4_v2")["result"]["deliverable_id"]
        st = self.call("GET", self.pb(A, p))
        R = {x["id"]: x for x in st["renders"]}
        self.assertNotEqual(R[r1]["editing_source"]["revision"], R[r2]["editing_source"]["revision"])
        self.assertEqual((R[r2]["intended"], R[r2]["review"]), (None, "not assigned"))  # R1's approval never carries to R2
        self.decide(A, p, r2, "accept", {}, 409)
        self.accept_flow(A, p, r2)
        st = self.call("GET", self.pb(A, p))
        R = {x["id"]: x for x in st["renders"]}
        self.assertEqual((R[r1]["acceptance"], R[r2]["acceptance"], st["current_output"]), ("superseded", "current", r2))
        self.assertEqual(hashlib.sha256(f1.read_bytes()).hexdigest(), h1)
        stc, hd, body = self.download(A, p, r1)
        self.assertEqual((stc, hd["X-CW-Acceptance"], hashlib.sha256(body).hexdigest()), (200, "superseded", h1))
        sup = next(x for x in R[r2]["decisions"] if x["kind"] == "accepted")["detail"]["supersedes"]
        self.assertEqual(sup, r1)
        self.assertEqual(self.call("GET", f"/api/brands/{A}/projects/{p}/office/state")["items"][-1]["states"], ["approved", "superseded"])
        with self.db() as con:  # append-only records
            for sql in ("UPDATE output_decisions SET note='x'", "DELETE FROM output_decisions",
                        "UPDATE footage_links SET note='x'", "DELETE FROM footage_links",
                        "UPDATE production_assemblies SET timeline='x'", "DELETE FROM production_assemblies",
                        f"UPDATE edit_deliverables SET bytes=1 WHERE id='{r1}'"):
                with self.assertRaises(sqlite3.DatabaseError, msg=sql):
                    con.execute(sql)

    # ---------- J5 stale approval (P5)
    def test_j5_stale_review_after_spec_change(self):
        A, p, b, _ = self.S.studio()
        pl = self.plan(A, p, length=4)
        did = self.render(b, "j5_cut")["result"]["deliverable_id"]
        self.decide(A, p, did, "assign", {"deliverable": "final_export"})
        self.decide(A, p, did, "review", {"verdict": "approved"})
        self.plan(A, p, length=6, src=pl["id"])  # the approved plan's final export changes
        self.assertEqual(self.call("GET", f"{self.pb(A, p)}/outputs/{did}")["review"], "stale")
        self.assertIn("review this render again", self.decide(A, p, did, "accept", {}, 409)["error"])
        sop = self.call("GET", f"/api/brands/{A}/projects/{p}/office/state")
        self.assertTrue(any(x["kind"] == "output_decision" and "again" in x["label"] for x in sop["pending"]))
        self.decide(A, p, did, "review", {"verdict": "approved"})
        # closeout S3 (disclosed): the 4 s render is outside the new 6 s target (tolerance 0.5 s), so it is an exception now
        self.assertEqual(self.decide(A, p, did, "accept", {}, 409)["spec_check"]["failed_requirements"], ["duration"])
        r = self.decide(A, p, did, "accept", {"confirm_spec_mismatch": True})
        self.assertEqual((r["acceptance"], r["acceptance_basis"]), ("current", "founder_exception"))
        # a planned aspect the render does not match needs explicit confirmation
        did2 = self.render(b, "j5_square", 320, 320)["result"]["deliverable_id"]
        self.decide(A, p, did2, "assign", {"deliverable": "final_export"})
        self.decide(A, p, did2, "review", {"verdict": "approved"})
        need = self.decide(A, p, did2, "accept", {}, 409)
        self.assertFalse(need["spec_check"]["aspect_matches"])
        self.assertTrue(self.decide(A, p, did2, "accept", {"confirm_spec_mismatch": True})["decisions"][-1]["detail"]["spec_mismatch_confirmed"])

    # ---------- J6 failed verification (render and stored file)
    def test_j6_failed_verification(self):
        A, p, b, _ = self.S.studio()
        n = self.S.snap(b)["length"]
        o = self.render(b, "j6_short", frames=n - 10)
        self.assertEqual(o["status"], "failed")
        st = self.call("GET", self.pb(A, p))
        self.assertEqual((st["renders"], [f["op_id"] for f in st["failed_renders"]]), ([], [o["id"]]))
        self.decide(A, p, "ed_" + "0" * 16, "assign", {"deliverable": "final_export"}, 404)
        # an accepted file altered on disk is never delivered; an approved one is never accepted
        d1 = self.render(b, "j6_a")["result"]["deliverable_id"]
        d2 = self.render(b, "j6_b")["result"]["deliverable_id"]
        self.accept_flow(A, p, d1)
        self.decide(A, p, d2, "assign", {"deliverable": "final_export"})
        self.decide(A, p, d2, "review", {"verdict": "approved"})
        for d in (d1, d2):
            f = self.file_of(A, p, d)
            os.chmod(f, 0o600)
            with open(f, "r+b") as fh:
                fh.seek(100)
                fh.write(b"\x00tampered by test\x00")
        stc, _, body = self.download(A, p, d1)
        self.assertEqual(stc, 409)
        self.assertIn(b"integrity", body)
        self.assertIn("integrity", self.decide(A, p, d2, "accept", {}, 409)["error"])
        self.decide(A, p, d2, "accept", {}, 409)
        with self.db() as con:
            k = lambda d: [x[0] for x in con.execute("SELECT kind FROM output_decisions WHERE deliverable_id=? ORDER BY id", (d,))]
            self.assertEqual(k(d1), ["assigned", "review_approved", "accepted", "integrity_failed"])
            self.assertEqual(k(d2), ["assigned", "review_approved", "integrity_failed"])

    # ---------- J7 rejected deliverable (P6)
    def test_j7_rejected_render_stays_rejected(self):
        A, p, b, _ = self.S.studio()
        d1 = self.render(b, "j7_a")["result"]["deliverable_id"]
        self.decide(A, p, d1, "assign", {"deliverable": "final_export"})
        self.decide(A, p, d1, "review", {"verdict": "changes_requested"}, 400)  # a note is required
        r = self.decide(A, p, d1, "review", {"verdict": "changes_requested", "note": "Shorter opening (test text)"})
        self.assertEqual((r["review"], r["review_note"]), ("changes requested", "Shorter opening (test text)"))
        self.decide(A, p, d1, "review", {"verdict": "approved"}, 409)
        self.decide(A, p, d1, "accept", {"confirm_spec_mismatch": True}, 409)
        sop = self.call("GET", f"/api/brands/{A}/projects/{p}/office/state")
        self.assertIn("rejected", next(i for i in sop["items"] if i["key"] == "final_approval")["states"])
        d2 = self.render(b, "j7_b")["result"]["deliverable_id"]
        self.assertEqual(self.accept_flow(A, p, d2)["acceptance"], "current")
        self.assertEqual(self.call("GET", f"{self.pb(A, p)}/outputs/{d1}")["review"], "changes requested")

    # ---------- J9 isolation and authority (P9)
    def test_j9_cross_workspace_refusal(self):
        S = self.S
        A, p, b, assets = S.studio()
        self.plan(A, p)
        did = self.render(b, "j9_cut")["result"]["deliverable_id"]
        lk = self.call("POST", f"{self.pb(A, p)}/links", {"shot_id": "sh_open01", "asset_id": assets["a"], "src_in": 0, "src_out": 9}, 201)
        B, pB, bB, assetsB = S.studio(S.B)
        for m, u, body in (("GET", f"/api/brands/{B}/projects/{p}/production", None),
                           ("GET", f"/api/brands/{B}/projects/{pB}/production/outputs/{did}", None),
                           ("POST", f"/api/brands/{B}/projects/{pB}/production/outputs/{did}/assign", {"deliverable": "final_export"}),
                           ("GET", f"/api/brands/{B}/projects/{pB}/production/outputs/{did}/download", None),
                           ("POST", f"/api/brands/{B}/projects/{pB}/production/links/{lk['id']}/withdraw", {}),
                           ("POST", f"/api/brands/{B}/projects/{p}/production/assembly", {"timeline": "x", "preview_digest": "0" * 64, "request_id": rid()})):
            self.assertEqual(self.c.call(m, u, body)[0], 404, (m, u))
        self.plan(B, pB)
        self.call("POST", f"/api/brands/{B}/projects/{pB}/production/links",  # A's asset is not imported into B's Resolve project
                  {"shot_id": "sh_open01", "asset_id": assets["a"], "src_in": 0, "src_out": 9}, 409)
        self.call("PUT", "/api/workspace-state", {"active": B, "project": p}, 404)  # P10a: never another workspace's project
        self.assertEqual(self.call("PUT", "/api/workspace-state", {"active": B, "project": pB})["active_projects"][B], pB)

    # ---------- P10b truncation is disclosed
    def test_p10b_truncation_disclosed(self):
        A, p, b, assets = self.S.studio()
        many = [shot("sh_m%04d" % i, "sc_open01", f"Shot {i} (fictional)") for i in range(25)]
        self.plan(A, p, shots=many, footage=())
        self.call("POST", f"{self.pb(A, p)}/links", {"shot_id": "sh_m0000", "asset_id": assets["a"], "src_in": 0, "src_out": 9}, 201)
        sop = self.call("GET", f"/api/brands/{A}/projects/{p}/office/state")
        foot = [m for m in sop["missing"] if m["for"] == "Footage capture"]
        self.assertEqual(len(foot), 21)
        self.assertTrue(foot[-1].get("truncated"))
        self.assertTrue(sop["truncated"])
        for i in range(51):
            self.call("POST", f"/api/brands/{A}/conversations", {"title": f"Chat {i} (fictional)", "project_id": p}, 201)
        ov = self.call("GET", f"/api/brands/{A}/projects/{p}/overview")
        self.assertEqual(ov["truncated"]["conversations"], {"total": 51, "shown": 50})
        self.assertIn("state", ov["truncated"])

    # ---------- P2/P8/P9/P12 source guards
    def test_source_guards(self):
        py = (REPO / "cw" / "production.py").read_text()
        for bad in ("subprocess", "ffmpeg", "ffprobe", "urllib", "socket", "http.client", "requests", "runtime", "read_bytes"):
            self.assertNotIn(bad, py, bad)
        js = (REPO / "cw" / "web" / "production.js").read_text()
        for bad in ("setInterval", "setTimeout", "requestAnimationFrame", "EventSource", "WebSocket"):
            self.assertNotIn(bad, js, bad)
        body = js.split("async function productionPage", 1)[1].split("const show = async", 1)[0]
        self.assertEqual(len(re.findall(r'api\("GET"', body)), 1)  # one production read per render
        srv = (REPO / "cw" / "server.py").read_text()
        dl = srv.split("def h_prod_download", 1)[1].split("\n    def ", 1)[0] + srv.split("def _send_file", 1)[1].split("\n    def ", 1)[0]
        self.assertNotIn("read_bytes", dl)
        self.assertIn("STREAM_CHUNK", dl)
        for q in re.findall(r'"SELECT[^"]*(?:"\s*"[^"]*)*"', py):
            sql = q.replace('"', "")
            self.assertTrue("LIMIT" in sql or "count(" in sql or "WHERE id=?" in sql or "deliverable_id=?" in sql
                            or "shot_id=?" in sql or "FROM edit_bindings WHERE brand_id=? AND project_id=?" in sql, sql)  # unique key


if __name__ == "__main__":
    unittest.main()
