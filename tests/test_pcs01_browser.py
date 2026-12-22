"""CW-PARALLEL-PARTNER-CONTEXT-SNAPSHOT-01 (docs/PCS01_ACCEPTANCE.md P1-P13).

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
        return [e["params"]["request"]["url"] for e in self.br.events if e.get("method") == "Network.requestWillBeSent"
                and e["params"]["request"]["method"] not in ("GET", "HEAD", "OPTIONS")]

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
        self.assertEqual(self.writes(), [])
        self.assertFalse([e for e in self.br.events if e.get("method") == "Network.requestWillBeSent"
                          and any(k in e["params"]["request"]["url"] for k in ("/frames/", "/wait", "/runtime/call"))])

    def test_b_projectless_workspace(self):
        self.open(self.C)
        self.assertTrue(self.ev("!!document.querySelector('[data-testid=pcs-no-project]')"))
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
        bad = {**good, "positioning": 123, "audience": "", "palette": [{"name": "Ok (fictional)", "hex": "#112233"}, {"hex": "#000000"}, "x"],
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
        rows = [r(1, "one.mp4", {"state": "completed"}), r(9, "dup.mp4"), r(2, "two.mp4", {"state": ["queued"]}),
                r(3, "foreign.mp4", b=self.B), r(4, "otherproj.mp4", p=self.pB), r(5, "   "), r(6, "bad-id.mp4", i="as_x"),
                r(9, "dup.mp4"), r(7, "three.mp4", {"state": "failed"}), r(8, "four.mp4"), r(10, "five.mp4", {"state": "queued"})]
        self.open_refs(200, {"assets": rows})  # SIMULATED rows
        shown = self.ev("[...document.querySelectorAll('[data-pcs-asset]')].map(a => [a.dataset.pcsAsset, a.querySelector('.tag').textContent])")
        self.assertEqual(shown, [[aid(1), "Measured"], [aid(2), "Status unknown"], [aid(7), "Failed"], [aid(8), "Not analysed"]])
        self.assertIn("6 records could not be shown", self.text("[data-testid=pcs-refs-omitted]"))
        main = self.ev("document.querySelector('main').innerHTML")
        for leak in ("foreign.mp4", "otherproj.mp4", "dup.mp4", "bad-id.mp4", aid(3), aid(4)):
            self.assertNotIn(leak, main)
        self.assertIn("5 shown, more may exist", self.text("[data-testid=open-references]"))
        self.assertFalse(self.gets("/frames/"))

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


if __name__ == "__main__":
    unittest.main()
