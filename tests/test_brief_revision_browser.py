"""Brief revisions (#161; criteria: docs/BRIEF_REVISION_ACCEPTANCE.md BV1–BV13, amendment 1 BC1–BC10, correction CB1–CB8).

Taken from commit 784c970, where it had never been run, and corrected under #161. All brands, projects and brief text are FICTIONAL.
Replies are intercepted with the Chrome DevTools Fetch domain; nothing leaves the local test server. `BriefProducer` exercises the real
store/route; `BriefPage` and `BriefKept` drive the full partner page, not an isolated helper.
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

FIELDS = ("objective", "audience", "key_message", "deliverables", "constraints", "timeline", "notes")


def body(base, **kw):
    out = {"base_version": base}
    out.update(kw)
    return out


class BriefProducer(unittest.TestCase):
    """BV1: the real producer, no browser."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="cw-brf-")
        cls.server = Server(cls.tmp)
        cls.c = Client(cls.server)
        cls.c.login()
        cls.A = cls.c.call("POST", "/api/brands", {"name": "Larkspur Tea House (fictional)"})[1]["id"]
        cls.pA = cls.c.call("POST", f"/api/brands/{cls.A}/projects", {"name": "Autumn tasting film (fictional)"})[1]["id"]

    @classmethod
    def tearDownClass(cls):
        cls.server.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_bv1_same_base_once(self):
        p = self.c.call("POST", f"/api/brands/{self.A}/projects", {"name": "Spring tasting film (fictional)"})[1]["id"]
        url = f"/api/brands/{self.A}/projects/{p}/briefs"
        s1, r1 = self.c.call("POST", url, body(0, objective="First (fictional)"))
        s2, _ = self.c.call("POST", url, body(0, objective="Second on stale base (fictional)"))
        self.assertEqual((s1, r1["version"], s2), (201, 1, 409))
        rows = self.c.call("GET", url)[1]["briefs"]
        self.assertEqual([r["objective"] for r in rows], ["First (fictional)"])  # append-only, the stale one not added
        s3, _ = self.c.call("POST", url, body(1, objective="  padded  "))
        self.assertEqual(s3, 201)
        self.assertEqual(self.c.call("GET", url)[1]["briefs"][0]["objective"], "padded")  # producer strips (BR4 compares trimmed)

    def test_bc9_real_validation_writes_nothing(self):
        """BC9 at the producer: a true validation request (not a substituted response) is rejected before the transaction."""
        url = f"/api/brands/{self.A}/projects/{self.pA}/briefs"
        n = len(self.c.call("GET", url)[1]["briefs"])
        s, _ = self.c.call("POST", url, body(n, objective="bad \u0001 control (fictional)"))
        self.assertEqual(s, 400)
        self.assertEqual(len(self.c.call("GET", url)[1]["briefs"]), n)
        s, _ = self.c.call("POST", url, body(n, objective="\x1c leading separator stripped by Python (fictional)"))
        self.assertEqual(s, 201)  # RA3: Python strip removes U+001C before the control check; the client list mirrors it
        self.assertEqual(self.c.call("GET", url)[1]["briefs"][0]["objective"], "leading separator stripped by Python (fictional)")


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class BriefPage(unittest.TestCase):
    """Full partner-page fixture (real server, real routes). Methods marked "isolated helper" call a brf* function directly or use a
    labelled stand-in; they are not evidence about the full flow. Every method gets fresh fictional projects (no shared rows) and a
    validated teardown: no request left paused, Fetch disabled only after every paused request was resolved, no dialog left open."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="cw-brf-ui-")
        cls.server = Server(cls.tmp)
        cls.c = Client(cls.server)
        cls.c.login()
        cls.A = cls.c.call("POST", "/api/brands", {"name": "Larkspur Tea House (fictional)"})[1]["id"]
        cls.B = cls.c.call("POST", "/api/brands", {"name": "Orrin Bicycle Works (fictional)"})[1]["id"]
        cls.br = Browser()
        cls.br.navigate(new_link(cls.tmp))
        cls.br.wait("document.querySelector('#nav')", timeout=30)

    @classmethod
    def tearDownClass(cls):
        cls.br.close()
        cls.server.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def setUp(self):
        n = time.time_ns()
        self.p1 = self.c.call("POST", f"/api/brands/{self.A}/projects", {"name": f"Autumn tasting film {n} (fictional)"})[1]["id"]
        self.p2 = self.c.call("POST", f"/api/brands/{self.A}/projects", {"name": f"Winter gift guide {n} (fictional)"})[1]["id"]
        self.held = {}  # requestId -> paused event, resolved before teardown
        self.resolved = set()  # requestIds already continued, fulfilled or failed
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
        # Test-only reset so the next method starts from a clean, unguarded page (documented; not product behaviour).
        self.js("state.leave = null; state.guards = []; state.formDirty = false; state.inline = null; state.editors = []; state.brief = null; holdPage(null); true")
        self.assertFalse(self.js("!!document.querySelector('dialog[open]')"))
        self.assertEqual(self.held, {})

    # ---------- helpers ----------
    def js(self, expr):
        return self.br.eval(expr)

    def url(self, p=None):
        return f"/api/brands/{self.A}/projects/{p or self.p1}/briefs"

    def rows(self, p=None):
        return self.c.call("GET", self.url(p))[1]["briefs"]

    def hash_of(self, p=None, extra=""):
        return f"#/partner?brand={self.A}&project={p or self.p1}{extra}"

    def open_brief(self, p=None, extra=""):
        h = self.hash_of(p, extra)
        self.br.eval(f"location.hash = {json.dumps(h)}")
        self.br.wait_route(h, timeout=30)  # the CURRENT route drew the page, not the previous partner page
        self.br.wait(f"document.querySelector('#brief-form') && document.querySelector('#ctx-project').value === {json.dumps(p or self.p1)}", timeout=10)
        return h

    def intercept(self, stage):
        self.br.events.clear()
        self.br.send("Fetch.enable", {"patterns": [{"urlPattern": f"*/api/brands/{self.A}/projects/*/briefs*", "requestStage": stage}]})
        self.fetch_on = True

    def events(self):
        return [e for e in self.br.events if e.get("method") == "Fetch.requestPaused"]

    def hold(self, method="POST", n=1, timeout=10):
        """Wait (bounded) for the n-th paused request of `method`; keep every paused `method` request held and tracked
        (they are marked before any other request is served). Paused requests of other methods are continued."""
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

    def serve_others(self, seconds):
        """Continue every paused request that the test is not deliberately holding (bounded). POSTs are never continued here."""
        if seconds:
            self.br.pump(seconds)
        for e in self.events():
            rid = e["params"]["requestId"]
            if rid in self.held or rid in self.resolved or e.get("_done") or e["params"]["request"]["method"] == "POST":
                continue
            e["_done"] = True
            self.br.send("Fetch.continueRequest", {"requestId": rid})

    def wait_served(self, hash_, timeout=30):
        """Bounded wait for `hash_` to be drawn while interception is on, continuing the new page's reads as they pause."""
        h = json.dumps(hash_)
        t0 = time.time()
        while time.time() - t0 < timeout:
            self.serve_others(0.1)
            if self.js(f"location.hash === {h} && state.shownHash === {h} && document.querySelector('main').dataset.nav === String(state.nav)"):
                return
        self.fail(f"route {hash_} not drawn within {timeout}s")

    def release(self, ev):
        self.held.pop(ev["params"]["requestId"], None)
        self.resolved.add(ev["params"]["requestId"])
        self.br.send("Fetch.continueRequest", {"requestId": ev["params"]["requestId"]})

    def fulfil(self, ev, status, obj):
        self.held.pop(ev["params"]["requestId"], None)
        self.resolved.add(ev["params"]["requestId"])
        raw = base64.b64encode(json.dumps(obj).encode()).decode() if obj is not None else ""
        self.br.send("Fetch.fulfillRequest", {"requestId": ev["params"]["requestId"], "responseCode": status,
                                              "responseHeaders": [{"name": "Content-Type", "value": "application/json"}], "body": raw})

    def posts(self):
        return [e for e in self.events() if e["params"]["request"]["method"] == "POST"]

    def status_text(self):
        return self.js("document.querySelector('#brief-form [aria-live]').textContent")

    def set_field(self, k, value):
        self.js(f"(() => {{ const el = document.querySelector('#brief-{k}'); el.value = {json.dumps(value)}; "
                f"el.dispatchEvent(new Event('input', {{bubbles: true}})); return true; }})()")

    # ---------- BV2 / BV4 ----------
    def test_bv2_bv4_frozen_then_exact_receipt(self):
        h0 = self.open_brief()
        self.br.type_into("#brief-objective", "Invite regulars to taste the autumn blends (fictional).")
        self.intercept("Request")
        self.br.click("#brief-save")
        ev = self.hold("POST")
        self.assertTrue(self.js("document.querySelector('#brief-objective').readOnly"))
        self.assertTrue(self.js("document.querySelector('#brief-save').disabled"))
        self.js("document.querySelector('#brief-form').requestSubmit()")  # BR2: a repeat sends nothing
        self.serve_others(0.5)
        self.assertEqual(len(self.posts()), 1)
        self.assertEqual(json.loads(ev["params"]["request"]["postData"])["base_version"], 0)
        self.release(ev)
        dest = h0 + "&saved=1"
        self.br.wait(f"location.hash === {json.dumps(dest)}", timeout=10)
        self.wait_served(dest)
        self.br.wait("document.querySelector('#brief-form .ok')", timeout=10)
        self.assertIn("Brief version 1 saved.", self.status_text())
        self.assertEqual(len(self.rows()), 1)  # real producer row, counted separately from the reply

    # ---------- BC2 ----------
    def test_bc2_no_post_after_definite_save_in_place(self):
        self.open_brief()
        self.js("state.inline = {E: {dirty: false, work: {}}}; true")  # stand-in for an open board: success stays in place (BA7)
        self.br.type_into("#brief-objective", "Saved in place (fictional).")
        self.intercept("Request")
        self.br.click("#brief-save")
        self.release(self.hold("POST"))
        self.br.wait("document.querySelector('#brief-form .ok')", timeout=10)
        self.assertIn("other open edits stay as they are", self.status_text())
        self.js("document.querySelector('#brief-form').requestSubmit()")
        self.serve_others(0.5)
        self.assertEqual(len(self.posts()), 1)
        self.assertEqual(len(self.rows()), 1)

    # ---------- BV3 / BC1 ----------
    def test_bv3_late_success_after_project_switch(self):
        self.open_brief()
        self.br.type_into("#brief-objective", "Late reply objective (fictional).")
        self.intercept("Request")  # interception stays on: the next page's reads are continued, the POST stays paused
        self.br.click("#brief-save")
        ev = self.hold("POST")
        self.br.eval(f"location.hash = {json.dumps(self.hash_of(self.p2))}")
        self.br.wait("document.querySelector('dialog[open] [data-testid=unsaved-warning]')", timeout=10)
        self.assertIn("leaving does not cancel it", self.js("document.querySelector('[data-testid=unsaved-warning]').textContent"))
        self.br.click("#dialog-confirm")
        self.wait_served(self.hash_of(self.p2))
        self.br.type_into("#brief-notes", "Newer draft on project two (fictional).")
        hash2 = self.js("location.hash")
        self.release(ev)
        self.serve_others(1.5)
        self.assertEqual(self.js("location.hash"), hash2)  # no navigation back
        self.assertEqual(self.js("document.querySelector('#brief-notes').value"), "Newer draft on project two (fictional).")
        self.assertEqual(len(self.rows(self.p1)), 1)  # the held request did commit; nothing claims otherwise on the new page
        self.assertNotIn("saved.", self.status_text())

    def test_bc1_old_attached_form_after_same_hash_redraw(self):
        self.open_brief()
        self.js("window.__oldBrief = document.querySelector('#brief-form'); true")
        self.c.call("POST", self.url(), body(0, objective="Recorded elsewhere (fictional)."))
        self.js("route(); true")  # same-hash redraw with something newer to show: a newer brief form owns the page
        self.br.wait("document.querySelector('#brief-form') !== window.__oldBrief && document.querySelector('main').dataset.nav === String(state.nav)", timeout=30)
        self.intercept("Request")
        # Stand-in: keep the superseded form attached (e.g. a stale reference re-inserted) and submit it programmatically.
        self.js("document.body.append(window.__oldBrief); window.__oldBrief.querySelector('#brief-objective').value = 'Old form words (fictional)'; window.__oldBrief.requestSubmit(); true")
        self.serve_others(0.8)
        self.assertEqual(len(self.posts()), 0)
        self.js("window.__oldBrief.remove(); delete window.__oldBrief; true")
        self.assertEqual(len(self.rows()), 1)  # only the version recorded elsewhere

    # ---------- BC3 ----------
    def test_bc3_unknown_outcome_with_unchanged_fields_is_dirty(self):
        self.open_brief()
        self.br.type_into("#brief-objective", "Committed then lost (fictional).")
        self.intercept("Response")  # response stage: the real server has committed; used only for after-commit uncertainty
        self.br.click("#brief-save")
        ev = self.hold("POST")
        self.held.pop(ev["params"]["requestId"], None)
        self.resolved.add(ev["params"]["requestId"])
        self.br.send("Fetch.failRequest", {"requestId": ev["params"]["requestId"], "errorReason": "ConnectionReset"})
        self.br.wait("document.querySelector('#brief-form .error')", timeout=10)
        self.assertIn("not known whether this save was recorded", self.status_text())
        self.assertEqual(len(self.rows()), 1)  # it did commit: the wording did not deny it
        self.set_field("objective", "")  # restore the loaded (empty) words: still dirty because the outcome is unknown
        self.br.eval(f"location.hash = {json.dumps(self.hash_of(self.p2))}")
        self.br.wait("document.querySelector('dialog[open] [data-testid=unsaved-warning]')", timeout=10)
        self.assertIn("outcome is not known", self.js("document.querySelector('[data-testid=unsaved-warning]').textContent"))
        self.br.click("#dialog-cancel")

    # ---------- BC4 ----------
    def test_bc4_reply_during_refused_navigation_drawn_on_return(self):
        h0 = self.open_brief()
        self.br.type_into("#brief-objective", "Reply while the dialog is open (fictional).")
        self.intercept("Request")
        self.br.click("#brief-save")
        ev = self.hold("POST")
        self.br.eval(f"location.hash = {json.dumps(self.hash_of(self.p2))}")
        self.br.wait("document.querySelector('dialog[open] [data-testid=unsaved-warning]')", timeout=10)
        self.release(ev)
        self.serve_others(1.0)
        self.assertIn("Saving on top of version 0", self.status_text())  # not owner while the hash points elsewhere: not drawn
        self.br.click("#dialog-cancel")  # Stay: the hash is restored to this form's route
        self.br.wait(f"location.hash === {json.dumps(h0)}", timeout=10)
        self.js("document.querySelector('#brief-notes').dispatchEvent(new PointerEvent('pointerdown', {bubbles: true})); true")
        dest = h0 + "&saved=1"
        self.br.wait(f"location.hash === {json.dumps(dest)}", timeout=10)
        self.wait_served(dest)
        self.assertIn("Brief version 1 saved.", self.status_text())

    # ---------- BC5 ----------
    def _loaded_history(self, rows):
        self.intercept("Response")
        h = self.hash_of()
        j = json.dumps(h)  # a second load in one method is the same address, which fires no hashchange: draw it again
        self.br.eval(f"location.hash === {j} ? void route() : void (location.hash = {j})")
        ev = self.hold("GET")
        self.fulfil(ev, 200, {"briefs": rows})
        t0 = time.time()
        while time.time() - t0 < 30 and not self.js(f"state.shownHash === {json.dumps(h)} && document.querySelector('main').dataset.nav === String(state.nav) && !!document.querySelector('#brief-form')"):
            self.serve_others(0.1)
        self.assertTrue(self.js("document.querySelector('#brief-save').disabled"))
        self.assertIn("could not be read reliably", self.status_text())
        self.js("document.querySelector('#brief-form').requestSubmit()")
        self.serve_others(0.5)
        self.assertEqual(len(self.posts()), 0)

    def _row(self, v, **kw):
        r = {"id": 100 + v, "brand_id": self.A, "project_id": self.p1, "version": v, "created_at": "2026-12-21T00:00:00Z",
             **{k: "" for k in FIELDS}, "objective": f"Version {v} (fictional)"}
        r.update(kw)
        return r

    def test_bc5_duplicate_history(self):
        self._loaded_history([self._row(2), self._row(2), self._row(1)])

    def test_bc5_gapped_history(self):
        self._loaded_history([self._row(3), self._row(1)])

    def test_bc5_out_of_order_history(self):
        self._loaded_history([self._row(1), self._row(2)])

    def test_bc5_foreign_and_missing_field(self):
        self._loaded_history([self._row(2, brand_id=self.B), self._row(1)])
        self._loaded_history([{k: v for k, v in self._row(1).items() if k != "notes"}])

    def test_bc5_malformed_latest(self):
        self._loaded_history([self._row(1, version="1")])

    # ---------- BV5 ----------
    def _reply_case(self, mutate):
        h0 = self.open_brief()
        self.br.type_into("#brief-objective", f"Reply case {time.time_ns()} (fictional).")
        draft = self.js("document.querySelector('#brief-objective').value")
        self.intercept("Response")  # response stage after a real commit: these are after-commit uncertainty cases only
        self.br.click("#brief-save")
        ev = self.hold("POST")
        real = {"id": 1, "brand_id": self.A, "project_id": self.p1, "version": 1, "created_at": "2026-12-21T00:00:00Z",
                **{k: "" for k in FIELDS}, "objective": draft.strip()}
        self.fulfil(ev, 201, mutate(real))
        self.br.wait("document.querySelector('#brief-form .error')", timeout=10)
        self.assertIn("cannot be confirmed", self.status_text())
        self.assertEqual(self.js("location.hash"), h0)
        self.assertEqual(self.js("document.querySelector('#brief-objective').value"), draft)
        self.assertFalse(self.js("document.querySelector('#brief-objective').readOnly"))

    def test_bv5_newer_version(self):
        self._reply_case(lambda r: {**r, "version": 2})

    def test_bv5_other_scope(self):
        self._reply_case(lambda r: {**r, "brand_id": self.B})

    def test_bv5_malformed(self):
        self._reply_case(lambda r: {**r, "version": "1"})

    def test_bv5_empty(self):
        self._reply_case(lambda r: [])

    def test_bv5_incomplete_row(self):
        self._reply_case(lambda r: {k: v for k, v in r.items() if k not in ("id", "notes")})

    def test_bv5_text_mismatch(self):
        self._reply_case(lambda r: {**r, "objective": "Someone else's words (fictional)."})

    # ---------- BV6 / BV8 / BV9 / BC6 ----------
    def test_bv6_bv8_bv9_conflict_keeps_draft_and_base(self):
        self.open_brief()
        self.c.call("POST", self.url(), body(0, objective="Written in another tab (fictional)."))
        self.br.type_into("#brief-objective", "My stale-base edit (fictional).")
        self.br.click("#brief-save")  # real request, real 409 from the producer
        self.br.wait("document.querySelector('#brief-form .error')", timeout=10)
        t = self.status_text()
        self.assertIn("no longer at version 0", t)
        self.assertIn("does not prove", t)
        self.assertEqual(self.js("document.querySelector('#brief-objective').value"), "My stale-base edit (fictional).")
        self.intercept("Request")  # BV8: a second explicit save resends the frozen base
        self.br.click("#brief-save")
        ev = self.hold("POST")
        self.assertEqual(json.loads(ev["params"]["request"]["postData"])["base_version"], 0)
        self.release(ev)
        self.br.wait("document.querySelector('#brief-form .error')", timeout=10)
        n = len(self.rows())
        self.assertEqual(n, 1)
        self.br.events.clear()
        self.br.click("#brief-check-saved")  # BV9 + BA8 label
        self.serve_others(0.3)
        self.br.wait("document.querySelector('[data-testid=brief-check] li')", timeout=10)
        out = self.js("document.querySelector('[data-testid=brief-check]').textContent")
        self.assertIn("Version 1", out)
        self.assertIn("different words from the words of your last save attempt", out)
        self.assertIn("do not show who saved them", out)
        self.assertEqual(len(self.posts()), 0)
        self.assertEqual(len(self.rows()), n)  # read-only
        self.br.type_into("#brief-objective", " more", replace=False)  # BC6: an edit clears the displayed check
        self.assertEqual(self.js("document.querySelector('[data-testid=brief-check]').textContent"), "")

    def test_bc6_check_partial_and_missing_fields(self):
        self.open_brief()
        self.br.type_into("#brief-objective", "Unsent words (fictional).")
        self.intercept("Response")
        self.br.click("#brief-check-saved")
        ev = self.hold("GET")
        self.fulfil(ev, 200, {"briefs": [{k: v for k, v in self._row(2).items() if k != "notes"}, self._row(2)]})
        self.br.wait("document.querySelector('[data-testid=brief-check] li')", timeout=10)
        out = self.js("document.querySelector('[data-testid=brief-check]').textContent")
        self.assertIn("unreadable", out)
        self.assertIn("partial or inconsistent", out)
        self.assertNotIn("Nothing has been saved", out)
        self.assertIn("your current unsent edits", out)

    def test_bv9_latest_check_wins(self):
        self.open_brief()
        self.c.call("POST", self.url(), body(0, objective="Same words (fictional)."))
        self.set_field("objective", "Same words (fictional).")
        self.intercept("Request")
        self.br.click("#brief-check-saved")
        first = self.hold("GET", 1)
        self.br.click("#brief-check-saved")
        second = self.hold("GET", 2)
        self.release(second)
        self.br.wait("document.querySelector('[data-testid=brief-check] li')", timeout=10)
        self.fulfil(first, 200, {"briefs": "not a list"})
        self.serve_others(0.5)
        out = self.js("document.querySelector('[data-testid=brief-check]').textContent")
        self.assertIn("same words as your current unsent edits", out)  # the latest click's reply, not the malformed older one
        self.assertNotIn("unexpected reply", out)
        self.assertEqual(len(self.posts()), 0)

    # ---------- BV7 / BC9 ----------
    def test_bv7_bc9_real_validation_vs_after_commit_failure(self):
        self.open_brief()
        self.set_field("objective", "bad \u0001 control (fictional)")
        self.br.click("#brief-save")  # true request: the real validator rejects it before any transaction
        self.br.wait("document.querySelector('#brief-form .error')", timeout=10)
        self.assertIn("rejected by validation before anything was written", self.status_text())
        self.assertEqual(len(self.rows()), 0)
        self.set_field("objective", "Ok text (fictional).")
        self.intercept("Response")  # after-commit fault only: the row exists although the reply is a 502
        self.br.click("#brief-save")
        self.fulfil(self.hold("POST"), 502, None)
        self.br.wait("document.querySelector('#brief-form .error') && document.querySelector('#brief-form .error').textContent.includes('not known')", timeout=10)
        self.assertEqual(len(self.rows()), 1)

    # ---------- BV10 / BC8 ----------
    def test_bv10_saved_query_alone_is_not_proof(self):
        self.open_brief(extra="&saved=99")
        self.assertIsNone(self.js("document.querySelector('#brief-form .ok')"))
        self.assertNotIn("saved.", self.status_text())

    def test_bc8_receipt_bound_to_hash_and_nav(self):
        """Isolated stand-in: a receipt made for another destination or nav is never shown and is dropped."""
        self.c.call("POST", self.url(), body(0, objective="One (fictional)"))
        self.open_brief()
        self.js(f"brfReceipt = {{gen: 0, brand: {json.dumps(self.A)}, project: {json.dumps(self.p1)}, version: 1, hash: '#/partner?unrelated', nav: state.nav + 1}}; true")
        self.open_brief(extra="&saved=1")
        self.assertIsNone(self.js("document.querySelector('#brief-form .ok')"))
        self.assertIsNone(self.js("brfReceipt"))

    def test_bc7_saved_hash_keeps_conversation_isolated_helper(self):
        """Isolated helper: the success destination keeps the page's own parameters (conv) and replaces saved."""
        out = self.js(f"brfSavedHash('#/partner?brand={self.A}&conv=cv_fictional&saved=3', {json.dumps(self.A)}, {json.dumps(self.p1)}, 4)")
        self.assertIn("conv=cv_fictional", out)
        self.assertIn(f"project={self.p1}", out)
        self.assertTrue(out.endswith("saved=4"))
        self.assertEqual(out.count("saved="), 1)

    # ---------- BV11 / BV12 ----------
    def test_bv11_guard_clean_and_dirty(self):
        self.open_brief()
        self.open_brief(self.p2)  # clean: no prompt
        self.assertIsNone(self.js("document.querySelector('dialog[open]')"))
        self.br.type_into("#brief-constraints", "No caffeine claims (fictional).")
        hash0 = self.js("location.hash")
        self.br.eval(f"location.hash = {json.dumps(self.hash_of())}")
        self.br.wait("document.querySelector('dialog[open] [data-testid=unsaved-warning]')", timeout=10)
        self.assertIn("the project brief", self.js("document.querySelector('[data-testid=unsaved-warning]').textContent"))
        self.br.click("#dialog-cancel")  # Stay
        self.br.wait(f"location.hash === {json.dumps(hash0)}", timeout=5)
        self.assertEqual(self.js("document.querySelector('#brief-constraints').value"), "No caffeine claims (fictional).")
        self.br.click(f"[data-ws='{self.B}']")  # cross-workspace
        self.br.wait("document.querySelector('dialog[open] [data-testid=unsaved-warning]')", timeout=10)
        self.br.click("#dialog-cancel")

    def test_bv12_composes_with_existing_leave(self):
        self.open_brief()
        # Stand-in for an F4-D.3 guard installed after the form (mlHold replaces state.leave); a later brief input re-wraps it.
        # Not a real inline editor: R1 (shared mlHold) remains untested here.
        self.js("state.leave = () => 'the record editor (fictional stand-in)'; true")
        self.br.type_into("#brief-notes", "Edit after the editor guard (fictional).")
        self.br.eval(f"location.hash = {json.dumps(self.hash_of(self.p2))}")
        self.br.wait("document.querySelector('dialog[open] [data-testid=unsaved-warning]')", timeout=10)
        t = self.js("document.querySelector('[data-testid=unsaved-warning]').textContent")
        self.assertIn("the project brief", t)
        self.assertIn("the record editor (fictional stand-in)", t)
        self.br.click("#dialog-cancel")

    def test_bc7_success_with_dirty_editor_stays_in_place(self):
        h0 = self.open_brief()
        self.js("state.editors = (state.editors || []).concat([{name: 'the plan editor (fictional stand-in)', E: {dirty: true}}]); true")
        self.br.type_into("#brief-objective", "Saved beside a dirty editor (fictional).")
        self.br.click("#brief-save")
        self.br.wait("document.querySelector('#brief-form .ok')", timeout=10)
        self.assertEqual(self.js("location.hash"), h0)  # no redraw: the stand-in editor state is untouched
        self.assertTrue(self.js("state.editors.some(x => x.E && x.E.dirty)"))
        self.assertEqual(len(self.rows()), 1)

    # ---------- BV13 ----------
    def test_bv13_history_read_only_and_inert(self):
        self.c.call("POST", self.url(), body(0, objective="<img src=x onerror=window.__pwn=1> (fictional)"))
        self.c.call("POST", self.url(), body(1, objective="Current (fictional)"))
        self.open_brief()
        self.br.pump(0.5)
        self.assertIsNone(self.js("window.__pwn || null"))
        self.assertIn("The current version is 2", self.js("document.querySelector('#main').textContent"))
        self.assertTrue(self.js("!!document.querySelector('details.version[data-version=\"1\"]')"))
        self.assertEqual(self.js("document.querySelector('#brief-objective').value"), "Current (fictional)")


class BriefKept(BriefPage):
    """#161 corrections (CB1–CB8). Only the methods defined here run in this class."""

    def warned(self):
        return self.br.wait("(document.querySelector('[data-testid=unsaved-warning]') || {}).textContent", timeout=10)

    def value(self, k="objective"):
        return self.js(f"document.querySelector('#brief-{k}').value")

    def redraw(self):
        self.js("window.__nav = state.nav; route(); true")
        self.br.wait("state.nav > window.__nav && document.querySelector('main').dataset.nav === String(state.nav)", timeout=30)

    def test_cb1_sending_a_message_keeps_the_typed_brief(self):
        conv = self.c.call("POST", f"/api/brands/{self.A}/conversations", {"project_id": self.p1})[1]["id"]
        self.open_brief(extra=f"&conv={conv}")
        self.br.type_into("#brief-objective", "Typed, not yet saved (fictional).")
        self.br.type_into("#conv-text", "A message about the film (fictional).")
        self.js("window.__nav = state.nav; true")
        self.br.click("#conv-send")
        self.br.wait("state.nav > window.__nav && document.querySelector('main').dataset.nav === String(state.nav)"
                     " && document.querySelector('[data-testid=conv-messages] li')", timeout=30)
        self.assertEqual(self.value(), "Typed, not yet saved (fictional).")
        self.assertEqual(len(self.rows()), 0)

    def test_cb2_leave_and_return(self):
        h0 = self.open_brief()
        self.br.type_into("#brief-audience", "Weekend regulars (fictional).")
        self.br.eval("location.hash = '#/office'")
        self.assertIn("the project brief", self.warned())
        self.br.click("#dialog-cancel")  # Stay
        self.br.wait_route(h0)
        self.assertEqual(self.value("audience"), "Weekend regulars (fictional).")
        self.br.eval("location.hash = '#/office'")
        self.warned()
        self.br.click("#dialog-confirm")  # the loss is asked for
        self.br.wait_route("#/office")
        self.open_brief()
        self.assertIsNone(self.js("document.querySelector('dialog[open]')"))
        self.assertEqual(self.value("audience"), "")

    def test_cb3_reload_is_asked_only_while_something_is_typed(self):
        ask = "(() => { const e = new Event('beforeunload', {cancelable: true}); window.dispatchEvent(e); return e.defaultPrevented; })()"
        self.open_brief()
        self.assertFalse(self.js(ask))
        self.br.type_into("#brief-notes", "Unsaved note (fictional).")
        self.assertTrue(self.js(ask))
        self.redraw()
        self.assertTrue(self.js(ask))

    def test_cb4_switch_dialog_never_says_nothing_saved_for_a_sent_save(self):
        self.open_brief()
        self.br.type_into("#brief-objective", "Sent, not answered (fictional).")
        self.intercept("Request")
        self.br.click("#brief-save")
        ev = self.hold("POST")
        self.br.click(f"[data-ws='{self.B}']")
        t = self.warned()
        self.assertNotIn("nothing has been saved", t)
        self.assertIn("has been sent", t)
        self.br.click("#dialog-cancel")
        self.release(ev)
        self.br.wait("location.hash.endsWith('&saved=1')", timeout=10)
        self.wait_served(self.hash_of(extra="&saved=1"))

    def test_cb5_board_guard_installed_later_does_not_drop_the_brief(self):
        h0 = self.open_brief()
        self.br.type_into("#brief-objective", "Typed before a board was opened (fictional).")
        self.js("mlHold(); true")  # what opening a board in the conversation does: it replaces state.leave
        self.br.eval("location.hash = '#/office'")
        self.assertIn("the project brief", self.warned())
        self.br.click("#dialog-cancel")
        self.br.wait_route(h0)

    def test_cb6_newer_version_by_someone_else(self):
        self.open_brief()
        self.br.type_into("#brief-objective", "My unsaved words (fictional).")
        self.c.call("POST", self.url(), body(0, objective="Saved by someone else (fictional)."))
        self.redraw()
        self.assertEqual(self.value(), "My unsaved words (fictional).")
        self.assertIn("Version 1 is now recorded", self.js("document.querySelector('[data-testid=brief-newer]').textContent"))
        self.br.click("#brief-save")
        self.br.wait("document.querySelector('#brief-form .error') && document.querySelector('#brief-form').textContent.includes('rejected before anything')", timeout=10)
        self.assertEqual(self.value(), "My unsaved words (fictional).")
        self.assertEqual([r["objective"] for r in self.rows()], ["Saved by someone else (fictional)."])
        self.assertNotIn("saved.", self.status_text())

    def test_cb7_reply_after_a_redraw_reaches_the_form(self):
        h0 = self.open_brief()
        self.br.type_into("#brief-objective", "Saved across a redraw (fictional).")
        self.intercept("Request")
        self.br.click("#brief-save")
        ev = self.hold("POST")
        self.js("window.__nav = state.nav; route(); true")
        self.serve_others(1.0)
        self.wait_served(h0)
        self.assertTrue(self.js("document.querySelector('#brief-save').disabled"))  # still the one sent request
        self.release(ev)
        dest = h0 + "&saved=1"
        self.br.wait(f"location.hash === {json.dumps(dest)}", timeout=10)
        self.wait_served(dest)
        self.assertIn("Brief version 1 saved.", self.status_text())

    def test_cb8_lost_answer_stays_uncertain_and_is_not_repeated(self):
        h0 = self.open_brief()
        self.br.type_into("#brief-objective", "Answer lost (fictional).")
        self.intercept("Response")  # the real server has committed; the answer never arrives
        self.br.click("#brief-save")
        ev = self.hold("POST")
        self.held.pop(ev["params"]["requestId"], None)
        self.resolved.add(ev["params"]["requestId"])
        self.br.send("Fetch.failRequest", {"requestId": ev["params"]["requestId"], "errorReason": "ConnectionReset"})
        self.br.wait("document.querySelector('#brief-form .error')", timeout=10)
        self.js("window.__nav = state.nav; route(); true")
        self.serve_others(1.0)
        self.wait_served(h0)
        self.serve_others(1.0)
        self.assertIn("not known whether this save was recorded", self.status_text())
        self.assertEqual(self.value(), "Answer lost (fictional).")
        self.assertIsNone(self.js("document.querySelector('#brief-form .ok')"))
        self.assertEqual(len(self.posts()), 1)
        self.assertEqual(len(self.rows()), 1)

    def _save_during_redraw(self, read_before_commit):
        """Save is sent, the page is drawn again, the save is answered, and only then does the redraw receive the saved versions."""
        self.br.events.clear()
        url = f"*/api/brands/{self.A}/projects/*/briefs"
        self.br.send("Fetch.enable", {"patterns": [{"urlPattern": url, "requestStage": x} for x in ("Request", "Response")]})
        self.fetch_on = True

        def paused(method, answered):
            end = time.time() + 10
            while time.time() < end:
                self.br.pump(0.1)
                for e in self.events():
                    q = e["params"]
                    if q["request"]["method"] == method and ("responseStatusCode" in q) == answered and not e.get("_done"):
                        e["_done"] = True
                        return e
            self.fail(f"{method} (answered={answered}) not intercepted")

        def go(e):
            self.br.send("Fetch.continueRequest", {"requestId": e["params"]["requestId"]})
            self.br.pump(0.3)

        self.br.click("#brief-save")
        post = paused("POST", False)
        self.js("window.__nav = state.nav; route(); true")
        read = paused("GET", False)
        if read_before_commit:
            go(read)
            history = paused("GET", True)  # read, not yet delivered
        go(post)
        go(paused("POST", True))
        if not read_before_commit:
            go(read)
            history = paused("GET", True)
        go(history)
        self.br.send("Fetch.disable")
        self.fetch_on = False

    def footer(self):
        return self.js("document.querySelector('#brief-form .actions .muted').textContent")

    def _saved_across_redraw(self, read_before_commit):
        h0 = self.open_brief()
        self.br.type_into("#brief-objective", "Saved while the page reads (fictional).")
        self._save_during_redraw(read_before_commit)
        dest = h0 + "&saved=1"
        self.br.wait(f"location.hash === {json.dumps(dest)}", timeout=10)
        self.br.wait_route(dest)
        self.assertEqual(self.value(), "Saved while the page reads (fictional).")
        self.assertIn("Brief version 1 saved.", self.status_text())
        self.assertIn("Current: version 1", self.footer())
        self.assertEqual(len(self.rows()), 1)

    def test_cb9_history_read_before_the_commit_is_not_shown_as_current(self):
        self._saved_across_redraw(True)

    def test_cb10_reply_during_redraw_is_still_announced(self):
        self._saved_across_redraw(False)

    def test_cb11_saved_in_place_with_an_older_history(self):
        for n, text in enumerate(("One (fictional)", "Two (fictional)")):
            self.c.call("POST", self.url(), body(n, objective=text))
        self.open_brief()
        self.js("state.inline = {b: null, conv: null, E: {dirty: false, work: {}}}; true")  # stand-in for an open board: no navigation
        self.js("window.mlHold = () => {}; true")  # the stand-in is not a real board to guard
        self.br.type_into("#brief-objective", "Three (fictional).")
        self._save_during_redraw(True)
        self.br.wait("(document.querySelector('#brief-form .ok') || {}).textContent", timeout=10)
        self.assertEqual(self.value(), "Three (fictional).")
        self.assertIn("Current: version 3", self.footer())
        self.assertNotIn("The current version is 2", self.js("document.querySelector('#main').textContent"))

    def test_cb12_new_workspace_asks_once(self):
        self.open_brief()
        self.br.type_into("#brief-objective", "Typed before a new workspace (fictional).")
        self.br.click("#ws-create")
        self.warned()
        self.br.click("#dialog-confirm")
        self.br.wait("document.querySelector('[data-testid=ws-dialog]')", timeout=10)
        self.br.type_into("#ws-name-input", "Third workspace (fictional)")
        self.br.click("[data-testid=ws-dialog] #dialog-confirm")
        self.br.wait(f"(state.ws !== {json.dumps(self.A)} && !document.querySelector('dialog[open]'))"
                     " || !!document.querySelector('[data-testid=unsaved-warning]')", timeout=15)
        self.assertIsNone(self.js("document.querySelector('[data-testid=unsaved-warning]')"))
        self.assertNotEqual(self.js("state.ws"), self.A)

    def test_cb13_redraw_keeps_the_cursor(self):
        self.open_brief()
        self.br.type_into("#brief-objective", "Cursor stays here (fictional).")
        self.js("document.querySelector('#brief-objective').setSelectionRange(6, 6); true")
        self.redraw()
        self.assertEqual(self.js("document.activeElement.id"), "brief-objective")
        self.br.send("Input.insertText", {"text": "X"})
        self.assertEqual(self.value(), "CursorX stays here (fictional).")


# BriefKept reuses BriefPage's fixture and helpers, not its tests.
for _name in [n for n in vars(BriefPage) if n.startswith("test_")]:
    setattr(BriefKept, _name, None)


if __name__ == "__main__":
    unittest.main()
