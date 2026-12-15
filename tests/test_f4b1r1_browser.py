"""F4-B.1R.1 in headless Google Chrome over the FAKE Resolve: the replaced timeline and the outcome check, with real clicks. No screenshot is kept."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import CHROME  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402
from w3b_fixture import FL, F, Studio  # noqa: E402

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class Closeout(unittest.TestCase):
    def setUp(self):
        self.S = Studio(prefix="cw-f4b1r1-ui-")
        self.addCleanup(self.S.close)
        self.br = Browser(width=1400, height=1000)
        self.addCleanup(self.br.close)
        self.br.navigate(new_link(self.S.tmp / "data"))
        self.br.wait("document.querySelector('#nav a') && document.body.dataset.workspace")

    def test_replaced_timeline_and_outcome_check(self):
        S, br = self.S, self.br
        A, p, b, _ = S.studio()
        text = lambda t: br.eval(f"document.querySelector('[data-testid={t}]').textContent")  # noqa: E731
        br.navigate(f"{S.server.origin}/#/editing?brand={A}&project={p}")
        br.wait_route(f"#/editing?brand={A}&project={p}")
        br.wait("document.querySelector('[data-testid=timeline]')")
        self.assertFalse(br.eval("!!document.querySelector('[data-testid=timeline-replaced]')"))
        # an answer is lost; the outcome check says what it found
        H = S.bridge.ns["H"]
        orig = H.reply
        H.reply = lambda self_, code, obj: None
        try:
            self.assertEqual(S.op(b, "add_track", {"kind": "audio"})[1]["status"], "needs_reconciliation")
        finally:
            H.reply = orig
        FL.gui_clip_color("V1", 0, "Pink")
        br.navigate(f"{S.server.origin}/#/")
        br.navigate(f"{S.server.origin}/#/editing?brand={A}&project={p}")
        find = "[...document.querySelectorAll('[data-testid=op-history] button')].find(x => /Check outcome/.test(x.textContent))"
        br.wait(find)
        br.eval(find + ".click()")
        br.wait("document.querySelector('[data-testid=outcome-text]')")
        self.assertIn("The operation ran. The timeline has changed since", text("outcome-text"))
        # another timeline with the same name
        next(t for t in F.P.cur.tls if t.name == "main").uid = "tl-other"
        br.click("[data-testid=refresh]")
        br.wait("document.querySelector('[data-testid=timeline-replaced]')")
        self.assertIn("replaced by another with the same name", text("external-banner"))
        n = len(S.snap(b)["tracks"])
        br.click("[data-testid=add-video-track]")
        br.wait("[...document.querySelectorAll('[data-testid=banners] .error')].some(x => /not the one that was chosen/.test(x.textContent))")
        self.assertEqual(len(S.snap(b)["tracks"]), n)
        br.click("[data-testid=choose-again]")
        br.click("#dialog-confirm")
        br.wait("document.querySelector('[data-testid=timeline]') && !document.querySelector('[data-testid=timeline-replaced]') && !document.querySelector('dialog[open]')")
        br.click("[data-testid=add-video-track]")
        br.wait(f"document.querySelectorAll('.et-lane').length > {n} - 1 && document.querySelector('[data-testid=op-history] tr[data-status=done]')")
        for _ in range(40):
            if len(S.snap(b)["tracks"]) == n + 1:
                break
            br.pump(0.1)
        self.assertEqual(len(S.snap(b)["tracks"]), n + 1)


if __name__ == "__main__":
    unittest.main()
