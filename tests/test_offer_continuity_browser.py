"""CW-PARALLEL-OFFER-CONTINUITY-01 (docs/OFFER_CONTINUITY_ACCEPTANCE.md OC1–OC13) in headless Google Chrome (tests/cdp.py).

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
# `hold` delays the answer of matching requests until __ocRelease() is called.
FAULTS = """
window.__ocReal = window.__ocReal || window.fetch;
window.__ocRule = null; window.__ocQueue = [];
window.__ocRelease = () => { const q = window.__ocQueue; window.__ocQueue = []; q.forEach(f => f()); };
window.fetch = async (u, o) => {
  const r = window.__ocRule;
  if (r && String(u).includes(r.path) && (!o || (o.method || 'GET') === r.method)) {
    if (r.once) window.__ocRule = null;
    if (r.kind === 'lose') { await window.__ocReal(u, o); throw new TypeError('Failed to fetch (injected)'); }
    if (r.kind === 'hold') { const res = await window.__ocReal(u, o); await new Promise(f => window.__ocQueue.push(f)); return res; }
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


if __name__ == "__main__":
    unittest.main()
