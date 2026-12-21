"""CW-PARALLEL-OFFER-CONTINUITY-01/02 (docs/OFFER_CONTINUITY_ACCEPTANCE.md OC1–OC13, R1–R12) in headless Google Chrome (tests/cdp.py).

AUTHORED, NOT EXECUTED (source-only package; no runtime admission). Real server with the TEST FIXTURE runtime (NOT AI); fictional
data only. Server facts (rows, ai_requests, bridge turns) are read from the database; network failures and delays are INJECTED by
wrapping window.fetch in the page and are labelled as injected in each case.
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import CHROME  # noqa: E402
from test_f3d import FIX, S2, S3, F3dBase, f31  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402

# Injected transport faults (page only). `lose` lets the real request reach the server, then drops the answer.
# `hold` delays the answer of matching requests until __ocRelease() is called; `fake` answers WITHOUT reaching the server;
# `holdfake` answers an injected body after __ocRelease(). __ocSettled counts held answers handed back (a later task than release).
FAULTS = """
window.__ocReal = window.__ocReal || window.fetch;
window.__ocRule = null; window.__ocQueue = []; window.__ocPosts = []; window.__ocSettled = 0;
window.__ocRelease = () => { const q = window.__ocQueue; window.__ocQueue = []; q.forEach(f => f()); };
window.fetch = async (u, o) => {
  const r = window.__ocRule;
  if (o && o.method && o.method !== 'GET') window.__ocPosts.push(String(u));  // every page mutation attempt, observed in the page
  if (r && String(u).includes(r.path) && (!o || (o.method || 'GET') === r.method)) {
    if (r.once) window.__ocRule = null;
    if (r.kind === 'lose') { await window.__ocReal(u, o); throw new TypeError('Failed to fetch (injected)'); }
    if (r.kind === 'hold') { const res = await window.__ocReal(u, o); await new Promise(f => window.__ocQueue.push(f)); setTimeout(() => { window.__ocSettled += 1; }, 0); return res; }
    if (r.kind === 'fake') return new Response(JSON.stringify(r.body), { status: r.status || 200, headers: { 'Content-Type': 'application/json' } });
    if (r.kind === 'holdfake') { await new Promise(f => window.__ocQueue.push(f)); setTimeout(() => { window.__ocSettled += 1; }, 0); return new Response(JSON.stringify(r.body), { status: 200, headers: { 'Content-Type': 'application/json' } }); }
    if (r.kind === 'body') { await window.__ocReal(u, o); return new Response(JSON.stringify(r.body), { status: 201, headers: { 'Content-Type': 'application/json' } }); }
    if (r.kind === 'status') return new Response(JSON.stringify({ error: 'injected ' + r.status }), { status: r.status, headers: { 'Content-Type': 'application/json' } });
  }
  return window.__ocReal(u, o);
};
"""


def offer_spec(key="plan:shot_list", reason="film the pour on Tuesday", requests=None):
    case = next(c for c in FIX["cases"] if c["id"] == "S24")
    spec = json.loads(json.dumps(case["turns"][0]["reply"]))
    spec["capabilities"] = [{"key": key, "reason": reason}]
    if requests is not None:
        spec["needs"] = requests
    return case["turns"][0]["text"], spec


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class OfferContinuity(F3dBase, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.br = Browser(width=1400, height=1000)

    @classmethod
    def tearDownClass(cls):
        cls.br.close()
        super().tearDownClass()

    def js(self, expr):
        return self.br.eval(expr)

    def q(self, sel):
        return f"document.querySelector({json.dumps(sel)})"

    def open(self, cid, b=None):
        b = b or self.A
        self.br.navigate(new_link(self.tmp / "data"))
        self.br.wait("document.querySelector('#nav a') && document.body.dataset.workspace")
        if self.js("document.body.dataset.workspace") != b:
            self.js(f"switchWorkspace({json.dumps(b)}, '#/brands')")
            self.br.wait_route("#/brands")
        h = f"#/partner?brand={b}&project={self.pA}&conv={cid}"
        self.js(f"location.hash = {json.dumps(h)}")
        self.br.wait_route(h)
        self.br.wait("document.querySelector('[data-testid=msg-offers]')")
        self.js(FAULTS)

    def rows(self, cid):
        return [dict(r) for r in self.db().execute("SELECT id, role, assistance, status FROM messages WHERE conversation_id=? ORDER BY rowid", (cid,))]

    def calls(self):
        return self.db().execute("SELECT count(*) FROM ai_requests").fetchone()[0]

    def offered(self, words=None):
        text, spec = offer_spec()
        cid = self.conv(project=self.pA)
        self.queue(f31(spec))
        self.say(cid, words or text)
        return cid, text

    def shots_reply(self):
        self.queue(json.dumps({"request_id": "{request_id}", "summary": "Fixture shots (not AI).", "ops": [
            {"id": "op1", "op": "add", "section": "shots", "item": {"scene": S2, "framing": "Close-up", "movement": "Static (tripod)",
                                                                    "subject": "Fixture pour (fictional)", "duration_s": 2, "assets": "", "notes": ""}}]}))

    # OC2/OC4/OC7: a real fixture offer is sent once; the redraw comes from the server
    def test_oc_offer_sends_once_and_redraws(self):
        cid, _ = self.offered()
        self.open(cid)
        n0, r0 = self.calls(), len(self.rows(cid))
        self.shots_reply()
        self.js("const b = " + self.q("[data-testid=offer-propose]") + "; b.click(); b.click();")  # second click ignored
        self.br.wait(f"document.querySelectorAll('[data-role=user]').length >= 2 || {self.q('[data-testid=scope-confirm]')} || {self.q('[data-testid=scope-ambiguous]')}")
        if self.js(f"!!{self.q('[data-testid=scope-confirm]')}"):
            self.js("const s = " + self.q("[data-testid=scope-send]") + "; s.click(); s.click();")
        self.br.wait("document.querySelectorAll('[data-role=user]').length >= 2")
        rows = self.rows(cid)
        self.assertEqual(len([r for r in rows if r["role"] == "user"]), 2)
        self.assertEqual(len(rows) - r0, 2)  # one user row and one reply row, observed in the database
        self.assertEqual(self.calls(), n0 + 1)

    # OC4: cancel and reword send nothing; a later deliberate choice still works
    def test_oc_cancel_and_reword_send_nothing(self):
        cid, _ = self.offered("Only change shot 1's framing to a close-up; film the pour on Tuesday")
        self.open(cid)
        n0, r0 = self.calls(), len(self.rows(cid))
        self.js(self.q("[data-testid=offer-propose]") + ".click()")
        self.br.wait(f"{self.q('[data-testid=scope-confirm]')} || {self.q('[data-testid=scope-ambiguous]')}")
        self.js("[...document.querySelectorAll('[data-testid=scope-confirm] button, [data-testid=scope-ambiguous] button')].find(b => b.textContent === 'Cancel').click()")
        self.assertFalse(self.js(self.q("[data-testid=offer-propose]") + ".disabled"))
        self.js(self.q("[data-testid=offer-propose]") + ".click()")
        self.br.wait(f"{self.q('[data-testid=scope-confirm]')} || {self.q('[data-testid=scope-ambiguous]')}")
        if self.js(f"!!{self.q('[data-testid=scope-reword]')}"):
            self.js(self.q("[data-testid=scope-reword]") + ".click()")
            self.assertTrue(self.js(f"!!{self.q('[data-testid=offer-reword-note]')}"))
        else:
            self.js("[...document.querySelectorAll('[data-testid=scope-confirm] button')].find(b => b.textContent === 'Cancel').click()")
        self.assertFalse(self.js(self.q("[data-testid=offer-propose]") + ".disabled"))
        self.assertEqual((self.calls(), len(self.rows(cid))), (n0, r0))

    # OC3: a malformed preview (INJECTED body) never sends, not even as a whole-task request
    def test_oc_malformed_preview_never_sends(self):
        cid, _ = self.offered()
        self.open(cid)
        n0, r0 = self.calls(), len(self.rows(cid))
        self.js("window.__ocRule = {path: '/scope-preview', method: 'POST', kind: 'body', once: true, body: {narrowing: true, scope: {targets: [{section: 'scenes', id: 1}]}, ambiguous: [], description: 'x'}}")
        self.js(self.q("[data-testid=offer-propose]") + ".click()")
        self.br.wait(f"!!{self.q('[data-testid=offer-preview-invalid]')}")
        self.assertEqual((self.calls(), len(self.rows(cid))), (n0, r0))
        self.assertFalse(self.js(self.q("[data-testid=offer-propose]") + ".disabled"))

    # OC1/OC2: a delayed preview (INJECTED hold) for an old view renders nothing after the route changes
    def test_oc_delayed_preview_after_navigation_is_inert(self):
        cid, _ = self.offered()
        self.open(cid)
        n0, r0 = self.calls(), len(self.rows(cid))
        self.js("window.__ocRule = {path: '/scope-preview', method: 'POST', kind: 'hold', once: true}")
        self.js(self.q("[data-testid=offer-propose]") + ".click()")
        self.br.wait("window.__ocQueue.length === 1")
        self.js(f"location.hash = '#/partner?brand={self.A}'")
        self.br.wait_route(f"#/partner?brand={self.A}")
        self.js("window.__ocRelease()")
        self.br.wait("window.__ocQueue.length === 0")
        self.assertFalse(self.js(f"!!{self.q('[data-testid=scope-confirm]')} || !!{self.q('[data-testid=offer-sending]')}"))
        self.assertEqual((self.calls(), len(self.rows(cid))), (n0, r0))

    # OC10/OC11/OC12: a LOST answer (INJECTED after the real fixture commit) stays uncertain; inspection reads only; repeat needs consent
    def test_oc_lost_offer_response_is_uncertain(self):
        cid, _ = self.offered()
        self.open(cid)
        self.shots_reply()
        n0 = self.calls()
        self.js("window.__ocRule = {path: '/messages', method: 'POST', kind: 'lose', once: true}")
        self.js(self.q("[data-testid=offer-propose]") + ".click()")
        self.br.wait(f"{self.q('[data-testid=scope-confirm]')} || {self.q('[data-testid=oc-uncertain]')}")
        if self.js(f"!!{self.q('[data-testid=scope-send]')}"):
            self.js(self.q("[data-testid=scope-send]") + ".click()")
        self.br.wait(f"!!{self.q('[data-testid=oc-uncertain]')}")
        stored = self.rows(cid)
        self.assertEqual(self.calls(), n0 + 1)  # server fact: the request was stored and the fixture called
        self.assertTrue(self.js(self.q("[data-testid=offer-propose]") + ".disabled"))  # no implicit retry, block locked
        self.js(self.q("[data-testid=oc-inspect]") + ".click()")
        self.br.wait(f"!!{self.q('[data-testid=oc-observed]')}")
        self.assertEqual(self.js(self.q("[data-testid=oc-observed]") + ".dataset.match"), "1")
        self.assertTrue(self.js(self.q("[data-testid=oc-repeat]") + ".disabled"))
        self.assertEqual((self.calls(), len(self.rows(cid))), (n0 + 1, len(stored)))  # inspection is read-only

    # OC10: a 429 (INJECTED status) is a definitive refusal before storing; the block is freed
    def test_oc_429_frees_the_block(self):
        cid, _ = self.offered()
        self.open(cid)
        self.js("window.__ocRule = {path: '/messages', method: 'POST', kind: 'status', status: 429, once: true}")
        self.js(self.q("[data-testid=offer-propose]") + ".click()")
        self.br.wait(f"{self.q('[data-testid=scope-confirm]')} || {self.q('[role=alert]')}")
        if self.js(f"!!{self.q('[data-testid=scope-send]')}"):
            self.js(self.q("[data-testid=scope-send]") + ".click()")
        self.br.wait(f"!!{self.q('[data-testid=offer-result] .error')}")
        self.assertFalse(self.js(f"!!{self.q('[data-testid=oc-uncertain]')}"))
        self.assertFalse(self.js(self.q("[data-testid=offer-propose]") + ".disabled"))

    # OC7: a foreign answer (INJECTED body of another conversation) is never treated as success
    def test_oc_foreign_answer_is_not_success(self):
        cid, _ = self.offered()
        other = self.conv(project=self.pA)
        self.open(cid)
        self.shots_reply()
        foreign = self.call("GET", f"/api/brands/{self.A}/conversations/{other}")[1]
        self.js(f"window.__ocRule = {{path: '/messages', method: 'POST', kind: 'body', once: true, body: {json.dumps(foreign)}}}")
        self.js(self.q("[data-testid=offer-propose]") + ".click()")
        self.br.wait(f"{self.q('[data-testid=scope-send]')} || {self.q('[data-testid=oc-uncertain]')}")
        if self.js(f"!!{self.q('[data-testid=scope-send]')}"):
            self.js(self.q("[data-testid=scope-send]") + ".click()")
        self.br.wait(f"!!{self.q('[data-testid=oc-uncertain]')}")
        self.assertEqual(self.js("document.querySelector('[data-testid=oc-uncertain]').dataset.kind"), "offer")

    def context_conv(self, consult=False):
        M = FIX["more_context"]
        spec = {"intent": "general", "help_level": "discuss", "deliverable": "", "exclusions": [], "constraints": [], "user_material": [],
                "needs": M["needs"], "reply": "Which version of the scene do you mean? (fixture, not AI)", "deliverables": [],
                "capabilities": [{"key": "plan:script", "reason": "pacing of the coffee scene"}]}
        cid = self.conv(project=self.pA)
        a, _, _ = self.turn(cid, M["text"], spec, "integrated", consult=consult)
        return cid, a, spec

    # OC5/OC8: actual more-context selection is frozen; consultation stays; the new reply names this request
    def test_oc_more_context_frozen_refs_and_consult(self):
        cid, a, spec = self.context_conv(consult=True)
        self.open(cid)
        self.assertTrue(self.js(f"!!{self.q('[data-testid=more-context-consult]')}"))
        self.queue(f31(dict(spec, needs=[], capabilities=[], reply="With the full scene (fixture, not AI).")))
        self.js("window.__ocRule = {path: '/more-context', method: 'POST', kind: 'hold', once: true}")
        self.js(self.q("[data-testid=more-context]") + ".click()")
        self.br.wait("window.__ocQueue.length === 1")
        self.assertTrue(self.js("[...document.querySelectorAll('[data-testid=msg-more-context] input')].every(x => x.disabled)"))
        self.assertTrue(self.js(self.q("[data-testid=offer-propose]") + "?.disabled ?? true"))  # OC2 across offers and context
        self.js("window.__ocRelease()")
        self.br.wait("document.querySelectorAll('[data-role=assistant]').length >= 2")
        last = self.db().execute("SELECT usage FROM messages WHERE conversation_id=? AND role='assistant' ORDER BY rowid DESC LIMIT 1", (cid,)).fetchone()[0]
        u = json.loads(last)
        self.assertEqual((u["more_context_of"], u["more_context_refs"]), (a["id"], [S3]))
        self.assertEqual(len([r for r in self.rows(cid) if r["role"] == "user"]), 1)  # no new user row

    # OC10/OC11: a LOST more-context answer (INJECTED) stays uncertain; inspection finds the matching reply; no retransmit
    def test_oc_more_context_lost_answer(self):
        cid, a, spec = self.context_conv()
        self.open(cid)
        self.queue(f31(dict(spec, needs=[], capabilities=[], reply="Second reply (fixture, not AI).")))
        n0 = self.calls()
        self.js("window.__ocRule = {path: '/more-context', method: 'POST', kind: 'lose', once: true}")
        self.js(self.q("[data-testid=more-context]") + ".click()")
        self.br.wait(f"!!{self.q('[data-testid=oc-uncertain]')}")
        self.js(self.q("[data-testid=oc-inspect]") + ".click()")
        self.br.wait(f"!!{self.q('[data-testid=oc-observed]')}")
        self.assertEqual(self.js(self.q("[data-testid=oc-observed]") + ".dataset.match"), "1")
        self.assertEqual(self.calls(), n0 + 1)

    # OC9: a manual bridge reply's records request gives a validated package in this panel; no model call
    def test_oc_bridge_package_validated_in_panel(self):
        M = FIX["more_context"]
        spec = {"intent": "general", "help_level": "discuss", "deliverable": "", "exclusions": [], "constraints": [], "user_material": [],
                "needs": M["needs"], "reply": "Which version? (fixture, not AI)", "deliverables": [], "capabilities": []}
        cid = self.conv(project=self.pA)
        a, refusal, _ = self.turn(cid, M["text"], spec, "bridge")
        self.assertIsNone(refusal)
        self.open(cid)
        n0 = self.calls()
        self.js(self.q("[data-testid=more-context]") + ".click()")
        self.br.wait(f"{self.q('[data-testid=oc-bridge]')} || {self.q('[data-testid=oc-uncertain]')}")
        tid = self.js(self.q("[data-testid=oc-bridge]") + ".dataset.turn")
        pkg = self.db().execute("SELECT package FROM bridge_turns WHERE id=?", (tid,)).fetchone()[0]
        self.assertEqual(self.js(self.q("[data-testid=oc-bridge-package]") + ".value"), pkg)
        self.assertEqual(self.calls(), n0)
        self.assertNotIn("reload to copy", self.js(self.q("[data-testid=oc-bridge]") + ".textContent"))

    # OC9: a malformed bridge receipt (INJECTED body) is never shown as a package
    def test_oc_bridge_malformed_receipt(self):
        M = FIX["more_context"]
        spec = {"intent": "general", "help_level": "discuss", "deliverable": "", "exclusions": [], "constraints": [], "user_material": [],
                "needs": M["needs"], "reply": "Which version? (fixture, not AI)", "deliverables": [], "capabilities": []}
        cid = self.conv(project=self.pA)
        self.turn(cid, M["text"], spec, "bridge")
        self.open(cid)
        self.js("window.__ocRule = {path: '/bridge', method: 'POST', kind: 'body', once: true, body: {turn: {id: 'bt_x'}, package: 'p'}}")
        self.js(self.q("[data-testid=more-context]") + ".click()")
        self.br.wait(f"!!{self.q('[data-testid=oc-uncertain]')}")
        self.assertFalse(self.js(f"!!{self.q('[data-testid=oc-bridge-package]')}"))
        self.assertTrue(self.js(self.q("[data-testid=more-context]") + ".disabled"))

    # ---------- CW-PARALLEL-OFFER-CONTINUITY-02 (R1–R12); authored, NOT executed ----------
    def posts(self, part=""):
        return self.js(f"window.__ocPosts.filter(u => u.includes({json.dumps(part)})).length")

    def settle(self, n=1):  # an actual continuation: the held answer was handed back and later tasks ran
        self.br.wait(f"window.__ocSettled >= {n}")
        self.js("window.__ocT = performance.now()")
        self.br.wait("performance.now() - window.__ocT > 250")

    def start_offer(self):
        self.js(self.q("[data-testid=offer-propose]") + ".click()")

    # R1: a retained control from a redrawn view (detached) and a still-attached control after a route change (INJECTED nav) start nothing
    def test_oc02_detached_and_stale_attached_controls(self):
        cid, _ = self.offered()
        self.open(cid)
        self.js("window.__old = " + self.q("[data-testid=offer-propose]"))
        self.js("route()")  # same view drawn again: the retained control is detached
        self.br.wait("!window.__old.isConnected && !!" + self.q("[data-testid=offer-propose]"))
        self.js(FAULTS)
        self.js("window.__old.click()")
        self.assertEqual(self.posts(), 0)
        self.js("state.nav += 1")  # INJECTED: the attached control now belongs to an older route
        self.start_offer()
        self.assertEqual(self.posts(), 0)
        self.assertEqual(self.js(self.q("[data-testid=msg-offers]") + ".dataset.ocPhase"), "idle")

    # R1: a real send settles late (INJECTED hold) after navigation; nothing is drawn or routed by the old view; the row is a server fact
    def test_oc02_late_settlement_after_navigation(self):
        cid, _ = self.offered()
        self.open(cid)
        self.shots_reply()
        r0 = len(self.rows(cid))
        self.js("window.__ocRule = {path: '/messages', method: 'POST', kind: 'hold', once: true}")
        self.start_offer()
        self.br.wait(f"window.__ocQueue.length === 1 || !!{self.q('[data-testid=scope-send]')}")
        if self.js(f"!!{self.q('[data-testid=scope-send]')}"):
            self.js(self.q("[data-testid=scope-send]") + ".click()")
            self.br.wait("window.__ocQueue.length === 1")
        dest = f"#/partner?brand={self.A}"
        self.js(f"location.hash = {json.dumps(dest)}")
        self.br.wait_route(dest)
        self.js("window.__ocRelease()")
        self.settle()
        self.assertEqual(self.js("location.hash"), dest)
        self.assertFalse(self.js(f"!!{self.q('[data-testid=oc-uncertain]')}"))
        self.assertGreater(len(self.rows(cid)), r0)  # server fact: stored before the answer was handed back

    # R2: a click refused while the block is busy freezes nothing; the next deliberate click reads the current ticks
    def test_oc02_fresh_refs_after_refused_begin(self):
        cid, a, spec = self.context_conv()
        self.open(cid)
        amb = {"scope": None, "description": "", "ambiguous": ["injected reason"], "narrowing": True, "mentions": []}
        self.js(f"window.__ocRule = {{path: '/scope-preview', method: 'POST', kind: 'holdfake', once: true, body: {json.dumps(amb)}}}")
        self.start_offer()
        self.br.wait("window.__ocQueue.length === 1")
        self.js(self.q("[data-testid=more-context]") + ".click()")  # refused: busy
        self.js("window.__ocRelease()")
        self.settle()
        self.js("[...document.querySelectorAll('[data-testid=scope-ambiguous] button')].find(b => b.textContent === 'Cancel').click()")
        self.js("document.querySelectorAll('[data-testid=msg-more-context] input').forEach(x => { x.checked = false; })")
        self.js(self.q("[data-testid=more-context]") + ".click()")
        self.assertTrue(self.js(f"!!{self.q('[data-testid=more-context-none]')}"))
        self.assertEqual(self.posts("/more-context"), 0)

    # R3/OC4: a real narrow preview sends the exact scope; a widen needs scopeChoice's acknowledgement (real fixture server)
    def test_oc02_narrow_and_acknowledged_widen(self):
        for widen in (False, True):
            cid, _ = self.offered("Only change shot 1's framing to a close-up; film the pour on Tuesday")
            self.open(cid)
            self.shots_reply()
            self.start_offer()
            self.br.wait(f"!!{self.q('[data-testid=scope-confirm]')} || !!{self.q('[data-testid=scope-ambiguous]')}")
            if widen:
                self.js(self.q("[data-testid=scope-send-unscoped]") + ".click()")  # disabled until acknowledged
                self.assertEqual(self.posts("/messages"), 0)
                self.js("const a = " + self.q("[data-testid=scope-widen-ack]") + "; a.checked = true; a.dispatchEvent(new Event('change'))")
                self.js(self.q("[data-testid=scope-send-unscoped]") + ".click()")
            elif self.js(f"!!{self.q('[data-testid=scope-send]')}"):
                self.js(self.q("[data-testid=scope-send]") + ".click()")
            else:
                continue  # the real reading was ambiguous: recorded as not covering the narrow path
            self.br.wait("document.querySelectorAll('[data-role=user]').length >= 2")
            self.assertEqual(self.posts("/messages"), 1)

    # Held reply and an ineligible runtime show no offer button (INJECTED synthetic conversation object rendered by offersBlock)
    def test_oc02_held_and_ineligible_show_no_action(self):
        cid, _ = self.offered()
        self.open(cid)
        conv = self.call("GET", f"/api/brands/{self.A}/conversations/{cid}")[1]
        n = self.js(f"""(() => {{ const conv = {json.dumps(conv)}; const m = conv.messages[conv.messages.length - 1];
          const held = offersBlock({json.dumps(self.A)}, conv, {{...m, hold: {{state: 'held'}}}});
          conv.runtime = {{...conv.runtime, integrated: true, eligibility: {{routes: {{proposal: {{allowed: false, reason: 'not eligible (injected)'}}}}}}}};
          const inel = offersBlock({json.dumps(self.A)}, conv, m);
          return [held ? held.querySelectorAll('[data-testid=offer-propose]').length : 0,
                  inel ? inel.querySelectorAll('[data-testid=offer-propose]').length : 0,
                  inel ? inel.querySelectorAll('[data-testid=offer-not-eligible]').length : 0]; }})()""")
        self.assertEqual(n, [0, 0, 1])

    # R3: malformed or self-contradictory previews (INJECTED, never reach the server) offer no action and send nothing
    def test_oc02_contradictory_previews(self):
        sc = {"section": "scenes", "id": "sc_abc", "fields": ["title"]}
        bad = [
            {"scope": None, "description": "", "ambiguous": [], "narrowing": True, "mentions": []},
            {"scope": {"targets": [sc]}, "description": "Only scene 1", "ambiguous": [], "narrowing": False, "mentions": []},
            {"scope": {"targets": [sc]}, "description": "Only scene 1", "ambiguous": ["x"], "narrowing": True, "mentions": ["scene 1"]},
            {"scope": {"targets": [sc]}, "description": "", "ambiguous": [], "narrowing": True, "mentions": ["scene 1"]},
            {"scope": {"targets": [sc]}, "description": "Only scene 1", "ambiguous": [], "narrowing": True},
            {"scope": {"targets": [{"section": "shots", "id": "sh_a", "fields": ["framing", "framing"]}]}, "description": "Only shot 1", "ambiguous": [], "narrowing": True, "mentions": ["shot 1"]},
            {"scope": {"targets": [{"section": "shots", "id": "sh_a", "fields": ["voiceover"]}]}, "description": "Only shot 1", "ambiguous": [], "narrowing": True, "mentions": ["shot 1"]},
            {"scope": {"targets": [{"section": "shots", "id": "sh_a", "fields": ["framing"]}] * 2}, "description": "Only shot 1", "ambiguous": [], "narrowing": True, "mentions": ["shot 1", "shot 1"]},
            {"scope": {"targets": [{"section": "shots", "id": f"sh_{k}", "fields": ["framing"]} for k in range(21)]}, "description": "Only", "ambiguous": [], "narrowing": True, "mentions": [f"shot {k + 1}" for k in range(21)]},
            {"scope": {"targets": [{"section": "shots", "id": "SH-1", "fields": ["framing"]}]}, "description": "Only shot 1", "ambiguous": [], "narrowing": True, "mentions": ["shot 1"]},
        ]
        cid, _ = self.offered()  # task shot_list; scenes are outside it
        for body in bad:
            self.open(cid)
            self.js(f"window.__ocRule = {{path: '/scope-preview', method: 'POST', kind: 'fake', once: true, body: {json.dumps(body)}}}")
            self.start_offer()
            self.br.wait(f"!!{self.q('[data-testid=offer-preview-invalid]')}")
            self.assertFalse(self.js(f"!!{self.q('[data-testid=scope-send]')} || !!{self.q('[data-testid=scope-send-unscoped]')}"))
            self.assertEqual(self.posts("/messages"), 0)

    # R4/R5: foreign, duplicate-id, out-of-scope and missing-prior-row answers (INJECTED, server not reached) are never success
    def test_oc02_offer_receipts_refused(self):
        cid, text = self.offered()
        conv = self.call("GET", f"/api/brands/{self.A}/conversations/{cid}")[1]
        last = conv["messages"][-1]
        row = {**conv["messages"][0], "id": "ms_00000000000000aa", "assistance": "propose", "task": "shot_list", "status": "stored",
               "grounding": {"offer": {"reply_message_id": last["id"], "key": "plan:shot_list"}}}
        cases = {
            "duplicate": {**conv, "messages": conv["messages"] + [row, row]},
            "foreign_row": {**conv, "messages": conv["messages"] + [{**row, "brand_id": "br_0000000000000000"}]},
            "missing_prior": {**conv, "messages": conv["messages"][1:] + [row]},
            "bad_status": {**conv, "messages": conv["messages"] + [{**row, "status": "done"}]},
            "two_users": {**conv, "messages": conv["messages"] + [row, {**row, "id": "ms_00000000000000ab"}]},
        }
        for name, body in cases.items():
            self.open(cid)  # real preview (stores nothing); the send is answered by the INJECTED body without reaching the server
            self.js(f"window.__ocRule = {{path: '/messages', method: 'POST', kind: 'fake', once: true, body: {json.dumps(body)}}}")
            self.start_offer()
            self.br.wait(f"!!{self.q('[data-testid=scope-send]')} || !!{self.q('[data-testid=oc-uncertain]')}")
            if self.js(f"!!{self.q('[data-testid=scope-send]')}"):
                self.js(self.q("[data-testid=scope-send]") + ".click()")
            self.br.wait(f"!!{self.q('[data-testid=oc-uncertain]')}")
            self.assertEqual(self.js(self.q("[data-testid=oc-uncertain]") + ".dataset.kind"), "offer", name)

    # R6: context zero (honest), multiple and malformed answers (INJECTED, server not reached)
    def test_oc02_context_zero_multiple_malformed(self):
        cid, a, spec = self.context_conv(consult=True)
        conv = self.call("GET", f"/api/brands/{self.A}/conversations/{cid}")[1]
        reply = {**a, "id": "ms_00000000000000c1", "assistance": "discuss", "task": None, "status": "ok", "grounding": None,
                 "usage": {"more_context_of": a["id"], "more_context_refs": [S3]}}
        lost_consult = [{**x, "grounding": {**(x.get("grounding") or {}), "consult_only": False}} if x["role"] == "user" else x for x in conv["messages"]]
        cases = [("zero", conv, "more-context-no-reply"),
                 ("multiple", {**conv, "messages": conv["messages"] + [reply, {**reply, "id": "ms_00000000000000c2"}]}, "oc-uncertain"),
                 ("malformed", {**conv, "messages": "x"}, "oc-uncertain"),
                 ("consult_lost", {**conv, "messages": lost_consult}, "oc-uncertain")]
        for name, body, want in cases:
            self.open(cid)
            self.js(f"window.__ocRule = {{path: '/more-context', method: 'POST', kind: 'fake', once: true, body: {json.dumps(body)}}}")
            self.js(self.q("[data-testid=more-context]") + ".click()")
            self.br.wait(f"!!{self.q('[data-testid=more-context-no-reply]')} || !!{self.q('[data-testid=oc-uncertain]')}")
            self.assertTrue(self.js(f"!!{self.q(f'[data-testid={want}]')}"), name)
        self.assertNotIn("AI was called", self.js(self.q("[data-testid=more-context-no-reply]") + "?.textContent || ''"))

    # R7: manual bridge receipts with a wrong turn, an old user row, other refs or a package mismatch (INJECTED); the real one reads back
    def test_oc02_bridge_receipts_and_readback(self):
        M = FIX["more_context"]
        spec = {"intent": "general", "help_level": "discuss", "deliverable": "", "exclusions": [], "constraints": [], "user_material": [],
                "needs": M["needs"], "reply": "Which version? (fixture, not AI)", "deliverables": [], "capabilities": []}
        cid = self.conv(project=self.pA)
        self.turn(cid, M["text"], spec, "bridge")
        conv = self.call("GET", f"/api/brands/{self.A}/conversations/{cid}")[1]
        pkg = "fixture package (not AI)"
        turn = {"id": "bt_00000000000000d1", "brand_id": self.A, "conversation_id": cid, "user_message_id": "ms_00000000000000d1",
                "status": "open", "reply_message_id": None, "imports": [], "package": pkg, "package_bytes": len(pkg.encode()),
                "package_sha256": "0" * 64}
        bad = {"wrong_conv": {"turn": {**turn, "conversation_id": "cv_0000000000000000"}, "package": pkg},
               "old_user": {"turn": {**turn, "user_message_id": conv["messages"][0]["id"]}, "package": pkg},
               "package_mismatch": {"turn": turn, "package": pkg + "x"},
               "bytes_wrong": {"turn": {**turn, "package_bytes": 1}, "package": pkg},
               "hash_wrong": {"turn": turn, "package": pkg},  # digest computed in the browser differs from zeros
               "extra_key": {"turn": turn, "package": pkg, "x": 1}}
        for name, body in bad.items():
            self.open(cid)
            self.js(f"window.__ocRule = {{path: '/bridge', method: 'POST', kind: 'fake', once: true, body: {json.dumps(body)}}}")
            self.js(self.q("[data-testid=more-context]") + ".click()")
            self.br.wait(f"!!{self.q('[data-testid=oc-uncertain]')} || !!{self.q('[data-testid=oc-bridge]')}")
            self.assertFalse(self.js(f"!!{self.q('[data-testid=oc-bridge-package]')}"), name)
        self.open(cid)  # the real fixture route: validated package, then an explicit read-only check of the stored message
        n0 = self.calls()
        self.js(self.q("[data-testid=more-context]") + ".click()")
        self.br.wait(f"!!{self.q('[data-testid=oc-bridge]')}")
        self.assertEqual(self.js(self.q("[data-testid=oc-bridge]") + ".dataset.hash"), "checked")
        p0 = self.posts()
        self.js(self.q("[data-testid=oc-bridge-check-btn]") + ".click()")
        self.br.wait(f"!!{self.q('[data-testid=oc-bridge-check-result]')}")
        self.assertEqual(self.js(self.q("[data-testid=oc-bridge-check-result]") + ".dataset.ok"), "1")
        self.assertEqual((self.posts(), self.calls()), (p0, n0))

    # R9: a prior acknowledgement is void while a fresh read is pending (INJECTED hold) and after a failed read (INJECTED 500)
    def test_oc02_stale_ack_during_and_after_read(self):
        cid, _ = self.offered()
        self.open(cid)
        self.shots_reply()
        self.js("window.__ocRule = {path: '/messages', method: 'POST', kind: 'lose', once: true}")
        self.start_offer()
        self.br.wait(f"!!{self.q('[data-testid=scope-send]')} || !!{self.q('[data-testid=oc-uncertain]')}")
        if self.js(f"!!{self.q('[data-testid=scope-send]')}"):
            self.js(self.q("[data-testid=scope-send]") + ".click()")
        self.br.wait(f"!!{self.q('[data-testid=oc-uncertain]')}")
        self.js(self.q("[data-testid=oc-inspect]") + ".click()")
        self.br.wait(f"!!{self.q('[data-testid=oc-repeat-ack]')}")
        self.js("window.__oldAck = " + self.q("[data-testid=oc-repeat-ack]") + "; window.__oldAgain = " + self.q("[data-testid=oc-repeat]"))
        self.js(f"window.__ocRule = {{path: '/conversations/{cid}', method: 'GET', kind: 'hold', once: true}}")
        self.js(self.q("[data-testid=oc-inspect]") + ".click()")
        self.br.wait("window.__ocQueue.length === 1")
        self.assertFalse(self.js(f"!!{self.q('[data-testid=oc-repeat-ack]')}"))
        self.js("window.__oldAck.checked = true; window.__oldAck.dispatchEvent(new Event('change')); window.__oldAgain.disabled = false; window.__oldAgain.click()")
        self.assertEqual(self.posts("/messages"), 1)  # only the original lost send
        self.js("window.__ocRelease()")
        self.settle()
        self.js(f"window.__ocRule = {{path: '/conversations/{cid}', method: 'GET', kind: 'fake', status: 500, once: true, body: {{error: 'injected 500'}}}}")
        self.js(self.q("[data-testid=oc-inspect]") + ".click()")
        self.br.wait(f"!!{self.q('[data-testid=oc-inspection] .error')}")
        self.assertFalse(self.js(f"!!{self.q('[data-testid=oc-repeat-ack]')} || !!{self.q('[data-testid=oc-repeat]')}"))
        self.assertEqual(self.posts("/messages"), 1)


if __name__ == "__main__":
    unittest.main()
