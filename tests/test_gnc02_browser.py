"""CW-PARALLEL-GLOBAL-NOTES-CONTINUITY-02 (docs/GNC01_ACCEPTANCE.md amendment H1-H9): corrected global founder notes.

SOURCE ONLY: authored without any execution (no run, syntax check, parse or browser). Fictional notes only; never the
founder's data. Reuses the per-method fixture and helpers of tests/test_gnc01_browser.py (own server, data directory and
browser per method; arm()/paused() corrected there to continue unrelated paused requests). Only the methods defined here
run from this module (load_tests); GNC01 methods run from their own module. "SIMULATED" marks a reply fabricated by a Fetch
intercept (a shape fault, never producer evidence); independent API reads (self.row()) are the producer proof.
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_gnc01_browser as g1  # noqa: E402

FIX, PATH = g1.FIX, g1.PATH
SUBMIT = "[data-testid=global-notes] button[type=submit]"
OLD_TS = "2000-01-01T00:00:00.000+00:00"


class GlobalNotesCorrection(g1.GlobalNotesContinuity):
    def locked(self):  # every control frozen (H2/H4/G6)
        return self.js("[...document.querySelectorAll('[data-testid=global-notes] textarea')].every(t => t.readOnly)"
                       " && [...document.querySelectorAll('[data-testid=global-notes] button')].every(b => b.disabled)")

    def leave_to_storage(self):  # a normal hash change: the shared leave prompt opens
        self.js("location.hash = '#/storage'")
        self.br.wait("document.querySelector('dialog[open] [data-testid=unsaved-warning]')")
        return self.js("document.querySelector('[data-testid=unsaved-warning]').innerText")

    def stay(self):
        self.br.click("#dialog-cancel")
        self.br.wait("!document.querySelector('dialog[open]')")
        self.assertEqual(self.js("location.hash"), "#/settings")

    def fail_put(self):  # the PUT never reaches the server; unknown outcome by design
        self.arm("PUT")
        self.save()
        self.br.send("Fetch.failRequest", {"requestId": self.paused()["requestId"], "errorReason": "Failed"})
        self.br.send("Fetch.disable")
        self.settled()
        self.assertIn("Outcome unknown", self.status())

    # ---------------------------------------------------------------- replaces GNC01 test_b: real no-op vs deliberate clear
    def test_b2_noop_versus_deliberate_clear(self):
        self.put(dict(FIX, review_preferences=""))
        self.open_settings()
        self.br.type_into("#pref-review_preferences", "   \n ")  # stored "" -> still "" after the server's strip: a true no-op
        self.save()
        self.br.pump(0.5)
        self.assertEqual(self.sent(), [])
        self.assertIn("does not show whether the stored notes changed", self.status())
        self.clear("taste_notes")  # non-empty -> empty: deliberate clear, sent
        self.save()
        self.settled()
        self.assertEqual(self.sent(), ["GET", "PUT"])
        self.assertEqual(self.row()["taste_notes"], "")
        self.assertIn("saved", self.status())

    # ---------------------------------------------------------------- replaces GNC01 test_d: two distinct workspaces, exact route
    def test_d2_switch_guard_between_two_workspaces(self):
        self.put(FIX)
        a = self.c.call("POST", "/api/brands", {"name": "Notes Workspace A (fictional)"})[1]["id"]
        b = self.c.call("POST", "/api/brands", {"name": "Notes Workspace B (fictional)"})[1]["id"]
        self.assertNotEqual(a, b)
        self.js("location.reload()")
        self.br.wait("document.querySelector('#nav a')")
        self.br.click(f"[data-ws='{a}']")
        self.br.wait(f"state.ws === {json.dumps(a)}")
        self.open_settings()
        self.br.type_into("#pref-taste_notes", "Unsaved draft (fictional).")
        self.br.click(f"[data-ws='{b}']")
        self.br.wait("document.querySelector('dialog[open] [data-testid=unsaved-warning]')")
        self.stay()
        self.assertEqual(self.js("state.ws"), a)
        self.assertEqual(self.value("taste_notes"), "Unsaved draft (fictional).")
        self.br.click(f"[data-ws='{b}']")
        self.br.wait("document.querySelector('dialog[open] [data-testid=unsaved-warning]')")
        self.br.click("#dialog-confirm")
        self.br.wait(f"state.ws === {json.dumps(b)}")
        self.assertEqual(self.row()["taste_notes"], FIX["taste_notes"])
        self.assertEqual(self.sent(), [])

    # ---------------------------------------------------------------- replaces GNC01 test_e; H5 terminal block, check, frozen comparison
    def test_e2_conflict_blocks_until_discard(self):
        self.put(FIX)
        self.open_settings()
        other = self.put(dict(FIX, taste_notes="Written in another tab (fictional)."))
        self.br.type_into("#pref-working_style", "My unsent change (fictional).")
        self.save()
        self.settled()
        self.assertIn("No PUT was sent", self.status())
        self.assertTrue(self.js(f"document.querySelector('{SUBMIT}').disabled"))
        self.js("document.querySelector('[data-testid=global-notes] form').requestSubmit()")
        self.br.pump(0.5)
        self.assertEqual(self.sent(), ["GET"])
        self.br.type_into("#pref-working_style", "Edited after the conflict (fictional).", replace=False)
        self.assertIn("My unsent change (fictional).", self.js("document.querySelector('[data-testid=gn-compare]').innerText"))  # frozen column, labelled
        self.br.click("[data-testid=gn-check]")
        self.settled()
        self.assertEqual(self.sent(), ["GET", "GET"])
        self.assertIn("Save stays blocked", self.status())
        self.assertEqual(self.value("taste_notes"), FIX["taste_notes"])  # nothing adopted
        self.br.click("[data-testid=gn-reload]")
        self.br.wait("document.querySelector('dialog[open] [data-testid=unsaved-warning]')")
        self.br.click("#dialog-confirm")
        self.br.wait(f"document.querySelector('#pref-taste_notes') && document.querySelector('#pref-taste_notes').value === {json.dumps(other['taste_notes'])}")
        self.assertEqual(self.sent(), ["GET", "GET", "GET"])
        self.assertEqual(self.row(), other)

    # ---------------------------------------------------------------- H5: failed pre-save read (SIMULATED), check matching the base lifts the block
    def test_f2_failed_presave_read_then_matching_check(self):
        self.put(FIX)
        self.open_settings()
        self.br.type_into("#pref-working_style", "After a failed check (fictional).")
        self.arm("GET")
        self.save()
        self.fulfill(self.paused(), 500, {"error": "internal error"})  # SIMULATED
        self.br.send("Fetch.disable")
        self.settled()
        self.assertIn("No PUT was sent", self.status())
        self.assertEqual(self.sent(), ["GET"])
        self.br.click("[data-testid=gn-check]")
        self.settled()
        self.assertIn("Save is available again", self.status())
        self.save()
        self.settled()
        self.assertEqual(self.sent(), ["GET", "GET", "GET", "PUT"])
        self.assertEqual(self.row()["working_style"], "After a failed check (fictional).")

    # ---------------------------------------------------------------- replaces GNC01 test_g: frozen pre-refusal row
    def test_g2_real_refusal_with_frozen_row(self):
        self.put(FIX)
        before = self.row()
        self.open_settings()
        self.br.type_into("#pref-working_style", "Draft kept (fictional).")
        self.arm("PUT")
        self.save()
        p = self.paused()
        bad = json.dumps({"working_style": "bad\u0001", "taste_notes": "", "review_preferences": ""}).encode()
        self.br.send("Fetch.continueRequest", {"requestId": p["requestId"], "postData": g1.base64.b64encode(bad).decode()})  # real server, real 400
        self.disarm()
        self.settled()
        self.assertIn("server refused", self.status())
        self.assertEqual(self.row(), before)  # frozen before the action, updated_at included
        self.assertEqual(self.value("working_style"), "Draft kept (fictional).")

    # ---------------------------------------------------------------- H2: leaving during the pre-save read; Stay -> no PUT, recoverable
    def test_m_presave_read_then_leave_stay_sends_no_put(self):
        self.put(FIX)
        self.open_settings()
        self.br.type_into("#pref-working_style", "Paused check (fictional).")
        self.arm("GET")
        self.save()
        p = self.paused()
        self.assertIn("global founder notes", self.leave_to_storage())
        self.release(p)
        self.br.send("Fetch.disable")
        self.br.pump(0.5)
        self.assertEqual(self.sent(), ["GET"])  # no PUT after losing ownership
        self.stay()
        self.assertTrue(self.locked())  # held until a deliberate interaction
        self.br.click("#pref-working_style")
        self.br.wait("!document.querySelector('#pref-working_style').readOnly")
        self.assertIn("No PUT was sent", self.status())
        self.assertEqual(self.value("working_style"), "Paused check (fictional).")
        self.assertEqual(self.row(), dict(FIX, updated_at=self.row()["updated_at"]))
        self.assertEqual(self.sent(), ["GET"])

    # ---------------------------------------------------------------- H2: committed PUT whose reply arrives while the leave prompt is open
    def test_n_committed_put_during_prompt_stay_then_receipt(self):
        self.put(FIX)
        self.open_settings()
        self.br.type_into("#pref-taste_notes", "Committed under the prompt (fictional).")
        self.arm("PUT", stage="Response")
        self.save()
        p = self.paused()  # pre-save GET was continued by paused()
        self.assertEqual(self.row()["taste_notes"], "Committed under the prompt (fictional).")  # independent commit proof
        self.assertIn("outcome", self.leave_to_storage())  # the prompt names the sent, unconfirmed save
        self.release(p)
        self.br.send("Fetch.disable")
        self.br.pump(0.5)
        self.assertEqual(self.status(), "Saving…")  # no DOM change while suspended
        self.stay()
        self.br.click("#pref-taste_notes")
        self.br.wait("/saved/.test(document.querySelector('[data-testid=gn-status]').innerText)")
        self.assertFalse(self.locked())
        self.assertEqual(self.sent(), ["GET", "PUT"])

    # ---------------------------------------------------------------- H2: same, but Discard -> nothing redraws on the new page
    def test_o_committed_put_during_prompt_discard(self):
        self.put(FIX)
        self.open_settings()
        self.br.type_into("#pref-taste_notes", "Committed then left (fictional).")
        self.arm("PUT", stage="Response")
        self.save()
        p = self.paused()
        self.leave_to_storage()
        self.br.click("#dialog-confirm")
        self.br.wait_route("#/storage")
        self.release(p)
        self.br.send("Fetch.disable")
        self.br.pump(0.5)
        self.assertFalse(self.js("!!document.querySelector('[data-testid=global-notes]')"))
        self.assertEqual(self.row()["taste_notes"], "Committed then left (fictional).")
        self.assertEqual(self.sent(), ["GET", "PUT"])

    # ---------------------------------------------------------------- H4: reload locks everything through the confirmation; cancel changes nothing
    def test_p_reload_is_one_guarded_action(self):
        self.put(FIX)
        self.open_settings()
        self.put(dict(FIX, review_preferences="Changed elsewhere (fictional)."))
        self.br.type_into("#pref-working_style", "Conflicted draft (fictional).")
        self.save()
        self.settled()
        self.br.click("[data-testid=gn-reload]")
        self.br.wait("document.querySelector('dialog[open] [data-testid=unsaved-warning]')")
        self.assertTrue(self.locked())
        self.js("document.querySelector('[data-testid=gn-check]').click(); document.querySelector('[data-testid=gn-reload]').click();"
                " document.querySelector('[data-testid=global-notes] form').requestSubmit()")
        self.br.pump(0.5)
        self.assertEqual(self.js("document.querySelectorAll('dialog[open]').length"), 1)
        self.br.click("#dialog-cancel")
        self.br.wait("!document.querySelector('dialog[open]')")
        self.br.click("#pref-working_style")
        self.br.wait("!document.querySelector('#pref-working_style').readOnly")
        self.assertEqual(self.value("working_style"), "Conflicted draft (fictional).")
        self.assertEqual(self.sent(), ["GET"])

    # ---------------------------------------------------------------- H3/H6: unknown with restored raw still guards; older snapshot rejected
    def test_q_unknown_restored_raw_and_older_snapshot(self):
        self.put(FIX)
        before = self.row()
        self.open_settings()
        self.br.type_into("#pref-review_preferences", "Lost on the way (fictional).")
        self.fail_put()
        self.br.type_into("#pref-review_preferences", FIX["review_preferences"])  # raw restored, outcome still unknown
        self.assertIn("outcome", self.leave_to_storage())
        self.stay()
        self.arm("GET")
        self.br.click("[data-testid=gn-check]")
        self.fulfill(self.paused(), 200, dict(before, review_preferences="Lost on the way (fictional).", updated_at=OLD_TS))  # SIMULATED older row
        self.br.send("Fetch.disable")
        self.settled()
        self.assertIn("older than notes already seen", self.status())
        self.assertTrue(self.js(f"document.querySelector('{SUBMIT}').disabled"))
        self.assertEqual(self.value("review_preferences"), FIX["review_preferences"])
        self.assertEqual(self.sent(), ["GET", "PUT", "GET"])
        self.assertEqual(self.row(), before)

    # ---------------------------------------------------------------- H6: invalid receipt (SIMULATED: equal fields, timestamp not later)
    def test_r_receipt_not_later_than_base_is_unknown(self):
        self.put(FIX)
        before = self.row()
        self.open_settings()
        self.br.type_into("#pref-working_style", "Stale receipt (fictional).")
        self.arm("PUT")
        self.save()
        self.fulfill(self.paused(), 200, dict(before, working_style="Stale receipt (fictional)."))  # same updated_at as the base
        self.br.send("Fetch.disable")
        self.settled()
        self.assertIn("Outcome unknown", self.status())
        self.assertEqual(self.sent(), ["GET", "PUT"])

    # ---------------------------------------------------------------- H8: stored CR line breaks are disclosed and not a false draft
    def test_s_stored_cr_is_disclosed_not_dirty(self):
        self.put(dict(FIX, taste_notes="Line one\r\nLine two (fictional)."))
        self.open_settings()
        self.assertTrue(self.js("!!document.querySelector('[data-testid=gn-cr]')"))
        self.assertEqual(self.value("taste_notes"), "Line one\nLine two (fictional).")
        self.js("location.hash = '#/storage'")
        self.br.wait_route("#/storage")  # no prompt: nothing unsaved
        self.assertEqual(self.sent(), [])

    # ---------------------------------------------------------------- W13 via the existing read-only package producer (no inference)
    def test_t_notes_absent_from_a_synthetic_context_package(self):
        mark = "GNC02-GLOBAL-MARK (fictional)"
        self.put(dict(FIX, taste_notes=mark))
        ws = self.c.call("POST", "/api/brands", {"name": "Package Workspace (fictional)"})[1]["id"]
        st, pj = self.c.call("POST", f"/api/brands/{ws}/projects", {"name": "Package project (fictional)"})
        self.assertEqual(st, 201, pj)
        base = f"/api/brands/{ws}/projects/{pj['id']}"
        st, d = self.c.call("GET", f"{base}/proposals")
        draft = d["draft"] or self.c.call("POST", f"{base}/planning/plans", {"from": "new"})[1]
        st, rq = self.c.call("POST", f"{base}/proposals/requests", {"task": "script", "request": "One scene (fictional test).",
                             "plan_id": draft["id"], "plan_revision": draft["revision"], "include": {"brand": True, "brief": True, "direction": True, "annotations": True}})
        self.assertEqual(st, 201, rq)  # unverified precondition: the producer may require more records; a failure here is reported, not waived
        pkg = self.c.raw("GET", f"{base}/proposals/requests/{rq['id']}/package.txt")[2].decode()
        self.assertNotIn(mark, pkg)
        self.assertNotIn(mark, json.dumps(self.c.call("GET", f"/api/brands/{ws}")[1]))


def load_tests(loader, tests, pattern):  # only this module's methods; inherited GNC01 methods run from their own module
    names = sorted(n for n in vars(GlobalNotesCorrection) if n.startswith("test_"))
    return unittest.TestSuite(GlobalNotesCorrection(n) for n in names)


if __name__ == "__main__":
    unittest.main()
