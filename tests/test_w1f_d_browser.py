"""W1f-D click-through in headless Google Chrome (tests/cdp.py): N5 narrow-scope choice and the D6 help-reading note.

Workspaces are FICTIONAL. Replies come from the TEST FIXTURE runtime (labelled "Test fixture (not AI)"). Screenshots go to
evidence/w1f_d/screenshots/.
"""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fictional import HALDEN  # noqa: E402
from harness import CHROME, REPO, Client, Server  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402

OUT = REPO / "evidence" / "w1f_d"
SCENES = [{"id": "sc_ui000001", "title": "Clay", "voiceover": "Wet clay.", "on_screen_text": "", "visual": "Hands.",
           "duration_s": 6, "origin": "founder", "locked": True},
          {"id": "sc_ui000002", "title": "Wheel", "voiceover": "By hand.", "on_screen_text": "", "visual": "Wheel.",
           "duration_s": 6, "origin": "founder"}]


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class W1fDClickThrough(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="cw-w1fd-ui-"))
        cls.replies = cls.tmp / "replies.json"
        cls.replies.write_text("[]")
        os.environ.update(CW_TEST_FIXTURE_RUNTIME="1", CW_TEST_FIXTURE_REPLIES=str(cls.replies))
        try:
            cls.server = Server(cls.tmp / "data")
        finally:
            os.environ.pop("CW_TEST_FIXTURE_RUNTIME", None)
            os.environ.pop("CW_TEST_FIXTURE_REPLIES", None)
        c = cls.c = Client(cls.server)
        c.login()
        # setup (API): a fictional workspace with a project whose draft holds a locked scene and an unlocked one
        cls.A = c.call("POST", "/api/brands", HALDEN)[1]["id"]
        cls.pA = c.call("POST", f"/api/brands/{cls.A}/projects", {"name": "Clay reel (fictional)"})[1]["id"]
        pl = c.call("POST", f"/api/brands/{cls.A}/projects/{cls.pA}/planning/plans", {"from": "new"})[1]
        ct = pl["content"]
        ct["script"]["scenes"] = SCENES
        st, cls.plan = c.call("PUT", f"/api/brands/{cls.A}/projects/{cls.pA}/planning/plans/{pl['id']}",
                              {"revision": pl["revision"], "deliverables": pl["deliverables"], "content": ct})
        assert st == 200, cls.plan
        cls.br = Browser()
        cls.br.navigate(new_link(cls.tmp / "data"))
        cls.br.wait("document.querySelector('#nav a') && document.body.dataset.workspace")
        (OUT / "screenshots").mkdir(parents=True, exist_ok=True)

    @classmethod
    def tearDownClass(cls):
        cls.br.close()
        cls.server.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def js(self, expr):
        return self.br.eval(expr)

    def open_project_conv(self):
        self.js(f"location.hash = '#/partner?brand={self.A}&project={self.pA}'")
        self.br.wait_route(f"#/partner?brand={self.A}&project={self.pA}")  # W3-B closeout
        # wait for the list view (no open thread), so the click never lands on the previous page's button
        self.br.wait("document.querySelector('#conv-new-project') && !document.querySelector('[data-testid=conv-messages]')")
        self.br.click("#conv-new-project")
        self.br.wait("document.querySelector('[data-testid=conv-messages]') && !document.querySelector('#conv-mode-propose').disabled")

    def choose_script(self):
        self.br.click("#conv-mode-propose")
        self.js("{ const s = document.querySelector('#conv-task'); s.value = 'script'; s.dispatchEvent(new Event('change')); }")

    def test_a_scope_choice_and_informed_widening(self):
        br = self.br
        self.open_project_conv()
        self.choose_script()
        br.type_into("#conv-text", "Shorten scene 2 to 4s; keep the rest.")  # no cue word in W1f-C's list
        br.click("#conv-send")
        br.wait("document.querySelector('[data-testid=scope-confirm]')")
        st = self.js("""(() => { const q = s => document.querySelector(s);
          return {primary: !q('[data-testid=scope-send]').classList.contains('secondary'), wide: q('[data-testid=scope-send-unscoped]').disabled,
                  ack: q('[data-testid=scope-widen-ack]').checked, label: q('[data-testid=scope-widen]').innerText,
                  sent: document.querySelectorAll('li[data-role=user]').length}; })()""")
        self.assertEqual((st["primary"], st["wide"], st["ack"], st["sent"]), (True, True, False, 0))
        self.assertIn("any unlocked item in this task", st["label"])
        br.click("[data-testid=scope-send-unscoped]")  # disabled: nothing happens
        br.pump(0.3)
        self.assertEqual(self.js("document.querySelectorAll('li[data-role=user]').length"), 0)
        br.screenshot(OUT / "screenshots" / "w1f_d_01_scope_choice.png")
        self.replies.write_text(json.dumps([json.dumps({"request_id": "{request_id}", "summary": "fixture", "ops": [
            {"id": "op1", "op": "update", "section": "scenes", "target": "sc_ui000002", "changes": {"duration_s": 4}},
            {"id": "op2", "op": "add", "section": "scenes", "ref": "close", "item": {"title": "Close", "voiceover": "",
             "on_screen_text": "", "visual": "Logo.", "duration_s": 2}}]})]))
        br.click("[data-testid=scope-widen-ack]")
        self.assertFalse(self.js("document.querySelector('[data-testid=scope-send-unscoped]').disabled"))
        br.click("[data-testid=scope-send-unscoped]")
        br.wait("document.querySelector('[data-testid=conv-proposal] [data-testid=proposal-widen]')")
        self.assertIn("Whole-task request you confirmed", self.js("document.querySelector('[data-testid=proposal-widen]').innerText"))
        warns = self.js("document.querySelector('[data-testid=proposal-warnings]').innerText")
        self.assertIn("whole-task request although your message read as narrow", warns)
        self.assertIn("adds a new scene", warns)
        br.pump(0.3)
        br.screenshot(OUT / "screenshots" / "w1f_d_02_widened_proposal.png")

    def test_b_ambiguous_reword_first(self):
        br = self.br
        self.open_project_conv()
        self.choose_script()
        br.type_into("#conv-text", "Only fix the timing.")
        br.click("#conv-send")
        br.wait("document.querySelector('[data-testid=scope-ambiguous]')")
        first = self.js("document.querySelector('[data-testid=scope-ambiguous] .actions button').dataset.testid")
        self.assertEqual(first, "scope-reword")
        self.assertTrue(self.js("document.querySelector('[data-testid=scope-send-unscoped]').disabled"))
        br.pump(0.3)
        br.screenshot(OUT / "screenshots" / "w1f_d_03_scope_ambiguous.png")
        br.click("[data-testid=scope-reword]")
        br.pump(0.2)
        self.assertIsNone(self.js("document.querySelector('[data-testid=scope-ambiguous]')"))
        self.assertEqual(self.js("document.activeElement.id"), "conv-text")  # back to the message to reword it
        self.js("document.querySelector('#conv-text').value = ''")  # leave no unsent text (it would guard navigation)

    def test_c_help_reading_note(self):
        br = self.br
        self.open_project_conv()
        self.replies.write_text(json.dumps(["Fixture reply (not AI)."]))
        br.type_into("#conv-text", "I bake sourdough at home but I'm not sure what I'd even film.")
        br.click("#conv-send")
        br.wait("document.querySelector('[data-testid=msg-interaction]')")
        self.assertEqual(self.js("document.querySelector('[data-testid=msg-interaction]').dataset.behaviour"), "explore")
        self.assertIn("exploring a direction with you", self.js("document.querySelector('[data-testid=msg-interaction]').innerText"))
        br.pump(0.3)
        br.screenshot(OUT / "screenshots" / "w1f_d_04_help_reading.png")


if __name__ == "__main__":
    unittest.main()
