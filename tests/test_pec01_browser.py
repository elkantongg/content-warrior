"""CW-PARALLEL-PROJECT-ENTRY-CONTINUITY-01 (docs/PEC01_ACCEPTANCE.md E1–E10) in headless Chrome (tests/cdp.py).

AUTHORED ONLY: not executed in the task that wrote it (0 runs, including syntax checks). All data is FICTIONAL.
Real producer: the local test server (E1, E2 empty, E3, E6, E9, E10). SIMULATED: responses replaced through
CDP Fetch.fulfillRequest (E4, E5, E7, E8); each simulated test says so in its name and docstring.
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


def b64(obj):
    return base64.b64encode(json.dumps(obj).encode()).decode()


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class ProjectEntryContinuity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="cw-pec01-")
        cls.server = Server(cls.tmp)
        cls.c = Client(cls.server)
        cls.c.login()
        st, a = cls.c.call("POST", "/api/brands", {"name": "Workspace A (fictional)"})
        assert st == 201
        st, e = cls.c.call("POST", "/api/brands", {"name": "Workspace E (fictional, empty)"})
        assert st == 201
        cls.A, cls.E = a["id"], e["id"]
        cls.p = {}
        for key, name, status in (("one", "Spring launch (fictional)", "active"), ("two", "Archive reel (fictional)", "archived"),
                                  ("three", "Podcast teaser (fictional)", "draft")):
            st, p = cls.c.call("POST", f"/api/brands/{cls.A}/projects", {"name": name, "status": status, "summary": f"{key} summary"})
            assert st == 201
            cls.p[key] = p["id"]
        for v in (1, 2):  # setup: two real briefs on project one (fictional)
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
        self.br.eval(f"location.hash = {json.dumps(hash_)}")
        self.br.wait_route(hash_)

    def requests_log_start(self):
        self.js("window.__pe = []; if (!window.__peWrapped) { window.__peWrapped = true; const f = window.fetch;"
                " window.fetch = (u, o) => { window.__pe.push([(o && o.method) || 'GET', String(u)]); return f(u, o); }; }")

    def requests_log(self):
        return self.js("window.__pe")

    def simulate(self, url_pattern, body, status=200):
        """SIMULATED response for the next request matching url_pattern (bounded wait, then Fetch.disable)."""
        self.br.send("Fetch.enable", {"patterns": [{"urlPattern": url_pattern, "requestStage": "Request"}]})
        self.br.events.clear()
        return {"body": body, "status": status}

    def fulfil_next(self, sim, timeout=10):
        t0, paused = time.time(), None
        while time.time() - t0 < timeout and not paused:
            self.br.pump(0.1)
            paused = next((e for e in self.br.events if e.get("method") == "Fetch.requestPaused"), None)
        self.assertIsNotNone(paused, "request was not intercepted")
        self.br.send("Fetch.fulfillRequest", {"requestId": paused["params"]["requestId"], "responseCode": sim["status"],
                                              "responseHeaders": [{"name": "Content-Type", "value": "application/json"}],
                                              "body": b64(sim["body"])})
        self.br.send("Fetch.disable")

    def real_row(self, key):
        rows = self.c.call("GET", f"/api/brands/{self.A}/projects")[1]["projects"]
        return next(r for r in rows if r["id"] == self.p[key])

    def switch_ws(self, bid):
        self.br.click(f"[data-ws='{bid}']")
        self.br.wait(f"document.body.dataset.workspace === '{bid}'")

    # ------------------------------------------------------------ E1/E10 real producer list
    def test_e1_real_list_order_links_brief_version(self):
        self.switch_ws(self.A)
        self.requests_log_start()
        self.go("#/projects")
        api = [r["id"] for r in self.c.call("GET", f"/api/brands/{self.A}/projects")[1]["projects"]]
        shown = self.js("[...document.querySelectorAll('[data-testid=project-list] li[data-project]')].map(li => li.dataset.project)")
        self.assertEqual(shown, api)  # producer order kept
        meta = self.js(f"document.querySelector(\"li[data-project='{self.p['one']}'] .meta\").textContent")
        self.assertIn("brief v2", meta)
        meta3 = self.js(f"document.querySelector(\"li[data-project='{self.p['three']}'] .meta\").textContent")
        self.assertIn("brief not started", meta3)
        self.assertTrue(self.js(f"!!document.querySelector(\"a[href='#/brand/{self.A}/projects/new']\")"))  # E10 New project kept
        self.assertFalse(any(m != "GET" for m, _ in self.requests_log()))  # E10 no mutation

    # ------------------------------------------------------------ E2/E3 filter locally, no matches, clear
    def test_e2_e3_filter_search_no_match_clear(self):
        self.switch_ws(self.A)
        self.go("#/projects")
        self.requests_log_start()
        self.js("const s = document.querySelector('#pe-status'); s.value = 'archived'; s.dispatchEvent(new Event('change'))")
        vis = self.js("[...document.querySelectorAll('li[data-project]')].filter(li => !li.hidden).map(li => li.dataset.project)")
        self.assertEqual(vis, [self.p["two"]])
        self.br.type_into("#pe-search", "no such project zz")
        self.assertFalse(self.js("document.querySelector('[data-testid=pe-nomatch]').hidden"))
        self.assertIn("No projects match", self.js("document.querySelector('#main').innerText"))
        self.br.click("[data-testid=pe-clear]")
        self.assertEqual(self.js("[...document.querySelectorAll('li[data-project]')].filter(li => !li.hidden).length"), 3)
        self.assertEqual(self.requests_log(), [])  # E3: filtering is local only

    def test_e2_real_empty_workspace(self):
        self.switch_ws(self.E)
        self.go("#/projects")
        self.assertTrue(self.js("!!document.querySelector('[data-testid=pe-none]')"))
        self.assertFalse(self.js("!!document.querySelector('[data-testid=pe-nomatch]')"))
        self.assertFalse(self.js("!!document.querySelector('[data-testid=pe-unreadable]')"))

    # ------------------------------------------------------------ E4/E5 simulated malformed lists
    def test_e4_simulated_malformed_wrapper(self):
        """SIMULATED: list wrapper is not an array."""
        self.switch_ws(self.A)
        self.go("#/partner")
        sim = self.simulate(f"*/api/brands/{self.A}/projects", {"projects": {"0": "x"}})
        self.js("location.hash = '#/projects'")
        self.fulfil_next(sim)
        self.br.wait_route("#/projects")
        self.assertTrue(self.js("!!document.querySelector('[data-testid=pe-unreadable]')"))
        self.assertEqual(self.js("document.querySelectorAll('a[href*=\"/project/pr_\"]').length"), 0)

    def test_e5_simulated_invalid_rows_excluded_partial(self):
        """SIMULATED: one valid real row plus foreign, duplicate, nameless, bad-status and bad-version rows."""
        self.switch_ws(self.A)
        good = self.real_row("one")
        bad = [dict(good, id="pr_00000000000000a1", brand_id=FOREIGN, name="Foreign leak (fictional)"),
               dict(good, id="pr_00000000000000a2", name=""),
               dict(good, id="pr_00000000000000a3", status="paused", name="Bad status (fictional)"),
               dict(good, id="pr_00000000000000a4", brief_version=0, name="Zero version (fictional)"),
               dict(good, id="pr_00000000000000a5", brief_version="2", name="String version (fictional)"),
               dict(good, id="pr_00000000000000a6", brief_version=1.5, name="Fraction version (fictional)"),
               dict(good, id="pr_00000000000000a7", name="Dup one (fictional)"),
               dict(good, id="pr_00000000000000a7", name="Dup two (fictional)")]
        self.go("#/partner")
        sim = self.simulate(f"*/api/brands/{self.A}/projects", {"projects": [good] + bad})
        self.js("location.hash = '#/projects'")
        self.fulfil_next(sim)
        self.br.wait_route("#/projects")
        shown = self.js("[...document.querySelectorAll('li[data-project]')].map(li => li.dataset.project)")
        self.assertEqual(shown, [good["id"]])
        self.assertTrue(self.js("!!document.querySelector('[data-testid=pe-partial]')"))
        html = self.js("document.querySelector('#main').innerHTML")
        for r in bad:
            if r["name"]:
                self.assertNotIn(r["name"], html)
        self.assertNotIn(FOREIGN, html)

    # ------------------------------------------------------------ E6 real briefs
    def test_e6_real_brief_history(self):
        self.switch_ws(self.A)
        h = f"#/brand/{self.A}/project/{self.p['one']}"
        self.go(h)
        self.assertIn("version 2 of 2", self.js("document.querySelector('#main').innerText"))
        self.assertEqual(self.js(f"state.proj['{self.A}'].id"), self.p["one"])

    # ------------------------------------------------------------ E7 simulated unverifiable briefs
    def test_e7_simulated_brief_history_unverified(self):
        """SIMULATED: gapped, duplicate, foreign, ascending and non-array brief histories."""
        self.switch_ws(self.A)
        pid = self.p["one"]
        real = self.c.call("GET", f"/api/brands/{self.A}/projects/{pid}/briefs")[1]["briefs"]
        cases = {"gapped": [dict(real[0], version=3), real[1]], "duplicate": [real[0], dict(real[1], version=2)],
                 "foreign": [real[0], dict(real[1], brand_id=FOREIGN)], "ascending": list(reversed(real)),
                 "non_array": {"0": real[0]}}
        h = f"#/brand/{self.A}/project/{pid}"
        for name, briefs in cases.items():
            with self.subTest(name):
                self.go("#/partner")
                sim = self.simulate(f"*/api/brands/{self.A}/projects/{pid}/briefs", {"briefs": briefs})
                self.js(f"location.hash = {json.dumps(h)}")
                self.fulfil_next(sim)
                self.br.wait_route(h)
                text = self.js("document.querySelector('#main').innerText")
                self.assertTrue(self.js("!!document.querySelector('[data-testid=pe-brief-unverified]')"))
                self.assertNotIn(" of 2", text)
                for sel in ("[data-testid=open-overview]", f"a[href='#/brand/{self.A}/project/{pid}/edit']",
                            f"a[href='#/partner?brand={self.A}&project={pid}']"):
                    self.assertTrue(self.js(f"!!document.querySelector({json.dumps(sel)})"), sel)

    # ------------------------------------------------------------ E8 simulated mismatched project
    def test_e8_simulated_project_identity_mismatch(self):
        """SIMULATED: project reply names another project / workspace."""
        self.switch_ws(self.A)
        self.go(f"#/brand/{self.A}/project/{self.p['two']}")
        before = self.js(f"state.proj['{self.A}'].id")
        pid = self.p["three"]
        wrong = dict(self.real_row("one"), brand_id=FOREIGN)
        wrong.pop("brief_version", None)
        h = f"#/brand/{self.A}/project/{pid}"
        sim = self.simulate(f"*/api/brands/{self.A}/projects/{pid}", wrong)
        self.js(f"location.hash = {json.dumps(h)}")
        self.fulfil_next(sim)
        self.br.wait_route(h)
        self.assertTrue(self.js("!!document.querySelector('[data-testid=pe-project-invalid]')"))
        self.assertEqual(self.js(f"state.proj['{self.A}'].id"), before)
        self.assertFalse(self.js(f"!!document.querySelector(\"a[href='#/partner?brand={self.A}&project={pid}']\")"))
        self.assertFalse(self.js(f"!!document.querySelector(\"a[href='#/brand/{self.A}/project/{pid}/edit']\")"))

    # ------------------------------------------------------------ E9 stale real reply
    def test_e9_stale_detail_reply_after_switch(self):
        """Real producer reply, held with Fetch (continueRequest, not fulfilled) until after a workspace switch."""
        self.switch_ws(self.A)
        self.go(f"#/brand/{self.A}/project/{self.p['two']}")
        before = self.js(f"state.proj['{self.A}'].id")
        pid = self.p["three"]
        self.br.send("Fetch.enable", {"patterns": [{"urlPattern": f"*/api/brands/{self.A}/projects/{pid}", "requestStage": "Request"}]})
        self.br.events.clear()
        self.js(f"location.hash = '#/brand/{self.A}/project/{pid}'")
        t0, paused = time.time(), None
        while time.time() - t0 < 10 and not paused:
            self.br.pump(0.1)
            paused = next((e for e in self.br.events if e.get("method") == "Fetch.requestPaused"), None)
        self.assertIsNotNone(paused)
        self.switch_ws(self.E)
        self.br.wait("document.querySelector('#main .page-head h1')")
        hash_e = self.js("location.hash")
        self.br.send("Fetch.continueRequest", {"requestId": paused["params"]["requestId"]})
        self.br.send("Fetch.disable")
        self.br.pump(1.0)
        self.assertEqual(self.js("location.hash"), hash_e)
        self.assertNotIn(pid, self.js("document.querySelector('#main').innerHTML"))
        self.assertEqual(self.js(f"state.proj['{self.A}'].id"), before)


if __name__ == "__main__":
    unittest.main()
