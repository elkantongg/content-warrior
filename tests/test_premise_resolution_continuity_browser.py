"""CW-PARALLEL-PREMISE-RESOLUTION-CONTINUITY-01/-02 (PR1–PR18 and amendment 1, docs/PREMISE_RESOLUTION_CONTINUITY_ACCEPTANCE.md) in headless Chrome
(tests/cdp.py). Real server with the TEST FIXTURE runtime (not AI); fictional data only; no model is called by any hold action.
Injected responses (foreign, malformed, lost, delayed) are produced by a page-local fetch wrapper; the server is never changed.

AUTHORED ONLY: not executed in -01 or -02 (source only / UNTESTED; runtime 0). Injected cases are marked "(injected)" in their
comments; every other assertion uses the real fixture server.
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import CHROME  # noqa: E402
from test_f2c import StructuredEnv  # noqa: E402
from test_f3c import MENU, f2c  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402

POTTERY = "Draft a reel script announcing our weekend pottery workshop."
GOOD = "The winter menu has three soups (fictional)."
WRAP = """(() => {
  window.__prCalls = []; window.__prMode = null; window.__prRelease = null; window.__prEdit = null;
  window.__prReads = []; window.__prRead = null; window.__prReadRelease = null;
  if (!window.__prOrig) window.__prOrig = window.fetch;
  const json = (d, st) => new Response(JSON.stringify(d), { status: st || 200, headers: { "Content-Type": "application/json" } });
  window.fetch = async (u, o) => {
    const post = !!(o && o.method === "POST" && /premise-holds|\\/discard$/.test(String(u)));
    const read = !(o && o.method && o.method !== "GET") && /\\/conversations\\/cv_[0-9a-f]+$|\\/facts$/.test(String(u));
    if (post) window.__prCalls.push(String(u));
    if (read) window.__prReads.push(String(u));
    const rm = read && /\\/conversations\\//.test(String(u)) ? window.__prRead : null;
    if (rm === "fail") return json({ error: "read failed (injected)" }, 500);
    if (rm === "hang") return new Promise(res => { window.__prReadRelease = () => res(window.__prOrig(u, o)); });
    if (rm === "inconsistent") {  // (injected) the same root shown with two different states
      const d = await (await window.__prOrig(u, o)).json();
      const ap = d.messages.flatMap(m => (m.hold && m.hold.premises) || []);
      if (ap.length > 1) ap[1].state = ap[0].state === "held" ? "placeholder" : "held";
      return json(d);
    }
    const mode = post ? window.__prMode : null;
    if (mode === "foreign") return json({ id: "ph_000000000000000", root_id: null, brand_id: "br_0000000000000000", conversation_id: "cv_x",
      message_id: "ms_x", phrase: "new winter menu", resolution: "confirmed", fact_id: "wf_x", confirmed_at: "2026-12-21", state: "clear" });
    if (mode === "malformed") return json([]);
    if (mode === "null") return json(null);
    if (mode === "proxy422") return new Response("<html>blocked by proxy</html>", { status: 422, headers: { "Content-Type": "text/html" } });
    if (mode === "lost") { await window.__prOrig(u, o); throw new TypeError("connection lost (injected)"); }
    if (mode === "hang") return new Promise(res => { window.__prRelease = () => res(window.__prOrig(u, o)); });
    if (mode === "edit") { const r = await window.__prOrig(u, o); const d = await r.json(); window.__prEdit(d); return json(d, r.status); }
    return window.__prOrig(u, o);
  };
  return true;
})()"""


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class PremiseResolutionContinuity(StructuredEnv, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.br = Browser(width=1500, height=1100)
        cls.br.navigate(new_link(cls.tmp / "data"))
        cls.br.wait("document.querySelector('#nav a') && document.body.dataset.workspace")

    @classmethod
    def tearDownClass(cls):
        cls.br.close()
        super().tearDownClass()

    def js(self, expr):
        return self.br.eval(expr)

    # ---- fixtures (fictional) ----
    def inherited_conv(self, second_root=False):
        cid = self.conv()
        self.queue(f2c("Caption: soups for cold days (fictional)."))
        self.say(cid, MENU)
        self.queue(f2c("Great, noted (fictional)."))
        self.say(cid, "Yes, the winter menu exists.")  # the new reply inherits the held root (F3-C C1)
        if second_root:
            self.queue(f2c("Reel: hands, clay, wheel (fictional)."))
            self.say(cid, POTTERY)
        return cid

    def view(self, cid):
        return self.call("GET", f"/api/brands/{self.A}/conversations/{cid}")[1]

    def open(self, cid):
        if self.js("document.body.dataset.workspace") != self.A:
            self.js(f"switchWorkspace({json.dumps(self.A)}, '#/brands')")
            self.br.wait_route("#/brands")
        h = f"#/partner?brand={self.A}&conv={cid}"
        self.js(f"location.hash = {json.dumps(h)}")
        self.br.wait_route(h)
        self.br.wait("document.querySelector('[data-testid=msg-hold]')")
        self.assertTrue(self.js(WRAP))
        return h

    def calls(self):
        return self.js("window.__prCalls.length")

    def facts(self):
        f = self.call("GET", f"/api/brands/{self.A}/facts")[1]
        return f["facts"] if isinstance(f, dict) else f

    def confirm_typed(self, text=GOOD, nth=0):
        self.js(f"document.querySelectorAll('[data-testid=hold-confirm]')[{nth}].click()")
        self.js(f"""(() => {{ const i = document.querySelectorAll('[data-testid=confirm-form]')[{nth}].querySelector('input[name=statement]');
            i.value = {json.dumps(text)}; i.dispatchEvent(new Event('input', {{ bubbles: true }})); }})()""")

    # ---- PR2/PR3/PR5/PR7/PR9: inherited roots resolve together, one POST, exact fact provenance ----
    def test_confirm_inherited_root_once_with_fact_provenance(self):
        cid = self.inherited_conv()
        self.open(cid)
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=msg-hold]').length"), 2)
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=hold-placeholder]').length"), 1)  # PR3
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=hold-controls-elsewhere]').length"), 1)
        self.assertIn("first held on reply", self.js("document.querySelectorAll('[data-testid=msg-hold]')[1].innerText"))  # PR2
        root = self.view(cid)["messages"][1]["hold"]["premises"][0]["hold_id"]
        nav = self.js("state.nav")
        self.confirm_typed()
        self.br.click("[data-testid=confirm-save]")
        self.br.wait(f"state.nav > {nav} && [...document.querySelectorAll('[data-testid=msg-hold]')].every(x => x.dataset.hold === 'clear')")
        self.assertEqual(self.calls(), 1)
        f = [x for x in self.facts() if x["source_note"] == f"confirmed from premise hold {root}"]
        self.assertEqual([(x["subject"], x["statement"], x["provenance"]) for x in f], [("new winter menu", GOOD, "founder_stated")])
        p = self.view(cid)["messages"][3]["hold"]["premises"][0]
        self.assertEqual((p["state"], p["resolution"]["how"], p["resolution"]["fact_id"]), ("clear", "confirmed and recorded", f[0]["id"]))

    # ---- PR7/PR16: placeholder keeps the existing route and is not approval ----
    def test_placeholder_routes_and_is_not_approval(self):
        cid = self.inherited_conv()
        self.open(cid)
        nav, ai = self.js("state.nav"), len(self.payloads())
        self.br.click("[data-testid=hold-placeholder]")
        self.br.wait(f"state.nav > {nav} && [...document.querySelectorAll('[data-testid=msg-hold]')].every(x => x.dataset.hold === 'placeholder')")
        self.assertEqual((self.calls(), len(self.payloads())), (1, ai))  # one POST, no model call
        self.assertIn("final approval and delivery stay refused", self.js("document.querySelector('[data-testid=msg-hold]').innerText"))
        p = self.view(cid)["messages"][1]["hold"]["premises"][0]
        self.assertEqual((p["state"], p["resolution"]["how"]), ("placeholder", "use as placeholder"))
        self.assertNotIn(p["hold_id"], [x["source_note"][-19:] for x in self.facts() if x["source_note"]])

    # ---- PR8: discard changes only the exact reply and resolves nothing ----
    def test_discard_only_exact_reply(self):
        cid = self.inherited_conv()
        self.open(cid)
        nav = self.js("state.nav")
        self.js("document.querySelectorAll('[data-testid=hold-discard]')[0].click()")
        self.br.wait(f"state.nav > {nav} && document.querySelector('[data-testid=msg-hold]').dataset.hold === 'discarded'")
        d = self.view(cid)["messages"]
        self.assertEqual((d[1]["hold"]["state"], d[3]["hold"]["state"]), ("discarded", "held"))
        self.assertEqual(d[3]["hold"]["premises"][0]["state"], "held")
        self.assertEqual(self.calls(), 1)
        # the remaining reply now carries the root's controls (first eligible, non-discarded box)
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=hold-placeholder]').length"), 1)
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=hold-controls-elsewhere]').length"), 0)

    def has(self, testid):
        return bool(self.js(f"!!document.querySelector('[data-testid={testid}]')"))

    def states(self):
        return self.js("[...document.querySelectorAll('[data-testid=msg-hold]')].map(x => x.dataset.hold).join()")

    def assert_locked_with_tools(self, posts):
        """PR6′/PR11′: a blocked click writes only to the notice line; check and refresh stay usable; no POST was added."""
        self.assertTrue(self.has("hold-locked"))
        self.assertTrue(self.has("hold-check") and self.has("hold-refresh"))
        self.assertTrue(self.js("!document.querySelector('[data-testid=hold-check]').disabled"))
        self.assertEqual(self.calls(), posts)

    # ---- PR7′/PR11′: foreign, malformed and null replies (injected) lock, keep input, never route or retry ----
    def test_foreign_and_malformed_replies_lock_without_route(self):
        for mode in ("foreign", "malformed", "null"):
            cid = self.inherited_conv()
            self.open(cid)
            ai = len(self.payloads())
            self.js(f"window.__prMode = {json.dumps(mode)}")
            nav = self.js("state.nav")
            self.confirm_typed()
            self.br.click("[data-testid=confirm-save]")
            self.br.wait("document.querySelector('[data-testid=hold-unknown]')")
            self.assertEqual(self.js("state.nav"), nav, mode)  # no route
            self.assertEqual(self.js("document.querySelector('[data-testid=confirm-form] input[name=statement]').value"), GOOD)
            self.js("window.__prMode = null")
            self.br.click("[data-testid=confirm-save]")
            self.br.wait("document.querySelector('[data-testid=hold-locked]')")
            self.assert_locked_with_tools(1)  # locked: no second POST, no automatic retry
            self.assertTrue(self.has("hold-unknown"))  # the durable status survived the blocked click
            self.assertEqual(self.states(), "held,held")
            self.assertEqual(len(self.payloads()), ai, mode)  # no model call from any hold action

    # ---- PR7′: forged fact id and foreign origin on a real commit (injected edit) stay unknown ----
    def test_forged_fact_id_and_foreign_origin_are_unknown(self):
        for edit in ("d.fact_id = 'wf_zzzzzzzzzzzzzzzz'", "d.message_id = 'ms_0000000000000000'"):
            cid = self.inherited_conv()
            self.open(cid)
            self.js(f"window.__prEdit = d => {{ {edit}; }}; window.__prMode = 'edit'")
            nav = self.js("state.nav")
            self.confirm_typed()
            self.br.click("[data-testid=confirm-save]")
            self.br.wait("document.querySelector('[data-testid=hold-unknown]')")
            self.assertEqual(self.js("state.nav"), nav, edit)
            self.assertEqual(self.view(cid)["messages"][1]["hold"]["premises"][0]["state"], "clear")  # the fixture did commit
            self.assertEqual(self.calls(), 1)

    # ---- PR11′/PR12′: lost after a real commit (injected); blocked click keeps tools; explicit check; locked until refresh ----
    def test_lost_response_after_commit_then_explicit_check(self):
        cid = self.inherited_conv()
        self.open(cid)
        self.js("window.__prMode = 'lost'")
        nav = self.js("state.nav")
        self.confirm_typed()
        self.br.click("[data-testid=confirm-save]")
        self.br.wait("document.querySelector('[data-testid=hold-unknown]')")
        self.assertEqual(self.view(cid)["messages"][1]["hold"]["premises"][0]["state"], "clear")  # committed in the fixture
        self.assertEqual(self.js("state.nav"), nav)
        self.js("window.__prMode = null")
        self.br.click("[data-testid=confirm-save]")  # repaired -01 sequence: blocked click first, tools must survive it
        self.br.wait("document.querySelector('[data-testid=hold-locked]')")
        self.assert_locked_with_tools(1)
        self.br.click("[data-testid=hold-check]")
        self.br.wait("document.querySelectorAll('[data-testid=hold-observed]').length >= 3")
        seen = self.js("[...document.querySelectorAll('[data-testid=hold-observed]')].map(x => x.textContent).join(' | ')")
        self.assertIn("confirmed and recorded as fact", seen)
        self.assertIn("match what you submitted", seen)
        self.assertIn("cannot prove it came from this click", seen)
        self.assertEqual(self.js("state.nav"), nav)  # an observation never routes
        self.assertEqual(self.js("window.__prReads.length"), 2)  # one conversation GET, one facts GET
        self.br.click("[data-testid=confirm-save]")
        self.br.wait("document.querySelector('[data-testid=hold-locked]')")
        self.assertEqual(self.calls(), 1)
        self.br.click("[data-testid=hold-refresh]")
        self.br.wait(f"state.nav > {nav} && [...document.querySelectorAll('[data-testid=msg-hold]')].every(x => x.dataset.hold === 'clear')")

    # ---- PR11′/PR12′: failed read can be repeated; overlapping operations during a read send nothing ----
    def test_failed_read_and_read_overlap(self):
        cid = self.inherited_conv(second_root=True)
        self.open(cid)
        self.js("window.__prMode = 'lost'")
        self.js("document.querySelectorAll('[data-testid=hold-placeholder]')[0].click()")
        self.br.wait("document.querySelector('[data-testid=hold-unknown]')")
        self.js("window.__prMode = null; window.__prRead = 'fail'")
        self.br.click("[data-testid=hold-check]")
        self.br.wait("document.querySelector('[data-testid=hold-check-result] .error, [data-testid=hold-check-result] [role=alert]')")
        self.assertTrue(self.js("!document.querySelector('[data-testid=hold-check]').disabled"))  # a failed read may be repeated
        self.js("window.__prRead = 'hang'")
        self.br.click("[data-testid=hold-check]")
        self.br.wait("window.__prReadRelease")
        self.js("document.querySelector('[data-testid=hold-check]').click()")  # disabled: no second read
        self.js("document.querySelectorAll('[data-testid=hold-placeholder]')[1].click()")  # other root during the read
        self.br.wait("document.querySelector('[data-testid=hold-busy]')")
        self.assertEqual(self.calls(), 1)
        self.assertEqual(self.js("window.__prReads.filter(u => /conversations/.test(u)).length"), 2)
        self.js("window.__prRead = null; window.__prReadRelease()")
        self.br.wait("document.querySelectorAll('[data-testid=hold-observed]').length >= 2")
        self.assertIn("kept as a placeholder", self.js("document.querySelector('[data-testid=hold-check-result]').innerText"))
        self.assertTrue(self.has("hold-refresh"))

    # ---- PR12′: an inconsistent inherited root in the read (injected) stays unknown ----
    def test_inconsistent_inherited_root_read_stays_unknown(self):
        cid = self.inherited_conv()
        self.open(cid)
        self.js("window.__prMode = 'lost'")
        self.br.click("[data-testid=hold-placeholder]")
        self.br.wait("document.querySelector('[data-testid=hold-unknown]')")
        self.js("window.__prMode = null; window.__prRead = 'inconsistent'")
        self.br.click("[data-testid=hold-check]")
        self.br.wait("document.querySelectorAll('[data-testid=hold-observed]').length >= 2")
        seen = self.js("document.querySelector('[data-testid=hold-check-result]').innerText")
        self.assertIn("shown inconsistently", seen)
        self.assertIn("stay locked", seen)

    # ---- PR10′: a documented refusal locks; a check that observes no change unlocks; corrected input then routes ----
    def test_refusal_locks_until_checked_then_allows_correction(self):
        cid = self.inherited_conv()
        self.open(cid)
        nav = self.js("state.nav")
        self.confirm_typed("Something unrelated (fictional).")
        self.js("document.querySelector('[data-testid=confirm-form] input[name=subject]').value = 'other thing'")
        self.br.click("[data-testid=confirm-save]")  # real 422: the fact must name the detail being confirmed
        self.br.wait("document.querySelector('[data-testid=hold-refused]')")
        self.assertEqual(self.js("state.nav"), nav)
        self.assertEqual(self.js("document.querySelector('[data-testid=confirm-form] input[name=statement]').value"), "Something unrelated (fictional).")
        self.assertIsNone(self.js("document.querySelector('[data-testid=hold-unknown]')"))
        self.js("document.querySelector('[data-testid=confirm-form] input[name=subject]').value = 'new winter menu'")
        self.confirm_typed()
        self.br.click("[data-testid=confirm-save]")  # locked: no blind unlock
        self.br.wait("document.querySelector('[data-testid=hold-locked]')")
        self.assertEqual(self.calls(), 1)
        self.br.click("[data-testid=hold-check]")
        self.br.wait("document.querySelectorAll('[data-testid=hold-observed]').length >= 2")
        self.assertIn("unlocked", self.js("document.querySelector('[data-testid=hold-check-result]').innerText"))
        self.br.click("[data-testid=confirm-save]")
        self.br.wait(f"state.nav > {nav} && [...document.querySelectorAll('[data-testid=msg-hold]')].every(x => x.dataset.hold === 'clear')")
        self.assertEqual(self.calls(), 2)

    # ---- PR10′/PR11′: a 422 without the documented body (injected proxy) is unknown; the check never unlocks it ----
    def test_proxy_422_without_documented_body_is_unknown(self):
        cid = self.inherited_conv()
        self.open(cid)
        self.js("window.__prMode = 'proxy422'")
        self.br.click("[data-testid=hold-placeholder]")
        self.br.wait("document.querySelector('[data-testid=hold-unknown]')")
        self.assertIn("without a documented refusal", self.js("document.querySelector('[data-testid=hold-unknown]').textContent"))
        self.js("window.__prMode = null")
        self.br.click("[data-testid=hold-check]")
        self.br.wait("document.querySelectorAll('[data-testid=hold-observed]').length >= 2")
        self.assertIn("not resolved", self.js("document.querySelector('[data-testid=hold-check-result]').innerText"))
        self.js("document.querySelectorAll('[data-testid=hold-discard]')[0].click()")
        self.br.wait("document.querySelector('[data-testid=hold-locked]')")
        self.assertEqual(self.calls(), 1)
        self.assertEqual(self.view(cid)["messages"][1]["hold"]["state"], "held")

    # ---- PR8′: null, foreign-project and duplicate discard receipts (injected) lock the conversation ----
    def test_malformed_discard_receipts_lock(self):
        for mode, edit in (("null", None), ("edit", "d.project_id = 'pj_0000000000000000'"), ("edit", "d.messages.push(d.messages[0])")):
            cid = self.inherited_conv()
            self.open(cid)
            if edit:
                self.js(f"window.__prEdit = d => {{ {edit}; }}")
            self.js(f"window.__prMode = {json.dumps(mode)}")
            nav = self.js("state.nav")
            self.js("document.querySelectorAll('[data-testid=hold-discard]')[0].click()")
            self.br.wait("document.querySelector('[data-testid=hold-unknown]')")
            self.assertEqual(self.js("state.nav"), nav, edit)
            self.js("window.__prMode = null")
            self.js("document.querySelector('[data-testid=hold-placeholder]').click()")  # another action, any root
            self.br.wait("document.querySelector('[data-testid=hold-locked]')")
            self.assert_locked_with_tools(1)

    # ---- PR13′: another dirty hold form defers the refresh and locks every other hold mutation ----
    def test_other_dirty_form_blocks_automatic_refresh(self):
        cid = self.inherited_conv(second_root=True)
        self.open(cid)
        self.assertGreaterEqual(self.js("document.querySelectorAll('[data-testid=confirm-form]').length"), 2)
        self.confirm_typed("Pottery workshop draft text (fictional).", nth=1)
        nav = self.js("state.nav")
        self.js("document.querySelectorAll('[data-testid=hold-placeholder]')[0].click()")
        self.br.wait("document.querySelector('[data-testid=hold-verified]')")
        self.assertEqual(self.js("state.nav"), nav)
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=confirm-form]')[1].querySelector('input[name=statement]').value"),
                         "Pottery workshop draft text (fictional).")
        self.assertIn("will be lost", self.js("document.querySelector('[data-testid=hold-refresh]').textContent"))
        self.assertEqual(self.view(cid)["messages"][1]["hold"]["premises"][0]["state"], "placeholder")
        self.js("document.querySelectorAll('[data-testid=hold-placeholder]')[1].click()")  # the other root cannot mutate or route
        self.br.wait("document.querySelector('[data-testid=hold-locked]')")
        self.assertEqual((self.calls(), self.js("state.nav")), (1, nav))
        self.assertTrue(self.has("hold-verified"))
        self.br.click("[data-testid=hold-refresh]")
        self.br.wait(f"state.nav > {nav}")

    # ---- PR13′: the submitted form edited during flight (programmatic, injected) defers the refresh ----
    def test_same_form_newer_words_defer_refresh(self):
        cid = self.inherited_conv()
        self.open(cid)
        self.js("window.__prMode = 'hang'")
        nav = self.js("state.nav")
        self.confirm_typed()
        self.br.click("[data-testid=confirm-save]")
        self.br.wait("window.__prRelease")
        self.assertTrue(self.js("document.querySelector('[data-testid=confirm-form] input[name=statement]').disabled"))
        self.js("document.querySelector('[data-testid=confirm-form] input[name=statement]').value = " + json.dumps(GOOD + " Plus newer words."))
        self.js("window.__prRelease()")
        self.br.wait("document.querySelector('[data-testid=hold-verified]')")
        self.assertIn("this form changed after you sent it", self.js("document.querySelector('[data-testid=hold-verified]').textContent"))
        self.assertEqual(self.js("state.nav"), nav)
        self.assertTrue(self.js("document.querySelector('[data-testid=confirm-form] input[name=statement]').value.endsWith('newer words.')"))

    # ---- PR1/PR14: hidden, detached and superseded controls send nothing ----
    def test_hidden_detached_and_navigated_controls_send_nothing(self):
        cid = self.inherited_conv()
        h = self.open(cid)
        self.js("document.querySelector('[data-testid=confirm-form] input[name=statement]').value = " + json.dumps(GOOD))
        self.js("document.querySelector('[data-testid=confirm-form]').requestSubmit()")  # the form is still hidden
        self.br.pump(0.5)
        self.assertEqual(self.calls(), 0)
        self.js("window.__oldPh = document.querySelector('[data-testid=hold-placeholder]')")
        self.js("route()")
        self.br.wait_route(h)
        self.assertTrue(self.js(WRAP))
        self.js("window.__oldPh.click()")  # detached from the redrawn page
        self.assertEqual(self.calls(), 0)
        self.js("window.__oldReveal = document.querySelector('[data-testid=hold-confirm]')")
        self.js("route()")
        self.br.wait_route(h)
        self.assertTrue(self.js(WRAP))
        self.js("window.__oldReveal.click()")  # PR14′: a stale reveal opens nothing
        self.assertTrue(self.js("[...document.querySelectorAll('[data-testid=confirm-form]')].every(f => f.hidden)"))
        # PR14′: a stale refresh button from a superseded view does not route
        self.js("window.__prMode = 'lost'")
        self.js("document.querySelector('[data-testid=hold-placeholder]').click()")
        self.br.wait("document.querySelector('[data-testid=hold-refresh]')")
        self.js("window.__oldRefresh = document.querySelector('[data-testid=hold-refresh]'); window.__prMode = null")
        self.js("route()")
        self.br.wait_route(h)
        self.assertTrue(self.js(WRAP))
        n0 = self.js("state.nav")
        self.js("window.__oldRefresh.click()")
        self.br.pump(0.3)
        self.assertEqual(self.js("state.nav"), n0)
        cid = self.inherited_conv()  # a fresh held conversation for the in-flight case below
        h = self.open(cid)
        # superseded during flight: the reply arrives after another route; no redraw or route from the old box
        self.js("window.__prMode = 'hang'")
        self.js("document.querySelector('[data-testid=hold-placeholder]').click()")
        self.br.wait("window.__prRelease")
        self.js("route()")
        self.br.wait_route(h)
        nav = self.js("state.nav")
        self.js("window.__prRelease()")
        self.br.pump(1.0)  # let the released reply settle in the page
        self.assertEqual(self.js("state.nav"), nav)
        self.assertEqual(self.view(cid)["messages"][1]["hold"]["premises"][0]["state"], "placeholder")

    # ---- PR6: duplicate and overlapping actions in one conversation send one POST ----
    def test_duplicate_and_overlapping_actions_single_flight(self):
        cid = self.inherited_conv()
        self.open(cid)
        self.js("window.__prMode = 'hang'")
        self.js("document.querySelector('[data-testid=hold-placeholder]').click()")
        self.br.wait("window.__prRelease")
        self.js("document.querySelector('[data-testid=hold-placeholder]').click()")
        self.js("document.querySelectorAll('[data-testid=hold-discard]')[1].click()")
        self.br.wait("document.querySelector('[data-testid=hold-busy]')")
        self.assertEqual(self.calls(), 1)
        nav = self.js("state.nav")
        self.js("window.__prRelease()")
        self.br.wait(f"state.nav > {nav} && [...document.querySelectorAll('[data-testid=msg-hold]')].every(x => x.dataset.hold === 'placeholder')")
        d = self.view(cid)["messages"]
        self.assertEqual((d[1]["hold"]["state"], d[3]["hold"]["state"]), ("placeholder", "placeholder"))  # no discard was sent


if __name__ == "__main__":
    unittest.main()
