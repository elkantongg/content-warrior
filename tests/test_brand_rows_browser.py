"""A half-filled palette, typography or pillar row is never dropped without a word (#193; docs/BRAND_ROWS_ACCEPTANCE.md).

All brands and rows are FICTIONAL. The real brand form in headless Chrome against a real server; saves are counted from
the browser's own network events.
"""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import CHROME, Client, Server  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402

# list name -> (complete row A, complete row B, the lone optional field, its text, words the message must hold,
#               first missing field, what completes the row)
CASES = {
    "palette": ({"hex": "#112233", "name": "Ink", "role": "text"}, {"hex": "#445566", "name": "Slate", "role": ""},
                "role", "accent", ("Colour palette", "a colour code", "a name"), "hex", {"hex": "#AA5500", "name": "Rust"}),
    "typography": ({"role": "Headline", "family": "Georgia", "notes": "serif"}, {"role": "Body", "family": "Arial", "notes": ""},
                   "notes", "only for posters", ("Typography", "a role", "a typeface"), "role",
                   {"role": "Caption", "family": "Verdana"}),
    "content_pillars": ({"title": "Craft", "description": "how it is made"}, {"title": "People", "description": ""},
                        "description", "behind the scenes", ("Content pillars", "a title"), "title", {"title": "Process"}),
}


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class BrandRows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="cw-brand-rows-")
        cls.server = Server(cls.tmp)
        cls.c = Client(cls.server)
        cls.c.login()
        cls.br = Browser()
        cls.br.navigate(new_link(cls.tmp))
        cls.br.wait("document.querySelector('#nav a')")
        cls.n = 0

    @classmethod
    def tearDownClass(cls):
        cls.br.close()
        cls.server.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    # ---------- helpers ----------
    def js(self, x):
        return self.br.eval(x)

    def name(self):
        type(self).n += 1
        return f"Fernhollow Teas {self.n} (fictional)"

    def go(self, hash_):
        for h in ("#/brands", hash_):  # by way of the list, so a form left by an earlier test is never reused
            self.br.navigate(f"{self.server.origin}/{h}")
            self.br.wait_route(h)
        self.br.wait("document.querySelector('#brand-form')")

    def open_form(self, edit):
        """The create form with the name and row A of every list typed, or the edit form of a brand stored with them."""
        if edit:
            body = {"name": self.name(), **{k: [c[0]] for k, c in CASES.items()}}
            status, out = self.c.call("POST", "/api/brands", body)
            self.assertEqual(status, 201, out)
            self.go(f"#/brand/{out['id']}/edit")
            return out["id"]
        self.go("#/brands/new")
        self.br.type_into("#f-name", self.name())
        for k, c in CASES.items():
            self.add_row(k, c[0])

    def sel(self, kind, i, field):
        return f"[data-list={kind}] > :nth-child({i}) [data-k={field}]"

    def fill(self, kind, i, values):
        for field, text in values.items():
            if text:
                self.br.type_into(self.sel(kind, i, field), text)

    def add_row(self, kind, values):
        self.js(f"document.querySelector('[data-list={kind}]').parentElement.querySelector('.actions button').click()")
        i = self.js(f"document.querySelector('[data-list={kind}]').children.length")
        self.fill(kind, i, values)
        return i

    def typed(self):
        return self.js("[...document.querySelectorAll('#brand-form input, #brand-form textarea')].map(i => i.value)")

    def sent(self, n0):
        return [e["params"]["request"]["method"] for e in self.br.events[n0:] if e.get("method") == "Network.requestWillBeSent"
                and e["params"]["request"]["method"] in ("POST", "PUT")
                and "/api/brands" in e["params"]["request"]["url"]]  # the page also records the active workspace

    def save(self):
        n0 = len(self.br.events)
        self.br.click("#brand-form button[type=submit]")
        self.br.pump(0.5)
        return n0

    def saved(self, n0):
        self.br.wait("/^#\\/brand\\/br_[0-9a-f]{16}$/.test(location.hash)", timeout=10)
        self.assertEqual(len(self.sent(n0)), 1)
        status, out = self.c.call("GET", f"/api/brands/{self.js('location.hash').split('/')[-1]}")
        self.assertEqual(status, 200)
        return out

    def refused(self, kind, row):
        """Press save; nothing is sent, the row is named, the cursor is in the missing field and every value stays."""
        words, missing = CASES[kind][4], CASES[kind][5]
        before, hash_ = self.typed(), self.js("location.hash")
        n0 = self.save()
        self.assertEqual(self.sent(n0), [])
        self.assertEqual(self.js("location.hash"), hash_)
        said = self.js("[...document.querySelectorAll('#brand-form [role=alert]')].map(e => e.textContent).join('|')")
        for w in (*words, f"row {row} ", "Not saved"):
            self.assertIn(w, said)
        self.assertNotIn("|", said)
        self.assertTrue(self.js(f"document.activeElement === document.querySelector('{self.sel(kind, row, missing)}')"))
        self.assertEqual(self.typed(), before)

    def half_then_complete(self, kind, edit):
        a, b, extra, text, _, _, rest = CASES[kind]
        self.open_form(edit)
        row = self.add_row(kind, {extra: text})
        self.add_row(kind, b)
        self.refused(kind, row)
        self.refused(kind, row)  # pressed again: still one message
        self.fill(kind, row, rest)
        out = self.saved(self.save())
        self.assertEqual(out[kind], [a, {**rest, extra: text}, b])

    def half_then_remove(self, kind, edit):
        a, b, extra, text = CASES[kind][:4]
        self.open_form(edit)
        row = self.add_row(kind, {extra: text})
        self.add_row(kind, b)
        self.refused(kind, row)
        self.br.click(f"[data-list={kind}] > :nth-child({row}) button")
        out = self.saved(self.save())
        self.assertEqual(out[kind], [a, b])

    # ---------- R1-R3, R5: the three cases, on create and edit ----------
    def test_create_colour_with_only_a_role(self):
        self.half_then_complete("palette", False)

    def test_edit_colour_with_only_a_role(self):
        self.half_then_complete("palette", True)

    def test_create_typeface_with_only_notes(self):
        self.half_then_complete("typography", False)

    def test_edit_typeface_with_only_notes(self):
        self.half_then_complete("typography", True)

    def test_create_pillar_with_only_a_description(self):
        self.half_then_complete("content_pillars", False)

    def test_edit_pillar_with_only_a_description(self):
        self.half_then_complete("content_pillars", True)

    def test_create_removed_row(self):
        self.half_then_remove("palette", False)

    def test_edit_removed_row(self):
        self.half_then_remove("content_pillars", True)

    def test_colour_with_only_a_role_and_the_hash_deleted(self):
        self.open_form(False)
        row = self.add_row("palette", {"role": "accent"})
        self.js(f"document.querySelector('{self.sel('palette', row, 'hex')}').value = ''")
        self.refused("palette", row)

    def test_stored_row_emptied_down_to_its_optional_field(self):
        self.open_form(True)
        self.js(f"document.querySelector('{self.sel('typography', 1, 'role')}').value = ''")
        self.js(f"document.querySelector('{self.sel('typography', 1, 'family')}').value = ''")
        self.refused("typography", 1)

    # ---------- R4: unchanged ----------
    def test_wholly_empty_rows_are_left_out(self):
        for edit in (False, True):
            with self.subTest(edit=edit):
                self.open_form(edit)
                for k in CASES:
                    self.add_row(k, {})
                out = self.saved(self.save())
                for k, c in CASES.items():
                    self.assertEqual(out[k], [c[0]])

    def test_other_partial_rows_are_still_judged_by_the_server(self):
        self.open_form(False)
        self.add_row("typography", {"role": "Caption"})
        n0 = self.save()
        self.br.wait("document.querySelector('#brand-form [role=alert]')", timeout=10)
        self.assertEqual(self.sent(n0), ["POST"])
        self.assertIn("typography[1].family", self.js("document.querySelector('#brand-form [role=alert]').textContent"))


if __name__ == "__main__":
    unittest.main()
