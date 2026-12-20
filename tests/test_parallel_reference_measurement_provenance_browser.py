"""CW-PARALLEL-REFERENCE-MEASUREMENT-PROVENANCE-01/-02 (RM1-RM10, RC1-RC8). AUTHORED, NOT RUN (source-only packages; no admission).

Real W1-B server, headless Chrome over CDP (tests/cdp.py). Brands are FICTIONAL; media is SYNTHETIC (exp 005 fixture
t1_cuts_25.mp4). Every browser case creates its own fictional workspace/project and real synthetic analysis, so no case
depends on another's rows or on execution order. Rows marked STORE FIXTURE are inserted into or updated in this test's
throwaway database to fix a job lifecycle state; no worker runs for them and no media is analysed for them. Queued rows are
NOT inserted into the real store (the real worker would claim them); queued, unknown-state and no-jobs views are SYNTHETIC
objects rendered by the page's own helper, labelled as such. Request observation uses the existing CDP Network domain
(enabled by tests/cdp.py) via Network.requestWillBeSent. Run only after a separately admitted verification.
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

ENGINE = "cw-analysis/1 (from 005-analyze/1)"  # cw/analysis.py VERSION (read, not changed)
SYN_B, SYN_P, SYN_A = "br_" + "1" * 16, "pr_" + "2" * 16, "as_" + "3" * 16


def syn_job(i, st, **kw):
    """SYNTHETIC job object (never stored, never run)."""
    return {"id": "jb_" + i * 16, "brand_id": SYN_B, "project_id": SYN_P, "asset_id": SYN_A, "state": st,
            "stages_done": [], "created_at": "2026-01-01T00:00:00.000+00:00", **kw}


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class ReferenceMeasurementProvenance(unittest.TestCase, Base):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="cw-rm-ui-")
        cls.server = Server(cls.tmp)
        cls.c = c = Client(cls.server)
        c.login()
        cls.br = Browser()
        cls.br.navigate(new_link(cls.tmp))
        cls.br.wait("document.querySelector('#nav a[data-cap=references]')")

    @classmethod
    def tearDownClass(cls):
        cls.br.close()
        cls.server.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    # ---------- per-case setup (no shared rows) ----------
    def fresh(self, label, brand=None):
        """A new fictional workspace (unless given) and project with one real synthetic analysis of T1."""
        c = self.c
        b = brand or c.call("POST", "/api/brands", {"name": f"{label} studio (fictional)"})[1]["id"]
        p = c.call("POST", f"/api/brands/{b}/projects", {"name": f"{label} reel (fictional)"})[1]["id"]
        st, r = self.upload(c, b, p, T1)
        self.assertEqual(st, 201, r)
        a, j = r["asset"]["id"], r["job"]["id"]
        self.assertEqual(self.wait_job(c, b, p, j)["state"], "completed")
        return b, p, a, j

    def db(self, q, args=()):
        """STORE FIXTURE write to this test's throwaway database only."""
        con = sqlite3.connect(Path(self.tmp) / "cw.sqlite3")
        try:
            with con:
                con.execute(q, args)
        finally:
            con.close()

    def insert_job(self, jid, b, p, a, state, created, **kw):
        """STORE FIXTURE: a terminal or processing job row (never queued: the real worker would claim it)."""
        assert state in ("processing", "failed", "cancelled"), state
        self.db("INSERT INTO jobs (id, brand_id, project_id, asset_id, state, stages_done, stage, error, cancel_requested,"
                " params, analysis_version, resources, created_at, started_at, finished_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (jid, b, p, a, state, json.dumps(kw.get("stages_done", [])), kw.get("stage"), kw.get("error"),
                 kw.get("cancel_requested", 0), "{}", kw.get("analysis_version"),
                 json.dumps(kw["resources"]) if kw.get("resources") is not None else None,
                 created, kw.get("started_at"), kw.get("finished_at")))

    def view(self, b, p, a):
        st, v = self.c.call("GET", f"/api/brands/{b}/projects/{p}/assets/{a}")
        self.assertEqual(st, 200)
        return v

    def go(self, b, p, a):
        hash_ = f"#/brand/{b}/project/{p}/asset/{a}"
        self.br.navigate(f"{self.server.origin}/{hash_}")
        self.br.wait_route(hash_)
        self.br.wait("document.querySelector('[data-testid=measurement-provenance]')")

    def q(self, expr):
        return self.br.eval(expr)

    def text(self, sel):
        return self.q(f"(e => e && e.textContent)(document.querySelector({json.dumps(sel)}))")

    def rows(self):
        return self.q("[...document.querySelectorAll('[data-testid=mp-history] [data-mp-job]')].map(li => li.dataset.mpJob)")

    # ---------- request observation (CDP Network.requestWillBeSent) ----------
    def mark(self):
        self.q("0")  # drains already-delivered events into br.events
        return len(self.br.events)

    def requests_since(self, i):
        # Barrier: one macrotask turn in the page, then the reply drains events delivered before it. Not a behavioural sleep.
        self.q("new Promise(r => setTimeout(r, 0))")
        out = {"media": [], "long_poll": [], "other": []}
        for e in self.br.events[i:]:
            if e.get("method") != "Network.requestWillBeSent":
                continue
            r = e["params"]["request"]
            u, m = r["url"], r["method"]
            kind = "long_poll" if "/wait?" in u else "media" if ("/video" in u or "/frames/" in u) else "other"
            out[kind].append((m, u))
        return out

    def toggle_history_observed(self):
        """Open and close the history; returns requests initiated meanwhile. No other control is clicked."""
        self.assertFalse(self.q("document.querySelector('[data-testid=mp-history]').open"))
        i = self.mark()
        self.br.click("[data-testid=mp-history] > summary")
        self.br.wait("document.querySelector('[data-testid=mp-history]').open === true")
        rows = self.rows()
        self.br.click("[data-testid=mp-history] > summary")
        self.br.wait("document.querySelector('[data-testid=mp-history]').open === false")
        reqs = self.requests_since(i)
        self.assertEqual(reqs["other"], [], reqs)  # RM8: no API/document request attributable to the disclosure
        self.assertEqual([m for m, _ in reqs["media"] + reqs["long_poll"] if m != "GET"], [])  # no mutation of any kind
        return rows, reqs

    def time_span(self, scope_sel, key):
        return self.q(f"(e => e && [e.dataset.mpKind, e.textContent])(document.querySelector({json.dumps(scope_sel + ' [data-mp-time=' + key + ']')}))")

    # ---------- RM1/RM2/RM4/RM5/RM6/RM8/RM9/RC3/RC4: later failed and cancelled attempts keep the earlier evidence ----------
    def test_a_failed_and_cancelled_latest(self):
        b, p, a, j1 = self.fresh("Kestrel")
        fail_id, canc_id = "jb_" + "a1" * 8, "jb_" + "b2" * 8
        self.insert_job(fail_id, b, p, a, "failed", "2099-01-01T00:00:01.000+00:00", stages_done=["probe", "frame_timestamps"],
                        error="analysis worker exited 1: Traceback /private/var/secret/cw/work/x.py line 9",
                        started_at="2099-01-01T00:00:02.000+00:00", finished_at="2099-02-30T00:00:03.000+00:00",
                        analysis_version="/Users/someone/cw --flag",
                        resources={"wall_s": 0, "worker_pid": 4242424, "worker_returncode": 1, "worker_cpu_user_s": -1,
                                   "worker_cpu_sys_s": 0.25})
        self.insert_job(canc_id, b, p, a, "cancelled", "2099-01-01T00:00:04.000+00:00", cancel_requested=1,
                        error="cancelled by the founder before it started", finished_at="2099-01-01T00:00:05.000+00:00")
        v = self.view(b, p, a)
        self.assertEqual([x["id"] for x in v["jobs"]], [canc_id, fail_id, j1])  # actual server order (prerequisite)
        self.assertEqual(v["analysis"]["job_id"], j1)
        done = v["jobs"][2]
        self.assertEqual(done["analysis_version"], ENGINE)
        self.go(b, p, a)
        self.assertEqual(self.q("document.querySelector('[data-testid=mp-shown]').dataset.mpAssoc"), "verified")
        self.assertEqual(self.q("document.querySelector('[data-testid=mp-shown]').dataset.jobId"), j1)
        self.assertEqual(self.time_span("[data-testid=mp-shown]", "finished_at")[0], "ok")
        self.assertTrue(self.time_span("[data-testid=mp-shown]", "finished_at")[1].startswith(done["finished_at"] + " ("))
        self.assertEqual(self.text("[data-testid=mp-shown] [data-mp-version]"), f"engine {ENGINE}")
        self.assertEqual(self.q("document.querySelector('[data-testid=mp-latest]').dataset.jobId"), canc_id)
        self.assertEqual(self.q("document.querySelector('[data-testid=mp-earlier]').dataset.mpLatestKnown"), "yes")
        # RM9: evidence drawn from the completed job (nonempty), latest-job panel and its actions as before (not clicked).
        srcs = self.q("[...document.querySelectorAll('.shot-card img')].map(i => i.src)")
        self.assertGreater(len(srcs), 0)
        self.assertTrue(all(f"/jobs/{j1}/frames/" in s for s in srcs), srcs)
        self.assertEqual(self.q("document.querySelector('[data-testid=job]').dataset.jobState"), "cancelled")
        self.assertTrue(self.q("!!document.querySelector('#job-rerun') && !document.querySelector('#job-cancel')"))
        rows, _ = self.toggle_history_observed()
        self.assertEqual(rows, [canc_id, fail_id, j1])
        self.assertEqual(self.rows(), [canc_id, fail_id, j1])  # unchanged after close
        self.assertIn("3 returned by the server", self.text("[data-testid=mp-history] > summary"))
        marks = self.q("Object.fromEntries([...document.querySelectorAll('[data-mp-job]')].map(li => [li.dataset.mpJob, "
                       "[...li.querySelectorAll('[data-mp-mark]')].map(m => m.dataset.mpMark)]))")
        self.assertEqual(marks, {canc_id: ["latest"], fail_id: [], j1: ["shown"]})
        row = lambda jid, sel: self.text(f"[data-mp-job={jid}] {sel}")  # noqa: E731
        self.assertEqual(row(fail_id, "[data-mp-reason]"), "Reason: analysis worker exited 1 (details not shown here)")
        self.assertEqual(row(canc_id, "[data-mp-reason]"), "Reason: cancelled by the founder before it started")
        self.assertEqual(row(canc_id, "[data-mp-cancel]"), "Cancel was requested; the job is cancelled.")
        self.assertIsNone(row(fail_id, "[data-mp-cancel]"))
        self.assertEqual(row(fail_id, "[data-mp-stages]"), "2 of 7 stages done")
        self.assertEqual(row(fail_id, "[data-mp-key=wall_s]"), "0 s")  # legitimate zero
        self.assertEqual(row(fail_id, "[data-mp-key=worker_cpu_user_s]"), "not usable")
        self.assertEqual(row(fail_id, "[data-mp-key=worker_cpu_sys_s]"), "0.25 s")
        self.assertEqual(row(fail_id, "[data-mp-key=bytes_written]"), "not recorded")
        self.assertEqual(row(fail_id, "[data-mp-version]"), "Engine version not usable (not shown)")  # RC3
        self.assertEqual(self.time_span(f"[data-mp-job={fail_id}]", "finished_at"), ["invalid", "invalid record"])  # RC4: 30 Feb
        self.assertEqual(self.time_span(f"[data-mp-job={fail_id}]", "started_at")[0], "ok")
        self.assertTrue(self.time_span(f"[data-mp-job={fail_id}]", "started_at")[1].startswith("2099-01-01T00:00:02.000+00:00 ("))
        self.assertEqual(self.time_span(f"[data-mp-job={canc_id}]", "started_at"), ["missing", "not recorded"])
        self.assertEqual(self.q(f"document.querySelector('[data-mp-job={canc_id}] [data-mp-res]').dataset.mpRes"), "none")
        self.assertEqual(row(j1, "[data-mp-version]"), f"Engine {ENGINE}")
        self.assertEqual(row(j1, "[data-mp-key=bytes_written]"), f"{done['resources']['bytes_written']} bytes")
        for k in ("created_at", "started_at", "finished_at"):
            self.assertTrue(self.time_span(f"[data-mp-job={j1}]", k)[1].startswith(done[k] + " ("), k)
        text = self.text("[data-testid=measurement-provenance]")
        for leaked in ("/private", "Traceback", "4242424", "worker_returncode", "/Users/someone", "--flag"):
            self.assertNotIn(leaked, text)
        self.assertEqual(self.q("document.querySelector('[data-testid=measurement-provenance]').querySelectorAll("
                                "'button, input, select, textarea, a, img, video, audio').length"), 0)

    # ---------- RM2/RC1/RC2: processing latest attempt (store fixture) with cancel requested ----------
    def test_b_processing_latest(self):
        b, p, a, j1 = self.fresh("Larkspur")
        pid = "jb_" + "c3" * 8
        self.insert_job(pid, b, p, a, "processing", "2099-01-01T00:00:06.000+00:00", stages_done=["probe", "frame_timestamps",
                        "decode_measure", "detect_shots", "extract_frames"], stage="audio", cancel_requested=1,
                        started_at="2099-01-01T00:00:07.000+00:00")
        try:
            self.assertEqual([x["id"] for x in self.view(b, p, a)["jobs"]], [pid, j1])
            self.go(b, p, a)
            self.assertEqual(self.q("document.querySelector('[data-testid=mp-shown]').dataset.jobId"), j1)
            self.assertEqual(self.q("document.querySelector('[data-testid=mp-latest]').dataset.jobId"), pid)
            self.assertIn("not a live or newer result", self.text("[data-testid=mp-earlier]"))
            # The existing long poll for the processing row runs; it is separated, not counted as attributable.
            _, reqs = self.toggle_history_observed()
            self.assertTrue(all("/jobs/" + pid + "/wait?" in u for _, u in reqs["long_poll"]), reqs)
            self.br.click("[data-testid=mp-history] > summary")
            self.br.wait("document.querySelector('[data-testid=mp-history]').open === true")
            self.assertEqual(self.text(f"[data-mp-job={pid}] [data-mp-stages]"), "5 of 7 stages done · now: Measure audio")
            self.assertEqual(self.time_span(f"[data-mp-job={pid}]", "finished_at"), ["missing", "not recorded"])
            self.assertEqual(self.text(f"[data-mp-job={pid}] [data-mp-cancel]"), "Cancel was requested; the job is not recorded as cancelled.")
            self.assertEqual(self.q(f"document.querySelector('[data-mp-job={pid}]').dataset.mpState"), "processing")
        finally:
            # STORE FIXTURE cleanup so the long poll ends: the row ends failed (no worker ever ran it).
            self.db("UPDATE jobs SET state='failed', error='application stopping', finished_at=? WHERE id=?",
                    ("2099-01-01T00:00:08.000+00:00", pid))

    # ---------- RM1/RM9: a later real completed measurement is first-completed and supplies its own evidence ----------
    def test_c_later_completed_job_uses_own_evidence(self):
        b, p, a, j1 = self.fresh("Marlowe")
        old = next(x for x in self.view(b, p, a)["jobs"] if x["id"] == j1)
        st, j = self.c.call("POST", f"/api/brands/{b}/projects/{p}/assets/{a}/analyse", {})
        self.assertEqual(st, 201)
        j2 = j["id"]
        self.assertNotEqual(j2, j1)
        self.assertEqual(self.wait_job(self.c, b, p, j2)["state"], "completed")
        v = self.view(b, p, a)
        self.assertEqual([x["id"] for x in v["jobs"]], [j2, j1])  # no store fixture here: real order only
        self.assertEqual(next(x for x in v["jobs"] if x["state"] == "completed")["id"], j2)
        self.assertEqual(v["analysis"]["job_id"], j2)
        new = v["jobs"][0]
        self.go(b, p, a)
        self.assertEqual(self.q("document.querySelector('[data-testid=mp-shown]').dataset.jobId"), j2)
        self.assertEqual(self.q("document.querySelector('[data-testid=mp-latest]').dataset.jobId"), j2)
        self.assertFalse(self.q("!!document.querySelector('[data-testid=mp-earlier]')"))
        self.assertTrue(self.time_span("[data-testid=mp-shown]", "finished_at")[1].startswith(new["finished_at"] + " ("))
        self.assertEqual(self.text("[data-testid=mp-shown] [data-mp-version]"), f"engine {new['analysis_version']}")
        srcs = self.q("[...document.querySelectorAll('.shot-card img')].map(i => i.src)")
        self.assertGreater(len(srcs), 0)
        self.assertTrue(all(f"/jobs/{j2}/frames/" in s for s in srcs), srcs)
        self.assertFalse(any(f"/jobs/{j1}/" in s for s in srcs))
        self.assertEqual(self.q("document.querySelector('[data-testid=job]').dataset.jobState"), "completed")
        self.assertTrue(self.q("!!document.querySelector('#job-rerun') && !document.querySelector('#job-cancel')"))  # not clicked
        rows, _ = self.toggle_history_observed()
        self.assertEqual(rows, [j2, j1])
        for k in ("created_at", "started_at", "finished_at"):
            self.assertTrue(self.time_span(f"[data-mp-job={j1}]", k)[1].startswith(old[k] + " ("), k)
            self.assertTrue(self.time_span(f"[data-mp-job={j2}]", k)[1].startswith(new[k] + " ("), k)

    # ---------- RM3: none completed on the real route (store fixture marks the only job failed) ----------
    def test_d_none_completed_real_route(self):
        b, p, a, j1 = self.fresh("Oriel")
        self.db("UPDATE jobs SET state='failed', error='application stopping' WHERE id=?", (j1,))  # STORE FIXTURE
        v = self.view(b, p, a)
        self.assertIsNone(v["analysis"])
        self.go(b, p, a)
        self.assertEqual(self.q("document.querySelector('[data-testid=mp-shown]').dataset.mpAssoc"), "none-completed")
        self.assertEqual(self.q("document.querySelector('[data-testid=mp-latest]').dataset.jobId"), j1)
        self.assertFalse(self.q("!!document.querySelector('[data-testid=mp-earlier]')"))
        rows, _ = self.toggle_history_observed()
        self.assertEqual(rows, [j1])

    # ---------- RM8: same-workspace distinct project and other-workspace switch carry no prior rows ----------
    def test_e_scope_switch(self):
        b1, p1, a1, j1 = self.fresh("Quill")
        _, p2, a2, j2 = self.fresh("Quill second", brand=b1)
        self.assertNotEqual(p1, p2)
        b3, p3, a3, j3 = self.fresh("Rowan")
        self.go(b1, p1, a1)
        self.assertEqual(self.rows(), [j1])
        for b, p, a, j, others in ((b1, p2, a2, j2, (j1,)), (b3, p3, a3, j3, (j1, j2))):
            with self.subTest(project=p):
                self.go(b, p, a)
                self.assertEqual(self.q("document.body.dataset.workspace"), b)
                self.assertEqual(self.rows(), [x["id"] for x in self.view(b, p, a)["jobs"]])
                self.assertEqual(self.rows(), [j])
                self.assertEqual(self.q("document.querySelector('[data-testid=mp-shown]').dataset.jobId"), j)
                text = self.text("[data-testid=measurement-provenance]")
                for jid in others:
                    self.assertNotIn(jid, text)

    # ---------- RM1/RM3/RM5/RM7/RC1-RC6: pure helpers on SYNTHETIC objects (no request, nothing stored) ----------
    def test_f_synthetic_helper_cases(self):
        b, p, a, _ = self.fresh("Sable")
        self.go(b, p, a)
        i = self.mark()
        A = "jb_" + "a" * 16
        J = syn_job
        cases = {
            "no_jobs": ({"jobs": [], "analysis": None}, "no-jobs", True),
            "none_completed": ({"jobs": [J("a", "failed"), J("b", "cancelled"), J("c", "queued")], "analysis": None}, "none-completed", True),
            "completed_but_null": ({"jobs": [J("a", "completed")], "analysis": None}, "inconsistent", True),
            "mismatched_id": ({"jobs": [J("a", "completed")], "analysis": {"job_id": "jb_" + "f" * 16}}, "inconsistent", True),
            "not_first_completed": ({"jobs": [J("b", "completed"), J("a", "completed")], "analysis": {"job_id": A}}, "inconsistent", True),
            "shown_not_completed": ({"jobs": [J("a", "failed")], "analysis": {"job_id": A}}, "inconsistent", True),
            "missing_analysis_key": ({"jobs": [J("a", "completed")]}, "inconsistent", True),
            "duplicate_ids": ({"jobs": [J("a", "completed"), J("a", "failed")], "analysis": {"job_id": A}}, "unavailable", False),
            "other_scope": ({"jobs": [dict(J("a", "completed"), brand_id="br_" + "9" * 16)], "analysis": {"job_id": A}}, "unavailable", False),
            "bad_id": ({"jobs": [J("a", "completed", id="jb_XYZ")], "analysis": None}, "unavailable", False),
            "jobs_not_array": ({"jobs": {"0": J("a", "completed")}, "analysis": None}, "unavailable", False),
            "verified": ({"jobs": [J("b", "failed"), J("a", "completed")], "analysis": {"job_id": A}}, "verified", True),
        }
        sb, sp, sa = json.dumps(SYN_B), json.dumps(SYN_P), json.dumps(SYN_A)
        for name, (view, assoc, valid) in cases.items():
            with self.subTest(name):
                m = self.q(f"(M => ({{assoc: M.assoc, valid: M.valid, shown: M.shown && M.shown.id}}))(mpModel({json.dumps(view)}, {sb}, {sp}, {sa}))")
                self.assertEqual((m["assoc"], m["valid"]), (assoc, valid))
                self.assertEqual(m["shown"], A if assoc == "verified" else None)
        render = lambda view, expr: self.q(f"(s => ({expr}))(measurementProvenance({json.dumps(view)}, {sb}, {sp}, {sa}))")  # noqa: E731
        # RM3 no jobs (SYNTHETIC view; the real store always creates a job on upload).
        self.assertEqual(render(cases["no_jobs"][0], "[s.querySelector('[data-testid=mp-shown]').dataset.mpAssoc, !s.querySelector('[data-testid=mp-latest]')]"),
                         ["no-jobs", True])
        # RC5 queued latest and unknown latest with a distinct shown job (SYNTHETIC; queued rows are never stored here).
        for st, known in (("queued", "yes"), ("mystery", "no"), ("constructor", "no")):
            with self.subTest(latest=st):
                v = {"jobs": [J("b", st), J("a", "completed")], "analysis": {"job_id": A}}
                out = render(v, "({k: s.querySelector('[data-testid=mp-earlier]').dataset.mpLatestKnown, t: s.textContent,"
                                f" st: s.querySelector('[data-mp-job=jb_{'b' * 16}]').dataset.mpState}})")
                self.assertEqual(out["k"], known)
                if known == "no":
                    self.assertIn("state is unknown", out["t"])
                    self.assertNotIn("not a live or newer result", out["t"])
                    self.assertEqual(out["st"], "unknown")
                    self.assertIn("Unknown state", out["t"])
        # RC1 stages_done.
        stages = {
            "ok": (["probe", "audio"], "2 of 7 stages done"),
            "missing": (None, "stages not recorded"),
            "empty": ([], "0 of 7 stages done"),
            "dup": (["probe", "probe"], "stage record not usable"),
            "unknown": (["probe", "upload"], "stage record not usable"),
            "proto": (["constructor"], "stage record not usable"),
            "type": ([1, 2], "stage record not usable"),
            "string": ("probe", "stage record not usable"),
            "overlength": (["probe", "frame_timestamps", "decode_measure", "detect_shots", "extract_frames", "audio", "evidence", "probe"], "stage record not usable"),
        }
        for name, (val, want) in stages.items():
            with self.subTest(stages=name):
                self.assertEqual(self.q(f"mpStagesText({json.dumps(val)})"), want)
        # RC2 current stage.
        for raw, want in {"audio": "now: Measure audio", None: "current stage not recorded", "": "current stage not recorded",
                          "/Users/x/run --arg": "current stage not usable", "toString": "current stage not usable",
                          "__proto__": "current stage not usable", "starting": "current stage not usable"}.items():
            with self.subTest(stage=raw):
                self.assertEqual(self.q(f"mpStageNow({json.dumps(raw)})"), want)
        # RC3 engine version.
        for raw, want in {ENGINE: ["ok", f"engine {ENGINE}"], "cw-analysis/2": ["ok", "engine cw-analysis/2"],
                          None: ["missing", "engine version not recorded"], "": ["missing", "engine version not recorded"],
                          "/Users/x/cw": ["invalid", "engine version not usable (not shown)"],
                          "<b id=x-inject>1</b>": ["invalid", "engine version not usable (not shown)"],
                          "cw-analysis/1 (from ../../etc/1)": ["invalid", "engine version not usable (not shown)"],
                          7: ["invalid", "engine version not usable (not shown)"]}.items():
            with self.subTest(version=raw):
                self.assertEqual(self.q(f"(r => [r.kind, r.text])(mpVer({{analysis_version: {json.dumps(raw)}}}))"), want)
        # RC4 timestamps.
        for raw, kind in {"2026-12-20T23:45:39.123+00:00": "ok", "2026-12-20T23:45:39+08:00": "ok", "2026-12-20T23:45:39.123456Z": "ok",
                          None: "missing", "": "missing", "2026-02-30T00:00:00.000+00:00": "invalid", "2026-12-20 23:45": "invalid",
                          "December 20, 2026": "invalid", "2026-12-20T24:00:00.000+00:00": "invalid", 1766274339: "invalid"}.items():
            with self.subTest(time=raw):
                r = self.q(f"(r => [r.kind, r.text])(mpTime({json.dumps(raw)}))")
                self.assertEqual(r[0], kind)
                if kind == "ok":
                    self.assertTrue(r[1].startswith(raw + " ("))
                else:
                    self.assertEqual(r[1], "not recorded" if kind == "missing" else "invalid record")
        # RM5 reasons.
        for raw, want in {"cancelled by the founder during processing": "cancelled by the founder during processing",
                          "exceeded the processing time limit of 600 s": "exceeded the processing time limit of 600 s",
                          "analysis worker exited -9: /Users/x/cw/work": "analysis worker exited -9 (details not shown here)",
                          "result could not be stored: [Errno 2] /Users/x": "result could not be stored (details not shown here)",
                          "<img src=x onerror=alert(1)>": "reason recorded (not shown here)"}.items():
            with self.subTest(reason=raw):
                self.assertEqual(self.q(f"mpReason({json.dumps(raw)})"), want)
        self.assertIsNone(self.q("mpReason(null)"))
        # RM6/RC6 resources: zero vs missing vs invalid; memory labelled as recorded with 2^20 scaling.
        res = render({"jobs": [J("a", "completed", resources={"wall_s": 0, "worker_cpu_user_s": "12", "worker_peak_rss_mb_os": 41.5})],
                      "analysis": {"job_id": A}},
                     "Object.fromEntries([...s.querySelectorAll('[data-mp-key]')].map(e => [e.dataset.mpKey, e.textContent]))")
        self.assertEqual(res["wall_s"], "0 s")
        self.assertEqual(res["worker_cpu_user_s"], "not usable")
        self.assertEqual(res["worker_peak_rss_mb_os"], "41.5 MB as recorded")
        self.assertEqual(res["bytes_written"], "not recorded")
        note = render({"jobs": [J("a", "completed", resources={"wall_s": 1})], "analysis": {"job_id": A}}, "s.textContent")
        self.assertIn("2^20", note)
        self.assertIn("platform-dependent", note)
        for bad, kind in (([1], "unusable"), ("x", "unusable"), (None, "none")):
            with self.subTest(resources=bad):
                self.assertEqual(render({"jobs": [J("a", "completed", resources=bad)], "analysis": {"job_id": A}},
                                        "s.querySelector('[data-mp-res]').dataset.mpRes"), kind)
        # Literal text, no raw leakage of hostile version/stage/path.
        hostile = {"jobs": [J("b", "processing", stage="/Users/x/run --arg", stages_done=["probe", "constructor"]),
                            J("a", "completed", analysis_version="<b id=x-inject>1</b>")], "analysis": {"job_id": A}}
        out = render(hostile, "({html: s.innerHTML, text: s.textContent, inj: !!s.querySelector('#x-inject')})")
        self.assertFalse(out["inj"])
        for leaked in ("x-inject", "/Users/x", "--arg", "constructor"):
            self.assertNotIn(leaked, out["html"])
        self.assertIn("engine version not usable (not shown)", out["text"])
        self.assertIn("stage record not usable · current stage not usable", out["text"])
        bad = render(cases["duplicate_ids"][0], "s.querySelector('[data-testid=mp-history-unavailable]') && s.querySelector('[data-testid=mp-shown]').dataset.mpAssoc")
        self.assertEqual(bad, "unavailable")
        self.assertEqual(self.requests_since(i)["other"], [])  # pure helpers initiate nothing


if __name__ == "__main__":
    unittest.main(verbosity=2)
