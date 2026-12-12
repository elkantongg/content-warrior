"""F3-C C5 in headless Google Chrome (tests/cdp.py), real clicks: the premise-hold box and its founder actions, the unreadable-reply
notice (raw JSON absent from the transcript), View raw, and Retry making exactly one fixture-runtime call. Real server with the
TEST FIXTURE runtime (not AI); fictional data; no model is called. Screenshots go to evidence/f3c/screenshots/.
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import CHROME, REPO  # noqa: E402
from test_f2c import StructuredEnv  # noqa: E402
from test_f3c import MENU, f2c  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402

SHOTS = REPO / "evidence" / "f3c" / "screenshots"


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class F3cJourney(StructuredEnv, unittest.TestCase):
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

    def test_c5_hold_notice_raw_and_retry(self):
        br, A = self.br, self.A
        cid = self.conv()
        self.queue(f2c("Caption: soups for cold days (fictional)."))
        self.say(cid, MENU)
        self.queue(f2c("Second idea (fictional).") + "\nHope this helps.")
        self.say(cid, "Another idea?")
        br.navigate(new_link(self.tmp / "data"))
        br.wait("document.querySelector('#nav a') && document.body.dataset.workspace")
        if self.js("document.body.dataset.workspace") != A:
            self.js(f"switchWorkspace({json.dumps(A)}, '#/brands')")
            br.wait_route("#/brands")
        h = f"#/partner?brand={A}&conv={cid}"
        self.js(f"location.hash = {json.dumps(h)}")
        br.wait_route(h)
        br.wait("document.querySelector('[data-testid=msg-unreadable]')")
        holds = self.js("[...document.querySelectorAll('[data-testid=msg-hold]')].map(x => x.dataset.hold).join(',')")
        self.assertEqual(holds, "held,held")  # the unreadable reply inherits the held premise
        thread = self.js("document.querySelector('[data-testid=conv-messages]').innerText")
        self.assertNotIn('"contract"', thread)
        self.assertIn("did not match the agreed format", thread)
        br.screenshot(SHOTS / "c5_held_and_unreadable.png", full=True)
        br.click("[data-testid=raw-details] summary")
        br.wait("document.querySelector('[data-testid=raw-text]').dataset.loaded === '1'")
        self.assertIn('"contract": "f2c-1"', self.js("document.querySelector('[data-testid=raw-text]').textContent"))
        br.screenshot(SHOTS / "c5_view_raw.png", full=True)
        self.queue(f2c("Retried idea (fictional)."))
        n0 = len(self.payloads())
        n_msgs = self.js("document.querySelectorAll('li.msg').length")
        br.click("[data-testid=msg-retry]")
        br.wait(f"document.querySelectorAll('li.msg').length === {n_msgs + 1}")
        self.assertEqual(len(self.payloads()) - n0, 1)
        self.assertIn("Retried idea", self.js("[...document.querySelectorAll('li.msg-assistant')].pop().innerText"))
        # founder resolution in the hold box: placeholder, then confirm and record
        br.click("[data-testid=hold-placeholder]")
        br.wait("[...document.querySelectorAll('[data-testid=msg-hold]')].every(x => x.dataset.hold === 'placeholder')")
        br.screenshot(SHOTS / "c5_placeholder.png", full=True)
        br.click("[data-testid=hold-confirm]")
        br.type_into("[data-testid=confirm-form] input[name=statement]", "The winter menu has three soups (fictional).")
        br.click("[data-testid=confirm-save]")
        br.wait("[...document.querySelectorAll('[data-testid=msg-hold]')].every(x => x.dataset.hold === 'clear')")
        br.screenshot(SHOTS / "c5_confirmed.png", full=True)
        facts = self.call("GET", f"/api/brands/{A}/facts")[1]
        facts = facts["facts"] if isinstance(facts, dict) else facts
        self.assertIn(("new winter menu", "founder_stated"),  # the subject field is pre-filled with the premise phrase
                      [(f["subject"], f["provenance"]) for f in facts])
        self.assertEqual(len(self.payloads()) - n0, 1)  # no resolution action called a model


if __name__ == "__main__":
    unittest.main()
