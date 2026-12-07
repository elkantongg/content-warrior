"""W3-B F17: the Editing Studio in headless Google Chrome (tests/cdp.py), against bridge v2.3 over the FAKE Resolve.

The status bar shows "FAKE Resolve": nothing here is evidence of Resolve's behaviour. Workspaces and media are fictional or
synthetic. Every studio action is a real click in the page; "GUI edits" and injected faults stand in for a human working in
Resolve and for an uncertain outcome. Screenshots go to evidence/w3b/screenshots/.
"""
import json
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import CHROME, REPO  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402
from w3b_fixture import F, FL, Studio, make_clip  # noqa: E402

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402

SHOTS = REPO / "evidence" / "w3b" / "screenshots"


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class W3bClickThrough(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S = Studio(prefix="cw-w3b-ui-")
        cls.br = Browser(width=1600, height=1100)
        cls.br.navigate(new_link(cls.S.tmp / "data"))
        cls.br.wait("document.querySelector('#nav a') && document.body.dataset.workspace")
        SHOTS.mkdir(parents=True, exist_ok=True)

    @classmethod
    def tearDownClass(cls):
        for k in ("FAKE_RENDER_MODE", "FAKE_RENDER_SRC"):
            os.environ.pop(k, None)
        cls.br.close()
        cls.S.close()

    def js(self, expr):
        return self.br.eval(expr)

    def shot(self, name):
        # a full-page capture misplaces the fixed sidebar behind an open modal, so dialogs are captured in the viewport
        self.br.screenshot(SHOTS / f"{name}.png", full=not self.js("!!document.querySelector('dialog[open]')"))

    def confirm(self):
        self.br.click("#dialog-confirm")

    def settled(self):
        """Wait until the page shows the revision CW last logged and no request is in flight, so a click lands on the final render."""
        rev = self.S.c.call("GET", self.base)[1]["revisions"][0]["revision"]
        self.br.wait(f"document.querySelector('[data-testid=timeline]') && document.querySelector('[data-testid=timeline]').dataset.revision === {json.dumps(rev)}"
                     " && !document.querySelector('tr[data-status=pending]')")
        self.br.pump(0.3)

    def select(self, selector):
        """Click a timeline item and wait for the page re-render that selection triggers (route() redraws the page)."""
        self.js("window.__tl = document.querySelector('[data-testid=timeline]')")
        self.br.click(selector)
        self.br.wait("document.querySelector('[data-testid=timeline]') && document.querySelector('[data-testid=timeline]') !== window.__tl")

    def ops_done(self, n):
        self.br.wait(f"document.querySelectorAll('[data-testid=op-history] tr[data-status=done]').length >= {n}", timeout=30)

    def test_studio_click_through(self):
        S, br = self.S, self.br
        A, p = S.A, S.project(name="Spring glaze film (fictional)")
        S.media(A, ("a.mp4", "b.mp4", "s.mp4"))
        base = self.base = S.base(A, p)
        br.navigate(f"{S.server.origin}/#/editing?brand={A}&project={p}")
        br.wait_route(f"#/editing?brand={A}&project={p}")
        br.wait("document.querySelector('[data-testid=register-panel]')")
        self.assertEqual(self.js("document.querySelector('[data-testid=bridge-bar]').dataset.state"), "connected")
        self.assertIn("FAKE Resolve", self.js("document.querySelector('[data-testid=bridge-detail]').textContent"))
        self.shot("01_register")
        # registration (explicit, confirmed)
        br.click("[data-testid=register-create]")
        self.confirm()
        br.wait("document.querySelector('[data-testid=timeline-panel]')")
        for f in ("a.mp4", "b.mp4", "s.mp4"):
            br.click(f"[data-import='{f}']")
            br.wait(f"!document.querySelector(\"[data-import='{f}']\") && document.querySelector('[data-testid=timeline-panel]')")
        # build from a and b only (asset order follows asset ids, so uncheck s by its label)
        self.js("[...document.querySelectorAll('[data-testid=timeline-panel] label.inline')].filter(l => /s\\.mp4/.test(l.textContent)).forEach(l => { l.querySelector('input').checked = false; })")
        br.click("[data-testid=build-timeline]")
        br.wait("document.querySelector('[data-testid=timeline]')")
        snap = S.snap(base)
        n_items = sum(len(t["items"]) for t in snap["tracks"].values())
        self.assertEqual(self.js("+document.querySelector('[data-testid=timeline]').dataset.items"), n_items)
        self.assertEqual(self.js("document.querySelectorAll('.et-item').length"), n_items)
        self.assertEqual(self.js("document.querySelectorAll('.et-lane').length"), len(snap["tracks"]) - sum(k[0] == "S" for k in snap["tracks"]))
        self.assertEqual(self.js("document.querySelector('[data-testid=timeline]').dataset.revision"), snap["revision"])
        # selection, inspector, linked partner highlighted
        self.select(".et-item[data-track=V1][data-start='0']")
        br.wait("document.querySelector('[data-testid=insp-name]')")
        first = min(snap["tracks"]["V1"]["items"], key=lambda i: i["start"])
        self.assertEqual(self.js("document.querySelector('[data-testid=insp-name]').textContent"), first["name"])
        self.assertEqual(self.js("document.querySelectorAll('.et-item.linked').length"), 1)
        # zoom and navigation
        z0 = self.js("document.querySelector('.et-item[data-track=V1][data-start=\"50\"]').getBoundingClientRect().width")
        br.click("[data-testid=zoom-in]")
        br.wait(f"document.querySelector('.et-item[data-track=V1][data-start=\"50\"]').getBoundingClientRect().width > {z0 * 1.9}")
        br.click("[data-testid=zoom-fit]")
        br.wait("document.querySelector('[data-testid=zoom-readout]').textContent !== '8 px/frame'")
        br.click("[data-testid=step-fwd]")
        br.wait("/frame 1\\)/.test(document.querySelector('[data-testid=playhead-readout]').textContent)")
        br.click("[data-testid=next-edit]")
        br.wait("/frame 50\\)/.test(document.querySelector('[data-testid=playhead-readout]').textContent)")
        self.assertEqual(S.c.call("GET", f"{base}/playhead")[1]["frame"], 50)  # Resolve's (fake) playhead moved
        # source frame preview (labelled)
        br.click("[data-testid=insp-source]")
        br.wait("document.querySelector('[data-testid=source-preview] img') && document.querySelector('[data-testid=source-preview] img').naturalWidth > 0")
        self.assertIn("Not the edited timeline", self.js("document.querySelector('[data-testid=source-label]').textContent"))
        self.shot("02_timeline_inspector_preview")
        # add a track and place a clip on it from the media library
        br.click("[data-testid=add-video-track]")
        self.ops_done(3)
        self.settled()
        s_asset = next(a["asset_id"] for a in S.c.call("GET", f"{base}/media")[1]["assets"] if a["file"].endswith("s.mp4"))
        br.wait(f"document.querySelector(\"[data-place='{s_asset}']\")")
        br.click(f"[data-place='{s_asset}']")
        br.wait("document.querySelector('#pl-track')")
        self.js("document.querySelector('#pl-track').value = '2'; document.querySelector('#pl-rec').value = '60'; document.querySelector('#pl-out').value = '20';"
                "document.querySelector('#pl-media').value = 'video'")
        self.confirm()
        br.wait("document.querySelector('.et-item[data-track=V2][data-start=\"60\"]')")
        self.settled()
        # ripple: cross-track impact shown and confirmed
        self.select(".et-item[data-track=V1][data-start='0']")
        br.wait("document.querySelector('[data-testid=remove-ripple]')")
        br.click("[data-testid=remove-ripple]")
        br.wait("document.querySelector('[data-testid=other-tracks]')")
        self.assertIn("V2", self.js("document.querySelector('[data-testid=other-tracks]').textContent"))
        self.shot("03_ripple_cross_track_confirmation")
        br.click("#dialog-confirm")  # not yet acknowledged: refused in the page
        br.wait("document.querySelector('dialog[open] .error')")
        br.click("#ripple-ack")
        self.confirm()
        br.wait("document.querySelector('.et-item[data-track=V2][data-start=\"10\"]')")
        # replacement: refused for an ineligible item, approved for an eligible one
        uid = FL.gui_marker("V1", 0)
        br.click("[data-testid=refresh]")
        br.wait("document.querySelector('[data-testid=external-banner]')")
        self.assertIn(uid, self.js("document.querySelector('[data-testid=external-banner]').textContent"))
        self.shot("04_external_change_banner")
        self.select(f".et-item[data-uid='{uid}']")
        br.wait("document.querySelector('[data-testid=replace-review]')")
        self.js("document.querySelector('#rp-op').value = 'move_item'; document.querySelector('#rp-op').dispatchEvent(new Event('change')); document.querySelector('#rp-a').value = '150'")
        br.click("[data-testid=replace-review]")
        br.wait("document.querySelector('[data-testid=replacement-refused]')")
        self.assertIn("marker", self.js("document.querySelector('[data-testid=replacement-refused]').textContent"))
        self.shot("05_replacement_refused")
        br.click("#dialog-cancel")
        br.wait("!document.querySelector('dialog[open]')")
        self.select(".et-item[data-track=V2][data-start='10']")
        br.wait("document.querySelector('[data-testid=insp-name]').textContent === 's.mp4'")
        self.js("document.querySelector('#rp-op').value = 'move_item'; document.querySelector('#rp-op').dispatchEvent(new Event('change')); document.querySelector('#rp-a').value = '120'")
        br.click("[data-testid=replace-review]")
        br.wait("document.querySelector('[data-testid=replacement-disclosure]') || document.querySelector('dialog[open] .error')")
        br.wait("document.querySelector('[data-testid=replacement-disclosure][data-eligible=true]')")
        self.shot("06_replacement_disclosure")
        br.click("#replace-ack")
        self.confirm()
        br.wait("document.querySelector('.et-item[data-track=V2][data-start=\"120\"]')")
        # stale: Resolve changed after the page was drawn; the request is not sent and the change is shown
        FL.gui_clip_color("V1", 0, "Orange")
        br.click("[data-testid=add-audio-track]")
        br.wait("document.querySelector('[data-testid=stale-banner]')")
        self.assertIn("Nothing was changed", self.js("document.querySelector('[data-testid=stale-banner]').textContent"))
        self.shot("07_stale_blocked")
        # uncertain outcome: editing locks until reconciled
        F.FAULT["append"] = "raise"
        a_asset = next(a["asset_id"] for a in S.c.call("GET", f"{base}/media")[1]["assets"] if a["file"].endswith("a.mp4"))
        br.click(f"[data-place='{a_asset}']")
        br.wait("document.querySelector('#pl-rec')")
        self.js("document.querySelector('#pl-rec').value = '400'")
        self.confirm()
        try:
            br.wait("document.querySelector('[data-testid=reconcile-panel]')")
        finally:
            F.FAULT.clear()
        self.assertTrue(self.js("document.querySelector('tr[data-status=needs_reconciliation]') !== null"))
        br.click("[data-testid=reconcile-inspect]")
        br.wait("document.querySelector('[data-testid=reconcile-ack]')")
        self.shot("08_reconciliation_lock")
        br.click("[data-testid=reconcile-ack]")
        br.wait("!document.querySelector('[data-testid=reconcile-panel]') && document.querySelector('tr[data-status=reconciled]')")
        # render -> verified deliverable, inspected in the page
        n = S.snap(base)["length"]
        src = S.tmp / "render_src.mp4"
        make_clip(src, frames=n, size="320x320")
        os.environ["FAKE_RENDER_MODE"], os.environ["FAKE_RENDER_SRC"] = "complete", str(src)
        br.click("[data-testid=render-open]")
        br.wait("document.querySelector('#rd-size')")
        self.js("document.querySelector('#rd-size').value = '320x320'")
        self.confirm()
        for _ in range(60):  # the page does not poll: the founder checks progress explicitly
            if self.js("!!document.querySelector('[data-deliverable] video')"):
                break
            if self.js("!!document.querySelector('[data-testid=render-check]')"):
                br.click("[data-testid=render-check]")
            br.pump(0.5)
        br.wait("document.querySelector('[data-deliverable] video')")
        self.assertIn("Verified", self.js("document.querySelector('[data-deliverable]').textContent"))
        br.wait("document.querySelector('[data-deliverable] video').readyState >= 1", timeout=30)
        self.shot("09_deliverable")
        # what the page showed equals the stored records
        ov = S.c.call("GET", base)[1]
        self.assertEqual(len(ov["deliverables"]), 1)
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=op-history] tr[data-op]').length"), len(ov["ops"]))
        (REPO / "evidence" / "w3b" / "browser_records.json").write_text(json.dumps(
            {"note": "FAKE Resolve; CW records after the click-through", "ops": [(o["op"], o["status"]) for o in ov["ops"]],
             "revisions": [r["source"] for r in ov["revisions"]], "deliverables": len(ov["deliverables"])}, indent=1))


if __name__ == "__main__":
    unittest.main()
