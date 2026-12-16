"""W4-A U1, U7, U9 (docs/W4A_ACCEPTANCE.md): shared project context and handoffs in headless Google Chrome (tests/cdp.py),
over the FAKE Resolve. Every navigation below is a real click on a sidebar or in-page link. Fictional data; no model is called.
Screenshots go to evidence/w4a/screenshots/.
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import CHROME, REPO  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402
from w3b_fixture import Studio  # noqa: E402

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402

SHOTS = REPO / "evidence" / "w4a" / "screenshots"


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class W4aJourney(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S = Studio(prefix="cw-w4a-ui-")
        cls.br = Browser(width=1600, height=1100)
        SHOTS.mkdir(parents=True, exist_ok=True)

    @classmethod
    def tearDownClass(cls):
        cls.br.close()
        cls.S.close()

    def js(self, expr):
        return self.br.eval(expr)

    def follow(self, selector):
        """Click a link and wait until the route it names has drawn."""
        href = self.js(f"document.querySelector({json.dumps(selector)}).getAttribute('href')")
        self.assertTrue(href, selector)
        self.br.click(selector)
        self.br.wait_route(href)
        return href

    def test_u1_u7_u9_project_context_journey(self):
        S, br, c = self.S, self.br, self.S.c
        A = S.A
        first = S.project(A, name="First film (fictional)")  # the workspace's first project: the old fallback
        _, p, b, assets = S.studio(A)
        v = sorted(S.items(b, "V1"), key=lambda x: x["start"])[0]
        st, req = c.call("POST", f"{b}/assist/requests", {"instruction": "Drop the opening (fictional)", "scope": [v["uid"]],
                                                          "allowed_ops": ["remove_items"], "allow_ripple": False, "include_linked": True})
        self.assertEqual(st, 201, req)
        a = next(x for x in S.items(b, "A1") if x["start"] == v["start"])
        reply = {"edit_request_id": req["id"], "intent": "Remove the opening (test text, not AI)", "expected_revision": req["revision"],
                 "operation": {"op": "remove_items", "args": {"unique_ids": [v["uid"], a["uid"]], "ripple": False}},
                 "targets": [{"unique_id": v["uid"], "track": v["track"], "start": v["start"], "end": v["end"]}],
                 "linked_items": [{"unique_id": a["uid"], "track": a["track"], "start": a["start"], "end": a["end"]}],
                 "expected_effects": "Opens on shot two.", "risks": ["none"], "confirmations": [], "advisory": []}
        st, prop = c.call("POST", f"{b}/assist/requests/{req['id']}/import",
                          {"reply": json.dumps(reply), "source": "founder"})
        self.assertEqual((st, prop["status"]), (201, "proposed"), prop)
        pB = S.project(S.B, name="Northbound film (fictional)")

        br.navigate(new_link(S.tmp / "data"))
        br.wait("document.querySelector('#nav a') && document.body.dataset.workspace")
        if self.js("document.body.dataset.workspace") != A:
            self.js(f"switchWorkspace({json.dumps(A)}, '#/brands')")
            br.wait_route("#/brands")
        # 1. the Partner on project p (not the first project)
        h = f"#/partner?brand={A}&project={p}"
        self.js(f"location.hash = {json.dumps(h)}")
        br.wait_route(h)
        br.wait("document.querySelector('[data-testid=partner-sop]')")
        self.assertEqual(self.js("document.querySelector('#ctx-project').value"), p)
        self.assertEqual(self.js("document.querySelector('[data-testid=proj-ctx-name]').dataset.project"), p)
        # U7: the Partner lists the pending decision as a link to the studio, and links to the overview
        self.assertIn(f"#/editing?brand={A}&project={p}",
                      self.js("document.querySelector('[data-testid=partner-pending] li[data-pending=edit_proposal] a').getAttribute('href')"))
        self.assertTrue(self.js("!!document.querySelector('[data-testid=open-overview]')"))
        # 2. sidebar links carry the project; following them keeps it
        for cap in ("references", "consultation", "deliverables", "office", "editing", "partner"):
            self.assertIn(f"project={p}", self.js(f"document.querySelector('#nav a[data-cap={cap}]').getAttribute('href')"), cap)
        self.follow("#nav a[data-cap=office]")
        br.wait("document.querySelector('#office-project')")
        self.assertEqual(self.js("document.querySelector('#office-project').value"), p)
        self.assertTrue(self.js(f"[...document.querySelectorAll('[data-testid=office-pending] li[data-pending=edit_proposal] a')].some(a => a.getAttribute('href').includes('#/editing?brand={A}&project={p}'))"))
        self.follow("#nav a[data-cap=editing]")
        br.wait("document.querySelector('#studio-project')")
        self.assertEqual(self.js("document.querySelector('#studio-project').value"), p)
        self.assertEqual(self.js("document.querySelector('[data-testid=studio-overview]').getAttribute('href')"), f"#/overview?brand={A}&project={p}")
        # 3. the overview shows the pending editing proposal; its link opens the studio for p
        self.follow("[data-testid=proj-ctx-overview]")
        br.wait("document.querySelector('[data-testid=ov-pending]')")
        self.assertEqual(self.js("document.querySelector('#overview-project').value"), p)
        sel = f"[data-testid=ov-pending] li[data-pending=edit_proposal] a[data-ref='{prop['id']}']"
        br.wait(f"document.querySelector({json.dumps(sel)})")
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=ov-entry] li[data-entry]').length"), 9)  # W4-B contract change: Production entry point; F4-C.3: Moodboards
        self.assertEqual(self.js("[...document.querySelectorAll('main button')].filter(x => /approve|execute|reject|acknowledge|lock/i.test(x.textContent)).length"), 0)
        br.screenshot(SHOTS / "overview.png", full=True)
        self.follow(sel)
        br.wait("document.querySelector('#studio-project')")
        self.assertEqual(self.js("document.querySelector('#studio-project').value"), p)
        br.wait(f"document.querySelector(\"[data-proposal='{prop['id']}'][data-status='proposed']\")")
        # 4. a reload keeps the project (remembered route), never the first project
        br.navigate(new_link(S.tmp / "data"))
        br.wait("document.querySelector('#nav a') && document.body.dataset.workspace")
        self.assertEqual(self.js("document.body.dataset.workspace"), A)
        self.assertIn(f"project={p}", self.js("document.querySelector('#nav a[data-cap=office]').getAttribute('href')"))
        self.follow("#nav a[data-cap=office]")
        br.wait("document.querySelector('#office-project')")
        self.assertEqual(self.js("document.querySelector('#office-project').value"), p)
        self.assertNotEqual(p, first)
        # 5. another workspace never carries A's project
        br.click(f"#rail [data-ws='{S.B}']")
        br.wait(f"document.body.dataset.workspace === {json.dumps(S.B)}")
        # the switch lands on B's page (hashchange is asynchronous): wait until that page has named B's project
        br.wait(f"(document.querySelector('[data-testid=proj-ctx-name]') || {{dataset: {{}}}}).dataset.project === {json.dumps(pB)}"
                " && document.querySelector('main').dataset.nav === String(state.nav)")
        hrefs = self.js("[...document.querySelectorAll('#nav a[data-cap]')].map(a => a.getAttribute('href')).join(' ')")
        self.assertNotIn(p, hrefs)
        self.follow("#nav a[data-cap=office]")
        br.wait("document.querySelector('#office-project')")
        self.assertEqual(self.js("document.querySelector('#office-project').value"), pB)
        self.assertNotIn(p, self.js("document.querySelector('main').innerText + document.querySelector('#proj-ctx').innerText"))
        br.screenshot(SHOTS / "workspace_b_office.png", full=True)


if __name__ == "__main__":
    unittest.main()
