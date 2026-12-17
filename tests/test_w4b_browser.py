"""W4-B P10a, P11 browser journey (docs/W4B_ACCEPTANCE.md) in headless Google Chrome (tests/cdp.py) over the FAKE Resolve.
Real clicks on the sidebar and on the Production page: link footage, preview and assemble, assign, review, accept, download link;
then a reload after a non-project page keeps the active project. The render itself is started through the studio API (the
Editing studio's own render control is covered by W3-B). Fictional data; synthetic media; no model is called.
Screenshots go to evidence/w4b/screenshots/.
"""
import json
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import approve_via_preview  # noqa: E402  F4-D.4 I5d
from harness import CHROME, REPO  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402
from test_w4b import SCENES, SHOTS  # noqa: E402
from w3b_fixture import Studio, make_clip  # noqa: E402

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402

OUT = REPO / "evidence" / "w4b" / "screenshots"


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class W4bJourney(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S = Studio(prefix="cw-w4b-ui-")
        cls.br = Browser(width=1600, height=1100)
        OUT.mkdir(parents=True, exist_ok=True)

    @classmethod
    def tearDownClass(cls):
        for k in ("FAKE_RENDER_MODE", "FAKE_RENDER_SRC"):
            os.environ.pop(k, None)
        cls.br.close()
        cls.S.close()

    def js(self, expr):
        return self.br.eval(expr)

    def click_and_redraw(self, selector):
        """Click a control whose action re-renders the page; wait for the newer render."""
        nav = self.js("state.nav")
        self.br.click(selector)
        self.br.wait(f"state.nav > {nav} && document.querySelector('main').dataset.nav === String(state.nav)")

    def test_production_journey(self):
        S, br, c = self.S, self.br, self.S.c
        A = S.A
        S.project(A, name="First film (fictional)")
        _, p, b, assets = S.studio(A)
        pb = f"/api/brands/{A}/projects/{p}/planning/plans"
        pl = c.call("POST", pb, {"from": "new"})[1]
        ct = pl["content"]
        ct["script"]["scenes"] = [dict(s, voiceover="", on_screen_text="", visual="", duration_s=None, origin="founder") for s in SCENES]
        ct["shot_list"]["shots"] = SHOTS
        st, pl = c.call("PUT", f"{pb}/{pl['id']}", {"revision": pl["revision"], "content": ct, "deliverables": [
            {"key": "final_export", "aspect": "16:9", "target_length_s": 4}]})
        self.assertEqual(st, 200, pl)
        self.assertEqual(approve_via_preview(c.call, f"{pb}/{pl['id']}/approve", {"revision": pl["revision"]})[0], 200)

        br.navigate(new_link(S.tmp / "data"))
        br.wait("document.querySelector('#nav a') && document.body.dataset.workspace")
        if self.js("document.body.dataset.workspace") != A:
            self.js(f"switchWorkspace({json.dumps(A)}, '#/brands')")
            br.wait_route("#/brands")
        h = f"#/overview?brand={A}&project={p}"
        self.js(f"location.hash = {json.dumps(h)}")
        br.wait_route(h)
        br.wait("document.querySelector('[data-testid=ov-production]')")
        # 1. sidebar Production carries the project
        href = self.js("document.querySelector('#nav a[data-cap=production]').getAttribute('href')")
        self.assertEqual(href, f"#/production?brand={A}&project={p}")
        br.click("#nav a[data-cap=production]")
        br.wait_route(href)
        br.wait("document.querySelector('[data-testid=prod-shots]')")
        self.assertEqual(self.js("document.querySelector('#prod-project').value"), p)
        self.assertEqual(self.js("[...document.querySelectorAll('[data-shot]')].map(r => r.dataset.coverage).join()"), "missing,missing,missing")
        # 2. link footage with real clicks (field values set, then the submit button clicked)
        for sid, key, si, so in (("sh_open01", "a", 0, 40), ("sh_close1", "b", 10, 60)):
            self.js(f"document.querySelector('[data-testid=link-asset-{sid}]').value = {json.dumps(assets[key])};"
                    f"document.querySelector('[data-testid=link-in-{sid}]').value = '{si}';"
                    f"document.querySelector('[data-testid=link-out-{sid}]').value = '{so}'")
            self.click_and_redraw(f"[data-testid=link-save-{sid}]")
            br.wait(f"document.querySelector(\"[data-shot='{sid}']\").dataset.coverage === 'covered'")
        self.assertIn("2 of 3 shots", self.js("document.querySelector('[data-testid=prod-totals]').textContent"))
        # 3. preview and assemble
        br.click("[data-testid=prod-preview-btn]")
        br.wait("document.querySelector('[data-testid=prod-assemble]')")
        self.assertIn("sh_open02", self.js("document.querySelector('[data-testid=prod-gaps]').textContent"))
        self.assertEqual(self.js("[...document.querySelectorAll('[data-seg]')].map(x => x.dataset.seg).join()"), "sh_open01,sh_close1")
        br.screenshot(OUT / "assembly_preview.png", full=True)
        self.click_and_redraw("[data-testid=prod-assemble]")
        br.wait("document.querySelector('[data-testid=prod-assemblies] li')")
        self.assertIn("assembly-1", self.js("document.querySelector('[data-testid=prod-assemblies]').textContent"))
        # 4. a verified render of the assembled timeline (studio API), then decisions by clicks
        self.assertEqual(c.call("POST", f"{b}/timeline", {"timeline": "assembly-1"})[0], 200)
        src = S.tmp / "ui_cut.mp4"
        make_clip(src, frames=S.snap(b)["length"], size="640x360")
        os.environ["FAKE_RENDER_MODE"], os.environ["FAKE_RENDER_SRC"] = "complete", str(src)
        st, o = S.op(b, "render", {"output_name": "ui_cut", "width": 640, "height": 360, "max_seconds": 60})
        self.assertEqual(st, 202, o)
        did = S.wait_op(b, o["id"])["result"]["deliverable_id"]
        self.js("route()")
        br.wait(f"document.querySelector('[data-testid=assign-{did}]')")
        self.click_and_redraw(f"[data-testid=assign-{did}]")
        br.wait(f"document.querySelector('[data-testid=approve-{did}]')")
        self.click_and_redraw(f"[data-testid=approve-{did}]")
        br.wait(f"document.querySelector('[data-testid=accept-{did}]')")
        self.click_and_redraw(f"[data-testid=accept-{did}]")
        br.wait(f"document.querySelector('[data-testid=acceptance-{did}]').textContent.startsWith('current')")
        dl = self.js(f"document.querySelector('[data-testid=download-{did}]').getAttribute('href')")
        self.assertEqual(dl, f"/api/brands/{A}/projects/{p}/production/outputs/{did}/download")
        self.assertIn("passed", self.js(f"document.querySelector('[data-testid=tv-{did}]').textContent"))
        self.assertEqual(self.js("[...document.querySelectorAll('main button')].filter(x => /approve|accept/i.test(x.textContent)).length"), 0)
        br.screenshot(OUT / "accepted_output.png", full=True)
        # 5. P10a: a non-project page, then a full reload: the active project is still p
        br.click("#nav a[data-cap=brands]")
        br.wait_route("#/brands")
        br.navigate(new_link(S.tmp / "data"))
        br.wait("document.querySelector('#nav a') && document.body.dataset.workspace")
        br.wait("document.querySelector('[data-testid=proj-ctx-name]')")
        self.assertEqual(self.js("document.querySelector('[data-testid=proj-ctx-name]').dataset.project"), p)
        self.assertIn(f"project={p}", self.js("document.querySelector('#nav a[data-cap=production]').getAttribute('href')"))
        br.screenshot(OUT / "reload_keeps_project.png", full=True)


if __name__ == "__main__":
    unittest.main()
