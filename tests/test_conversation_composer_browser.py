"""CW-PARALLEL-CONVERSATION-COMPOSER-01 (docs/CONVERSATION_COMPOSER_ACCEPTANCE.md CC1-CC12) in headless Chrome.

AUTHORED, NOT EXECUTED (task bounds: zero execution). Workspaces are FICTIONAL; replies come from the TEST FIXTURE runtime.
Held / lost / injected responses come from a page-level fetch wrapper (HOLD below). Every injected outcome is labelled
"injected"; server facts are read back through the API, never inferred from the page.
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
from harness import CHROME, Client, Server  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402

SCENES = [{"id": "sc_cc000001", "title": "Clay", "voiceover": "Wet clay.", "on_screen_text": "", "visual": "Hands.",
           "duration_s": 6, "origin": "founder"},
          {"id": "sc_cc000002", "title": "Wheel", "voiceover": "By hand.", "on_screen_text": "", "visual": "Wheel.",
           "duration_s": 6, "origin": "founder"}]

# Requests whose method and path match a rule wait in window.__cc.q until the test settles them:
#   pass   -> the real request is made and its real response returned
#   lose   -> the real request is made (the server really commits), then a network error is thrown (INJECTED loss)
#   inject -> no request; the given status/body is returned (INJECTED response)
HOLD = r"""
(() => { if (window.__cc) return; const real = window.fetch.bind(window);
  window.__cc = { rules: [], q: [], sent: [] };
  window.fetch = (u, o) => { const m = (o && o.method) || 'GET', p = String(u);
    window.__cc.sent.push({ m, p, body: o && o.body ? JSON.parse(o.body) : null });
    if (!window.__cc.rules.some(r => r.m === m && p.includes(r.p))) return real(u, o);
    return new Promise((res, rej) => window.__cc.q.push({ m, p, settle: (how, st, body) => {
      if (how === 'inject') return res(new Response(JSON.stringify(body), { status: st, headers: { 'Content-Type': 'application/json' } }));
      real(u, o).then(r => how === 'lose' ? rej(new TypeError('injected: response lost after the real request')) : res(r), rej); } })); }; })()
"""


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class ConversationComposer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="cw-cc-ui-"))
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
        cls.A = c.call("POST", "/api/brands", HALDEN)[1]["id"]
        cls.pA = c.call("POST", f"/api/brands/{cls.A}/projects", {"name": "Clay reel (fictional)"})[1]["id"]
        pl = c.call("POST", f"/api/brands/{cls.A}/projects/{cls.pA}/planning/plans", {"from": "new"})[1]
        ct = pl["content"]
        ct["script"]["scenes"] = SCENES
        st, _ = c.call("PUT", f"/api/brands/{cls.A}/projects/{cls.pA}/planning/plans/{pl['id']}",
                       {"revision": pl["revision"], "deliverables": pl["deliverables"], "content": ct})
        assert st == 200
        cls.br = Browser()
        cls.br.navigate(new_link(cls.tmp / "data"))
        cls.br.wait("document.querySelector('#nav a') && document.body.dataset.workspace")

    @classmethod
    def tearDownClass(cls):
        cls.br.close()
        cls.server.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def js(self, expr):
        return self.br.eval(expr)

    # ----- helpers
    def open_conv(self):
        self.js(f"location.hash = '#/partner?brand={self.A}&project={self.pA}'")
        self.br.wait_route(f"#/partner?brand={self.A}&project={self.pA}")
        self.br.wait("document.querySelector('#conv-new-project') && !document.querySelector('[data-testid=conv-messages]')")
        self.br.click("#conv-new-project")
        self.br.wait("document.querySelector('[data-testid=conv-messages]') && !document.querySelector('#conv-mode-propose').disabled")
        self.cid = self.js("document.querySelector('[data-testid=conv-messages]').dataset.conv")
        self.js(HOLD)
        self.js("window.__cc.rules = []; window.__cc.q = []; window.__cc.sent = []")

    def hold(self, method, part):
        self.js(f"window.__cc.rules.push({{ m: {json.dumps(method)}, p: {json.dumps(part)} }})")

    def held(self, n=1):
        self.br.wait(f"window.__cc.q.length >= {n}")

    def settle(self, i, how, status=200, body=None):
        self.js(f"window.__cc.q[{i}].settle({json.dumps(how)}, {status}, {json.dumps(body)})")

    def set_text(self, t):
        self.br.type_into("#conv-text", t)

    def propose(self, task="script"):
        self.br.click("#conv-mode-propose")
        self.js(f"{{ const s = document.querySelector('#conv-task'); s.value = {json.dumps(task)}; s.dispatchEvent(new Event('change')); }}")

    def posts(self, part):
        return self.js(f"window.__cc.sent.filter(x => x.m === 'POST' && x.p.includes({json.dumps(part)})).length")

    def server_user_msgs(self):  # server fact, not page state
        st, conv = self.c.call("GET", f"/api/brands/{self.A}/conversations/{self.cid}")
        self.assertEqual(st, 200)
        return [m for m in conv["messages"] if m["role"] == "user"]

    # ----- CC2/CC3: two previews out of order; only the current one may render or post
    def test_01_previews_out_of_order_and_stale_confirm(self):
        self.open_conv()
        self.propose()
        self.hold("POST", "/scope-preview")
        self.set_text("Only change scene 2's duration to 4 seconds")
        self.br.click("#conv-send")
        self.held(1)
        self.assertTrue(self.js("document.querySelector('#conv-send').disabled"))  # CC2
        self.br.click("#conv-send")  # duplicate click starts nothing
        self.assertEqual(self.posts("/scope-preview"), 1)
        self.set_text("Only change scene 1's duration to 3 seconds")  # CC3: supersedes the pending preview
        self.br.wait("document.querySelector('[data-testid=cc-superseded]')")
        self.br.click("#conv-send")
        self.held(2)
        self.settle(1, "pass")
        self.br.wait("document.querySelector('[data-testid=scope-confirm]')")
        self.settle(0, "pass")  # the old (scene 2) reading arrives late
        self.assertIn("scene 1", self.js("document.querySelector('[data-testid=scope-text]').textContent").lower())
        self.set_text("Only change scene 2's duration to 5 seconds")  # edit while the choice is shown
        self.br.wait("document.querySelector('[data-testid=cc-superseded]')")
        self.assertIsNone(self.js("document.querySelector('[data-testid=scope-send]')"))
        self.assertEqual(self.posts("/messages"), 0)
        self.assertEqual(self.server_user_msgs(), [])

    def test_02_confirm_rechecks_task_and_consult_changes(self):
        self.open_conv()
        self.propose()
        self.set_text("Only change scene 2's duration to 4 seconds")
        self.br.click("#conv-send")
        self.br.wait("document.querySelector('[data-testid=scope-send]')")
        confirm = "document.querySelector('[data-testid=scope-send]')"
        self.js(f"window.__old = {confirm}")
        self.js("{ const s = document.querySelector('#conv-task'); s.value = 'storyboard'; s.dispatchEvent(new Event('change')); }")
        self.js("window.__old.click()")  # an old control kept by reference posts nothing
        self.assertEqual(self.posts("/messages"), 0)
        self.assertEqual(self.server_user_msgs(), [])

    # ----- CC4: malformed / narrowing-without-reading previews are never treated as broad
    def test_03_malformed_preview_sends_nothing(self):
        self.open_conv()
        self.propose()
        self.hold("POST", "/scope-preview")
        for bad in ({"narrowing": "yes"}, {"narrowing": True, "scope": None, "ambiguous": []},
                    {"narrowing": True, "scope": {"scenes": {}}, "description": "", "ambiguous": []}, None):
            self.js("window.__cc.q = []")
            self.set_text("Only change scene 2's duration to 4 seconds")
            self.br.click("#conv-send")
            self.held(1)
            self.settle(0, "inject", 200, bad)  # injected malformed preview
            self.br.wait("document.querySelector('[data-testid=cc-preview-unreadable]')")
        self.assertEqual(self.posts("/messages"), 0)

    # ----- CC5: consultation only is never ignored on the proposal path
    def test_04_consult_with_propose_refused_without_switching(self):
        self.open_conv()
        self.propose()
        self.br.click("#conv-consult")
        self.set_text("Talk me through scene 2")
        self.br.click("#conv-send")
        self.br.wait("document.querySelector('[data-testid=cc-consult-propose]')")
        self.assertTrue(self.js("document.querySelector('#conv-mode-propose').checked"))
        self.assertEqual(self.posts("/scope-preview") + self.posts("/messages"), 0)

    # ----- CC2/CC6/CC7/CC10: one send, frozen words, success clears only the sent words
    def test_05_single_send_frozen_payload_and_success(self):
        self.open_conv()
        self.hold("POST", "/messages")
        self.set_text("What makes a good opening shot?")
        self.br.click("#conv-send")
        self.held(1)
        self.br.click("#conv-send")
        self.assertEqual(self.posts("/messages"), 1)
        self.assertTrue(self.js("document.querySelector('#conv-text').readOnly"))
        self.assertTrue(self.js("document.querySelector('[data-testid=bridge-export]').disabled"))  # CC11
        self.settle(0, "pass")
        self.br.wait(f"[...document.querySelectorAll('[data-testid=conv-messages] li')].length >= 1")
        self.assertEqual([m["text"] for m in self.server_user_msgs()], ["What makes a good opening shot?"])
        self.assertEqual(self.js("document.querySelector('#conv-text').value"), "")

    # ----- CC8: 429 is the only definitive "not stored"; text kept
    def test_06_cap_refusal_is_not_stored(self):
        self.open_conv()
        self.hold("POST", "/messages")
        self.set_text("A capped question")
        self.br.click("#conv-send")
        self.held(1)
        self.settle(0, "inject", 429, {"error": "the daily limit is reached; nothing was sent"})  # injected
        self.br.wait("document.querySelector('[data-testid=cc-not-stored]')")
        self.assertEqual(self.js("document.querySelector('#conv-text').value"), "A capped question")
        self.assertFalse(self.js("document.querySelector('#conv-send').disabled"))

    # ----- CC8/CC9: lost response after a real fixture commit -> unknown, read-only check, no retransmit
    def test_07_lost_response_unknown_then_check(self):
        self.open_conv()
        self.hold("POST", "/messages")
        self.set_text("Lost reply question")
        self.br.click("#conv-send")
        self.held(1)
        self.settle(0, "lose")  # the server really stores it; the page sees an injected network loss
        self.br.wait("document.querySelector('[data-testid=cc-unknown]')")
        self.assertEqual(self.js("document.querySelector('#conv-text').value"), "Lost reply question")
        self.assertTrue(self.js("document.querySelector('#conv-send').disabled"))
        self.assertTrue(self.js("document.querySelector('[data-testid=bridge-export]').disabled"))
        self.br.click("[data-testid=cc-check]")
        self.br.wait("document.querySelector('[data-testid=cc-check-result]')")
        self.assertEqual(self.js("document.querySelector('[data-testid=cc-check-result]').dataset.found"), "yes")
        self.assertEqual(self.posts("/messages"), 1)  # no implicit retransmit
        self.assertEqual(len(self.server_user_msgs()), 1)

    def test_08_unlock_needs_ack_and_never_sends(self):
        self.open_conv()
        self.hold("POST", "/messages")
        self.set_text("Server error question")
        self.br.click("#conv-send")
        self.held(1)
        self.settle(0, "inject", 500, {"error": "injected failure"})  # injected; outcome unknown by rule
        self.br.wait("document.querySelector('[data-testid=cc-unknown]')")
        self.assertTrue(self.js("document.querySelector('[data-testid=cc-unlock]').disabled"))
        self.br.click("[data-testid=cc-unlock-ack]")
        self.br.click("[data-testid=cc-unlock]")
        self.br.wait("document.querySelector('[data-testid=cc-unlocked]')")
        self.assertFalse(self.js("document.querySelector('#conv-text').readOnly"))
        self.assertEqual(self.posts("/messages"), 1)

    # ----- CC7: foreign / malformed success and failed check stay unknown
    def test_09_foreign_or_malformed_success_and_failed_check(self):
        self.open_conv()
        self.hold("POST", "/messages")
        self.set_text("Foreign reply question")
        self.br.click("#conv-send")
        self.held(1)
        self.settle(0, "inject", 201, {"id": "cv_0000000000000000", "brand_id": self.A, "messages": []})  # injected foreign
        self.br.wait("document.querySelector('[data-testid=cc-unknown]')")
        self.hold("GET", f"/conversations/{self.cid}")
        self.br.click("[data-testid=cc-check]")
        self.held(2)
        self.settle(1, "inject", 200, {"id": self.cid, "brand_id": self.A, "messages": "x"})  # injected malformed history
        self.br.wait("document.querySelector('[data-testid=cc-check-unreadable]')")
        self.br.click("[data-testid=cc-check]")
        self.held(3)
        self.settle(2, "inject", 503, {"error": "injected"})
        self.br.wait("document.querySelector('[data-testid=cc-check-failed]')")
        self.assertEqual(self.js("document.querySelector('#conv-text').value"), "Foreign reply question")

    # ----- CC1/CC10: a settlement after navigation never clears drafts or reroutes
    def test_10_detached_settlement_touches_nothing(self):
        self.open_conv()
        self.hold("POST", "/messages")
        self.set_text("Detached question")
        self.br.click("#conv-send")
        self.held(1)
        self.js(f"location.hash = '#/partner?brand={self.A}&project={self.pA}'")  # another view owns the page
        self.br.wait("document.querySelector('#conv-new-project') && !document.querySelector('[data-testid=conv-messages]')")
        hash_before = self.js("location.hash")
        self.settle(0, "pass")
        self.br.wait(f"window.__cc.sent.length >= 1 && location.hash === {json.dumps(hash_before)}")
        self.assertEqual(self.js("location.hash"), hash_before)
        self.assertIsNone(self.js("document.querySelector('[data-testid=conv-messages]')"))
