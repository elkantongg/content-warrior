"""CW-PARALLEL-BRAND-PROFILE-CONTINUITY-01/-02 (criteria: docs/BRAND_PROFILE_ACCEPTANCE.md BP1–BP12, amendment BC1–BC9, plan T1–T14, U1–U8).

AUTHORED ONLY, NEVER EXECUTED in this task (no run, syntax check or parse was authorised). Every brand is FICTIONAL.
`BrandProducer` exercises the real server/store (A2/A3) with no browser. `BrandEditPage` drives the real brand edit page;
replies are intercepted with the Chrome DevTools Fetch domain. Each method creates its own fictional brand, and teardown resolves
every paused request before Fetch is disabled (no disable-then-resume). Simulated replies are labelled as such in each method.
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

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402


class BrandProducer(unittest.TestCase):
    """T1/T2/T11: the real producer (no browser)."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="cw-bpf-")
        cls.server = Server(cls.tmp)
        cls.c = Client(cls.server)
        cls.c.login()

    @classmethod
    def tearDownClass(cls):
        cls.server.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def new(self, **kw):
        s, b = self.c.call("POST", "/api/brands", dict({"name": f"Larkspur Tea House {time.time_ns()} (fictional)"}, **kw))
        self.assertEqual(s, 201)
        return b

    def test_t2_create_version_one_normalised(self):
        b = self.new(palette=[{"name": " Leaf ", "hex": "#2e7d5b", "role": ""}])
        self.assertEqual(b["version"], 1)
        self.assertEqual(b["palette"], [{"name": "Leaf", "hex": "#2E7D5B", "role": ""}])  # producer trims and uppercases

    def test_t1_noop_changed_version_conflict(self):
        b = self.new()
        url = f"/api/brands/{b['id']}"
        s, r = self.c.call("PUT", url, {"version": 1, "name": b["name"]})
        self.assertEqual((s, r["changed_fields"], r["brand"]["version"]), (200, [], 1))  # no-op: same version, no revision
        s, r = self.c.call("PUT", url, {"version": 1, "audience": "Neighbourhood tea lovers (fictional)"})
        self.assertEqual((s, r["changed_fields"], r["brand"]["version"]), (200, ["audience"], 2))
        s, _ = self.c.call("PUT", url, {"version": 1, "audience": "Stale base (fictional)"})
        self.assertEqual(s, 409)
        self.assertEqual(self.c.call("GET", url)[1]["audience"], "Neighbourhood tea lovers (fictional)")
        self.assertEqual(len(self.c.call("GET", url + "/revisions")[1]["revisions"]), 1)

    def test_t11_real_validation_writes_nothing(self):
        b = self.new()
        url = f"/api/brands/{b['id']}"
        s, _ = self.c.call("PUT", url, {"version": 1, "palette": [{"name": "", "hex": "#123456", "role": "accent"}]})
        self.assertEqual(s, 400)
        s, _ = self.c.call("PUT", url, {"version": 1, "typography": [{"role": "", "family": "", "notes": "notes only"}]})
        self.assertEqual(s, 400)
        self.assertEqual(self.c.call("GET", url)[1]["version"], 1)
        self.assertEqual(self.c.call("GET", url + "/revisions")[1]["revisions"], [])


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class BrandEditPage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="cw-bpf-ui-")
        cls.server = Server(cls.tmp)
        cls.c = Client(cls.server)
        cls.c.login()
        cls.br = Browser()
        cls.br.navigate(new_link(cls.tmp))
        cls.br.wait("document.querySelector('#nav')", timeout=30)

    @classmethod
    def tearDownClass(cls):
        cls.br.close()
        cls.server.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def setUp(self):
        self.b = self.c.call("POST", "/api/brands", {"name": f"Orrin Bicycle Works {time.time_ns()} (fictional)",
                                                     "palette": [{"name": "Chain", "hex": "#1C1B18", "role": "primary"}]})[1]
        self.held = {}
        self.fetch_on = False

    def tearDown(self):
        for rid in list(self.held):
            self.br.send("Fetch.continueRequest", {"requestId": rid})
            self.held.pop(rid)
        if self.fetch_on:
            self.serve_others(0.3)
            self.br.send("Fetch.disable")
            self.fetch_on = False
        if self.js("!!document.querySelector('dialog[open] #dialog-cancel')"):
            self.br.click("#dialog-cancel")
            self.br.pump(0.3)
        self.js("state.leave = null; state.guards = []; state.formDirty = false; true")  # test-only reset, not product behaviour
        self.assertEqual(self.held, {})

    # ---------- helpers ----------
    def js(self, expr):
        return self.br.eval(expr)

    def url(self):
        return f"/api/brands/{self.b['id']}"

    def row(self):
        return self.c.call("GET", self.url())[1]

    def open_edit(self, bid=None):
        h = f"#/brand/{bid or self.b['id']}/edit"
        self.js(f"location.hash = {json.dumps(h)}")
        self.br.wait_route(h, timeout=30)  # the CURRENT route drew the page, not an older form
        self.br.wait("document.querySelector('#brand-form') && document.querySelector('#brand-form').isConnected", timeout=10)
        return h

    def intercept(self, method):
        self.br.events.clear()
        self.br.send("Fetch.enable", {"patterns": [{"urlPattern": f"*/api/brands*", "requestStage": "Request"}]})
        self.fetch_on = True
        self.method = method

    def events(self):
        return [e for e in self.br.events if e.get("method") == "Fetch.requestPaused"]

    def serve_others(self, seconds):
        if seconds:
            self.br.pump(seconds)
        for e in self.events():
            rid = e["params"]["requestId"]
            if rid in self.held or e.get("_done") or e["params"]["request"]["method"] in ("PUT", "POST"):
                continue
            e["_done"] = True
            self.br.send("Fetch.continueRequest", {"requestId": rid})

    def hold(self, method, n=1, timeout=10):
        t0 = time.time()
        while time.time() - t0 < timeout:
            self.br.pump(0.1)
            got = [e for e in self.events() if e["params"]["request"]["method"] == method]
            for e in got:
                self.held.setdefault(e["params"]["requestId"], e)
            self.serve_others(0)
            if len(got) >= n:
                return got[n - 1]
        self.fail(f"{method} not intercepted within {timeout}s")

    def count(self, method):
        return len([e for e in self.events() if e["params"]["request"]["method"] == method])

    def release(self, ev):
        self.held.pop(ev["params"]["requestId"], None)
        self.br.send("Fetch.continueRequest", {"requestId": ev["params"]["requestId"]})

    def fulfil(self, ev, status, obj):  # SIMULATED reply (labelled in each method that uses it)
        self.held.pop(ev["params"]["requestId"], None)
        raw = base64.b64encode(json.dumps(obj).encode()).decode() if obj is not None else ""
        self.br.send("Fetch.fulfillRequest", {"requestId": ev["params"]["requestId"], "responseCode": status,
                                              "responseHeaders": [{"name": "Content-Type", "value": "application/json"}], "body": raw})

    def status(self):
        return self.js("document.querySelector('[data-testid=brand-status]').textContent")

    def set_val(self, sel, value):
        self.js(f"(() => {{ const el = document.querySelector({json.dumps(sel)}); el.value = {json.dumps(value)}; "
                f"el.dispatchEvent(new Event('input', {{bubbles: true}})); return true; }})()")

    def add_row(self, kind):
        self.js(f"document.querySelector('[data-list={kind}]').parentElement.querySelector('.actions button').click(); true")

    def last(self, kind, k):
        return f"[data-list={kind}] .row:last-child [data-k={k}]"

    # ---------- T3 / T4 ----------
    def test_t3_incomplete_rows_refused_locally(self):
        self.open_edit()
        self.add_row("palette"); self.set_val(self.last("palette", "role"), "accent only (fictional)")
        self.add_row("typography"); self.set_val(self.last("typography", "notes"), "notes only (fictional)")
        self.add_row("content_pillars"); self.set_val(self.last("content_pillars", "description"), "description only (fictional)")
        self.intercept("PUT")
        self.js("document.querySelector('#brand-form').requestSubmit(); true")
        self.serve_others(0.5)
        self.assertEqual(self.count("PUT"), 0)
        self.assertIn("Nothing was sent", self.status())
        self.assertEqual(self.js("document.querySelectorAll('#brand-form .bpf-bad').length"), 5)  # palette name+hex, type role+family, pillar title
        self.assertEqual(self.js(f"document.querySelector({json.dumps(self.last('palette', 'role'))}).value"), "accent only (fictional)")
        self.assertEqual(self.row()["version"], 1)

    def test_t4_empty_rows_dropped(self):
        self.open_edit()
        self.add_row("palette"); self.add_row("typography"); self.add_row("values")
        self.set_val("#f-audience", "Commuting riders (fictional)")
        self.intercept("PUT")
        self.js("document.querySelector('#brand-form').requestSubmit(); true")
        ev = self.hold("PUT")
        sent = json.loads(ev["params"]["request"]["postData"])
        self.assertEqual((sent["version"], len(sent["palette"]), sent["typography"], sent["values"]), (1, 1, [], []))
        self.release(ev)
        self.br.wait_route(f"#/brand/{self.b['id']}", timeout=10)
        self.assertEqual(self.row()["version"], 2)

    # ---------- T5 ----------
    def test_t5_list_only_dirty_guards_leave(self):
        self.open_edit()
        self.js("document.querySelector('[data-list=palette] .row button').click(); true")  # Remove: no input event
        self.js("state.formDirty = false; true")  # prove the page's own snapshot guard, not the shared input flag
        self.js(f"location.hash = '#/brand/{self.b['id']}'")
        self.br.wait("!!document.querySelector('dialog[open] [data-testid=unsaved-warning]')", timeout=10)
        self.br.click("#dialog-cancel")
        self.br.wait(f"location.hash === '#/brand/{self.b['id']}/edit'", timeout=10)
        self.assertTrue(self.js("document.querySelector('#brand-form').isConnected"))
        self.assertEqual(self.js("document.querySelectorAll('[data-list=palette] .row').length"), 0)

    # ---------- T6 / T13 ----------
    def test_t6_t13_single_attempt_then_receipt(self):
        self.open_edit()
        before = self.row()
        self.set_val("#f-tone_of_voice", "Plain, warm, practical (fictional)")
        self.intercept("PUT")
        self.js("document.querySelector('#brand-form').requestSubmit(); true")
        ev = self.hold("PUT")
        self.assertTrue(self.js("[...document.querySelectorAll('#brand-form fieldset')].every(f => f.disabled)"))
        self.js("document.querySelector('#brand-form').requestSubmit(); document.querySelector('#brand-form').dispatchEvent(new Event('submit', {cancelable: true})); true")
        self.serve_others(0.5)
        self.assertEqual(self.count("PUT"), 1)
        self.release(ev)  # REAL producer reply
        self.br.wait_route(f"#/brand/{self.b['id']}", timeout=10)
        after = self.row()
        self.assertEqual((after["version"], after["ws_color"], after["ws_icon"]), (2, before["ws_color"], before["ws_icon"]))
        self.assertNotIn("ws_color", json.loads(ev["params"]["request"]["postData"]))

    # ---------- T7 ----------
    def test_t7_late_reply_after_navigation(self):
        h = self.open_edit()
        self.set_val("#f-mission", "Keep bikes on the road (fictional)")
        self.intercept("PUT")
        self.js("document.querySelector('#brand-form').requestSubmit(); true")
        ev = self.hold("PUT")
        self.js("state.leave = null; true")  # test-only: leave without the dialog while the reply is held
        self.js("location.hash = '#/projects'")
        self.serve_others(1.0)
        self.release(ev)  # REAL reply arrives after the route changed
        self.serve_others(1.0)
        self.assertEqual(self.js("location.hash"), "#/projects")
        self.assertFalse(self.js("!!document.querySelector('#brand-form')"))
        self.assertNotEqual(h, self.js("location.hash"))

    # ---------- T8 / T9 / T14 ----------
    def test_t8_real_conflict_and_compare(self):
        self.open_edit()
        self.c.call("PUT", self.url(), {"version": 1, "positioning": "<b>Repair-first</b> (fictional)"})  # another save
        self.set_val("#f-positioning", "Sell-first (fictional)")
        self.intercept("PUT")
        self.js("document.querySelector('#brand-form').requestSubmit(); true")
        ev = self.hold("PUT")
        self.release(ev)  # REAL 409
        self.br.wait("document.querySelector('[data-testid=brand-compare-btn]')", timeout=10)
        self.assertIn("this attempt wrote nothing", self.status())
        self.assertNotIn("nothing was overwritten", self.status())
        n = self.count("GET")
        self.br.click("[data-testid=brand-compare-btn]")
        g = self.hold("GET", n + 1)
        self.release(g)
        self.br.wait("document.querySelector('[data-testid=brand-compare] tr[data-field=positioning]')", timeout=10)
        cell = self.js("document.querySelector('[data-testid=brand-compare] tr[data-field=positioning]').textContent")
        self.assertIn("changed since you opened", cell)
        self.assertIn("<b>Repair-first</b>", cell)  # T14: shown as text, not markup
        self.assertFalse(self.js("!!document.querySelector('[data-testid=brand-compare] b')"))
        self.assertEqual(self.count("PUT"), 1)
        self.assertEqual(self.row()["positioning"], "<b>Repair-first</b> (fictional)")

    def test_t9_compare_malformed_reply_unreadable(self):
        self.open_edit()
        self.c.call("PUT", self.url(), {"version": 1, "story": "Founded in a shed (fictional)"})
        self.set_val("#f-story", "Founded in a garage (fictional)")
        self.intercept("PUT")
        self.js("document.querySelector('#brand-form').requestSubmit(); true")
        self.release(self.hold("PUT"))
        self.br.wait("document.querySelector('[data-testid=brand-compare-btn]')", timeout=10)
        n = self.count("GET")
        self.br.click("[data-testid=brand-compare-btn]")
        g = self.hold("GET", n + 1)
        self.fulfil(g, 200, {"id": "br_0000000000000000", "version": 9})  # SIMULATED wrong-scope / malformed reply
        self.br.wait("document.querySelector('[data-testid=brand-compare] [role=alert]')", timeout=10)
        self.assertIn("could not be read", self.js("document.querySelector('[data-testid=brand-compare]').textContent"))

    # ---------- T10 ----------
    def test_t10_lost_reply_after_commit_is_unknown(self):
        self.open_edit()
        self.set_val("#f-description", "Hand-built city bikes (fictional)")
        self.br.events.clear()
        self.br.send("Fetch.enable", {"patterns": [{"urlPattern": "*/api/brands*", "requestStage": "Response"}]})
        self.fetch_on = True
        self.js("document.querySelector('#brand-form').requestSubmit(); true")
        ev = self.hold("PUT")  # paused at RESPONSE stage: the real producer already committed
        self.assertEqual(self.row()["version"], 2)
        self.fulfil(ev, 502, None)  # SIMULATED lost reply after a real commit
        self.br.wait("document.querySelector('[data-testid=brand-status] [role=alert]')", timeout=10)
        self.assertIn("may or may not have been recorded", self.status())
        self.assertTrue(self.js("state.guards.some(g => g())"))  # unresolved attempt stays dirty
        self.assertEqual(self.js("document.querySelector('#f-description').value"), "Hand-built city bikes (fictional)")

    # ---------- T12 / U5 (amendment BC1, BC2) ----------
    def test_t12_ambiguous_create_blocks_every_post(self):
        self.js("location.hash = '#/brands/new'")
        self.br.wait_route("#/brands/new", timeout=30)
        self.set_val("#f-name", f"Quillon Paper Co {time.time_ns()} (fictional)")
        n0 = len(self.c.call("GET", "/api/brands")[1]["brands"])
        self.br.events.clear()
        self.br.send("Fetch.enable", {"patterns": [{"urlPattern": "*/api/brands", "requestStage": "Response"}]})
        self.fetch_on = True
        self.js("document.querySelector('#brand-form').requestSubmit(); true")
        ev = self.hold("POST")
        self.fulfil(ev, 200, {"unexpected": True})  # SIMULATED malformed reply after a REAL create
        self.br.wait("document.querySelector('[data-testid=brand-status] [role=alert]')", timeout=10)
        self.assertIn("Creating again from this form is blocked", self.status())
        self.assertFalse(self.js("!!document.querySelector('[data-testid=brand-create-again]')"))  # BC1: control removed
        self.assertNotIn("br_", self.status())  # no invented or unverified id
        self.js("const f = document.querySelector('#brand-form'); f.requestSubmit(); "
                "f.dispatchEvent(new Event('submit', {cancelable: true})); document.querySelector('#brand-form button[type=submit]').click(); true")
        self.serve_others(0.5)
        self.assertEqual(self.count("POST"), 1)
        self.assertEqual(len(self.c.call("GET", "/api/brands")[1]["brands"]), n0 + 1)
        self.assertTrue(self.js("state.guards.some(g => g())"))

    def test_u5_conflict_refuses_resend_and_has_no_rebase(self):
        self.open_edit()
        self.c.call("PUT", self.url(), {"version": 1, "mission": "Fix first (fictional)"})
        self.set_val("#f-mission", "Sell first (fictional)")
        self.intercept("PUT")
        self.js("document.querySelector('#brand-form').requestSubmit(); true")
        self.release(self.hold("PUT"))  # REAL 409
        self.br.wait("document.querySelector('[data-testid=brand-compare-btn]')", timeout=10)
        n = self.count("GET")
        self.br.click("[data-testid=brand-compare-btn]")
        self.release(self.hold("GET", n + 1))
        self.br.wait("document.querySelector('[data-testid=brand-compare] tr[data-field=mission]')", timeout=10)
        self.assertFalse(self.js("!!document.querySelector('[data-testid=brand-rebase]')"))
        self.js("document.querySelector('#brand-form').requestSubmit(); true")
        self.serve_others(0.5)
        self.assertEqual(self.count("PUT"), 1)
        self.assertEqual(self.row()["mission"], "Fix first (fictional)")
        cells = self.js("[...document.querySelectorAll('[data-testid=brand-compare] tr[data-field=mission] td')].map(t => t.textContent)")
        self.assertEqual(len(cells), 5)  # since-opened, opened, current, attempted, unsent draft
        self.assertIn("Fix first (fictional)", cells[2])
        self.assertIn("Sell first (fictional)", cells[3])

    # ---------- U1 (BC3) ----------
    def test_u1_incomplete_producer_shape_refuses_form(self):
        bid = self.b["id"]
        good = self.row()
        for bad in ({**good, "story": None}, {**good, "palette": [None]}, {**good, "palette": [{"name": "Chain", "hex": "#1c1b18", "role": ""}]},
                    {**good, "typography": [{"role": "headline", "family": "Serif"}]}, {**good, "version": "1"}):
            self.js("location.hash = '#/brands'")
            self.br.wait_route("#/brands", timeout=30)
            self.intercept("GET")
            self.js(f"location.hash = '#/brand/{bid}/edit'")
            g = None
            t0 = time.time()
            while g is None and time.time() - t0 < 10:
                self.br.pump(0.1)
                g = next((e for e in self.events() if e["params"]["request"]["url"].endswith(f"/api/brands/{bid}") and not e.get("_done")), None)
                self.serve_others(0) if g is None else None
            self.assertIsNotNone(g)
            g["_done"] = True
            self.fulfil(g, 200, bad)  # SIMULATED incomplete producer row
            self.br.wait("document.querySelector('#main [role=alert]')", timeout=10)
            self.assertFalse(self.js("!!document.querySelector('#brand-form')"))
            self.serve_others(0.3)
            self.br.send("Fetch.disable"); self.fetch_on = False

    # ---------- U2 (BC5) ----------
    def put_reply(self, reply):
        self.open_edit()
        self.set_val("#f-tone_of_voice", f"Direct {time.time_ns()} (fictional)")
        self.br.events.clear()
        self.br.send("Fetch.enable", {"patterns": [{"urlPattern": "*/api/brands*", "requestStage": "Response"}]})
        self.fetch_on = True
        self.js("document.querySelector('#brand-form').requestSubmit(); true")
        ev = self.hold("PUT")  # the REAL producer committed; the reply below is SIMULATED
        real = self.row()
        self.fulfil(ev, 200, reply(real))
        self.br.wait("document.querySelector('[data-testid=brand-status] [role=alert]')", timeout=10)
        self.assertIn("could not be confirmed", self.status())
        self.assertNotIn("Saved as version", self.status())
        self.assertTrue(self.js("state.guards.some(g => g())"))
        self.assertTrue(self.js("location.hash.endsWith('/edit')"))
        return real

    def test_u2_duplicate_changed_fields(self):
        self.put_reply(lambda r: {"brand": r, "changed_fields": ["tone_of_voice", "tone_of_voice"]})

    def test_u2_unrelated_changed_fields(self):
        self.put_reply(lambda r: {"brand": r, "changed_fields": ["story"]})

    def test_u2_noop_claimed_with_changed_version(self):
        self.put_reply(lambda r: {"brand": r, "changed_fields": []})

    def test_u2_newer_version_not_claimed(self):
        self.put_reply(lambda r: {"brand": {**r, "version": r["version"] + 3}, "changed_fields": ["tone_of_voice"]})
        self.assertIn("cannot confirm it contains your save", self.js("document.querySelector('[data-testid=brand-reply-version]').textContent"))

    def test_u2_nested_null_item(self):
        self.put_reply(lambda r: {"brand": {**r, "values": [None]}, "changed_fields": ["tone_of_voice"]})

    # ---------- U4 (BC8) ----------
    def test_u4_reply_while_hash_differs_changes_nothing(self):
        h = self.open_edit()
        self.set_val("#f-audience", "Late riders (fictional)")
        self.intercept("PUT")
        self.js("document.querySelector('#brand-form').requestSubmit(); true")
        ev = self.hold("PUT")
        before = self.status()
        self.js(f"location.hash = '#/brand/{self.b['id']}'")  # leave dialog opens; the form stays mounted, hash differs
        self.br.wait("!!document.querySelector('dialog[open] [data-testid=unsaved-warning]')", timeout=10)
        self.release(ev)  # REAL reply while not owner
        self.serve_others(1.0)
        self.assertEqual(self.status(), before)
        self.assertTrue(self.js("[...document.querySelectorAll('#brand-form fieldset')].every(f => f.disabled)"))
        self.br.click("#dialog-cancel")  # stay: route() restores the hash with replaceState
        self.br.wait(f"location.hash === {json.dumps(h)}", timeout=10)
        self.js("document.querySelector('[data-testid=brand-status]').click(); true")  # explicit interaction
        self.br.wait("document.querySelector('[data-testid=brand-status] [role=alert]')", timeout=10)
        self.assertIn("may or may not have been recorded", self.status())
        self.assertEqual(self.count("PUT"), 1)

    # ---------- U6 (BC7) ----------
    def test_u6_remove_invalidates_pending_compare(self):
        self.open_edit()
        self.c.call("PUT", self.url(), {"version": 1, "audience": "Couriers (fictional)"})
        self.set_val("#f-audience", "Students (fictional)")
        self.intercept("PUT")
        self.js("document.querySelector('#brand-form').requestSubmit(); true")
        self.release(self.hold("PUT"))  # REAL 409
        self.br.wait("document.querySelector('[data-testid=brand-compare-btn]')", timeout=10)
        n = self.count("GET")
        self.br.click("[data-testid=brand-compare-btn]")
        g = self.hold("GET", n + 1)
        self.js("document.querySelector('[data-list=palette] .row button').click(); true")  # Remove while the GET is held
        self.release(g)
        self.serve_others(1.0)
        self.assertFalse(self.js("!!document.querySelector('[data-testid=brand-compare] table')"))

    # ---------- U8 (BC9) ----------
    def test_u8_leave_guard_composes(self):
        self.js("location.hash = '#/brands'")
        self.br.wait_route("#/brands", timeout=30)
        self.js("window.__bpfPrev = () => 'a fictional earlier editor'; true")
        self.open_edit()
        self.js("const mine = state.leave; state.leave = window.__bpfPrev; true")  # test-only: install a prior handler, then remount
        h = f"#/brand/{self.b['id']}/edit"
        self.js("brandEditPage(" + json.dumps(self.b["id"]) + "); true")
        self.br.wait("document.querySelector('#brand-form') && document.querySelector('#brand-form').isConnected", timeout=10)
        self.assertEqual(self.js("state.leave()"), "a fictional earlier editor")  # clean form defers to the earlier handler
        self.assertEqual(self.js("location.hash"), h)


if __name__ == "__main__":
    unittest.main()
