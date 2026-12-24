"""CW-PARALLEL-PACKAGE-FRESHNESS-01/-02 (docs/PARALLEL_PACKAGE_FRESHNESS.md PF1-PF26): supplementary static checks of the
work-package view. Behaviour is tested in tests/test_package_freshness_browser.py (existing Chrome/CDP harness). No server,
browser, Node, media or network here.
"""
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
OFFICE = REPO / "cw/web/office.js"


def view_source():
    s = OFFICE.read_text()
    return s, s[s.index("function canonicalJson("):s.index("function bridgeFromTask(")]


class PackageFreshnessStatic(unittest.TestCase):
    def test_pf1_pf8_no_cached_first_read(self):
        _, v = view_source()
        self.assertNotIn("dataset.loaded", v)
        self.assertIn("if (det.open) { load(); return; }", v)
        self.assertEqual(v.count('api("GET"'), 1)  # one read path, used by open and Refresh

    def test_pf15_view_owned_guard(self):
        _, v = view_source()
        self.assertIn("const mine = ++seq, nav = state.nav, epoch = state.wsEpoch;", v)
        self.assertIn("mine === seq && det.open && det.isConnected && nav === state.nav && epoch === state.wsEpoch", v)
        self.assertEqual(v.count("current()"), 2)  # reject path and resolve path
        self.assertIn("seq++;  // PF15", v)

    def test_pf12_bridge_built_once_outside_box(self):
        _, v = view_source()
        self.assertEqual(v.count("bridgeFromTask(b, p, t, d, msg)"), 1)
        self.assertIn("if (!bridgeMounted)", v)
        self.assertIn("box, bridgeSlot)", v)

    def test_pf13_pf14_validate_then_commit(self):
        _, v = view_source()
        a, z = v.index("if (!packageShapeOk(k))"), v.index("box.replaceChildren(...nodes);")
        self.assertLess(a, z)
        self.assertLess(v.index("nodes = packageNodes("), z)
        self.assertLess(z, v.index("shownSnap = snap; shownAt ="))
        self.assertNotIn("box.replaceChildren(", v[v.index("const packageNodes"):])

    def test_pf2_states_and_stale_marking(self):
        _, v = view_source()
        for st in ('"loading"', '"refreshing"', '"fresh"', '"failed"', '"idle"'):
            self.assertIn(st, v)
        self.assertIn('box.dataset.stale = "1"', v)
        self.assertIn("delete box.dataset.stale", v)

    def test_pf9_pf11_no_innerhtml_timers_or_mutations(self):
        s, v = view_source()
        self.assertNotIn("innerHTML", s)
        for bad in ("setTimeout", "setInterval", "requestAnimationFrame", '"POST"', '"PUT"', '"DELETE"', '"PATCH"'):
            self.assertNotIn(bad, v, bad)

    def test_pf10_pf18_pf19_wording(self):
        _, v = view_source()
        self.assertIn("generated again from the current records", v)
        self.assertIn("No change: the package read now is the same as the previous read", v)
        self.assertNotIn("No change in sources or inputs", v)
        self.assertNotIn("keeps the approved revision", v)
        self.assertTrue(re.search(r"completed directly, no handoff records: no snapshot", v))


if __name__ == "__main__":
    unittest.main()
