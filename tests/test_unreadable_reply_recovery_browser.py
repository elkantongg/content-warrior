"""CW-PARALLEL-UNREADABLE-REPLY-RECOVERY-01 (docs/UNREADABLE_REPLY_RECOVERY_ACCEPTANCE.md UR1–UR16) in headless Chrome (tests/cdp.py).

AUTHORED, NOT EXECUTED (source-only package). Real server with the TEST FIXTURE runtime (not AI); fictional data; no model is called.
Each test is labelled REAL (real fixture routes and records only) or INJECTED (the page's `fetch` or `crypto.subtle` is replaced in the
browser to simulate a tampered, lost, malformed or delayed response). Injected results say nothing about the real server.
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import CHROME  # noqa: E402
from test_f2c import StructuredEnv  # noqa: E402
from test_f3c import f2c  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402

ASK = "One short caption idea about soup, please (fictional)."
BROKEN = lambda text: f2c(text) + "\nHope this helps."  # noqa: E731  envelope_broken, as in test_f3c_browser C5

# The page's fetch, wrapped: logs every request; a rule per kind (raw / retry / conv) can hold, replace, patch or lose the response.
HOOK = r"""
(() => {
  if (!window.__urReal) window.__urReal = window.fetch.bind(window);
  window.__urLog = []; window.__urGate = null; window.__urMode = window.__urMode || {};
  window.fetch = async (u, o) => {
    const url = String(u), method = (o && o.method) || 'GET';
    window.__urLog.push(method + ' ' + url);
    const kind = url.endsWith('/raw') ? 'raw' : url.endsWith('/retry') ? 'retry'
      : /\/conversations\/cv_[0-9a-f]{16}$/.test(url) ? 'conv' : 'other';
    const rule = window.__urMode[kind];
    if (!rule) return window.__urReal(u, o);
    if (rule.hold) await new Promise(r => { window.__urGate = r; });
    const J = (d, s) => new Response(typeof d === 'string' ? d : JSON.stringify(d), { status: s, headers: { 'Content-Type': 'application/json' } });
    if (rule.replace !== undefined) return J(rule.replace, rule.status || 200);
    const res = await window.__urReal(u, o);
    if (rule.lose) throw new TypeError('Failed to fetch (INJECTED loss after the real response)');
    if (rule.patch) { const d = await res.json(); Object.assign(d, rule.patch); return J(d, res.status); }
    return res;
  };
  return true;
})()
"""


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class UnreadableReplyRecovery(StructuredEnv, unittest.TestCase):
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

    def unreadable(self):
        cid = self.conv()
        self.queue(BROKEN("First idea (fictional)."))
        d = self.say(cid, ASK)
        m = self.last(d)
        self.assertIn(m["reply_state"], ("envelope_broken", "invalid_schema"))
        return cid, m["id"]

    def open(self, cid, mode=None):
        br, A = self.br, self.A
        br.navigate(new_link(self.tmp / "data"))
        br.wait("document.querySelector('#nav a') && document.body.dataset.workspace")
        if self.js("document.body.dataset.workspace") != A:
            self.js(f"switchWorkspace({json.dumps(A)}, '#/brands')")
            br.wait_route("#/brands")
        self.js(f"window.__urMode = {json.dumps(mode or {})}")
        self.js(HOOK)
        h = f"#/partner?brand={A}&conv={cid}"
        self.js(f"location.hash = {json.dumps(h)}")
        br.wait_route(h)
        br.wait("document.querySelector('[data-testid=msg-unreadable]')")

    def settle(self, ms=500):  # a bounded real pause (test code only) so a wrongly scheduled request would have time to appear
        self.js(f"new Promise(r => setTimeout(r, {int(ms)}))")

    def log(self, kind):
        return self.js(f"window.__urLog.filter(x => x.endsWith({json.dumps(kind)})).length")

    def rows(self, cid):
        return [dict(r) for r in self.db().execute("SELECT id, role, usage FROM messages WHERE conversation_id=? ORDER BY rowid", (cid,))]

    def status(self):
        return self.js("(document.querySelector('[data-testid=retry-status]') || {}).innerText || ''")

    # ---------- raw evidence ----------
    def test_ur1_real_raw_on_request_bound_and_hash_matched(self):  # REAL: UR2, UR3, UR4 (match), UR5
        cid, mid = self.unreadable()
        self.open(cid)
        self.assertEqual(self.log("/raw"), 0)  # never read on render
        self.assertNotIn('"contract"', self.js("document.querySelector('[data-testid=conv-messages]').innerText"))
        self.br.click("[data-testid=raw-details] summary")
        self.br.wait("document.querySelector('[data-testid=raw-text]').dataset.loaded === '1'")
        self.assertEqual(self.js("document.querySelector('[data-testid=raw-text]').dataset.verified"), "match")
        self.assertIn('"contract": "f2c-1"', self.js("document.querySelector('[data-testid=raw-text]').textContent"))
        self.assertEqual(self.js("document.querySelector('[data-testid=raw-text]').children.length"), 0)  # text only, no markdown
        self.assertIn("matches the recorded hash of the full original", self.js("document.querySelector('[data-testid=raw-status]').textContent"))
        self.br.click("[data-testid=raw-details] summary")  # close
        self.br.click("[data-testid=raw-details] summary")  # reopen: already loaded, no second read
        self.assertEqual(self.log("/raw"), 1)
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=msg-unreadable] .error').length"), 0)

    def test_ur2_real_bridge_unreadable_has_no_retry(self):  # REAL: UR7, UR16; raw transport bridge (UR3)
        cid = self.conv()
        t = self.export(cid, ASK)
        st, d = self.reply(cid, t["turn"]["id"], BROKEN("Bridge idea (fictional)."))
        self.assertIn(st, (200, 201), d)
        self.open(cid)
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=msg-retry]').length"), 0)
        self.assertIn("Paste the reply again in the bridge box", self.js("document.querySelector('[data-testid=msg-unreadable]').innerText"))
        self.br.click("[data-testid=raw-details] summary")
        self.br.wait("document.querySelector('[data-testid=raw-text]').dataset.loaded === '1'")
        self.assertEqual(self.js("document.querySelector('[data-testid=raw-text]').dataset.verified"), "match")
        self.assertEqual(self.log("/retry"), 0)

    def test_ur3_injected_foreign_or_tampered_raw_is_not_drawn(self):  # INJECTED: UR3, UR4 (mismatch), UR6
        cid, mid = self.unreadable()
        for patch in ({"message_id": "ms_" + "0" * 16}, {"transport": "bridge"}, {"stored_bytes": 3}, {"raw_sha256": "zz"}):
            self.open(cid, {"raw": {"patch": patch}})
            self.br.click("[data-testid=raw-details] summary")
            self.br.wait("document.querySelector('[data-testid=raw-status]').textContent.includes('unconfirmed')")
            self.assertEqual(self.js("document.querySelector('[data-testid=raw-text]').textContent"), "", patch)
            self.assertFalse(self.js("document.querySelector('[data-testid=raw-again]').hidden"))
        # altered text with a consistent size: drawn, but labelled as not the full original
        self.open(cid, {"raw": {"patch": {"raw": "altered (fictional)", "stored_bytes": len("altered (fictional)")}}})
        self.br.click("[data-testid=raw-details] summary")
        self.br.wait("document.querySelector('[data-testid=raw-text]').dataset.loaded === '1'")
        self.assertEqual(self.js("document.querySelector('[data-testid=raw-text]').dataset.verified"), "mismatch")
        self.assertIn("Not verified as the full original", self.js("document.querySelector('[data-testid=raw-status]').textContent"))
        # explicit read again after an unconfirmed read is one read-only request per click
        self.open(cid, {"raw": {"patch": {"message_id": "ms_" + "1" * 16}}})
        self.br.click("[data-testid=raw-details] summary")
        self.br.wait("!document.querySelector('[data-testid=raw-again]').hidden")
        self.js("window.__urMode = {}")
        self.js("const a = document.querySelector('[data-testid=raw-again]'); a.click(); a.click();")
        self.br.wait("document.querySelector('[data-testid=raw-text]').dataset.loaded === '1'")
        self.assertEqual(self.log("/raw"), 2)

    def test_ur4_injected_digest_unavailable(self):  # INJECTED: UR4 (no false verification)
        cid, mid = self.unreadable()
        self.open(cid)
        self.js("Object.defineProperty(crypto.subtle, 'digest', { configurable: true, value: () => Promise.reject(new Error('INJECTED')) })")
        self.br.click("[data-testid=raw-details] summary")
        self.br.wait("document.querySelector('[data-testid=raw-text]').dataset.loaded === '1'")
        self.assertEqual(self.js("document.querySelector('[data-testid=raw-text]').dataset.verified"), "unavailable")
        self.assertIn("not verified", self.js("document.querySelector('[data-testid=raw-status]').textContent"))

    def test_ur5_injected_delayed_read_close_navigate_and_duplicates(self):  # INJECTED: UR1, UR2
        cid, mid = self.unreadable()
        self.open(cid, {"raw": {"hold": True}})
        self.br.click("[data-testid=raw-details] summary")
        self.br.wait("window.__urGate !== null")
        self.br.click("[data-testid=raw-details] summary")  # close while in flight
        self.js("window.__urMode = {}; window.__urGate(); window.__urGate = null")
        self.br.wait("document.querySelector('[data-testid=raw-text]').dataset.loaded === undefined && "
                     "!document.querySelector('[data-testid=raw-status]').textContent.includes('Reading')", timeout=5)
        self.assertEqual(self.js("document.querySelector('[data-testid=raw-text]').textContent"), "")
        self.assertEqual(self.log("/raw"), 1)
        # navigate away while a read is held: nothing is drawn on the new page, no error
        self.js("window.__urMode = {raw: {hold: true}}")
        self.br.click("[data-testid=raw-details] summary")
        self.br.wait("window.__urGate !== null")
        self.js("window.__kept = document.querySelector('[data-testid=msg-unreadable]')")
        self.js("location.hash = '#/brands'")
        self.br.wait_route("#/brands")
        self.js("window.__urMode = {}; window.__urGate(); window.__urGate = null")
        self.settle()
        self.assertEqual(self.js("window.__kept.querySelector('[data-testid=raw-text]').textContent"), "")
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=raw-text]').length"), 0)

    # ---------- the one counted retry ----------
    def test_ur6_real_retry_linked_no_auto_route_and_explicit_show(self):  # REAL: UR7–UR10, UR14
        cid, mid = self.unreadable()
        before = self.rows(cid)
        self.open(cid)
        self.queue(f2c("Retried idea (fictional)."))
        n0, n_li = len(self.payloads()), self.js("document.querySelectorAll('li.msg').length")
        self.js("const b = document.querySelector('[data-testid=msg-retry]'); b.click(); b.click();")  # duplicate click
        self.br.wait("(document.querySelector('[data-testid=retry-status]').innerText || '').includes('Retry recorded')")
        self.assertEqual(self.log("/retry"), 1)
        self.assertEqual(len(self.payloads()) - n0, 1)
        self.assertTrue(self.js("document.querySelector('[data-testid=msg-retry]').disabled"))
        self.assertEqual(self.js("document.querySelectorAll('li.msg').length"), n_li)  # never routed automatically
        after = self.rows(cid)
        new = [r for r in after if r["id"] not in {x["id"] for x in before}]
        self.assertEqual([r["role"] for r in new], ["assistant"])  # no new user row
        self.assertEqual(json.loads(new[0]["usage"]).get("retry_of"), mid)
        self.br.click("[data-testid=retry-show]")
        self.br.wait(f"document.querySelectorAll('li.msg').length === {n_li + 1}")

    def test_ur7_lost_response_after_real_commit_stays_locked_and_check_reads_only(self):  # REAL commit + INJECTED loss: UR11, UR13
        cid, mid = self.unreadable()
        self.open(cid, {"retry": {"lose": True}})
        self.queue(f2c("Retried idea (fictional)."))
        n0 = len(self.payloads())
        self.br.click("[data-testid=msg-retry]")
        self.br.wait("(document.querySelector('[data-testid=retry-status]').innerText || '').includes('outcome is unknown')")
        self.assertIn("may have been used", self.status())
        self.assertEqual(len(self.payloads()) - n0, 1)
        self.assertEqual(sum(1 for r in self.rows(cid) if r["usage"] and json.loads(r["usage"]).get("retry_of") == mid), 1)
        self.js("window.__urMode = {}")
        self.settle()
        self.assertEqual(self.log("/retry"), 1)  # no automatic retransmission
        self.br.click("[data-testid=retry-check]")
        self.br.wait("(document.querySelector('[data-testid=retry-status]').innerText || '').includes('one linked retry reply observed')")
        self.assertTrue(self.js("document.querySelector('[data-testid=msg-retry]').disabled"))
        self.assertEqual(self.log("/retry"), 1)

    def test_ur8_injected_malformed_and_unchanged_201_stay_locked(self):  # INJECTED: UR9, UR10, UR11, UR13
        cid, mid = self.unreadable()
        n0 = len(self.payloads())
        self.open(cid, {"retry": {"replace": "{}", "status": 201}})
        self.br.click("[data-testid=msg-retry]")
        self.br.wait("(document.querySelector('[data-testid=retry-status]').innerText || '').includes('could not be confirmed')")
        self.assertTrue(self.js("document.querySelector('[data-testid=msg-retry]').disabled"))
        self.br.click("[data-testid=retry-check]")
        self.br.wait("(document.querySelector('[data-testid=retry-status]').innerText || '').includes('does not prove')")
        self.assertTrue(self.js("document.querySelector('[data-testid=msg-retry]').disabled"))
        conv = self.call("GET", f"/api/brands/{self.A}/conversations/{cid}")[1]
        self.open(cid, {"retry": {"replace": conv, "status": 201}})
        self.br.click("[data-testid=msg-retry]")
        self.br.wait("(document.querySelector('[data-testid=retry-status]').innerText || '').includes('No new reply was recorded')")
        self.assertTrue(self.js("document.querySelector('[data-testid=msg-retry]').disabled"))
        self.assertEqual(len(self.payloads()), n0)  # injected: the real route was never called

    def test_ur9_real_known_refusal_before_any_call(self):  # REAL: UR12
        cid, mid = self.unreadable()
        self.open(cid)
        self.queue(f2c("A later reply (fictional)."))
        self.say(cid, "And another idea? (fictional)")  # the rendered unreadable reply is no longer the server's latest
        n0 = len(self.payloads())
        self.br.click("[data-testid=msg-retry]")
        self.br.wait("(document.querySelector('[data-testid=retry-status]').innerText || '').includes('Refused before any call')")
        self.assertIn("latest", self.status())
        self.assertTrue(self.js("document.querySelector('[data-testid=msg-retry]').disabled"))
        self.assertEqual(len(self.payloads()), n0)

    def test_ur10_detached_controls_send_nothing(self):  # INJECTED log: UR15
        cid, mid = self.unreadable()
        self.open(cid, {"retry": {"replace": "{}", "status": 201}})
        self.br.click("[data-testid=msg-retry]")
        self.br.wait("document.querySelector('[data-testid=retry-check]')")
        self.js("window.__k = ['msg-retry', 'retry-check', 'raw-again'].map(t => document.querySelector(`[data-testid=${t}]`));"
                "window.__kd = document.querySelector('[data-testid=raw-details]')")
        self.js("location.hash = '#/brands'")
        self.br.wait_route("#/brands")
        self.js("window.__urLog = []")
        self.js("window.__k.forEach(x => x && (x.disabled = false, x.hidden = false, x.click())); window.__kd.open = true")
        self.settle()
        self.assertEqual(self.js("window.__urLog.filter(x => /\\/(raw|retry)$|\\/conversations\\/cv_[0-9a-f]{16}$/.test(x)).length"), 0)


if __name__ == "__main__":
    unittest.main()
