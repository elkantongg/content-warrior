"""F3-I I15 in headless Google Chrome (tests/cdp.py): the runtime state, a refusal and its reason, the record panel, statement
origins and deliverable text. Real server with the TEST FIXTURE or a local stub (NOT AI); fictional data. Screenshots to
evidence/f3i/screenshots/.
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import CHROME, REPO  # noqa: E402
from test_f3e import F3eBase  # noqa: E402
from test_f3i import GateBase, f31  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402

SHOTS = REPO / "evidence" / "f3i" / "screenshots"


class _Page:
    def js(self, expr):
        return self.br.eval(expr)

    def show(self, b, p, cid):
        SHOTS.mkdir(parents=True, exist_ok=True)
        self.br.navigate(new_link(self.tmp / "data"))
        self.br.wait("document.querySelector('#nav a') && document.body.dataset.workspace")
        if self.js("document.body.dataset.workspace") != b:
            self.js(f"switchWorkspace({json.dumps(b)}, '#/brands')")
            self.br.wait_route("#/brands")
        h = f"#/partner?brand={b}&project={p}&conv={cid}"
        self.js(f"location.hash = {json.dumps(h)}")
        self.br.wait_route(h)
        self.br.wait("document.querySelector('[data-testid=conv-messages] li')")

    def text(self, testid):
        return self.js(f"(document.querySelector('[data-testid={testid}]') || {{}}).innerText || ''")


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class GroundingPage(_Page, F3eBase, unittest.TestCase):
    def test_i15_records_beside_reply(self):
        br = type(self).br = Browser(width=1500, height=1100)
        self.addCleanup(br.close)
        b = self.ws()
        p = self.proj(b)
        cid = self.conv(b, p)
        self.queue(f31("The plan is approved and final. Try a slower opening.", [("Try a slower opening", "creative", None)],
                       [{"id": "d1", "kind": "copy", "title": "Caption idea", "text": "Only £47 at the Brackenfold Fair.", "depends_on": []}],
                       level="draft"))
        self.say(cid, "Draft a caption for this.", b)
        self.show(b, p, cid)
        self.assertEqual(self.js("document.querySelector('[data-testid=records-now] [data-plan-status]').dataset.planStatus"), "draft")
        self.assertIn("these records are right", self.text("records-now"))
        self.assertIn("1 of 2 sentences do not say what they rest on", self.text("msg-statements"))
        self.assertEqual(self.js("[...document.querySelectorAll('[data-testid=msg-statements] [data-origin]')].map(x => x.dataset.origin)")[:2],
                         ["undeclared", "creative_suggestion"])
        self.assertIn("Only £47 at the Brackenfold Fair.", self.text("msg-deliverables"))
        self.assertIn("not approved", self.text("msg-deliverables"))
        self.assertIn("£47", self.text("deliverable-flags"))
        self.assertIn("not qualified", self.text("bridge-role"))
        self.js("document.querySelector('[data-testid=msg-statements]').open = true")
        br.screenshot(SHOTS / "records_and_statement_origins.png")


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class EligibilityPage(_Page, GateBase, unittest.TestCase):
    def test_i15_states_and_refusals(self):
        br = type(self).br = Browser(width=1500, height=1100)
        self.addCleanup(br.close)
        self.boot({"model": "new-model", "structured_reply": True})
        cid = self.conv(project=self.pA)
        self.stub.queue.append(("ok", f31("Happy to look at the script.", caps=[
            {"key": "plan:script", "reason_from_user_words": "rework the script"}], level="draft")))
        self.say(cid, "Please rework the script.")
        self.propose(cid)
        self.show(self.A, self.pA, cid)
        q = "document.querySelector('[data-testid=runtime-eligibility]').dataset"
        self.assertEqual((self.js(q + ".state"), self.js(q + ".qualification")), ("configured_unqualified",) * 2)
        self.assertIn("Proposals and specialist runs: off", self.text("runtime-eligibility"))
        self.assertIn("independently qualified", self.text("msg-not-sent"))
        self.assertIn("not available here", self.text("offer-not-eligible"))
        self.assertFalse(self.js("!!document.querySelector('[data-testid=offer-propose]')"))
        self.assertIn("not qualified", self.text("runtime-sidebar"))
        br.screenshot(SHOTS / "unqualified_runtime.png")
        self.boot({"model": "qwen3-vl:4b-instruct"})
        self.show(self.A, self.pA, cid)
        self.assertEqual(self.js(q + ".state"), "public_screening_rejected")
        self.assertIn("Discussion: off", self.text("runtime-eligibility"))
        br.screenshot(SHOTS / "rejected_runtime.png")


if __name__ == "__main__":
    unittest.main()
