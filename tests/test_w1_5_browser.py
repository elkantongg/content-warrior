"""W1.5 click-through in headless Google Chrome (tests/cdp.py): W1, W2, W6, W8, W9, W12, W14, W15.

Real mouse clicks and keyboard text input on the running app. Workspaces are FICTIONAL (the names are the
founder's example categories, used as test data; none is hard-coded in cw/). Setup that is not part of the
workspace workflow (brand fields and projects inside each workspace) uses the API and is labelled as setup.
Screenshots of the real app are written to evidence/w1_5/screenshots/.
"""
import json
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import CHROME, REPO, Client, Server  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402

OUT = REPO / "evidence" / "w1_5"
WS = [  # name, colour swatch, icon  (fictional test workspaces)
    ("Personal Branding (fictional)", "#7A4E9E", "person"),
    ("Trading Content (fictional)", "#1F7A8C", "chart"),
    ("Inspirational Content (fictional)", "#C08A1E", "spark"),
    ("Product Advertisements (fictional)", "#B5523B", "bag"),
]
KNOW = {  # setup: distinct brand knowledge per workspace (fictional)
    0: {"positioning": "Calm founder-led storytelling (fictional P).", "tone_of_voice": "First person, plain (fictional P)."},
    1: {"positioning": "Daily market context without hype (fictional T).", "tone_of_voice": "Precise, numbers first (fictional T)."},
    2: {"positioning": "Quiet encouragement for long projects (fictional I).", "tone_of_voice": "Warm, short sentences (fictional I)."},
    3: {"positioning": "Product truth over lifestyle gloss (fictional A).", "tone_of_voice": "Direct, tactile (fictional A)."},
}
# #169: true once the CURRENT route has drawn #main. Nav, rail and workspace name change before that, and the page
# still on screen until then ("Loading…" or the previous route's) also has a heading. Same test as Browser.wait_route.
DRAWN = ("state.shownHash === (location.hash || '#/partner') && document.querySelector('main').dataset.nav === String(state.nav)"
         " && document.querySelector('#main .page-head h1')")


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class WorkspaceClickThrough(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="cw-w15-ui-")
        cls.server = Server(cls.tmp)
        cls.c = Client(cls.server)
        cls.c.login()
        cls.br = Browser()
        cls.br.navigate(new_link(cls.tmp))
        cls.br.wait("document.querySelector('#nav a') && document.querySelector('#ws-create') && " + DRAWN)
        cls.ids, cls.projects, cls.shots, cls.timing = [], {}, [], {}
        (OUT / "screenshots").mkdir(parents=True, exist_ok=True)

    @classmethod
    def tearDownClass(cls):
        cls.br.close()
        cls.server.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def js(self, expr):
        return self.br.eval(expr)

    def capture(self, name):
        self.br.pump(0.3)
        path = OUT / "screenshots" / f"w1_5_{len(type(self).shots) + 1:02d}_{name}.png"
        self.br.screenshot(path)
        type(self).shots.append(path.name)

    def main_html(self):
        return self.js("document.querySelector('#main').innerHTML + document.querySelector('#nav').innerHTML")

    def active(self):
        return self.js("document.body.dataset.workspace")

    def switch(self, i):
        t0 = time.perf_counter()
        self.br.click(f"[data-ws='{self.ids[i]}']")
        self.br.wait(f"document.body.dataset.workspace === '{self.ids[i]}' && {DRAWN}"
                     f" && (!document.querySelector('[data-testid=ctx-workspace]') || document.querySelector('[data-testid=ctx-workspace]').dataset.ws === '{self.ids[i]}')")
        return (time.perf_counter() - t0) * 1000

    def assert_only(self, i):
        """W6: everything on screen belongs to workspace i."""
        me = self.ids[i]
        self.assertEqual(self.active(), me)
        self.assertEqual(self.js("document.querySelector('[data-ws][aria-current=true]').dataset.ws"), me)
        self.assertEqual(self.js("document.querySelector('[data-testid=ws-name]').textContent"), WS[i][0])
        html = self.main_html()
        for j, other in enumerate(self.ids):
            if j == i:
                continue
            self.assertNotIn(other, html, f"workspace {j} id inside workspace {i}'s page")
            for pid in self.projects.get(other, []):
                self.assertNotIn(pid, html)
            self.assertNotIn(KNOW[j]["positioning"], html)
        self.assertIn(KNOW[i]["positioning"], html)

    # ---------------------------------------------------------------- W1/W2/W12 create four workspaces by clicks
    def test_a_create_four_workspaces(self):
        br = self.br
        self.assertIn("Create your first workspace", self.js("document.querySelector('#main').innerText"))
        self.capture("empty_first_run")
        for n, (name, colour, icon) in enumerate(WS):
            br.click("#ws-create")
            br.wait("document.querySelector('dialog[open] #ws-name-input')")
            br.type_into("#ws-name-input", name)
            br.click(f"dialog[open] .swatch[data-color='{colour}']")
            br.click(f"dialog[open] .icon-opt[data-icon='{icon}']")
            if n == 0:
                self.capture("create_workspace_dialog")
            br.click("#dialog-confirm")
            br.wait(f"document.querySelectorAll('.ws-tile[data-ws]').length === {n + 1} && document.querySelector('[data-testid=ws-name]')"
                    f" && document.querySelector('[data-testid=ws-name]').textContent === {json.dumps(name)} && {DRAWN}")
            type(self).ids.append(self.active())
        api = {b["id"]: b for b in self.c.call("GET", "/api/brands")[1]["brands"]}
        for wid, (name, colour, icon) in zip(self.ids, WS):
            self.assertEqual((api[wid]["name"], api[wid]["ws_color"], api[wid]["ws_icon"]), (name, colour, icon))
        self.assertEqual(len(set(self.ids)), 4)
        # setup (API): distinct brand knowledge and one project per workspace
        for i, wid in enumerate(self.ids):
            b = self.c.call("GET", f"/api/brands/{wid}")[1]
            assert self.c.call("PUT", f"/api/brands/{wid}", {"version": b["version"], **KNOW[i]})[0] == 200
            st, p = self.c.call("POST", f"/api/brands/{wid}/projects", {"name": f"{WS[i][0].split(' (')[0]} — first project (fictional)"})
            assert st == 201
            type(self).projects[wid] = [p["id"]]

    # ---------------------------------------------------------------- W6/W15 switching updates everything
    def test_b_switching_updates_whole_context(self):
        br = self.br
        br.click("a[data-cap=partner]")
        br.wait("location.hash.startsWith('#/partner')")
        times = []
        for i in (0, 1, 2, 3, 0, 2, 1, 3, 2, 0):
            times.append(self.switch(i))
            br.wait("document.querySelector('#ctx-project')")
            self.assert_only(i)
        type(self).timing["switch_ms"] = times
        self.capture("partner_personal_branding")
        for key in ("brands", "projects", "references", "consultation", "deliverables", "marketing"):
            br.click(f"a[data-cap={key}]")
            br.wait(f"document.querySelector('#nav a.active') && document.querySelector('#nav a.active').dataset.cap === '{key}'"
                    f" && {DRAWN}")
            br.pump(0.3)
            html = self.main_html()
            for j in (1, 2, 3):
                self.assertNotIn(self.ids[j], html, key)
            if key == "marketing":
                self.assertIn("does not work yet", self.js("document.querySelector('#main').innerText"))
        self.capture("marketing_office_unavailable")
        br.click("a[data-cap=brands]")
        br.wait("document.querySelector('#main h1') && document.querySelector('#main').innerText.includes('Calm founder-led')")
        self.capture("brand_knowledge_personal_branding")
        # a switch from a page without a brand in its route keeps the section and shows the new workspace's records
        self.switch_to_section(1, "brands")
        self.assertIn(KNOW[1]["positioning"], self.js("document.querySelector('#main').innerText"))
        self.assertNotIn(KNOW[0]["positioning"], self.js("document.querySelector('#main').innerText"))
        self.capture("brand_knowledge_trading_content")
        self.assertLessEqual(statistics.median(times), 500)

    def switch_to_section(self, i, key):
        self.br.click(f"[data-ws='{self.ids[i]}']")
        self.br.wait(f"document.body.dataset.workspace === '{self.ids[i]}' && {DRAWN}")
        if self.js("document.querySelector('#nav a.active') && document.querySelector('#nav a.active').dataset.cap") != key:
            self.br.click(f"a[data-cap={key}]")
            self.br.wait(f"document.querySelector('#nav a.active').dataset.cap === '{key}' && {DRAWN}")
        self.br.pump(0.3)

    # ---------------------------------------------------------------- W2/W12 rename, colour, icon
    def test_c_rename_recolour_reicon(self):
        br = self.br
        self.switch(2)
        br.click("#ws-edit")
        br.wait("document.querySelector('dialog[open] #ws-name-input')")
        br.type_into("#ws-name-input", "Inspirational Shorts (fictional)")
        br.click("dialog[open] .swatch[data-color='#2E7D5B']")
        br.click("dialog[open] .icon-opt[data-icon='leaf']")
        self.capture("rename_workspace_dialog")
        br.click("#dialog-confirm")
        br.wait("document.querySelector('[data-testid=ws-name]').textContent === 'Inspirational Shorts (fictional)' && " + DRAWN)
        got = self.c.call("GET", f"/api/brands/{self.ids[2]}")[1]
        self.assertEqual((got["name"], got["ws_color"], got["ws_icon"]), ("Inspirational Shorts (fictional)", "#2E7D5B", "leaf"))
        self.assertEqual(self.js(f"document.querySelector(\"[data-ws='{self.ids[2]}']\").title"), "Inspirational Shorts (fictional)")
        self.assertEqual(self.js("getComputedStyle(document.documentElement).getPropertyValue('--ws').trim()"), "#2E7D5B")
        WS[2] = ("Inspirational Shorts (fictional)", "#2E7D5B", "leaf")

    # ---------------------------------------------------------------- W12 unsaved-work guard
    def test_d_unsaved_work_guard_and_previous(self):
        br = self.br
        self.switch(0)
        br.click("a[data-cap=partner]")
        br.wait("document.querySelector('#brief-objective')")
        br.type_into("#brief-objective", "Unsaved objective text (fictional).")
        br.click(f"[data-ws='{self.ids[3]}']")
        br.wait("document.querySelector('dialog[open] [data-testid=unsaved-warning]')")
        self.capture("unsaved_work_guard")
        br.click("#dialog-cancel")  # "Stay"
        br.wait("!document.querySelector('dialog[open]')")
        self.assertEqual(self.active(), self.ids[0])
        self.assertEqual(self.js("document.querySelector('#brief-objective').value"), "Unsaved objective text (fictional).")
        br.click(f"[data-ws='{self.ids[3]}']")
        br.wait("document.querySelector('dialog[open] [data-testid=unsaved-warning]')")
        br.click("#dialog-confirm")  # discard and switch
        br.wait(f"document.body.dataset.workspace === '{self.ids[3]}' && {DRAWN}")
        self.assertEqual(self.c.call("GET", f"/api/brands/{self.ids[0]}/projects/{self.projects[self.ids[0]][0]}/briefs")[1]["briefs"], [])
        # return to the previous workspace and its saved route
        br.wait("document.querySelector('#ws-previous')")
        self.assertIn(WS[0][0], self.js("document.querySelector('#ws-previous').title"))
        br.click("#ws-previous")
        br.wait(f"document.body.dataset.workspace === '{self.ids[0]}' && location.hash.startsWith('#/partner')")
        br.wait_route(self.js("location.hash"))  # F4-C final P4: the page of this route, not the one still shown from before
        br.wait("document.querySelector('#brief-objective')")
        self.assertEqual(self.js("document.querySelector('#brief-objective').value"), "")  # discarded, as confirmed

    # ---------------------------------------------------------------- W8 stale responses
    def test_e_stale_get_and_mutation_cannot_cross(self):
        br = self.br
        A, B = self.ids[0], self.ids[1]
        self.switch(1)
        br.click("a[data-cap=partner]")
        br.wait(f"location.hash.startsWith('#/partner') && document.body.dataset.workspace === '{B}' && document.querySelector('#brief-objective')")
        # (1) a slow GET for A arrives after switching back to B
        br.send("Fetch.enable", {"patterns": [{"urlPattern": f"*/api/brands/{A}*", "requestStage": "Request"}]})
        br.events.clear()
        br.click(f"[data-ws='{A}']")
        paused = self.wait_paused()
        br.click(f"[data-ws='{B}']")
        br.wait(f"document.body.dataset.workspace === '{B}' && document.querySelector('#brief-objective')")
        self.release_all(paused)
        br.pump(1.5)
        self.assertEqual(self.active(), B)
        self.assertNotIn(A, self.main_html())
        self.assertNotIn(KNOW[0]["positioning"], self.main_html())
        # (2) a mutating response for A (brief save) arrives after the founder has switched to B
        self.switch(0)
        br.click("a[data-cap=partner]")
        br.wait(f"document.body.dataset.workspace === '{A}' && document.querySelector('#brief-objective')")
        br.type_into("#brief-objective", "Saved while switching (fictional).")
        br.send("Fetch.enable", {"patterns": [{"urlPattern": f"*/api/brands/{A}/projects/*/briefs", "requestStage": "Request"}]})
        br.events.clear()
        br.click("#brief-save")
        paused = self.wait_paused()
        br.click(f"[data-ws='{B}']")
        br.wait("document.querySelector('dialog[open] [data-testid=unsaved-warning]')")
        br.click("#dialog-confirm")
        br.wait(f"document.body.dataset.workspace === '{B}' && {DRAWN}")
        hash_b = self.js("location.hash")
        self.release_all(paused)
        br.pump(1.5)
        self.assertEqual(self.active(), B)
        self.assertEqual(self.js("location.hash"), hash_b)  # the late reply did not navigate back into A
        self.assertNotIn(A, self.main_html())
        briefs = self.c.call("GET", f"/api/brands/{A}/projects/{self.projects[A][0]}/briefs")[1]["briefs"]
        self.assertEqual([b["objective"] for b in briefs], ["Saved while switching (fictional)."])  # saved in its own workspace only
        self.assertEqual(self.c.call("GET", f"/api/brands/{B}/projects/{self.projects[B][0]}/briefs")[1]["briefs"], [])

    def wait_paused(self):
        t0, paused = time.time(), None
        while time.time() - t0 < 10 and not paused:
            self.br.pump(0.1)
            paused = next((e for e in self.br.events if e.get("method") == "Fetch.requestPaused"), None)
        self.assertIsNotNone(paused, "request was not intercepted")
        return paused

    def release_all(self, first):
        seen = set()
        for e in [first] + [e for e in self.br.events if e.get("method") == "Fetch.requestPaused"]:
            rid = e["params"]["requestId"]
            if rid not in seen:
                seen.add(rid)
                self.br.send("Fetch.continueRequest", {"requestId": rid})
        self.br.send("Fetch.disable")

    # ---------------------------------------------------------------- W14 extra screenshots, W9 restart
    def test_f_screens(self):
        br = self.br
        self.switch_to_section(3, "projects")
        self.capture("projects_product_advertisements")
        br.click("#settings-link")
        br.wait("document.querySelector('[data-testid=global-notes]')")
        self.capture("global_settings")

    def test_z_restart_restores_workspace_and_route(self):
        br = self.br
        self.switch(1)
        br.click("a[data-cap=consultation]")
        br.wait("location.hash.startsWith('#/consult') && " + DRAWN)
        br.pump(0.5)
        expect_ws, expect_hash = self.ids[1], self.js("location.hash")
        prev = self.js("document.querySelector('#ws-previous') && document.querySelector('#ws-previous').title")
        errors = [e for e in br.events if e.get("method") == "Runtime.exceptionThrown"]
        self.assertEqual(errors, [])
        heap = self.js("performance.memory ? performance.memory.usedJSHeapSize : null")
        br.close()
        self.server.stop()
        type(self).server = Server(self.tmp)
        type(self).c = Client(self.server)
        self.c.login()
        type(self).br = Browser()  # fresh browser profile and a new session
        self.br.navigate(new_link(self.tmp))
        self.br.wait(f"document.body.dataset.workspace === '{expect_ws}' && {DRAWN}")
        self.assertEqual(self.js("location.hash"), expect_hash)
        self.assertEqual(self.js("document.querySelector('#ws-previous') && document.querySelector('#ws-previous').title"), prev)
        self.assertEqual(self.js("document.querySelectorAll('.ws-tile[data-ws]').length"), 4)
        self.capture("after_restart_consultation_trading")
        time.sleep(3)
        rss = int(subprocess.run(["ps", "-o", "rss=", "-p", str(self.server.pid)], capture_output=True, text=True).stdout) / 1024
        t = self.timing.get("switch_ms", [])
        res = {"switch_ms": [round(x, 1) for x in t], "switch_median_ms": round(statistics.median(t), 1) if t else None,
               "page_heap_bytes": heap, "server_rss_mb_idle_4_workspaces": round(rss, 1), "screenshots": self.shots,
               "note": "switch time = real click to new page rendered, measured from the test process (includes DevTools round trips)"}
        (OUT / "resources_browser.json").write_text(json.dumps(res, indent=1))
        print("\nW15 browser:", res)
        self.assertLessEqual(rss, 60)
        self.assertGreaterEqual(len(self.shots), 6)


if __name__ == "__main__":
    unittest.main(verbosity=2)
