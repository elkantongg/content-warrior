"""W1f click-through in headless Google Chrome (tests/cdp.py): F2, F3, F4, F7, F10, F11 and R1.

Workspaces are FICTIONAL. Replies come from the TEST FIXTURE runtime (labelled "Test fixture (not AI)" in the UI);
they exercise the real conversation, proposal and acceptance paths but are never AI output. Setup that is not part
of the conversation workflow (brand, project and the locked founder script) uses the API and is labelled as setup.
Screenshots of the real app are written to evidence/w1f/screenshots/.
"""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fictional import HALDEN, NORTHBOUND  # noqa: E402
from harness import CHROME, REPO, Client, Server  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402

OUT = REPO / "evidence" / "w1f"
SCENE = {"id": "sc_user0001", "title": "Opening (founder script)", "voiceover": "We make every mug by hand, one at a time.",
         "on_screen_text": "", "visual": "Hands at the wheel.", "duration_s": 5, "origin": "founder", "locked": True}


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class ConversationClickThrough(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="cw-w1f-ui-"))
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
        # setup (API): two fictional workspaces; A has a project with a draft plan holding a LOCKED founder scene
        cls.A = c.call("POST", "/api/brands", HALDEN)[1]["id"]
        cls.B = c.call("POST", "/api/brands", NORTHBOUND)[1]["id"]
        cls.pA = c.call("POST", f"/api/brands/{cls.A}/projects", {"name": "Glaze reel (fictional)"})[1]["id"]
        pl = c.call("POST", f"/api/brands/{cls.A}/projects/{cls.pA}/planning/plans", {"from": "new"})[1]
        ct = pl["content"]
        ct["script"]["scenes"] = [SCENE]
        st, cls.plan = c.call("PUT", f"/api/brands/{cls.A}/projects/{cls.pA}/planning/plans/{pl['id']}",
                              {"revision": pl["revision"], "deliverables": [{"key": "treatment"}, {"key": "script"}, {"key": "shot_list"}], "content": ct})
        assert st == 200, cls.plan
        cls.br = Browser()
        cls.br.navigate(new_link(cls.tmp / "data"))
        cls.br.wait("document.querySelector('#nav a') && document.body.dataset.workspace")
        cls.shots = []
        (OUT / "screenshots").mkdir(parents=True, exist_ok=True)

    @classmethod
    def tearDownClass(cls):
        cls.br.close()
        cls.server.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def js(self, expr):
        return self.br.eval(expr)

    def capture(self, name):
        self.br.pump(0.3)
        path = OUT / "screenshots" / f"w1f_{len(type(self).shots) + 1:02d}_{name}.png"
        self.br.screenshot(path)
        type(self).shots.append(path.name)

    def go_ws(self, ws):
        if self.js("document.body.dataset.workspace") == ws:
            self.br.click("a[data-cap=partner]")
        else:
            self.br.click(f"[data-ws='{ws}']")
        self.br.wait(f"document.body.dataset.workspace === '{ws}' && document.querySelector('[data-testid=conversation][data-ws=\"{ws}\"]')")

    def test_a_workspace_brainstorm_without_project(self):
        br, B = self.br, self.B
        self.go_ws(B)
        self.assertEqual(self.js("document.querySelector('[data-testid=conv-runtime]').dataset.mode"), "test_fixture")
        self.assertIn("test fixture · not ai", self.js("document.querySelector('[data-testid=conv-runtime]').innerText.toLowerCase()"))
        self.assertIn("No project in this workspace yet", self.js("document.querySelector('#main').innerText"))
        br.click("#conv-new-ws")
        br.wait("document.querySelector('[data-testid=conv-messages]') && document.querySelector('#conv-text')")
        br.type_into("#conv-text", "Brainstorm five winter content ideas for a small outdoor brand.")
        br.click("#conv-send")
        br.wait("document.querySelector('li[data-role=assistant][data-status=ok]')")
        txt = self.js("document.querySelector('[data-testid=conv-messages]').innerText")
        self.assertIn("Test fixture (not AI)", txt)
        self.assertIn("Discussion only: nothing in this reply changes any record.", txt)
        self.assertTrue(self.js("document.querySelector('#conv-mode-propose').disabled"))
        self.capture("workspace_brainstorm_no_project")
        type(self).convB = self.js("document.querySelector('[data-testid=conv-messages]').dataset.conv")
        # F2: switch away and back; B's conversation is listed only in B
        self.go_ws(self.A)
        self.assertNotIn(self.convB, self.js("document.querySelector('[data-testid=conv-list]').innerHTML"))
        self.go_ws(B)
        self.assertIn(self.convB, self.js("document.querySelector('[data-testid=conv-list]').innerHTML"))

    def test_b_project_conversation_discuss_then_propose(self):
        br, A = self.br, self.A
        self.go_ws(A)
        br.click("#conv-new-project")
        br.wait("document.querySelector('[data-testid=conv-messages]') && !document.querySelector('#conv-mode-propose').disabled")
        br.type_into("#conv-text", "My script is fixed. What B-roll would help the opening?")
        br.click("#conv-send")
        br.wait("document.querySelector('li[data-role=assistant][data-status=ok]')")
        self.replies.write_text(json.dumps([json.dumps({"request_id": "{request_id}", "summary": "Three shots for the opening (test fixture).", "ops": [
            {"id": "op1", "op": "add", "section": "shots", "item": {"scene": SCENE["id"], "framing": "Close-up", "movement": "Static (tripod)",
                                                                    "subject": "Hands", "duration_s": 2, "assets": "", "notes": ""}},
            {"id": "op2", "op": "add", "section": "shots", "item": {"scene": SCENE["id"], "framing": "Wide", "movement": "Handheld",
                                                                    "subject": "Studio", "duration_s": 3, "assets": "", "notes": ""}},
            {"id": "op3", "op": "add", "section": "shots", "item": {"scene": SCENE["id"], "framing": "Top-down", "movement": "Slider",
                                                                    "subject": "Glaze", "duration_s": 4, "assets": "", "notes": ""}}]})]))
        br.click("#conv-mode-propose")
        self.js("const s = document.querySelector('#conv-task'); s.value = 'shot_list'; s.dispatchEvent(new Event('change'))")
        br.type_into("#conv-text", "Propose three B-roll shots for the opening. Keep my script.")
        br.click("#conv-send")
        br.wait("document.querySelector('[data-testid=conv-proposal] [data-testid=proposal][data-status=proposed] #proposal-accept')")
        self.assertEqual(self.js("document.querySelector('[data-testid=proposal-op-summary]').innerText.split(': ')[1]"), "3 × add shot")
        self.capture("project_proposal_in_conversation")
        br.click("[data-accept=op2]")  # untick: accept op1 and op3 only
        br.click("#proposal-accept")
        br.wait("document.querySelector('[data-testid=proposal-accepted]')")
        self.capture("selective_accept")
        plan = self.c.call("GET", f"/api/brands/{A}/projects/{self.pA}/planning/plans/{self.plan['id']}")[1]
        self.assertEqual([s["framing"] for s in plan["content"]["shot_list"]["shots"]], ["Close-up", "Top-down"])
        self.assertEqual(plan["content"]["script"]["scenes"][0], SCENE)
        # the plan page shows the founder's lock control on every item and treatment field (same record)
        self.js(f"location.hash = '#/plan?brand={A}&project={self.pA}'")
        br.wait("document.querySelector('input.lock')")
        self.capture("plan_lock_controls")

    def test_c_deep_link_into_other_workspace_asks_first(self):
        br, A, B = self.br, self.A, self.B
        self.go_ws(A)
        br.wait("document.querySelector('#conv-new-ws')")
        br.click("#conv-new-ws")
        br.wait("document.querySelector('[data-testid=conv-messages]') && document.querySelector('[data-testid=conv-messages]').children.length === 0")
        br.type_into("#conv-text", "Unsent draft message (fictional).")
        self.js(f"location.hash = '#/partner?brand={B}'")  # a deep link naming workspace B
        br.wait("document.querySelector('dialog[open] [data-testid=unsaved-warning]')")
        self.capture("deep_link_unsaved_guard")
        br.click("#dialog-cancel")  # Stay
        br.wait("!document.querySelector('dialog[open]')")
        br.wait(f"!location.hash.includes('{B}')", timeout=5)  # the Stay answer restores the previous address
        self.assertEqual(self.js("document.body.dataset.workspace"), A)
        self.assertEqual(self.js("document.querySelector('#conv-text').value"), "Unsent draft message (fictional).")
        self.assertNotIn(B, self.js("location.hash"))
        self.js(f"location.hash = '#/partner?brand={B}'")
        br.wait("document.querySelector('dialog[open] [data-testid=unsaved-warning]')")
        br.click("#dialog-confirm")  # discard and switch
        br.wait(f"document.body.dataset.workspace === '{B}' && document.querySelector('[data-testid=conversation]')")


if __name__ == "__main__":
    unittest.main()
