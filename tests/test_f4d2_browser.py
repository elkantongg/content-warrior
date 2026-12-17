"""F4-D.2 in a real headless Chrome: S10 (restore controls in the Versions view) and F1/F2 (explicit event paging) (docs/F4D2_ACCEPTANCE.md).
Synthetic records and fictional workspaces only."""
import json
import sys
import unittest
from pathlib import Path

REPO_ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO_), str(REPO_ / "tests")]
import test_f4c3_browser as B3  # noqa: E402 - the name discovery uses
from test_f4d1r_browser import HOLD  # noqa: E402
from cw import planning  # noqa: E402
from tests import test_f4c1 as T  # noqa: E402
from tests import test_f4d1 as D  # noqa: E402
from tests.harness import REPO  # noqa: E402

OUT = REPO / "evidence/f4d2"


def note(name, data):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(json.dumps(data, indent=1, sort_keys=True))


class Browser(B3.Base):
    visit, q, records = B3.Connected.visit, B3.Connected.q, B3.Connected.records

    def close_dialog(self):
        self.js("(() => { const d = document.querySelector('dialog[data-testid=versions]'); if (d) d.close(); })()")

    def tearDown(self):
        self.js("(() => { window.__match = null; (window.__held || []).forEach(x => x.go(false)); window.fetch = window.__f || window.fetch; state.formDirty = false; })()")
        self.close_dialog()
        super().tearDown()

    # ------------------------------------------------------------ F1, F2
    def test_f1_f2_event_paging(self):
        a = self.a
        m = a.boards.create(a.A, a.pA, T.board(B3.text(1, "events")))
        for i in range(54):
            m = a.boards.save(a.A, a.pA, m["id"], {"revision": m["current_revision"], "content": {**m["content"], "title": f"Board {i}"}})
        n = m["current_revision"]
        for _ in range(150):
            a.boards.decide(a.A, a.pA, m["id"], {"kind": "approved", "revision": n})
            a.boards.decide(a.A, a.pA, m["id"], {"kind": "approval_withdrawn", "revision": n})
        self.visit(f"#/moodboards?{self.q()}&board={m['id']}", "document.querySelector('[data-testid=mb-root]')")
        self.js(HOLD)
        self.click("[data-versions=board]")
        self.br.wait("document.querySelectorAll('[data-testid=ver-list] > li').length === 50")
        addr = f"board:{m['id']}@{n}"
        sel = f"[data-address='{addr}']"
        evs = lambda: self.js(f"[...document.querySelectorAll(\"{sel} [data-event]\")].map(e => e.dataset.event)")  # noqa: E731
        self.assertEqual(len(evs()), 20)
        self.js(f"window.__match = '/events?'")
        self.click(f"{sel} [data-all-events]")
        self.br.pump(0.2)
        self.js(f"document.querySelector(\"{sel} [data-all-events]\").click()")  # a second click while the first page is pending
        self.br.pump(0.3)
        requests = self.js("window.__held.length")
        self.js("window.__match = null; window.__held.splice(0).forEach(x => x.go(false))")
        self.br.wait(f"document.querySelectorAll(\"{sel} [data-event]\").length === 100")
        self.assertEqual(requests, 1)
        self.assertIn("More events", self.text(f"{sel} [data-all-events]"))
        # F2: loading older versions keeps what was expanded
        self.click("#ver-older")
        self.br.wait("document.querySelectorAll('[data-testid=ver-list] > li').length === 55")
        self.assertEqual(len(evs()), 100)
        self.assertIn("More events (100 of 301", self.text(f"{sel} [data-all-events]"))
        clicks = 1
        while self.js(f"!!document.querySelector(\"{sel} [data-all-events]\")"):
            before = len(evs())
            self.click(f"{sel} [data-all-events]")
            clicks += 1
            self.br.wait(f"document.querySelectorAll(\"{sel} [data-event]\").length > {before}")
        got = evs()
        dec = [r[0] for r in a.q("SELECT id FROM moodboard_decisions WHERE board_id=? AND revision=? ORDER BY id", m["id"], n)]
        self.assertEqual(got, [f"board:{m['id']}#r{n}"] + [f"board:{m['id']}#d{i}" for i in dec])
        note("f1_f2_events.json", {"requests_on_double_click": requests, "clicks": clicks, "events": len(got), "unique": len(set(got))})

    # ------------------------------------------------------------ S10
    def put_plan(self, d, ct):
        st, out = self.c.call("PUT", f"{self.base()}/planning/plans/{d['id']}", {"revision": d["revision"], "deliverables": [{"key": "storyboard"}], "content": ct})
        self.assertEqual(st, 200, out)
        return out

    def test_s10_restore_workflow(self):
        a, br = self.a, self.br
        pic = self.upload(T.flat(64, 36, (9, 9, 9)))
        st, d = self.c.call("POST", f"{self.base()}/planning/plans", {"from": "new"})
        if st == 409:  # a draft of an earlier test in this class
            d = next(x for x in self.c.call("GET", f"{self.base()}/planning")[1]["plans"] if x["status"] == "draft")
        d = self.put_plan(d, D.content(scenes=[D.scene(1, title="Opening"), D.scene(2, title="Kiln")], cards=[D.card(1, image=T.up(pic["id"]))]))
        src = d["revision"]
        d = self.put_plan(d, D.content(scenes=[D.scene(1, title="Opening now", locked=True)]))
        a.allow(a.A, a.pA, pic["id"], state="withdrawn")
        P = f"#/plan?{self.q()}&plan={d['id']}"
        self.visit(P, "document.querySelector('[data-testid=plan-status]')")
        self.click("[data-versions=plan]")
        br.wait("document.querySelector('#rs-source option')")
        self.choose("#rs-source", f"plan:{d['id']}@{src}")
        self.click("#rs-parts-btn")
        br.wait("document.querySelector('[data-item=\"scenes:sc_s0002\"]')")
        for k in ("scenes:sc_s0002", "cards:sb_c0001"):
            self.js(f"document.querySelector('[data-item=\"{k}\"]').click()")
        before = self.records()
        self.click("#rs-preview-btn")
        br.wait("document.querySelector('#rs-confirm')")
        self.assertIn("Kiln 2", self.text("[data-testid=rs-changes]"))
        self.assertIn("withdrawn", self.text("[data-testid=rs-omissions]"))
        self.assertIn("conversation_references", self.text("[data-testid=rs-impact]"))
        self.click("#rs-cancel")
        self.assertIn("Nothing was changed", self.text("[data-testid=rs-msg]"))
        self.assertEqual(self.records(), before)
        # unsaved edits on the page: refused, nothing written
        self.click("#rs-preview-btn")
        br.wait("document.querySelector('#rs-confirm')")
        self.js("state.formDirty = true")
        self.click("#rs-confirm")
        br.wait("document.querySelector('[data-testid=rs-dirty]')")
        self.assertEqual(self.records(), before)
        self.js("state.formDirty = false")
        # a stale preview: the draft is saved elsewhere meanwhile
        self.js("document.querySelector('#rs-confirm').dataset.old = '1'")
        self.click("#rs-preview-btn")
        br.wait("document.querySelector('#rs-confirm:not([data-old])')")
        d = self.put_plan(d, D.content(scenes=[D.scene(1, title="Opening now", locked=True), D.scene(5)]))
        self.click("#rs-confirm")
        br.wait("(document.querySelector('[data-testid=rs-msg]') || {innerText: ''}).innerText.includes('Not restored')")
        stale_msg = self.text("[data-testid=rs-msg]")
        self.assertEqual(a.q("SELECT revision FROM plans WHERE id=?", d["id"])[0][0], d["revision"])
        # the locked scene: confirmation needed, then confirmed
        self.js("document.querySelector('[data-item=\"scenes:sc_s0001\"]').click()")
        self.click("#rs-preview-btn")
        br.wait("document.querySelector('[data-confirm=\"scenes:sc_s0001\"]')")
        self.assertTrue(self.js("document.querySelector('#rs-confirm').disabled"))
        self.js("document.querySelector('[data-confirm=\"scenes:sc_s0001\"]').click()")
        br.wait("document.querySelector('#rs-confirm') && !document.querySelector('#rs-confirm').disabled")
        self.click("#rs-confirm")
        br.wait("document.querySelector('[data-testid=rs-done]')")
        done = self.text("[data-testid=rs-done]")
        self.assertIn(f"revision {d['revision'] + 1}", done)
        row = a.q("SELECT revision, content FROM plans WHERE id=?", d["id"])[0]
        ct = json.loads(row[1])
        self.assertEqual([(x["id"], x["title"], x.get("locked")) for x in ct["script"]["scenes"]],
                         [("sc_s0001", "Opening 1", True), ("sc_s0002", "Kiln 2", None), ("sc_s0005", "Scene 5", None)])
        self.assertEqual(ct["storyboard"]["cards"][0]["image"], {"kind": "none"})
        self.close_dialog()
        br.wait(f"(document.querySelector('[data-testid=plan-status]') || {{innerText: ''}}).innerText.includes('revision {d['revision'] + 1}')")
        note("s10_browser.json", {"done": done, "stale": stale_msg})


if __name__ == "__main__":
    unittest.main()
