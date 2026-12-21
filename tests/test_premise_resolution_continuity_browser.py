"""CW-PARALLEL-PREMISE-RESOLUTION-CONTINUITY-01 (PR1–PR18, docs/PREMISE_RESOLUTION_CONTINUITY_ACCEPTANCE.md) in headless Chrome
(tests/cdp.py). Real server with the TEST FIXTURE runtime (not AI); fictional data only; no model is called by any hold action.
Injected responses (foreign, malformed, lost, delayed) are produced by a page-local fetch wrapper; the server is never changed.

AUTHORED ONLY: not executed in this package (source only / UNTESTED; runtime 0).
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
  window.__prCalls = []; window.__prMode = null; window.__prRelease = null;
  if (!window.__prOrig) window.__prOrig = window.fetch;
  const json = d => new Response(JSON.stringify(d), { status: 200, headers: { "Content-Type": "application/json" } });
  window.fetch = async (u, o) => {
    const post = !!(o && o.method === "POST" && /premise-holds|\\/discard$/.test(String(u)));
    if (post) window.__prCalls.push(String(u));
    const mode = post ? window.__prMode : null;
    if (mode === "foreign") return json({ id: "ph_000000000000000", root_id: null, brand_id: "br_0000000000000000", conversation_id: "cv_x",
      message_id: "ms_x", phrase: "new winter menu", resolution: "confirmed", fact_id: "wf_x", confirmed_at: "2026-12-21", state: "clear" });
    if (mode === "malformed") return json([]);
    if (mode === "lost") { await window.__prOrig(u, o); throw new TypeError("connection lost (injected)"); }
    if (mode === "hang") return new Promise(res => { window.__prRelease = () => res(window.__prOrig(u, o)); });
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
        nav = self.js("state.nav")
        self.br.click("[data-testid=hold-placeholder]")
        self.br.wait(f"state.nav > {nav} && [...document.querySelectorAll('[data-testid=msg-hold]')].every(x => x.dataset.hold === 'placeholder')")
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

    # ---- PR7/PR11: foreign and malformed replies lock, keep input, never route or retry ----
    def test_foreign_and_malformed_replies_lock_without_route(self):
        for mode in ("foreign", "malformed"):
            cid = self.inherited_conv()
            self.open(cid)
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
            self.assertEqual(self.calls(), 1, mode)  # locked: no second POST, no automatic retry
            self.assertEqual(self.js("[...document.querySelectorAll('[data-testid=msg-hold]')].map(x => x.dataset.hold).join()"), "held,held")

    # ---- PR11/PR12: lost after a real commit; explicit read-only check; locked until explicit refresh ----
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
        self.br.click("[data-testid=hold-check]")
        self.br.wait("document.querySelectorAll('[data-testid=hold-observed]').length >= 2")
        seen = self.js("[...document.querySelectorAll('[data-testid=hold-observed]')].map(x => x.textContent).join(' | ')")
        self.assertIn("confirmed and recorded as fact", seen)
        self.assertIn("match what you submitted", seen)
        self.assertIn("cannot prove it came from this click", seen)
        self.assertEqual(self.js("state.nav"), nav)  # an observation never routes
        self.js("window.__prMode = null")
        self.br.click("[data-testid=confirm-save]")
        self.br.wait("document.querySelector('[data-testid=hold-locked]')")
        self.assertEqual(self.calls(), 1)
        self.br.click("[data-testid=hold-refresh]")
        self.br.wait(f"state.nav > {nav} && [...document.querySelectorAll('[data-testid=msg-hold]')].every(x => x.dataset.hold === 'clear')")

    # ---- PR10: a server refusal keeps the input and does not lock ----
    def test_refusal_keeps_input_and_allows_correction(self):
        cid = self.inherited_conv()
        self.open(cid)
        nav = self.js("state.nav")
        self.confirm_typed("Something unrelated (fictional).")
        self.js("document.querySelector('[data-testid=confirm-form] input[name=subject]').value = 'other thing'")
        self.br.click("[data-testid=confirm-save]")
        self.br.wait("document.querySelector('[data-testid=hold-result] .error, [data-testid=hold-result] [role=alert]')")
        self.assertEqual(self.js("state.nav"), nav)
        self.assertEqual(self.js("document.querySelector('[data-testid=confirm-form] input[name=statement]').value"), "Something unrelated (fictional).")
        self.assertIsNone(self.js("document.querySelector('[data-testid=hold-unknown]')"))
        self.js("document.querySelector('[data-testid=confirm-form] input[name=subject]').value = 'new winter menu'")
        self.confirm_typed()
        self.br.click("[data-testid=confirm-save]")
        self.br.wait(f"state.nav > {nav} && [...document.querySelectorAll('[data-testid=msg-hold]')].every(x => x.dataset.hold === 'clear')")

    # ---- PR13: another dirty hold form blocks the automatic refresh ----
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
