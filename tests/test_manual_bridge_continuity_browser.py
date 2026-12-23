"""CW-PARALLEL-MANUAL-BRIDGE-CONTINUITY-01 (docs/MANUAL_BRIDGE_CONTINUITY_ACCEPTANCE.md MB1–MB14) in headless Chrome (tests/cdp.py).

Real server with the TEST FIXTURE runtime; fictional data only; no model is called (the bridge never calls one). Outcomes marked
INJECTED replace or wrap window.fetch in the page; every other observation is the real server's. Results: the acceptance document.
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
GETS = """(() => { const f = window.fetch; window.__mbGets = []; window.fetch = (u, o) => {
  if (!o || !o.method || o.method === 'GET') window.__mbGets.push(String(u)); return f(u, o); }; })()"""
# INJECTED: hold the next browser SHA-256 digest until window.__mbDigestGo() is called.
HOLD_DIGEST = """(() => { const d = crypto.subtle.digest.bind(crypto.subtle); window.__mbDigestHeld = 0; crypto.subtle.digest = async (a, b) => {
  if (!window.__mbDigestHeld) { window.__mbDigestHeld = 1; await new Promise(r => { window.__mbDigestGo = r; }); } return d(a, b); }; })()"""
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
                           "understanding": {"intent": "explore", "deliverable": "reply", "exclusions": [], "constraints": [], "user_material": []},
                           "needs": [], "reply": reply, "claims": [], "specialists": []})

    def reopen(self, tid=None):  # the list is a collapsed <details>: open it so the click is a visible user action
        self.br.wait(f"{Q}('[data-testid=bridge-turns]')")
        self.js(f"{Q}('[data-testid=bridge-turns]').open = true")
        if tid is None:
            self.br.click("[data-testid=bridge-reopen]")
        else:
            self.br.click(f"[data-testid=bridge-reopen][data-turn={tid}]")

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
        self.reopen()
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
        self.reopen()
        self.br.wait(f"{Q}('[data-testid=bridge-reply]')")
        self.paste(self.bound(d))
        self.br.click("[data-testid=bridge-import]")
        self.br.wait(f"{Q}('[data-testid=bridge-check]')")
        self.assertEqual(self.js(f"{Q}('[data-testid=bridge-check]').dataset.status"), "answered")
        t = self.rows("SELECT status, reply_message_id FROM bridge_turns WHERE id=?", d["turn"]["id"])[0]
        self.assertEqual(t["status"], "answered")
        self.assertEqual(self.js(f"{Q}('[data-testid=bridge-import-added]').dataset.reply"), t["reply_message_id"])  # MB9b: still visible
        self.assertEqual(self.js(f"{Q}('[data-testid=bridge-check]').dataset.verdict"), "answered-this")
        self.assertTrue(self.js(f"!!{Q}('[data-testid=bridge-refresh]')"))
        n = len(self.rows("SELECT id FROM messages WHERE conversation_id=?", cid))
        self.br.click("[data-testid=bridge-refresh]")  # MB12: explicit refresh redraws the thread with the reply
        self.br.wait(f"{Q}('[data-testid=conv-messages]').children.length === {n}")

    # MB9 / F2-D Y7: plain text without acknowledgement is a note; turn stays open; acknowledged repeat is deliberate
    def test_mb9_unbound_note_then_acknowledged(self):
        cid = self.conv()
        d = self.export_api(cid, "Fictional: plain text path")
        self.open(cid)
        self.reopen()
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
        self.assertTrue(self.js(f"{Q}('[data-testid=bridge-import]').disabled"))  # MB10a: still locked after the read
        self.assertTrue(self.js(f"!!{Q}('[data-testid=bridge-repeat]')"))  # verified open read: deliberate unlock offered

    # MB11: INJECTED lost import after real commit; no implicit retry; read shows a matching receipt; answered → no repeat
    def test_mb11_lost_import_no_retry(self):
        cid = self.conv()
        d = self.export_api(cid, "Fictional: lost import")
        self.open(cid)
        self.reopen()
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
        self.reopen()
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
        self.js(f"window.__mbBox = {Q}('[data-testid=bridge-box]')")
        h = f"#/partner?brand={self.A}&conv={other}"
        self.js(f"location.hash = {json.dumps(h)}")
        self.br.wait_route(h)
        self.br.wait(f"{Q}('[data-testid=conv-messages]').dataset.conv === {json.dumps(other)}")
        self.assertEqual(self.js("window.__mbBox.dataset.phase"), "exporting")
        self.js("window.__mbGo()")
        self.br.wait("window.__mbBox.dataset.phase === 'open'")  # the late response has been taken in, off screen
        self.assertIsNone(self.js(f"{Q}('[data-testid=bridge-package]')"))
        self.assertEqual(self.js(f"{Q}('[data-testid=bridge-box]').dataset.phase"), "idle")

    # MB13: copy only by click, only from a live box (detached retained control does nothing)
    def test_mb13_copy_guard(self):
        cid = self.conv()
        self.export_api(cid, "Fictional: copy me")
        self.open(cid)
        self.reopen()
        self.br.wait(f"{Q}('[data-testid=bridge-copy]')")
        self.js("window.__mbCopies = 0; navigator.clipboard.writeText = async () => { window.__mbCopies++; }")  # INJECTED clipboard stub
        self.js(f"window.__mbOld = {Q}('[data-testid=bridge-copy]')")
        self.assertEqual(self.js("window.__mbCopies"), 0)
        self.js(f"{Q}('[data-testid=bridge-box]').remove(); window.__mbOld.click()")
        self.assertEqual(self.js("window.__mbCopies"), 0)


    # ---------- Amendment 1 (CW-PARALLEL-MANUAL-BRIDGE-CONTINUITY-02) ----------
    def _to_form(self, cid, d, text="Fictional: amendment path"):
        self.open(cid)
        self.reopen(d["turn"]["id"])
        self.br.wait(f"{Q}('[data-testid=bridge-reply]')")

    # MB1a: retained controls of a replaced view in the same mounted box do nothing
    def test_mb1a_retained_controls_after_reopen(self):
        cid = self.conv()
        d1, d2 = self.export_api(cid, "Fictional one"), self.export_api(cid, "Fictional two")
        self._to_form(cid, d1)
        self.paste("Fictional plain-text answer.")
        self.js(f"window.__mbOldImp = {Q}('[data-testid=bridge-import]'); window.__mbOldCopy = {Q}('[data-testid=bridge-copy]')")
        self.reopen(d2["turn"]["id"])
        self.br.wait(f"{Q}('[data-testid=bridge-turn-head]').dataset.turn === {json.dumps(d2['turn']['id'])}")
        self.js("window.__mbCopies = 0; navigator.clipboard.writeText = async () => { window.__mbCopies++; }")  # INJECTED clipboard stub
        self.js(COUNT)
        self.js(GETS)
        self.js("window.__mbOldImp.click(); window.__mbOldCopy.click()")
        self.assertEqual(self.js("window.__mbPosts"), 0)
        self.assertEqual(self.js("window.__mbGets.length"), 0)
        self.assertEqual(self.js("window.__mbCopies"), 0)
        self.assertEqual(len(self.rows("SELECT id FROM bridge_imports WHERE turn_id=?", d1["turn"]["id"])), 0)

    # MB1b: navigation during the digest → no GET afterwards, nothing drawn
    def test_mb1b_no_read_after_navigation_during_digest(self):
        cid, other = self.conv(), self.conv()
        d = self.export_api(cid, "Fictional: digest hold")
        self._to_form(cid, d)
        self.paste(self.bound(d))
        self.js(FAKE_NEXT % (json.dumps("/reply"), json.dumps({"error": "server unavailable (injected)"}), 503))
        self.br.click("[data-testid=bridge-import]")
        self.br.wait(f"{Q}('[data-testid=bridge-import-unknown]')")
        self.js(HOLD_DIGEST)
        self.br.click("[data-testid=bridge-check-btn]")
        self.br.wait("window.__mbDigestHeld === 1")
        self.js(GETS)
        h = f"#/partner?brand={self.A}&conv={other}"
        self.js(f"location.hash = {json.dumps(h)}")
        self.br.wait_route(h)
        self.br.wait(f"{Q}('[data-testid=conv-messages]').dataset.conv === {json.dumps(other)}")
        self.js("window.__mbGets = []; window.__mbDigestGo()")
        self.br.wait("true")
        self.assertEqual([u for u in self.js("window.__mbGets") if d["turn"]["id"] in u], [])

    # MB9a: INJECTED 201 whose reply row carries the wrong package hash → no candidate, unknown
    def test_mb9a_wrong_context_hash_no_candidate(self):
        cid = self.conv()
        d = self.export_api(cid, "Fictional: wrong context")
        st, conv = self.call("GET", f"/api/brands/{self.A}/conversations/{cid}")
        fake = {"id": "ms_" + "a" * 16, "conversation_id": cid, "brand_id": self.A, "role": "assistant", "text": "x",
                "runtime": {"provider": "manual_bridge", "turn": d["turn"]["id"]}, "context_sha256": "0" * 64}
        self._to_form(cid, d)
        self.paste(self.bound(d))
        self.js(FAKE_NEXT % (json.dumps("/reply"), json.dumps({**conv, "messages": conv["messages"] + [fake]}), 201))
        self.br.click("[data-testid=bridge-import]")
        self.br.wait(f"{Q}('[data-testid=bridge-import-unknown]')")
        self.assertIsNone(self.js(f"{Q}('[data-testid=bridge-import-added]')"))
        self.assertTrue(self.js(f"{Q}('[data-testid=bridge-import]').disabled"))

    # MB9b: INJECTED 201 candidate but the real turn has no matching accepted receipt → unknown, locked, recheck only
    def test_mb9b_candidate_without_receipt_unknown(self):
        cid = self.conv()
        d = self.export_api(cid, "Fictional: candidate only")
        st, conv = self.call("GET", f"/api/brands/{self.A}/conversations/{cid}")
        fake = {"id": "ms_" + "b" * 16, "conversation_id": cid, "brand_id": self.A, "role": "assistant", "text": "x",
                "runtime": {"provider": "manual_bridge", "turn": d["turn"]["id"]}, "context_sha256": d["turn"]["package_sha256"]}
        self._to_form(cid, d)
        self.paste(self.bound(d))
        self.js(FAKE_NEXT % (json.dumps("/reply"), json.dumps({**conv, "messages": conv["messages"] + [fake]}), 201))
        self.br.click("[data-testid=bridge-import]")
        self.br.wait(f"{Q}('[data-testid=bridge-check]')")
        self.assertEqual(self.js(f"{Q}('[data-testid=bridge-check]').dataset.verdict"), "unknown")
        self.assertEqual(self.js(f"{Q}('[data-testid=bridge-import-added]').dataset.reply"), fake["id"])  # stays visible
        self.assertIsNone(self.js(f"{Q}('[data-testid=bridge-repeat]')"))
        self.assertTrue(self.js(f"{Q}('[data-testid=bridge-import]').disabled"))

    # MB7a: INJECTED malformed receipt entries → the read is not confirmed and nothing is shown
    def test_mb7a_malformed_receipts_refused(self):
        cid = self.conv()
        d = self.export_api(cid, "Fictional: malformed receipts")
        self.open(cid)
        self.js(FAKE_NEXT % (json.dumps(d["turn"]["id"]), json.dumps({**d["turn"], "imports": [None]}), 200))
        self.reopen(d["turn"]["id"])
        self.br.wait(f"{Q}('[data-testid=bridge-reopen-bad]')")
        self.assertIn("receipt", self.js(f"{Q}('[data-testid=bridge-reopen-bad]').textContent"))
        self.assertIsNone(self.js(f"{Q}('[data-testid=bridge-package]')"))

    # MB10a: INJECTED 409; the turn is then answered (real, outside the page); the read keeps the form locked
    def test_mb10a_refusal_then_answered_stays_locked(self):
        cid = self.conv()
        d = self.export_api(cid, "Fictional: refusal then answered")
        self._to_form(cid, d)
        self.paste(self.bound(d))
        self.js(FAKE_NEXT % (json.dumps("/reply"), json.dumps({"error": "refused (injected)"}), 409))
        self.br.click("[data-testid=bridge-import]")
        self.br.wait(f"{Q}('[data-testid=bridge-refused]')")
        self.assertTrue(self.js(f"{Q}('[data-testid=bridge-import]').disabled"))
        st, _ = self.call("POST", f"/api/brands/{self.A}/conversations/{cid}/bridge/{d['turn']['id']}/reply",
                          {"raw": self.bound(d, "Fictional: answered elsewhere"), "declared_runtime": "fixture"})
        self.assertEqual(st, 201)
        self.br.click("[data-testid=bridge-check-btn]")
        self.br.wait(f"{Q}('[data-testid=bridge-check]')")
        self.assertEqual(self.js(f"{Q}('[data-testid=bridge-check]').dataset.status"), "answered")
        self.assertIsNone(self.js(f"{Q}('[data-testid=bridge-repeat]')"))
        self.assertTrue(self.js(f"{Q}('[data-testid=bridge-import]').disabled"))

    # MB11a: INJECTED failed read keeps the form locked and offers only a recheck; the real recheck then succeeds
    def test_mb11a_failed_read_then_recheck(self):
        cid = self.conv()
        d = self.export_api(cid, "Fictional: failed read")
        self._to_form(cid, d)
        self.paste(self.bound(d))
        self.js(LOSE_NEXT % (json.dumps("/reply"),))
        self.br.click("[data-testid=bridge-import]")
        self.br.wait(f"{Q}('[data-testid=bridge-import-unknown]')")
        self.js(FAKE_NEXT % (json.dumps(d["turn"]["id"]), json.dumps({"error": "unavailable (injected)"}), 500))
        self.br.click("[data-testid=bridge-check-btn]")
        self.br.wait(f"{Q}('[data-testid=bridge-read-failed]')")
        self.assertIsNone(self.js(f"{Q}('[data-testid=bridge-repeat]')"))
        self.assertTrue(self.js(f"{Q}('[data-testid=bridge-import]').disabled"))
        self.br.click("[data-testid=bridge-check-btn]")
        self.br.wait(f"{Q}('[data-testid=bridge-check]')")
        self.assertEqual(self.js(f"{Q}('[data-testid=bridge-check]').dataset.status"), "answered")
        self.assertEqual(len(self.rows("SELECT id FROM bridge_imports WHERE turn_id=?", d["turn"]["id"])), 1)

    # MB5a: uncertain export beside an earlier verified package; failed read offers no unlock; old check is retired
    def test_mb5a_export_uncertainty_with_earlier_package(self):
        cid = self.conv()
        d = self.export_api(cid, "Fictional: earlier package")
        self.open(cid)
        self.reopen(d["turn"]["id"])
        self.br.wait(f"{Q}('[data-testid=bridge-package]')")
        self.js(LOSE_NEXT % (json.dumps("/bridge"),))
        self.br.type_into("#conv-text", "Fictional: uncertain words")
        self.br.click("[data-testid=bridge-export]")
        self.br.wait(f"{Q}('[data-testid=bridge-export-unknown]')")
        self.assertEqual(self.js(f"{Q}('[data-testid=bridge-earlier]').dataset.turn"), d["turn"]["id"])
        self.js(FAKE_NEXT % (json.dumps(f"/conversations/{cid}"), json.dumps({"error": "unavailable (injected)"}), 500))
        self.br.click("[data-testid=bridge-export-check-btn]")
        self.br.wait(f"{Q}('[data-testid=bridge-export-read-failed]')")
        self.assertIsNone(self.js(f"{Q}('[data-testid=bridge-export-repeat]')"))
        self.br.click("[data-testid=bridge-export-check-btn]")  # recheck (real read)
        self.br.wait(f"{Q}('[data-testid=bridge-export-observed]')")
        self.assertEqual(self.js(f"{Q}('[data-testid=bridge-export-observed]').dataset.count"), "1")
        self.js(f"window.__mbOldCheck = {Q}('[data-testid=bridge-export-check-btn]')")
        self.br.click("[data-testid=bridge-export-repeat-ack]")
        self.br.click("[data-testid=bridge-export-repeat]")
        self.js(GETS)
        self.js("window.__mbOldCheck.click()")  # unlocked: the retired check does nothing
        self.assertEqual(self.js("window.__mbGets.length"), 0)

    # ---------- Port to main (issue #154): E1 nothing typed is lost, E2 no crossing, E3 uncertainty is named ----------
    def goto(self, h, discard=False):  # in-app navigation: the page and its memory stay
        self.js(f"location.hash = {json.dumps(h)}")
        if discard:
            self.br.wait("document.querySelector('dialog[open] #dialog-confirm')")
            self.br.click("#dialog-confirm")
        self.br.wait_route(h)

    def talk(self, cid, b=None, discard=False):
        self.goto(f"#/partner?brand={b or self.A}&conv={cid}", discard)
        self.br.wait(f"{Q}('[data-testid=conv-messages]').dataset.conv === {json.dumps(cid)} && {Q}('[data-testid=bridge-export]')")

    def redraw(self):
        self.js("window.__mbMain = document.querySelector('#conv-text'); route()")
        self.br.wait("document.querySelector('#conv-text') && document.querySelector('#conv-text') !== window.__mbMain")

    def val(self, testid):
        return self.js(f"({Q}('[data-testid={testid}]') || {{value: null}}).value")

    def disabled(self, testid):
        return self.js(f"({Q}('[data-testid={testid}]') || {{disabled: null}}).disabled")

    def words(self, value=None):
        if value is None:
            return self.js(f"{Q}('#conv-text').value")
        self.js(f"(() => {{ const t = {Q}('#conv-text'); t.value = {json.dumps(value)}; t.dispatchEvent(new Event('input')); }})()")

    def test_e1_pasted_reply_survives_redraw_and_return(self):
        cid, other = self.conv(), self.conv()
        d = self.export_api(cid, "Fictional: keep my paste")
        self.export_api(other, "Fictional: the other turn")
        self._to_form(cid, d)
        self.paste("Fictional long pasted reply.", "my tool (fictional)")
        self.br.click("[data-testid=bridge-ack]")

        def kept(where):
            self.br.wait(f"{Q}('[data-testid=bridge-export]')")
            self.assertEqual((self.val("bridge-reply"), self.val("bridge-tool"), self.js(f"!!({Q}('[data-testid=bridge-ack]') || {{}}).checked")),
                             ("Fictional long pasted reply.", "my tool (fictional)", True), where)
        self.redraw()
        kept("redraw")
        self.talk(other)
        self.assertNotIn("Fictional long pasted reply.", self.js("[...document.querySelectorAll('textarea')].map(x => x.value).join('|')"))  # E2
        self.reopen()
        self.br.wait(f"{Q}('[data-testid=bridge-reply]')")
        self.assertEqual((self.val("bridge-reply"), self.val("bridge-tool")), ("", ""))  # E2
        self.talk(cid)
        kept("another conversation and back")
        self.goto("#/projects")
        self.talk(cid)
        kept("another page and back")
        self.goto("#/brands")
        self.js(f"switchWorkspace({json.dumps(self.B)}, '#/brands')")
        self.br.wait(f"document.body.dataset.workspace === {json.dumps(self.B)}")
        self.br.wait_route("#/brands")
        self.talk(self.conv(b=self.B), b=self.B)
        self.assertIsNone(self.val("bridge-reply"))  # E2
        self.talk(cid)
        kept("another workspace and back")
        self.js(COUNT)
        self.assertEqual(self.js("window.__mbPosts"), 0)

    def test_e1_pasted_reply_survives_other_turn_and_new_package(self):
        cid = self.conv()
        d1, d2 = self.export_api(cid, "Fictional one"), self.export_api(cid, "Fictional two")
        self._to_form(cid, d1)
        self.paste("Fictional reply for turn one.")
        self.reopen(d2["turn"]["id"])
        self.br.wait(f"{Q}('[data-testid=bridge-turn-head]').dataset.turn === {json.dumps(d2['turn']['id'])}")
        self.assertEqual(self.val("bridge-reply"), "")  # E2: not under another turn
        self.words("Fictional: a third package")
        self.br.click("[data-testid=bridge-export]")
        self.br.wait(f"{Q}('[data-testid=bridge-turn-head]').textContent.startsWith('Prepared now')")
        self.assertEqual(self.val("bridge-reply"), "")
        self.reopen(d1["turn"]["id"])
        self.br.wait(f"{Q}('[data-testid=bridge-turn-head]').dataset.turn === {json.dumps(d1['turn']['id'])}")
        self.assertEqual(self.val("bridge-reply"), "Fictional reply for turn one.")

    def test_e1_failed_reopen_keeps_pasted_reply(self):
        cid = self.conv()
        d1, d2 = self.export_api(cid, "Fictional one"), self.export_api(cid, "Fictional two")
        self._to_form(cid, d1)
        self.paste("Fictional reply to keep.")
        self.js(FAKE_NEXT % (json.dumps(d2["turn"]["id"]), json.dumps({"error": "unavailable (injected)"}), 500))
        self.reopen(d2["turn"]["id"])
        self.br.wait(f"{Q}('[data-testid=bridge-box]').textContent.includes('unavailable (injected)')")
        self.assertEqual(self.val("bridge-reply"), "Fictional reply to keep.")

    def test_e1_typed_request_survives_workspace_switch(self):
        cid = self.conv()
        self.open(cid)
        self.br.type_into("#conv-text", "Fictional: request I have not sent")
        self.talk(self.conv(b=self.B), b=self.B, discard=True)
        self.assertEqual(self.words(), "")  # E2
        self.talk(cid)
        self.assertEqual(self.words(), "Fictional: request I have not sent")

    def test_e1_cleared_request_stays_cleared_after_workspace_switch(self):
        cid = self.conv()
        self.open(cid)
        self.br.type_into("#conv-text", "Fictional: then removed")
        self.words("")
        self.talk(self.conv(b=self.B), b=self.B)
        self.talk(cid)
        self.assertEqual(self.words(), "")

    def test_e1_answered_elsewhere_keeps_unrecorded_reply(self):
        cid = self.conv()
        d = self.export_api(cid, "Fictional: answered elsewhere")
        d2 = self.export_api(cid, "Fictional: second")
        self._to_form(cid, d2)
        self.paste("Fictional reply that was never added.")
        self.reopen(d["turn"]["id"])
        self.br.wait(f"{Q}('[data-testid=bridge-turn-head]').dataset.turn === {json.dumps(d['turn']['id'])}")
        st, _ = self.call("POST", f"/api/brands/{self.A}/conversations/{cid}/bridge/{d2['turn']['id']}/reply",
                          {"raw": self.bound(d2, "Fictional: the other answer"), "declared_runtime": "fixture"})
        self.assertEqual(st, 201)
        self.reopen(d2["turn"]["id"])
        self.br.wait(f"{Q}('[data-testid=bridge-turn-head]').dataset.status === 'answered'")
        self.assertEqual(self.val("bridge-reply"), "Fictional reply that was never added.")
        self.assertTrue(self.disabled("bridge-import"))

    def test_e3_lost_import_stays_locked_after_redraw_and_reopen(self):
        cid = self.conv()
        d, d2 = self.export_api(cid, "Fictional: lost then redraw"), self.export_api(cid, "Fictional: another")
        self._to_form(cid, d2)
        raw = "Fictional plain text, response lost."
        self.paste(raw)
        self.js(LOSE_NEXT % (json.dumps("/reply"),))
        self.br.click("[data-testid=bridge-import]")
        self.br.wait(f"{Q}('[data-testid=bridge-import-unknown]')")

        def locked(where):
            self.assertIsNotNone(self.js(f"{Q}('[data-testid=bridge-import-unknown]')"), where)
            self.assertEqual((self.val("bridge-reply"), self.disabled("bridge-import")), (raw, True), where)
        self.redraw()
        locked("redraw")
        self.talk(self.conv())
        self.talk(cid)
        locked("return")
        self.reopen(d["turn"]["id"])
        self.br.wait(f"{Q}('[data-testid=bridge-turn-head]').dataset.turn === {json.dumps(d['turn']['id'])}")
        self.reopen(d2["turn"]["id"])
        self.br.wait(f"{Q}('[data-testid=bridge-turn-head]').dataset.turn === {json.dumps(d2['turn']['id'])}")
        locked("reopen")

    def test_e3_lost_export_stays_locked_after_redraw_and_return(self):
        cid = self.conv()
        self.open(cid)
        self.js(LOSE_NEXT % (json.dumps("/bridge"),))
        self.br.type_into("#conv-text", "Fictional: lost export then redraw")
        self.br.click("[data-testid=bridge-export]")
        self.br.wait(f"{Q}('[data-testid=bridge-export-unknown]')")
        self.redraw()
        self.talk(self.conv())
        self.assertIsNone(self.js(f"{Q}('[data-testid=bridge-export-unknown]')"))  # E2
        self.talk(cid)
        self.assertIsNotNone(self.js(f"{Q}('[data-testid=bridge-export-unknown]')"))
        self.assertEqual(self.words(), "Fictional: lost export then redraw")
        self.js(COUNT)
        self.br.click("[data-testid=bridge-export]")
        self.assertEqual(self.js("window.__mbPosts"), 0)
        self.br.click("[data-testid=bridge-export-check-btn]")
        self.br.wait(f"{Q}('[data-testid=bridge-export-observed]')")
        self.assertEqual(self.js(f"{Q}('[data-testid=bridge-export-observed]').dataset.count"), "1")  # counted although now rendered

    def test_e1_slow_export_finishes_after_navigation(self):
        cid = self.conv()
        self.open(cid)
        self.js(HOLD_NEXT % (json.dumps("/bridge"),))
        self.br.type_into("#conv-text", "Fictional: slow export")
        self.br.click("[data-testid=bridge-export]")
        self.br.wait("window.__mbHeld === 1")
        self.goto("#/projects")
        self.talk(cid)
        self.assertEqual(self.words(), "Fictional: slow export")
        self.js(COUNT)
        self.br.click("[data-testid=bridge-export]")  # still in flight after the redraw: no second POST
        self.assertEqual(self.js("window.__mbPosts"), 0)
        self.js("window.__mbGo()")
        self.br.wait(f"{Q}('[data-testid=bridge-package]') && {Q}('#conv-text').value === ''")
        self.assertEqual(len(self.rows("SELECT id FROM bridge_turns WHERE conversation_id=?", cid)), 1)

    def test_e3_export_across_workspace_switch_is_unknown(self):
        cid = self.conv()
        self.open(cid)
        self.js(HOLD_NEXT % (json.dumps("/bridge"),))
        self.br.type_into("#conv-text", "Fictional: switch during export")
        self.br.click("[data-testid=bridge-export]")
        self.br.wait("window.__mbHeld === 1")
        self.talk(self.conv(b=self.B), b=self.B, discard=True)
        self.js("window.__mbGo()")
        self.br.pump(1)
        self.assertIsNone(self.js(f"{Q}('[data-testid=bridge-export-unknown]')"))  # E2
        self.talk(cid)
        self.br.wait(f"{Q}('[data-testid=bridge-export-unknown]')")
        self.assertEqual(self.words(), "Fictional: switch during export")

    def test_e1_slow_import_finishes_after_navigation(self):
        cid = self.conv()
        d = self.export_api(cid, "Fictional: slow import")
        self._to_form(cid, d)
        raw = self.bound(d)
        self.paste(raw)
        self.js(HOLD_NEXT % (json.dumps("/reply"),))
        self.br.click("[data-testid=bridge-import]")
        self.br.wait("window.__mbHeld === 1")
        self.goto("#/projects")
        self.js("window.__mbGo()")
        self.br.pump(1)
        self.talk(cid)
        self.assertEqual(self.val("bridge-reply"), raw)
        self.assertTrue(self.disabled("bridge-import"))
        self.br.click("[data-testid=bridge-check-btn]")
        self.br.wait(f"{Q}('[data-testid=bridge-check]')")
        self.assertEqual(self.js(f"{Q}('[data-testid=bridge-check]').dataset.verdict"), "answered-this")

    def test_e1_read_abandoned_by_navigation_can_be_repeated(self):
        cid = self.conv()
        d = self.export_api(cid, "Fictional: abandoned read")
        self._to_form(cid, d)
        self.paste(self.bound(d))
        self.js(LOSE_NEXT % (json.dumps("/reply"),))
        self.br.click("[data-testid=bridge-import]")
        self.br.wait(f"{Q}('[data-testid=bridge-import-unknown]')")
        self.js(HOLD_NEXT % (json.dumps(d["turn"]["id"]),))
        self.br.click("[data-testid=bridge-check-btn]")
        self.br.wait("window.__mbHeld === 1")
        self.goto("#/projects")
        self.js("window.__mbGo()")
        self.br.pump(1)
        self.talk(cid)
        self.br.click("[data-testid=bridge-check-btn]")
        self.br.wait(f"{Q}('[data-testid=bridge-check]')")

    # ---------- QA correction of 59d5a5e (F1-F3) ----------
    def send_held(self, words):
        self.js(HOLD_NEXT % (json.dumps("/messages"),))
        self.br.type_into("#conv-text", words)
        self.br.click("#conv-send")
        self.br.wait("window.__mbHeld === 1")

    def sent(self, words):  # the held Send has been released and the thread drawn again with it
        self.js("window.__mbGo()")
        self.br.wait(f"[...document.querySelectorAll('li[data-role=user]')].some(x => x.textContent.includes({json.dumps(words)}))")

    def test_e1_newer_words_survive_a_send_finishing_after_redraw(self):
        cid = self.conv()
        self.open(cid)
        self.send_held("Fictional: the sent words")
        self.redraw()
        self.br.type_into("#conv-text", "Fictional: newer words")
        self.sent("Fictional: the sent words")
        self.assertEqual(self.words(), "Fictional: newer words")

    def test_e1_newer_words_survive_a_send_finishing_after_return(self):
        cid = self.conv()
        self.open(cid)
        self.send_held("Fictional: sent before leaving")
        self.goto("#/projects")
        self.talk(cid)
        self.br.type_into("#conv-text", "Fictional: typed after returning")
        self.sent("Fictional: sent before leaving")
        self.assertEqual(self.words(), "Fictional: typed after returning")

    def test_e1_sent_words_are_cleared_after_a_redraw(self):
        cid = self.conv()
        self.open(cid)
        self.send_held("Fictional: sent and unchanged")
        self.redraw()
        self.sent("Fictional: sent and unchanged")
        self.assertEqual(self.words(), "")

    def test_e1_bridge_box_stays_on_screen_during_a_slow_redraw(self):
        cid = self.conv(project=self.pA)
        d = self.export_api(cid, "Fictional: slow redraw")
        self.open(cid, p=self.pA)
        self.reopen(d["turn"]["id"])
        self.br.wait(f"{Q}('[data-testid=bridge-reply]')")
        self.paste("Fictional reply on screen.")
        self.js(HOLD_NEXT % (json.dumps("/assets"),))  # a later part of the partner page: the conversation part is already built
        self.js("window.__mbOld = document.querySelector('#conv-text'); route(); true")  # not awaited: the redraw is held
        self.br.wait("window.__mbHeld === 1")
        self.br.pump(0.5)
        self.assertTrue(self.js("document.querySelector('#conv-text') === window.__mbOld"))  # still the old page
        self.assertEqual(self.val("bridge-reply"), "Fictional reply on screen.")
        self.js("window.__mbGo()")
        self.br.wait("document.querySelector('#conv-text') !== window.__mbOld")
        self.assertEqual(self.val("bridge-reply"), "Fictional reply on screen.")
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=bridge-box]').length"), 1)

    def test_e3_read_cut_by_a_redraw_does_not_say_you_left(self):
        cid = self.conv()
        d, d2 = self.export_api(cid, "Fictional: redraw during read"), self.export_api(cid, "Fictional: second")
        self._to_form(cid, d2)
        self.paste(self.bound(d2))
        self.js(LOSE_NEXT % (json.dumps("/reply"),))
        self.br.click("[data-testid=bridge-import]")
        self.br.wait(f"{Q}('[data-testid=bridge-import-unknown]')")

        def cut(click, turn, done):
            self.js(HOLD_NEXT % (json.dumps(turn),))
            click()
            self.br.wait("window.__mbHeld === 1")
            self.redraw()
            self.js("window.__mbGo()")
            self.br.wait(done)
            text = self.js(f"{Q}('[data-testid=bridge-box]').textContent")
            self.assertNotIn("you left", text)
            self.assertIn("drawn again", text)
        cut(lambda: self.br.click("[data-testid=bridge-check-btn]"), d2["turn"]["id"], f"{Q}('[data-testid=bridge-read-failed]')")
        cut(lambda: self.reopen(d["turn"]["id"]), d["turn"]["id"],
            f"{Q}('[data-testid=bridge-box]').dataset.phase === 'idle'")

    # MB13a: positive copy of the current verified package by click
    def test_mb13a_copy_positive(self):
        cid = self.conv()
        d = self.export_api(cid, "Fictional: copy positive")
        self.open(cid)
        self.reopen(d["turn"]["id"])
        self.br.wait(f"{Q}('[data-testid=bridge-copy]')")
        self.js("window.__mbCopied = null; navigator.clipboard.writeText = async t => { window.__mbCopied = t; }")  # INJECTED clipboard stub
        self.br.click("[data-testid=bridge-copy]")
        self.br.wait(f"{Q}('[data-testid=bridge-copied]').textContent.includes('Copied')")
        self.assertEqual(self.js("window.__mbCopied"), d["package"])

if __name__ == "__main__":
    unittest.main()
