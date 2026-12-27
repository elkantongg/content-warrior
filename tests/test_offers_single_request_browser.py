"""Task #210 (kept behaviour of #165, verification only): on the real conversation page in headless Chrome, a double click on a
Creative Partner offer button (`offersBlock`, cw/web/partner.js) sends exactly one request of its kind, and the button is off
meanwhile. Kinds: the structured-proposal offer (sent directly, or up to its scope preview when the reading is narrow) and the
additional-records request (integrated, or manual bridge package). `office:` offers have no button.
Real server with the TEST FIXTURE runtime (NOT AI); fictional data. Requests are held by a page-level fetch wrapper until the
test releases them, so "meanwhile" does not depend on timing.
"""
import json
import sys
import unittest
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import CHROME  # noqa: E402
from test_f3d import S2, S3, F3dBase, f31  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402

PROPOSE = "[data-testid=offer-propose]"
MORE = "[data-testid=more-context]"

# Records every POST the page makes and holds it in window.__held until the test releases it (then the real request is made).
HOLD = r"""
(() => { window.__sent = []; window.__held = [];
  if (window.__wrapped) return; window.__wrapped = true; const real = window.fetch.bind(window);
  window.fetch = (u, o) => { if (!o || o.method !== 'POST') return real(u, o);
    window.__sent.push(String(u));
    return new Promise((res, rej) => window.__held.push(() => real(u, o).then(res, rej))); }; })()
"""


def spec(capabilities=(), needs=()):
    return {"intent": "general", "help_level": "draft", "deliverable": "", "exclusions": [], "constraints": [], "user_material": [],
            "needs": list(needs), "reply": "A fictional reply (test fixture, not AI).", "deliverables": [],
            "capabilities": list(capabilities)}


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class OffersSingleRequest(F3dBase, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.br = Browser()
        cls.br.navigate(new_link(cls.tmp / "data"))
        cls.br.wait("document.querySelector('#nav a') && document.body.dataset.workspace")

    @classmethod
    def tearDownClass(cls):
        cls.br.close()
        super().tearDownClass()

    # ----- helpers
    def open_reply(self, text, reply, transport="integrated"):
        cid = self.conv(project=self.pA)
        self.turn(cid, text, reply, transport)
        if self.br.eval("document.body.dataset.workspace") != self.A:
            self.br.eval(f"switchWorkspace({json.dumps(self.A)}, '#/brands')")
            self.br.wait_route("#/brands")
        h = f"#/partner?brand={self.A}&project={self.pA}&conv={cid}"
        self.br.eval(f"location.hash = {json.dumps(h)}")
        self.br.wait_route(h)
        self.br.wait("document.querySelector('[data-testid=msg-offers]')")
        self.assertIn("test fixture · not AI", self.br.eval("document.querySelector('[data-testid=conv-runtime]').textContent"))
        self.br.eval(HOLD)
        return cid

    def double_click(self, selector):
        """Two real mouse clicks at once on the same point; both presses must reach the button."""
        self.br.wait(f"document.querySelector({json.dumps(selector)})")
        self.br.eval(f"""(() => {{ window.__presses = 0; const el = document.querySelector({json.dumps(selector)});
            window.__button = el; el.addEventListener('pointerdown', () => window.__presses++); }})()""")
        self.br.click(selector)
        x, y, _, _ = self.br.box(selector)
        for t in ("mousePressed", "mouseReleased"):
            self.br.send("Input.dispatchMouseEvent", {"type": t, "x": x, "y": y, "button": "left", "clickCount": 2})
        self.br.wait("window.__presses === 2")
        self.br.wait("window.__held.length >= 1")
        self.br.pump(0.5)  # time for a second request to start, if one were coming

    def assert_sent(self, *ends):
        sent = self.br.eval("window.__sent")
        self.assertEqual(len(sent), len(ends), sent)
        for url, end in zip(sent, ends):
            self.assertTrue(url.endswith(end), sent)

    def assert_off(self):
        self.assertIs(self.br.eval("window.__button.isConnected && window.__button.disabled"), True)

    def release(self, i):
        self.br.eval(f"window.__held[{i}]()")

    def rows(self, table):
        with closing(self.db()) as db:
            return db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]

    # ----- structured-proposal offer
    def test_proposal_offer_sends_one_request(self):
        cid = self.open_reply("Plan the shot list for the wheel scene.",
                              spec([{"key": "plan:shot_list", "reason": "shot list"}]))
        self.queue(json.dumps({"request_id": "{request_id}", "summary": "Fixture shots (not AI).", "ops": [
            {"id": "op1", "op": "add", "section": "shots", "item": {"scene": S2, "framing": "Close-up", "movement": "Static (tripod)",
                                                                   "subject": "Fixture pour (fictional)", "duration_s": 2,
                                                                   "assets": "", "notes": ""}}]}))
        n0 = self.rows("ai_requests")
        self.double_click(PROPOSE)
        self.assert_sent("/scope-preview")
        self.assert_off()
        self.release(0)
        self.br.wait("window.__held.length >= 2")
        self.br.pump(0.5)
        self.assert_sent("/scope-preview", f"/conversations/{cid}/messages")
        self.assert_off()
        self.release(1)
        self.br.wait("document.querySelector('[data-testid=conv-proposal]')")
        self.assert_sent("/scope-preview", f"/conversations/{cid}/messages")
        self.assertEqual(self.rows("ai_requests"), n0 + 1)

    def test_proposal_offer_with_scope_preview_sends_one_preview(self):
        self.open_reply("Only change scene 2's duration to 4 seconds in the script.",
                        spec([{"key": "plan:script", "reason": "change scene 2's duration"}]))
        n0 = self.rows("ai_requests")
        self.double_click(PROPOSE)
        self.assert_sent("/scope-preview")
        self.assert_off()
        self.release(0)
        self.br.wait("document.querySelector('[data-testid=scope-confirm]')")
        self.br.pump(0.5)
        self.assert_sent("/scope-preview")
        self.assert_off()
        self.assertEqual(self.br.eval("document.querySelectorAll('[data-testid=scope-confirm]').length"), 1)
        self.assertEqual(self.rows("ai_requests"), n0)

    # ----- additional-records request
    def test_more_context_sends_one_request(self):
        cid = self.open_reply("Is the coffee scene right?", spec(needs=["Need " + S3]))
        self.queue(f31(spec()))
        n0 = len(self.payloads())
        self.double_click(MORE)
        self.assert_sent("/more-context")
        self.assert_off()
        self.release(0)
        self.br.wait(f"document.querySelectorAll('[data-conv=\"{cid}\"] [data-testid=msg-contract]').length === 2")
        self.assert_sent("/more-context")
        self.assertEqual(len(self.payloads()), n0 + 1)  # one runtime call

    def test_more_context_bridge_package_sends_one_request(self):
        cid = self.open_reply("Is the coffee scene right?", spec(needs=["Need " + S3]), "bridge")
        n0 = self.rows("bridge_turns")
        self.double_click(MORE)
        self.assert_sent(f"/conversations/{cid}/bridge")
        self.assert_off()
        self.release(0)
        self.br.wait("document.querySelector('[data-testid=msg-more-context]').textContent.includes('Bridge package ')")
        self.assert_sent(f"/conversations/{cid}/bridge")
        self.assert_off()
        self.assertEqual(self.rows("bridge_turns"), n0 + 1)


if __name__ == "__main__":
    unittest.main()
