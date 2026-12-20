"""CW-PARALLEL-REFERENCE-MEASUREMENT-PROVENANCE-01 (RM1-RM10). AUTHORED, NOT RUN (source-only package; no admission).

Real W1-B server, headless Chrome over CDP (tests/cdp.py). Brands are FICTIONAL; media is SYNTHETIC (exp 005 fixture
t1_cuts_25.mp4). Rows marked STORE FIXTURE are inserted directly into this test's throwaway database to fix job lifecycle
states deterministically; no worker runs for them and no media is analysed for them. Pure-model cases use SYNTHETIC
objects in the page, labelled as such. Run only after a separately admitted verification.
"""
import json
import shutil
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import CHROME, Client, Server  # noqa: E402
from test_w1b import T1, Base  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402

API_COUNT = """performance.getEntriesByType('resource').filter(e => e.name.includes('/api/') && !e.name.includes('/wait?')).length"""


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class ReferenceMeasurementProvenance(unittest.TestCase, Base):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="cw-rm-ui-")
        cls.server = Server(cls.tmp)
        cls.c = c = Client(cls.server)
        c.login()
        cls.A = c.call("POST", "/api/brands", {"name": "Halden Ceramics (fictional)"})[1]["id"]
        cls.B = c.call("POST", "/api/brands", {"name": "Northbound Cycle Co. (fictional)"})[1]["id"]
        cls.pA = c.call("POST", f"/api/brands/{cls.A}/projects", {"name": "Spring launch reel (fictional)"})[1]["id"]
        cls.pB = c.call("POST", f"/api/brands/{cls.B}/projects", {"name": "Winter campaign (fictional)"})[1]["id"]
        st, r = cls.upload(c, cls.A, cls.pA, T1)
        assert st == 201, r
        cls.aA, cls.jA1 = r["asset"]["id"], r["job"]["id"]
        assert cls.wait_job(c, cls.A, cls.pA, cls.jA1)["state"] == "completed"
        st, r = cls.upload(c, cls.B, cls.pB, T1)
        assert st == 201, r
        cls.aB, cls.jB1 = r["asset"]["id"], r["job"]["id"]
        assert cls.wait_job(c, cls.B, cls.pB, cls.jB1)["state"] == "completed"
        cls.br = Browser()
        cls.br.navigate(new_link(cls.tmp))
        cls.br.wait("document.querySelector('#nav a[data-cap=references]')")

    @classmethod
    def tearDownClass(cls):
        cls.br.close()
        cls.server.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    # ---------- helpers ----------
    def insert_job(self, jid, b, p, a, state, created, **kw):
        """STORE FIXTURE: a synthetic job row in this test's throwaway database (no worker, no media)."""
        db = sqlite3.connect(Path(self.tmp) / "cw.sqlite3")
        try:
            with db:
                db.execute("INSERT INTO jobs (id, brand_id, project_id, asset_id, state, stages_done, stage, error, cancel_requested,"
                           " params, analysis_version, resources, created_at, started_at, finished_at)"
                           " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                           (jid, b, p, a, state, json.dumps(kw.get("stages_done", [])), kw.get("stage"), kw.get("error"),
                            kw.get("cancel_requested", 0), "{}", kw.get("analysis_version"),
                            json.dumps(kw["resources"]) if kw.get("resources") is not None else None,
                            created, kw.get("started_at"), kw.get("finished_at")))
        finally:
            db.close()

    def sql(self, q, args=()):
        db = sqlite3.connect(Path(self.tmp) / "cw.sqlite3")
        try:
            with db:
                db.execute(q, args)
        finally:
            db.close()

    def asset_hash(self, b, p, a):
        return f"#/brand/{b}/project/{p}/asset/{a}"

    def go(self, hash_):
        self.br.navigate(f"{self.server.origin}/{hash_}")
        self.br.wait_route(hash_)
        self.br.wait("document.querySelector('[data-testid=measurement-provenance]')")

    def view(self, b, p, a):
        st, v = self.c.call("GET", f"/api/brands/{b}/projects/{p}/assets/{a}")
        self.assertEqual(st, 200)
        return v

    def rows(self):
        return self.br.eval("[...document.querySelectorAll('[data-testid=mp-history] [data-mp-job]')].map(li => li.dataset.mpJob)")

    def history_text(self):
        return self.br.eval("document.querySelector('[data-testid=measurement-provenance]').textContent")

    def open_history(self):
        self.assertFalse(self.br.eval("document.querySelector('[data-testid=mp-history]').open"))
        self.br.click("[data-testid=mp-history] > summary")
        self.br.wait("document.querySelector('[data-testid=mp-history]').open === true")

    # ---------- RM1/RM2/RM4/RM5/RM6/RM8/RM9: later failed and cancelled attempts keep the earlier evidence ----------
    def test_a_earlier_completed_shown_with_later_failed_and_cancelled(self):
        A, pA, aA = self.A, self.pA, self.aA
        fail_id, canc_id = "jb_" + "a1" * 8, "jb_" + "b2" * 8
        self.insert_job(fail_id, A, pA, aA, "failed", "2099-01-01T00:00:01.000+00:00", stages_done=["probe", "frame_timestamps"],
                        error="analysis worker exited 1: Traceback /private/var/secret/cw/work/x.py line 9",
                        started_at="2099-01-01T00:00:02.000+00:00", finished_at="2099-01-01T00:00:03.000+00:00",
                        resources={"wall_s": 0, "worker_pid": 4242424, "worker_returncode": 1, "worker_cpu_user_s": -1,
                                   "worker_cpu_sys_s": 0.25})
        self.insert_job(canc_id, A, pA, aA, "cancelled", "2099-01-01T00:00:04.000+00:00", cancel_requested=1,
                        error="cancelled by the founder before it started", finished_at="2099-01-01T00:00:05.000+00:00")
        v = self.view(A, pA, aA)
        self.assertEqual([j["id"] for j in v["jobs"]], [canc_id, fail_id, self.jA1])  # actual server order (prerequisite)
        self.assertEqual(v["analysis"]["job_id"], self.jA1)
        self.go(self.asset_hash(A, pA, aA))
        br = self.br
        self.assertEqual(br.eval("document.querySelector('[data-testid=mp-shown]').dataset.mpAssoc"), "verified")
        self.assertEqual(br.eval("document.querySelector('[data-testid=mp-shown]').dataset.jobId"), self.jA1)
        self.assertEqual(br.eval("document.querySelector('[data-testid=mp-latest]').dataset.jobId"), canc_id)
        self.assertTrue(br.eval("!!document.querySelector('[data-testid=mp-earlier]')"))
        # RM9: evidence still drawn from the completed job; latest-job panel and actions as before.
        self.assertTrue(br.eval(f"[...document.querySelectorAll('.shot-card img')].every(i => i.src.includes('/jobs/{self.jA1}/frames/'))"))
        self.assertEqual(br.eval("document.querySelector('[data-testid=job]').dataset.jobState"), "cancelled")
        self.assertTrue(br.eval("!!document.querySelector('#job-rerun') && !document.querySelector('#job-cancel')"))
        before = br.eval(API_COUNT)
        self.open_history()
        self.assertEqual(self.rows(), [canc_id, fail_id, self.jA1])
        self.assertIn("3 returned by the server", br.eval("document.querySelector('[data-testid=mp-history] > summary').textContent"))
        marks = br.eval("Object.fromEntries([...document.querySelectorAll('[data-mp-job]')].map(li => [li.dataset.mpJob, "
                        "[...li.querySelectorAll('[data-mp-mark]')].map(m => m.dataset.mpMark)]))")
        self.assertEqual(marks, {canc_id: ["latest"], fail_id: [], self.jA1: ["shown"]})
        q = lambda jid, sel: br.eval(f"(e => e && e.textContent)(document.querySelector('[data-mp-job={jid}] {sel}'))")  # noqa: E731
        self.assertEqual(q(fail_id, "[data-mp-reason]"), "Reason: analysis worker exited 1 (details not shown here)")
        self.assertEqual(q(canc_id, "[data-mp-reason]"), "Reason: cancelled by the founder before it started")
        self.assertEqual(q(canc_id, "[data-mp-cancel]"), "Cancel was requested; the job is cancelled.")
        self.assertIsNone(q(fail_id, "[data-mp-cancel]"))
        self.assertEqual(q(fail_id, "[data-mp-key=wall_s]"), "0 s")  # legitimate zero
        self.assertEqual(q(fail_id, "[data-mp-key=worker_cpu_user_s]"), "not usable")
        self.assertEqual(q(fail_id, "[data-mp-key=worker_cpu_sys_s]"), "0.25 s")
        self.assertEqual(q(fail_id, "[data-mp-key=bytes_written]"), "not recorded")
        self.assertEqual(br.eval(f"document.querySelector('[data-mp-job={canc_id}] [data-mp-res]').dataset.mpRes"), "none")
        done = v["jobs"][2]
        self.assertEqual(q(self.jA1, "[data-mp-version]"), f"Engine {done['analysis_version']}")
        self.assertEqual(q(self.jA1, "[data-mp-key=bytes_written]"), f"{done['resources']['bytes_written']} bytes")
        text = self.history_text()
        for leaked in ("/private", "Traceback", "4242424", "worker_returncode"):
            self.assertNotIn(leaked, text)
        self.assertEqual(br.eval("document.querySelector('[data-testid=measurement-provenance]').querySelectorAll("
                                 "'button, input, select, textarea, a, img, video, audio').length"), 0)
        self.br.click("[data-testid=mp-history] > summary")
        self.br.wait("document.querySelector('[data-testid=mp-history]').open === false")
        self.assertEqual(br.eval(API_COUNT), before)  # RM8: opening/closing sends nothing
        self.assertEqual(self.rows(), [canc_id, fail_id, self.jA1])

    # ---------- RM2/RM4: processing latest attempt with cancel requested (store fixture), then cleared ----------
    def test_b_processing_latest_attempt(self):
        A, pA, aA = self.A, self.pA, self.aA
        pid = "jb_" + "c3" * 8
        self.insert_job(pid, A, pA, aA, "processing", "2099-01-01T00:00:06.000+00:00", stages_done=["probe", "frame_timestamps",
                        "decode_measure", "detect_shots", "extract_frames"], stage="audio", cancel_requested=1,
                        started_at="2099-01-01T00:00:07.000+00:00")
        try:
            self.assertEqual(self.view(A, pA, aA)["jobs"][0]["id"], pid)
            self.go(self.asset_hash(A, pA, aA))
            br = self.br
            self.assertEqual(br.eval("document.querySelector('[data-testid=mp-shown]').dataset.jobId"), self.jA1)
            self.assertEqual(br.eval("document.querySelector('[data-testid=mp-latest]').dataset.jobId"), pid)
            self.assertIn("not a live or newer result", br.eval("document.querySelector('[data-testid=mp-earlier]').textContent"))
            self.open_history()
            row = br.eval(f"document.querySelector('[data-mp-job={pid}]').textContent")
            self.assertIn("5 of 7 stages done · now: Measure audio", row)
            self.assertIn("finished not recorded", row)
            self.assertIn("Cancel was requested; the job is not recorded as cancelled.", row)
            self.assertEqual(br.eval(f"document.querySelector('[data-mp-job={pid}]').dataset.mpState"), "processing")
        finally:
            # STORE FIXTURE cleanup: the row ends failed (the existing long poll may re-render; counted separately).
            self.sql("UPDATE jobs SET state='failed', error='application stopping', finished_at=? WHERE id=?",
                     ("2099-01-01T00:00:08.000+00:00", pid))

    # ---------- RM1/RM9: a later real completed measurement supplies its own evidence ----------
    def test_c_later_completed_job_uses_own_evidence(self):
        A, pA, aA = self.A, self.pA, self.aA
        st, j = self.c.call("POST", f"/api/brands/{A}/projects/{pA}/assets/{aA}/analyse", {})
        self.assertEqual(st, 201)
        self.assertEqual(self.wait_job(self.c, A, pA, j["id"])["state"], "completed")
        v = self.view(A, pA, aA)
        # Store-fixture rows were dated 2099, so the real new job is not first in server order; the server still shows
        # the first completed job in that order. Assert exactly what the server returned rather than assuming.
        first_done = next(x for x in v["jobs"] if x["state"] == "completed")
        self.assertEqual(v["analysis"]["job_id"], first_done["id"])
        self.go(self.asset_hash(A, pA, aA))
        br = self.br
        self.assertEqual(br.eval("document.querySelector('[data-testid=mp-shown]').dataset.jobId"), first_done["id"])
        self.assertTrue(br.eval(f"[...document.querySelectorAll('.shot-card img')].every(i => i.src.includes('/jobs/{first_done['id']}/frames/'))"))
        self.open_history()
        self.assertEqual(self.rows(), [x["id"] for x in v["jobs"]])
        self.assertIn(j["id"], self.rows())

    # ---------- RM8: workspace/project switch carries no prior rows ----------
    def test_d_workspace_switch_no_prior_rows(self):
        self.go(self.asset_hash(self.A, self.pA, self.aA))
        a_ids = self.br.eval("[...document.querySelectorAll('[data-mp-job]')].map(li => li.dataset.mpJob)")
        vb = self.view(self.B, self.pB, self.aB)
        self.go(self.asset_hash(self.B, self.pB, self.aB))
        self.assertEqual(self.br.eval("document.body.dataset.workspace"), self.B)
        self.assertEqual(self.rows(), [x["id"] for x in vb["jobs"]])
        self.assertEqual(self.rows(), [self.jB1])
        self.assertEqual(self.br.eval("document.querySelector('[data-testid=mp-shown]').dataset.jobId"), self.jB1)
        text = self.history_text()
        for jid in a_ids:
            self.assertNotIn(jid, text)

    # ---------- RM1/RM3/RM5/RM7: pure model and rendering on SYNTHETIC objects (no request) ----------
    def test_e_synthetic_model_cases(self):
        self.go(self.asset_hash(self.A, self.pA, self.aA))
        br = self.br
        b, p, a = "br_" + "1" * 16, "pr_" + "2" * 16, "as_" + "3" * 16
        J = lambda i, st, **kw: {"id": "jb_" + i * 16, "brand_id": b, "project_id": p, "asset_id": a, "state": st,  # noqa: E731
                                 "stages_done": [], "created_at": "2026-01-01T00:00:00.000+00:00", **kw}
        cases = {
            "no_jobs": ({"jobs": [], "analysis": None}, "no-jobs", True),
            "none_completed": ({"jobs": [J("a", "failed"), J("b", "cancelled")], "analysis": None}, "none-completed", True),
            "completed_but_null": ({"jobs": [J("a", "completed")], "analysis": None}, "inconsistent", True),
            "mismatched_id": ({"jobs": [J("a", "completed")], "analysis": {"job_id": "jb_" + "f" * 16}}, "inconsistent", True),
            "not_first_completed": ({"jobs": [J("a", "completed"), J("b", "completed")], "analysis": {"job_id": "jb_" + "b" * 16}}, "inconsistent", True),
            "shown_not_completed": ({"jobs": [J("a", "failed")], "analysis": {"job_id": "jb_" + "a" * 16}}, "inconsistent", True),
            "missing_analysis_key": ({"jobs": [J("a", "completed")]}, "inconsistent", True),
            "duplicate_ids": ({"jobs": [J("a", "completed"), J("a", "failed")], "analysis": {"job_id": "jb_" + "a" * 16}}, "unavailable", False),
            "other_scope": ({"jobs": [dict(J("a", "completed"), brand_id="br_" + "9" * 16)], "analysis": {"job_id": "jb_" + "a" * 16}}, "unavailable", False),
            "bad_id": ({"jobs": [J("a", "completed", id="jb_XYZ")], "analysis": None}, "unavailable", False),
            "jobs_not_array": ({"jobs": {"0": J("a", "completed")}, "analysis": None}, "unavailable", False),
            "verified": ({"jobs": [J("b", "failed"), J("a", "completed")], "analysis": {"job_id": "jb_" + "a" * 16}}, "verified", True),
        }
        for name, (view, assoc, valid) in cases.items():
            with self.subTest(name):
                m = br.eval(f"(M => ({{assoc: M.assoc, valid: M.valid, shown: M.shown && M.shown.id}}))"
                            f"(mpModel({json.dumps(view)}, {json.dumps(b)}, {json.dumps(p)}, {json.dumps(a)}))")
                self.assertEqual((m["assoc"], m["valid"]), (assoc, valid))
                self.assertEqual(m["shown"], "jb_" + "a" * 16 if assoc == "verified" else None)
        reasons = {
            "cancelled by the founder during processing": "cancelled by the founder during processing",
            "exceeded the processing time limit of 600 s": "exceeded the processing time limit of 600 s",
            "analysis worker exited -9: /Users/x/cw/work": "analysis worker exited -9 (details not shown here)",
            "result could not be stored: [Errno 2] /Users/x": "result could not be stored (details not shown here)",
            "<img src=x onerror=alert(1)>": "reason recorded (not shown here)",
        }
        for raw, want in reasons.items():
            with self.subTest(raw=raw):
                self.assertEqual(br.eval(f"mpReason({json.dumps(raw)})"), want)
        self.assertIsNone(br.eval("mpReason(null)"))
        # Literal text: a hostile version string and unknown state are rendered as text, never markup.
        hostile = {"jobs": [J("a", "completed", analysis_version="<b id=x-inject>1</b>", resources={"wall_s": "12"}),
                            J("b", "mystery")], "analysis": {"job_id": "jb_" + "a" * 16}}
        hostile["jobs"].reverse()
        out = br.eval(f"(s => ({{html: s.innerHTML, text: s.textContent, inj: !!s.querySelector('#x-inject'),"
                      f" state: s.querySelector('[data-mp-job=jb_{'b' * 16}]').dataset.mpState,"
                      f" wall: s.querySelector('[data-mp-job=jb_{'a' * 16}] [data-mp-key=wall_s]').textContent}}))"
                      f"(measurementProvenance({json.dumps(hostile)}, {json.dumps(b)}, {json.dumps(p)}, {json.dumps(a)}))")
        self.assertFalse(out["inj"])
        self.assertIn("&lt;b id=x-inject&gt;", out["html"])
        self.assertIn("Unknown state", out["text"])
        self.assertEqual(out["state"], "unknown")
        self.assertEqual(out["wall"], "not usable")
        bad = br.eval(f"(s => s.querySelector('[data-testid=mp-history-unavailable]') && s.querySelector('[data-testid=mp-shown]').dataset.mpAssoc)"
                      f"(measurementProvenance({json.dumps(cases['duplicate_ids'][0])}, {json.dumps(b)}, {json.dumps(p)}, {json.dumps(a)}))")
        self.assertEqual(bad, "unavailable")


if __name__ == "__main__":
    unittest.main(verbosity=2)
