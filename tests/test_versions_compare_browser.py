"""CW-PARALLEL-VERSIONS-COMPARE-01/-02 in a real headless Chrome: VC1-VC4, VC6-VC10 (docs/PARALLEL_VERSIONS_COMPARE.md). Parallel branch, UNTESTED
until separately admitted. Comparison answers are held, released, failed or replaced by a stand-in for window.fetch on the page.
Synthetic records and fictional workspaces only. Nothing is written by the dialog."""
import json
import sys
import unittest
from pathlib import Path

REPO_ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO_), str(REPO_ / "tests")]
import test_f4c3_browser as B3  # noqa: E402 - the name discovery uses
from cw import planning  # noqa: E402
from tests import test_f4c1 as T  # noqa: E402

# Held answers (as in test_f4d1r_browser), a count of comparison requests and an optional replacement answer for /compare.
STAND_IN = """(() => {
  window.__f = window.__f || window.fetch; window.__held = []; window.__match = null; window.__errs = []; window.__ncmp = 0; window.__fake = null;
  window.addEventListener('error', e => window.__errs.push(String(e.message)));
  window.addEventListener('unhandledrejection', e => window.__errs.push(String(e.reason)));
  window.fetch = (u, o) => {
    const s = String(u);
    if (s.includes('/compare?')) window.__ncmp++;
    if (window.__fake !== null && s.includes('/compare?')) return Promise.resolve(new Response(window.__fake, { status: 200, headers: { 'Content-Type': 'application/json' } }));
    if (window.__match && s.includes(window.__match)) return new Promise(res => window.__held.push({ u: s, go: fail => res(fail
      ? new Response(JSON.stringify({ error: 'held failure' }), { status: 500, headers: { 'Content-Type': 'application/json' } }) : window.__f(u, o)) }));
    return window.__f(u, o);
  };
})()"""

DIFF = "[data-testid=ver-diff]"
ITEMS = {"added": [], "removed": [], "moved": [], "changed": []}
EMPTY = {  # VC9: legitimate "no differences" answers, as the server builds them for each kind
    "plan": {"sections": {k: dict(ITEMS, marks=[]) for k in ("scenes", "cards", "shots", "tasks")}, "treatment": {},
             "references": {"added": [], "removed": []}, "deliverables": None, "sources": []},
    "direction": {"choices": [], "note": None, "evidence_links": {"added": [], "removed": []}},
    "board": {"parts": [], "colours": {"everywhere": [], "only": [[], []]}, "items": dict(ITEMS)},
    "brand": {"fields": {}},
}
NO_PERM = {"pictures": {}, "references": {}}
STATUS = "[data-testid=ver-cmp-status]"


class Compare(B3.Base):
    visit, q = B3.Connected.visit, B3.Connected.q

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        a = cls.a
        cls.im = a.pics.add(a.A, a.pA, T.flat(70, 40, (90, 30, 30)), "SECRETNAME.png")[0]
        d = a.plan(a.A, a.pA, [T.up(cls.im["id"])])  # revision 2, uses one uploaded picture
        for i in range(51):
            ct = d["content"]
            ct["script"]["scenes"] = [{"id": "sc_one01", "title": f"Opening {i}", "voiceover": "", "on_screen_text": "", "visual": "", "duration_s": 2, "origin": "founder"}]
            rev, dv, ct = planning.save_request({"revision": d["revision"], "deliverables": [{"key": "storyboard"}], "content": ct})
            d = a.plans.save_draft(a.A, a.pA, d["id"], rev, dv, ct)
        a.allow(a.A, a.pA, cls.im["id"], state="withdrawn")
        cls.pl = d
        cls.before = None

    def setUp(self):
        if Compare.before is None:
            Compare.before = B3.Connected.records(self)
        self.visit(f"#/plan?{self.q()}", "document.querySelector('[data-testid=plan-status]')")
        self.js(STAND_IN)
        self.click("[data-versions=plan]")
        self.br.wait("document.querySelectorAll('[data-testid=ver-list] > li').length === 50")
        self.br.wait(f"document.querySelector('{STATUS}') && !document.querySelector('#ver-compare').disabled")

    def tearDown(self):
        self.js("(() => { window.__match = null; window.__fake = null; (window.__held || []).forEach(x => x.go(false)); window.fetch = window.__f || window.fetch; const d = document.querySelector('dialog[data-testid=versions]'); if (d) d.close(); })()")
        super().tearDown()

    # ---- helpers
    def addr(self, n):
        return f"plan:{self.pl['id']}@{n}"

    def pair(self, x, y):
        self.choose("#ver-a", self.addr(x))
        self.choose("#ver-b", self.addr(y))

    def hold(self, match):
        self.js(f"window.__match = {json.dumps(match)}")

    def held(self, n):
        self.br.wait(f"window.__held.length === {n}")

    def release(self, end, fail=False):
        self.js(f"(() => {{ const i = window.__held.findIndex(x => x.u.endsWith({json.dumps(end)})); const x = window.__held.splice(i, 1)[0]; x.go({'true' if fail else 'false'}); }})()")
        self.br.pump(0.4)

    def state(self):
        return self.js(f"document.querySelector('{STATUS}').dataset.state")

    def heading(self):
        return self.js(f"(document.querySelector('{DIFF} h4') || {{innerText: ''}}).innerText")

    def alerts(self):
        return self.js("[...document.querySelectorAll('dialog[data-testid=versions] [role=alert]')].map(e => e.innerText)")

    def fake(self, body):
        self.js(f"window.__fake = {json.dumps(body if isinstance(body, str) else json.dumps(body))}")

    def ready(self):
        self.br.wait(f"document.querySelector('{STATUS}').dataset.state === 'ready'")

    def settled(self):
        self.br.wait(f"['ready', 'failed'].includes(document.querySelector('{STATUS}').dataset.state)")

    # ---- VC1
    def test_vc1_exact_pair_status_one_request(self):
        self.assertEqual(self.state(), "idle")
        self.pair(10, 12)
        self.click("#ver-compare")
        self.ready()
        self.assertEqual(self.js("window.__ncmp"), 1)
        self.assertIn(f"Differences from {self.addr(10)} to {self.addr(12)} (read only)", self.heading())
        self.assertIn(self.addr(10), self.text(STATUS))
        self.assertEqual(self.alerts(), [])
        self.assertEqual(self.js(f"document.querySelector('{STATUS}').getAttribute('role')"), None)

    def test_vc1_selection_change_invalidates_pending_without_request(self):
        self.hold("/compare?")
        self.pair(10, 12)
        self.click("#ver-compare")
        self.held(1)
        self.assertEqual(self.state(), "loading")
        self.choose("#ver-b", self.addr(13))
        self.assertEqual(self.state(), "idle")
        self.release("%4012")
        self.assertEqual(self.state(), "idle")
        self.assertEqual(self.heading(), "")
        self.assertEqual(self.js("window.__ncmp"), 1)  # no automatic request for the new pair

    def test_vc1_selection_change_clears_prior_result(self):
        self.pair(10, 12)
        self.click("#ver-compare")
        self.ready()
        self.choose("#ver-a", self.addr(11))
        self.assertEqual(self.state(), "idle")
        self.assertEqual(self.heading(), "")
        self.assertEqual(self.js(f"document.querySelectorAll('{DIFF} pre, [data-testid=ver-cmp-permissions]').length"), 0)

    def test_vc1_failure_never_leaves_old_result(self):
        self.pair(10, 12)
        self.click("#ver-compare")
        self.ready()
        self.hold("/compare?")
        self.click("#ver-compare")
        self.held(1)
        self.assertEqual(self.heading(), "")  # cleared at dispatch, not shown as current while loading
        self.release("%4012", fail=True)
        self.assertEqual(self.state(), "failed")
        self.assertEqual(self.alerts(), ["held failure"])
        self.assertEqual(self.heading(), "")

    def test_vc1_empty_endpoint_disables_compare(self):
        self.js("(() => { const s = document.querySelector('#ver-a'); s.value = ''; s.dispatchEvent(new Event('change', {bubbles: true})); })()")
        self.assertTrue(self.js("document.querySelector('#ver-compare').disabled"))
        self.js("document.querySelector('#ver-compare').click()")
        self.br.pump(0.3)
        self.assertEqual(self.js("window.__ncmp"), 0)

    # ---- VC2
    def test_vc2_stale_success_after_newer_failure(self):
        self.hold("/compare?")
        self.pair(20, 21)
        self.click("#ver-compare")
        self.pair(20, 22)
        self.click("#ver-compare")
        self.held(2)
        self.release("%4022", fail=True)
        self.assertEqual(self.state(), "failed")
        self.release("%4021")
        self.assertEqual(self.state(), "failed")
        self.assertEqual(self.heading(), "")
        self.assertEqual(self.alerts(), ["held failure"])

    def test_vc2_stale_failure_after_newer_success(self):
        self.hold("/compare?")
        self.pair(20, 21)
        self.click("#ver-compare")
        self.pair(20, 22)
        self.click("#ver-compare")
        self.held(2)
        self.release("%4022")
        self.ready()
        self.release("%4021", fail=True)
        self.assertEqual(self.state(), "ready")
        self.assertIn(f"to {self.addr(22)}", self.heading())
        self.assertEqual(self.alerts(), [])

    def test_vc2_same_pair_repeated_latest_only(self):
        self.hold("/compare?")
        self.pair(20, 23)
        self.click("#ver-compare")
        self.click("#ver-compare")
        self.held(2)
        self.js("window.__held.shift().go(true)")  # the first request fails after the second was sent
        self.br.pump(0.4)
        self.assertEqual(self.state(), "loading")
        self.assertEqual(self.alerts(), [])
        self.js("window.__held.shift().go(false)")
        self.ready()

    def test_vc2_navigation_makes_owner_stale(self):
        self.hold("/compare?")
        self.click("#ver-compare")
        self.held(1)
        self.js("location.hash = '#/brands'")
        self.br.pump(0.6)
        self.js("window.__held.splice(0).forEach(x => x.go(false))")
        self.br.pump(0.6)
        self.assertEqual(self.state(), "stale-owner")
        self.assertEqual(self.heading(), "")
        self.assertTrue(self.js("document.querySelector('#ver-compare').disabled"))
        self.hold(None)
        self.js("document.querySelector('#ver-compare').click()")
        self.br.pump(0.3)
        self.assertEqual(self.js("window.__ncmp"), 1)
        self.assertEqual(self.js("window.__errs"), [])

    def test_vc2_workspace_switch_refuses_dispatch(self):
        # Simulated switch: only the epoch the dialog captured is changed (switching for real also navigates, covered above).
        self.js("state.wsEpoch++")
        self.js("document.querySelector('#ver-compare').click()")
        self.br.pump(0.3)
        self.assertEqual(self.state(), "stale-owner")
        self.assertEqual(self.js("window.__ncmp"), 0)

    def test_vc2_answers_after_close(self):
        self.hold("/compare?")
        self.click("#ver-compare")
        self.held(1)
        self.js("document.querySelector('dialog[data-testid=versions]').close()")
        self.br.wait("!document.querySelector('dialog[data-testid=versions]')")
        page = self.js("document.querySelector('#main').innerHTML")
        self.js("window.__held.splice(0).forEach(x => x.go(false))")
        self.br.pump(0.8)
        self.assertEqual(self.js("document.querySelector('#main').innerHTML"), page)
        self.assertEqual(self.js("document.querySelectorAll('dialog').length"), 0)
        self.assertEqual(self.js("window.__errs"), [])

    def test_vc2_invalid_answers_fail_visibly(self):
        self.pair(30, 31)
        a, b = self.addr(30), self.addr(31)
        ok_perm = NO_PERM
        broken = dict(EMPTY["plan"])
        broken.pop("sections")
        cases = {
            "array_envelope": [],
            "wrong_kind": {"kind": "direction", "a": a, "b": b, "differences": EMPTY["direction"], "permissions_now": ok_perm},
            "array_differences": {"kind": "plan", "a": a, "b": b, "differences": [], "permissions_now": ok_perm},
            "empty_object_differences": {"kind": "plan", "a": a, "b": b, "differences": {}, "permissions_now": ok_perm},
            "partial_plan": {"kind": "plan", "a": a, "b": b, "differences": broken, "permissions_now": ok_perm},
            "other_kind_shape": {"kind": "plan", "a": a, "b": b, "differences": EMPTY["board"], "permissions_now": ok_perm},
            "unreadable": "not json",
            "null": "null",
            "other_pair": {"kind": "plan", "a": a, "b": self.addr(32), "differences": {}, "permissions_now": ok_perm},
            "no_differences": {"kind": "plan", "a": a, "b": b, "differences": None, "permissions_now": ok_perm},
            "no_permissions": {"kind": "plan", "a": a, "b": b, "differences": {}},
            "bad_picture": {"kind": "plan", "a": a, "b": b, "differences": {}, "permissions_now": {"pictures": {"x": {"id": "x"}}, "references": {}}},
        }
        seen = {}
        for name, body in cases.items():
            self.fake(body)
            self.click("#ver-compare")
            self.settled()
            seen[name] = (self.state(), self.heading(), len(self.alerts()), "No recorded differences" in self.text(DIFF))
        self.assertEqual({k: x for k, x in seen.items() if x != ("failed", "", 1, False)}, {})
        self.assertEqual(self.js("window.__errs"), [])

    # ---- VC3
    def test_vc3_current_availability_withdrawn_picture(self):
        self.click("#ver-older")  # VC10: revisions 2 and 3 are on the older page (53 revisions, 50 per page)
        self.br.wait("document.querySelectorAll('[data-testid=ver-list] > li').length === 53")
        self.pair(2, 3)
        self.click("#ver-compare")
        self.ready()
        pic = self.js(f"(() => {{ const e = document.querySelector('[data-testid=ver-cmp-permissions] [data-cmp-picture=\"{self.im['id']}\"]'); return e && [e.dataset.available, e.innerText]; }})()")
        self.assertEqual(pic[0], "no")
        self.assertIn("withdrawn", pic[1])
        self.assertIn("availability as read by this comparison", self.text(DIFF))  # VC8
        self.assertIn("not updated live", self.text(DIFF))
        self.assertIn("not the permission or approval at the time", self.text(DIFF))
        self.assertNotIn("SECRETNAME", self.text("dialog[data-testid=versions]"))
        self.assertEqual(self.js("document.querySelectorAll('dialog[data-testid=versions] img, [data-testid=ver-diff] a').length"), 0)
        self.assertIn('sections.scenes.added: ["sc_one01"]', self.text(f"{DIFF} pre"))

    def test_vc3_escaped_text_and_references(self):
        self.pair(30, 31)
        mark = "<img src=x onerror=window.__x=1><b>bold</b>"
        self.fake({"kind": "plan", "a": self.addr(30), "b": self.addr(31), "differences": dict(EMPTY["plan"], sources=[mark]),
                   "permissions_now": {"pictures": {"p1": {"id": "p1", "available": True, "unavailable_reason": None, "label": mark}},
                                       "references": {"r1": {"key": "r1" + mark, "available": False, "unavailable_reason": "blocked " + mark}}}})
        self.click("#ver-compare")
        self.ready()
        self.assertIn(mark, self.text(f"{DIFF} pre"))
        self.assertIn(mark, self.text("[data-testid=ver-cmp-permissions]"))
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=ver-diff] img, [data-testid=ver-diff] b').length"), 0)
        self.assertEqual(self.js("window.__x === undefined"), True)
        ref = self.js("[...document.querySelectorAll('[data-cmp-reference]')].map(e => e.dataset.available)")
        self.assertEqual(ref, ["no"])

    def test_vc3_no_recorded_differences(self):
        self.pair(40, 40)  # same-version comparison stays the server's existing behaviour
        self.click("#ver-compare")
        self.settled()
        if self.state() == "ready":
            self.assertEqual(self.text(f"{DIFF} pre"), "No recorded differences.")
        else:
            self.assertEqual(len(self.alerts()), 1)  # a server refusal is shown as a failure, never as "no differences"

    def test_vc9_empty_differences_valid_for_every_kind(self):
        got = {k: self.js(f"verCmpProblem({json.dumps(k)}, {json.dumps({'kind': k, 'a': 'x', 'b': 'y', 'differences': d, 'permissions_now': NO_PERM})}, {{a: 'x', b: 'y'}})")
               for k, d in EMPTY.items()}
        self.assertEqual(got, {k: None for k in EMPTY})
        bad = {  # malformed known parts, per kind
            "plan": dict(EMPTY["plan"], sections=dict(EMPTY["plan"]["sections"], cards=[])),
            "direction": dict(EMPTY["direction"], note={"words": "x"}),
            "board": dict(EMPTY["board"], items={"added": []}),
            "brand": {"fields": []},
        }
        got = {k: self.js(f"verCmpProblem({json.dumps(k)}, {json.dumps({'kind': k, 'a': 'x', 'b': 'y', 'differences': d, 'permissions_now': NO_PERM})}, {{a: 'x', b: 'y'}})")
               for k, d in bad.items()}
        self.assertEqual({k: x for k, x in got.items() if not x}, {})

    def test_vc9_valid_empty_plan_answer_shows_no_recorded_differences(self):
        self.pair(30, 31)
        self.fake({"kind": "plan", "a": self.addr(30), "b": self.addr(31), "differences": EMPTY["plan"], "permissions_now": NO_PERM})
        self.click("#ver-compare")
        self.ready()
        self.assertEqual(self.text(f"{DIFF} pre"), "No recorded differences.")

    # ---- VC6
    def test_vc6_failed_then_selection_change_is_idle(self):
        self.pair(30, 31)
        self.fake("null")
        self.click("#ver-compare")
        self.settled()
        self.assertEqual((self.state(), len(self.alerts())), ("failed", 1))
        self.choose("#ver-b", self.addr(32))
        self.assertEqual((self.state(), self.alerts(), self.heading()), ("idle", [], ""))
        self.assertEqual(self.js("window.__ncmp"), 1)

    def test_vc6_failed_survives_repaint_with_same_pair(self):
        self.pair(30, 31)
        self.hold("/compare?")
        self.click("#ver-compare")
        self.held(1)
        self.release("%4031", fail=True)
        self.assertEqual(self.state(), "failed")
        self.click("#ver-older")  # repaint; both selected values stay
        self.br.wait("document.querySelectorAll('[data-testid=ver-list] > li').length === 53")
        self.assertEqual((self.state(), self.alerts()), ("failed", ["held failure"]))

    # ---- VC7
    def stale_now(self):
        self.assertEqual(self.state(), "stale-owner")
        self.assertEqual(self.heading(), "")
        self.assertEqual(self.js(f"document.querySelectorAll('{DIFF} pre, [data-testid=ver-cmp-permissions]').length"), 0)
        self.assertTrue(self.js("document.querySelector('#ver-compare').disabled"))
        self.assertIn("reopen Versions", self.text(STATUS))

    def test_vc7_ready_invalidated_by_real_navigation(self):
        self.click("#ver-compare")
        self.ready()
        self.js("location.hash = '#/brands'")
        self.br.wait(f"document.querySelector('{STATUS}').dataset.state === 'stale-owner'")
        self.stale_now()
        self.assertEqual(self.js("window.__ncmp"), 1)
        self.assertEqual(self.js("window.__errs"), [])

    def test_vc7_pending_invalidated_by_real_workspace_switch(self):
        self.hold("/compare?")
        self.click("#ver-compare")
        self.held(1)
        self.js(f"setWorkspace({json.dumps(self.a.B)})")  # the real switch increments wsEpoch
        self.stale_now()  # at once, before the answer arrives
        self.js("window.__held.splice(0).forEach(x => x.go(false))")
        self.br.pump(0.6)
        self.stale_now()
        self.assertEqual(self.js("window.__errs"), [])

    def test_vc7_same_route_refresh_as_after_restore(self):
        # Restore calls reloadList() then route() on the same hash; route() alone is the ownership change (restore code untouched).
        self.click("#ver-compare")
        self.ready()
        self.js("route()")
        self.stale_now()

    def test_vc7_close_unregisters_listener(self):
        n = self.js("ownerWatchers.size")
        self.assertGreaterEqual(n, 1)
        self.js("document.querySelector('dialog[data-testid=versions]').close()")
        self.br.wait("!document.querySelector('dialog[data-testid=versions]')")
        self.assertEqual(self.js("ownerWatchers.size"), n - 1)
        self.js("route()")
        self.br.pump(0.4)
        self.assertEqual(self.js("document.querySelectorAll('dialog').length"), 0)
        self.assertEqual(self.js("window.__errs"), [])

    # ---- VC4
    def test_vc4_view_paging_unchanged_and_nothing_written(self):
        self.click("#ver-compare")
        self.ready()
        self.click(f"[data-view='{self.addr(45)}']")
        self.br.wait("(document.querySelector('[data-testid=ver-view] h4') || {innerText: ''}).innerText.includes('revision 45 ')")
        self.click("#ver-older")
        self.br.wait("document.querySelectorAll('[data-testid=ver-list] > li').length === 53")
        self.assertEqual(self.state(), "ready")  # options repainted with the same selection: the result stays valid
        self.assertEqual(B3.Connected.records(self), Compare.before)


if __name__ == "__main__":
    unittest.main()
