"""What the brief form says about saved versions (#184; criteria: docs/BRIEF_SAVED_WORDS_ACCEPTANCE.md SW1–SW6).

All brands, projects and brief text are FICTIONAL. Full partner page, real server; replies are dropped or replaced with the
Chrome DevTools Fetch domain. The fixture and helpers are borrowed from the brief revision tests without re-running them.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_brief_revision_browser as brf  # noqa: E402

WORDS = "Invite regulars to taste the autumn blends (fictional)."
EMPTY = "No brief saved yet."


@unittest.skipUnless(Path(brf.CHROME).exists(), "Google Chrome not installed")
class BriefSavedWords(unittest.TestCase):
    setUpClass = classmethod(brf.BriefPage.setUpClass.__func__)
    tearDownClass = classmethod(brf.BriefPage.tearDownClass.__func__)
    for _name in ("setUp", "tearDown", "js", "url", "rows", "hash_of", "open_brief", "intercept", "events", "hold",
                  "serve_others", "fulfil", "posts"):
        locals()[_name] = getattr(brf.BriefPage, _name)
    del _name

    # ---------- helpers ----------
    def foot(self):
        return self.js("document.querySelector('#brief-form .actions span').textContent")

    def drop(self, ev):
        rid = ev["params"]["requestId"]
        self.held.pop(rid, None)
        self.resolved.add(rid)
        self.br.send("Fetch.failRequest", {"requestId": rid, "errorReason": "ConnectionReset"})

    def stop_intercepting(self):
        self.assertEqual(len(self.posts()), 1)  # exactly the founder's one save was sent
        self.br.send("Fetch.disable")
        self.fetch_on = False
        self.br.events.clear()

    def redraw(self):
        self.js("window.__nav = state.nav; route(); true")
        self.br.wait("state.nav > window.__nav && document.querySelector('main').dataset.nav === String(state.nav)", timeout=30)

    def check_saved(self):
        self.br.click("#brief-check-saved")
        self.br.wait("(t => t && !t.startsWith('Reading'))(document.querySelector('[data-testid=brief-check]').textContent)", timeout=10)

    def lose_save(self, stage):
        """Save the first brief and lose the answer: at "Response" the server has stored it, at "Request" it never arrived."""
        self.open_brief()
        self.assertEqual(self.foot(), EMPTY)
        self.br.type_into("#brief-objective", WORDS)
        self.intercept(stage)
        self.br.click("#brief-save")
        self.drop(self.hold("POST"))
        self.br.wait("document.querySelector('#brief-form .error')", timeout=10)
        self.assertEqual(len(self.rows()), 1 if stage == "Response" else 0)

    # ---------- tests ----------
    def test_sw1_sw2_redraw_reads_the_stored_version(self):
        self.lose_save("Response")
        self.assertNotIn(EMPTY, self.foot())  # SW6
        self.stop_intercepting()
        self.redraw()
        self.assertIn("Version 1 is now recorded", self.js("document.querySelector('[data-testid=brief-newer]').textContent"))
        self.assertTrue(self.foot().startswith("Current: version 1, saved "), self.foot())
        self.assertNotIn(EMPTY, self.js("document.querySelector('#brief-form').textContent"))
        self.assertEqual(self.js("document.querySelector('#brief-objective').value"), WORDS)
        self.br.pump(0.5)
        self.assertEqual([e for e in self.br.events if e.get("method") == "Network.requestWillBeSent"
                          and e["params"]["request"]["method"] == "POST"], [])  # SW2: nothing sent again
        self.assertEqual(len(self.rows()), 1)

    def test_sw1_sw2_check_reads_the_stored_version(self):
        self.lose_save("Response")
        self.stop_intercepting()
        self.intercept("Request")  # clears the record: any POST seen from here on would be a resend
        self.br.click("#brief-check-saved")
        self.serve_others(0.5)
        self.br.wait("document.querySelector('[data-testid=brief-check] li')", timeout=10)
        self.assertTrue(self.foot().startswith("Current: version 1, saved "), self.foot())
        self.assertEqual(self.js("document.querySelector('#brief-objective').value"), WORDS)
        self.assertEqual(len(self.posts()), 0)

    def test_sw3_nothing_stored_still_says_so(self):
        self.lose_save("Request")
        self.stop_intercepting()
        self.check_saved()
        self.br.wait(f"document.querySelector('#brief-form .actions span').textContent === {brf.json.dumps(EMPTY)}", timeout=10)
        self.redraw()
        self.assertEqual(self.foot(), EMPTY)
        self.assertEqual(self.js("document.querySelector('#brief-objective').value"), WORDS)
        self.assertEqual(len(self.rows()), 0)

    def assert_claims_neither(self):
        self.assertEqual(self.foot(), "Saved versions could not be read.")

    def test_sw4_failed_check_claims_neither(self):
        self.lose_save("Response")
        self.stop_intercepting()
        self.intercept("Request")
        self.br.click("#brief-check-saved")
        self.drop(self.hold("GET"))
        self.br.wait("document.querySelector('[data-testid=brief-check] .error')", timeout=10)
        self.assert_claims_neither()
        self.assertEqual(self.js("document.querySelector('#brief-objective').value"), WORDS)
        self.assertEqual(len(self.posts()), 0)

    def test_sw4_unreadable_redraw_claims_neither(self):
        self.lose_save("Response")
        self.stop_intercepting()
        self.intercept("Response")
        self.js("window.__nav = state.nav; route(); true")
        self.fulfil(self.hold("GET"), 200, {"briefs": "not a list"})
        self.br.wait("state.nav > window.__nav && document.querySelector('main').dataset.nav === String(state.nav)", timeout=30)
        self.assert_claims_neither()
        self.assertEqual(self.js("document.querySelector('#brief-objective').value"), WORDS)
        self.assertEqual(len(self.posts()), 0)

    def test_sw6_conflict_does_not_repeat_the_empty_line(self):
        self.open_brief()
        self.c.call("POST", self.url(), brf.body(0, objective="Written in another tab (fictional)."))
        self.br.type_into("#brief-objective", WORDS)
        self.br.click("#brief-save")  # real 409 from the producer
        self.br.wait("document.querySelector('#brief-form .error')", timeout=10)
        self.assertNotIn(EMPTY, self.foot())
        self.check_saved()
        self.assertTrue(self.foot().startswith("Current: version 1, saved "), self.foot())


if __name__ == "__main__":
    unittest.main()
