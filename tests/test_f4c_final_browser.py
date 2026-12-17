"""F4-C consolidated acceptance in a real headless Chrome: A1, A3, A4, A6 (docs/F4C_FINAL_ACCEPTANCE.md). Synthetic records only."""
import sys
import unittest
from pathlib import Path

REPO_ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO_), str(REPO_ / "tests")]
import test_f4c3_browser as B3  # noqa: E402 - the name discovery uses: loading it a second time under another name fails
from tests.harness import REPO  # noqa: E402

text = B3.text


class Pinned(B3.Base):
    records, visit, q, pick = B3.Connected.records, B3.Connected.visit, B3.Connected.q, B3.Connected.pick

    def test_a1_a3_a4_a6_linked_and_latest_approved_revision(self):
        a, br, b = self.a, self.br, self.base()
        m = self.make(text(1, "x"), title="Pinned board", language={"lighting": {"text": "first light"}})
        pl = a.plan(a.A, a.pA, [{"kind": "none"}])
        ct = pl["content"]
        ct["shot_list"]["shots"] = [{"id": "sh_hands1", "scene_id": None, "framing": "", "movement": "", "subject": "Hands", "duration_s": 2, "assets": "", "notes": "", "origin": "founder"}]
        ct["treatment"]["fields"]["visual_direction"] = {"text": "Calm", "source": None}
        st, pl = self.c.call("PUT", f"{b}/planning/plans/{pl['id']}", {"revision": pl["revision"], "content": ct, "deliverables": [{"key": k} for k in ("treatment", "storyboard", "shot_list")]})
        self.assertEqual(st, 200, pl)
        for kind, item in (("shot", "sh_hands1"), ("treatment_field", "visual_direction")):
            st, out = self.c.call("POST", f"{b}/moodboard-links", {"board": m["id"], "revision": 1, "target": {"kind": kind, "id": pl["id"], "item": item}})
            self.assertEqual(st, 201, out)
        self.save(m["id"], language={"lighting": {"text": "second light"}})
        self.decide(m["id"], "approved", 2)
        self.save(m["id"], language={"lighting": {"text": "third light"}})
        before = self.records()
        # Production and overview: the linked revision, and the approved one apart; nothing to press, nothing written
        for where, box in (("production", "[data-testid=shot-boards-sh_hands1]"), ("overview", "[data-testid=ov-moodboards]")):
            self.visit(f"#/{where}?{self.q()}", f"document.querySelector('{box}')")
            self.assertIn("linked: revision 1, exploring", self.text(box))
            self.assertIn("latest approved: revision 2, not linked", self.text(box))
            self.assertIn("&revision=1", self.js(f"document.querySelector('{box} [data-link] a').getAttribute('href')"))
            self.assertIn("&revision=2", self.js(f"document.querySelector('{box} [data-latest-approved] a').getAttribute('href')"))
            self.assertEqual(self.js(f"document.querySelectorAll('{box} button').length"), 0)
        self.assertEqual(self.records(), before)
        # taking content: the linked revision comes first; the others say that they are not linked
        self.visit(f"#/plan?{self.q()}", "document.querySelector('[data-testid=plan-status]')")
        self.click("[data-tab=treatment]")
        br.wait("document.querySelector('[data-links=visual_direction] [data-link]')")
        self.click("[data-links=visual_direction] [data-take=note]")
        br.wait("document.querySelector('[data-take-note=lighting]')")
        self.assertEqual(self.js("[...document.querySelectorAll('#ml-from option')].map(o => o.textContent)"),
                         ["Pinned board · revision 1, exploring · linked here", "Pinned board · latest approved revision 2, not linked", "Pinned board · revision 3, not linked"])
        self.assertIn("first light", self.text("[data-take-note=lighting]"))
        self.choose("#ml-from", "1")
        br.wait("(document.querySelector('[data-take-note=lighting]') || {innerText: ''}).innerText.includes('second light')")
        self.click("[data-take-note=lighting] button")
        br.wait("!document.querySelector('.cw-dialog')")
        self.assertEqual(self.js("document.querySelector('#tf-visual_direction').value"), "Calm\nsecond light")
        self.assertEqual(self.records(), before)  # an open draft, and the link has not moved
        self.click("#plan-save")
        br.wait("document.querySelector('[data-testid=plan-saved]')")
        # one click renews to the approved revision; the old row stays
        self.click("[data-tab=shot_list]")
        br.wait("document.querySelector('[data-links=sh_hands1] [data-renew-approved]')")
        self.assertEqual(self.text("[data-links=sh_hands1] [data-renew-approved]"), "Point to approved revision 2")
        self.click("[data-links=sh_hands1] [data-renew-approved]")
        br.wait("document.querySelector('[data-links=sh_hands1] [data-link]') && !document.querySelector('[data-links=sh_hands1] [data-renew-approved]')")
        self.assertEqual(a.q("SELECT board_revision, withdraw_reason FROM moodboard_links WHERE target_kind='shot' AND board_id=? ORDER BY rowid", m["id"]), [(1, "renewed at revision 2"), (2, None)])
        self.visit(f"#/production?{self.q()}", "document.querySelector('[data-testid=shot-boards-sh_hands1]')")
        self.assertIn("linked: approved revision 2", self.text("[data-testid=shot-boards-sh_hands1]"))
        self.assertNotIn("not linked", self.text("[data-testid=shot-boards-sh_hands1]"))

    def test_p1_a_late_page_does_not_draw_over_a_newer_one(self):
        br, a = self.br, self.a
        self.visit(f"#/partner?{self.q()}", "document.querySelector('#brief-objective')")
        self.js("window.__f = window.fetch; window.__go = null; window.fetch = (u, o) => String(u).endsWith('/proposals') ? new Promise(r => { window.__go = r; }).then(() => window.__f(u, o)) : window.__f(u, o)")
        try:
            self.js(f"location.hash = '#/partner?{self.q()}&r=1'")
            br.wait("window.__go")
            self.visit(f"#/office?{self.q()}", "document.querySelector('[data-testid=office-tasks]')")
            self.js("window.__go()")
            br.pump(1.5)
            self.assertTrue(self.js("!!document.querySelector('[data-testid=office-tasks]') && !document.querySelector('#brief-objective')"), "the earlier page was drawn over the newer one")
        finally:
            self.js("window.fetch = window.__f")

    def test_p2_page_readings_pass_a_newer_page_on(self):
        for f, calls in (("bridge.js", ('ov = await api("GET", base);', "dlgs = ")), ("studio.js", ("tls = await api(", "media = await api(")), ("office.js", ("s = await api(",))):
            src = (REPO / "cw/web" / f).read_text()
            for c in calls:
                at = src.index("catch (e) {", src.index("{ " + c) if "{ " + c in src else src.index(c))
                self.assertIn("if (e instanceof StaleNavigation) throw e;", src[at:at + 80], (f, c))


if __name__ == "__main__":
    unittest.main()
