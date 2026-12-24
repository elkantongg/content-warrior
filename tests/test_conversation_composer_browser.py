"""CW-PARALLEL-CONVERSATION-COMPOSER-01/-02 (docs/CONVERSATION_COMPOSER_ACCEPTANCE.md CC1-CC12, amendment 1 CC4a/CC7a/
CC9a/CC11a/CC12a/CC13) in headless Chrome.

Cases 1-20 come from PR 76 (commit 74331c56), where they were never executed; cases 21-28 were added for task #162
(criteria T1-T6). Workspaces are FICTIONAL; replies come from the TEST FIXTURE runtime.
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
  window.__cc = { rules: [], q: [], sent: [], done: 0 };
  window.fetch = (u, o) => { const m = (o && o.method) || 'GET', p = String(u);
    window.__cc.sent.push({ m, p, body: o && o.body ? JSON.parse(o.body) : null });
    if (!window.__cc.rules.some(r => r.m === m && p.includes(r.p))) return real(u, o);
    return new Promise((res, rej) => window.__cc.q.push({ m, p, settle: (how, st, body) => {
      if (how === 'inject') return res(new Response(JSON.stringify(body), { status: st, headers: { 'Content-Type': 'application/json' } }));
      real(u, o).then(r => { window.__cc.done++; return how === 'lose' ? rej(new TypeError('injected: response lost after the real request')) : res(r); },
        e => { window.__cc.done++; rej(e); }); } })); }; })()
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
        cls.B = c.call("POST", "/api/brands", {**HALDEN, "name": "Second workspace (fictional)"})[1]["id"]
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
        self.js("window.__cc.rules = []; window.__cc.q = []; window.__cc.sent = []; window.__cc.done = 0")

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

    # ===== CW-PARALLEL-CONVERSATION-COMPOSER-02 (amendment 1). Authored, NOT executed.
    def real_conv(self):  # server fact via the API (not page state)
        st, conv = self.c.call("GET", f"/api/brands/{self.A}/conversations/{self.cid}")
        self.assertEqual(st, 200)
        return conv

    def user_row(self, words, **kw):  # a FORGED row, used only inside injected responses
        row = {"id": "ms_" + "a" * 16, "conversation_id": self.cid, "brand_id": self.A, "role": "user", "assistance": "discuss",
               "task": None, "text": words, "status": "stored", "grounding": {}}
        row.update(kw)
        return row

    def unknown_then_unlock(self):
        self.br.wait("document.querySelector('[data-testid=cc-unknown]')")
        self.br.click("[data-testid=cc-unlock-ack]")
        self.br.click("[data-testid=cc-unlock]")
        self.br.wait("document.querySelector('[data-testid=cc-unlocked]')")

    # ----- CC13: leading/trailing whitespace is stripped by the server (Python str.strip); a real stored turn is still found
    def test_11_whitespace_normalised_success(self):
        self.open_conv()
        self.set_text("  Padded opening question \n")
        self.br.click("#conv-send")
        self.br.wait("document.querySelector('#conv-text') && document.querySelector('#conv-text').value === ''")
        self.assertIsNone(self.js("document.querySelector('[data-testid=cc-unknown]')"))
        self.assertEqual([m["text"] for m in self.server_user_msgs()], ["Padded opening question"])  # server fact
        sent = self.js("window.__cc.sent.filter(x => x.m === 'POST' && x.p.includes('/messages'))[0].body.text")
        self.assertEqual(sent, "  Padded opening question \n")  # the raw draft was sent unchanged

    # ----- CC7a: a real stored row (real readback) versus a not_sent row (INJECTED: status altered in a real readback)
    def test_12_stored_vs_not_sent_readback(self):
        self.open_conv()
        self.hold("POST", "/messages")
        self.set_text("Status question")
        self.br.click("#conv-send")
        self.held(1)
        self.settle(0, "lose")  # real commit, injected loss
        self.br.wait("document.querySelector('[data-testid=cc-unknown]')")
        self.br.click("[data-testid=cc-check]")
        self.br.wait("document.querySelector('[data-testid=cc-check-result]')")
        self.assertEqual(self.js("document.querySelector('[data-testid=cc-check-result]').dataset.status"), "stored")
        real = self.real_conv()
        self.assertEqual([m["status"] for m in real["messages"] if m["role"] == "user"], ["stored"])  # server fact
        for m in real["messages"]:
            if m["role"] == "user":
                m["status"] = "not_sent"  # INJECTED alteration; no real not_sent runtime is used here
        self.hold("GET", f"/conversations/{self.cid}")
        self.br.click("[data-testid=cc-check]")
        self.held(2)
        self.settle(1, "inject", 200, real)
        self.br.wait("document.querySelector('[data-testid=cc-check-result]') && "
                     "document.querySelector('[data-testid=cc-check-result]').dataset.status === 'not_sent'")
        self.assertIn("not sent for an AI reply", self.js("document.querySelector('[data-testid=cc-check-result]').textContent"))
        self.assertEqual(self.posts("/messages"), 1)

    # ----- CC7a: mismatched, duplicate, cross-scope or contradictory rows stay unknown (all INJECTED success bodies)
    def test_13_mismatched_rows_stay_unknown(self):
        words = "Row check question"
        variants = [
            ("duplicate match", lambda b: b["messages"].extend([self.user_row(words), self.user_row(words, id="ms_" + "b" * 16)])),
            ("duplicate id", lambda b: b["messages"].extend([self.user_row(words), self.user_row("other", role="assistant")])),
            ("other conversation", lambda b: b["messages"].append(self.user_row(words, conversation_id="cv_" + "0" * 16))),
            ("task on discuss", lambda b: b["messages"].append(self.user_row(words, task="script"))),
            ("consult flag", lambda b: b["messages"].append(self.user_row(words, grounding={"consult_only": True}))),
            ("invalid status", lambda b: b["messages"].append(self.user_row(words, status="ok"))),
            ("bad id", lambda b: b["messages"].append(self.user_row(words, id="ms_bad"))),
            ("no project", lambda b: (b["messages"].append(self.user_row(words)), b.update(project_id=None))),
        ]
        for label, forge in variants:
            with self.subTest(label):
                self.open_conv()
                body = self.real_conv()
                forge(body)
                self.hold("POST", "/messages")
                self.set_text(words)
                self.br.click("#conv-send")
                self.held(1)
                self.settle(0, "inject", 201, body)
                self.br.wait("document.querySelector('[data-testid=cc-unknown]')")
                self.assertEqual(self.js("document.querySelector('#conv-text').value"), words)
        self.open_conv()  # positive control: one valid forged row (INJECTED) is accepted as a matching record
        body = self.real_conv()
        body["messages"].append(self.user_row(words))
        self.hold("POST", "/messages")
        self.set_text(words)
        self.br.click("#conv-send")
        self.held(1)
        self.settle(0, "inject", 201, body)
        self.br.wait("document.querySelector('#conv-text') && document.querySelector('#conv-text').value === ''")

    # ----- CC4a: contradictory or task-invalid readings never offer confirm or widen (INJECTED previews)
    def test_14_contradictory_previews_unreadable(self):
        ok_target = {"section": "scenes", "id": "sc_cc000002", "fields": ["duration_s"]}
        good = {"scope": {"targets": [ok_target]}, "description": "scene 2: duration", "ambiguous": [], "narrowing": True, "mentions": ["scene 2"]}
        bad = [
            {**good, "narrowing": False},
            {**good, "scope": None, "description": "", "ambiguous": ["x"], "narrowing": False},
            {**good, "ambiguous": ["also unclear"]},
            {**good, "description": " "},
            {**good, "scope": {"targets": [{"section": "cards", "id": "sb_cc000001", "fields": ["caption"]}]}},  # outside 'script'
            {**good, "scope": {"targets": [{**ok_target, "id": "SC-2"}]}},
            {**good, "scope": {"targets": [{**ok_target, "fields": ["duration_s", "duration_s"]}]}},
            {**good, "scope": {"targets": [ok_target, ok_target]}},
            {**good, "scope": {"targets": []}},
            {**good, "scope": [ok_target]},
            {**good, "extra": 1},
            {k: v for k, v in good.items() if k != "mentions"},
            {**good, "scope": None, "description": "", "ambiguous": [""]},
        ]
        self.open_conv()
        self.propose("script")
        self.hold("POST", "/scope-preview")
        for i, pv in enumerate(bad):
            with self.subTest(i):
                self.js("window.__cc.q = []")
                self.set_text("Only change scene 2's duration to 4 seconds")
                self.br.click("#conv-send")
                self.held(1)
                self.settle(0, "inject", 200, pv)
                self.br.wait("document.querySelector('[data-testid=cc-preview-unreadable]')")
                self.assertIsNone(self.js("document.querySelector('[data-testid=scope-send]')"))
                self.assertIsNone(self.js("document.querySelector('[data-testid=scope-send-unscoped]')"))
        self.assertEqual(self.posts("/messages"), 0)

    # ----- CC4/CC4a positive: a real narrow reading confirmed sends exactly that scope once
    def test_15_real_narrow_confirmation(self):
        self.open_conv()
        self.propose("script")
        self.set_text("Only change scene 2's duration to 4 seconds")
        self.br.click("#conv-send")
        self.br.wait("document.querySelector('[data-testid=scope-send]')")
        self.br.click("[data-testid=scope-send]")
        self.br.wait("window.__cc.sent.some(x => x.m === 'POST' && x.p.includes('/messages'))")
        body = self.js("window.__cc.sent.filter(x => x.m === 'POST' && x.p.includes('/messages'))[0].body")
        self.assertEqual(body["scope"], {"targets": [{"section": "scenes", "id": "sc_cc000002", "fields": ["duration_s"]}]})
        self.assertNotIn("widen", body)
        self.br.wait("!document.querySelector('[data-testid=cc-sending]')")
        self.assertEqual(self.posts("/messages"), 1)
        rows = self.server_user_msgs()  # server fact; the reply / proposal outcome is not asserted here
        self.assertEqual([(m["assistance"], m["task"]) for m in rows], [("propose", "script")])

    # ----- widening keeps the explicit acknowledgement for the exact current snapshot
    def test_16_acknowledged_widen(self):
        self.open_conv()
        self.propose("script")
        self.set_text("Only make it punchier")
        self.br.click("#conv-send")
        self.br.wait("document.querySelector('[data-testid=scope-ambiguous]')")
        self.assertTrue(self.js("document.querySelector('[data-testid=scope-send-unscoped]').disabled"))
        self.js("document.querySelector('[data-testid=scope-send-unscoped]').click()")
        self.assertEqual(self.posts("/messages"), 0)
        self.br.click("[data-testid=scope-widen-ack]")
        self.br.click("[data-testid=scope-send-unscoped]")
        self.br.wait("window.__cc.sent.some(x => x.m === 'POST' && x.p.includes('/messages'))")
        body = self.js("window.__cc.sent.filter(x => x.m === 'POST' && x.p.includes('/messages'))[0].body")
        self.assertEqual(body.get("widen"), {"confirmed": True})
        self.assertNotIn("scope", body)
        self.assertEqual(self.posts("/messages"), 1)

    # ----- CC3: a kept confirm control after a mode or consultation change posts nothing
    def test_17_stale_confirm_after_mode_and_consult_change(self):
        for change in ("document.querySelector('#conv-mode-discuss').click()", "document.querySelector('#conv-consult').click()"):
            with self.subTest(change):
                self.open_conv()
                self.propose("script")
                self.set_text("Only change scene 2's duration to 4 seconds")
                self.br.click("#conv-send")
                self.br.wait("document.querySelector('[data-testid=scope-send]')")
                self.js("window.__old = document.querySelector('[data-testid=scope-send]')")
                self.js(change)
                self.br.wait("document.querySelector('[data-testid=cc-superseded]')")
                self.js("window.__old.click()")
                self.assertEqual(self.posts("/messages"), 0)
                self.assertEqual(self.server_user_msgs(), [])

    # ----- CC9a: unlock / check / show controls of an earlier attempt or read change nothing
    def test_18_stale_unknown_controls(self):
        self.open_conv()
        self.hold("POST", "/messages")
        self.set_text("Attempt question")
        self.br.click("#conv-send")
        self.held(1)
        self.settle(0, "inject", 500, {"error": "injected failure 1"})
        self.br.wait("document.querySelector('[data-testid=cc-unknown]')")
        self.js("window.__a1 = { ack: document.querySelector('[data-testid=cc-unlock-ack]'), unlock: document.querySelector('[data-testid=cc-unlock]'),"
                " check: document.querySelector('[data-testid=cc-check]') }")
        self.unknown_then_unlock()
        self.br.click("#conv-send")  # attempt 2 (explicit, after acknowledgement)
        self.held(2)
        self.settle(1, "inject", 500, {"error": "injected failure 2"})
        self.br.wait("document.querySelector('[data-testid=cc-unknown]') && document.querySelector('[data-testid=cc-unknown]').dataset.attempt === '2'")
        self.js("window.__a1.ack.checked = true; window.__a1.ack.dispatchEvent(new Event('change')); window.__a1.unlock.click(); window.__a1.check.click()")
        self.assertTrue(self.js("document.querySelector('#conv-text').readOnly"))  # attempt 2 still unknown
        self.assertIsNone(self.js("document.querySelector('[data-testid=cc-unlocked]')"))
        self.assertEqual(self.posts("/messages"), 2)
        # show from an older read: a real committed attempt, then a second (held) read
        self.open_conv()
        self.hold("POST", "/messages")
        self.set_text("Show question")
        self.br.click("#conv-send")
        self.held(1)
        self.settle(0, "lose")
        self.br.wait("document.querySelector('[data-testid=cc-unknown]')")
        self.br.click("[data-testid=cc-check]")
        self.br.wait("document.querySelector('[data-testid=cc-show]')")
        self.js("window.__show1 = document.querySelector('[data-testid=cc-show]')")
        self.hold("GET", f"/conversations/{self.cid}")
        self.br.click("[data-testid=cc-check]")
        self.held(2)
        h0 = self.js("location.hash")
        self.js("window.__show1.click()")  # during the newer read
        self.settle(1, "pass")
        self.br.wait("document.querySelector('[data-testid=cc-show]') && document.querySelector('[data-testid=cc-show]') !== window.__show1")
        self.js("window.__show1.click()")  # after the newer read
        self.assertEqual(self.js("location.hash"), h0)
        self.assertEqual(self.js("document.querySelector('#conv-text').value"), "Show question")

    # ----- CC1/CC10: a late settlement after a real route change waits for the actual request and keeps the draft
    def test_19_late_settlement_after_route_change_keeps_draft(self):
        self.open_conv()
        cid = self.cid
        self.hold("POST", "/messages")
        self.set_text("Late question")
        self.br.click("#conv-send")
        self.held(1)
        self.js(f"location.hash = '#/partner?brand={self.A}'")
        self.br.wait_route(f"#/partner?brand={self.A}")
        h0 = self.js("location.hash")
        self.settle(0, "pass")
        self.br.wait("window.__cc.done >= 1")  # the actual request resolved (the server really stored it)
        self.br.wait("(window.__t1 = window.__t1 || Date.now()) && Date.now() - window.__t1 > 500")  # let the detached settlement run
        self.assertEqual(self.js("location.hash"), h0)
        self.assertEqual(self.js(f"state.drafts[{json.dumps(cid)}]"), "Late question")  # in-memory draft untouched
        self.assertEqual([m["text"] for m in self.server_user_msgs()], ["Late question"])  # server fact

    # ----- CC11a/CC12a: one-way local interlock; no misleading "nothing has been saved" guard while sending or unknown
    def test_20_bridge_interlock_and_leave_honesty(self):
        self.open_conv()
        self.set_text("Guard question")
        self.assertTrue(self.js("isDirty()"))  # unsent words before a send are still guarded
        self.hold("POST", "/messages")
        self.br.click("#conv-send")
        self.held(1)
        self.assertTrue(self.js("document.querySelector('[data-testid=bridge-export]').disabled"))
        self.assertIn("does not cancel", self.js("document.querySelector('[data-testid=cc-sending]').textContent"))
        self.assertFalse(self.js("isDirty()"))  # CC12a: not registered while sending
        self.settle(0, "inject", 500, {"error": "injected"})
        self.br.wait("document.querySelector('[data-testid=cc-leave-note]')")
        self.assertFalse(self.js("isDirty()"))
        self.assertTrue(self.js("document.querySelector('[data-testid=bridge-export]').disabled"))
        self.unknown_then_unlock()
        self.assertFalse(self.js("document.querySelector('[data-testid=bridge-export]').disabled"))
        self.assertTrue(self.js("isDirty()"))

    # ===== Task #162 (criteria T1-T6). The real page; holds and losses are injected by the fetch wrapper above.
    def away(self, hash_="#/projects"):
        self.js(f"location.hash = {json.dumps(hash_)}")
        self.br.wait_route(hash_)
        self.br.wait("!document.querySelector('#conv-text')")

    def back(self, cid):
        h = f"#/partner?brand={self.A}&project={self.pA}&conv={cid}"
        self.js(f"location.hash = {json.dumps(h)}")
        self.br.wait_route(h)
        self.br.wait(f"document.querySelector('[data-testid=conv-messages][data-conv={cid}]')")

    def words(self):
        return self.js("document.querySelector('#conv-text').value")

    def off(self, sel):
        return self.js(f"document.querySelector({json.dumps(sel)}).disabled")

    def send_held(self, words):
        self.open_conv()
        self.hold("POST", "/messages")
        self.set_text(words)
        self.br.click("#conv-send")
        self.held(1)

    def released(self):
        self.br.wait("window.__cc.done >= 1")
        self.br.pump(0.5)

    # T1: a real server refusal (a control character in the words; nothing injected)
    def test_21_failed_send_keeps_the_typed_message(self):
        self.open_conv()
        words = "Refused \u0001 question (fictional)"
        self.js(f"(() => {{ const t = document.querySelector('#conv-text'); t.value = {json.dumps(words)}; t.dispatchEvent(new Event('input')); }})()")
        self.br.click("#conv-send")
        self.br.wait("document.querySelector('[data-testid=cc-unknown]')")
        self.assertEqual(self.words(), words)
        self.assertEqual(self.server_user_msgs(), [])  # server fact
        cid = self.cid
        self.away()
        self.back(cid)
        self.assertEqual(self.words(), words)

    # T2/T6: the answer is lost while the founder is elsewhere
    def test_22_answer_lost_while_away_is_uncertain_on_return(self):
        self.send_held("Lost while away")
        cid = self.cid
        self.away()
        self.settle(0, "lose")
        self.released()
        self.assertIsNone(self.js("document.querySelector('[data-testid=cc-unknown]')"))  # T3
        self.back(cid)
        self.br.wait("document.querySelector('[data-testid=cc-unknown]')")
        self.assertEqual(self.words(), "Lost while away")
        self.assertTrue(self.off("#conv-send"))
        self.assertTrue(self.off("[data-testid=bridge-export]"))
        self.br.click("#conv-send")
        self.assertEqual(self.posts("/messages"), 1)
        self.assertEqual(len(self.server_user_msgs()), 1)

    # T2/T3: a workspace switch empties the app's drafts and discards the reply
    def test_23_workspace_switch_during_send(self):
        self.send_held("Sent before switching workspace")
        cid = self.cid
        self.js(f"switchWorkspace({json.dumps(self.B)}, '#/brands')")
        self.br.wait_route("#/brands")
        before = self.js("document.querySelector('#main').textContent")
        self.settle(0, "pass")
        self.released()
        self.assertEqual(self.js("location.hash"), "#/brands")
        self.assertEqual(self.js("document.querySelector('#main').textContent"), before)
        self.assertEqual(self.js("JSON.stringify(state.drafts)"), "{}")
        self.back(cid)
        self.br.wait("document.querySelector('[data-testid=cc-unknown]')")
        self.assertEqual(self.words(), "Sent before switching workspace")
        self.assertTrue(self.off("#conv-send"))
        self.assertEqual(self.posts("/messages"), 1)

    # T6: a redraw of the same conversation while the send is in flight
    def test_24_redraw_in_flight_offers_no_second_send(self):
        self.send_held("Redrawn while sending")
        self.js("window.__t = document.querySelector('#conv-text'); route(); true")
        self.br.wait("document.querySelector('#conv-text') && document.querySelector('#conv-text') !== window.__t")
        self.br.wait("document.querySelector('[data-testid=cc-sending]')")
        self.assertEqual(self.words(), "Redrawn while sending")
        self.assertTrue(self.off("#conv-send"))
        self.assertTrue(self.off("[data-testid=bridge-export]"))
        self.br.click("#conv-send")
        self.assertEqual(self.posts("/messages"), 1)
        self.settle(0, "pass")
        self.br.wait("document.querySelector('#conv-text') && document.querySelector('#conv-text').value === ''"
                     " && !document.querySelector('#conv-send').disabled")
        self.assertFalse(self.off("[data-testid=bridge-export]"))
        self.assertEqual(len(self.server_user_msgs()), 1)

    # T3: stored while away: nothing changes then; on return the sent words are not offered again
    def test_25_stored_while_away_is_not_offered_again(self):
        self.send_held("Stored while away")
        cid = self.cid
        self.away()
        self.settle(0, "pass")
        self.released()
        self.assertEqual(self.js("location.hash"), "#/projects")
        self.assertEqual(self.js(f"state.drafts[{json.dumps(cid)}]"), "Stored while away")
        self.back(cid)
        self.br.wait("document.querySelector('[data-testid=cc-stored-earlier]')")
        self.assertEqual(self.words(), "")
        self.assertFalse(self.off("#conv-send"))

    def test_26_refused_while_away_is_said_on_return(self):
        self.send_held("Capped while away")
        cid = self.cid
        self.away()
        self.settle(0, "inject", 429, {"error": "the daily limit is reached; nothing was sent"})  # injected
        self.br.pump(0.5)
        self.back(cid)
        self.br.wait("document.querySelector('[data-testid=cc-not-stored]')")
        self.assertEqual(self.words(), "Capped while away")
        self.assertFalse(self.off("#conv-send"))
        self.assertFalse(self.off("[data-testid=bridge-export]"))

    # T3: another conversation on screen is not touched and can send its own words
    def test_27_late_answer_leaves_another_conversation_alone(self):
        self.send_held("First conversation words")
        first = self.cid
        self.br.click("#conv-new-project")
        self.br.wait(f"document.querySelector('[data-testid=conv-messages]') && document.querySelector('[data-testid=conv-messages]').dataset.conv !== {json.dumps(first)}")
        second = self.js("document.querySelector('[data-testid=conv-messages]').dataset.conv")
        self.set_text("Second conversation words")
        self.js("window.__t = document.querySelector('#conv-text')")
        h0 = self.js("location.hash")
        self.settle(0, "lose")
        self.released()
        self.assertTrue(self.js("document.querySelector('#conv-text') === window.__t"))
        self.assertEqual(self.words(), "Second conversation words")
        self.assertEqual(self.js("location.hash"), h0)
        self.assertEqual(self.js(f"state.drafts[{json.dumps(second)}]"), "Second conversation words")
        self.assertIsNone(self.js("document.querySelector('[data-testid=cc-unknown]')"))
        self.assertFalse(self.off("#conv-send"))

    # T5: the kept bridge box still redraws the thread after the page has been drawn again
    def test_28_bridge_show_works_after_a_redraw(self):
        self.open_conv()
        self.js("window.__t = document.querySelector('#conv-text'); route(); true")
        self.br.wait("document.querySelector('#conv-text') && document.querySelector('#conv-text') !== window.__t")
        self.set_text("Bridge words (fictional)")
        self.br.click("[data-testid=bridge-export]")
        self.br.wait("document.querySelector('[data-testid=bridge-refresh]')")
        self.br.click("[data-testid=bridge-refresh]")
        self.br.wait("[...document.querySelectorAll('li[data-role=user]')].some(x => x.textContent.includes('Bridge words'))")

    # T5/T6: ending a direct send does not lift the bridge's own lock after an uncertain export
    def test_29_bridge_lock_survives_a_direct_send(self):
        self.open_conv()
        self.hold("POST", "/bridge")
        self.set_text("Uncertain export (fictional)")
        self.br.click("[data-testid=bridge-export]")
        self.held(1)
        self.settle(0, "lose")
        self.br.wait("document.querySelector('[data-testid=bridge-export-unknown]')")
        self.hold("POST", "/messages")
        self.br.click("#conv-send")
        self.held(2)
        self.settle(1, "inject", 429, {"error": "the daily limit is reached; nothing was sent"})  # injected
        self.br.wait("document.querySelector('[data-testid=cc-not-stored]')")
        self.assertTrue(self.off("[data-testid=bridge-export]"))


if __name__ == "__main__":
    unittest.main()
