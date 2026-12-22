"""CW-PARALLEL-PROJECT-ENTRY-CONTINUITY-02 (docs/PEC01_ACCEPTANCE.md amendment 1, F1–F12) in headless Chrome (tests/cdp.py).

AUTHORED ONLY: not executed in the task that wrote it (0 runs, including syntax checks). All data is FICTIONAL.
Separate fixture directory from test_pec01_browser.py. REAL producer: F4, F6, F8 counts with real rows, F10, F12.
SIMULATED (CDP Fetch.fulfillRequest, labelled in each docstring): F1–F3, F5, F7, F9, F11. Fetch interception is
always disabled in `finally`, so a failed assertion cannot leave the next test intercepted.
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

FOREIGN = "br_00000000000000ff"
NO_REPLY = object()


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class ProjectEntryCorrection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="cw-pec02-")
        cls.server = Server(cls.tmp)
        cls.c = Client(cls.server)
        cls.c.login()
        cls.A = cls.c.call("POST", "/api/brands", {"name": "Workspace A2 (fictional)"})[1]["id"]
        cls.B = cls.c.call("POST", "/api/brands", {"name": "Workspace B2 (fictional)"})[1]["id"]
        cls.p = {}
        for key, name, status, summary in (("one", "Harbour film (fictional)", "active", "one summary"),
                                           ("blank", "Blank fields (fictional)", "draft", "")):
            st, p = cls.c.call("POST", f"/api/brands/{cls.A}/projects", {"name": name, "status": status, "summary": summary})
            assert st == 201
            cls.p[key] = p["id"]
        for v in (1, 2):
            st, _ = cls.c.call("POST", f"/api/brands/{cls.A}/projects/{cls.p['one']}/briefs",
                               {"objective": f"Objective v{v} (fictional)", "base_version": v - 1})
            assert st in (200, 201), st
        cls.br = Browser()
        cls.br.navigate(new_link(cls.tmp))
        cls.br.wait("document.querySelector('#nav a')")

    @classmethod
    def tearDownClass(cls):
        cls.br.close()
        cls.server.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    # ------------------------------------------------------------ helpers
    def js(self, expr):
        return self.br.eval(expr)

    def go(self, hash_):
        self.js(f"location.hash = {json.dumps(hash_)}")
        self.br.wait_route(hash_)

    def switch_ws(self, bid):
        self.br.click(f"[data-ws='{bid}']")
        self.br.wait(f"document.body.dataset.workspace === '{bid}'")

    def log_start(self):
        self.js("window.__pe2 = []; if (!window.__pe2Wrapped) { window.__pe2Wrapped = true; const f = window.fetch;"
                " window.fetch = (u, o) => { window.__pe2.push([(o && o.method) || 'GET', new URL(String(u), location.href).pathname]);"
                " return f(u, o); }; }")

    def log(self):
        return [tuple(x) for x in self.js("window.__pe2")]

    def proj(self):
        return self.js(f"(state.proj['{self.A}'] || {{}}).id || null")

    def paused(self, timeout=10):
        t0 = time.time()
        while time.time() - t0 < timeout:
            self.br.pump(0.1)
            ev = next((e for e in self.br.events if e.get("method") == "Fetch.requestPaused"), None)
            if ev:
                return ev["params"]["requestId"]
        self.fail("request was not intercepted")

    def visit_with(self, url_pattern, hash_, raw=None, status=200):
        """SIMULATED: fulfil the next request matching url_pattern with raw bytes, then wait for hash_ to mount exactly."""
        self.br.send("Fetch.enable", {"patterns": [{"urlPattern": url_pattern, "requestStage": "Request"}]})
        self.br.events.clear()
        try:
            self.js(f"location.hash = {json.dumps(hash_)}")
            rid = self.paused()
            self.br.send("Fetch.fulfillRequest", {"requestId": rid, "responseCode": status,
                                                  "responseHeaders": [{"name": "Content-Type", "value": "application/json"}],
                                                  "body": base64.b64encode(raw if raw is not None else b"").decode()})
        finally:
            self.br.send("Fetch.disable")
        self.br.wait_route(hash_)

    def real(self, path):
        st, d = self.c.call("GET", path)
        assert st == 200, st
        return d

    def text(self):
        return self.js("document.querySelector('#main').innerText")

    def links(self):
        return self.js("document.querySelectorAll('#main a[href*=\"/project/pr_\"], #main a[href*=\"project=pr_\"]').length")

    # ------------------------------------------------------------ F1 list unreadable (simulated)
    def test_f1_simulated_list_null_broken_500(self):
        """SIMULATED: empty 200 body (api() -> null), broken JSON, HTTP 500."""
        self.switch_ws(self.A)
        for name, raw, status in (("null", b"", 200), ("broken", b"{\"projects\": [", 200), ("http500", b"{\"error\": \"x\"}", 500)):
            with self.subTest(name):
                self.go("#/partner")
                self.visit_with(f"*/api/brands/{self.A}/projects", "#/projects", raw, status)
                self.assertTrue(self.js("!!document.querySelector('[data-testid=pe-unreadable]')"))
                self.assertEqual(self.links(), 0)
                self.assertNotIn("Something went wrong", self.text())

    # ------------------------------------------------------------ F2 detail null / broken (simulated)
    def test_f2_simulated_detail_null_broken(self):
        """SIMULATED: project reply empty 200 body and broken JSON."""
        self.switch_ws(self.A)
        pid = self.p["blank"]
        h = f"#/brand/{self.A}/project/{pid}"
        for name, raw in (("null", b""), ("broken", b"{\"id\":")):
            with self.subTest(name):
                self.go("#/partner")
                before = self.proj()
                self.visit_with(f"*/api/brands/{self.A}/projects/{pid}", h, raw)
                self.assertTrue(self.js("!!document.querySelector('[data-testid=pe-project-invalid]')"))
                self.assertEqual(self.proj(), before)
                self.assertEqual(self.links(), 0)

    # ------------------------------------------------------------ F3 incomplete metadata (simulated)
    def test_f3_simulated_incomplete_project_metadata(self):
        """SIMULATED: real row with one required field removed, wrong-typed or an unparseable date."""
        self.switch_ws(self.A)
        good = next(r for r in self.real(f"/api/brands/{self.A}/projects")["projects"] if r["id"] == self.p["one"])
        detail = self.real(f"/api/brands/{self.A}/projects/{self.p['one']}")
        mutations = {"no_summary": ("summary", None), "summary_num": ("summary", 3), "no_direction": ("creative_direction", None),
                     "direction_null": ("creative_direction", NO_REPLY), "no_created": ("created_at", None),
                     "bad_updated": ("updated_at", "yesterday"), "no_version": ("version", None), "version_str": ("version", "1"),
                     "order": ("created_at", "2999-01-01T00:00:00.000+00:00")}
        for name, (field, val) in mutations.items():
            with self.subTest(name):
                row, det = dict(good), dict(detail)
                for r in (row, det):
                    if val is None:
                        r.pop(field, None)
                    else:
                        r[field] = None if val is NO_REPLY else val
                self.go("#/partner")
                self.visit_with(f"*/api/brands/{self.A}/projects", "#/projects", json.dumps({"projects": [row]}).encode())
                self.assertTrue(self.js("!!document.querySelector('[data-testid=pe-allinvalid]')"))
                self.assertEqual(self.links(), 0)
                self.go("#/partner")
                before = self.proj()
                self.visit_with(f"*/api/brands/{self.A}/projects/{self.p['one']}", f"#/brand/{self.A}/project/{self.p['one']}",
                                json.dumps(det).encode())
                self.assertTrue(self.js("!!document.querySelector('[data-testid=pe-project-invalid]')"))
                self.assertEqual(self.proj(), before)

    # ------------------------------------------------------------ F4 genuine blank (real)
    def test_f4_real_blank_fields_valid(self):
        self.switch_ws(self.A)
        self.go(f"#/brand/{self.A}/project/{self.p['blank']}")
        self.assertFalse(self.js("!!document.querySelector('[data-testid=pe-project-invalid]')"))
        self.assertIn("No direction recorded.", self.text())
        self.assertIn("No brief yet.", self.text())
        self.assertEqual(self.proj(), self.p["blank"])

    # ------------------------------------------------------------ F5 incomplete briefs (simulated)
    def test_f5_simulated_incomplete_brief_rows(self):
        """SIMULATED: real brief rows with a missing field, wrong type, wrong source or bad created_at."""
        self.switch_ws(self.A)
        pid = self.p["one"]
        real = self.real(f"/api/brands/{self.A}/projects/{pid}/briefs")["briefs"]
        top = dict(real[0])
        top.pop("notes")
        cases = {"missing_notes": [top, real[1]], "objective_num": [dict(real[0], objective=5), real[1]],
                 "source": [dict(real[0], source="ai"), real[1]], "created_bad": [real[0], dict(real[1], created_at="")],
                 "truncated": [real[0]]}
        h = f"#/brand/{self.A}/project/{pid}"
        for name, briefs in cases.items():
            with self.subTest(name):
                self.go("#/partner")
                self.visit_with(f"*/api/brands/{self.A}/projects/{pid}/briefs", h, json.dumps({"briefs": briefs}).encode())
                self.assertTrue(self.js("!!document.querySelector('[data-testid=pe-brief-unverified]')"))
                self.assertNotIn("latest returned", self.text().lower())
                self.assertEqual(self.proj(), pid)  # conversation-first entry stays available
                self.assertTrue(self.js(f"!!document.querySelector(\"a[href='#/partner?brand={self.A}&project={pid}']\")"))

    # ------------------------------------------------------------ F6 returned-history wording (real)
    def test_f6_real_history_returned_not_total(self):
        self.switch_ws(self.A)
        self.go(f"#/brand/{self.A}/project/{self.p['one']}")
        self.assertIn("latest returned: version 2", self.js("document.querySelector('[data-testid=pe-brief-latest]').textContent"))
        self.assertIn("2 versions returned", self.js("document.querySelector('[data-testid=pe-brief-returned]').textContent"))
        self.assertNotIn(" of 2", self.text())

    # ------------------------------------------------------------ F7 all invalid (simulated)
    def test_f7_simulated_all_invalid(self):
        """SIMULATED: two foreign rows only."""
        self.switch_ws(self.A)
        good = self.real(f"/api/brands/{self.A}/projects")["projects"][0]
        rows = [dict(good, brand_id=FOREIGN, name="Foreign one (fictional)"),
                dict(good, id="pr_00000000000000b2", brand_id=FOREIGN, name="Foreign two (fictional)")]
        self.go("#/partner")
        self.visit_with(f"*/api/brands/{self.A}/projects", "#/projects", json.dumps({"projects": rows}).encode())
        self.assertIn("None of the 2 entries", self.text())
        self.assertFalse(self.js("!!document.querySelector('[data-testid=pe-none]')"))
        self.assertEqual(self.links(), 0)
        self.assertNotIn("Foreign", self.js("document.querySelector('#main').innerHTML"))

    # ------------------------------------------------------------ F8 partial counts (simulated wrapper, real rows)
    def test_f8_simulated_partial_counts_and_filter(self):
        """SIMULATED wrapper: both real rows plus one row without updated_at."""
        self.switch_ws(self.A)
        rows = self.real(f"/api/brands/{self.A}/projects")["projects"]
        bad = dict(rows[0], id="pr_00000000000000c3", name="No date (fictional)")
        bad.pop("updated_at")
        self.go("#/partner")
        self.visit_with(f"*/api/brands/{self.A}/projects", "#/projects", json.dumps({"projects": rows + [bad]}).encode())
        self.assertIn("showing 2 verified of 3 returned", self.js("document.querySelector('[data-testid=pe-partial]').textContent"))
        self.assertEqual(self.js("document.querySelector('[data-testid=pe-count]').textContent"), "2 verified of 3 returned")
        self.log_start()
        self.js("const s = document.querySelector('#pe-status'); s.value = 'draft'; s.dispatchEvent(new Event('change'))")
        self.assertEqual(self.js("document.querySelector('[data-testid=pe-count]').textContent"), "1 of 2 verified shown")
        self.br.click("[data-testid=pe-clear]")
        self.assertEqual(self.js("[...document.querySelectorAll('li[data-project]')].filter(li => !li.hidden).length"), 2)
        self.assertEqual(self.log(), [])  # F12: filter and clear are local only

    # ------------------------------------------------------------ F9 brand metadata (simulated)
    def test_f9_simulated_brand_invalid(self):
        """SIMULATED: brand reply with another id, and with a blank name."""
        self.switch_ws(self.A)
        brand = self.real(f"/api/brands/{self.A}")
        pid = self.p["blank"]
        for name, b in (("wrong_id", dict(brand, id=FOREIGN)), ("blank_name", dict(brand, name=" "))):
            with self.subTest(name):
                self.go("#/partner")
                before = self.proj()
                self.visit_with(f"*/api/brands/{self.A}", f"#/brand/{self.A}/project/{pid}", json.dumps(b).encode())
                self.assertTrue(self.js("!!document.querySelector('[data-testid=pe-project-invalid]')"))
                self.assertEqual(self.proj(), before)

    # ------------------------------------------------------------ F10/F11 stale replies
    def _held_detail(self, pid, leave, respond):
        """Hold the project request for pid, run leave() (old route stays connected until then), then respond(requestId)."""
        h = f"#/brand/{self.A}/project/{pid}"
        self.br.send("Fetch.enable", {"patterns": [{"urlPattern": f"*/api/brands/{self.A}/projects/{pid}", "requestStage": "Request"}]})
        self.br.events.clear()
        try:
            self.js(f"location.hash = {json.dumps(h)}")
            rid = self.paused()
            dest = leave()
            self.br.wait_route(dest)  # the new route is mounted exactly
            respond(rid)
        finally:
            self.br.send("Fetch.disable")
        self.br.pump(1.0)  # bounded settlement of the old request
        return dest

    def _check_stale(self, dest, pid, before):
        self.assertEqual(self.js("location.hash"), dest)
        self.assertEqual(self.js("state.shownHash"), dest)
        self.assertNotIn(pid, self.js("document.querySelector('#main').innerHTML"))
        self.assertNotIn("Something went wrong", self.text())
        self.assertEqual(self.proj(), before)

    def test_f10_real_delayed_success_same_workspace_nav(self):
        """REAL producer reply released after a same-workspace navigation."""
        self.switch_ws(self.A)
        self.go(f"#/brand/{self.A}/project/{self.p['blank']}")
        before = self.proj()
        dest = self._held_detail(self.p["one"], lambda: (self.js("location.hash = '#/projects'"), "#/projects")[1],
                                 lambda rid: self.br.send("Fetch.continueRequest", {"requestId": rid}))
        self._check_stale(dest, self.p["one"], before)

    def test_f11_simulated_delayed_error_nav_and_switch(self):
        """SIMULATED 500 released after a same-workspace navigation, and after a workspace switch."""
        fail = lambda rid: self.br.send("Fetch.fulfillRequest", {"requestId": rid, "responseCode": 500,  # noqa: E731
                                                                 "responseHeaders": [{"name": "Content-Type", "value": "application/json"}],
                                                                 "body": base64.b64encode(b"{\"error\": \"simulated\"}").decode()})

        def to_b():
            self.br.click(f"[data-ws='{self.B}']")
            self.br.wait(f"document.body.dataset.workspace === '{self.B}'")
            return self.js("location.hash")
        for name, leave in (("nav", lambda: (self.js("location.hash = '#/projects'"), "#/projects")[1]), ("switch", to_b)):
            with self.subTest(name):
                self.switch_ws(self.A)
                self.go(f"#/brand/{self.A}/project/{self.p['blank']}")
                before = self.proj()
                dest = self._held_detail(self.p["one"], leave, fail)
                self._check_stale(dest, self.p["one"], before)

    # ------------------------------------------------------------ F12 exact request log (real)
    def test_f12_real_request_log(self):
        self.switch_ws(self.A)
        self.go("#/partner")
        allowed_put = ("PUT", "/api/workspace-state")
        self.log_start()
        self.go("#/projects")
        self.br.pump(0.5)
        got = self.log()
        self.assertEqual([x for x in got if x != allowed_put], [("GET", "/api/brands"), ("GET", f"/api/brands/{self.A}/projects")])
        self.assertLessEqual(got.count(allowed_put), 1)
        pid = self.p["one"]
        self.log_start()
        self.go(f"#/brand/{self.A}/project/{pid}")
        self.br.pump(0.5)
        got = self.log()
        self.assertEqual(sorted(x for x in got if x != allowed_put),
                         sorted([("GET", f"/api/brands/{self.A}"), ("GET", f"/api/brands/{self.A}/projects/{pid}"),
                                 ("GET", f"/api/brands/{self.A}/projects/{pid}/briefs")]))
        self.assertLessEqual(got.count(allowed_put), 1)


if __name__ == "__main__":
    unittest.main()
