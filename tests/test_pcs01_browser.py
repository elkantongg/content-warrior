"""CW-PARALLEL-PARTNER-CONTEXT-SNAPSHOT-01/-02 (docs/PCS01_ACCEPTANCE.md P1-P13, amendment Q1-Q11).

AUTHORED ONLY - NOT EXECUTED (task cap: 0 runtime/test/syntax/browser). No pass is claimed.
Brands and projects are FICTIONAL and created through the real producer (REAL PRODUCER rows below). No upload, video,
analysis or inference. Every malformed or failing reply is SIMULATED: the exact GET is intercepted at the Request stage
(CDP Fetch) and answered with Fetch.fulfillRequest, so the server never sees it. Positive asset rows are simulated only
(no safe synthetic producer asset exists without an upload). Interception patterns are exact per scope; each test settles
on a different route, continues any still-paused request and disables Fetch in tearDown.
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

PAL_A = [{"name": "Leaf (fictional)", "hex": "#2E7D5B", "role": "primary"}, {"name": "Clay (fictional)", "hex": "#B5523B"}]
FORBIDDEN = ("/frames/", "/thumbnail", "/wait", "/runtime", "/consult", "/model")  # Q11: full-URL substrings


def jid(n):
    return "jb_" + f"{n:016x}"


def aid(n):
    return "as_" + f"{n:016x}"


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class PartnerContextSnapshot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="cw-pcs01-")
        cls.server = Server(cls.tmp)
        cls.c = Client(cls.server)
        cls.c.login()
        c = cls.c  # REAL PRODUCER setup (fictional data)
        cls.A = c.call("POST", "/api/brands", {"name": "Lumen Tea House (fictional)", "positioning": "Slow tea rituals (fictional A).",
                                               "tone_of_voice": "", "palette": PAL_A,
                                               "typography": [{"role": "Heading", "family": "Fictional Serif"}],
                                               "content_pillars": [{"title": "Harvest stories (fictional)"}]})[1]["id"]
        cls.B = c.call("POST", "/api/brands", {"name": "Orrin Bicycles (fictional)", "positioning": "Trail grit (fictional B)."})[1]["id"]
        cls.C = c.call("POST", "/api/brands", {"name": "Empty Studio (fictional)"})[1]["id"]
        cls.pA = c.call("POST", f"/api/brands/{cls.A}/projects", {"name": "Autumn teaser (fictional)",
                                                                  "creative_direction": "Warm steam, close hands (fictional)."})[1]["id"]
        cls.pB = c.call("POST", f"/api/brands/{cls.B}/projects", {"name": "Trail reel (fictional)",
                                                                  "creative_direction": "Mud and speed (fictional B)."})[1]["id"]
        cls.br = Browser()
        cls.br.navigate(new_link(cls.tmp))
        cls.br.wait("document.querySelector('#nav a')")
        cls.br.send("Network.enable")

    @classmethod
    def tearDownClass(cls):
        cls.br.close()
        cls.server.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def setUp(self):
        self.handled = set()
        self.settle("#/settings")
        self.br.events.clear()

    def tearDown(self):
        self.settle("#/settings")
        self.br.send("Fetch.disable")
        self.br.events.clear()

    # ---------- helpers ----------
    def settle(self, hash_):
        self.br.navigate(f"{self.server.origin}/{hash_}")
        t0 = time.time()
        while not self.br.eval(f"location.hash === {json.dumps(hash_)} && state.shownHash === {json.dumps(hash_)}"
                               " && document.querySelector('main').dataset.nav === String(state.nav)"):
            self.continue_paused()
            if time.time() - t0 > 30:
                self.fail(f"route {hash_} did not settle")
            self.br.pump(0.1)

    def continue_paused(self):
        for e in [e for e in self.br.events if e.get("method") == "Fetch.requestPaused"]:
            rid = e["params"]["requestId"]
            if rid in self.handled:
                continue
            self.handled.add(rid)
            try:
                self.br.send("Fetch.continueRequest", {"requestId": rid})
            except Exception:  # noqa: BLE001 - request gone with its page
                pass

    def arm(self, *paths):
        self.br.send("Fetch.enable", {"patterns": [{"urlPattern": f"*{p}", "requestStage": "Request"} for p in paths]})

    def paused(self, path, timeout=10):
        t0 = time.time()
        while time.time() - t0 < timeout:
            self.br.pump(0.1)
            for e in self.br.events:
                if e.get("method") == "Fetch.requestPaused" and e["params"]["request"]["url"].endswith(path) \
                        and e["params"]["requestId"] not in self.handled:
                    self.handled.add(e["params"]["requestId"])
                    return e
        self.fail(f"request {path} was not intercepted")

    def fulfil(self, ev, status=200, body=None, raw=None):
        data = raw if raw is not None else json.dumps(body).encode()
        self.br.send("Fetch.fulfillRequest", {"requestId": ev["params"]["requestId"], "responseCode": status,
                                              "responseHeaders": [{"name": "Content-Type", "value": "application/json"}],
                                              "body": base64.b64encode(data).decode()})

    def hash_(self, b, p=None):
        return f"#/partner?brand={b}" + (f"&project={p}" if p else "")

    def open(self, b, p=None):
        self.br.navigate(f"{self.server.origin}/{self.hash_(b, p)}")
        self.br.wait_route(self.hash_(b, p))
        self.br.pump(0.3)

    def gets(self, suffix):
        return [e for e in self.br.events if e.get("method") == "Network.requestWillBeSent"
                and e["params"]["request"]["method"] == "GET" and e["params"]["request"]["url"].split("?")[0].endswith(suffix)]

    def writes(self):
        return [e["params"]["request"] for e in self.br.events if e.get("method") == "Network.requestWillBeSent"
                and e["params"]["request"]["method"] not in ("GET", "HEAD", "OPTIONS")]

    def creative_writes(self):  # Q11: every non-GET except the existing route-memory PUT
        return [r["url"] for r in self.writes() if not (r["method"] == "PUT" and r["url"].split("?")[0].endswith("/api/workspace-state"))]

    def forbidden(self):
        return [e["params"]["request"]["url"] for e in self.br.events if e.get("method") == "Network.requestWillBeSent"
                and any(k in e["params"]["request"]["url"] for k in FORBIDDEN)]

    def text(self, sel):
        return self.br.eval(f"(document.querySelector({json.dumps(sel)}) || {{}}).textContent || null")

    def ev(self, js):
        return self.br.eval(js)

    def assert_partner_tools(self):  # P2: the rest of the partner page still mounts
        for sel in ("[data-testid=conversation]", "#brief-form", "[data-testid=bridge]"):
            self.assertTrue(self.ev(f"!!document.querySelector({json.dumps(sel)})"), sel)

    # ---------- REAL PRODUCER ----------
    def test_a_real_producer_values_states_and_requests(self):
        self.open(self.A, self.pA)
        ctx = self.text("[data-testid=partner-context]")
        self.assertIn("Slow tea rituals (fictional A).", ctx)
        self.assertIn("not what is sent to a model", self.text("[data-testid=pcs-disclosure]"))
        states = self.ev("[...document.querySelectorAll('[data-testid=pcs-brand] dd')].map(d => d.dataset.pcs)")
        self.assertEqual(states[:4], ["value", "empty", "empty", "empty"])  # tone/audience/preferences genuinely ''
        sw = self.ev("[...document.querySelectorAll('[data-pcs=swatch]')].map(l => l.textContent.trim())")
        self.assertEqual(sw, ["Leaf (fictional) · #2E7D5B · primary", "Clay (fictional) · #B5523B"])
        self.assertIn("Brand profile version 1", self.text("[data-testid=pcs-brand-version]"))
        self.assertEqual(self.ev("document.querySelector('[data-testid=pcs-project] a').getAttribute('href')"),
                         f"#/brand/{self.A}/project/{self.pA}")
        self.assertIn("Warm steam, close hands (fictional).", self.text("[data-testid=pcs-project]"))
        self.assertTrue(self.ev("!!document.querySelector('[data-testid=pcs-refs-empty]')"))  # genuine producer []
        self.assertNotIn("fictional B", self.ev("document.querySelector('main').textContent"))
        self.assertEqual(len(self.gets(f"/api/brands/{self.A}")), 1)
        self.assertEqual(len(self.gets(f"/api/brands/{self.A}/projects")), 1)
        self.assertEqual(len(self.gets(f"/projects/{self.pA}/assets")), 1)
        # Q11: the existing route-memory PUT is the only write. Expected count 1: setUp settled on #/settings (never
        # remembered) and the last remembered key before this first test differs from this exact route + project.
        ui = [r for r in self.writes() if r["method"] == "PUT" and r["url"].split("?")[0].endswith("/api/workspace-state")]
        self.assertEqual(len(ui), 1)
        self.assertEqual(json.loads(ui[0]["postData"]), {"active": self.A, "route": self.hash_(self.A, self.pA), "project": self.pA})
        self.assertEqual(self.creative_writes(), [])
        self.assertEqual(self.forbidden(), [])

    def test_b_projectless_workspace(self):
        self.open(self.C)
        self.assertEqual(self.text("[data-testid=pcs-no-project]"), "No project selected.")
        self.assertNotIn("applies", self.text("[data-testid=partner-context]"))
        self.assertFalse(self.gets("/assets"))
        self.assertFalse(self.ev("!!document.querySelector('[data-testid=partner-references]')"))
        self.assertTrue(self.ev("!!document.querySelector('[data-testid=conversation]')"))

    # ---------- SIMULATED brand-detail faults ----------
    def test_c_brand_failure_isolated(self):
        for status, raw in ((500, b'{"error":"simulated"}'), (404, b'{"error":"simulated"}'), (200, b"not json (simulated)")):
            with self.subTest(status=status):
                self.arm(f"/api/brands/{self.A}")
                self.br.navigate(f"{self.server.origin}/{self.hash_(self.A, self.pA)}")
                self.fulfil(self.paused(f"/api/brands/{self.A}"), status, raw=raw)
                self.br.wait_route(self.hash_(self.A, self.pA))
                self.assertTrue(self.ev("!!document.querySelector('[data-testid=pcs-brand-unavailable]')"))
                self.assertFalse(self.ev("!!document.querySelector('[data-testid=pcs-brand]')"))
                self.assert_partner_tools()
                self.assertTrue(self.ev("!!document.querySelector('[data-testid=partner-references]')"))
                self.settle("#/settings")
                self.br.send("Fetch.disable")

    def test_d_foreign_brand_reply_not_shown(self):
        foreign = self.c.call("GET", f"/api/brands/{self.B}")[1]  # real B record served for A (SIMULATED wrong scope)
        self.arm(f"/api/brands/{self.A}")
        self.br.navigate(f"{self.server.origin}/{self.hash_(self.A, self.pA)}")
        self.fulfil(self.paused(f"/api/brands/{self.A}"), 200, foreign)
        self.br.wait_route(self.hash_(self.A, self.pA))
        self.assertTrue(self.ev("!!document.querySelector('[data-testid=pcs-brand-unavailable]')"))
        main = self.ev("document.querySelector('main').innerHTML")
        self.assertNotIn("Trail grit", main)
        self.assertNotIn(f"#/brand/{self.B}", main)

    def test_e_invalid_fields_are_unreadable_not_empty(self):
        good = self.c.call("GET", f"/api/brands/{self.A}")[1]
        bad = {**good, "positioning": 123, "audience": "", "palette": [{"name": "Ok (fictional)", "hex": "#112233", "role": ""}, {"hex": "#000000"}, "x"],
               "typography": "nope", "content_pillars": [], "version": 0}
        del bad["tone_of_voice"]
        self.arm(f"/api/brands/{self.A}")
        self.br.navigate(f"{self.server.origin}/{self.hash_(self.A, self.pA)}")
        self.fulfil(self.paused(f"/api/brands/{self.A}"), 200, bad)  # SIMULATED malformed fields
        self.br.wait_route(self.hash_(self.A, self.pA))
        states = self.ev("[...document.querySelectorAll('[data-testid=pcs-brand] dd')].map(d => d.dataset.pcs)")
        self.assertEqual(states, ["unreadable", "unreadable", "empty", "empty", "value", "unreadable", "empty"])
        self.assertEqual(self.ev("document.querySelectorAll('[data-pcs=swatch]').length"), 1)
        self.assertIn("2 unreadable items", self.text("[data-pcs=omitted]"))
        self.assertFalse(self.ev("!!document.querySelector('[data-testid=pcs-brand-version]')"))

    def test_f_brand_401_propagates(self):
        self.arm(f"/api/brands/{self.A}")
        self.br.navigate(f"{self.server.origin}/{self.hash_(self.A, self.pA)}")
        self.fulfil(self.paused(f"/api/brands/{self.A}"), 401, {"error": "simulated"})
        self.br.wait("document.querySelector('main h1') && document.querySelector('main h1').textContent === 'Open the launch link'")

    # ---------- SIMULATED project-row faults ----------
    def test_g_project_row_faults(self):
        real = self.c.call("GET", f"/api/brands/{self.A}/projects")[1]["projects"]
        row = next(p for p in real if p["id"] == self.pA)
        for label, rows in (("duplicate", real + [dict(row)]), ("foreign", [{**row, "brand_id": self.B}])):
            with self.subTest(label):
                self.arm(f"/api/brands/{self.A}/projects")
                self.br.navigate(f"{self.server.origin}/{self.hash_(self.A, self.pA)}")
                self.fulfil(self.paused(f"/api/brands/{self.A}/projects"), 200, {"projects": rows})
                self.br.wait_route(self.hash_(self.A, self.pA))
                self.assertTrue(self.ev("!!document.querySelector('[data-testid=pcs-project-unavailable]')"))
                self.assertNotIn("Warm steam", self.text("[data-testid=partner-context]"))
                # Q2: the references panel builds no scoped URI, GET or link for an unverified selection
                self.assertTrue(self.ev("!!document.querySelector('[data-testid=pcs-refs-project-unavailable]')"))
                self.assertFalse(self.gets("/assets"))
                self.assertFalse(self.ev("!!document.querySelector('[data-testid=partner-references] a')"))
                # other partner consumers may still use the unverified row (disclosed limit); only the sidebar is asserted
                self.settle("#/settings")
                self.br.send("Fetch.disable")

    # ---------- SIMULATED reference list ----------
    def open_refs(self, status=200, body=None, raw=None):
        path = f"/api/brands/{self.A}/projects/{self.pA}/assets"
        self.arm(path)
        self.br.navigate(f"{self.server.origin}/{self.hash_(self.A, self.pA)}")
        self.fulfil(self.paused(path), status, body, raw)
        self.br.wait_route(self.hash_(self.A, self.pA))

    def test_h_refs_envelope_faults(self):
        for label, status, body, raw in (("bare []", 200, [], None), ("wrong envelope", 200, {"items": []}, None),
                                         ("non-JSON", 200, None, b"<html>"), ("500", 500, {"error": "simulated"}, None)):
            with self.subTest(label):
                self.open_refs(status, body, raw)
                self.assertTrue(self.ev("!!document.querySelector('[data-testid=pcs-refs-unavailable]')"))
                self.assertFalse(self.ev("!!document.querySelector('[data-testid=pcs-refs-empty]')"))
                self.assertEqual(self.ev("document.querySelector('[data-testid=open-references]').getAttribute('href')"),
                                 f"#/references?brand={self.A}&project={self.pA}")
                self.assert_partner_tools()
                self.settle("#/settings")
                self.br.send("Fetch.disable")

    def test_i_refs_rows(self):
        def r(n, name, latest=None, b=None, p=None, i=None):
            return {"id": i or aid(n), "brand_id": b or self.A, "project_id": p or self.pA, "original_filename": name, "latest_job": latest}

        def job(n, state, stage=None, done=()):  # producer-shaped latest_job projection (SIMULATED values)
            return {"id": jid(n), "state": state, "stage": stage, "stages_done": list(done), "error": None,
                    "created_at": "2026-12-01T10:00:00.000+00:00", "finished_at": None}
        full = ["probe", "frame_timestamps", "decode_measure", "detect_shots", "extract_frames", "audio", "evidence"]
        rows = [r(1, "one.mp4", job(1, "completed", None, full)), r(9, "dup.mp4"), r(2, "two.mp4", {"state": "completed"}),
                r(3, "foreign.mp4", b=self.B), r(4, "otherproj.mp4", p=self.pB), r(5, "   "), r(6, "bad-id.mp4", i="as_x"),
                r(9, "dup.mp4"), r(7, "three.mp4", job(7, "processing", "decode_measure", ["probe", "frame_timestamps"])),
                r(8, "four.mp4"), r(10, "five.mp4", job(10, "processing", "audio", ["probe"])), r(11, "x" * 256 + ".mp4")]
        self.open_refs(200, {"assets": rows})  # SIMULATED rows: 5 readable (1, 2, 7, 8, 10), 7 omitted
        shown = self.ev("[...document.querySelectorAll('[data-pcs-asset]')].map(a => [a.dataset.pcsAsset, a.querySelector('.tag').textContent])")
        self.assertEqual(shown, [[aid(1), "Measured"], [aid(2), "Status unknown"], [aid(7), "Processing"], [aid(8), "Not analysed"]])
        self.assertIn("Showing 4 of 5 readable references", self.text("[data-testid=pcs-refs-count]"))
        self.assertIn("7 records could not be shown", self.text("[data-testid=pcs-refs-omitted]"))
        self.assertEqual(self.text("[data-testid=open-references]"), "Open references")
        main = self.ev("document.querySelector('main').innerHTML")
        for leak in ("foreign.mp4", "otherproj.mp4", "dup.mp4", "bad-id.mp4", "x" * 256, aid(3), aid(4)):
            self.assertNotIn(leak, main)
        self.assertEqual(self.forbidden(), [])
        self.settle("#/settings")
        self.br.send("Fetch.disable")

    def test_i2_job_projection_states(self):  # Q7 (SIMULATED): legitimate gaps/interruptions vs malformed
        full = ["probe", "frame_timestamps", "decode_measure", "detect_shots", "extract_frames", "audio", "evidence"]

        def job(state, stage, done, i=1):
            return {"id": jid(i), "state": state, "stage": stage, "stages_done": done, "error": None, "created_at": "x", "finished_at": None}
        cases = (("queued", job("queued", None, []), "Queued"), ("starting", job("processing", "starting", []), "Processing"),
                 ("storing", job("processing", "storing", full), "Processing"),
                 ("missed middle", job("processing", "audio", ["probe", "extract_frames"]), "Processing"),
                 ("completed missed trailing", job("completed", None, full[:5]), "Measured"),
                 ("interrupted", job("failed", "detect_shots", full[:3]), "Failed"),
                 ("queued cancel", job("cancelled", None, []), "Cancelled"),
                 ("partial", {"state": "completed"}, "Status unknown"), ("bad id", job("completed", None, full) | {"id": "jb_x"}, "Status unknown"),
                 ("stage mismatch", job("processing", "probe", ["probe"]), "Status unknown"),
                 ("duplicate stage", job("completed", None, ["probe", "probe"]), "Status unknown"),
                 ("completed with stage", job("completed", "storing", full), "Status unknown"),
                 ("state array", job(["queued"], None, []), "Status unknown"), ("unknown state", job("measured", None, []), "Status unknown"))
        for label, latest, want in cases:
            with self.subTest(label):
                self.open_refs(200, {"assets": [{"id": aid(1), "brand_id": self.A, "project_id": self.pA,
                                                 "original_filename": "clip.mp4", "latest_job": latest}]})
                self.assertEqual(self.text("[data-pcs-asset] .tag"), want)
                self.settle("#/settings")
                self.br.send("Fetch.disable")

    def test_i3_all_rejected_vs_genuine_empty(self):
        self.open_refs(200, {"assets": [{"id": aid(1), "brand_id": self.B, "project_id": self.pA, "original_filename": "f.mp4", "latest_job": None}]})
        self.assertTrue(self.ev("!!document.querySelector('[data-testid=pcs-refs-none-readable]')"))
        self.assertFalse(self.ev("!!document.querySelector('[data-testid=pcs-refs-empty]')"))
        self.assertIn("1 record could not be shown", self.text("[data-testid=pcs-refs-omitted]"))
        self.assertFalse(self.ev("!!document.querySelector('[data-pcs-asset]')"))
        self.settle("#/settings")
        self.br.send("Fetch.disable")
        self.open_refs(200, {"assets": []})
        self.assertTrue(self.ev("!!document.querySelector('[data-testid=pcs-refs-empty]')"))
        self.assertEqual(self.text("[data-testid=open-references]"), "Add reference videos")

    # ---------- stale ----------
    def test_j_late_brand_reply_after_workspace_switch(self):
        self.arm(f"/api/brands/{self.A}")
        self.br.navigate(f"{self.server.origin}/{self.hash_(self.A, self.pA)}")
        held = self.paused(f"/api/brands/{self.A}")
        self.br.navigate(f"{self.server.origin}/{self.hash_(self.B, self.pB)}")
        self.br.wait_route(self.hash_(self.B, self.pB))
        self.fulfil(held, 200, self.c.call("GET", f"/api/brands/{self.A}")[1])  # late REAL A reply
        self.br.pump(0.5)
        self.assertEqual(self.ev("location.hash"), self.hash_(self.B, self.pB))
        ctx = self.text("[data-testid=partner-context]")
        self.assertIn("Trail grit (fictional B).", ctx)
        self.assertNotIn("Slow tea rituals", ctx)


    def test_k_text_unicode_and_lists(self):  # Q3/Q4 (SIMULATED brand fields over the REAL producer record)
        good = self.c.call("GET", f"/api/brands/{self.A}")[1]
        astral = "\U0001F375" * 4000  # 4000 code points, 8000 UTF-16 units: legitimate
        bad = {**good, "positioning": astral, "tone_of_voice": "ok\u0007bell", "audience": "   ", "creative_preferences": "lone \ud800",
               "palette": [{"name": "A", "hex": "#abcdef", "role": ""}, {"name": "B", "hex": "#ABCDEF"}],
               "typography": [{"role": "Body", "family": "Fictional Sans"}],  # notes absent: not displayed, not checked
               "content_pillars": [{"title": "\U0001F375" * 121}]}
        self.arm(f"/api/brands/{self.A}")
        self.br.navigate(f"{self.server.origin}/{self.hash_(self.A, self.pA)}")
        self.fulfil(self.paused(f"/api/brands/{self.A}"), 200, bad)
        self.br.wait_route(self.hash_(self.A, self.pA))
        states = self.ev("[...document.querySelectorAll('[data-testid=pcs-brand] dd')].map(d => d.dataset.pcs)")
        self.assertEqual(states, ["value", "unreadable", "unreadable", "unreadable", "unreadable", "value", "unreadable"])
        self.assertEqual(self.ev("document.querySelectorAll('[data-pcs=swatch]').length"), 0)  # lower-case hex, missing role
        self.assertEqual(self.ev("[...document.querySelectorAll('[data-pcs=omitted]')].map(e => e.textContent)"),
                         ["2 unreadable items not shown", "1 unreadable item not shown"])

    def test_l_versions_and_timestamps(self):  # Q5 (SIMULATED)
        good = self.c.call("GET", f"/api/brands/{self.A}")[1]
        for label, v, t, shown in (("real", good["version"], good["updated_at"], True), ("unsafe int", 2 ** 53, good["updated_at"], False),
                                   ("float", 1.5, good["updated_at"], False), ("string", "1", good["updated_at"], False),
                                   ("loose date", 1, "Dec 1 2026", False), ("Z suffix", 1, "2026-12-01T10:00:00.000Z", False),
                                   ("Feb 30", 1, "2026-02-30T10:00:00.000+00:00", False), ("hour 24", 1, "2026-12-01T24:00:00.000+00:00", False)):
            with self.subTest(label):
                self.arm(f"/api/brands/{self.A}")
                self.br.navigate(f"{self.server.origin}/{self.hash_(self.A, self.pA)}")
                self.fulfil(self.paused(f"/api/brands/{self.A}"), 200, {**good, "version": v, "updated_at": t})
                self.br.wait_route(self.hash_(self.A, self.pA))
                self.assertEqual(self.ev("!!document.querySelector('[data-testid=pcs-brand-version]')"), shown)
                self.settle("#/settings")
                self.br.send("Fetch.disable")

    def test_m_late_reference_reply_after_workspace_switch(self):  # Q1: held only once it reached interception
        path = f"/api/brands/{self.A}/projects/{self.pA}/assets"
        self.arm(path)
        self.br.navigate(f"{self.server.origin}/{self.hash_(self.A, self.pA)}")
        held = self.paused(path)
        self.br.navigate(f"{self.server.origin}/{self.hash_(self.B, self.pB)}")
        self.br.wait_route(self.hash_(self.B, self.pB))
        nav = self.ev("state.nav")
        self.fulfil(held, 200, {"assets": [{"id": aid(1), "brand_id": self.A, "project_id": self.pA,
                                            "original_filename": "late-a.mp4", "latest_job": None}]})  # SIMULATED late A reply
        self.br.pump(0.5)
        self.assertEqual(self.ev("location.hash"), self.hash_(self.B, self.pB))
        self.assertEqual(self.ev("document.querySelector('main').dataset.nav"), str(nav))
        main = self.ev("document.querySelector('main').innerHTML")
        self.assertNotIn("late-a.mp4", main)
        self.assertNotIn(f"#/brand/{self.A}", main)
        self.assertIn("Trail grit (fictional B).", self.text("[data-testid=partner-context]"))

    def test_n_late_brand_reply_after_project_switch(self):  # Q1: same workspace, different route
        pA2 = self.c.call("POST", f"/api/brands/{self.A}/projects", {"name": "Spring teaser (fictional)",
                                                                       "creative_direction": "Pale light (fictional A2)."})[1]["id"]
        self.arm(f"/api/brands/{self.A}")
        self.br.navigate(f"{self.server.origin}/{self.hash_(self.A, self.pA)}")
        held = self.paused(f"/api/brands/{self.A}")
        self.br.send("Fetch.disable")
        self.br.navigate(f"{self.server.origin}/{self.hash_(self.A, pA2)}")
        self.br.wait_route(self.hash_(self.A, pA2))
        nav = self.ev("state.nav")
        try:
            self.fulfil(held, 200, self.c.call("GET", f"/api/brands/{self.A}")[1])
        except Exception:  # noqa: BLE001 - the browser may have cancelled it; then no late-reply proof is claimed
            self.skipTest("held request was cancelled by the browser; late reply not exercised")
        self.br.pump(0.5)
        self.assertEqual(self.ev("document.querySelector('main').dataset.nav"), str(nav))
        self.assertIn("Pale light (fictional A2).", self.text("[data-testid=pcs-project]"))
        self.assertNotIn("Warm steam", self.text("[data-testid=partner-context]"))

if __name__ == "__main__":
    unittest.main()
