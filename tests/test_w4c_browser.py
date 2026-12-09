"""W4-C C12 (docs/W4C_ACCEPTANCE.md): the agency journey in headless Google Chrome (tests/cdp.py), real clicks. Real server
with the TEST FIXTURE runtime; fictional data; no model is called. Screenshots go to evidence/w4c/screenshots/.
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import CHROME, REPO  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402
from test_w4c import W4cBase  # noqa: E402

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402

SHOTS = REPO / "evidence" / "w4c" / "screenshots"


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class W4cJourney(W4cBase, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.br = Browser(width=1600, height=1100)
        SHOTS.mkdir(parents=True, exist_ok=True)

    @classmethod
    def tearDownClass(cls):
        cls.br.close()
        super().tearDownClass()

    def js(self, expr):
        return self.br.eval(expr)

    def test_c12_route_from_conversation_and_overview(self):
        br, A = self.br, self.A
        p, _ = self.project("Agency film (fictional)")
        cid = self.conversation(p)
        text = "We're filming on Tuesday; write the script, storyboard it and edit the final cut"
        mid, _ = self.say(cid, text)

        br.navigate(new_link(self.tmp / "data"))
        br.wait("document.querySelector('#nav a') && document.body.dataset.workspace")
        if self.js("document.body.dataset.workspace") != A:
            self.js(f"switchWorkspace({json.dumps(A)}, '#/brands')")
            br.wait_route("#/brands")
        h = f"#/partner?brand={A}&project={p}&conv={cid}"
        self.js(f"location.hash = {json.dumps(h)}")
        br.wait_route(h)
        btn = f"[data-testid=route-btn][data-message='{mid}']"
        br.wait(f"document.querySelector({json.dumps(btn)})")
        br.click(btn)
        br.wait("document.querySelector('[data-testid=route-create]')")
        picks = self.js("[...document.querySelectorAll('[data-testid=route-suggested] input[data-resp]')].map(i => i.value + ':' + i.checked).join(',')")
        self.assertEqual(picks, "script:true,storyboard:true,footage_capture:true,editing:true")
        ups = self.js("[...document.querySelectorAll('[data-testid=route-upstream] [data-up] input')].map(i => i.value + ':' + i.checked).join(',')")
        self.assertEqual(ups, "treatment:false,shot_list:false,schedule:false")
        self.assertEqual(self.js("[...document.querySelectorAll('[data-testid=route-upstream] [data-up-status=in_request]')].map(d => d.dataset.up).join(',')"),
                         "script,footage_capture")  # chosen above: shown, never a second checkbox
        self.assertIn("No AI", self.js("document.querySelector('[data-testid=route-basis]').textContent"))
        self.assertIn("“filming”", self.js("document.querySelector('[data-testid=route-suggested]').textContent"))
        br.screenshot(SHOTS / "route_panel.png", full=True)
        # partial assistance: untick two, keep script and storyboard
        br.click("[data-testid=route-suggested] input[data-resp=footage_capture]")
        br.click("[data-testid=route-suggested] input[data-resp=editing]")
        br.click("[data-testid=route-create]")
        br.wait("document.querySelectorAll('[data-testid=msg-routed] a[data-task]').length === 2")
        tasks = self.js("[...document.querySelectorAll('[data-testid=msg-routed] a[data-task]')].map(a => a.dataset.task)")
        con = self.db()
        rows = con.execute("SELECT t.responsibility, t.description FROM office_tasks t JOIN work_request_tasks l ON l.task_id=t.id"
                           " ORDER BY l.rowid").fetchall()
        con.close()
        self.assertEqual([tuple(r) for r in rows], [("script", text), ("storyboard", text)])
        br.screenshot(SHOTS / "routed_message.png", full=True)
        # the overview's Agency section shows the request and the involved responsibilities; a task link opens the Office task
        href = self.js("document.querySelector('[data-testid=proj-ctx-overview]').getAttribute('href')")
        br.click("[data-testid=proj-ctx-overview]")
        br.wait_route(href)
        br.wait("document.querySelector('[data-testid=ov-agency] li[data-wr]')")
        self.assertEqual(self.js("document.querySelector('[data-testid=ov-agency] li[data-wr]').dataset.wrStatus"), "blocked")
        self.assertEqual(self.js("[...document.querySelectorAll('[data-testid=ag-involved] tr[data-resp]')].map(r => r.dataset.resp).join(',')"),
                         "script,storyboard")
        br.screenshot(SHOTS / "overview_agency.png", full=True)
        sel = f"[data-testid=ov-agency] a[data-task='{tasks[1]}']"
        href = self.js(f"document.querySelector({json.dumps(sel)}).getAttribute('href')")
        br.click(sel)
        br.wait_route(href)
        br.wait(f"document.querySelector(\"#office-project\") && document.querySelector(\"li[data-task='{tasks[1]}']\")")
        self.assertIn(cid, self.js(f"document.querySelector(\"li[data-task='{tasks[1]}'] [data-testid=ot-work-request] a\").getAttribute('href')"))
        # W4-C.1 F2: the Office task states what part of the request it covers and what it does not
        scope = self.js(f"document.querySelector(\"li[data-task='{tasks[1]}'] [data-testid=ot-scope]\").textContent")
        self.assertTrue(scope.startswith("This task covers only Storyboard."), scope)
        self.assertIn(tasks[0], scope)
        self.assertIn("not routed by the founder: Filming / footage capture, Video editing", scope)
        # flexible entry: the overview form, no conversation
        h = f"#/overview?brand={A}&project={p}"
        self.js(f"location.hash = {json.dumps(h)}")
        br.wait_route(h)
        br.wait("document.querySelector('#wr-text')")
        br.type_into("#wr-text", "Add music and balance the audio levels")
        br.click("[data-testid=wr-suggest]")
        br.wait("document.querySelector('[data-testid=route-create]')")
        br.click("[data-testid=route-create]")
        br.wait("document.querySelectorAll('[data-testid=ov-agency] li[data-wr]').length === 2")
        self.assertIn("from the overview", self.js("document.querySelector('[data-testid=ov-agency] li[data-wr]').textContent"))
        self.assertEqual(self.js("[...document.querySelectorAll('[data-testid=ag-involved] tr[data-resp]')].map(r => r.dataset.resp).join(',')"),
                         "script,storyboard,sound")
        br.screenshot(SHOTS / "overview_free_text.png", full=True)


if __name__ == "__main__":
    unittest.main()
