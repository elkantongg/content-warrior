"""CW-PARALLEL-MANUAL-BRIDGE-CONTINUITY-01 (docs/MANUAL_BRIDGE_CONTINUITY_ACCEPTANCE.md MB1–MB14) in headless Chrome (tests/cdp.py).

Real server with the TEST FIXTURE runtime; fictional data only; no model is called (the bridge never calls one). Outcomes marked
INJECTED replace or wrap window.fetch in the page; every other observation is the real server's. AUTHORED ONLY: not executed.
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import CHROME  # noqa: E402
from test_f2c import StructuredEnv  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402

Q = "document.querySelector"
# INJECTED: let the real request reach the server, then lose its response (a commit may have happened).
LOSE_NEXT = """(() => { const f = window.fetch; window.__mbLost = 0; window.fetch = async (u, o) => {
  if (o && o.method === 'POST' && String(u).includes(%s) && !window.__mbLost) { window.__mbLost = 1; await f(u, o); throw new TypeError('lost (injected)'); }
  return f(u, o); }; })()"""
# INJECTED: answer the next matching request with this body instead of the server's.
FAKE_NEXT = """(() => { const f = window.fetch; window.__mbFake = 0; window.fetch = async (u, o) => {
  if (String(u).includes(%s) && !window.__mbFake) { window.__mbFake = 1; return new Response(JSON.stringify(%s), {status: %d, headers: {'Content-Type': 'application/json'}}); }
  return f(u, o); }; })()"""
# INJECTED: hold the next matching request until window.__mbGo() is called; the real request then proceeds.
HOLD_NEXT = """(() => { const f = window.fetch; window.__mbHeld = 0; window.fetch = async (u, o) => {
  if (String(u).includes(%s) && !window.__mbHeld) { window.__mbHeld = 1; await new Promise(r => { window.__mbGo = r; }); }
  return f(u, o); }; })()"""
COUNT = """(() => { const f = window.fetch; window.__mbPosts = 0; window.fetch = (u, o) => {
  if (o && o.method === 'POST' && String(u).includes('/bridge')) window.__mbPosts++; return f(u, o); }; })()"""


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class ManualBridgeContinuity(StructuredEnv, unittest.TestCase):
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

    def open(self, cid, b=None, p=None):
        b = b or self.A
        self.br.navigate(new_link(self.tmp / "data"))
        self.br.wait("document.querySelector('#nav a') && document.body.dataset.workspace")
        if self.js("document.body.dataset.workspace") != b:
            self.js(f"switchWorkspace({json.dumps(b)}, '#/brands')")
            self.br.wait_route("#/brands")
        h = f"#/partner?brand={b}{f'&project={p}' if p else ''}&conv={cid}"
        self.js(f"location.hash = {json.dumps(h)}")
        self.br.wait_route(h)
        self.br.wait(f"{Q}('[data-testid=bridge-export]')")

    def export_api(self, cid, text, b=None):  # real server, outside the page
        st, d = self.call("POST", f"/api/brands/{b or self.A}/conversations/{cid}/bridge", {"text": text})
        self.assertEqual(st, 201, d)
        return d

    def rows(self, sql, *a):
        with self.db() as c:
            return [dict(r) for r in c.execute(sql, a)]

    def bound(self, d, reply="Fictional reply: open on the blue glaze."):
        t = d["turn"]
        return json.dumps({"contract": "f2c-1", "bridge": {"turn": t["id"], "revision": t["revision"]},
                           "understanding": {"intent": "explore", "deliverable": None, "exclusions": [], "constraints": [], "user_material": []},
                           "needs": [], "reply": reply, "claims": [], "specialists": []})

    def paste(self, raw, tool="fixture chat (fictional)"):
        self.js(f"(() => {{ const t = {Q}('[data-testid=bridge-reply]'); t.value = {json.dumps(raw)}; }})()")
        self.br.type_into("[data-testid=bridge-tool]", tool)

    # MB3/MB4: real export, validated package; newer words typed during flight are kept
    def test_mb3_mb4_export_keeps_newer_words(self):
        cid = self.conv()
        self.open(cid)
        self.js(HOLD_NEXT % (json.dumps("/bridge"),))
        self.br.type_into("#conv-text", "Fictional: three hooks for the kiln reel.")
        self.br.click("[data-testid=bridge-export]")
        self.br.wait("window.__mbHeld === 1")
        self.js(f"(() => {{ const t = {Q}('#conv-text'); t.value = 'newer words'; t.dispatchEvent(new Event('input')); }})()")
        self.br.click("[data-testid=bridge-export]")  # MB2: duplicate click during flight starts nothing
        self.js("window.__mbGo()")
        self.br.wait(f"{Q}('[data-testid=bridge-package]')")
        self.assertEqual(self.js(f"{Q}('#conv-text').value"), "newer words")
        self.assertEqual(len(self.rows("SELECT id FROM bridge_turns WHERE conversation_id=?", cid)), 1)
        self.assertIn("SHA-256 checked", self.js(f"{Q}('[data-testid=bridge-turn-head]').textContent"))

    # MB4: INJECTED foreign / mismatched package is never shown
    def test_mb4_malformed_export_not_shown(self):
        cid = self.conv()
        self.open(cid)
        real = self.export_api(self.conv(), "Fictional: other conversation's package")
        self.js(FAKE_NEXT % (json.dumps("/bridge"), json.dumps(real), 201))
        self.br.type_into("#conv-text", "Fictional words")
        self.br.click("[data-testid=bridge-export]")
        self.br.wait(f"{Q}('[data-testid=bridge-export-bad]')")
        self.assertIsNone(self.js(f"{Q}('[data-testid=bridge-package]')"))
        self.assertEqual(self.js(f"{Q}('[data-testid=bridge-box]').dataset.phase"), "uncertain")
        self.assertEqual(self.js(f"{Q}('#conv-text').value"), "Fictional words")

    # MB5: INJECTED lost response after a real commit; explicit read-only check; repeat needs acknowledgement
    def test_mb5_lost_export_check_and_deliberate_repeat(self):
        cid = self.conv()
        self.open(cid)
        self.js(LOSE_NEXT % (json.dumps("/bridge"),))
        self.br.type_into("#conv-text", "Fictional: lost package words")
        self.br.click("[data-testid=bridge-export]")
        self.br.wait(f"{Q}('[data-testid=bridge-export-unknown]')")
        self.assertEqual(len(self.rows("SELECT id FROM bridge_turns WHERE conversation_id=?", cid)), 1)  # real commit happened
        self.js(COUNT)
        self.br.click("[data-testid=bridge-export]")  # locked: no second POST
        self.assertEqual(self.js("window.__mbPosts"), 0)
        self.br.click("[data-testid=bridge-export-check-btn]")
        self.br.wait(f"{Q}('[data-testid=bridge-export-observed]')")
        self.assertEqual(self.js(f"{Q}('[data-testid=bridge-export-observed]').dataset.count"), "1")
        self.assertIn("not proof", self.js(f"{Q}('[data-testid=bridge-export-observed]').textContent"))
        self.assertTrue(self.js(f"{Q}('[data-testid=bridge-export-repeat]').disabled"))
        self.br.click("[data-testid=bridge-export-observed-turn]")
        self.br.wait(f"{Q}('[data-testid=bridge-package]')")
        self.assertEqual(self.js("window.__mbPosts"), 0)

    # MB6/MB7: reopen after redraw lists only this conversation's turns and verifies the package
    def test_mb6_mb7_reopen_after_redraw(self):
        cid, other = self.conv(), self.conv()
        d = self.export_api(cid, "Fictional: reopen me")
        self.export_api(other, "Fictional: not here")
        self.open(cid)
        self.br.wait(f"{Q}('[data-testid=bridge-turns]')")
        ids = self.js("[...document.querySelectorAll('[data-testid=bridge-reopen]')].map(x => x.dataset.turn)")
        self.assertEqual(ids, [d["turn"]["id"]])
        self.br.click("[data-testid=bridge-reopen]")
        self.br.wait(f"{Q}('[data-testid=bridge-package]')")
        self.assertEqual(self.js(f"{Q}('[data-testid=bridge-package]').value"), d["package"])
        self.assertEqual(self.js(f"{Q}('[data-testid=bridge-turn-head]').dataset.status"), "open")
        self.assertIn("Open does not mean fresh", self.js(f"{Q}('[data-testid=bridge-turn-state]').textContent"))

    # MB7: INJECTED wrong turn id / tampered package on reopen is not shown
    def test_mb7_reopen_wrong_turn_refused(self):
        cid = self.conv()
        d1, d2 = self.export_api(cid, "Fictional one"), self.export_api(cid, "Fictional two")
        self.open(cid)
        self.js(FAKE_NEXT % (json.dumps(d1["turn"]["id"]), json.dumps(d2["turn"]), 200))
        self.js(f"[...document.querySelectorAll('[data-testid=bridge-reopen]')].find(x => x.dataset.turn === {json.dumps(d1['turn']['id'])}).click()")
        self.br.wait(f"{Q}('[data-testid=bridge-reopen-bad]')")
        self.assertIsNone(self.js(f"{Q}('[data-testid=bridge-package]')"))
        bad = {**d1["turn"], "package": d1["package"] + " "}
        self.js(FAKE_NEXT % (json.dumps(d1["turn"]["id"]), json.dumps(bad), 200))
        self.js(f"[...document.querySelectorAll('[data-testid=bridge-reopen]')].find(x => x.dataset.turn === {json.dumps(d1['turn']['id'])}).click()")
        self.br.wait(f"{Q}('[data-testid=bridge-reopen-bad]').textContent.includes('size')")

    # MB9: real bound reply answers the turn; refresh only by explicit click
    def test_mb9_bound_reply_answered(self):
        cid = self.conv()
        d = self.export_api(cid, "Fictional: bound path")
        self.open(cid)
        self.br.click("[data-testid=bridge-reopen]")
        self.br.wait(f"{Q}('[data-testid=bridge-reply]')")
        self.paste(self.bound(d))
        self.br.click("[data-testid=bridge-import]")
        self.br.wait(f"{Q}('[data-testid=bridge-check]')")
        self.assertEqual(self.js(f"{Q}('[data-testid=bridge-check]').dataset.status"), "answered")
        t = self.rows("SELECT status, reply_message_id FROM bridge_turns WHERE id=?", d["turn"]["id"])[0]
        self.assertEqual(t["status"], "answered")
        self.assertEqual(self.js(f"{Q}('[data-testid=bridge-import-added]').dataset.reply"), t["reply_message_id"])
        self.assertTrue(self.js(f"!!{Q}('[data-testid=bridge-refresh]')"))

    # MB9 / F2-D Y7: plain text without acknowledgement is a note; turn stays open; acknowledged repeat is deliberate
    def test_mb9_unbound_note_then_acknowledged(self):
        cid = self.conv()
        d = self.export_api(cid, "Fictional: plain text path")
        self.open(cid)
        self.br.click("[data-testid=bridge-reopen]")
        self.br.wait(f"{Q}('[data-testid=bridge-reply]')")
        self.paste("Fictional plain-text answer.")
        self.br.click("[data-testid=bridge-import]")
        self.br.wait(f"{Q}('[data-testid=bridge-check]')")
        self.assertEqual(self.js(f"{Q}('[data-testid=bridge-check]').dataset.status"), "open")
        self.assertEqual(self.rows("SELECT status FROM bridge_turns WHERE id=?", d["turn"]["id"])[0]["status"], "open")
        self.assertTrue(self.js(f"{Q}('[data-testid=bridge-import]').disabled"))  # locked until deliberate unlock
        self.br.click("[data-testid=bridge-repeat-ack]")
        self.br.click("[data-testid=bridge-repeat]")
        self.br.click("[data-testid=bridge-ack]")
        self.br.click("[data-testid=bridge-import]")
        self.br.wait(f"{Q}('[data-testid=bridge-check]') && {Q}('[data-testid=bridge-check]').dataset.status === 'answered'")
        self.assertEqual(len(self.rows("SELECT id FROM bridge_imports WHERE turn_id=?", d["turn"]["id"])), 2)

    # MB10: real refusal (superseded) records a receipt; input kept; receipt shown on explicit read
    def test_mb10_superseded_refusal_receipt(self):
        cid = self.conv()
        d = self.export_api(cid, "Fictional: will be superseded")
        self.say(cid, "Fictional newer message")
        self.open(cid)
        self.js(f"[...document.querySelectorAll('[data-testid=bridge-reopen]')].find(x => x.dataset.turn === {json.dumps(d['turn']['id'])}).click()")
        self.br.wait(f"{Q}('[data-testid=bridge-reply]')")
        raw = self.bound(d)
        self.paste(raw)
        self.br.click("[data-testid=bridge-import]")
        self.br.wait(f"{Q}('[data-testid=bridge-refused]')")
        self.assertIn("superseded", self.js(f"{Q}('[data-testid=bridge-refused]').textContent"))
        self.assertEqual(self.js(f"{Q}('[data-testid=bridge-reply]').value"), raw)
        self.br.click("[data-testid=bridge-check-btn]")
        self.br.wait(f"{Q}('[data-testid=bridge-check]')")
        self.assertEqual(self.js(f"{Q}('[data-testid=bridge-check]').dataset.matches"), "1")
        self.assertEqual(self.js("document.querySelector('[data-testid=bridge-receipts] li').dataset.outcome"), "refused")

    # MB11: INJECTED lost import after real commit; no implicit retry; read shows a matching receipt; answered → no repeat
    def test_mb11_lost_import_no_retry(self):
        cid = self.conv()
        d = self.export_api(cid, "Fictional: lost import")
        self.open(cid)
        self.br.click("[data-testid=bridge-reopen]")
        self.br.wait(f"{Q}('[data-testid=bridge-reply]')")
        self.paste(self.bound(d))
        self.js(LOSE_NEXT % (json.dumps("/reply"),))
        self.br.click("[data-testid=bridge-import]")
        self.br.wait(f"{Q}('[data-testid=bridge-import-unknown]')")
        self.js(COUNT)
        self.br.click("[data-testid=bridge-import]")
        self.assertEqual(self.js("window.__mbPosts"), 0)
        self.br.click("[data-testid=bridge-check-btn]")
        self.br.wait(f"{Q}('[data-testid=bridge-check]')")
        self.assertEqual(self.js(f"{Q}('[data-testid=bridge-check]').dataset.status"), "answered")
        self.assertEqual(self.js(f"{Q}('[data-testid=bridge-check]').dataset.matches"), "1")
        self.assertIsNone(self.js(f"{Q}('[data-testid=bridge-repeat]')"))
        self.assertEqual(len(self.rows("SELECT id FROM bridge_imports WHERE turn_id=?", d["turn"]["id"])), 1)

    # MB9: INJECTED foreign conversation in a 201 → unknown, not success
    def test_mb9_foreign_import_response_unknown(self):
        cid, other = self.conv(), self.conv()
        d = self.export_api(cid, "Fictional: foreign response")
        st, foreign = self.call("GET", f"/api/brands/{self.A}/conversations/{other}")
        self.open(cid)
        self.br.click("[data-testid=bridge-reopen]")
        self.br.wait(f"{Q}('[data-testid=bridge-reply]')")
        self.paste(self.bound(d))
        self.js(FAKE_NEXT % (json.dumps("/reply"), json.dumps(foreign), 201))
        self.br.click("[data-testid=bridge-import]")
        self.br.wait(f"{Q}('[data-testid=bridge-import-unknown]')")
        self.assertIsNone(self.js(f"{Q}('[data-testid=bridge-import-added]')"))

    # MB1: a late response after navigation does not draw or clear anything
    def test_mb1_late_export_after_navigation(self):
        cid, other = self.conv(), self.conv()
        self.open(cid)
        self.js(HOLD_NEXT % (json.dumps("/bridge"),))
        self.br.type_into("#conv-text", "Fictional: late words")
        self.br.click("[data-testid=bridge-export]")
        self.br.wait("window.__mbHeld === 1")
        h = f"#/partner?brand={self.A}&conv={other}"
        self.js(f"location.hash = {json.dumps(h)}")
        self.br.wait_route(h)
        self.js("window.__mbGo()")
        self.br.wait(f"{Q}('[data-testid=conv-messages]').dataset.conv === {json.dumps(other)}")
        self.assertIsNone(self.js(f"{Q}('[data-testid=bridge-package]')"))
        self.assertEqual(self.js(f"{Q}('[data-testid=bridge-box]').dataset.phase"), "idle")

    # MB13: copy only by click, only from a live box (detached retained control does nothing)
    def test_mb13_copy_guard(self):
        cid = self.conv()
        self.export_api(cid, "Fictional: copy me")
        self.open(cid)
        self.br.click("[data-testid=bridge-reopen]")
        self.br.wait(f"{Q}('[data-testid=bridge-copy]')")
        self.js("window.__mbCopies = 0; navigator.clipboard.writeText = async () => { window.__mbCopies++; }")  # INJECTED clipboard stub
        self.js(f"window.__mbOld = {Q}('[data-testid=bridge-copy]')")
        self.assertEqual(self.js("window.__mbCopies"), 0)
        self.js(f"{Q}('[data-testid=bridge-box]').remove(); window.__mbOld.click()")
        self.assertEqual(self.js("window.__mbCopies"), 0)


if __name__ == "__main__":
    unittest.main()
