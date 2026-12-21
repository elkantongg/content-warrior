"""CW-PARALLEL-REFERENCE-LIBRARY-CONTINUITY-01 (docs/RLC01_ACCEPTANCE.md L1-L11): reference library rows.

AUTHORED ONLY - NOT EXECUTED (task cap: 0 runtime/test/browser). No pass is claimed.
Brands and projects are FICTIONAL and created through the real producer. No upload, video or analysis is run.
Every row-bearing list below is a SIMULATED reply (CDP Fetch.fulfillRequest on the assets GET only); the
genuine empty list comes from the real producer. Frame image requests reach the real server, which 404s for
the simulated job ids (a real failed thumbnail, cause not inferred). Wait requests for simulated active jobs
are held paused (never continued) so the shared waitForJob cannot loop; they are failed at teardown.
"""
import base64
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


def job(jid, st, done=(), stage=None, error=None):
    return {"id": jid, "state": st, "stage": stage, "stages_done": list(done), "error": error,
            "created_at": "2026-12-01T10:00:00Z", "finished_at": None}


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class ReferenceLibrary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="cw-rlc01-")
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

    def tearDown(self):  # verified teardown: release every held request, leave the page
        br = self.br
        for e in [e for e in br.events if e.get("method") == "Fetch.requestPaused"]:
            try:
                br.send("Fetch.failRequest", {"requestId": e["params"]["requestId"], "errorReason": "Aborted"})
            except Exception:  # already continued or fulfilled
                pass
        br.send("Fetch.disable")
        br.navigate(f"{self.server.origin}/#/partner")
        br.wait_route("#/partner")
        br.events.clear()

    # ---------- helpers ----------
    def list_url(self, b, p):
        return f"*/api/brands/{b}/projects/{p}/assets"

    def arm(self, b, p, extra=()):
        """Arm interception BEFORE navigation: assets GET of the exact scope, plus waits (held), plus extra."""
        pats = [{"urlPattern": self.list_url(b, p), "requestStage": "Request"},
                {"urlPattern": "*/jobs/*/wait*", "requestStage": "Request"}, *extra]
        self.br.events.clear()
        self.br.send("Fetch.enable", {"patterns": pats})

    def paused(self, needle, timeout=10, taken=()):
        t0 = time.time()
        while time.time() - t0 < timeout:
            self.br.pump(0.1)
            for e in self.br.events:
                if e.get("method") == "Fetch.requestPaused" and needle in e["params"]["request"]["url"] \
                        and e["params"]["requestId"] not in taken:
                    return e
        self.fail(f"request {needle} was not intercepted")

    def fulfil(self, ev, status=200, body=None, raw=None):
        data = raw if raw is not None else json.dumps(body).encode()
        self.br.send("Fetch.fulfillRequest", {"requestId": ev["params"]["requestId"], "responseCode": status,
                                              "responseHeaders": [{"name": "Content-Type", "value": "application/json"}],
                                              "body": base64.b64encode(data).decode()})

    def requests(self, needle, method="GET"):
        return [e for e in self.br.events if e.get("method") == "Network.requestWillBeSent"
                and needle in e["params"]["request"]["url"] and e["params"]["request"]["method"] == method]

    def open_simulated(self, b, p, body, status=200, raw=None):
        self.arm(b, p)
        self.br.navigate(f"{self.server.origin}/#/references?brand={b}&project={p}")
        self.fulfil(self.paused(f"/projects/{p}/assets"), status, body, raw)
        self.br.wait("document.querySelector('[data-testid=dropzone]') && "
                     "(document.querySelector('[data-testid=ref-library]') || document.querySelector('[data-testid=ref-library-unavailable]')"
                     " || document.querySelector('[data-testid=ref-library-omitted]') || document.querySelector('.block .empty'))")
        self.br.pump(0.5)

    def row(self, n, name, latest=None, thumb=None, media=None, b=None, p=None, nbytes=4_000_000):
        return {"id": aid(n), "brand_id": b or self.A, "project_id": p or self.pA, "kind": "reference_video",
                "original_filename": name, "container": "mp4", "bytes": nbytes, "media": media if media is not None else dict(MEDIA),
                "latest_job": latest, "thumbnail": thumb, "created_at": "2026-12-01T10:00:00Z"}

    def ev(self, js):
        return self.br.eval(js)

    def cards(self):
        return self.ev("[...document.querySelectorAll('.ref-card[data-asset]')].map(e => e.dataset.asset)")

    # ---------- L3: genuine empty from the real producer ----------
    def test_a_real_empty_library(self):
        self.br.events.clear()
        self.br.navigate(f"{self.server.origin}/#/references?brand={self.A}&project={self.pA}")
        self.br.wait("document.querySelector('[data-testid=dropzone]') && document.querySelector('.block .empty')")
        self.br.pump(0.5)
        self.assertEqual(self.ev("[...document.querySelectorAll('.block .empty')].map(e => e.textContent).join('|')"),
                         "No reference videos in this project yet.")
        self.assertIsNone(self.ev("document.querySelector('[data-testid=ref-library-unavailable]')"))
        self.assertIsNone(self.ev("document.querySelector('#ref-search')"))
        self.assertEqual(len(self.requests(f"/projects/{self.pA}/assets")), 1)
        self.assertEqual(len(self.requests("/wait")), 0)

    # ---------- L1: unavailable is not empty ----------
    def test_b_unavailable_envelopes_are_not_empty(self):
        for status, body, raw in [(200, {"assets": None}, None), (200, {}, None), (200, None, b"not json"), (500, {"error": "simulated"}, None)]:
            with self.subTest(status=status, body=body, raw=raw):
                self.open_simulated(self.A, self.pA, body, status, raw)
                self.assertIsNotNone(self.ev("document.querySelector('[data-testid=ref-library-unavailable]')"))
                self.assertNotIn("No reference videos in this project yet.", self.ev("document.querySelector('main').textContent"))
                self.assertIsNotNone(self.ev("document.querySelector('[data-testid=dropzone]')"))
                self.assertEqual(self.cards(), [])
                self.tearDown()

    # ---------- L2/L7: rejected rows show nothing and never wait ----------
    def test_c_invalid_duplicate_foreign_rows_hidden(self):
        good = self.row(1, "good_take.mp4", latest=job(J1, "completed", STAGES))
        dup1 = self.row(2, "dup_a.mp4", latest=job(J2, "queued"))
        dup2 = self.row(2, "dup_b.mp4", latest=job(J2, "queued"))
        foreign_p = self.row(3, "other_project.mp4", p=self.pA2, latest=job(J3, "processing", STAGES[:2], "decode_measure"))
        foreign_b = self.row(4, "other_brand.mp4", b=self.B, p=self.pB)
        bad_id = dict(self.row(5, "bad_id.mp4"), id="as_XYZ")
        no_name = self.row(6, "  ")
        self.open_simulated(self.A, self.pA, {"assets": [good, dup1, dup2, foreign_p, foreign_b, bad_id, no_name, None, 7]})
        self.assertEqual(self.cards(), [aid(1)])
        self.assertIn("8 records could not be shown", self.ev("document.querySelector('[data-testid=ref-library-omitted]').textContent"))
        text = self.ev("document.querySelector('main').textContent")
        for leaked in ("dup_a", "dup_b", "other_project", "other_brand", "bad_id"):
            self.assertNotIn(leaked, text)
        self.assertEqual(self.ev(f"document.querySelectorAll('a[href*=\"{aid(2)}\"], a[href*=\"{aid(3)}\"], a[href*=\"{aid(4)}\"]').length"), 0)
        self.assertEqual(len(self.requests("/wait")), 0)  # queued/processing rows were rejected: no wait
        self.assertEqual(len(self.requests("/frames/")), 0)

    def test_c2_all_rows_rejected_is_not_empty(self):
        self.open_simulated(self.A, self.pA, {"assets": [self.row(1, "x.mp4", p=self.pA2)]})
        self.assertIsNotNone(self.ev("document.querySelector('[data-testid=ref-library-omitted]')"))
        self.assertNotIn("No reference videos in this project yet.", self.ev("document.querySelector('main').textContent"))

    # ---------- L4 ----------
    def test_d_partial_metadata_reads_unknown(self):
        r = self.row(1, "partial.mov", media={"display_width": "1280", "fps": None, "duration_s": -1}, nbytes=0)
        self.open_simulated(self.A, self.pA, {"assets": [r]})
        meta = self.ev(f"document.querySelector('[data-asset=\"{aid(1)}\"] .meta').textContent")
        self.assertEqual(meta, "size unknown · fps unknown · duration unknown · size on disk unknown · audio unknown")
        self.assertNotIn("no audio", meta)

    # ---------- L5/L6: latest status vs earlier frame; real thumbnail failure ----------
    def test_e_prior_frame_and_failed_thumbnail(self):
        thumb = {"job_id": J1, "name": "f000012.jpg", "frame": 12}
        r = self.row(1, "recut.mp4", latest=job(J2, "failed", STAGES[:3], error="simulated decode failure"), thumb=thumb)
        self.open_simulated(self.A, self.pA, {"assets": [r]})
        card = f"[data-asset=\"{aid(1)}\"]"
        self.assertEqual(self.ev(f"document.querySelector('{card} .tag').dataset.jobState"), "failed")
        self.assertIsNotNone(self.ev(f"document.querySelector('{card} [data-thumb-prior]')"))
        self.br.wait(f"document.querySelector('{card} [data-thumb-error]')", 10)  # real server 404 for the simulated job
        self.assertEqual(self.ev(f"document.querySelector('{card} [data-thumb-error]').textContent"), "Frame image unavailable")
        self.br.pump(1.0)
        self.assertEqual(len(self.requests(f"/jobs/{J1}/frames/f000012.jpg")), 1)  # no retry
        for word in ("withdrawn", "missing", "deleted"):
            self.assertNotIn(word, self.ev(f"document.querySelector('{card}').textContent").lower())

    def test_f_malformed_latest_job_is_unavailable_and_never_waits(self):
        bad = {"id": "jb_nothex", "state": "queued", "stages_done": [], "stage": None, "error": None}
        weird = job(J2, "processing", ["probe", "__proto__"], "probe")
        bad_thumb = {"job_id": J1, "name": "../x.jpg", "frame": 1}
        self.open_simulated(self.A, self.pA, {"assets": [self.row(1, "a.mp4", latest=bad, thumb=bad_thumb), self.row(2, "b.mp4", latest=weird)]})
        self.assertEqual(self.ev("[...document.querySelectorAll('.ref-card .tag')].map(t => t.dataset.jobState).join(',')"), "unavailable,unavailable")
        self.assertIsNone(self.ev("document.querySelector('.ref-card img')"))
        self.br.pump(1.0)
        self.assertEqual(len(self.requests("/wait")), 0)
        self.assertEqual(len(self.requests("/frames/")), 0)

    # ---------- L7: baseline one wait for a valid active job ----------
    def test_g_valid_active_job_waits_once(self):
        rows = [self.row(1, "first_active.mp4", latest=job(J1, "processing", STAGES[:2], "decode_measure")),
                self.row(2, "second_active.mp4", latest=job(J2, "queued"))]
        self.open_simulated(self.A, self.pA, {"assets": rows})
        held = self.paused(f"/jobs/{J1}/wait")  # held, never continued
        self.assertIn("since=processing%3A2", held["params"]["request"]["url"])
        self.br.pump(1.0)
        self.assertEqual(len(self.requests("/wait")), 1)
        self.assertEqual(len(self.requests(f"/jobs/{J2}/wait")), 0)

    # ---------- L8: local search and filter ----------
    def test_h_search_and_filter_are_local(self):
        rows = [self.row(1, "Harbour_dawn.mp4", latest=job(J1, "completed", STAGES)),
                self.row(2, "harbour_dusk.mp4", latest=None),
                self.row(3, "market_walk.mp4", latest=job(J2, "failed", STAGES[:1], error="simulated")),
                self.row(4, "market_close.mp4", latest=job(J3, "completed", STAGES))]
        self.open_simulated(self.A, self.pA, {"assets": rows})
        self.assertEqual(self.ev("[...document.querySelectorAll('#ref-filter option')].map(o => o.textContent).join('|')"),
                         "All (4)|Measured (2)|Failed (1)|Not analysed (1)")
        self.br.pump(0.5)
        before = len([e for e in self.br.events if e.get("method") == "Network.requestWillBeSent"])
        nav = self.ev("document.getElementById('main').dataset.nav")
        visible = "[...document.querySelectorAll('.ref-card')].filter(e => e.style.display !== 'none').map(e => e.dataset.asset)"
        self.br.type_into("#ref-search", "HARBOUR")
        self.assertEqual(self.ev(visible), [aid(1), aid(2)])  # producer order kept, case-insensitive
        self.ev("(() => { const f = document.querySelector('#ref-filter'); f.value = 'completed'; f.dispatchEvent(new Event('change')); })()")
        self.assertEqual(self.ev(visible), [aid(1)])
        self.br.type_into("#ref-search", "nothing-here")
        self.assertEqual(self.ev(visible), [])
        self.assertEqual(self.ev("getComputedStyle(document.querySelector('[data-testid=ref-library-nomatch]')).display"), "block")
        self.assertNotIn("No reference videos in this project yet.", self.ev("document.querySelector('main').textContent"))
        self.br.type_into("#ref-search", "")
        self.ev("(() => { const f = document.querySelector('#ref-filter'); f.value = 'all'; f.dispatchEvent(new Event('change')); })()")
        self.assertEqual(self.ev(visible), [aid(1), aid(2), aid(3), aid(4)])
        self.br.pump(0.5)
        after = len([e for e in self.br.events if e.get("method") == "Network.requestWillBeSent"])
        self.assertEqual(after, before)  # no request of any kind
        self.assertEqual(self.ev("document.getElementById('main').dataset.nav"), nav)  # no re-render
        self.assertEqual(self.ev("Object.keys(localStorage).filter(k => /ref|search|filter/i.test(k)).length"), 0)

    # ---------- L9: stale reply and detached handlers ----------
    def test_i_stale_reply_and_detached_controls(self):
        rows = [self.row(1, "lumen_only.mp4", latest=job(J1, "queued"))]
        self.arm(self.A, self.pA)
        self.br.navigate(f"{self.server.origin}/#/references?brand={self.A}&project={self.pA}")
        ev = self.paused(f"/projects/{self.pA}/assets")
        self.br.click(f"[data-ws='{self.B}']")  # real workspace switch while A's list is held
        self.br.wait(f"document.body.dataset.workspace === '{self.B}' && location.hash.includes('brand={self.B}') && "
                     "document.querySelector('[data-testid=dropzone]')")
        self.fulfil(ev, 200, {"assets": rows})
        self.br.pump(1.5)
        self.assertNotIn("lumen_only", self.ev("document.querySelector('main').textContent"))
        self.assertEqual(len(self.requests("/wait")), 0)
        # detached controls: build a page with tools, keep its nodes, navigate, then fire their handlers
        self.tearDown()
        self.open_simulated(self.A, self.pA, {"assets": [self.row(1, "keep.mp4", latest=None), self.row(2, "other.mp4", latest=None)]})
        self.ev("window.__rl = { s: document.querySelector('#ref-search'), cards: [...document.querySelectorAll('.ref-card')] }")
        self.br.navigate(f"{self.server.origin}/#/partner")
        self.br.wait_route("#/partner")
        self.ev("(() => { window.__rl.s.value = 'keep'; window.__rl.s.dispatchEvent(new Event('input')); })()")
        self.assertEqual(self.ev("window.__rl.cards.map(c => c.style.display).join(',')"), ",")  # handler was a no-op


if __name__ == "__main__":
    unittest.main()
