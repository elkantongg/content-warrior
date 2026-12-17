"""W4-B corrective closeout S1–S9 (docs/W4B_ACCEPTANCE.md "Corrective closeout", criteria committed before the fix).

Written to reproduce the reviewed defects on 6404b1c before any fix (run kept in evidence/w4b_closeout/). FAKE Resolve over the
bridge as in test_w4b; some checks drive cw.production in this process against the same database (the server process owns the
HTTP side). All workspaces, plans and media are fictional/synthetic; no model is called; nothing here is evidence of Resolve's
behaviour, footage content or creative quality.
"""
import hashlib
import io
import json
import os
import sqlite3
import sys
import threading
import time
import unittest
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import approve_via_preview  # noqa: E402  F4-D.4 I5d
from w3b_fixture import F, Studio, make_clip, rid  # noqa: E402
from harness import REPO  # noqa: E402

sys.path.insert(0, str(REPO))
from cw import production as PM  # noqa: E402
from cw import store as SM  # noqa: E402
from cw.editing import Needs, digest  # noqa: E402
from cw.store import Conflict, Store  # noqa: E402

SCENES = [{"id": "sc_open01", "title": "Opening (fictional)"}]
SHOTS = [{"id": "sh_open01", "scene_id": "sc_open01", "framing": "Wide", "movement": "Static (tripod)", "subject": "Kiln (fictional)",
          "duration_s": 2, "assets": "", "notes": "", "origin": "founder"}]


class _Ed:
    """Stand-in for Editing in this process: only where verified renders live (the server process owns the bridge)."""

    def __init__(self, d, execute=None):
        self.dir, self._exec = d, execute

    def deliverable_path(self, d):
        return self.dir / d["brand_id"] / d["project_id"] / (d["id"] + ".mp4")

    def execute(self, b, p, body, authority=None):
        return self._exec(b, p, body, authority)


class W4bCloseout(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S = Studio(prefix="cw-w4bc-")
        cls.c = cls.S.c
        cls.dbp = cls.S.tmp / "data" / "cw.sqlite3"

    @classmethod
    def tearDownClass(cls):
        for k in ("FAKE_RENDER_MODE", "FAKE_RENDER_SRC"):
            os.environ.pop(k, None)
        cls.S.close()

    def setUp(self):
        F.FAULT.clear()

    # ---------- helpers
    def db(self):
        return closing(sqlite3.connect(self.dbp, isolation_level=None))

    def prod(self, execute=None):
        return PM.Production(Store(self.dbp), _Ed(self.S.tmp / "data" / "editing", execute))

    def pb(self, A, p):
        return f"/api/brands/{A}/projects/{p}/production"

    def call(self, method, url, body=None, status=200):
        st, d = self.c.call(method, url, body)
        self.assertEqual(st, status, (method, url, d))
        return d

    def plan(self, A, p, deliverables, src="new", status=200):
        pb = f"/api/brands/{A}/projects/{p}/planning/plans"
        pl = self.call("POST", pb, {"from": src}, 201)
        ct = pl["content"]
        ct["script"]["scenes"] = [dict(s, voiceover="", on_screen_text="", visual="", duration_s=None, origin="founder") for s in SCENES]
        ct["shot_list"]["shots"] = [dict(s) for s in SHOTS]
        st, d = self.c.call("PUT", f"{pb}/{pl['id']}", {"revision": pl["revision"], "content": ct, "deliverables": deliverables})
        self.assertEqual(st, status, d)
        if st != 200:
            return d
        st, d = approve_via_preview(self.c.call, f"{pb}/{d['id']}/approve", {"revision": d["revision"]})
        self.assertEqual(st, 200, d)
        return d

    def render(self, b, name, w=640, hgt=360):
        src = self.S.tmp / f"{name}_{w}x{hgt}.mp4"
        if not src.exists():
            make_clip(src, frames=self.S.snap(b)["length"], size=f"{w}x{hgt}")
        os.environ["FAKE_RENDER_MODE"], os.environ["FAKE_RENDER_SRC"] = "complete", str(src)
        st, o = self.S.op(b, "render", {"output_name": name, "width": w, "height": hgt, "max_seconds": 60})
        self.assertEqual(st, 202, o)
        o = self.S.wait_op(b, o["id"])
        self.assertEqual(o["status"], "done", o)
        return o["result"]["deliverable_id"]

    def decide(self, A, p, did, action, body=None, status=200):
        return self.call("POST", f"{self.pb(A, p)}/outputs/{did}/{action}", body if body is not None else {}, status)

    def approve(self, A, p, did, key="final_export", **kw):
        self.decide(A, p, did, "assign", dict({"deliverable": key}, **kw))
        return self.decide(A, p, did, "review", {"verdict": "approved"})

    def kinds(self, did):
        with self.db() as con:
            return [x[0] for x in con.execute("SELECT kind FROM output_decisions WHERE deliverable_id=? ORDER BY id", (did,))]

    def file_of(self, A, p, did):
        return self.S.tmp / "data" / "editing" / A / p / f"{did}.mp4"

    def serve(self, prd, A, p, did, between=None, write=None):
        """Prepare a delivery in this process, run `between` (a change made after verification), then stream it. On the
        6404b1c API the caller streamed the path, so the bytes read after `between` are what a client would have received."""
        out = prd.prepare_delivery(A, p, did)
        if between:
            between()
        if "path" in out:  # 6404b1c: path-based; the server re-opened the path after the check
            return {"outcome": "completed", "bytes": Path(out["path"]).read_bytes()}
        buf = io.BytesIO()
        res = prd.stream_delivery(A, p, did, out, write or buf.write, lambda: None)
        return dict(res, bytes=buf.getvalue())

    # ---------- S1 formats in the plan catalogue
    def test_s1_plan_formats(self):
        A = self.S.A
        self.plan(A, self.S.project(A), [{"key": "final_vertical", "aspect": "16:9"}], status=400)  # a format's aspect is its own
        p = self.S.project(A)
        pl = self.plan(A, p, [{"key": "final_vertical", "target_length_s": 4}])     # one format only: valid
        self.assertEqual([(d["key"], d["aspect"]) for d in pl["deliverables"]], [("final_vertical", "9:16")])
        pl = self.plan(A, p, [{"key": "final_landscape", "target_length_s": 4}, {"key": "final_vertical", "target_length_s": 4}], src=pl["id"])
        self.assertEqual([d["key"] for d in pl["deliverables"]], ["final_landscape", "final_vertical"])
        st = self.call("GET", self.pb(A, p))
        spec = {d["key"]: d for d in st["deliverables"]}
        self.assertEqual((spec["final_landscape"]["spec"]["width"], spec["final_landscape"]["spec"]["height"]), (1920, 1080))
        self.assertEqual((spec["final_vertical"]["spec"]["width"], spec["final_vertical"]["spec"]["height"]), (1080, 1920))
        self.assertFalse(spec["final_export"]["planned"])

    # ---------- S3 resolution and duration (defect 1)
    def test_s3_duration_outside_tolerance_is_not_compliant(self):
        A, p, b, _ = self.S.studio()
        self.plan(A, p, [{"key": "final_export", "aspect": "16:9", "target_length_s": 10}])  # the render is 4 s: right aspect only
        did = self.render(b, "s3_dur")
        self.approve(A, p, did)
        need = self.decide(A, p, did, "accept", {}, 409)
        chk = need["spec_check"]
        self.assertEqual((chk["compliance"], chk["requirements"]["duration"]["result"], chk["requirements"]["aspect"]["result"]),
                         ("non_compliant", "fail", "pass"))
        self.assertEqual(chk["requirements"]["resolution"]["result"], "not declared")  # never inferred for final_export
        r = self.decide(A, p, did, "accept", {"confirm_spec_mismatch": True})
        acc = next(x for x in r["decisions"] if x["kind"] == "accepted")["detail"]
        self.assertEqual((acc["compliance"], acc["failed_requirements"]), ("founder_exception", ["duration"]))

    def test_s3_resolution_checked_not_only_aspect(self):
        A, p, b, _ = self.S.studio()
        self.plan(A, p, [{"key": "final_landscape", "target_length_s": 4}])
        did = self.render(b, "s3_res")  # 640x360: 16:9 but not 1920x1080
        self.approve(A, p, did, "final_landscape")
        chk = self.decide(A, p, did, "accept", {}, 409)["spec_check"]
        self.assertEqual((chk["compliance"], chk["requirements"]["resolution"]["result"], chk["requirements"]["aspect"]["result"]),
                         ("non_compliant", "fail", "pass"))
        good = self.render(b, "s3_full", 1920, 1080)
        self.approve(A, p, good, "final_landscape")
        r = self.decide(A, p, good, "accept")
        self.assertEqual(next(x for x in r["decisions"] if x["kind"] == "accepted")["detail"]["compliance"], "compliant")

    # ---------- S4 S5 independent formats (defect 4)
    def test_s5_formats_have_independent_histories(self):
        A, p, b, _ = self.S.studio()
        pl = self.plan(A, p, [{"key": "final_landscape", "target_length_s": 4}, {"key": "final_vertical", "target_length_s": 4}])
        L = self.render(b, "s5_land", 1920, 1080)
        V = self.render(b, "s5_vert", 1080, 1920)
        self.approve(A, p, L, "final_landscape")
        a = self.decide(A, p, V, "assign", {"deliverable": "final_vertical", "framing": "fit_letterbox"})
        self.assertEqual(a["framing"]["declared"], "fit_letterbox")
        self.assertIn("founder-declared", a["framing"]["label"].lower())
        self.decide(A, p, V, "review", {"verdict": "approved"})
        self.decide(A, p, V, "assign", {"deliverable": "final_landscape"}, 409)  # one deliverable per render
        # a landscape specification change makes only landscape reviews stale
        self.plan(A, p, [{"key": "final_landscape", "target_length_s": 4, "notes": "End card added (test text)"},
                         {"key": "final_vertical", "target_length_s": 4}], src=pl["id"])
        R = lambda d: self.call("GET", f"{self.pb(A, p)}/outputs/{d}")
        self.assertEqual((R(L)["review"], R(V)["review"]), ("stale", "approved"))
        self.decide(A, p, L, "review", {"verdict": "approved"})
        self.decide(A, p, L, "accept")
        self.decide(A, p, V, "accept")
        st = self.call("GET", self.pb(A, p))
        self.assertEqual(st["current_outputs"], {"final_landscape": L, "final_vertical": V})  # accepting V did not supersede L
        acc = next(x for x in R(V)["decisions"] if x["kind"] == "accepted")["detail"]
        self.assertIsNone(acc["supersedes"])
        # a rejection of a landscape render leaves the vertical history alone; a second landscape acceptance supersedes L only
        L2 = self.render(b, "s5_land2", 1920, 1080)
        self.decide(A, p, L2, "assign", {"deliverable": "final_landscape"})
        self.decide(A, p, L2, "review", {"verdict": "changes_requested", "note": "Tighter opening (test text)"})
        self.assertEqual((R(V)["review"], R(V)["acceptance"]), ("approved", "current"))
        L3 = self.render(b, "s5_land3", 1920, 1080)
        self.approve(A, p, L3, "final_landscape")
        self.decide(A, p, L3, "accept")
        st = self.call("GET", self.pb(A, p))
        self.assertEqual(st["current_outputs"], {"final_landscape": L3, "final_vertical": V})
        self.assertEqual((R(L)["acceptance"], R(V)["acceptance"]), ("superseded", "current"))
        blob = json.dumps(st).lower()
        for claim in ("automatically reframed", "reframing detected", "cw reframed"):
            self.assertNotIn(claim, blob)

    # ---------- S6 S7 delivery states and the verified handle (defects 2, 3)
    def accepted(self, name):
        A, p, b, _ = self.S.studio()
        did = self.render(b, name)
        self.approve(A, p, did)
        self.decide(A, p, did, "accept")
        return A, p, did

    def test_s6_nothing_recorded_as_delivered_before_transfer(self):
        A, p, did = self.accepted("s6_a")
        prd = self.prod()
        out = prd.prepare_delivery(A, p, did)
        self.assertNotIn("delivered", self.kinds(did))  # 6404b1c: recorded before a byte was sent
        self.assertEqual(self.kinds(did)[-1], "download_started")
        res = prd.stream_delivery(A, p, did, out, io.BytesIO().write, lambda: None)
        self.assertEqual((res["outcome"], self.kinds(did)[-1]), ("completed", "download_completed"))
        st = self.call("GET", f"{self.pb(A, p)}/outputs/{did}")
        self.assertEqual((st["delivery"]["completed"], st["delivery"]["started"]), (1, 1))
        self.assertIn("client receipt not confirmed", st["delivery"]["label"])
        self.assertNotIn("received", json.dumps(st["delivery"]).replace("receipt not confirmed", ""))

        def broken(chunk, n=[0]):
            n[0] += 1
            if n[0] > 1:
                raise BrokenPipeError("client went away (test)")
        out = prd.prepare_delivery(A, p, did)
        res = prd.stream_delivery(A, p, did, out, broken, lambda: None)
        self.assertEqual(res["outcome"], "interrupted")
        self.assertEqual(self.kinds(did)[-2:], ["download_started", "download_interrupted"])
        # a start whose outcome was never recorded (server stopped) is settled at startup, never reported as completed
        out = prd.prepare_delivery(A, p, did)
        out["fh"].close()
        PM._ACTIVE.discard(out["start_id"])  # the process that started it is gone (a stop between the start and the outcome)
        self.assertEqual(self.call("GET", f"{self.pb(A, p)}/outputs/{did}")["delivery"]["outcome_not_recorded"], 1)
        self.assertEqual(prd.recover(), 1)
        self.assertEqual(self.kinds(did)[-1], "download_interrupted")
        # over HTTP: one start and one completion, each its own record
        st, hd, body = self.c.raw("GET", f"{self.pb(A, p)}/outputs/{did}/download")
        self.assertEqual(st, 200)
        for _ in range(50):  # the completion is written after the last byte; bounded wait in the test only
            if self.kinds(did)[-1] == "download_completed":
                break
            time.sleep(0.05)
        self.assertEqual(self.kinds(did)[-2:], ["download_started", "download_completed"])

    def test_s7_substituted_path_after_verification_is_not_served(self):
        A, p, did = self.accepted("s7_a")
        f = self.file_of(A, p, did)
        good = f.read_bytes()
        other = self.S.tmp / "s7_other.mp4"
        other.write_bytes(b"\x00" * len(good))

        def swap():
            os.replace(other, f)  # same size, different bytes, swapped in after the integrity check
        got = self.serve(self.prod(), A, p, did, swap)
        self.assertEqual(hashlib.sha256(got["bytes"]).hexdigest(), hashlib.sha256(good).hexdigest())

    def test_s7_in_place_change_during_transfer_withholds_the_end(self):
        A, p, did = self.accepted("s7_b")
        f = self.file_of(A, p, did)
        size = f.stat().st_size

        def tamper():
            os.chmod(f, 0o600)
            with open(f, "r+b") as fh:
                fh.seek(size // 2)
                fh.write(b"\x00tampered by test\x00")
        got = self.serve(self.prod(), A, p, did, tamper)
        self.assertEqual(got["outcome"], "interrupted")
        self.assertLess(len(got["bytes"]), size)  # the final chunk is withheld: the client never has a complete file
        self.assertEqual(self.kinds(did)[-2:], ["download_interrupted", "integrity_failed"])

    def test_s7_size_mismatch_refused_before_hashing(self):
        A, p, did = self.accepted("s7_c")
        f = self.file_of(A, p, did)
        os.chmod(f, 0o600)
        with open(f, "ab") as fh:
            fh.write(b"\x00")
        calls = []
        orig = getattr(PM, "sha256_handle", None) or PM.sha256_file
        name = "sha256_handle" if hasattr(PM, "sha256_handle") else "sha256_file"
        setattr(PM, name, lambda x: calls.append(1) or orig(x))
        try:
            with self.assertRaises(Conflict):
                self.prod().prepare_delivery(A, p, did)
        finally:
            setattr(PM, name, orig)
        self.assertEqual((calls, self.kinds(did)[-1]), ([], "integrity_failed"))

    # ---------- S8 no hashing under the write lock (defect 5)
    def test_s8_accept_hashes_outside_the_write_transaction(self):
        A, p, b, _ = self.S.studio()
        did = self.render(b, "s8_a")
        self.approve(A, p, did)
        name = "sha256_handle" if hasattr(PM, "sha256_handle") else "sha256_file"
        orig, gate, inside = getattr(PM, name), threading.Event(), threading.Event()

        def slow(x):
            inside.set()
            gate.wait(10)
            return orig(x)
        setattr(PM, name, slow)
        err = []
        t = threading.Thread(target=lambda: err.append(self._try(lambda: self.prod().accept(A, p, did, {}))))
        try:
            t.start()
            self.assertTrue(inside.wait(10))
            con = sqlite3.connect(self.dbp, timeout=1, isolation_level=None)
            try:
                con.execute("BEGIN IMMEDIATE")  # another decision can take the write lock while a hash is running
                con.execute("ROLLBACK")
                blocked = False
            except sqlite3.OperationalError:
                blocked = True
            finally:
                con.close()
        finally:
            gate.set()
            t.join(20)
            setattr(PM, name, orig)
        self.assertFalse(blocked, "the write lock was held for the whole hash")
        self.assertEqual(err, [None])
        self.assertEqual(self.kinds(did)[-1], "accepted")

    @staticmethod
    def _try(fn):
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            return repr(e)
        return None

    # ---------- S9 concurrency and recovery (defect 5)
    def test_s9_concurrent_accepts_leave_one_current(self):
        A, p, b, _ = self.S.studio()
        r1, r2 = self.render(b, "s9_a"), self.render(b, "s9_b")
        for d in (r1, r2):
            self.approve(A, p, d)
        res = {}
        ts = [threading.Thread(target=lambda d=d: res.__setitem__(d, self.c.call("POST", f"{self.pb(A, p)}/outputs/{d}/accept", {})[0]))
              for d in (r1, r2, r1)]
        for t in ts:
            t.start()
        for t in ts:
            t.join(30)
        with self.db() as con:
            acc = [(r[0], json.loads(r[1])["supersedes"]) for r in con.execute(
                "SELECT deliverable_id, detail FROM output_decisions WHERE project_id=? AND kind='accepted' ORDER BY id", (p,))]
        self.assertEqual(sorted(a for a, _ in acc), sorted([r1, r2]))  # one acceptance per render, never two
        self.assertEqual(acc[1][1], acc[0][0])  # the later supersedes the earlier
        st = self.call("GET", self.pb(A, p))
        self.assertEqual(sum(r["acceptance"] == "current" for r in st["renders"]), 1)

    def test_s9_assembly_digest_rechecked_under_the_bridge_lock(self):
        A, p, b, assets = self.S.studio()
        self.plan(A, p, [{"key": "final_export"}])
        lk = self.call("POST", f"{self.pb(A, p)}/links", {"shot_id": "sh_open01", "asset_id": assets["a"], "src_in": 0, "src_out": 40}, 201)
        pv = self.call("GET", f"{self.pb(A, p)}/assembly")
        sent = []

        def execute(b_, p_, body, authority):
            # a link is withdrawn after the digest check, while the request waits for the bridge lock
            self.call("POST", f"{self.pb(A, p)}/links/{lk['id']}/withdraw", {"reason": "test"})
            if authority is None:
                sent.append(body)
                return {"status": "failed", "id": "x"}
            authority()
            sent.append(body)
        with self.assertRaises(Needs):
            self.prod(execute).assemble(A, p, {"timeline": "asm-s9", "preview_digest": pv["digest"], "request_id": rid()})
        self.assertEqual(sent, [])

    def test_s9_assembly_record_recovered_on_replay(self):
        A, p, b, assets = self.S.studio()
        self.plan(A, p, [{"key": "final_export"}])
        self.call("POST", f"{self.pb(A, p)}/links", {"shot_id": "sh_open01", "asset_id": assets["a"], "src_in": 0, "src_out": 40}, 201)
        pv = self.call("GET", f"{self.pb(A, p)}/assembly")
        req = rid()
        # the build_timeline op completed but the process stopped before the assembly record was written
        st, op = self.S.op(b, "build_timeline", {"timeline": "asm-r", "segments": [
            {k: s[k] for k in ("asset_id", "src_in", "src_out")} for s in pv["segments"]]}, request_id=req)
        self.assertEqual((st, op["status"]), (200, "done"))
        body = {"timeline": "asm-r", "preview_digest": pv["digest"], "request_id": req}
        r1 = self.call("POST", f"{self.pb(A, p)}/assembly", body)
        self.assertIsNotNone(r1["assembly"])
        self.assertEqual(r1["assembly"]["op_id"], op["id"])
        r2 = self.call("POST", f"{self.pb(A, p)}/assembly", body)
        self.assertEqual(r2["assembly"]["id"], r1["assembly"]["id"])
        with self.db() as con:
            self.assertEqual(con.execute("SELECT count(*) FROM production_assemblies WHERE op_id=?", (op["id"],)).fetchone()[0], 1)


class W4bMigration(unittest.TestCase):
    """S2: a v13 database migrates to v14 with every output decision preserved and derived states unchanged."""

    def test_s2_v13_records_preserved(self):
        import tempfile
        d = Path(tempfile.mkdtemp(prefix="cw-w4bm-"))
        try:
            path = d / "cw.sqlite3"
            con = sqlite3.connect(path, isolation_level=None)
            V9 = SM.MIGRATION_V9 + SM.MIGRATION_V10 + SM.MIGRATION_V11 + SM.MIGRATION_V12 + SM.MIGRATION_V13
            con.executescript("BEGIN;" + SM.SCHEMA + SM.MIGRATION_V2 + SM.MIGRATION_V3 + SM.MIGRATION_V4 + SM.MIGRATION_V5 + SM.MIGRATION_V6
                              + SM.MIGRATION_V7 + SM.MIGRATION_V8 + V9 + "PRAGMA user_version=13; COMMIT;")
            legacy = {"aspect": "16:9", "target_length_s": 4, "notes": ""}  # the v13 final_export spec shape
            dg = digest(legacy)
            rows = [(i + 1, "br_" + "1" * 16, "pr_" + "1" * 16, "ed_" + "1" * 16, "final_export", k, dg, "", json.dumps(det), "founder",
                     "2026-12-09T00:00:0%d.000+00:00" % i)
                    for i, (k, det) in enumerate([("assigned", {"spec": legacy}), ("review_approved", {}), ("accepted", {"supersedes": None}),
                                                  ("delivered", {"method": "local download", "acceptance": "current"})])]
            B, P, E, T = "br_" + "1" * 16, "pr_" + "1" * 16, "ed_" + "1" * 16, "2026-12-09T00:00:00.000+00:00"
            con.execute("INSERT INTO brands (id, name, created_at, updated_at) VALUES (?,?,?,?)", (B, "Legacy (fictional)", T, T))
            con.execute("INSERT INTO projects (id, brand_id, name, status, created_at, updated_at) VALUES (?,?,?,?,?,?)",
                        (P, B, "Legacy film (fictional)", "active", T, T))
            con.execute("INSERT INTO edit_deliverables (id, binding_id, brand_id, project_id, op_id, timeline, revision, file_name, bytes,"
                        " sha256, verification, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                        (E, "eb_" + "1" * 16, B, P, "eo_1", "main", "1", "x.mp4", 1, "0" * 64, "{}", T))  # parents of the decisions only
            con.executemany("INSERT INTO output_decisions VALUES (?,?,?,?,?,?,?,?,?,?,?)", rows)
            con.close()
            if SM.SCHEMA_VERSION == 13:
                self.fail("no v14 migration: a format-scoped deliverable key and delivery outcomes cannot be recorded")
            Store(path)
            con = sqlite3.connect(path, isolation_level=None)
            con.row_factory = sqlite3.Row
            self.assertEqual(con.execute("PRAGMA user_version").fetchone()[0], SM.SCHEMA_VERSION)
            self.assertEqual([tuple(r) for r in con.execute("SELECT * FROM output_decisions ORDER BY id")], rows)
            for sql in ("UPDATE output_decisions SET note='x'", "DELETE FROM output_decisions"):
                with self.assertRaises(sqlite3.DatabaseError):
                    con.execute(sql)
            with self.assertRaises(sqlite3.DatabaseError):  # new 'delivered' rows are refused
                con.execute("INSERT INTO output_decisions (brand_id, project_id, deliverable_id, deliverable_key, kind, spec_digest, created_at)"
                            " VALUES ('b','p','e','final_export','delivered','x','t')")
            dd = {"id": "ed_" + "1" * 16, "file_name": "x.mp4", "bytes": 1, "sha256": "0" * 64, "created_at": "t", "timeline": "main",
                  "revision": 1, "op_id": "eo_1", "verification": "{}", "task_id": None}
            st = PM.Production(None)._derive(con, "br_" + "1" * 16, "pr_" + "1" * 16, dd,
                                             {"final_export": {"digest": dg, "spec": legacy}})
            self.assertEqual((st["intended"], st["review"], st["acceptance"]), ("final_export", "approved", "current"))
            self.assertEqual((st["delivery"]["completed"], st["delivery"]["legacy_started"]), (0, 1))
            self.assertIn("v13", st["delivery"]["label"])
            con.close()
        finally:
            import shutil
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
