"""A brand row with its optional field and only one of its two required fields (#203, a test gap from #193).

The page's own check (`halfFilled` in cw/web/app.js) stops only a row with NONE of its required fields. A colour (code and
name) or typeface (role and typeface) row that has one of the two is therefore NOT stopped by the page: the save is sent
and the server refuses it. That present rule is what is tested here: one request, the server's words naming the list, row
(counted from 0) and field, nothing stored, everything typed still on the form, and not the page's "Not saved ... row N"
message. Content pillars have one required field, so they have no such row.

All brands and rows are FICTIONAL. The real brand form in headless Chrome against a real server.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_brand_rows_browser as rows  # noqa: E402  (the module, so its tests are not collected a second time)

# list name -> (the optional field, its text, {required field typed alone: its value})
HALVES = {
    "palette": ("role", "accent", {"hex": "#AA5500", "name": "Rust"}),
    "typography": ("notes", "only for posters", {"role": "Caption", "family": "Verdana"}),
}


@unittest.skipUnless(Path(rows.CHROME).exists(), "Google Chrome not installed")
class BrandRowsOneRequiredField(unittest.TestCase):
    _form = rows.BrandRows
    setUpClass = classmethod(_form.setUpClass.__func__)
    tearDownClass = classmethod(_form.tearDownClass.__func__)
    js, name, go, open_form, sel, fill, add_row, typed, sent, save = (
        _form.js, _form.name, _form.go, _form.open_form, _form.sel, _form.fill, _form.add_row, _form.typed,
        _form.sent, _form.save)

    def stored(self, brand_id):
        status, out = self.c.call("GET", f"/api/brands/{brand_id}" if brand_id else "/api/brands")
        self.assertEqual(status, 200)
        return out

    def one_required(self, kind, given, edit):
        optional, text, values = HALVES[kind]
        missing, = set(values) - {given}
        brand_id = self.open_form(edit)
        self.add_row(kind, {optional: text, given: values[given]})
        self.add_row(kind, rows.CASES[kind][1])
        before, hash_, stored = self.typed(), self.js("location.hash"), self.stored(brand_id)
        n0 = self.save()
        self.br.wait("document.querySelector('#brand-form [role=alert]')", timeout=10)
        self.assertEqual(self.sent(n0), ["PUT" if edit else "POST"])
        said = self.js("[...document.querySelectorAll('#brand-form [role=alert]')].map(e => e.textContent).join('|')")
        self.assertIn(f"{kind}[1].{missing}", said)
        self.assertNotIn("Not saved", said)
        self.assertEqual(self.js("location.hash"), hash_)
        self.assertEqual(self.typed(), before)
        self.assertEqual(self.stored(brand_id), stored)

    def test_create_colour_with_a_code_and_no_name(self):
        self.one_required("palette", "hex", False)

    def test_edit_colour_with_a_code_and_no_name(self):
        self.one_required("palette", "hex", True)

    def test_create_colour_with_a_name_and_no_code(self):
        self.one_required("palette", "name", False)

    def test_edit_colour_with_a_name_and_no_code(self):
        self.one_required("palette", "name", True)

    def test_create_typeface_row_with_a_role_and_no_typeface(self):
        self.one_required("typography", "role", False)

    def test_edit_typeface_row_with_a_role_and_no_typeface(self):
        self.one_required("typography", "role", True)

    def test_create_typeface_row_with_a_typeface_and_no_role(self):
        self.one_required("typography", "family", False)

    def test_edit_typeface_row_with_a_typeface_and_no_role(self):
        self.one_required("typography", "family", True)


if __name__ == "__main__":
    unittest.main()
