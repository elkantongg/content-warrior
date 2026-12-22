"""CW-PARALLEL-AGENCY-ROUTING-CONTINUITY-01 RC5 (docs/AGENCY_ROUTING_CONTINUITY_ACCEPTANCE.md): routing panel ownership,
choices, single-flight create, refusal vs unknown, same-key retry, abandon and current-owner success, in headless Chrome
(tests/cdp.py). Real server with the TEST FIXTURE runtime; fictional data; no model is called.

Controlled responses: an in-page fetch wrapper HOLDS matching requests. A held request is then released in one of these ways,
and each test states which: `forward` (sent to the real server; its real answer is used — a server fact), `forward_lose`
(sent to the real server, which commits; the browser is told the connection was lost — injected loss after a real commit),
`lose` (never sent; injected loss), `fake` (never sent; an injected response), `forward_fake` (sent and committed for real; an
injected response replaces the real one). Injected outcomes are never presented as server behaviour.

AUTHORED ONLY. Not executed, not syntax-checked (source-only packages -01 and -02; see the acceptance document).
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import CHROME  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402
from test_w4c import W4cBase  # noqa: E402

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402

HOLD = r"""
(() => {
  if (window.__cw) return;
  const real = window.fetch.bind(window);
  const W = window.__cw = { rules: [], held: [] };
  const reply = (status, obj) => new Response(JSON.stringify(obj), { status, headers: { "Content-Type": "application/json" } });
  window.fetch = (url, opts) => {
    const m = (opts && opts.method) || "GET";
    if (W.rules.some(r => r.method === m && String(url).includes(r.path) && !String(url).includes(r.path + "/")))
      return new Promise((res, rej) => W.held.push({ url: String(url), method: m, body: opts && opts.body, res, rej, send: () => real(url, opts) }));
    return real(url, opts);
  };
  W.forward = i => { const x = W.held[i]; x.send().then(x.res, x.rej); };
  W.forward_lose = i => { const x = W.held[i]; x.send().then(() => x.rej(new TypeError("connection lost (injected)"))); };
  W.lose = i => W.held[i].rej(new TypeError("connection lost (injected)"));
  W.fake = (i, status, obj) => W.held[i].res(reply(status, obj));
  W.forward_fake = (i, status, obj) => { const x = W.held[i]; x.send().then(() => x.res(reply(status, obj))); };
})();
"""


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class AgencyRoutingContinuity(W4cBase, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.br = Browser(width=1400, height=1000)

    @classmethod
    def tearDownClass(cls):
        cls.br.close()
        super().tearDownClass()

    # ----- helpers
    def js(self, expr):
        return self.br.eval(expr)

    def go(self, h):
        br = self.br
        br.navigate(new_link(self.tmp / "data"))
        br.wait("document.querySelector('#nav a') && document.body.dataset.workspace")
        if self.js("document.body.dataset.workspace") != self.A:
            self.js(f"switchWorkspace({json.dumps(self.A)}, '#/brands')")
            br.wait_route("#/brands")
        self.js(f"location.hash = {json.dumps(h)}")
        br.wait_route(h)
        self.js(HOLD)

    def hold(self, method, suffix):
        self.js(f"__cw.rules.push({{ method: {json.dumps(method)}, path: {json.dumps(suffix)} }})")

    def held(self):
        return self.js("__cw.held.length")

    def body(self, i):
        return json.loads(self.js(f"__cw.held[{i}].body"))

    def wait_held(self, n):
        self.br.wait(f"__cw.held.length === {n}")

    def overview(self, text):
        p, _ = self.project("Routing continuity (fictional)")
        self.go(f"#/overview?brand={self.A}&project={p}")
        self.br.wait("document.querySelector('#wr-text')")
        self.type_words(text)
        return p

    def type_words(self, text):
        self.js(f"(t => {{ t.value = {json.dumps(text)}; t.dispatchEvent(new Event('input')); }})(document.querySelector('#wr-text'))")

    def conversation_entry(self, text):
        p, _ = self.project("Routing continuity chat (fictional)")
        cid = self.conversation(p)
        mid, _ = self.say(cid, text)
        self.go(f"#/partner?brand={self.A}&project={p}&conv={cid}")
        btn = f"[data-testid=route-btn][data-message='{mid}']"
        self.br.wait(f"document.querySelector({json.dumps(btn)})")
        return p, cid, mid, btn

    def ready_overview(self, text="Write the script and storyboard it"):
        p = self.overview(text)
        self.br.click("[data-testid=wr-suggest]")
        self.br.wait("document.querySelector('[data-testid=route-panel][data-route-state=ready]')")
        return p

    def state(self):
        return self.js("(document.querySelector('[data-testid=route-panel]') || {dataset: {}}).dataset.routeState || null")

    def requests(self, p):
        con = self.db()
        n = con.execute("SELECT count(*) FROM work_requests WHERE project_id=?", (p,)).fetchone()[0]
        con.close()
        return n

    # ----- RC1/RC2/RC4: conversation entry, success under current ownership
    def test_rc1_conversation_success_current_owner(self):
        p, cid, mid, btn = self.conversation_entry("Write the script, storyboard it and edit the final cut")
        self.hold("POST", "/agency/suggest")
        self.br.click(btn)
        self.wait_held(1)
        self.assertEqual(self.body(0)["message_id"], mid)
        self.js("__cw.forward(0)")
        self.br.wait("document.querySelector('[data-testid=route-panel][data-route-state=ready]')")
        ticks = self.js("[...document.querySelectorAll('[data-testid=route-suggested] input[data-resp]')].every(i => i.checked)")
        self.assertTrue(ticks)
        self.assertFalse(self.js("[...document.querySelectorAll('[data-testid=route-upstream] input, [data-testid=route-others] input')].some(i => i.checked)"))
        self.br.click("[data-testid=route-suggested] input[data-resp=editing]")
        self.hold("POST", "/agency/requests")
        self.br.click("[data-testid=route-create]")
        self.wait_held(2)
        sent = self.body(1)
        self.assertEqual(sorted(sent["responsibilities"]), ["script", "storyboard"])
        self.assertNotIn("reply_message_id", sent)
        self.js("__cw.forward(1)")  # server fact
        self.br.wait("document.querySelectorAll('[data-testid=msg-routed] a[data-task]').length === 2")
        self.assertEqual(self.requests(p), 1)

    # ----- RC1: superseded suggestion and route switch never render
    def test_rc1_stale_replace_and_route_switch(self):
        p = self.overview("Write the script")
        self.hold("POST", "/agency/suggest")
        self.br.click("[data-testid=wr-suggest]")
        self.type_words("Storyboard it")
        self.br.click("[data-testid=wr-suggest]")
        self.wait_held(2)
        self.js("__cw.forward(1)")
        self.br.wait("document.querySelector('[data-testid=route-panel][data-route-state=ready]')")
        self.js("__cw.forward(0)")  # the older answer arrives last
        self.br.wait("!document.querySelector('[data-testid=route-panel][data-route-state=reading]')")
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=route-panel]').length"), 1)
        self.assertEqual(self.js("[...document.querySelectorAll('[data-testid=route-suggested] input[data-resp]')].map(i => i.value).join(',')"),
                         "storyboard")
        # a route switch while a suggestion is pending: the answer never renders on the new page
        self.br.click("[data-testid=wr-suggest]")
        self.wait_held(3)
        self.js("location.hash = '#/brands'")
        self.br.wait_route("#/brands")
        self.js("__cw.forward(2)")
        self.br.wait("__cw.held.length === 3")
        self.assertIsNone(self.js("document.querySelector('[data-testid=route-panel]')"))
        self.assertEqual(self.requests(p), 0)

    # ----- RC1: invalid or foreign suggestions are refused explicitly (injected responses)
    def test_rc1_invalid_suggestion(self):
        self.overview("Write the script")
        self.hold("POST", "/agency/suggest")
        cases = [{}, {"text": "Something else", "conversation_id": None, "message_id": None, "suggested": [], "upstream": [],
                      "choosable": [], "existing_active_tasks": {}, "basis": "x"},
                 {"text": "Write the script", "conversation_id": None, "message_id": None, "suggested": [], "upstream": [],
                  "choosable": [{"key": "final_approval", "label": "Final approval"}], "existing_active_tasks": {}, "basis": "x"}]
        for i, c in enumerate(cases):
            self.br.click("[data-testid=wr-suggest]")
            self.wait_held(i + 1)
            self.js(f"__cw.fake({i}, 200, {json.dumps(c)})")
            self.br.wait("document.querySelector('[data-testid=route-invalid]')")
            self.assertIsNone(self.js("document.querySelector('[data-testid=route-create]')"))
            self.assertEqual(self.state(), "failed")
        # a failed read keeps the founder's words and is closable
        self.br.click("[data-testid=wr-suggest]")
        self.wait_held(len(cases) + 1)
        self.js(f"__cw.fake({len(cases)}, 500, {{error: 'internal error'}})")
        self.br.wait("document.querySelector('[data-testid=route-read-failed]')")
        self.assertEqual(self.js("document.querySelector('#wr-text').value"), "Write the script")
        self.br.click("[data-testid=route-close]")
        self.assertIsNone(self.js("document.querySelector('[data-testid=route-panel]')"))

    # ----- RC1: an edit of the words invalidates a resolved panel; a stale Create does nothing
    def test_rc1_text_edit_invalidates(self):
        p = self.ready_overview()
        self.js("window.__oldCreate = document.querySelector('[data-testid=route-create]')")
        self.type_words("Something different")
        self.br.wait("document.querySelector('[data-testid=route-stale]')")
        self.assertIsNone(self.js("document.querySelector('[data-testid=route-create]')"))
        self.hold("POST", "/agency/requests")
        self.js("__oldCreate.click()")  # the detached button of the invalidated panel
        self.assertEqual(self.held(), 0)
        self.assertEqual(self.requests(p), 0)

    # ----- RC2: exactly the founder's ticks are sent; skip stays unticked unless chosen
    def test_rc2_selected_vs_unselected_sent(self):
        self.ready_overview("Write the script, storyboard it and edit the final cut")
        self.br.click("[data-testid=route-suggested] input[data-resp=editing]")
        others = self.js("[...document.querySelectorAll('[data-testid=route-others] input[data-resp]')].map(i => i.value)")
        if others:
            self.js(f"document.querySelector(\"[data-testid=route-others] input[data-resp='{others[0]}']\").click()")
        self.hold("POST", "/agency/requests")
        self.br.click("[data-testid=route-create]")
        self.wait_held(1)
        sent = self.body(0)
        want = sorted(["script", "storyboard"] + (others[:1] if others else []))
        self.assertEqual(sorted(sent["responsibilities"]), want)
        self.assertEqual(sent["skip_upstream"], [])
        self.assertTrue(sent["request_key"].startswith("rk-"))
        self.assertNotIn("final_approval", sent["responsibilities"])
        self.js("__cw.forward(0)")

    # ----- RC3: one request in flight; choices, Create and Cancel locked
    def test_rc3_duplicate_create_single_flight(self):
        p = self.ready_overview()
        self.hold("POST", "/agency/requests")
        for _ in range(3):
            self.js("document.querySelector('[data-testid=route-create]').click()")
        self.wait_held(1)
        self.assertEqual(self.held(), 1)
        self.assertEqual(self.state(), "creating")
        self.assertTrue(self.js("[...document.querySelectorAll('[data-testid=route-panel] input[data-resp]')].every(i => i.disabled)"))
        self.assertTrue(self.js("document.querySelector('[data-testid=route-cancel]').disabled"))
        self.js("document.querySelector('[data-testid=route-cancel]').click()")
        self.assertIsNotNone(self.js("document.querySelector('[data-testid=route-panel]')"))
        self.js("__cw.forward(0)")  # server fact
        self.br.wait("document.querySelector('[data-testid=ov-agency] li[data-wr]')")
        self.assertEqual(self.requests(p), 1)

    # ----- RC3: a real 409 (duplicate active routing) is a definitive refusal; the next attempt uses a fresh key
    def test_rc3_definitive_refusal(self):
        p = self.ready_overview("Write the script")
        r = self.call("POST", self.ab(p) + "/requests", {"text": "Write the script", "responsibilities": ["script"]})
        self.assertEqual(r[0], 201)
        self.hold("POST", "/agency/requests")
        self.br.click("[data-testid=route-create]")
        self.wait_held(1)
        first = self.body(0)
        self.js("__cw.forward(0)")  # server fact: 409 already routed and still active
        self.br.wait("document.querySelector('[data-testid=route-refused]')")
        self.assertEqual(self.state(), "refused")
        self.assertFalse(self.js("document.querySelector('[data-testid=route-create]').disabled"))
        self.assertFalse(self.js("[...document.querySelectorAll('[data-testid=route-panel] input[data-resp]')].some(i => i.disabled)"))
        self.assertEqual(self.requests(p), 1)
        self.br.click("[data-testid=route-create]")
        self.wait_held(2)
        self.assertNotEqual(self.body(1)["request_key"], first["request_key"])
        self.js("__cw.lose(1)")

    # ----- RC3: a lost answer after a real commit is UNKNOWN; explicit retry sends the identical body and replays
    def test_rc3_lost_response_same_key_retry(self):
        p = self.ready_overview()
        self.hold("POST", "/agency/requests")
        self.br.click("[data-testid=route-create]")
        self.wait_held(1)
        self.js("__cw.forward_lose(0)")  # committed for real; the loss is injected
        self.br.wait("document.querySelector('[data-testid=route-unknown]')")
        self.assertEqual(self.state(), "unknown")
        self.assertEqual(self.requests(p), 1)
        self.assertTrue(self.js("document.querySelector('[data-testid=route-create]').disabled"))
        self.br.click("[data-testid=route-retry]")
        self.wait_held(2)
        self.assertEqual(self.js("__cw.held[1].body"), self.js("__cw.held[0].body"))
        self.js("__cw.forward(1)")  # server fact: same key, same digest -> replay (200)
        self.br.wait("document.querySelector('[data-testid=ov-agency] li[data-wr]')")
        self.assertEqual(self.requests(p), 1)

    # ----- RC3: a malformed 2xx is UNKNOWN, never success; the read-only check cannot prove identity; a failed check stays unknown
    def test_rc3_malformed_success_and_check(self):
        p = self.ready_overview()
        self.hold("POST", "/agency/requests")
        self.hold("GET", "/agency")
        self.br.click("[data-testid=route-create]")
        self.wait_held(1)
        self.js("__cw.forward_fake(0, 201, {ok: true})")  # committed for real; the reply shape is injected
        self.br.wait("document.querySelector('[data-testid=route-unknown]')")
        self.assertIsNone(self.js("document.querySelector('[data-testid=route-created]')"))
        self.br.click("[data-testid=route-check]")
        self.wait_held(2)
        self.js("__cw.fake(1, 500, {error: 'internal error'})")
        self.br.wait("document.querySelector('[data-testid=route-check-failed]')")
        self.assertEqual(self.state(), "unknown")
        self.br.click("[data-testid=route-check]")
        self.wait_held(3)
        self.js("__cw.forward(2)")  # server fact
        self.br.wait("document.querySelector('[data-testid=route-check-hits]')")
        self.assertEqual(self.js("document.querySelector('[data-testid=route-check-hits]').dataset.count"), "1")
        self.assertIn("cannot prove", self.js("document.querySelector('[data-testid=route-check-hits]').textContent"))
        self.assertEqual(self.state(), "unknown")
        self.assertEqual(self.requests(p), 1)

    # ----- RC3/RC1: during UNKNOWN, Cancel, a new suggestion and an edit never discard it; abandon needs acknowledgment
    def test_rc3_cancel_and_abandon_during_unknown(self):
        p = self.ready_overview()
        self.hold("POST", "/agency/requests")
        self.br.click("[data-testid=route-create]")
        self.wait_held(1)
        first = self.body(0)
        self.js("__cw.lose(0)")  # injected loss, never sent
        self.br.wait("document.querySelector('[data-testid=route-unknown]')")
        self.js("document.querySelector('[data-testid=route-cancel]').click()")
        self.br.click("[data-testid=wr-suggest]")
        self.br.wait("document.querySelector('[data-testid=route-pending-note]')")
        self.type_words("Different words")
        self.br.wait("document.querySelector('[data-testid=route-words-changed]')")
        self.assertEqual(self.state(), "unknown")
        self.assertTrue(self.js("document.querySelector('[data-testid=route-abandon]').disabled"))
        self.js("document.querySelector('[data-testid=route-abandon]').click()")
        self.assertEqual(self.state(), "unknown")
        self.br.click("[data-testid=route-abandon-ack]")
        self.br.click("[data-testid=route-abandon]")
        self.br.wait("document.querySelector('[data-testid=route-abandoned]')")
        # -02 RC9 (replaces the -01 expectation that a new Create was sent with the old words after the edit): the words
        # changed, so abandoning keeps the warning, makes the panel non-actionable and keeps the founder's new words
        self.assertEqual(self.state(), "stale")
        self.assertIsNotNone(self.js("document.querySelector('[data-testid=route-stale]')"))
        self.assertIsNone(self.js("document.querySelector('[data-testid=route-create]')"))
        self.assertEqual(self.js("document.querySelector('#wr-text').value"), "Different words")
        self.assertEqual(self.held(), 1)
        self.assertEqual(first["text"], "Write the script and storyboard it")
        self.assertEqual(self.requests(p), 0)

    # ----- RC4: a create whose answer arrives after a route switch never renders or re-routes the new page
    def test_rc4_route_switch_during_create(self):
        p = self.ready_overview()
        self.hold("POST", "/agency/requests")
        self.br.click("[data-testid=route-create]")
        self.wait_held(1)
        self.js("location.hash = '#/brands'")
        self.br.wait_route("#/brands")
        nav = self.js("document.getElementById('main').dataset.nav")
        self.js("__cw.forward(0)")  # server fact: the request is created (limit: this outcome is not shown on the new page)
        self.br.wait("document.getElementById('main').dataset.nav === " + json.dumps(nav))
        self.assertIsNone(self.js("document.querySelector('[data-testid=route-panel]')"))
        self.assertEqual(self.js("location.hash"), "#/brands")

    # ===== CW-PARALLEL-AGENCY-ROUTING-CONTINUITY-02 (RC6-RC11). Authored only; not executed.
    def unknown_after_loss(self, forward=True):
        self.hold("POST", "/agency/requests")
        self.br.click("[data-testid=route-create]")
        self.wait_held(1)
        self.js("__cw.forward_lose(0)" if forward else "__cw.lose(0)")
        self.br.wait("document.querySelector('[data-testid=route-unknown]')")
        return self.body(0)

    # ----- RC6: a first 409 is definitive (see test_rc3_definitive_refusal); a 409 on a same-key replay is NOT
    def test_rc6_replay_refusal_keeps_unknown(self):
        p = self.ready_overview()
        first = self.unknown_after_loss()  # committed for real; the loss is injected
        self.assertEqual(self.requests(p), 1)
        self.br.click("[data-testid=route-retry]")
        self.wait_held(2)
        self.assertEqual(self.js("__cw.held[1].body"), self.js("__cw.held[0].body"))
        # INJECTED 409, standing for the server fact that confirm checks the source and a held AI reply before the key lookup
        # (cw/agency.py confirm: _source and the held check precede the request_key SELECT); not presented as server output
        self.js("__cw.fake(1, 409, {error: 'the AI reply to this message is held (injected)'})")
        self.br.wait("document.querySelector('[data-testid=route-unknown][data-replay-refused=true]')")
        self.assertEqual(self.state(), "unknown")
        self.assertIsNone(self.js("document.querySelector('[data-testid=route-refused]')"))
        self.assertIn("settles the retry only", self.js("document.querySelector('[data-testid=route-unknown]').textContent"))
        self.assertTrue(self.js("[...document.querySelectorAll('[data-testid=route-panel] input[data-resp]')].every(i => i.disabled)"))
        self.assertTrue(self.js("document.querySelector('[data-testid=route-create]').disabled"))
        self.br.click("[data-testid=route-retry]")  # explicit, same key again
        self.wait_held(3)
        self.assertEqual(self.body(2)["request_key"], first["request_key"])
        self.js("__cw.forward(2)")  # server fact: same key, same digest -> replay (200)
        self.br.wait("document.querySelector('[data-testid=ov-agency] li[data-wr]')")
        self.assertEqual(self.requests(p), 1)

    # ----- RC7: foreign identity, other words and dangerous nested shapes never render (injected responses built from a real one)
    def test_rc7_suggestion_identity_and_nested_shapes(self):
        p = self.overview("Write the script and storyboard it")
        real = self.suggest(p, {"text": "Write the script and storyboard it"})  # server fact, used as the base of each injection
        self.assertTrue(real["upstream"])
        bad = [
            {"conversation_id": "cv_0123456789abcdef"},
            {"message_id": "ms_0123456789abcdef"},
            {"text": "Write the script"},
            {"suggested": real["suggested"] + [{"key": "final_approval", "label": "Final approval", "matched": ["x"]}]},
            {"suggested": [{"key": "not_offered", "label": "X", "matched": []}]},
            {"suggested": real["suggested"] + real["suggested"][:1]},
            {"choosable": real["choosable"] + real["choosable"][:1]},
            {"upstream": [dict(real["upstream"][0], status="exploded")]},
            {"upstream": [dict(real["upstream"][0], tasks=[{"id": 1}])]},
            {"ai_suggested": [{"key": "final_approval", "label": "Final approval", "reason": "x"}], "ai_basis": "x"},
            {"ai_suggested": [{"key": real["choosable"][0]["key"], "label": "X", "reason": "x"}], "ai_basis": None},
            {"existing_active_tasks": {real["suggested"][0]["key"]: "ot_0123456789abcdef"}},
            {"existing_active_more": {real["suggested"][0]["key"]: "many"}},
            {"restricted": [{"key": "script"}]},
        ]
        self.hold("POST", "/agency/suggest")
        for i, d in enumerate(bad):
            self.br.click("[data-testid=wr-suggest]")
            self.wait_held(i + 1)
            self.js(f"__cw.fake({i}, 200, {json.dumps(dict(real, **d))})")  # injected
            self.br.wait("document.querySelector('[data-testid=route-invalid]')")
            self.assertIsNone(self.js("document.querySelector('[data-testid=route-create]')"), d)
        self.br.click("[data-testid=wr-suggest]")
        self.wait_held(len(bad) + 1)
        self.js(f"__cw.fake({len(bad)}, 200, {json.dumps(dict(real, text='  Write the script   and storyboard it '))})")  # whitespace only
        self.br.wait("document.querySelector('[data-testid=route-panel][data-route-state=ready]')")
        self.assertEqual(self.requests(p), 0)

    # ----- RC8: a 2xx that is not this request (other words, skips, conversation, task set) stays UNKNOWN (injected responses)
    def test_rc8_foreign_or_partial_success_is_unknown(self):
        q, _ = self.project("Routing continuity source of a real reply (fictional)")
        real = self.confirm(q, {"text": "Write the script and storyboard it", "responsibilities": ["script", "storyboard"]})
        p = self.ready_overview()
        cases = [
            dict(real, text="Write the script"),
            dict(real, skipped=["treatment"]),
            dict(real, conversation={"id": "cv_0123456789abcdef", "title": None, "message_id": None}),
            dict(real, tasks=real["tasks"][:1]),
            dict(real, tasks=[dict(t, responsibility="script") for t in real["tasks"]]),
            dict(real, replayed="yes"),
        ]
        self.hold("POST", "/agency/requests")
        for i, c in enumerate(cases):
            self.br.click("[data-testid=route-create]")
            self.wait_held(i + 1)
            self.js(f"__cw.fake({i}, 201, {json.dumps(c)})")  # injected; never sent
            self.br.wait("document.querySelector('[data-testid=route-unknown]')")
            self.assertIsNone(self.js("document.querySelector('[data-testid=route-created]')"), c)
            self.br.click("[data-testid=route-abandon-ack]")
            self.br.click("[data-testid=route-abandon]")
            self.br.wait("document.querySelector('[data-testid=route-panel][data-route-state=ready]')")
        self.br.click("[data-testid=route-create]")
        self.wait_held(len(cases) + 1)
        self.js(f"__cw.fake({len(cases)}, 201, {json.dumps(real)})")  # injected: the right shape, words and sets
        self.br.wait("document.querySelector('[data-testid=ov-agency]') && !document.querySelector('[data-testid=route-unknown]')")
        self.assertEqual(self.requests(p), 0)  # every answer here was injected; nothing reached the server

    # ----- RC9: a first refusal after the words changed does not unlock the old words; the new words are kept
    def test_rc9_stale_words_on_refusal(self):
        p = self.ready_overview("Write the script")
        self.assertEqual(self.call("POST", self.ab(p) + "/requests", {"text": "Write the script", "responsibilities": ["script"]})[0], 201)
        self.hold("POST", "/agency/requests")
        self.br.click("[data-testid=route-create]")
        self.wait_held(1)
        self.type_words("Storyboard it instead")
        self.br.wait("document.querySelector('[data-testid=route-words-changed]')")
        self.js("__cw.forward(0)")  # server fact: 409 already routed and still active
        self.br.wait("document.querySelector('[data-testid=route-stale]')")
        self.assertIsNotNone(self.js("document.querySelector('[data-testid=route-refused]')"))
        self.assertIsNone(self.js("document.querySelector('[data-testid=route-create]')"))
        self.assertEqual(self.js("document.querySelector('#wr-text').value"), "Storyboard it instead")
        self.assertEqual(self.requests(p), 1)
        # with the words changed back before a refusal, the -01 behaviour stays: choices unlock with a fresh key
        self.type_words("Write the script")
        self.br.click("[data-testid=wr-suggest]")
        self.br.wait("document.querySelector('[data-testid=route-panel][data-route-state=ready]')")
        self.br.click("[data-testid=route-create]")
        self.wait_held(2)
        self.type_words("Something else")
        self.type_words("Write the script")
        self.js("__cw.forward(1)")  # server fact: 409 again
        self.br.wait("document.querySelector('[data-testid=route-panel][data-route-state=refused]')")
        self.assertFalse(self.js("document.querySelector('[data-testid=route-create]').disabled"))

    # ----- RC10: a delayed check superseded by a retry, then by an abandon, never changes the panel
    def test_rc10_superseded_check(self):
        p = self.ready_overview()
        self.unknown_after_loss(forward=False)  # injected loss, never sent
        self.hold("GET", "/agency")
        self.br.click("[data-testid=route-check]")
        self.wait_held(2)
        self.br.click("[data-testid=route-retry]")
        self.wait_held(3)
        self.js("__cw.lose(2)")  # injected loss of the retry
        self.br.wait("document.querySelector('[data-testid=route-unknown]') && document.querySelector('[data-testid=route-panel]').dataset.routeState === 'unknown'")
        self.js("__cw.forward(1)")  # server fact: the old check answers late
        self.br.wait("document.querySelector('[data-testid=route-check]') && !document.querySelector('[data-testid=route-check]').disabled")
        self.assertIsNone(self.js("document.querySelector('[data-testid=route-check-hits], [data-testid=route-check-failed]')"))
        self.br.click("[data-testid=route-check]")
        self.wait_held(4)
        self.br.click("[data-testid=route-abandon-ack]")
        self.br.click("[data-testid=route-abandon]")
        self.br.wait("document.querySelector('[data-testid=route-panel][data-route-state=ready]')")
        self.js("__cw.forward(3)")  # server fact, superseded by the abandon
        self.br.wait("__cw.held.length === 4")
        self.assertIsNone(self.js("document.querySelector('[data-testid=route-check-hits], [data-testid=route-check-failed]')"))
        self.assertEqual(self.state(), "ready")
        self.assertEqual(self.requests(p), 0)

    # ----- RC10: detached entries (overview Suggest, conversation Route, an old Retry) make no request
    def test_rc10_stale_entry_makes_no_request(self):
        p, cid, mid, btn = self.conversation_entry("Write the script")
        self.js(f"window.__oldRoute = document.querySelector({json.dumps(btn)})")
        self.js(f"location.hash = {json.dumps(f'#/overview?brand={self.A}&project={p}')}")
        self.br.wait("document.querySelector('#wr-text')")
        self.js("window.__oldAsk = document.querySelector('[data-testid=wr-suggest]')")
        self.hold("POST", "/agency/suggest")
        self.js("__oldRoute.click()")
        self.js("location.hash = '#/brands'")
        self.br.wait_route("#/brands")
        self.js("__oldAsk.click()")
        self.assertEqual(self.held(), 0)
        self.assertEqual(self.requests(p), 0)


if __name__ == "__main__":
    unittest.main()
