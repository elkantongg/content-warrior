"""F4-A A17 browser journey (docs/F4A_ACCEPTANCE.md) in headless Google Chrome over the FAKE Resolve, with real clicks. Synthetic
media, fictional plan, no model. Screenshots go to evidence/f4a/screenshots/.
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import CHROME, REPO  # noqa: E402
from test_f4a import SCENES, clip, shot  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402
from w3b_fixture import FL, Studio, rid  # noqa: E402

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402

OUT = REPO / "evidence" / "f4a" / "screenshots"


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class F4aJourney(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S = Studio(prefix="cw-f4a-ui-")
        cls.br = Browser(width=1600, height=1200)
        OUT.mkdir(parents=True, exist_ok=True)
        cls.ops = []
        real = cls.S.bridge.ns["dispatch"]

        def spy(op, args):
            cls.ops.append(op)
            return real(op, args)
        cls.S.bridge.ns["dispatch"] = spy

    @classmethod
    def tearDownClass(cls):
        cls.br.close()
        cls.S.close()

    def js(self, e):
        return self.br.eval(e)

    def text(self, tid):
        return self.js(f"document.querySelector('[data-testid=\"{tid}\"]').textContent")

    def go(self, h):
        self.js(f"location.hash = {json.dumps(h)}")
        self.br.wait_route(h)

    def count(self, table):
        import sqlite3
        c = sqlite3.connect(self.S.tmp / "data" / "cw.sqlite3")
        try:
            return c.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
        finally:
            c.close()

    def test_journey(self):
        S, br, c, A = self.S, self.br, self.S.c, self.S.A
        d = S.root / "media" / A
        d.mkdir(parents=True)
        clip(d / "a.mp4", "1920x1080")
        clip(d / "port.mp4", "1080x1920")
        p0 = S.project(A, "Footage first (fictional)")
        br.navigate(new_link(S.tmp / "data"))
        br.wait("document.querySelector('#nav a') && document.body.dataset.workspace")
        if self.js("document.body.dataset.workspace") != A:
            self.js(f"switchWorkspace({json.dumps(A)}, '#/brands')")
            br.wait_route("#/brands")
        # 1. no plan and no Resolve project: files can still be inspected; opening the page inspects nothing
        self.go(f"#/production?brand={A}&project={p0}")
        br.wait("document.querySelector('[data-file=\"a.mp4\"]')")
        self.assertEqual((self.js("document.querySelector('[data-file=\"a.mp4\"]').dataset.state"), self.count("footage_inspections")), ("not_inspected", 0))
        self.assertIn("without one", self.text("foot-gaps"))
        self.assertIn("No plan", self.text("tl-reason"))
        br.click("[data-testid='inspect-a.mp4']")
        br.wait("document.querySelector('[data-file=\"a.mp4\"]')?.dataset.state === 'inspected'")
        self.assertIn("1920×1080 landscape", self.js("document.querySelector('[data-file=\"a.mp4\"]').textContent"))
        self.js("document.querySelector('[data-testid=\"foot-details-a.mp4\"]').open = true")
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=\"foot-details-a.mp4\"] tr[data-basis]').length"), 41)  # F4-B.1R FI1, FI2: eight more facts
        self.assertIn("calculated", self.js("document.querySelector('[data-testid=\"foot-details-a.mp4\"] tr[data-prop=orientation]').textContent"))
        br.screenshot(OUT / "inspection_without_plan.png", full=True)
        # 2. a planned project: gap report, then the timeline check
        p = S.project(A, "Planned (fictional)")
        b = S.base(A, p)
        c.call("POST", f"{b}/bind", {"create": {"label": "ui", "fps": "25", "width": 1920, "height": 1080}, "request_id": rid()})
        c.call("POST", f"{b}/ops", {"request_id": rid(), "op": "import_assets", "args": {"files": ["a.mp4", "port.mp4"]}})
        assets = {a["file"].split("/")[-1]: a["asset_id"] for a in c.call("GET", f"{b}/media")[1]["assets"]}
        u = f"/api/brands/{A}/projects/{p}/planning/plans"
        pl = c.call("POST", u, {"from": "new"})[1]
        ct = pl["content"]
        ct["script"]["scenes"] = [dict(s, voiceover="", on_screen_text="", visual="", duration_s=None, origin="founder") for s in SCENES]
        ct["shot_list"]["shots"] = [shot("sh_aaaa1"), shot("sh_bbbb1"), shot("sh_cccc1")]
        self.assertEqual(c.call("PUT", f"{u}/{pl['id']}", {"revision": pl["revision"], "content": ct, "deliverables": [{"key": "final_landscape", "target_length_s": 4}]})[0], 200)
        pb = f"/api/brands/{A}/projects/{p}/production"
        for s, f in (("sh_aaaa1", "a.mp4"), ("sh_bbbb1", "port.mp4")):
            self.assertEqual(c.call("POST", f"{pb}/links", {"shot_id": s, "asset_id": assets[f], "src_in": 0, "src_out": 50})[0], 201)
        pv = c.call("GET", f"{pb}/assembly")[1]
        self.assertEqual(c.call("POST", f"{pb}/assembly", {"timeline": "cut-1", "preview_digest": pv["digest"], "request_id": rid()})[0], 200)
        self.go(f"#/production?brand={A}&project={p}")
        br.wait("document.querySelector('[data-gap-shot=sh_bbbb1]')")
        st = "JSON.stringify([...document.querySelectorAll('[data-gap-shot]')].map(x => x.dataset.status))"
        self.assertEqual(json.loads(self.js(st)), ["compatible", "not_inspected", "no_footage"])  # a.mp4 was inspected in this workspace
        br.click("[data-testid='inspect-port.mp4']")
        br.wait("document.querySelector('[data-gap-shot=sh_bbbb1]')?.dataset.status === 'format_review'")
        self.assertIn("portrait", self.js("document.querySelector('[data-gap-shot=sh_bbbb1]').textContent"))
        # 3. timeline check: opening the page read nothing; the click does
        n = len(self.ops)
        self.js("route()")
        br.wait("document.querySelector('[data-testid=tl-check]')")
        self.assertEqual(self.ops[n:], [])
        FL.gui_trim_end("V1", 0, 10, tl="cut-1")
        br.click("[data-testid=tl-read]")
        br.wait("document.querySelector('[data-testid=tl-check]')?.dataset.result === 'differences'")
        self.assertEqual(self.ops[n:], ["snapshot"])
        self.assertIn("just now", self.text("tl-read-state"))
        self.assertIn("1.60 s on the timeline; the plan says 2.00 s", self.text("tl-diffs"))
        self.assertIn("no footage linked", self.text("tl-unknown"))
        br.screenshot(OUT / "gap_report_and_timeline_check.png", full=True)
        br.click("[data-testid=tl-mark-shorter]")
        br.wait("document.querySelector('[data-kind=shorter]')?.dataset.intended === 'true'")
        self.assertIn("1 marked as intended", self.text("tl-summary"))
        # 4. an error stays on the page, in words
        S.bridge.stop()
        br.click("[data-testid=tl-read]")
        br.wait("document.querySelector('[data-testid=tl-check] .error')")
        self.assertIn("bridge", self.js("document.querySelector('[data-testid=tl-check] .error').textContent"))
        # 5. the same check in the Editing studio
        self.go(f"#/editing?brand={A}&project={p}")
        br.wait("document.querySelector('[data-testid=tl-check]')")
        self.assertEqual(self.js("document.querySelector('[data-testid=tl-check]').dataset.result"), "differences")
        self.assertIn("may have changed", self.text("tl-read-state"))
        br.screenshot(OUT / "editing_studio_timeline_check.png", full=True)


if __name__ == "__main__":
    unittest.main()
