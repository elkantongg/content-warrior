"""F4-D.1 in a real headless Chrome: D8 (docs/F4D1_ACCEPTANCE.md). The Versions view on the plan, direction, moodboard and brand pages.
Synthetic records and fictional workspaces only. Nothing is written by the view: the records are compared before and after."""
import json
import sys
import unittest
from pathlib import Path

REPO_ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO_), str(REPO_ / "tests")]
import test_f4c3_browser as B3  # noqa: E402 - the name discovery uses
from cw import consultation, planning  # noqa: E402
from tests import test_f4c1 as T  # noqa: E402
from tests.harness import REPO  # noqa: E402

OUT = REPO / "evidence/f4d1"
text = B3.text


def note(name, data):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(json.dumps(data, indent=1, sort_keys=True))


class Versions(B3.Base):
    records, visit, q = B3.Connected.records, B3.Connected.visit, B3.Connected.q

    def dialog(self, kind):
        self.br.wait(f"document.querySelector('[data-versions={kind}]')")
        self.click(f"[data-versions={kind}]")
        self.br.wait("document.querySelector('[data-testid=ver-list] [data-address]')")

    def compare(self, a=None, b=None):
        if a:
            self.choose("#ver-a", a)
        if b:
            self.choose("#ver-b", b)
        self.click("#ver-compare")
        self.br.wait("document.querySelector('[data-testid=ver-diff] pre')")
        return self.text("[data-testid=ver-diff]")

    def close_dialog(self):
        self.js("document.querySelector('dialog[data-testid=versions]').close()")
        self.br.wait("!document.querySelector('dialog[data-testid=versions]')")

    def test_d8_versions_on_four_pages(self):
        a, seen = self.a, {}
        # plan: 53 content revisions, a picture withdrawn since revision 2
        im = a.pics.add(a.A, a.pA, T.flat(70, 40, (90, 30, 30)), "SECRETNAME.png")[0]
        d = a.plan(a.A, a.pA, [T.up(im["id"])])  # revision 2
        for i in range(51):
            ct = d["content"]
            ct["script"]["scenes"] = [{"id": "sc_one01", "title": f"Opening {i}", "voiceover": "", "on_screen_text": "", "visual": "", "duration_s": 2, "origin": "founder"}]
            rev, dv, ct = planning.save_request({"revision": d["revision"], "deliverables": [{"key": "storyboard"}], "content": ct})
            d = a.plans.save_draft(a.A, a.pA, d["id"], rev, dv, ct)
        a.allow(a.A, a.pA, im["id"], state="withdrawn")
        dirs = consultation.Consultation(a.store)
        dr = dirs.create_draft(a.A, a.pA, "brand_records")
        ch = {**dr["choices"], "atmosphere": {**dr["choices"]["atmosphere"], "words": ["slow"]}}
        rev, ch, nt, links = consultation.draft_save({"revision": dr["revision"], "choices": ch})
        dirs.save_draft(a.A, a.pA, dr["id"], rev, ch, nt, links)
        m = self.make(text(1, "first words"), title="Versions board")
        self.save(m["id"], items=[text(1, "second words")])
        a.store.update_brand(a.A, a.store.get_brand(a.A)["version"], {"story": "Made slowly, by hand."})
        before = self.records()

        self.visit(f"#/plan?{self.q()}", "document.querySelector('[data-testid=plan-status]')")
        self.dialog("plan")
        n = lambda: self.js("document.querySelectorAll('[data-testid=ver-list] > li').length")  # noqa: E731
        self.assertEqual(n(), 50)
        self.assertIn(f"Current work: plan:{d['id']}@53", self.text("[data-testid=ver-pointers]"))
        self.click("#ver-older")
        self.br.wait("document.querySelectorAll('[data-testid=ver-list] > li').length === 53")
        self.assertTrue(self.js("document.querySelector('#ver-older').hidden"))
        self.click(f"[data-view='plan:{d['id']}@2']")
        self.br.wait("document.querySelector('[data-testid=ver-permissions] [data-picture]')")
        pic = self.js(f"(() => {{ const e = document.querySelector('[data-picture=\"{im['id']}\"]'); return [e.dataset.available, e.innerText]; }})()")
        self.assertEqual(pic[0], "no")
        self.assertIn("withdrawn", pic[1])
        self.assertNotIn("SECRETNAME", self.text("dialog[data-testid=versions]"))
        self.assertEqual(self.js("document.querySelectorAll('dialog[data-testid=versions] img').length"), 0)
        seen["plan"] = self.compare(f"plan:{d['id']}@2", f"plan:{d['id']}@3")
        self.assertIn('sections.scenes.added: ["sc_one01"]', seen["plan"])
        self.close_dialog()

        self.visit(f"#/consult?{self.q()}", "document.querySelector('[data-dir-status]')")
        self.dialog("direction")
        seen["direction"] = self.compare()
        self.assertIn('choices: ["atmosphere.words"]', seen["direction"])
        self.close_dialog()

        self.open(m["id"])
        self.dialog("board")
        self.assertIn(f"Current work: board:{m['id']}@2", self.text("[data-testid=ver-pointers]"))
        seen["board"] = self.compare()
        self.assertIn("items.changed", seen["board"])
        self.close_dialog()

        self.visit(f"#/brand/{a.A}", "document.querySelector('[data-versions=brand]')")
        self.dialog("brand")
        seen["brand"] = self.compare()
        self.assertIn("fields.story", seen["brand"])
        self.close_dialog()

        self.assertEqual(self.records(), before)
        note("d8_browser.json", {k: x.splitlines()[:6] for k, x in seen.items()})


if __name__ == "__main__":
    unittest.main()
