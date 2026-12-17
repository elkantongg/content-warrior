"""F4-D.1R in a real headless Chrome: R11-R16 (docs/F4D1R_ACCEPTANCE.md). Answers are held and released in a chosen order by a stand-in for
window.fetch on the page. Synthetic records and fictional workspaces only."""
import json
import sys
import unittest
from pathlib import Path

REPO_ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO_), str(REPO_ / "tests")]
import test_f4c3_browser as B3  # noqa: E402 - the name discovery uses
from cw import planning  # noqa: E402
from tests.harness import REPO  # noqa: E402

OUT = REPO / "evidence/f4d1r"
HOLD = """(() => {
  window.__f = window.__f || window.fetch; window.__held = []; window.__match = null; window.__errs = [];
  window.addEventListener('error', e => window.__errs.push(String(e.message)));
  window.addEventListener('unhandledrejection', e => window.__errs.push(String(e.reason)));
  window.fetch = (u, o) => {
    const s = String(u);
    if (window.__match && s.includes(window.__match)) return new Promise(res => window.__held.push({ u: s, go: fail => res(fail
      ? new Response(JSON.stringify({ error: 'held failure' }), { status: 500, headers: { 'Content-Type': 'application/json' } }) : window.__f(u, o)) }));
    return window.__f(u, o);
  };
})()"""


def note(name, data):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(json.dumps(data, indent=1, sort_keys=True))


class Guards(B3.Base):
    visit, q = B3.Connected.visit, B3.Connected.q

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        a = cls.a
        d = a.plan(a.A, a.pA, [{"kind": "none"}])
        for i in range(51):
            ct = d["content"]
            ct["script"]["scenes"] = [{"id": "sc_one01", "title": f"Opening {i}", "voiceover": "", "on_screen_text": "", "visual": "", "duration_s": 2, "origin": "founder"}]
            rev, dv, ct = planning.save_request({"revision": d["revision"], "deliverables": [{"key": "storyboard"}], "content": ct})
            d = a.plans.save_draft(a.A, a.pA, d["id"], rev, dv, ct)
        cls.pl = d

    def setUp(self):
        self.visit(f"#/plan?{self.q()}", "document.querySelector('[data-testid=plan-status]')")
        self.js(HOLD)
        self.click("[data-versions=plan]")
        self.br.wait("document.querySelectorAll('[data-testid=ver-list] > li').length === 50")

    def tearDown(self):
        self.js("(() => { window.__match = null; (window.__held || []).forEach(x => x.go(false)); window.fetch = window.__f || window.fetch; const d = document.querySelector('dialog[data-testid=versions]'); if (d) d.close(); })()")
        super().tearDown()

    def addr(self, n):
        return f"plan:{self.pl['id']}@{n}"

    def hold(self, match):
        self.js(f"window.__match = {json.dumps(match)}")

    def release(self, end, fail=False):
        self.js(f"(() => {{ const i = window.__held.findIndex(x => x.u.endsWith({json.dumps(end)})); const x = window.__held.splice(i, 1)[0]; x.go({'true' if fail else 'false'}); }})()")
        self.br.pump(0.3)

    def held(self, n):
        self.br.wait(f"window.__held.length === {n}")

    def view(self, n):
        self.click(f"[data-view='{self.addr(n)}']")

    def shown(self):
        return self.text("[data-testid=ver-view] h4")

    def alerts(self):
        return self.js("[...document.querySelectorAll('dialog[data-testid=versions] [role=alert]')].map(e => e.innerText)")

    def test_r11_one_older_page_request(self):
        self.hold("before=")
        self.click("#ver-older")
        self.br.pump(0.2)
        self.js("document.querySelector('#ver-older').click()")
        self.br.pump(0.3)
        n = self.js("window.__held.length")
        self.js("window.__held.splice(0).forEach(x => x.go(false))")
        self.br.pump(0.6)
        got = self.js("[...document.querySelectorAll('[data-testid=ver-list] > li')].map(e => e.dataset.address)")
        note("r11_paging.json", {"requests": n, "entries": len(got), "unique": len(set(got))})
        self.assertEqual(n, 1)
        self.assertEqual((len(got), len(set(got))), (53, 53))

    def test_r12_latest_view_wins(self):
        self.hold("/at?")
        self.view(30)
        self.view(31)
        self.held(2)
        self.release("%4031")
        self.br.wait("document.querySelector('[data-testid=ver-view] h4')")
        self.release("%4030")
        self.assertIn("revision 31 (read only)", self.shown())

    def test_r13_latest_comparison_wins(self):
        self.hold("/compare?")
        for b in (33, 34):
            self.choose("#ver-a", self.addr(32))
            self.choose("#ver-b", self.addr(b))
            self.click("#ver-compare")
        self.held(2)
        self.release("%4034")
        self.br.wait("document.querySelector('[data-testid=ver-diff] h4')")
        self.release("%4033")
        self.assertIn(f"to {self.addr(34)}", self.text("[data-testid=ver-diff] h4"))

    def test_r14_r16_stale_error_newer_error_and_recovery(self):
        self.hold("/at?")
        self.view(35)
        self.view(36)
        self.held(2)
        self.release("%4036")
        self.br.wait("document.querySelector('[data-testid=ver-view] h4')")
        self.release("%4035", fail=True)
        self.assertEqual(self.alerts(), [])
        self.assertIn("revision 36 (read only)", self.shown())
        self.view(37)
        self.held(1)
        self.release("%4037", fail=True)
        self.assertEqual(self.alerts(), ["held failure"])
        self.hold(None)
        self.view(38)
        self.br.wait("(document.querySelector('[data-testid=ver-view] h4') || {innerText: ''}).innerText.includes('revision 38 ')")
        self.assertEqual(self.alerts(), [])
        # comparison and paging recover too
        self.hold("/compare?")
        self.click("#ver-compare")
        self.held(1)
        self.release(self.js("window.__held[0].u.slice(-4)"), fail=True)
        self.assertEqual(self.alerts(), ["held failure"])
        self.hold(None)
        self.click("#ver-compare")
        self.br.wait("document.querySelector('[data-testid=ver-diff] h4')")
        self.assertEqual(self.alerts(), [])
        self.hold("before=")
        self.click("#ver-older")
        self.held(1)
        self.release(self.js("window.__held[0].u.slice(-6)"), fail=True)
        self.assertEqual(self.alerts(), ["held failure"])
        self.hold(None)
        self.click("#ver-older")
        self.br.wait("document.querySelectorAll('[data-testid=ver-list] > li').length === 53")
        self.assertEqual(self.alerts(), [])

    def test_r15_answers_after_closing(self):
        self.hold("/")
        self.view(39)
        self.click("#ver-compare")
        self.js("document.querySelector('#ver-older').click()")
        self.br.pump(0.3)
        n = self.js("window.__held.length")
        self.js("document.querySelector('dialog[data-testid=versions]').close()")
        self.br.wait("!document.querySelector('dialog[data-testid=versions]')")
        page = self.js("document.querySelector('#main').innerHTML")
        self.js("window.__held.splice(0).forEach((x, i) => x.go(i % 2 === 1))")
        self.br.pump(1.0)
        self.assertEqual(self.js("document.querySelector('#main').innerHTML"), page)
        self.assertEqual(self.js("document.querySelectorAll('dialog').length"), 0)
        self.assertEqual(self.js("window.__errs"), [])
        note("r15_after_close.json", {"held_answers": n})


if __name__ == "__main__":
    unittest.main()
