"""W1e click-through in headless Google Chrome (tests/cdp.py): A7, A8, A11, A12, A13, A14.

Real clicks and keyboard text input on the running app. The reply pasted here is a TEST FIXTURE written
in this file and declared as "test fixture (not a model)"; it stands in for what the founder pastes from
an AI chat, so the test exercises the real import, review and acceptance path. It is not model output.
Setup that is not part of the bridge workflow (seeding fictional brands, references, the approved direction
and the draft plan) uses the API and is labelled as setup. Brands are FICTIONAL; media is SYNTHETIC.
With CW_CAPTURE=1 the run also writes screenshots to evidence/w1e/screenshots/.
"""
import json
import os
import re
import shutil
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fictional import NORTHBOUND  # noqa: E402
from harness import CHROME, REPO  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402
from test_w1d import PlanSeed  # noqa: E402

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402

CAPTURE = os.environ.get("CW_CAPTURE") == "1"
OUT = REPO / "evidence" / "w1e"
FIXTURE = "test fixture (not a model)"


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class BridgeClickThrough(unittest.TestCase, PlanSeed):
    @classmethod
    def setUpClass(cls):
        cls.seed_plans()
        st, cls.plan = cls.c.call("POST", f"/api/brands/{cls.A}/projects/{cls.pA}/planning/plans", {"from": "new"})  # setup
        assert st == 201, cls.plan
        st, cls.plan = cls.c.call("PUT", f"/api/brands/{cls.A}/projects/{cls.pA}/planning/plans/{cls.plan['id']}",  # setup
                                  {"revision": 1, "deliverables": [{"key": "treatment"}, {"key": "script"}], "content": cls.plan["content"]})
        assert st == 200, cls.plan
        cls.br = Browser()
        cls.br.navigate(new_link(cls.tmp))
        cls.br.wait("document.querySelector('#nav a')")
        cls.shots = []
        if CAPTURE:
            (OUT / "screenshots").mkdir(parents=True, exist_ok=True)

    @classmethod
    def tearDownClass(cls):
        cls.br.close()
        cls.server.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def js(self, expr):
        return self.br.eval(expr)

    def go(self, hash_):
        self.js(f"location.hash = {json.dumps(hash_)}")
        self.br.wait_route(hash_)  # W3-B closeout: the current route has drawn the page

    def capture(self, name, sel=None):
        if not CAPTURE:
            return
        if sel:
            self.js(f"document.querySelector({json.dumps(sel)}).scrollIntoView({{block: 'start'}}); window.scrollBy(0, -40)")
            self.br.pump(0.3)
        path = OUT / "screenshots" / f"w1e_{len(self.shots) + 1:02d}_{name}.png"
        self.br.screenshot(path)
        self.shots.append(path.name)

    def text(self, sel="main"):
        return self.js(f"document.querySelector({json.dumps(sel)}).innerText")

    def test_a_bridge_workflow(self):
        A, pA = self.A, self.pA
        self.go(f"#/partner?brand={A}&project={pA}")
        self.br.wait("document.querySelector('[data-testid=runtime-status]') && document.querySelector('#bridge-request')")
        # A12: runtime status is truthful in page and sidebar
        self.assertEqual(self.js("document.querySelector('[data-testid=runtime-status]').dataset.integrated"), "false")
        self.assertIn("no AI model connected", self.text("[data-testid=runtime-status]"))
        self.assertIn("No Content Warrior charge", self.text("[data-testid=runtime-status]"))
        self.assertIn("no model connected", self.text(".sidebar"))
        self.capture("partner_request", "[data-testid=bridge]")

        # request -> package
        self.br.type_into("#bridge-request", "Write two short opening scenes about the morning glaze test, calm and specific.")
        self.br.click("#inc-annotations")  # founder deselects a context section
        self.assertFalse(self.js("document.querySelector('#inc-annotations').checked"))
        # W1f contract change: the task now limits what a reply may change; this reply touches scenes and treatment
        self.js("const t = document.querySelector('#bridge-task'); t.value = 'revision'; t.dispatchEvent(new Event('change'))")
        self.br.click("#bridge-prepare")
        self.br.wait("document.querySelector('#bridge-package') && document.querySelector('#bridge-package').value.length > 100")
        pkg = self.js("document.querySelector('#bridge-package').value")
        rid = re.search(r"Request id: (rq_[0-9a-f]{16})", pkg).group(1)
        self.assertIn("Halden Ceramics (fictional)", pkg)
        self.assertNotIn(NORTHBOUND["name"], pkg)
        self.assertNotIn('"annotations"', pkg.split(">>>", 1)[1])
        self.capture("package", "[data-testid=bridge-package-view]")

        # malformed reply -> rejected, shown, nothing changed
        self.br.type_into("#bridge-reply", "Sure, here are some ideas you could try!")
        self.br.type_into("#bridge-declared", FIXTURE)
        self.br.click("#bridge-import")
        self.br.wait("document.querySelector('[data-testid=proposal-errors]')")
        self.assertIn("no JSON object", self.text("[data-testid=proposal-errors]"))
        self.capture("rejected_reply", "[data-testid=proposal]")

        # valid reply (test fixture) -> review
        pace = json.loads(pkg.split(">>>\n", 1)[1].split("\n<<<", 1)[0])["references"][0]["pacing"]
        reply = {"request_id": rid, "summary": "Two calm opening scenes (test fixture).", "ops": [
            {"id": "op1", "op": "add", "section": "scenes", "ref": "s1",
             "item": {"title": "Glaze test", "voiceover": "Every glaze starts as a test tile.", "on_screen_text": "", "visual": "Tiles cooling.", "duration_s": 5}},
            {"id": "op2", "op": "add", "section": "scenes", "ref": "s2",
             "item": {"title": "The shoreline", "voiceover": "", "on_screen_text": "Named after our coast", "visual": "Coast at dawn.", "duration_s": 4.5}},
            {"id": "op3", "op": "set_field", "field": "key_message", "text": "Each glaze is a stretch of our coast (test fixture)."}],
            "claims": [{"type": "measurement", "text": f"Reference 1 has a median shot length of {pace['median_s']} s.", "evidence": [pace["ref"]]},
                       {"type": "creative", "text": "Hold shots near 3.5 s to feel slower than the reference.", "evidence": []}]}
        self.br.type_into("#bridge-reply", json.dumps(reply, indent=1))
        self.br.type_into("#bridge-declared", FIXTURE)
        self.br.click("#bridge-import")
        self.br.wait("document.querySelector('[data-testid=proposal][data-status=proposed] #proposal-accept')")
        page = self.text("[data-testid=proposal][data-status=proposed]")
        self.assertIn("AI-generated", page)
        self.assertIn(f"declared tool: {FIXTURE} (not verified)", page)
        self.assertEqual(self.js("[...document.querySelectorAll('[data-claim]')].map(x => x.dataset.claim).join(',')"), "measurement,creative")
        self.assertIn("Meaning is not verified", page)
        self.capture("proposal_review", "[data-testid=proposal][data-status=proposed]")

        # A7: deselect op3, edit op1's voiceover, accept
        self.br.click("[data-op=op3] input[data-accept]")
        self.br.click("[data-op=op1] details summary")
        self.br.type_into("textarea[data-edit='op1:voiceover']", "Every glaze starts as a small test tile (founder edit).")
        self.capture("proposal_edit", "[data-op=op1]")
        self.br.click("#proposal-accept")
        self.br.wait("document.querySelector('[data-testid=proposal-accepted]')")
        self.assertIn("Accepted op1, op2 into plan revision 3", self.text("[data-testid=proposal-accepted]"))
        self.assertEqual(self.js("document.querySelectorAll('#proposal-accept').length"), 0)
        self.capture("proposal_accepted", "[data-testid=proposal]")

        # A8/A10 via API (verification, not a UI step): new revision, duplicate refused
        pid = self.js("document.querySelector('[data-testid=proposal]').dataset.proposal")
        pl = self.c.call("GET", f"/api/brands/{A}/projects/{pA}/planning/plans/{self.plan['id']}")[1]
        self.assertEqual(pl["revision"], 3)
        scenes = pl["content"]["script"]["scenes"]
        self.assertEqual([(s["title"], s["origin"]) for s in scenes], [("Glaze test", "ai_proposal_edited"), ("The shoreline", "ai_proposal")])
        self.assertEqual(scenes[0]["voiceover"], "Every glaze starts as a small test tile (founder edit).")
        self.assertEqual(pl["content"]["treatment"]["fields"]["key_message"]["source"]["key"], "brief.key_message")  # op3 not accepted
        st, _ = self.c.call("POST", f"/api/brands/{A}/projects/{pA}/proposals/{pid}/accept", {"plan_revision": 2, "selected": [{"op": "op1"}]})
        self.assertEqual(st, 409)

        # A11: the plan page labels AI items
        self.go(f"#/plan?brand={A}&project={pA}&plan={self.plan['id']}")
        self.br.wait("document.querySelector('[data-tab=script]')")
        self.br.click("[data-tab=script]")
        self.br.wait("document.querySelector('[data-origin=ai_proposal]')")
        badges = self.js("[...document.querySelectorAll('.prov-ai')].map(x => x.dataset.origin + ':' + x.textContent).join('|')")
        self.assertIn("ai_proposal_edited:AI proposal · edited by you", badges)
        self.assertIn("ai_proposal:Accepted AI proposal", badges)
        self.capture("plan_ai_labels", "[data-list=scenes]")

        # A14: no simulated activity or claims on these pages
        self.go(f"#/partner?brand={A}&project={pA}")
        self.br.wait("document.querySelector('[data-testid=bridge-counts]')")
        page = self.text("main") + self.text(".sidebar")
        self.assertNotRegex(page, r"(?i)thinking|is typing|generating|agent|AI connected|integrated AI")
        self.assertIn("1 accepted", self.text("[data-testid=bridge-counts]"))
        self.assertIn("1 invalid", self.text("[data-testid=bridge-counts]"))


if __name__ == "__main__":
    unittest.main()
