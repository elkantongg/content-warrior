"""F4-D.2R in a real headless Chrome: request safety (U1-U8) and commit outcome reporting (C1-C6) of the restore panel (docs/F4D2R_ACCEPTANCE.md).
Responses are held and released in a chosen order by a fetch wrapper in the page. Synthetic records and fictional workspaces only."""
import json
import sys
import unittest
from pathlib import Path

REPO_ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO_), str(REPO_ / "tests")]
import test_f4c3_browser as B3  # noqa: E402 - the name discovery uses
from tests import test_f4d1 as D  # noqa: E402
from tests.harness import REPO  # noqa: E402

OUT = REPO / "evidence/f4d2r"
HOLD2 = r"""(() => {
  window.__f = window.__f || window.fetch; window.__held = []; window.__rx = null; window.__failrx = null; window.__log = []; window.__errs = [];
  if (!window.__errHooked) { window.__errHooked = true;
    window.addEventListener('error', e => window.__errs.push(String(e.message)));
    window.addEventListener('unhandledrejection', e => window.__errs.push(String(e.reason))); }
  window.fetch = (u, o) => {
    const s = String(u), m = (o && o.method) || 'GET';
    window.__log.push(m + ' ' + s);
    if (window.__failrx && new RegExp(window.__failrx).test(s) && m === 'GET')
      return Promise.resolve(new Response(JSON.stringify({ error: 'refresh failure' }), { status: 500, headers: { 'Content-Type': 'application/json' } }));
    if (window.__rx && new RegExp(window.__rx).test(s)) return new Promise((res, rej) => window.__held.push({ u: s, m, go: mode =>
      mode === 'net' ? rej(new TypeError('network failure'))
      : mode === 'lost' ? window.__f(u, o).then(() => rej(new TypeError('connection lost')), () => rej(new TypeError('connection lost')))
      : mode === 'garbled' ? window.__f(u, o).then(() => res(new Response('<html>proxy</html>', { status: 200 })))
      : res(window.__f(u, o)) }));
    return window.__f(u, o);
  };
})()"""


def note(name, data):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(json.dumps(data, indent=1, sort_keys=True))


class Panel(B3.Base):
    visit, q, records = B3.Connected.visit, B3.Connected.q, B3.Connected.records

    def tearDown(self):
        self.js("(() => { window.__rx = null; window.__failrx = null; (window.__held || []).forEach(x => x.go('ok')); window.fetch = window.__f || window.fetch; state.formDirty = false; })()")
        self.br.pump(0.3)
        self.js("(() => { const d = document.querySelector('dialog[data-testid=versions]'); if (d) d.close(); })()")
        super().tearDown()

    def put_plan(self, d, ct):
        st, out = self.c.call("PUT", f"{self.base()}/planning/plans/{d['id']}", {"revision": d["revision"], "deliverables": [{"key": "storyboard"}], "content": ct})
        self.assertEqual(st, 200, out)
        return out

    def setup_plan(self):
        """Revision 2 (A), revision 3 (B) and the current revision 4 of one draft; the Versions dialog open on the plan page."""
        a = self.a
        for x in self.c.call("GET", f"{self.base()}/planning")[1]["plans"]:
            if x["status"] == "draft":
                a.plans.discard(a.A, a.pA, x["id"], x["revision"])
        st, d = self.c.call("POST", f"{self.base()}/planning/plans", {"from": "new"})
        self.assertIn(st, (200, 201), d)
        d = self.put_plan(d, D.content(scenes=[D.scene(1, title="Alpha"), D.scene(2, title="Alpha")], fields={"objective": "Alpha aim"}))
        d = self.put_plan(d, D.content(scenes=[D.scene(7, title="Bravo")]))
        d = self.put_plan(d, D.content(scenes=[D.scene(1, title="Now", locked=True), D.scene(3, title="Now")]))
        self.d = d
        self.visit(f"#/plan?{self.q()}&plan={d['id']}", "document.querySelector('[data-testid=plan-status]')")
        self.js(HOLD2)
        self.click("[data-versions=plan]")
        self.br.wait("document.querySelectorAll('#rs-source option').length >= 3")
        return d

    def A(self):
        return f"plan:{self.d['id']}@2"

    def B(self):
        return f"plan:{self.d['id']}@3"

    def parts(self, addr, wait_item):
        self.choose("#rs-source", addr)
        self.click("#rs-parts-btn")
        self.br.wait(f"document.querySelector('[data-item=\"{wait_item}\"]')")

    def tick(self, key):
        self.js(f"document.querySelector('[data-item=\"{key}\"]').click()")

    def held(self):
        return self.js("window.__held.length")

    def release(self, i=0, mode="ok"):
        self.js(f"window.__held[{i}].go('{mode}')")
        self.br.pump(0.4)

    def preview_now(self):
        self.js("(() => { const c = document.querySelector('#rs-confirm'); if (c) c.dataset.old = '1'; })()")
        self.click("#rs-preview-btn")
        self.br.wait("document.querySelector('#rs-confirm:not([data-old])') || document.querySelector('[data-testid=rs-msg] .error')")

    def confirm_state(self):
        return self.js("(() => { const c = document.querySelector('#rs-confirm'); return c ? (c.disabled ? 'disabled' : 'enabled') : 'absent'; })()")

    def msg(self):
        return self.text("[data-testid=rs-msg]")

    def count(self, pat):
        return self.js(f"window.__log.filter(x => new RegExp({json.dumps(pat)}).test(x)).length")

    # ------------------------------------------------------------ U1
    def test_u1_source_parts_latest_wins(self):
        self.setup_plan()
        self.js("window.__rx = '/versions/plan/at\\\\?'")
        self.choose("#rs-source", self.A())
        self.click("#rs-parts-btn")
        self.choose("#rs-source", self.B())
        self.click("#rs-parts-btn")
        self.br.wait("window.__held.length === 2")
        self.release(1)
        self.br.wait("document.querySelector('[data-item=\"scenes:sc_s0007\"]')")
        self.release(0)
        got = self.js("[...document.querySelectorAll('[data-item]')].map(x => x.dataset.item)")
        note("u1_parts.json", {"items_shown": got})
        self.assertEqual(got, ["scenes:sc_s0007"])

    # ------------------------------------------------------------ U2, U3, U5
    def test_u2_u3_u5_invalidation_while_pending(self):
        self.setup_plan()
        res = {}
        # U2: the source changes while a preview is pending
        self.parts(self.A(), "scenes:sc_s0002")
        self.tick("scenes:sc_s0002")
        self.js("window.__rx = '/restore/plan/preview$'")
        self.click("#rs-preview-btn")
        self.br.wait("window.__held.length === 1")
        self.choose("#rs-source", self.B())
        self.release(0)
        res["u2"] = self.confirm_state()
        # U3: a part changes while a preview is pending
        self.js("window.__rx = null")
        self.parts(self.A(), "scenes:sc_s0002")
        self.tick("scenes:sc_s0002")
        self.js("window.__held = []; window.__rx = '/restore/plan/preview$'")
        self.click("#rs-preview-btn")
        self.br.wait("window.__held.length === 1")
        self.js("document.querySelector('[data-field=\"objective\"]').click()")
        self.release(0)
        res["u3"] = self.confirm_state()
        # U5: the selection changes while the destination is being read
        self.js("window.__held = []; window.__rx = null")
        self.preview_now()
        self.js("window.__rx = '/versions/plan\\\\?limit=1'; window.__log = []")
        self.click("#rs-preview-btn")
        self.br.wait("window.__held.length === 1")
        self.js("document.querySelector('[data-field=\"objective\"]').click()")
        self.release(0)
        res["u5_preview_posts"] = self.count("^POST .*/restore/plan/preview$")
        res["u5"] = self.confirm_state()
        note("u2_u3_u5.json", res)
        self.assertEqual(res, {"u2": "absent", "u3": "absent", "u5_preview_posts": 0, "u5": "absent"})

    # ------------------------------------------------------------ U4, U8
    def test_u4_u8_lock_confirmations(self):
        self.setup_plan()
        self.parts(self.A(), "scenes:sc_s0001")
        self.tick("scenes:sc_s0001")
        self.preview_now()
        self.assertEqual(self.confirm_state(), "disabled")
        self.js("document.querySelector('[data-confirm=\"scenes:sc_s0001\"]').click()")
        self.br.wait("document.querySelector('#rs-confirm') && !document.querySelector('#rs-confirm').disabled")
        res = {}
        self.js("window.__rx = '/restore/plan/preview$'")
        self.js("document.querySelector('[data-confirm=\"scenes:sc_s0001\"]').click()")  # unconfirm: preview P1 pending
        res["u8_right_after_change"] = self.confirm_state()
        self.br.wait("window.__held.length === 1")
        self.js("document.querySelector('[data-confirm=\"scenes:sc_s0001\"]').click()")  # confirm again: P2 pending
        self.br.wait("window.__held.length === 2")
        self.js("document.querySelector('[data-confirm=\"scenes:sc_s0001\"]').click()")  # and unconfirm: P3 pending
        self.br.wait("window.__held.length === 3")
        self.release(1)  # P2 (confirmed, committable) answers while P3 is the latest
        res["after_older_committable_answer"] = self.confirm_state()
        self.release(0)
        res["after_oldest_answer"] = self.confirm_state()
        self.release(2)
        self.br.wait("document.querySelector('#rs-confirm')")
        res["after_latest_answer"] = self.confirm_state()
        res["checkbox_checked"] = self.js("document.querySelector('[data-confirm=\"scenes:sc_s0001\"]').checked")
        note("u4_u8.json", res)
        self.assertEqual(res, {"u8_right_after_change": "disabled", "after_older_committable_answer": "disabled", "after_oldest_answer": "disabled",
                               "after_latest_answer": "disabled", "checkbox_checked": False})

    # ------------------------------------------------------------ U6
    def test_u6_cancel_and_close_while_pending(self):
        self.setup_plan()
        self.parts(self.A(), "scenes:sc_s0002")
        self.tick("scenes:sc_s0002")
        self.preview_now()
        self.js("window.__rx = '/restore/plan/preview$'")
        self.click("#rs-preview-btn")
        self.br.wait("window.__held.length === 1")
        self.click("#rs-cancel")
        self.release(0)
        res = {"after_cancel": self.confirm_state(), "msg": self.msg()}
        self.js("window.__held = []; window.__rx = '/versions/plan/at\\\\?'")
        self.choose("#rs-source", self.B())
        self.click("#rs-parts-btn")
        self.br.wait("window.__held.length === 1")
        self.js("document.querySelector('dialog[data-testid=versions]').close()")
        self.release(0)
        res["errors"] = self.js("window.__errs")
        res["dialogs"] = self.js("document.querySelectorAll('dialog[data-testid=versions]').length")
        note("u6.json", res)
        self.assertEqual((res["after_cancel"], res["errors"], res["dialogs"]), ("absent", [], 0))
        self.assertIn("Cancelled", res["msg"])

    # ------------------------------------------------------------ U7
    def test_u7_double_confirm_one_commit(self):
        d = self.setup_plan()
        self.parts(self.A(), "scenes:sc_s0002")
        self.tick("scenes:sc_s0002")
        self.preview_now()
        self.js("window.__rx = '/restore/plan$'")
        self.js("(() => { const b = document.querySelector('#rs-confirm'); b.click(); b.click(); })()")
        self.br.pump(0.5)
        n = self.held()
        self.release(0)
        self.br.wait("document.querySelector('[data-testid=rs-done]')")
        note("u7.json", {"commit_requests": n})
        self.assertEqual(n, 1)
        self.assertEqual(self.a.q("SELECT revision FROM plans WHERE id=?", d["id"])[0][0], d["revision"] + 1)

    # ------------------------------------------------------------ C1, C6
    def test_c1_c6_refused_and_unsaved(self):
        d = self.setup_plan()
        self.parts(self.A(), "scenes:sc_s0002")
        self.tick("scenes:sc_s0002")
        self.preview_now()
        self.js("state.formDirty = true")
        self.click("#rs-confirm")
        self.br.wait("document.querySelector('[data-testid=rs-dirty]')")
        self.js("state.formDirty = false")
        self.preview_now()
        before = self.records()
        self.put_plan(d, D.content(scenes=[D.scene(1, title="Now", locked=True), D.scene(3, title="Now"), D.scene(5)]))
        after_put = self.records()
        self.click("#rs-confirm")
        self.br.wait("(document.querySelector('[data-testid=rs-msg]') || {innerText: ''}).innerText.includes('Not restored')")
        res = {"msg": self.msg(), "preview_enabled": self.js("!document.querySelector('#rs-preview-btn').disabled"), "unchanged": self.records() == after_put}
        note("c1_refused.json", res)
        self.assertNotEqual(before, after_put)
        self.assertTrue(res["unchanged"] and res["preview_enabled"])
        self.assertIn("Nothing was changed", res["msg"])

    # ------------------------------------------------------------ C2
    def test_c2_success_then_refresh_fails(self):
        d = self.setup_plan()
        self.parts(self.A(), "scenes:sc_s0002")
        self.tick("scenes:sc_s0002")
        self.preview_now()
        self.js(f"window.__failrx = '/versions/plan$|/planning$|/planning/plans/{d['id']}$'")
        self.click("#rs-confirm")
        self.br.wait("document.querySelector('[data-testid=rs-done]') || (document.querySelector('[data-testid=rs-msg]') || {innerText: ''}).innerText.includes('Not restored')")
        self.br.pump(0.8)
        res = {"msg": self.msg(), "refresh_note": self.js("!!document.querySelector('[data-testid=rs-refresh-failed]')"),
               "revision_now": self.a.q("SELECT revision FROM plans WHERE id=?", d["id"])[0][0]}
        note("c2_refresh_failed.json", res)
        self.assertEqual(res["revision_now"], d["revision"] + 1)
        self.assertIn(f"revision {d['revision'] + 1}", res["msg"])
        self.assertNotIn("Nothing was changed", res["msg"])
        self.assertTrue(res["refresh_note"])

    # ------------------------------------------------------------ C3, C4
    def lost(self, mode):
        d = self.setup_plan()
        self.parts(self.A(), "scenes:sc_s0002")
        self.tick("scenes:sc_s0002")
        self.preview_now()
        self.js("window.__rx = '/restore/plan$'; window.__log = []")
        self.click("#rs-confirm")
        self.br.wait("window.__held.length === 1")
        self.release(0, mode)
        self.br.pump(0.8)
        res = {"mode": mode, "msg": self.msg(), "preview_enabled": self.js("!document.querySelector('#rs-preview-btn').disabled"),
               "confirm": self.confirm_state(), "revision_now": self.a.q("SELECT revision FROM plans WHERE id=?", d["id"])[0][0], "revision_before": d["revision"]}
        self.js("window.__rx = null")
        if self.js("!!document.querySelector('#rs-reconcile')"):
            self.click("#rs-reconcile")
            self.br.wait("document.querySelector('[data-testid=rs-reconciled]')")
            res["reconciled"] = self.text("[data-testid=rs-reconciled]")
            res["preview_enabled_after"] = self.js("!document.querySelector('#rs-preview-btn').disabled")
        res["commit_requests"] = self.count("^POST .*/restore/plan$")
        return d, res

    def test_c3_lost_answer_after_write(self):
        out = {}
        for mode in ("lost", "garbled"):
            d, res = self.lost(mode)
            out[mode] = res
            self.tearDown()
        note("c3_uncertain_written.json", out)
        for mode, res in out.items():
            self.assertEqual(res["revision_now"], res["revision_before"] + 1, mode)
            self.assertNotIn("Nothing was changed", res["msg"], mode)
            self.assertIn("unknown", res["msg"], mode)
            self.assertEqual((res["preview_enabled"], res["confirm"]), (False, "absent"), mode)
            self.assertIn("Restored", res.get("reconciled", ""), mode)
            self.assertIn(f"revision {res['revision_before'] + 1}", res["reconciled"], mode)
            self.assertEqual(res["commit_requests"], 1, mode)

    def test_c4_lost_before_write(self):
        d, res = self.lost("net")
        note("c4_uncertain_not_written.json", res)
        self.assertEqual(res["revision_now"], res["revision_before"])
        self.assertIn("unknown", res["msg"])
        self.assertIn("Not restored", res.get("reconciled", ""))
        self.assertTrue(res["preview_enabled_after"])

    # ------------------------------------------------------------ C5
    def test_c5_cancel_after_dispatch(self):
        d = self.setup_plan()
        self.parts(self.A(), "scenes:sc_s0002")
        self.tick("scenes:sc_s0002")
        self.preview_now()
        self.js("window.__rx = '/restore/plan$'")
        self.click("#rs-confirm")
        self.br.wait("window.__held.length === 1")
        self.js("(() => { const c = document.querySelector('#rs-cancel'); if (c) c.click(); })()")
        mid = self.msg()
        self.release(0)
        self.br.wait("document.querySelector('[data-testid=rs-done]')")
        res = {"after_cancel_click": mid, "final": self.msg()}
        note("c5_cancel_after_dispatch.json", res)
        self.assertNotIn("Nothing was changed", mid)
        self.assertNotIn("Nothing was changed", res["final"])


if __name__ == "__main__":
    unittest.main()
