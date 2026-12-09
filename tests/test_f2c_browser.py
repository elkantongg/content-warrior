"""F2-C K11 in headless Google Chrome (tests/cdp.py), real clicks: the bridge control (package out, bound reply in), the contract
line and claims on the reply, and the AI suggestion offered unticked in the route panel. Real server with the TEST FIXTURE
runtime; fictional data; no model is called. Screenshots go to evidence/f2c/screenshots/.
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import CHROME, REPO  # noqa: E402
from test_f2c import StructuredEnv  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402

SHOTS = REPO / "evidence" / "f2c" / "screenshots"


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class F2cJourney(StructuredEnv, unittest.TestCase):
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

    def test_k11_bridge_contract_and_ai_suggestion(self):
        br, A, p = self.br, self.A, self.pA
        cid = self.conv(project=p)
        br.navigate(new_link(self.tmp / "data"))
        br.wait("document.querySelector('#nav a') && document.body.dataset.workspace")
        if self.js("document.body.dataset.workspace") != A:
            self.js(f"switchWorkspace({json.dumps(A)}, '#/brands')")
            br.wait_route("#/brands")
        h = f"#/partner?brand={A}&project={p}&conv={cid}"
        self.js(f"location.hash = {json.dumps(h)}")
        br.wait_route(h)
        br.wait("document.querySelector('[data-testid=bridge-export]')")
        br.type_into("#conv-text", "Please rewrite the script for the glaze reel, no music.")
        br.click("[data-testid=bridge-export]")
        br.wait("document.querySelector('[data-testid=bridge-package]') && document.querySelector('[data-testid=bridge-package]').value.length > 0")
        pkg = self.js("document.querySelector('[data-testid=bridge-package]').value")
        turn = pkg.split("Turn: ")[1].split(" ")[0]
        rev = pkg.split("Revision: ")[1].split(" ")[0]
        raw = json.dumps({"contract": "f2c-1", "bridge": {"turn": turn, "revision": rev},
                          "understanding": {"intent": "execute", "deliverable": "script", "exclusions": ["music"], "constraints": [],
                                            "user_material": []},
                          "needs": ["Which glaze should the reel open on?"],
                          "reply": "Scene 1: the glaze pours. Scene 2: the kiln opens. Keep it without music.",
                          "claims": [{"text": "Two-scene glaze reel", "kind": "creative", "source": None},
                                     {"text": "Our studio sells glaze kits", "kind": "creative", "source": None}],
                          "specialists": [{"responsibility": "script", "reason_from_user_words": "rewrite the script"},
                                          {"responsibility": "sound", "reason_from_user_words": "music"}]})
        self.js(f"(() => {{ const t = document.querySelector('[data-testid=bridge-reply]'); t.value = {json.dumps(raw)}; }})()")
        br.type_into("[data-testid=bridge-tool]", "fixture chat (fictional)")
        br.click("[data-testid=bridge-import]")
        br.wait("document.querySelector('[data-testid=msg-contract]')")
        line = self.js("document.querySelector('[data-testid=msg-contract-line]').textContent")
        self.assertIn("no flag does not mean verified", line)
        self.assertEqual(self.js("document.querySelector('[data-testid=msg-contract]').dataset.contract"), "valid")
        self.assertIn("declared, not verified", self.js("document.querySelector('li.msg-assistant').textContent"))
        self.assertIn("Which glaze", self.js("document.querySelector('[data-testid=msg-needs]').textContent"))
        self.assertIn("sound (negated in your words)", self.js("document.querySelector('[data-testid=msg-contract]').textContent"))
        br.screenshot(SHOTS / "bridge_reply_contract.png", full=True)
        br.click("[data-testid=route-btn]")
        br.wait("document.querySelector('[data-testid=route-ai]')")
        self.assertEqual(self.js("[...document.querySelectorAll('[data-testid=route-ai] input[data-resp]')].map(i => i.value + ':' + i.checked).join(',')"),
                         "script:false")
        self.assertIn("AI suggestion", self.js("document.querySelector('[data-testid=route-ai]').textContent"))
        br.screenshot(SHOTS / "route_ai_suggestion.png", full=True)


if __name__ == "__main__":
    unittest.main()
