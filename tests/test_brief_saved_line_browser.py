"""The saved-versions line never falls behind what the page has read (#186; criteria: docs/BRIEF_SAVED_LINE_ACCEPTANCE.md).

All brands, projects and brief text are FICTIONAL. Full partner page, real server; replies are held or dropped with the
Chrome DevTools Fetch domain. The fixture and helpers are borrowed from the brief revision tests without re-running them.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_brief_revision_browser as brf  # noqa: E402

WORDS = "Invite regulars to taste the autumn blends (fictional)."


@unittest.skipUnless(Path(brf.CHROME).exists(), "Google Chrome not installed")
class BriefSavedLine(unittest.TestCase):
    setUpClass = classmethod(brf.BriefPage.setUpClass.__func__)
    tearDownClass = classmethod(brf.BriefPage.tearDownClass.__func__)
    for _name in ("setUp", "tearDown", "js", "url", "rows", "hash_of", "open_brief", "intercept", "events", "hold",
                  "serve_others", "release", "posts"):
        locals()[_name] = getattr(brf.BriefPage, _name)
    del _name

    # ---------- helpers ----------
    def foot(self):
        return self.js("document.querySelector('#brief-form .actions span').textContent")

    def said(self):
        return self.js("document.querySelector('#brief-form [aria-live]').textContent")

    def typed(self):
        return self.js("document.querySelector('#brief-objective').value")

    def other_tab(self, base):
        status, _ = self.c.call("POST", self.url(), brf.body(base, objective=f"Written in another tab, {base} (fictional)."))
        self.assertEqual(status, 201)

    def drop(self, ev):
        rid = ev["params"]["requestId"]
        self.held.pop(rid, None)
        self.resolved.add(rid)
        self.br.send("Fetch.failRequest", {"requestId": rid, "errorReason": "ConnectionReset"})

    def redraw(self):
        self.js("window.__nav = state.nav; route(); true")
        self.br.wait("state.nav > window.__nav && document.querySelector('main').dataset.nav === String(state.nav)", timeout=30)

    def check(self):
        self.br.click("#brief-check-saved")
        self.serve_others(0.5)
        self.br.wait("(t => t && !t.startsWith('Reading'))(document.querySelector('[data-testid=brief-check]').textContent)", timeout=10)

    def pending_save(self):
        """Save the first brief; the server stores it and the answer is held back."""
        self.open_brief()
        self.br.type_into("#brief-objective", WORDS)
        self.intercept("Response")
        self.br.click("#brief-save")
        ev = self.hold("POST")
        self.assertEqual(len(self.rows()), 1)
        return ev

    # ---------- case A: a save is still unanswered ----------
    def test_a_lost_answer_keeps_the_version_read_while_pending(self):
        ev = self.pending_save()
        self.check()
        self.assertTrue(self.foot().startswith("Current: version 1, saved "), self.foot())
        self.drop(ev)
        self.br.wait("document.querySelector('#brief-form .error')", timeout=10)
        self.assertTrue(self.foot().startswith("Current: version 1, saved "), self.foot())
        self.assertEqual(self.typed(), WORDS)
        self.assertEqual(len(self.posts()), 1)

    def test_a_late_receipt_does_not_replace_a_newer_version_read_while_pending(self):
        ev = self.pending_save()
        # stand-in for an open board: the page is not redrawn after the save, as in the revision tests
        self.js("state.inline = {b: null, conv: null, E: {dirty: false, work: {}}}; window.mlHold = () => {}; true")
        self.other_tab(1)
        self.check()
        self.assertTrue(self.foot().startswith("Current: version 2, saved "), self.foot())
        self.release(ev)
        self.br.wait("document.querySelector('#brief-form .ok')", timeout=10)
        self.assertTrue(self.foot().startswith("Current: version 2, saved "), self.foot())
        self.assertEqual(self.typed(), WORDS)
        self.assertEqual(len(self.posts()), 1)

    def test_a_receipt_shown_after_a_redraw_does_not_replace_the_newer_version_it_read(self):
        ev = self.pending_save()
        self.js("state.inline = {b: null, conv: null, E: {dirty: false, work: {}}}; window.mlHold = () => {}; true")  # as above
        self.other_tab(1)
        self.br.events.clear()
        self.js("window.__nav = state.nav; route(); true")
        read = self.hold("GET")  # the redraw has begun: the reply below waits for the page to be drawn
        self.release(ev)
        self.br.pump(0.5)
        self.release(read)
        self.serve_others(1)
        self.br.wait("document.querySelector('#brief-form .ok')", timeout=10)
        self.assertTrue(self.foot().startswith("Current: version 2, saved "), self.foot())
        self.assertEqual(self.typed(), WORDS)
        self.assertEqual(len(self.rows()), 2)

    # ---------- case B: the address carries ?saved=N and another tab saves ----------
    def test_b_redraw_replaces_the_empty_sentence(self):
        self.open_brief(extra="&saved=1")
        self.assertEqual(self.said(), "No brief saved yet.")
        self.br.type_into("#brief-objective", WORDS)
        self.other_tab(0)
        self.redraw()
        self.assertEqual(self.said(), "The current saved version is 1.")
        self.assertTrue(self.foot().startswith("Current: version 1, saved "), self.foot())
        self.assertEqual(self.typed(), WORDS)
        self.assertEqual(len(self.rows()), 1)

    def test_b_check_replaces_the_older_version(self):
        self.other_tab(0)
        self.open_brief(extra="&saved=1")
        self.br.type_into("#brief-objective", WORDS)
        self.other_tab(1)
        self.br.click("#brief-check-saved")
        self.br.wait("document.querySelector('[data-testid=brief-check] li')", timeout=10)
        self.assertEqual(self.said(), "The current saved version is 2.")
        self.assertEqual(self.typed(), WORDS)
        self.assertEqual(len(self.rows()), 2)

    def test_b_failed_read_claims_neither(self):
        self.other_tab(0)
        self.open_brief(extra="&saved=1")
        self.br.type_into("#brief-objective", WORDS)
        self.intercept("Request")
        self.br.click("#brief-check-saved")
        self.drop(self.hold("GET"))
        self.br.wait("document.querySelector('[data-testid=brief-check] .error')", timeout=10)
        self.assertEqual(self.said(), "")
        self.assertEqual(self.foot(), "Saved versions could not be read.")
        self.assertEqual(self.typed(), WORDS)
        self.assertEqual(len(self.posts()), 0)


if __name__ == "__main__":
    unittest.main()
