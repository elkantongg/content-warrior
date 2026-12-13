"""F3-E E7 in headless Google Chrome (tests/cdp.py): on the project overview's Agency section the founder ticks tasks in an
order, previews (dependencies, refusal, call count), records run-without, confirms, and sees the results (a proposal link and
labelled advice). Real server with the TEST FIXTURE runtime (NOT AI); fictional data. Screenshots to evidence/f3e/screenshots/.
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import CHROME, REPO  # noqa: E402
from test_f3e import F3eBase, rep  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402

SHOTS = REPO / "evidence" / "f3e" / "screenshots"


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class F3eJourney(F3eBase, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.br = Browser(width=1500, height=1400)
        SHOTS.mkdir(parents=True, exist_ok=True)

    @classmethod
    def tearDownClass(cls):
        cls.br.close()
        super().tearDownClass()

    def js(self, expr):
        return self.br.eval(expr)

    def test_preview_confirm_results(self):
        br, A = self.br, self.A
        p = self.proj(A, scenes=False)
        ts = self.route(A, p, ["script", "storyboard", "sound"])
        br.navigate(new_link(self.tmp / "data"))
        br.wait("document.querySelector('#nav a') && document.body.dataset.workspace")
        if self.js("document.body.dataset.workspace") != A:
            self.js(f"switchWorkspace({json.dumps(A)}, '#/brands')")
            br.wait_route("#/brands")
        hsh = f"#/overview?brand={A}&project={p}"
        self.js(f"location.hash = {json.dumps(hsh)}")
        br.wait_route(hsh)
        br.wait("document.querySelector('[data-testid=runs] input[data-run-task]') && document.querySelector('[data-testid=runs-results] p, [data-testid=runs-results] [data-batch]')")
        # tick storyboard, then sound (the founder's order); storyboard depends on the open script task
        for t in (ts["storyboard"], ts["sound"]):
            self.js(f"document.querySelector('input[data-run-task=\"{t}\"]').click()")
        self.js("document.querySelector('[data-testid=runs-transport]').value = 'integrated'")
        self.js("document.querySelector('[data-testid=runs-preview-btn]').click()")
        br.wait("document.querySelector('[data-testid=runs-calls]')")
        self.assertEqual(self.js("document.querySelector(`[data-run-row='%s']`).dataset.refused" % ts["storyboard"]), "dependency_unsatisfied")
        self.assertTrue(self.js("document.querySelector('[data-testid=runs-confirm]').disabled"))
        self.js("document.querySelector('[data-testid=runs]').scrollIntoView()")
        br.screenshot(SHOTS / "preview_dependency_refused.png")
        n0 = len(self.payloads())
        self.js(f"document.querySelector('[data-run-row=\"{ts['storyboard']}\"] [data-run-without=\"{ts['script']}\"]').click()")
        br.wait(f"document.querySelector('[data-run-row=\"{ts['storyboard']}\"]') && document.querySelector('[data-run-row=\"{ts['storyboard']}\"]').dataset.refused === ''")
        self.assertEqual(self.js("document.querySelector('[data-testid=runs-calls]').dataset.calls"), "2")
        self.assertFalse(self.js("document.querySelector('[data-testid=runs-confirm]').disabled"))
        self.assertIn("Confirm 2 runs (2 AI calls)", self.js("document.querySelector('[data-testid=runs-confirm]').textContent"))
        self.js("document.querySelector('[data-testid=runs]').scrollIntoView()")
        br.screenshot(SHOTS / "preview_ready_call_count.png")
        self.assertEqual(len(self.payloads()), n0)  # nothing before the confirm
        self.queue(rep("storyboard_add"), rep("advice_plain"))
        self.js("document.querySelector('[data-testid=runs-confirm]').click()")
        br.wait("document.querySelector('[data-run-advice]') && document.querySelector('[data-run-proposal]')")
        self.assertEqual(len(self.payloads()), n0 + 2)
        self.assertIn("2 of 2 AI calls made", self.js("document.querySelector('[data-batch]').textContent"))
        self.assertIn("Advice only", self.js("document.querySelector('[data-testid=runs-results]').textContent"))
        self.assertIn("proposal proposed", self.js("document.querySelector('[data-run-proposal]').textContent"))
        self.js("document.querySelector('[data-testid=runs-results]').scrollIntoView()")
        br.screenshot(SHOTS / "results_proposal_and_advice.png")


if __name__ == "__main__":
    unittest.main()
