"""F3-D D2b/S11/S12 in headless Google Chrome (tests/cdp.py). A reply with a valid f3-1 contract shows its semantic help level
and offers; the route panel shows no keyword suggestions for it; an offer becomes a proposal request only on the founder's
click. A fallback (plain-text) reply shows labelled, filtered keyword suggestions. Real server with the TEST FIXTURE runtime
(NOT AI); fictional data. Screenshots to evidence/f3d/screenshots/.
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import CHROME, REPO  # noqa: E402
from test_f3d import FIX, S2, F3dBase, f31  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402

SHOTS = REPO / "evidence" / "f3d" / "screenshots"


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class F3dJourney(F3dBase, unittest.TestCase):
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

    def open(self, cid):
        h = f"#/partner?brand={self.A}&project={self.pA}&conv={cid}"
        self.js(f"location.hash = {json.dumps(h)}")
        self.br.wait_route(h)
        self.br.wait("document.querySelector('[data-testid=msg-interaction]')")

    def test_semantic_offers_and_keyword_fallback(self):
        br, A = self.br, self.A
        case = next(c for c in FIX["cases"] if c["id"] == "S24")
        text = case["turns"][0]["text"]
        spec = json.loads(json.dumps(case["turns"][0]["reply"]))
        spec["capabilities"].append({"key": "plan:shot_list", "reason": "film the pour on Tuesday"})
        cid = self.conv(project=self.pA)
        self.queue(f31(spec))
        self.say(cid, text)
        cid2 = self.conv(project=self.pA)
        self.queue("Plain text reply (test fixture, not AI).")
        self.say(cid2, "No music; edit the rough cut.")
        br.navigate(new_link(self.tmp / "data"))
        br.wait("document.querySelector('#nav a') && document.body.dataset.workspace")
        if self.js("document.body.dataset.workspace") != A:
            self.js(f"switchWorkspace({json.dumps(A)}, '#/brands')")
            br.wait_route("#/brands")
        self.open(cid)
        self.assertEqual(self.js("document.querySelector('[data-testid=msg-interaction]').dataset.source"), "semantic")
        self.assertEqual(self.js("document.querySelector('[data-testid=msg-interaction]').dataset.level"), "draft")
        offers = self.js("[...document.querySelectorAll('[data-testid=msg-offers] [data-offer]')].map(x => x.dataset.offer + ':' + x.dataset.status)")
        self.assertTrue(any(o.startswith("office:footage_capture:") for o in offers), offers)
        self.assertTrue(any(o.startswith("plan:shot_list") for o in offers), offers)
        self.assertIn("office:editing", self.js("document.querySelector('[data-testid=msg-not-offered]').textContent"))
        self.assertTrue(self.js("!!document.querySelector('[data-testid=conv-consult]')"))
        self.js("document.querySelector('[data-testid=route-btn]').click()")
        br.wait("document.querySelector('[data-testid=route-basis]')")
        self.assertEqual(self.js("document.querySelector('[data-testid=route-basis]').dataset.keyword"), "false")
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=route-suggested]').length"), 0)
        self.assertIn("footage_capture", self.js("[...document.querySelectorAll('[data-ai]')].map(x => x.dataset.ai).join(',')"))
        br.screenshot(SHOTS / "semantic_reply_offers_no_keywords.png")
        n0 = self.db().execute("SELECT count(*) FROM ai_requests").fetchone()[0]
        self.queue(json.dumps({"request_id": "{request_id}", "summary": "Fixture shots (not AI).", "ops": [
            {"id": "op1", "op": "add", "section": "shots", "item": {"scene": S2, "framing": "Close-up", "movement": "Static (tripod)",
                                                                    "subject": "Fixture pour (fictional)", "duration_s": 2, "assets": "", "notes": ""}}]}))
        self.assertEqual(self.db().execute("SELECT count(*) FROM ai_requests").fetchone()[0], n0)  # nothing before the click
        self.js("document.querySelector('[data-testid=offer-propose][data-offer=\"plan:shot_list\"]').click()")
        br.wait("document.querySelector('[data-testid=conv-proposal]')")
        self.assertEqual(self.db().execute("SELECT count(*) FROM ai_requests").fetchone()[0], n0 + 1)
        br.screenshot(SHOTS / "offer_to_proposal_on_click.png")
        self.open(cid2)
        self.assertEqual(self.js("document.querySelector('[data-testid=msg-interaction]').dataset.source"), "keyword")
        self.js("document.querySelector('[data-testid=route-btn]').click()")
        br.wait("document.querySelector('[data-testid=route-basis]')")
        self.assertEqual(self.js("document.querySelector('[data-testid=route-basis]').dataset.keyword"), "true")
        self.assertIn("Suggested by fixed word rules", self.js("document.querySelector('[data-testid=route-basis]').textContent"))
        self.assertEqual(self.js("[...document.querySelectorAll('[data-testid=route-suggested] [data-resp]')].map(x => x.dataset.resp).join(',')"), "editing")
        self.assertIn("sound", self.js("document.querySelector('[data-testid=route-restricted]').textContent"))
        br.screenshot(SHOTS / "fallback_keyword_labelled_filtered.png")


if __name__ == "__main__":
    unittest.main()
