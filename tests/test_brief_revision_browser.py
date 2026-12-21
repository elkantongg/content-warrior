"""CW-PARALLEL-BRIEF-REVISION-CONTINUITY-01 (criteria: docs/BRIEF_REVISION_ACCEPTANCE.md BV1–BV13).

AUTHORED ONLY, NEVER EXECUTED in this task (no run, syntax check or parse was authorised). All brands, projects and brief
text are FICTIONAL. Replies are intercepted with the Chrome DevTools Fetch domain; nothing leaves the local test server.
`BriefProducer` exercises the real store/route (C3); `BriefPage` drives the full partner page fixture, not an isolated helper.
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
        url = f"/api/brands/{self.A}/projects/{self.pA}/briefs"
        s1, r1 = self.c.call("POST", url, body(0, objective="First (fictional)"))
        s2, _ = self.c.call("POST", url, body(0, objective="Second on stale base (fictional)"))
        self.assertEqual((s1, r1["version"], s2), (201, 1, 409))
        rows = self.c.call("GET", url)[1]["briefs"]
        self.assertEqual([r["objective"] for r in rows], ["First (fictional)"])  # append-only, the stale one not added
        s3, _ = self.c.call("POST", url, body(1, objective="  padded  "))
        self.assertEqual(s3, 201)
        self.assertEqual(self.c.call("GET", url)[1]["briefs"][0]["objective"], "padded")  # producer strips (BR4 compares trimmed)


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class BriefPage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="cw-brf-ui-")
        cls.server = Server(cls.tmp)
        cls.c = Client(cls.server)
        cls.c.login()
        c = cls.c
        cls.A = c.call("POST", "/api/brands", {"name": "Larkspur Tea House (fictional)"})[1]["id"]
        cls.B = c.call("POST", "/api/brands", {"name": "Orrin Bicycle Works (fictional)"})[1]["id"]
        cls.p1 = c.call("POST", f"/api/brands/{cls.A}/projects", {"name": "Autumn tasting film (fictional)"})[1]["id"]
        cls.p2 = c.call("POST", f"/api/brands/{cls.A}/projects", {"name": "Winter gift guide (fictional)"})[1]["id"]
        cls.br = Browser()
        cls.br.navigate(new_link(cls.tmp))
        cls.br.wait("document.querySelector('#nav')")

    @classmethod
    def tearDownClass(cls):
        cls.br.close()
        cls.server.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    # ---------- helpers ----------
    def js(self, expr):
        return self.br.eval(expr)

    def url(self, p=None):
        return f"/api/brands/{self.A}/projects/{p or self.p1}/briefs"

    def rows(self, p=None):
        return self.c.call("GET", self.url(p))[1]["briefs"]

    def open_brief(self, p=None, extra=""):
        self.br.send("Fetch.disable")
        self.br.eval(f"location.hash = '#/partner?brand={self.A}&project={p or self.p1}{extra}'")
        self.br.wait(f"document.querySelector('#brief-form') && location.hash.includes('{p or self.p1}')")

    def intercept(self, stage):
        self.br.events.clear()
        self.br.send("Fetch.enable", {"patterns": [{"urlPattern": f"*/api/brands/{self.A}/projects/*/briefs",
                                                    "requestStage": stage}]})

    def paused(self, n=1, timeout=10):
        t0 = time.time()
        while time.time() - t0 < timeout:
            got = [e for e in self.br.events if e.get("method") == "Fetch.requestPaused"]
            if len(got) >= n:
                return got
            self.br.pump(0.1)
        self.fail("request not intercepted")

    def fulfil(self, ev, status, obj):
        raw = base64.b64encode(json.dumps(obj).encode()).decode() if obj is not None else ""
        self.br.send("Fetch.fulfillRequest", {"requestId": ev["params"]["requestId"], "responseCode": status,
                                              "responseHeaders": [{"name": "Content-Type", "value": "application/json"}],
                                              "body": raw})

    def posts(self):
        return [e for e in self.br.events if e.get("method") == "Fetch.requestPaused"
                and e["params"]["request"]["method"] == "POST"]

    def status_text(self):
        return self.js("document.querySelector('#brief-form [aria-live]').textContent")

    # ---------- BV2 / BV4 ----------
    def test_bv2_bv4_frozen_then_exact_receipt(self):
        self.open_brief()
        base = len(self.rows())
        self.br.type_into("#brief-objective", "Invite regulars to taste the autumn blends (fictional).")
        self.intercept("Request")
        self.br.click("#brief-save")
        ev = self.paused()[0]
        self.assertTrue(self.js("document.querySelector('#brief-objective').readOnly"))
        self.assertTrue(self.js("document.querySelector('#brief-save').disabled"))
        self.js("document.querySelector('#brief-form').requestSubmit()")  # BR2: a repeat sends nothing
        self.br.pump(0.5)
        self.assertEqual(len(self.posts()), 1)
        sent = json.loads(ev["params"]["request"]["postData"])
        self.assertEqual(sent["base_version"], base)
        self.br.send("Fetch.continueRequest", {"requestId": ev["params"]["requestId"]})
        self.br.wait(f"location.hash.includes('saved={base + 1}') && document.querySelector('#brief-form .ok')")
        self.assertIn(f"Brief version {base + 1} saved.", self.status_text())
        self.assertEqual(len(self.rows()), base + 1)

    # ---------- BV3 ----------
    def test_bv3_late_success_after_project_switch(self):
        self.open_brief()
        self.br.type_into("#brief-objective", "Late reply objective (fictional).")
        self.intercept("Request")
        self.br.click("#brief-save")
        ev = self.paused()[0]
        self.br.send("Fetch.disable")  # the next page's reads must pass
        self.br.eval(f"location.hash = '#/partner?brand={self.A}&project={self.p2}'")
        self.br.wait("document.querySelector('dialog[open] [data-testid=unsaved-warning]')")
        self.assertIn("leaving does not cancel it", self.js("document.querySelector('[data-testid=unsaved-warning]').textContent"))
        self.br.click("#dialog-confirm")
        self.br.wait(f"location.hash.includes('{self.p2}') && document.querySelector('#brief-form')")
        self.br.type_into("#brief-notes", "Newer draft on project two (fictional).")
        hash2 = self.js("location.hash")
        self.br.send("Fetch.continueRequest", {"requestId": ev["params"]["requestId"]})
        self.br.pump(1.5)
        self.assertEqual(self.js("location.hash"), hash2)  # no navigation back
        self.assertEqual(self.js("document.querySelector('#brief-notes').value"), "Newer draft on project two (fictional).")

    # ---------- BV5 ----------
    def _reply_case(self, mutate):
        self.open_brief()
        base = len(self.rows())
        self.br.type_into("#brief-objective", f"Reply case {time.time()} (fictional).")
        draft = self.js("document.querySelector('#brief-objective').value")
        hash0 = self.js("location.hash")
        self.intercept("Response")
        self.br.click("#brief-save")
        ev = self.paused()[0]
        real = {"brand_id": self.A, "project_id": self.p1, "version": base + 1, "created_at": "2026-12-21T00:00:00Z",
                **{k: "" for k in FIELDS}, "objective": draft.strip()}
        self.fulfil(ev, 201, mutate(real))
        self.br.wait("document.querySelector('#brief-form .error')")
        self.assertIn("cannot be confirmed", self.status_text())
        self.assertEqual(self.js("location.hash"), hash0)
        self.assertEqual(self.js("document.querySelector('#brief-objective').value"), draft)
        self.assertFalse(self.js("document.querySelector('#brief-objective').readOnly"))
        return base

    def test_bv5_newer_version(self):
        self._reply_case(lambda r: {**r, "version": r["version"] + 1})

    def test_bv5_other_scope(self):
        self._reply_case(lambda r: {**r, "brand_id": self.B})

    def test_bv5_malformed_and_empty(self):
        self._reply_case(lambda r: {**r, "version": str(r["version"])})
        self._reply_case(lambda r: [])

    def test_bv5_text_mismatch(self):
        self._reply_case(lambda r: {**r, "objective": "Someone else's words (fictional)."})

    # ---------- BV6 / BV8 / BV9 ----------
    def test_bv6_bv8_bv9_conflict_keeps_draft_and_base(self):
        self.open_brief()
        base = len(self.rows())
        self.c.call("POST", self.url(), body(base, objective="Written in another tab (fictional)."))
        self.br.type_into("#brief-objective", "My stale-base edit (fictional).")
        self.br.click("#brief-save")
        self.br.wait("document.querySelector('#brief-form .error')")
        t = self.status_text()
        self.assertIn(f"no longer at version {base}", t)
        self.assertNotIn("nothing was added", t)
        self.assertEqual(self.js("document.querySelector('#brief-objective').value"), "My stale-base edit (fictional).")
        self.intercept("Request")  # BV8: a second explicit save resends the frozen base
        self.br.click("#brief-save")
        ev = self.paused()[0]
        self.assertEqual(json.loads(ev["params"]["request"]["postData"])["base_version"], base)
        self.br.send("Fetch.continueRequest", {"requestId": ev["params"]["requestId"]})
        self.br.wait("document.querySelector('#brief-form .error')")
        self.br.send("Fetch.disable")
        n = len(self.rows())
        self.br.events.clear()
        self.br.click("#brief-check-saved")  # BV9
        self.br.wait("document.querySelector('[data-testid=brief-check] li')")
        out = self.js("document.querySelector('[data-testid=brief-check]').textContent")
        self.assertIn(f"Version {base + 1}", out)
        self.assertIn("different words", out)
        self.assertIn("do not show who saved them", out)
        self.assertEqual(len(self.rows()), n)  # read-only

    def test_bv9_latest_check_wins_and_lost_reply_after_commit(self):
        self.open_brief()
        base = len(self.rows())
        self.br.type_into("#brief-objective", "Committed but reply lost (fictional).")
        self.intercept("Response")  # the server has committed when the response stage pauses
        self.br.click("#brief-save")
        ev = self.paused()[0]
        self.br.send("Fetch.failRequest", {"requestId": ev["params"]["requestId"], "errorReason": "ConnectionReset"})
        self.br.wait("document.querySelector('#brief-form .error')")
        self.assertIn("not known whether this save was recorded", self.status_text())
        self.assertEqual(len(self.rows()), base + 1)  # it did commit: the wording did not deny it
        self.intercept("Request")
        self.br.click("#brief-check-saved")
        first = self.paused()[0]
        self.br.click("#brief-check-saved")
        second = [e for e in self.paused(2) if e is not first][-1]
        self.br.send("Fetch.continueRequest", {"requestId": second["params"]["requestId"]})
        self.br.wait("document.querySelector('[data-testid=brief-check] li')")
        self.fulfil(first, 200, {"briefs": "not a list"})
        self.br.pump(0.5)
        out = self.js("document.querySelector('[data-testid=brief-check]').textContent")
        self.assertIn("same words as your submitted edits", out)  # the latest click's reply, not the malformed older one
        self.assertNotIn("unexpected reply", out)
        self.assertEqual(len(self.posts()), 0)  # no write from checking

    # ---------- BV7 ----------
    def test_bv7_validation_vs_transport(self):
        self.open_brief()
        self.br.type_into("#brief-objective", "Ok text (fictional).")
        self.intercept("Response")
        self.br.click("#brief-save")
        self.fulfil(self.paused()[0], 400, {"error": "objective exceeds 4000 characters"})
        self.br.wait("document.querySelector('#brief-form .error')")
        self.assertIn("this attempt wrote nothing", self.status_text())
        self.intercept("Response")
        self.br.click("#brief-save")
        self.fulfil(self.paused()[0], 502, None)
        self.br.wait("document.querySelector('#brief-form .error') && document.querySelector('#brief-form .error').textContent.includes('not known')")

    # ---------- BV10 ----------
    def test_bv10_saved_query_alone_is_not_proof(self):
        self.open_brief(extra="&saved=99")
        self.assertIsNone(self.js("document.querySelector('#brief-form .ok')"))
        self.assertNotIn("saved.", self.status_text())

    # ---------- BV11 / BV12 ----------
    def test_bv11_guard_clean_and_dirty(self):
        self.open_brief()
        self.br.eval(f"location.hash = '#/partner?brand={self.A}&project={self.p2}'")  # clean: no prompt
        self.br.wait(f"location.hash.includes('{self.p2}') && document.querySelector('#brief-form')")
        self.assertIsNone(self.js("document.querySelector('dialog[open]')"))
        self.br.type_into("#brief-constraints", "No caffeine claims (fictional).")
        hash0 = self.js("location.hash")
        self.br.eval(f"location.hash = '#/partner?brand={self.A}&project={self.p1}'")
        self.br.wait("document.querySelector('dialog[open] [data-testid=unsaved-warning]')")
        self.assertIn("the project brief", self.js("document.querySelector('[data-testid=unsaved-warning]').textContent"))
        self.br.click("#dialog-cancel")  # Stay
        self.br.pump(0.5)
        self.assertEqual(self.js("location.hash"), hash0)
        self.assertEqual(self.js("document.querySelector('#brief-constraints').value"), "No caffeine claims (fictional).")
        self.br.click(f"[data-ws='{self.B}']")  # cross-workspace
        self.br.wait("document.querySelector('dialog[open] [data-testid=unsaved-warning]')")
        self.br.click("#dialog-cancel")

    def test_bv12_composes_with_existing_leave(self):
        self.open_brief()
        # Stand-in for an F4-D.3 guard installed after the form (mlHold replaces state.leave); a later brief input re-wraps it.
        self.js("state.leave = () => 'the record editor (fictional stand-in)'")
        self.br.type_into("#brief-notes", "Edit after the editor guard (fictional).")
        self.br.eval(f"location.hash = '#/partner?brand={self.A}&project={self.p2}'")
        self.br.wait("document.querySelector('dialog[open] [data-testid=unsaved-warning]')")
        t = self.js("document.querySelector('[data-testid=unsaved-warning]').textContent")
        self.assertIn("the project brief", t)
        self.assertIn("the record editor (fictional stand-in)", t)
        self.br.click("#dialog-cancel")

    # ---------- BV13 ----------
    def test_bv13_history_read_only_and_inert(self):
        base = len(self.rows())
        self.c.call("POST", self.url(), body(base, objective="<img src=x onerror=window.__pwn=1> (fictional)"))
        self.c.call("POST", self.url(), body(base + 1, objective="Current (fictional)"))
        self.open_brief()
        self.br.pump(0.5)
        self.assertIsNone(self.js("window.__pwn || null"))
        self.assertIn(f"The current version is {base + 2}", self.js("document.querySelector('#main').textContent"))
        self.assertTrue(self.js(f"!!document.querySelector('details.version[data-version=\"{base + 1}\"]')"))
        self.assertEqual(self.js("document.querySelector('#brief-objective').value"), "Current (fictional)")


if __name__ == "__main__":
    unittest.main()
