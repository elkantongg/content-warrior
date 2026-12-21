"""CW-PARALLEL-REFERENCE-LIBRARY-CONTINUITY-01/-02 (docs/RLC01_ACCEPTANCE.md L1-L11, Amendment 1 A1-A8).

AUTHORED ONLY - NOT EXECUTED (task cap: 0 runtime/test/syntax/browser). No pass is claimed.
Brands and projects are FICTIONAL and created through the real producer. No upload, video or analysis is run.
Every row-bearing list below is SIMULATED: the assets GET is intercepted at the Request stage (CDP Fetch) and
answered with Fetch.fulfillRequest, so the server never sees it. The genuine empty list comes from the real
producer. No safe synthetic producer row exists without an upload/analysis, so positive rows are simulated only.
Frame requests reach the real server (404 for simulated jobs = a real failed image) unless a test intercepts them.
Wait requests for simulated active jobs are held; teardown first moves the page to a different settled route,
then fulfils each held wait (api() then throws StaleNavigation, so waitForJob's catch does not re-route), then
disables Fetch. Unrelated paused requests are continued.
"""
import base64
import copy
import json
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import CHROME, Client, Server  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402

J1, J2, J3 = "jb_" + "1" * 16, "jb_" + "2" * 16, "jb_" + "3" * 16
STAGES = ["probe", "frame_timestamps", "decode_measure", "detect_shots", "extract_frames", "audio", "evidence"]
MEDIA = {"display_width": 1280, "display_height": 720, "fps": 25.0, "duration_s": 12.0,
         "audio": {"codec": "aac", "channels": 2, "sample_rate": "48000"}}


def aid(n):
    return "as_" + f"{n:016x}"


def job(jid, st, done=(), stage=None, error=None):  # noqa: PLR0913
    if stage is None and st == "processing":  # producer-consistent stage (store.start_job / job_stage_done)
        stage = "starting" if not done else STAGES[len(done)] if len(done) < 7 else "storing"
    return {"id": jid, "state": st, "stage": stage, "stages_done": list(done), "error": error,
            "created_at": "2026-12-01T10:00:00Z", "finished_at": None}


PNG_1PX = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class ReferenceLibrary(unittest.TestCase):
    """Shared server/browser (fictional data only); each method starts from a settled #/partner with no interception."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="cw-rlc02-")
        cls.server = Server(cls.tmp)
        cls.c = Client(cls.server)
        cls.c.login()
        c = cls.c
        cls.A = c.call("POST", "/api/brands", {"name": "Lumen Tea House (fictional)"})[1]["id"]
        cls.B = c.call("POST", "/api/brands", {"name": "Orrin Bicycles (fictional)"})[1]["id"]
        cls.pA = c.call("POST", f"/api/brands/{cls.A}/projects", {"name": "Autumn teaser (fictional)"})[1]["id"]
        cls.pA2 = c.call("POST", f"/api/brands/{cls.A}/projects", {"name": "Winter teaser (fictional)"})[1]["id"]
        cls.pB = c.call("POST", f"/api/brands/{cls.B}/projects", {"name": "Trail reel (fictional)"})[1]["id"]
        cls.br = Browser()
        cls.br.navigate(new_link(cls.tmp))
        cls.br.wait("document.querySelector('#nav a[data-cap=references]')")
        cls.br.send("Network.enable")

    @classmethod
    def tearDownClass(cls):
        cls.br.close()
        cls.server.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def setUp(self):
        self.handled, self.held, self.keep = set(), [], ("/wait",)
        self.settle_away("#/partner", release=False)
        self.br.events.clear()

    def tearDown(self):
        self.settle_away("#/partner", release=True)
        self.br.events.clear()

    # ---------- helpers ----------
    def settle_away(self, hash_, release):
        """Move to a different route and let it draw; continue unrelated paused requests meanwhile. Only then answer
        held waits (the page no longer owns them: api() throws StaleNavigation, no route() reissue) and disable Fetch."""
        br = self.br
        br.navigate(f"{self.server.origin}/{hash_}")
        h = json.dumps(hash_)
        cond = f"location.hash === {h} && state.shownHash === {h} && document.querySelector('main').dataset.nav === String(state.nav)"
        t0 = time.time()
        while True:
            self.continue_unrelated()  # e.g. the partner page's own assets GET when it matches an armed pattern
            if br.eval(cond):
                break
            if time.time() - t0 > 30:
                self.fail(f"route {hash_} did not settle")
            br.pump(0.1)
        if release:
            nav = br.eval("state.nav")
            for e in self.held:
                try:
                    self.fulfil(e, 200, {"simulated": True})
                except Exception:  # noqa: BLE001 - request already gone with its page
                    pass
            self.held, self.keep = [], ()
            br.pump(0.5)
            self.continue_unrelated()  # any request a test held on purpose (e.g. a frame) goes on to the real server
            br.send("Fetch.disable")
            self.keep = ("/wait",)
            self.assertEqual(br.eval("state.nav"), nav, "releasing held waits must not re-route")

    def continue_unrelated(self):
        for e in [e for e in self.br.events if e.get("method") == "Fetch.requestPaused"]:
            rid = e["params"]["requestId"]
            if rid in self.handled:
                continue
            url = e["params"]["request"]["url"]
            if "/wait" in url and self.keep:
                self.handled.add(rid)
                self.held.append(e)
                continue
            if any(k in url for k in self.keep):
                continue  # held on purpose; the test answers it (not marked handled)
            self.handled.add(rid)
            try:
                self.br.send("Fetch.continueRequest", {"requestId": rid})
            except Exception:  # noqa: BLE001
                pass

    def arm(self, b, p, extra=()):
        """Arm interception BEFORE navigation: assets GET of the exact scope, waits (held), plus extra patterns."""
        pats = [{"urlPattern": f"*/api/brands/{b}/projects/{p}/assets", "requestStage": "Request"},
                {"urlPattern": "*/jobs/*/wait*", "requestStage": "Request"}, *extra]
        self.br.send("Fetch.enable", {"patterns": pats})

    def paused(self, needle, timeout=10):
        t0 = time.time()
        while time.time() - t0 < timeout:
            self.br.pump(0.1)
            for e in self.br.events:
                if e.get("method") == "Fetch.requestPaused" and needle in e["params"]["request"]["url"] \
                        and e["params"]["requestId"] not in self.handled:
                    self.handled.add(e["params"]["requestId"])
                    if "/wait" in e["params"]["request"]["url"]:
                        self.held.append(e)
                    return e
        self.fail(f"request {needle} was not intercepted")

    def fulfil(self, ev, status=200, body=None, raw=None, ctype="application/json"):
        data = raw if raw is not None else json.dumps(body).encode()
        self.br.send("Fetch.fulfillRequest", {"requestId": ev["params"]["requestId"], "responseCode": status,
                                              "responseHeaders": [{"name": "Content-Type", "value": ctype}],
                                              "body": base64.b64encode(data).decode()})

    def requests(self, needle, method="GET"):
        return [e for e in self.br.events if e.get("method") == "Network.requestWillBeSent"
                and needle in e["params"]["request"]["url"] and e["params"]["request"]["method"] == method]

    def ref_hash(self, b, p):
        return f"#/references?brand={b}&project={p}"

    def open_simulated(self, body, status=200, raw=None, b=None, p=None, extra=()):
        b, p = b or self.A, p or self.pA
        if extra:
            self.keep = ("/wait", "/frames/")
        self.arm(b, p, extra)
        self.br.navigate(f"{self.server.origin}/{self.ref_hash(b, p)}")
        self.fulfil(self.paused(f"/projects/{p}/assets"), status, body, raw)
        self.br.wait_route(self.ref_hash(b, p))  # the CURRENT route drew the page, not an older one
        self.br.pump(0.5)
        self.continue_unrelated()

    def row(self, n, name, latest=None, thumb=None, media=None, b=None, p=None, nbytes=4_000_000):
        return {"id": aid(n), "brand_id": b or self.A, "project_id": p or self.pA, "kind": "reference_video",
                "original_filename": name, "container": "mp4", "bytes": nbytes, "media": media if media is not None else copy.deepcopy(MEDIA),
                "latest_job": latest, "thumbnail": thumb, "created_at": "2026-12-01T10:00:00Z"}

    def ev(self, js):
        return self.br.eval(js)

    def cards(self):
        return self.ev("[...document.querySelectorAll('.ref-card[data-asset]')].map(e => e.dataset.asset)")

    def states(self):
        return self.ev("[...document.querySelectorAll('.ref-card .tag')].map(t => t.dataset.jobState)")

    def thumbs(self):
        return self.ev("[...document.querySelectorAll('.ref-card')].map(c => c.querySelector('[data-thumb]').dataset.thumb)")

    def clear_search(self):  # real keyboard deletion
        self.br.click("#ref-search")
        self.ev("document.querySelector('#ref-search').select()")
        for t in ("keyDown", "keyUp"):
            self.br.send("Input.dispatchKeyEvent", {"type": "rawKeyDown" if t == "keyDown" else t, "key": "Backspace", "code": "Backspace", "windowsVirtualKeyCode": 8})
        self.assertEqual(self.ev("document.querySelector('#ref-search').value"), "")

    def set_filter(self, v):  # explicit change event on the real select
        self.ev(f"(() => {{ const f = document.querySelector('#ref-filter'); f.value = {json.dumps(v)}; f.dispatchEvent(new Event('change')); }})()")

    # ---------- genuine empty from the real producer ----------
    def test_a_real_empty_library(self):
        self.br.navigate(f"{self.server.origin}/{self.ref_hash(self.A, self.pA)}")
        self.br.wait_route(self.ref_hash(self.A, self.pA))
        self.br.pump(0.5)
        self.assertEqual(self.ev("[...document.querySelectorAll('.block .empty')].map(e => e.textContent).join('|')"),
                         "No reference videos in this project yet.")
        self.assertIsNone(self.ev("document.querySelector('[data-testid=ref-library-unavailable]')"))
        self.assertIsNone(self.ev("document.querySelector('#ref-search')"))
        self.assertEqual(len(self.requests(f"/projects/{self.pA}/assets")), 1)
        self.assertEqual(len(self.requests("/wait")), 0)

    # ---------- A1: only the producer envelope; bare arrays and faults are unavailable ----------
    def test_b_unavailable_envelopes_are_not_empty(self):
        cases = [(200, [], None), (200, [self.row(1, "bare.mp4")], None), (200, {"assets": None}, None), (200, {}, None),
                 (200, {"items": []}, None), (200, None, b"not json"), (500, {"error": "simulated <b>producer</b> text"}, None)]
        for status, body, raw in cases:
            with self.subTest(status=status, body=body, raw=raw):
                self.open_simulated(body, status, raw)
                self.assertEqual(self.ev("document.querySelector('[data-testid=ref-library-unavailable]').textContent"),
                                 "The reference library could not be read. This does not mean the library is empty.")
                main = self.ev("document.querySelector('main').textContent")
                self.assertNotIn("No reference videos in this project yet.", main)
                self.assertNotIn("producer", main)
                self.assertNotIn("bare.mp4", main)
                self.assertIsNotNone(self.ev("document.querySelector('[data-testid=dropzone]')"))
                self.assertEqual(self.cards(), [])
                self.settle_away("#/partner", release=True)
                self.br.events.clear()

    # ---------- A2/L2: rejected rows show nothing and never wait ----------
    def test_c_invalid_duplicate_foreign_rows_hidden(self):
        good = self.row(1, "good_take.mp4", latest=job(J1, "completed", STAGES))
        dup1 = self.row(2, "dup_a.mp4", latest=job(J2, "queued"))
        dup2 = self.row(2, "dup_b.mp4", latest=job(J2, "queued"))
        foreign_p = self.row(3, "other_project.mp4", p=self.pA2, latest=job(J3, "processing", STAGES[:2]))
        foreign_b = self.row(4, "other_brand.mp4", b=self.B, p=self.pB, latest=job(J3, "queued"))
        bad_id = dict(self.row(5, "bad_id.mp4"), id="as_XYZ")
        no_name = self.row(6, "  ")
        self.open_simulated({"assets": [good, dup1, dup2, foreign_p, foreign_b, bad_id, no_name, None, 7]})
        self.assertEqual(self.cards(), [aid(1)])
        self.assertIn("8 records could not be shown", self.ev("document.querySelector('[data-testid=ref-library-omitted]').textContent"))
        text = self.ev("document.querySelector('main').textContent")
        for leaked in ("dup_a", "dup_b", "other_project", "other_brand", "bad_id"):
            self.assertNotIn(leaked, text)
        self.assertEqual(self.ev(f"document.querySelectorAll('a[href*=\"{aid(2)}\"], a[href*=\"{aid(3)}\"], a[href*=\"{aid(4)}\"]').length"), 0)
        self.br.pump(1.0)
        self.assertEqual(len(self.requests("/wait")), 0)
        self.assertEqual(len(self.requests("/frames/")), 0)

    def test_c2_all_rows_rejected_is_not_empty(self):
        self.open_simulated({"assets": [self.row(1, "x.mp4", p=self.pA2)]})
        self.assertIsNotNone(self.ev("document.querySelector('[data-testid=ref-library-omitted]')"))
        self.assertNotIn("No reference videos in this project yet.", self.ev("document.querySelector('main').textContent"))
        self.assertNotIn("x.mp4", self.ev("document.querySelector('main').textContent"))

    # ---------- L4 ----------
    def test_d_partial_metadata_reads_unknown(self):
        r = self.row(1, "partial.mov", media={"display_width": "1280", "fps": None, "duration_s": -1}, nbytes=0)
        self.open_simulated({"assets": [r]})
        meta = self.ev(f"document.querySelector('[data-asset=\"{aid(1)}\"] .meta').textContent")
        self.assertEqual(meta, "size unknown · fps unknown · duration unknown · size on disk unknown · audio unknown")

    # ---------- A2: coercible, missing, repeated, out-of-order or impossible job states ----------
    def test_e_malformed_jobs_unavailable_no_progress_no_wait(self):
        bad = [
            {"id": "jb_nothex", "state": "queued", "stages_done": [], "stage": None, "error": None},
            dict(job(J1, "queued"), state=["queued"]),                       # coercible to "queued"
            dict(job(J1, "processing", STAGES[:1]), state={"toString": "processing"}),
            dict(job(J1, "processing", STAGES[:1]), stages_done=[["probe"]]),   # coercible element
            job(J1, "processing", ["probe", "probe"], stage="decode_measure"),  # repeated
            job(J1, "processing", ["frame_timestamps"], stage="decode_measure"),  # not a prefix
            job(J1, "processing", STAGES + ["evidence"], stage="storing"),    # 8 of 7
            job(J1, "processing", STAGES[:2], stage="audio"),                 # stage does not follow stages_done
            job(J1, "processing", STAGES[:2], stage="made up stage"),
            dict(job(J1, "processing", STAGES[:2]), stage=None),              # processing without a stage
            job(J1, "queued", STAGES[:1]),                                    # queued with progress
            job(J1, "completed", STAGES, stage="evidence"),                   # completed with a current stage
            {k: v for k, v in job(J1, "queued").items() if k != "stage"},     # missing field
            dict(job(J1, "failed", STAGES[:1], error=None), error=42),
        ]
        rows = [self.row(i + 1, f"r{i:02d}.mp4", latest=j) for i, j in enumerate(bad)] + [self.row(40, "no_latest_field.mp4")]
        del rows[-1]["latest_job"]
        self.open_simulated({"assets": rows})
        self.assertEqual(self.states(), ["unavailable"] * len(rows))
        main = self.ev("document.querySelector('main').textContent")
        self.assertNotIn("stages done", main)
        self.assertNotIn("Measured", self.ev("[...document.querySelectorAll('.ref-card')].map(c => c.textContent).join('|')"))
        self.br.pump(1.0)
        self.assertEqual(len(self.requests("/wait")), 0)
        self.assertEqual(self.ev("[...document.querySelectorAll('#ref-filter option')].map(o => o.textContent).join('|')"),
                         f"All ({len(rows)})|Status unavailable ({len(rows)})")

    def test_e2_legitimate_producer_states_are_admitted(self):
        ok = [job(J1, "processing", ()),                                     # before the first stage: "starting"
              job(J2, "processing", STAGES),                                 # after the last: "storing"
              job(J3, "failed", STAGES[:3], stage=STAGES[3], error="interrupted: the application stopped (simulated)"),
              job("jb_" + "4" * 16, "cancelled", ()),                        # cancelled before start
              job("jb_" + "5" * 16, "failed", (), stage="starting", error="x" * 1000),  # pre-start quota failure, long text
              job("jb_" + "6" * 16, "completed", STAGES[:6])]                # runner may miss the last stage line
        rows = [self.row(i + 1, f"ok{i}.mp4", latest=j) for i, j in enumerate(ok)]
        self.open_simulated({"assets": rows})
        self.assertEqual(self.states(), ["processing", "processing", "failed", "cancelled", "failed", "completed"])
        cards = self.ev("[...document.querySelectorAll('.ref-card')].map(c => c.textContent)")
        self.assertIn("0 of 7 stages done · now: Starting", cards[0])
        self.assertIn("7 of 7 stages done · now: Storing results", cards[1])
        err = self.ev(f"document.querySelector('[data-asset=\"{aid(5)}\"] .error-text').textContent")
        self.assertEqual(err, "x" * 300 + "…")
        held = self.paused(f"/jobs/{J1}/wait")  # first admitted active row only
        self.assertIn("since=processing%3A0", held["params"]["request"]["url"])
        self.br.pump(1.0)
        self.assertEqual(len(self.requests("/wait")), 1)

    # ---------- A4: thumbnail relation ----------
    def test_f_thumbnail_relations(self):
        T = lambda jid, k=12, ext="jpg": {"job_id": jid, "name": f"f{k:06d}.{ext}", "frame": k}  # noqa: E731
        rows = [
            self.row(1, "current.mp4", latest=job(J1, "completed", STAGES), thumb=T(J1)),
            self.row(2, "prior.mp4", latest=job(J2, "failed", STAGES[:3], error="simulated"), thumb=T(J1)),
            self.row(3, "unknown.mp4", latest={"id": "bad"}, thumb=T(J1)),
            self.row(4, "same_job_queued.mp4", latest=job(J1, "queued"), thumb=T(J1)),
            self.row(5, "same_job_processing.mp4", latest=job(J1, "processing", STAGES[:1]), thumb=T(J1)),
            self.row(6, "other_completed.mp4", latest=job(J2, "completed", STAGES), thumb=T(J1)),
            self.row(7, "no_latest.mp4", latest=None, thumb=T(J1)),
            self.row(8, "frame_mismatch.mp4", latest=job(J1, "completed", STAGES), thumb={"job_id": J1, "name": "f000013.jpg", "frame": 12}),
            self.row(9, "bad_ext.mp4", latest=job(J1, "completed", STAGES), thumb={"job_id": J1, "name": "f000012.gif", "frame": 12}),
            self.row(10, "path.mp4", latest=job(J1, "completed", STAGES), thumb={"job_id": J1, "name": "../f000012.jpg", "frame": 12}),
            self.row(11, "str_frame.mp4", latest=job(J1, "completed", STAGES), thumb={"job_id": J1, "name": "f000012.jpg", "frame": "12"}),
            self.row(12, "absent.mp4", latest=job(J1, "completed", STAGES), thumb=None),
        ]
        extra = [{"urlPattern": "*/frames/*", "requestStage": "Request"}]
        self.open_simulated({"assets": rows}, extra=extra)
        self.assertEqual(self.thumbs(), ["current", "prior", "unknown", "conflict", "conflict", "conflict", "conflict",
                                         "invalid", "invalid", "invalid", "invalid", "none"])
        self.assertEqual(self.ev("document.querySelectorAll('.ref-card img').length"), 3)
        self.assertIsNotNone(self.ev(f"document.querySelector('[data-asset=\"{aid(2)}\"] [data-thumb-prior]')"))
        self.assertIsNotNone(self.ev(f"document.querySelector('[data-asset=\"{aid(3)}\"] [data-thumb-unknown]')"))
        self.assertIsNone(self.ev(f"document.querySelector('[data-asset=\"{aid(1)}\"] [data-thumb-prior], [data-asset=\"{aid(1)}\"] [data-thumb-unknown]')"))
        # exact URL; one success, one failure; no retry and no inferred cause
        base = f"/api/brands/{self.A}/projects/{self.pA}/assets"
        ok = self.paused(f"{base}/{aid(1)}/jobs/{J1}/frames/f000012.jpg")
        self.fulfil(ok, 200, raw=PNG_1PX, ctype="image/png")
        bad = self.paused(f"{base}/{aid(2)}/jobs/{J1}/frames/f000012.jpg")
        self.fulfil(bad, 404, {"error": "simulated"})
        self.br.wait(f"document.querySelector('[data-asset=\"{aid(2)}\"] [data-thumb-error]')", 10)
        self.br.wait(f"document.querySelector('[data-asset=\"{aid(1)}\"] img').naturalWidth === 1", 10)
        self.assertEqual(self.ev(f"document.querySelector('[data-asset=\"{aid(2)}\"] [data-thumb-error]').textContent"), "Frame image unavailable")
        self.br.pump(1.0)
        for n in (1, 2):
            self.assertEqual(len(self.requests(f"{base}/{aid(n)}/jobs/{J1}/frames/f000012.jpg")), 1)
        for n in range(4, 13):
            self.assertEqual(len(self.requests(f"{base}/{aid(n)}/")), 0)
        text = self.ev(f"document.querySelector('[data-asset=\"{aid(2)}\"]').textContent").lower()
        for word in ("withdrawn", "missing", "deleted"):
            self.assertNotIn(word, text)

    # ---------- A6/A7/L8: wait once; filtering is local and does not touch it ----------
    def test_g_search_filter_local_with_active_wait(self):
        rows = [self.row(1, "Harbour_dawn.mp4", latest=job(J1, "processing", STAGES[:2])),
                self.row(2, "harbour_dusk.mp4", latest=None),
                self.row(3, "market_walk.mp4", latest=job(J2, "failed", STAGES[:1], error="simulated")),
                self.row(4, "market_close.mp4", latest=job(J3, "completed", STAGES)),
                self.row(5, "market_late.mp4", latest=job("jb_" + "4" * 16, "cancelled", ())),
                self.row(6, "market_odd.mp4", latest={"id": "odd"})]
        self.open_simulated({"assets": rows})
        held = self.paused(f"/jobs/{J1}/wait")
        self.assertIn("since=processing%3A2", held["params"]["request"]["url"])
        self.assertEqual(self.ev("[...document.querySelectorAll('#ref-filter option')].map(o => o.textContent).join('|')"),
                         "All (6)|Processing (1)|Measured (1)|Failed (1)|Cancelled (1)|Not analysed (1)|Status unavailable (1)")
        self.br.pump(0.5)
        before = len([e for e in self.br.events if e.get("method") == "Network.requestWillBeSent"])
        nav = self.ev("document.getElementById('main').dataset.nav")
        visible = "[...document.querySelectorAll('.ref-card')].filter(e => e.style.display !== 'none').map(e => e.dataset.asset)"
        self.br.type_into("#ref-search", "HARBOUR")
        self.assertEqual(self.ev(visible), [aid(1), aid(2)])  # producer order kept, case-insensitive
        self.set_filter("processing")
        self.assertEqual(self.ev(visible), [aid(1)])
        self.set_filter("unavailable")
        self.assertEqual(self.ev(visible), [])
        self.assertEqual(self.ev("getComputedStyle(document.querySelector('[data-testid=ref-library-nomatch]')).display"), "block")
        self.assertNotIn("No reference videos in this project yet.", self.ev("document.querySelector('main').textContent"))
        self.clear_search()
        self.assertEqual(self.ev(visible), [aid(6)])
        self.set_filter("cancelled")
        self.assertEqual(self.ev(visible), [aid(5)])
        self.set_filter("all")
        self.assertEqual(self.ev(visible), [aid(n) for n in range(1, 7)])
        self.br.pump(0.5)
        after = [e for e in self.br.events if e.get("method") == "Network.requestWillBeSent"][before:]
        self.assertEqual([e["params"]["request"]["url"] for e in after if "/frames/" not in e["params"]["request"]["url"]], [])
        self.assertEqual(len(self.requests("/wait")), 1)  # the one initial wait; not restarted
        self.assertEqual(self.ev("document.getElementById('main').dataset.nav"), nav)  # no re-render
        self.assertEqual(self.ev("Object.keys(localStorage).filter(k => /ref|search|filter/i.test(k)).length"), 0)

    # ---------- A5: late replies after a workspace or project switch; detached handlers ----------
    def test_h_late_reply_after_workspace_switch(self):
        rows = [self.row(1, "lumen_only.mp4", latest=job(J1, "queued"))]
        self.arm(self.A, self.pA)
        self.br.navigate(f"{self.server.origin}/{self.ref_hash(self.A, self.pA)}")
        ev = self.paused(f"/projects/{self.pA}/assets")
        self.br.navigate(f"{self.server.origin}/{self.ref_hash(self.B, self.pB)}")  # explicit deep link: real switch to B
        self.br.wait_route(self.ref_hash(self.B, self.pB))
        self.assertEqual(self.ev("state.ws"), self.B)
        nav = self.ev("state.nav")
        self.fulfil(ev, 200, {"assets": rows})
        self.br.pump(1.5)
        self.assertNotIn("lumen_only", self.ev("document.querySelector('main').textContent"))
        self.assertEqual(self.ev("state.nav"), nav)
        self.assertEqual(len(self.requests("/wait")), 0)

    def test_i_late_reply_after_project_switch(self):
        rows = [self.row(1, "autumn_only.mp4", latest=job(J1, "queued"))]
        self.arm(self.A, self.pA)
        self.br.navigate(f"{self.server.origin}/{self.ref_hash(self.A, self.pA)}")
        ev = self.paused(f"/projects/{self.pA}/assets")
        self.br.navigate(f"{self.server.origin}/{self.ref_hash(self.A, self.pA2)}")
        self.br.wait_route(self.ref_hash(self.A, self.pA2))
        nav = self.ev("state.nav")
        self.fulfil(ev, 200, {"assets": rows})
        self.br.pump(1.5)
        self.assertNotIn("autumn_only", self.ev("document.querySelector('main').textContent"))
        self.assertEqual(self.ev("state.nav"), nav)
        self.assertEqual(len(self.requests("/wait")), 0)

    def test_j_detached_controls_and_image_handler(self):
        T = {"job_id": J1, "name": "f000012.jpg", "frame": 12}
        rows = [self.row(1, "keep.mp4", latest=job(J1, "completed", STAGES), thumb=T), self.row(2, "other.mp4", latest=None)]
        self.open_simulated({"assets": rows}, extra=[{"urlPattern": "*/frames/*", "requestStage": "Request"}])
        frame = self.paused(f"/assets/{aid(1)}/jobs/{J1}/frames/f000012.jpg")  # held while the page goes away
        self.ev("window.__rl = { s: document.querySelector('#ref-search'), cards: [...document.querySelectorAll('.ref-card')],"
                " card: document.querySelector('[data-asset=\"%s\"]') }" % aid(1))
        self.settle_away("#/partner", release=False)  # Fetch still on: the frame stays held
        try:
            self.fulfil(frame, 404, {"error": "simulated"})
        except Exception:  # noqa: BLE001 - the browser may have cancelled the detached image request
            pass
        self.br.pump(1.0)
        self.assertIsNone(self.ev("window.__rl.card.querySelector('[data-thumb-error]')"))  # no-op when not owned
        self.ev("(() => { window.__rl.s.value = 'keep'; window.__rl.s.dispatchEvent(new Event('input')); })()")
        self.assertEqual(self.ev("window.__rl.cards.map(c => c.style.display).join(',')"), ",")  # handler was a no-op
        self.assertIsNone(self.ev("document.querySelector('.ref-card')"))


if __name__ == "__main__":
    unittest.main()
