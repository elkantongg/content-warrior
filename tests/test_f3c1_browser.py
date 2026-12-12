"""F3-C.1 Q4 in headless Google Chrome (tests/cdp.py): a turn quoting founder-recorded script text shows the provenance line
and no hold box; an undefined offering in the same conversation is still held. Real server with the TEST FIXTURE runtime
(not AI); fictional data; no model is called. Screenshot to evidence/f3c1/screenshots/.
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import CHROME, REPO  # noqa: E402
from test_f2c import StructuredEnv  # noqa: E402
from test_f3c1 import FIX, f2c, scene  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402

SHOTS = REPO / "evidence" / "f3c1" / "screenshots"


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class F3c1Journey(StructuredEnv, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.br = Browser(width=1500, height=1100)
        SHOTS.mkdir(parents=True, exist_ok=True)

    @classmethod
    def tearDownClass(cls):
        cls.br.close()
        super().tearDownClass()

    def js(self, expr):
        return self.br.eval(expr)

    def test_q4_provenance_line(self):
        br, A = self.br, self.A
        p = self.call("POST", f"/api/brands/{A}/projects", {"name": "Provenance UI (fictional)"})[1]["id"]
        pl = self.call("POST", f"/api/brands/{A}/projects/{p}/planning/plans", {"from": "new"})[1]
        ct = pl["content"]
        ct["script"]["scenes"] = [scene("F1")]
        st, d = self.call("PUT", f"/api/brands/{A}/projects/{p}/planning/plans/{pl['id']}",
                          {"revision": pl["revision"], "deliverables": pl["deliverables"], "content": ct})
        self.assertEqual(st, 200, d)
        cid = self.conv(project=p)
        self.queue(f2c("Lens: 35 mm for the clay close-up (fictional)."))
        self.say(cid, FIX["cases"][0]["text"])
        cid2 = self.conv(project=p)
        self.queue(f2c("Caption: soups for cold days (fictional)."))
        self.say(cid2, "Write an Instagram caption for our new winter menu.")
        br.navigate(new_link(self.tmp / "data"))
        br.wait("document.querySelector('#nav a') && document.body.dataset.workspace")
        if self.js("document.body.dataset.workspace") != A:
            self.js(f"switchWorkspace({json.dumps(A)}, '#/brands')")
            br.wait_route("#/brands")
        h = f"#/partner?brand={A}&conv={cid}"
        self.js(f"location.hash = {json.dumps(h)}")
        br.wait_route(h)
        br.wait("document.querySelector('[data-testid=msg-provenance]')")
        prov = self.js("[...document.querySelectorAll('[data-testid=msg-provenance]')].map(x => x.dataset.provenance + '|' + x.textContent).join('\\n')")
        self.assertIn("founder_creative_material|From your recorded script/plan text", prov)
        self.assertIn("not a verified brand fact, not approved for publication", prov)
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=msg-hold]').length"), 0)
        br.screenshot(SHOTS / "q4_founder_material_not_held.png")
        h2 = f"#/partner?brand={A}&conv={cid2}"
        self.js(f"location.hash = {json.dumps(h2)}")
        br.wait_route(h2)
        br.wait("document.querySelector('[data-testid=msg-hold]')")
        self.assertEqual(self.js("document.querySelector('[data-testid=msg-hold]').dataset.hold"), "held")
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=msg-provenance]').length"), 0)
        br.screenshot(SHOTS / "q4_offering_still_held.png")


if __name__ == "__main__":
    unittest.main()
