"""CW-PARALLEL-GLOBAL-NOTES-CONTINUITY-01 (docs/GNC01_ACCEPTANCE.md G1-G12): global founder notes in headless Chrome.

SOURCE ONLY: authored without any execution (no run, syntax check, parse or browser). Fictional notes only; never the
founder's data. Each method gets its own temporary data directory, server and browser (no shared state between methods).
Producer facts asserted through an independent API client (tests/harness.Client), not through the page.
"Simulated" below marks a reply fabricated by a Fetch intercept: it is a shape fault, never producer evidence.
Superseded by GNC02 (docs/GNC01_ACCEPTANCE.md amendment H9; replacements in tests/test_gnc02_browser.py): test_b (whitespace-only
change of a non-empty field is a deliberate clear, not a no-op), test_d (one workspace, may already be active), test_e
("Nothing was sent" copy is now "No PUT was sent"), test_g (expected row read after the refusal, not frozen before). They are
skipped, not deleted. arm()/paused() were corrected in place: unrelated paused requests are continued, not held.
"""
import base64
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import CHROME, Client, Server  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402

PATH = "/api/founder-preferences"
KEYS = ("working_style", "taste_notes", "review_preferences")
FIX = {"working_style": "Mornings for edits (fictional).", "taste_notes": "Muted palettes (fictional).", "review_preferences": "Two rounds (fictional)."}
LOG_JS = """(() => { if (window.__gn) return true; window.__gn = []; const f = window.fetch;
  window.fetch = (p, o) => { if (String(p).endsWith('/api/founder-preferences')) window.__gn.push((o && o.method) || 'GET'); return f(p, o); };
  return true; })()"""


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class GlobalNotesContinuity(unittest.TestCase):
    def setUp(self):  # per-method fixture; torn down even when the method fails
        self.tmp = tempfile.mkdtemp(prefix="cw-gnc01-")
        self.server = Server(self.tmp)
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.addCleanup(self.server.stop)
        self.c = Client(self.server)
        self.c.login()
        self.br = Browser()
        self.addCleanup(self.br.close)
        self.br.navigate(new_link(self.tmp))
        self.br.wait("document.querySelector('#nav a')")

    # ---------------------------------------------------------------- helpers
    def js(self, expr):
        return self.br.eval(expr)

    def row(self):
        st, d = self.c.call("GET", PATH)
        self.assertEqual(st, 200)
        return d

    def put(self, body):
        st, d = self.c.call("PUT", PATH, body)
        self.assertEqual(st, 200, d)
        return d

    def open_settings(self):
        self.js(LOG_JS)
        self.js("location.hash = '#/settings'")
        self.br.wait_route("#/settings")
        self.br.wait("document.querySelector('[data-testid=global-notes]')")
        self.js("window.__gn.length = 0")  # count only what the action under test sends

    def sent(self):
        return self.js("window.__gn.slice()")

    def status(self):
        return self.js("document.querySelector('[data-testid=gn-status]').innerText")

    def value(self, k):
        return self.js(f"document.querySelector('#pref-{k}').value")

    def clear(self, k):
        self.br.type_into(f"#pref-{k}", "x")
        self.br.send("Input.dispatchKeyEvent", {"type": "keyDown", "key": "Backspace", "code": "Backspace", "windowsVirtualKeyCode": 8})
        self.br.send("Input.dispatchKeyEvent", {"type": "keyUp", "key": "Backspace", "code": "Backspace", "windowsVirtualKeyCode": 8})
        self.assertEqual(self.value(k), "")

    def save(self):
        self.br.click("[data-testid=global-notes] button[type=submit]")

    def settled(self):
        self.br.wait("(() => { const s = document.querySelector('[data-testid=gn-status]'), b = document.querySelector('[data-testid=global-notes] button[type=submit]');"
                     " return s && !/…$/.test(s.innerText.trim()) && document.querySelector('#pref-working_style').readOnly === false && !!b; })()")
        self.br.pump(0.3)

    def arm(self, method, stage="Request"):
        """Intercept the next matching request; armed BEFORE the action and kept until released."""
        self.br.events.clear()
        self.br.send("Fetch.enable", {"patterns": [{"urlPattern": f"*{PATH}", "requestStage": stage}]})
        self._want = method

    def release(self, p):  # GNC02 H9: let an unrelated paused request through unchanged (request or response stage)
        verb = "Fetch.continueResponse" if "responseStatusCode" in p or "responseErrorReason" in p else "Fetch.continueRequest"
        self.br.send(verb, {"requestId": p["requestId"]})

    def paused(self):  # bounded wait (10 s); unrelated methods (e.g. the pre-save GET) are continued, not held
        for _ in range(100):
            for e in list(self.br.events):
                if e.get("method") != "Fetch.requestPaused":
                    continue
                self.br.events.remove(e)
                if e["params"]["request"]["method"] == self._want:
                    return e["params"]
                self.release(e["params"])
            self.br.pump(0.1)
        self.fail(f"{self._want} was not intercepted")

    def disarm(self):
        for e in [e for e in self.br.events if e.get("method") == "Fetch.requestPaused"]:
            self.br.events.remove(e)
            self.release(e["params"])
        self.br.send("Fetch.disable")

    def fulfill(self, p, code, body):  # SIMULATED reply: the server never answers this request
        raw = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.br.send("Fetch.fulfillRequest", {"requestId": p["requestId"], "responseCode": code,
                                              "responseHeaders": [{"name": "Content-Type", "value": "application/json"}],
                                              "body": base64.b64encode(raw).decode()})

    # ---------------------------------------------------------------- G1, G2, G3, G9: real initial read and first write
    def test_a_initial_empty_then_save_all_fields(self):
        self.assertEqual(self.row(), {"working_style": "", "taste_notes": "", "review_preferences": "", "updated_at": None})
        self.open_settings()
        for k in KEYS:
            self.assertEqual(self.value(k), "")
        self.assertIn("never sent in an AI context package", self.js("document.querySelector('[data-testid=global-notes]').innerText"))
        self.br.type_into("#pref-working_style", "  Mornings for edits (fictional).\n\n")
        self.assertIn("will be removed", self.js("document.querySelector('[data-testid=gn-field-working_style]').innerText"))
        self.br.type_into("#pref-taste_notes", FIX["taste_notes"])
        self.save()
        self.settled()
        self.assertEqual(self.sent(), ["GET", "PUT"])  # one pre-save read, one write
        r = self.row()
        self.assertEqual(r["working_style"], FIX["working_style"])  # producer strip, disclosed
        self.assertEqual(r["taste_notes"], FIX["taste_notes"])
        self.assertEqual(r["review_preferences"], "")  # intentional empty value kept
        self.assertIn("Founder preferences saved.", self.status())
        self.assertIn("whitespace was removed", self.status())
        self.assertEqual(self.value("working_style"), FIX["working_style"])  # the verified receipt became the base

    # ---------------------------------------------------------------- G3, G7: deliberate clear, limits, no-op
    @unittest.skip("superseded by GNC02 H9 (test_b)")
    def test_b_clear_limits_and_noop(self):
        self.put(FIX)
        self.open_settings()
        self.br.type_into("#pref-review_preferences", "   ")
        self.save()
        self.br.pump(0.5)
        self.assertEqual(self.sent(), [])  # only whitespace differs after normalisation: nothing sent
        self.assertIn("does not show whether the stored notes changed", self.status())
        self.br.type_into("#pref-taste_notes", "t" * 6001)
        self.save()
        self.br.pump(0.5)
        self.assertEqual(self.sent(), [])
        self.assertIn("limit is 6000", self.js("document.querySelector('[data-testid=gn-field-taste_notes]').innerText"))
        self.assertEqual(len(self.value("taste_notes")), 6001)  # raw text preserved
        self.br.type_into("#pref-taste_notes", "t" * 6000)  # exactly at the limit
        self.clear("working_style")  # deliberate clear
        self.save()
        self.settled()
        self.assertEqual(self.sent(), ["GET", "PUT"])
        r = self.row()
        self.assertEqual((r["working_style"], len(r["taste_notes"])), ("", 6000))

    # ---------------------------------------------------------------- G1: malformed / failed read is not an empty note (simulated replies)
    def test_c_malformed_or_failed_read_is_unavailable(self):
        self.put(FIX)
        good = self.row()
        cases = [(200, b"not json"), (200, [good]), (200, dict(good, extra="x")), (200, dict(good, updated_at=None)),
                 (200, dict(good, updated_at="2026-02-30T10:00:00.000+00:00")), (200, dict(good, taste_notes=7)),
                 (200, dict(good, working_style=" padded ")), (500, {"error": "boom (simulated)"})]
        self.js(LOG_JS)
        for i, (code, body) in enumerate(cases):
            with self.subTest(case=i):
                self.js("location.hash = '#/storage'")
                self.br.wait_route("#/storage")
                self.arm("GET")
                self.js("location.hash = '#/settings'")
                self.fulfill(self.paused(), code, body)
                self.br.send("Fetch.disable")
                self.br.wait_route("#/settings")
                self.br.wait("document.querySelector('[data-testid=gn-unavailable]')")
                self.assertFalse(self.js("!!document.querySelector('#pref-working_style')"))  # no editable fabricated blank
                self.assertTrue(self.js("!!document.querySelector('a[href=\"#/storage\"]')"))
        self.assertEqual(self.row(), good)
        self.assertNotIn("PUT", self.sent())

    # ---------------------------------------------------------------- G4: in-workspace leave and workspace switch guards
    @unittest.skip("superseded by GNC02 H9 (test_d)")
    def test_d_dirty_leave_stay_discard_and_switch(self):
        self.put(FIX)
        st, ws = self.c.call("POST", "/api/brands", {"name": "Notes Guard Workspace (fictional)"})
        self.assertEqual(st, 201)
        self.js("location.reload()")
        self.br.wait("document.querySelector('#nav a')")
        self.open_settings()
        self.br.type_into("#pref-taste_notes", "Unsaved draft (fictional).")
        self.br.click("a[href='#/storage']")
        self.br.wait("document.querySelector('dialog[open] [data-testid=unsaved-warning]')")
        self.assertIn("global founder notes", self.js("document.querySelector('[data-testid=unsaved-warning]').innerText"))
        self.br.click("#dialog-cancel")  # Stay
        self.br.wait("!document.querySelector('dialog[open]')")
        self.assertEqual(self.js("location.hash"), "#/settings")
        self.assertEqual(self.value("taste_notes"), "Unsaved draft (fictional).")
        self.br.click(f"[data-ws='{ws['id']}']")  # workspace switch uses the shared guard
        self.br.wait("document.querySelector('dialog[open] [data-testid=unsaved-warning]')")
        self.br.click("#dialog-cancel")
        self.br.wait("!document.querySelector('dialog[open]')")
        self.assertEqual(self.value("taste_notes"), "Unsaved draft (fictional).")
        self.br.click("a[href='#/storage']")
        self.br.wait("document.querySelector('dialog[open] [data-testid=unsaved-warning]')")
        self.br.click("#dialog-confirm")  # Discard and leave
        self.br.wait_route("#/storage")
        self.assertEqual(self.row()["taste_notes"], FIX["taste_notes"])
        self.assertEqual(self.sent(), [])

    # ---------------------------------------------------------------- G7: changed elsewhere -> no PUT, comparison, no adoption
    @unittest.skip("superseded by GNC02 H9 (test_e)")
    def test_e_conflicting_pre_save_read_sends_no_put(self):
        self.put(FIX)
        self.open_settings()
        other = self.put(dict(FIX, taste_notes="Written in another tab (fictional)."))
        self.br.type_into("#pref-working_style", "My unsent change (fictional).")
        self.save()
        self.settled()
        self.assertEqual(self.sent(), ["GET"])
        self.assertTrue(self.js("!!document.querySelector('[data-testid=gn-compare]')"))
        self.assertIn("Nothing was sent", self.status())
        self.assertEqual(self.row(), other)
        self.assertEqual(self.value("working_style"), "My unsent change (fictional).")
        self.assertEqual(self.value("taste_notes"), FIX["taste_notes"])  # not adopted
        self.assertIn("no version check", self.js("document.querySelector('[data-testid=gn-caveat]').innerText"))  # G8

    # ---------------------------------------------------------------- G6: pending duplicate
    def test_f_pending_attempt_freezes_and_ignores_duplicates(self):
        self.put(FIX)
        self.open_settings()
        self.br.type_into("#pref-working_style", "Once only (fictional).")
        self.arm("PUT")
        self.save()
        p = self.paused()
        self.assertTrue(self.js("[...document.querySelectorAll('[data-testid=global-notes] textarea')].every(t => t.readOnly)"))
        self.assertTrue(self.js("[...document.querySelectorAll('[data-testid=global-notes] button')].every(b => b.disabled)"))
        self.js("const f = document.querySelector('[data-testid=global-notes] form'); f.requestSubmit(); f.requestSubmit();")
        self.br.pump(0.5)
        self.br.send("Fetch.continueRequest", {"requestId": p["requestId"]})
        self.disarm()
        self.settled()
        self.assertEqual(self.sent(), ["GET", "PUT"])
        self.assertEqual(self.row()["working_style"], "Once only (fictional).")

    # ---------------------------------------------------------------- G9: real producer 400 is a definite refusal
    @unittest.skip("superseded by GNC02 H9 (test_g)")
    def test_g_real_validation_refusal_keeps_draft(self):
        self.put(FIX)
        self.open_settings()
        self.br.type_into("#pref-working_style", "Draft kept (fictional).")
        self.arm("PUT")
        self.save()
        p = self.paused()
        bad = json.dumps({"working_style": "bad\u0001", "taste_notes": "", "review_preferences": ""}).encode()
        self.br.send("Fetch.continueRequest", {"requestId": p["requestId"], "postData": base64.b64encode(bad).decode()})  # reaches the real server
        self.disarm()
        self.settled()
        self.assertIn("server refused", self.status())
        self.assertEqual(self.row(), dict(FIX, updated_at=self.row()["updated_at"]))
        self.assertEqual(self.value("working_style"), "Draft kept (fictional).")
        self.assertFalse(self.js("document.querySelector('[data-testid=global-notes] button[type=submit]').disabled"))

    # ---------------------------------------------------------------- G9, G10: real commit, reply lost -> unknown, check reports equality
    def test_h_committed_but_reply_lost_is_unknown_then_check(self):
        self.put(FIX)
        self.open_settings()
        self.br.type_into("#pref-taste_notes", "Committed, reply lost (fictional).")
        self.arm("PUT", stage="Response")
        self.save()
        p = self.paused()  # the server has answered: the write is committed
        self.assertEqual(self.row()["taste_notes"], "Committed, reply lost (fictional).")  # independent proof of the commit
        self.br.send("Fetch.failRequest", {"requestId": p["requestId"], "errorReason": "ConnectionReset"})
        self.br.send("Fetch.disable")
        self.settled()
        self.assertIn("Outcome unknown", self.status())
        self.assertNotIn("not stored", self.status().replace("may or may not have been stored", ""))
        self.assertTrue(self.js("document.querySelector('[data-testid=global-notes] button[type=submit]').disabled"))
        self.js("document.querySelector('[data-testid=global-notes] form').requestSubmit()")  # programmatic repeat refused
        self.br.pump(0.5)
        self.assertEqual(self.sent(), ["GET", "PUT"])
        self.br.click("[data-testid=gn-check]")
        self.settled()
        self.assertEqual(self.sent(), ["GET", "PUT", "GET"])
        self.assertIn("equality only", self.status())
        self.assertFalse(self.js("document.querySelector('[data-testid=global-notes] button[type=submit]').disabled"))

    # ---------------------------------------------------------------- G9: simulated malformed receipt (shape fault, server never reached)
    def test_i_simulated_malformed_receipt_is_unknown(self):
        self.put(FIX)
        before = self.row()
        self.open_settings()
        self.br.type_into("#pref-working_style", "Never reaches the server (fictional).")
        for body in ({"ok": True}, dict(before, working_style="Something else (fictional).")):
            with self.subTest(body=body):
                self.js("location.hash = '#/storage'")
                self.br.wait("document.querySelector('dialog[open] [data-testid=unsaved-warning]')")
                self.br.click("#dialog-confirm")
                self.br.wait_route("#/storage")
                self.open_settings()
                self.br.type_into("#pref-working_style", "Never reaches the server (fictional).")
                self.arm("PUT")
                self.save()
                self.fulfill(self.paused(), 200, body)  # SIMULATED
                self.br.send("Fetch.disable")
                self.settled()
                self.assertIn("Outcome unknown", self.status())
                self.assertEqual(self.sent(), ["GET", "PUT"])
                self.assertEqual(self.row(), before)  # true only because the reply was simulated; the UI does not claim it

    # ---------------------------------------------------------------- G10: unknown, check differs -> block stays, comparison
    def test_j_unknown_check_mismatch_keeps_block(self):
        self.put(FIX)
        self.open_settings()
        self.br.type_into("#pref-review_preferences", "Lost on the way (fictional).")
        self.arm("PUT")
        self.save()
        self.br.send("Fetch.failRequest", {"requestId": self.paused()["requestId"], "errorReason": "Failed"})  # never reached the server
        self.br.send("Fetch.disable")
        self.settled()
        self.br.click("[data-testid=gn-check]")
        self.settled()
        self.assertEqual(self.sent(), ["GET", "PUT", "GET"])
        self.assertTrue(self.js("!!document.querySelector('[data-testid=gn-compare]')"))
        self.assertIn("still unknown", self.status())
        self.assertTrue(self.js("document.querySelector('[data-testid=global-notes] button[type=submit]').disabled"))
        self.assertEqual(self.value("review_preferences"), "Lost on the way (fictional).")

    # ---------------------------------------------------------------- G5: late pre-save read after leaving; late initial read
    def test_k_stale_reads_do_not_redraw_or_send(self):
        self.put(FIX)
        self.open_settings()
        self.br.type_into("#pref-working_style", "Left mid-check (fictional).")
        self.arm("GET")
        self.save()
        p = self.paused()
        self.js("location.hash = '#/storage'")
        self.br.wait("document.querySelector('dialog[open] [data-testid=unsaved-warning]')")
        self.br.click("#dialog-confirm")
        self.br.wait_route("#/storage")
        self.br.send("Fetch.continueRequest", {"requestId": p["requestId"]})
        self.disarm()
        self.br.pump(1.0)
        self.assertEqual(self.js("location.hash"), "#/storage")
        self.assertFalse(self.js("!!document.querySelector('[data-testid=gn-status]')"))
        self.assertNotIn("PUT", self.sent())
        self.assertEqual(self.row()["working_style"], FIX["working_style"])
        self.arm("GET")  # late initial read
        self.js("location.hash = '#/settings'")
        p = self.paused()
        self.js("location.hash = '#/storage'")
        self.br.wait_route("#/storage")
        self.br.send("Fetch.continueRequest", {"requestId": p["requestId"]})
        self.disarm()
        self.br.pump(1.0)
        self.assertFalse(self.js("!!document.querySelector('[data-testid=global-notes]')"))

    # ---------------------------------------------------------------- G11: notes stay global
    def test_l_notes_are_not_workspace_data(self):
        st, ws = self.c.call("POST", "/api/brands", {"name": "Isolation Workspace (fictional)"})
        self.assertEqual(st, 201)
        self.open_settings()
        mark = "GNC01-GLOBAL-MARK (fictional)"
        self.br.type_into("#pref-taste_notes", mark)
        self.save()
        self.settled()
        self.assertEqual(self.row()["taste_notes"], mark)
        for path in ("/api/brands", f"/api/brands/{ws['id']}"):
            self.assertNotIn(mark, json.dumps(self.c.call("GET", path)[1]))
        self.assertEqual(self.sent(), ["GET", "PUT"])


if __name__ == "__main__":
    unittest.main()
