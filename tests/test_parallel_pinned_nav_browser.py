"""CW-PARALLEL-PINNED-PART-NAVIGATION-01/-02 in a real headless Chrome (docs/PARALLEL_PINNED_PART_NAVIGATION.md PN1-PN14): one read-only viewer per
pinned reference: listed vs total and filter, exact typed parts, root/back/crumbs, failure and retry, overlapping answers in both orders, hide,
route/workspace change and thread replacement, independent pins, explicit diagnostic mode, answer identity checks, escaped text and
availability placeholders. Responses are held by HOLD3 of the F4-D.3R reproductions; a few answers are deliberately rewritten in the browser
(REWRITE, labelled per test) to exercise malformed/hostile answers. Synthetic records and fictional workspaces only. Writes no evidence files.
SOURCE ONLY / UNTESTED: authored without execution; run only in a disposable checkout under separately admitted resources."""
import json
import sqlite3
import sys
import unittest
from pathlib import Path

REPO_ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO_), str(REPO_ / "tests")]
import test_f4d3r_repro_browser as RB  # noqa: E402
from tests import test_f4d3 as S  # noqa: E402

N_BIG = 200  # PN13: planning.MAX_ITEMS; 200 scenes of 1,000-character voiceovers (2,000 allowed): section:scenes alone exceeds 64 KiB, whole plan
VO = 1000    # lists 250 of > 800 narrower parts; one scene stays far inside the budget


def big_content():
    D = S.D
    return D.content(scenes=[D.scene(i, voiceover="v" * VO) for i in range(1, N_BIG + 1)], cards=[D.card(i) for i in range(1, N_BIG + 1)],
                     shots=[D.shot(i) for i in range(1, N_BIG + 1)], tasks=[D.task(i) for i in range(1, N_BIG + 1)])

# Test-only answer rewriting: the real answer is fetched, then changed by a named mutation (no invented server behaviour is claimed).
REWRITE = r"""(() => {
  window.__rwf = window.__rwf || window.fetch;
  window.__rw = null;
  const M = {
    other_id: r => ({ ...r, id: 'rr_0000000000000000' }),
    other_portion: r => ({ ...r, portion: 'item:sc_s9999' }),
    untrusted_content: r => ({ ...r, trusted: false }),
    list_not_array: r => ({ ...r, narrower: { a: 1 } }),
    sent_to_ai: r => ({ ...r, sent_to_ai: true }),
    unknown_outcome: r => ({ ...r, outcome: 'partial' }),
    no_perms: r => { const x = { ...r }; delete x.permissions_now; return x; },
    trusted_unverified_digest: r => ({ ...r, digest_verified: false }),
    other_digest: r => ({ ...r, digest: 'f'.repeat(64) }),
    small_budget: r => ({ ...r, budget: 1000 }),
    negative_size: r => ({ ...r, json_size: -1 }),
    cap_mismatch: r => ({ ...r, narrower: r.narrower.slice(0, 10) }),
    over_cap: r => ({ ...r, narrower: r.narrower.concat(Array.from({ length: 251 - r.narrower.length }, (_, i) => 'item:sc_z' + i)), narrower_total: Math.max(r.narrower_total, 251) }),
    duplicate_list: r => ({ ...r, narrower: [r.narrower[0]].concat(r.narrower.slice(0, -1)) }),
    contradictory: r => ({ ...r, content: { title: 'should never show' } }),
    untrusted_too_large: r => ({ ...r, trusted: false, digest_verified: false }),
    oversized_content: r => { const x = { ...r, outcome: 'content', content: { title: 'oversized' } }; delete x.narrower; delete x.narrower_total; return x; },
    diagnostic_on_too_large: r => ({ ...r, diagnostic_label: 'x', diagnostic_content: {} }),
    render_bomb: r => ({ ...r, content: { __bomb: 1 } }),
    hostile: r => ({ ...r, content: { title: '<script>window.__pwn = 1</script><img src=x onerror="window.__pwn = 2">' },
      permissions_now: { pictures: { 'im_<img src=x onerror="window.__pwn=3">': { id: 'im_<img src=x onerror="window.__pwn=3">', available: false, unavailable_reason: 'permission withdrawn', label: null } },
        references: { 'fr_<b>x</b>': { available: false, unavailable_reason: 'deleted' } } } }),
  };
  if (!window.__jsonHooked) { window.__jsonHooked = true; const js = JSON.stringify;  // test only: a display error while rendering a marked value
    JSON.stringify = (v, ...a) => { if (v && typeof v === 'object' && v.__bomb) throw new Error('render bomb'); return js(v, ...a); }; }
  window.fetch = (u, o) => {
    const rw = window.__rw;
    if (!rw || !new RegExp(rw.rx).test(String(u))) return window.__rwf(u, o);
    window.__rw = null;
    return window.__rwf(u, o).then(res => res.json()).then(r => new Response(JSON.stringify(M[rw.m](r)), { status: 200, headers: { 'Content-Type': 'application/json' } }));
  };
})()"""


class Nav(RB.Base):
    PART = r"/pinned-context/"

    # ---- helpers
    def pin(self, cv, scope=None, d=None):
        d = d or self.d
        st, out = self.c.call("POST", f"/api/brands/{self.a.A}/conversations/{cv}/record-refs",
                              {"kind": "plan", "record": d["id"], "revision": d["revision"], **({"scope": scope} if scope else {})})
        self.assertIn(st, (200, 201), out)
        return out

    def server(self, cv, rid, portion=None, diagnostic=False):
        q = (f"portion={portion}&" if portion else "") + ("diagnostic=1" if diagnostic else "")
        return self.c.call("GET", f"/api/brands/{self.a.A}/conversations/{cv}/pinned-context/{rid}?{q}")

    def big(self):
        self.d = self.put_plan(self.d, big_content())
        cv = self.conv()
        return cv

    def big_pin(self, scope=None):  # PN13: prerequisites asserted, not assumed
        cv = self.big()
        ref = self.pin(cv, scope)
        if scope is None:
            _, whole = self.server(cv, ref["id"])
            _, sec = self.server(cv, ref["id"], "section:scenes")
            _, one = self.server(cv, ref["id"], "item:sc_s0001")
            self.assertEqual((whole["outcome"], len(whole["narrower"]), sec["outcome"], one["outcome"]), ("too_large", 250, "too_large", "content"))
            self.assertGreater(whole["narrower_total"], 250)
        return cv, ref

    def open_thread(self, cv, n=1):
        self.talk(cv)
        self.br.wait(f"document.querySelectorAll('.rr-ref').length === {n}")
        self.js(RB.HOLD3)

    def V(self, rid, sel):
        return f'[data-rr-viewer="{rid}"] {sel}'

    def vstate(self, rid):
        return self.js(f"document.querySelector('[data-rr-viewer=\"{rid}\"]').dataset.rrViewState")

    def wait_state(self, rid, s):
        self.br.wait(f"document.querySelector('[data-rr-viewer=\"{rid}\"]').dataset.rrViewState === {json.dumps(s)}")

    def gets(self):
        return self.js(f"window.__log.filter(x => x.startsWith('GET ') && x.includes({json.dumps(self.PART)})).length")

    def writes(self):
        return self.js("window.__log.filter(x => !x.startsWith('GET ')).length")

    def crumbs(self, rid):
        return self.js(f"[...document.querySelectorAll('[data-rr-viewer=\"{rid}\"] [data-rr-crumb]')].map(x => x.textContent)")

    def show(self, rid, state="ready"):
        self.click(f'[data-rr-show="{rid}"]')
        if state:
            self.wait_state(rid, state)

    def portion(self, rid, p, state="ready"):
        self.click(self.V(rid, f'[data-rr-portion="{p}"]'))
        if state:
            self.wait_state(rid, state)

    def typed(self, rid, p, state="ready"):
        self.js(f"document.querySelector('[data-rr-viewer=\"{rid}\"] [data-rr-address]').value = {json.dumps(p)}")
        self.click(self.V(rid, "[data-rr-go]"))
        if state:
            self.wait_state(rid, state)

    def content(self, rid):
        return self.js(f"(() => {{ const p = document.querySelector('[data-rr-viewer=\"{rid}\"] [data-rr-content]'); return p.hidden ? null : p.textContent; }})()")

    def no_errors(self):
        self.assertEqual(self.js("window.__errs.filter(e => !/StaleNavigation/.test(e))"), [])

    # ---- PN2: listed vs total, filter of the listed parts only
    def test_pn2_listed_total_and_filter(self):
        cv, ref = self.big_pin()
        st, whole = self.server(cv, ref["id"])
        self.assertEqual((st, whole["outcome"], len(whole["narrower"])), (200, "too_large", 250))
        self.assertGreater(whole["narrower_total"], 250)
        self.open_thread(cv)
        self.show(ref["id"])
        self.assertEqual(self.gets(), 1)
        cnt = self.text(self.V(ref["id"], "[data-rr-count]"))
        self.assertIn(f"250 listed of {whole['narrower_total']} narrower parts", cnt)
        self.assertIn(f"{whole['narrower_total'] - 250} more are not listed", cnt)
        self.assertEqual(self.js(f"document.querySelectorAll('[data-rr-viewer=\"{ref['id']}\"] [data-rr-portion]').length"), 250)
        q = "sc_s01"
        want = sum(1 for n in whole["narrower"] if q in n.lower())
        self.js(f"(() => {{ const f = document.querySelector('[data-rr-viewer=\"{ref['id']}\"] [data-rr-filter]'); f.value = {json.dumps(q)}; f.dispatchEvent(new Event('input')); }})()")
        self.assertEqual(self.js(f"[...document.querySelectorAll('[data-rr-viewer=\"{ref['id']}\"] [data-rr-portion]')].filter(b => !b.hidden).length"), want)
        self.assertIn(f"{want} of 250 listed match", self.text(self.V(ref["id"], "[data-rr-count]")))
        self.assertEqual((self.gets(), self.writes()), (1, 0))  # PN4: filtering asks nothing
        self.no_errors()

    # ---- PN3: an exact part the list omits, inside the original pin; Back returns to the root in one GET
    def test_pn3_exact_part_beyond_the_list(self):
        cv, ref = self.big_pin()
        _, whole = self.server(cv, ref["id"])
        last = f"item:{self.d['content']['schedule']['tasks'][-1]['id']}"
        self.assertNotIn(last, whole["narrower"])  # precondition: really omitted from the 250 listed
        self.open_thread(cv)
        self.show(ref["id"])
        self.typed(ref["id"], last)
        self.assertEqual(self.gets(), 2)
        self.assertEqual(self.crumbs(ref["id"])[-1], last)
        self.assertIn(self.d["content"]["schedule"]["tasks"][-1]["id"], self.content(ref["id"]))
        self.click(self.V(ref["id"], "[data-rr-back]"))
        self.wait_state(ref["id"], "ready")
        self.assertEqual((self.gets(), len(self.crumbs(ref["id"]))), (3, 1))
        self.no_errors()

    # ---- PN3/PN5: outside the pin's scope the server refuses; the breadcrumb stays; local refusal asks nothing
    def test_pn3_refused_outside_scope_and_local_limits(self):
        cv = self.conv()
        ref = self.pin(cv, "section:cards")
        self.open_thread(cv)
        self.show(ref["id"])
        before = self.crumbs(ref["id"])
        self.typed(ref["id"], "section:scenes", state="failed")
        self.assertIn("Could not show", self.text(self.V(ref["id"], "[data-rr-status]")))
        self.assertEqual((self.crumbs(ref["id"]), self.content(ref["id"])), (before, None))
        self.assertFalse(self.js(f"document.querySelector('[data-rr-viewer=\"{ref['id']}\"] [data-rr-retry]').hidden"))
        n = self.gets()
        for bad in ("", "   ", "x" * 81):
            self.typed(ref["id"], bad, state=None)
            self.br.pump(0.2)
            self.assertIn("at most 80 characters", self.text(self.V(ref["id"], "[data-rr-address-msg]")))
        self.assertEqual(self.gets(), n)
        self.no_errors()

    # ---- PN1: nesting, crumbs, Back and Root
    def test_pn1_root_back_crumbs(self):
        cv, ref = self.big_pin()
        _, sec = self.server(cv, ref["id"], "section:scenes")
        self.assertEqual(sec["outcome"], "too_large")  # precondition of the fixture
        self.open_thread(cv)
        self.show(ref["id"])
        self.portion(ref["id"], "section:scenes")
        self.assertEqual(self.crumbs(ref["id"]), ["whole pinned part", "section:scenes"])
        self.assertIn(f"{min(250, sec['narrower_total'])} listed of {sec['narrower_total']}", self.text(self.V(ref["id"], "[data-rr-count]")))
        self.portion(ref["id"], "item:sc_s0002")
        self.assertEqual(self.crumbs(ref["id"]), ["whole pinned part", "section:scenes", "item:sc_s0002"])
        self.click(self.V(ref["id"], '[data-rr-crumb="1"]'))
        self.wait_state(ref["id"], "ready")
        self.assertEqual(self.crumbs(ref["id"]), ["whole pinned part", "section:scenes"])
        self.portion(ref["id"], "item:sc_s0003")
        self.click(self.V(ref["id"], "[data-rr-root]"))
        self.wait_state(ref["id"], "ready")
        self.assertEqual(self.crumbs(ref["id"]), ["whole pinned part"])
        self.assertEqual((self.gets(), self.writes()), (6, 0))
        self.no_errors()

    # ---- PN5: failure keeps the breadcrumb and old content is not reused; Retry is one GET
    def test_pn5_failure_then_retry(self):
        cv, ref = self.big_pin()
        self.open_thread(cv)
        self.show(ref["id"])
        self.hold("GET", self.PART)
        self.portion(ref["id"], "section:treatment", state="loading")
        self.assertIsNone(self.content(ref["id"]))
        self.release("net")
        self.wait_state(ref["id"], "failed")
        self.assertEqual((self.crumbs(ref["id"]), self.content(ref["id"])), (["whole pinned part"], None))
        n = self.gets()
        self.click(self.V(ref["id"], "[data-rr-retry]"))
        self.wait_state(ref["id"], "ready")
        self.assertEqual(self.gets(), n + 1)
        self.assertEqual(self.crumbs(ref["id"])[-1], "section:treatment")
        self.no_errors()

    # ---- PN6: overlapping answers, both settlement orders, success and failure
    def overlap(self, first, modes):
        cv, ref = self.big_pin()
        self.open_thread(cv)
        self.show(ref["id"])
        self.js(f"window.__rule = {{m: 'GET', rx: {json.dumps(self.PART)}, send: true, once: false}}")
        self.portion(ref["id"], "section:treatment", state="loading")   # A
        self.typed(ref["id"], "item:sc_s0001", state="loading")         # B (latest)
        self.js("window.__rule = null")
        order = [0, 1] if first == "A" else [1, 0]
        for i in order:
            self.js(f"window.__q[{i}].go({json.dumps(modes[i])})")
            self.br.pump(0.6)
        return ref

    def test_pn6_overlap_a_then_b(self):
        ref = self.overlap("A", ["ok", "ok"])
        self.assertEqual((self.vstate(ref["id"]), self.crumbs(ref["id"])[-1]), ("ready", "item:sc_s0001"))
        self.no_errors()

    def test_pn6_overlap_b_then_a(self):
        ref = self.overlap("B", ["ok", "ok"])
        self.assertEqual((self.vstate(ref["id"]), self.crumbs(ref["id"])[-1]), ("ready", "item:sc_s0001"))
        self.assertNotIn("key_message", self.content(ref["id"]) or "")  # A (treatment) never drawn
        self.no_errors()

    def test_pn6_overlap_b_fails_a_succeeds_late(self):
        ref = self.overlap("B", ["ok", "net"])
        self.assertEqual((self.vstate(ref["id"]), self.crumbs(ref["id"])), ("failed", ["whole pinned part"]))
        self.assertIsNone(self.content(ref["id"]))
        self.no_errors()

    def test_pn6_overlap_a_fails_late_after_b(self):
        ref = self.overlap("B", ["net", "ok"])
        self.assertEqual((self.vstate(ref["id"]), self.crumbs(ref["id"])[-1]), ("ready", "item:sc_s0001"))
        self.no_errors()

    # ---- PN6: hide, route change, workspace switch and thread replacement while pending
    def test_pn6_hide_route_workspace_replacement(self):
        cv = self.conv()
        r1, r2 = self.pin(cv), self.pin(cv, "section:cards")
        self.open_thread(cv, 2)
        # hide while pending
        self.hold("GET", self.PART)
        self.show(r1["id"], state="loading")
        self.click(f'[data-rr-show="{r1["id"]}"]')
        self.assertEqual(self.vstate(r1["id"]), "closed")
        self.release("ok")
        self.assertEqual((self.vstate(r1["id"]), self.content(r1["id"])), ("closed", None))
        self.assertTrue(self.js(f"document.querySelector('[data-rr-viewer=\"{r1['id']}\"]').hidden"))
        # thread replacement (real path: withdrawing another pin rebuilds every entry) while pending
        self.hold("GET", self.PART)
        self.show(r1["id"], state="loading")
        old = self.js(f"(window.__oldBox = document.querySelector('[data-rr-viewer=\"{r1['id']}\"]'), true)")
        self.assertTrue(old)
        self.click(f'[data-rr-withdraw="{r2["id"]}"]')
        self.br.wait("!document.body.contains(window.__oldBox)")
        self.release("ok")
        self.assertEqual((self.js("window.__oldBox.dataset.rrViewState"), self.vstate(r1["id"])), ("loading", "closed"))
        # route change while pending
        self.hold("GET", self.PART)
        self.show(r1["id"], state="loading")
        self.js("window.__navBox = document.querySelector('[data-rr-viewer]')")
        self.js(f"location.hash = '#/brands?brand={self.a.A}'")
        self.br.pump(0.6)
        self.release("ok")
        self.assertEqual(self.js("window.__navBox.dataset.rrViewState"), "loading")
        # workspace switch while pending (real setWorkspace through the rail)
        self.talk(cv)
        self.br.wait("document.querySelectorAll('.rr-ref').length === 2")
        self.js(RB.HOLD3)
        self.hold("GET", self.PART)
        self.show(r1["id"], state="loading")
        self.js("window.__wsBox = document.querySelector('[data-rr-viewer]')")
        self.js(f"document.querySelector('#rail [data-ws={self.a.B}]').click()")
        self.br.pump(0.6)
        self.release("ok")
        self.assertEqual(self.js("window.__wsBox.dataset.rrViewState"), "loading")
        self.assertEqual(self.writes(), 0)
        self.no_errors()

    # ---- PN6: pins are independent
    def test_pn6_independent_pins(self):
        cv, r1 = self.big_pin()
        r2 = self.pin(cv, "section:cards")  # PN13: a distinct valid scope, never a duplicate active pin
        self.open_thread(cv, 2)
        self.show(r1["id"])
        self.show(r2["id"])
        self.portion(r1["id"], "section:treatment")
        self.assertEqual((len(self.crumbs(r1["id"])), len(self.crumbs(r2["id"]))), (2, 1))
        self.assertIsNotNone(self.content(r2["id"]))  # r2 (section:cards, within budget) still shows its own root content
        self.click(f'[data-rr-show="{r2["id"]}"]')
        self.assertEqual((self.vstate(r1["id"]), self.vstate(r2["id"])), ("ready", "closed"))
        self.no_errors()

    # ---- PN8: diagnostic is an explicit choice, labelled for every outcome and descendant, reset by Root and by reopening
    def test_pn8_diagnostic_mode(self):
        cv, ref = self.big_pin()
        c = sqlite3.connect(self.a.root / "cw.sqlite3")
        c.execute("DROP TRIGGER plan_revisions_immutable")  # test only: a stored row changed outside the application (as F4-D.3R K4)
        row = c.execute("SELECT id, content FROM plan_revisions WHERE plan_id=? AND revision=?", (self.d["id"], self.d["revision"])).fetchone()
        ct = json.loads(row[1])
        ct["script"]["scenes"][0]["title"] = "Altered in storage"
        c.execute("UPDATE plan_revisions SET content=? WHERE id=?", (json.dumps(ct), row[0]))
        c.commit()
        c.close()
        rid = ref["id"]
        banner = f"!document.querySelector('[data-rr-viewer=\"{rid}\"] [data-rr-diag-banner]').hidden"
        self.open_thread(cv)
        self.show(rid)
        self.assertIn("not returned as context", self.content(rid))
        self.assertFalse(self.js(banner))
        self.click(self.V(rid, "[data-rr-diagnostic]"))
        self.wait_state(rid, "ready")
        self.assertTrue(self.js(banner))  # diagnostic too_large still labelled
        self.assertEqual(len(self.crumbs(rid)), 1)  # PN11: diagnostic root, yet Root (normal view) is offered
        self.assertFalse(self.js(f"document.querySelector('[data-rr-viewer=\"{rid}\"] [data-rr-root]').hidden"))
        self.assertTrue(self.js(f"document.querySelectorAll('[data-rr-viewer=\"{rid}\"] [data-rr-portion]').length > 0"))
        self.portion(rid, "item:sc_s0001")
        self.assertTrue(self.js(banner))
        self.assertIn("DIAGNOSTIC", self.content(rid))
        self.assertIn("Altered in storage", self.content(rid))
        self.click(self.V(rid, "[data-rr-root]"))
        self.wait_state(rid, "ready")
        self.assertFalse(self.js(banner))
        self.assertIn("not returned as context", self.content(rid))
        self.click(f'[data-rr-show="{rid}"]')
        self.show(rid)
        self.assertFalse(self.js(banner))
        self.assertEqual(self.writes(), 0)
        self.no_errors()

    # ---- PN7: answers that do not match are failures, never success
    def test_pn7_mismatched_and_malformed_answers(self):
        cv, ref = self.big_pin()
        self.open_thread(cv)
        self.js(REWRITE)
        rid, seen = ref["id"], {}
        for m, step in (("other_id", None), ("sent_to_ai", None), ("unknown_outcome", None), ("no_perms", None), ("list_not_array", None),
                        ("other_portion", "item:sc_s0001"), ("untrusted_content", "item:sc_s0001")):
            self.js(f"window.__rw = {{rx: {json.dumps(self.PART)}, m: {json.dumps(m)}}}")
            if self.js(f"document.querySelector('[data-rr-viewer=\"{rid}\"]').hidden"):
                self.show(rid, state=None)
            elif step:
                self.typed(rid, step, state=None)
            else:
                self.click(self.V(rid, "[data-rr-retry]"))
            self.wait_state(rid, "failed")
            seen[m] = (self.vstate(rid), self.content(rid))
            self.assertIn("Could not show", self.text(self.V(rid, "[data-rr-status]")), m)
        self.assertEqual(set(seen.values()), {("failed", None)})
        self.hold("GET", self.PART)
        self.click(self.V(rid, "[data-rr-retry]"))
        self.release("garbled")
        self.wait_state(rid, "failed")
        self.assertIsNone(self.content(rid))
        self.no_errors()

    # ---- PN11: a failed diagnostic request keeps the diagnostic intent; typed parts stay diagnostic; Root leaves it
    def test_pn11_failed_diagnostic_keeps_intent(self):
        cv, ref = self.big_pin()
        rid = ref["id"]
        self.alter_storage()
        banner = f"!document.querySelector('[data-rr-viewer=\"{rid}\"] [data-rr-diag-banner]').hidden"
        root = f"!document.querySelector('[data-rr-viewer=\"{rid}\"] [data-rr-root]').hidden"
        self.open_thread(cv)
        self.show(rid)
        self.assertFalse(self.js(root))  # normal root: nothing to leave
        self.hold("GET", self.PART)
        self.click(self.V(rid, "[data-rr-diagnostic]"))
        self.wait_state(rid, "loading")
        self.assertTrue(self.js(banner) and self.js(root))  # pending diagnostic: labelled, exit offered
        self.release("net")
        self.wait_state(rid, "failed")
        self.assertTrue(self.js(banner) and self.js(root))  # failed diagnostic: still labelled, exit offered
        self.assertEqual(len(self.crumbs(rid)), 1)
        self.typed(rid, "item:sc_s0001")
        self.assertIn("diagnostic=1", self.js("window.__log.filter(x => x.startsWith('GET ') && x.includes('/pinned-context/')).pop()"))  # typed Go never silently left diagnostic
        self.assertIn("DIAGNOSTIC", self.content(rid))
        self.assertTrue(self.js(banner))
        self.click(self.V(rid, "[data-rr-root]"))
        self.wait_state(rid, "ready")
        self.assertNotIn("diagnostic=1", self.js("window.__log.filter(x => x.startsWith('GET ') && x.includes('/pinned-context/')).pop()"))
        self.assertFalse(self.js(banner) or self.js(root))
        self.assertEqual((self.crumbs(rid), self.writes()), (["whole pinned part"], 0))
        self.no_errors()

    # ---- PN10: answers inconsistent with the actual pinned_part contract fail visibly; nothing is drawn, the breadcrumb stays
    def test_pn10_contract_envelope(self):
        cv, ref = self.big_pin()
        rid = ref["id"]
        self.open_thread(cv)
        self.show(rid)
        self.js(REWRITE)
        before = self.crumbs(rid)
        root_cases = ("trusted_unverified_digest", "other_digest", "small_budget", "negative_size", "cap_mismatch", "over_cap", "duplicate_list",
                      "contradictory", "untrusted_too_large", "oversized_content", "diagnostic_on_too_large")
        for m in root_cases:  # each mutates a real root too_large answer
            self.js(f"window.__rw = {{rx: {json.dumps(self.PART)}, m: {json.dumps(m)}}}")
            self.typed(rid, "section:scenes", state="failed")
            self.assertIn("answer", self.text(self.V(rid, "[data-rr-status]")), m)
            self.assertEqual((self.crumbs(rid), self.content(rid)), (before, None), m)
            self.assertEqual(self.js(f"document.querySelectorAll('[data-rr-viewer=\"{rid}\"] [data-rr-portion]').length"), 0, m)
        self.assertNotIn("should never show", self.js("document.body.textContent"))
        self.assertNotIn("oversized", self.js(f"document.querySelector('[data-rr-viewer=\"{rid}\"]').textContent"))
        self.typed(rid, "section:scenes")  # an unchanged real answer still works
        self.assertEqual(self.crumbs(rid)[-1], "section:scenes")
        self.assertEqual(self.writes(), 0)
        self.no_errors()

    # ---- PN12: a display error is a visible failure: no crumb advance, no drawn data, no unhandled rejection
    def test_pn12_render_failure(self):
        cv, ref = self.big_pin()
        rid = ref["id"]
        self.open_thread(cv)
        self.show(rid)
        self.js(REWRITE)
        before = self.crumbs(rid)
        self.js(f"window.__rw = {{rx: {json.dumps(self.PART)}, m: 'render_bomb'}}")
        self.typed(rid, "item:sc_s0001", state="failed")
        self.assertIn("could not be shown", self.text(self.V(rid, "[data-rr-status]")))
        self.assertEqual((self.crumbs(rid), self.content(rid)), (before, None))
        self.br.pump(0.3)
        self.click(self.V(rid, "[data-rr-retry]"))  # Retry asks again (unchanged real answer) and only then advances
        self.wait_state(rid, "ready")
        self.assertEqual(self.crumbs(rid)[-1], "item:sc_s0001")
        self.no_errors()

    def alter_storage(self):  # test only: a stored row changed outside the application (as F4-D.3R K4)
        c = sqlite3.connect(self.a.root / "cw.sqlite3")
        c.execute("DROP TRIGGER plan_revisions_immutable")
        row = c.execute("SELECT id, content FROM plan_revisions WHERE plan_id=? AND revision=?", (self.d["id"], self.d["revision"])).fetchone()
        ct = json.loads(row[1])
        ct["script"]["scenes"][0]["title"] = "Altered in storage"
        c.execute("UPDATE plan_revisions SET content=? WHERE id=?", (json.dumps(ct), row[0]))
        c.commit()
        c.close()

    # ---- PN9: text only, availability placeholders as of this answer, no writes
    def test_pn9_escaped_text_and_placeholders(self):
        cv = self.conv()
        ref = self.pin(cv, "item:sc_s0001")
        self.open_thread(cv)
        self.js(REWRITE)
        self.js(f"window.__rw = {{rx: {json.dumps(self.PART)}, m: 'hostile'}}")
        self.show(ref["id"])
        txt = self.content(ref["id"])
        self.assertIn("Availability as of this answer", txt)
        self.assertIn("permission withdrawn (not shown)", txt)
        self.assertIn("deleted (not shown)", txt)
        self.assertIn("<script>", txt)
        self.assertEqual(self.js(f"document.querySelectorAll('[data-rr-viewer=\"{ref['id']}\"] img, [data-rr-viewer=\"{ref['id']}\"] script, [data-rr-viewer=\"{ref['id']}\"] b, [data-rr-viewer=\"{ref['id']}\"] a').length"), 0)
        self.br.pump(0.3)
        self.assertIsNone(self.js("window.__pwn === undefined ? null : window.__pwn"))
        self.assertEqual(self.writes(), 0)
        self.no_errors()

    # ---- compatibility: existing selectors and controls
    def test_existing_controls_kept(self):
        cv = self.conv()
        ref = self.pin(cv, "section:scenes")
        self.open_thread(cv)
        for sel in ("data-rr-show", "data-rr-withdraw"):
            self.assertTrue(self.js(f"!!document.querySelector('[{sel}=\"{ref['id']}\"]')"), sel)
        self.show(ref["id"])
        self.assertIn("digest verified", self.content(ref["id"]))
        n = self.gets()
        self.click(f'[data-rr-show="{ref["id"]}"]')
        self.assertEqual((self.vstate(ref["id"]), self.gets()), ("closed", n))  # Hide asks nothing
        self.no_errors()


if __name__ == "__main__":
    unittest.main()
