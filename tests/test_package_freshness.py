"""CW-PARALLEL-PACKAGE-FRESHNESS-01 (docs/PARALLEL_PACKAGE_FRESHNESS.md PF1-PF11): focused checks of the work-package view.

Static source checks, plus the pure comparison helpers run in Node's `vm` when Node is on PATH (skipped otherwise).
No server, browser, media or network. Browser timing behaviour (PF2, PF6, PF7) remains a runtime check for the browser harness.
"""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
OFFICE = REPO / "cw/web/office.js"


def view_source():
    s = OFFICE.read_text()
    a = s.index("function packageIdentity(")
    z = s.index("function bridgeFromTask(")
    return s, s[a:z]


def pkg(**kw):
    k = {"brand": {"name": "B", "version": 3}, "brief": {"version": 2},
         "decisions": {"approved_direction": {"number": 1, "revision": 4}, "brand_decisions": []},
         "plan": {"number": 1, "revision": 7, "status": "draft", "sections": {}},
         "inputs": [{"kind": "brief", "label": "Brief", "available": True, "identity": {"version": 2}},
                    {"kind": "asset", "label": "Clip <b>x</b>", "available": True, "identity": {"job": "j1"}}],
         "upstream": [{"task": "Voiceover", "status": "approved", "deliverables": [{"kind": "plan", "id": "p1", "label": "Plan 1", "revision": 7}],
                       "moved_since_approval": []}]}
    k.update(kw)
    return k


class PackageFreshnessStatic(unittest.TestCase):
    def test_pf1_pf8_no_cached_first_read(self):
        _, v = view_source()
        self.assertNotIn("dataset.loaded", v)
        self.assertIn('det.addEventListener("toggle", () => { if (det.open) load(); })', v)
        self.assertEqual(v.count('api("GET"'), 1)  # one read path, used by open and Refresh

    def test_pf6_pf7_guards(self):
        _, v = view_source()
        self.assertIn("const mine = ++seq;", v)
        self.assertEqual(v.count("mine !== seq || !det.isConnected"), 2)  # failure and success paths
        self.assertIn("e instanceof StaleNavigation", v)

    def test_pf2_states_and_stale_marking(self):
        _, v = view_source()
        for st in ('"loading"', '"refreshing"', '"fresh"', '"failed"'):
            self.assertIn(st, v)
        self.assertIn("box.dataset.stale = \"1\"", v)
        self.assertIn("delete box.dataset.stale", v)

    def test_pf9_pf11_no_innerhtml_timers_or_mutations(self):
        s, v = view_source()
        self.assertNotIn("innerHTML", s)
        for bad in ("setTimeout", "setInterval", "requestAnimationFrame", '"POST"', '"PUT"', '"DELETE"', '"PATCH"'):
            self.assertNotIn(bad, v, bad)

    def test_pf10_download_note(self):
        _, v = view_source()
        self.assertIn("package-download-note", v)
        self.assertIn("generated again from the current records", v)


@unittest.skipUnless(shutil.which("node"), "node not on PATH")
class PackageFreshnessHelpers(unittest.TestCase):
    def run_js(self, prev, nxt):
        _, v = view_source()
        helpers = v[:v.index("function packageChangeNote(")]
        script = helpers + f"""
const prev = {json.dumps(prev)}, next = {json.dumps(nxt)};
const r = packageChanges(prev === null ? null : packageIdentity(prev), packageIdentity(next));
process.stdout.write(JSON.stringify(r));"""
        out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=20, check=True)
        return json.loads(out.stdout)

    def test_pf3_unchanged(self):
        self.assertEqual(self.run_js(pkg(), pkg()), {"changed": [], "added": [], "removed": [], "unknown": []})

    def test_pf3_changed_upstream_and_input(self):
        n = pkg()
        n["upstream"][0]["moved_since_approval"] = ["Plan 1"]
        n["inputs"][1]["identity"] = {"job": "j2"}
        n["plan"] = {"number": 1, "revision": 8, "status": "draft", "sections": {}}
        r = self.run_js(pkg(), n)
        self.assertEqual(sorted(r["changed"]), sorted(["Plan", "Input Clip <b>x</b>", "Upstream “Voiceover”"]))

    def test_pf3_added_removed(self):
        n = pkg(upstream=[])
        n["inputs"].append({"kind": "info", "label": "Tone", "available": True, "identity": {"value": "calm"}})
        r = self.run_js(pkg(), n)
        self.assertEqual(r["removed"], ["Upstream “Voiceover”"])
        self.assertEqual(r["added"], ["Input Tone"])

    def test_pf4_unknown_and_first_read(self):
        n = pkg()
        n["inputs"][1]["identity"] = None
        self.assertEqual(self.run_js(pkg(), n)["unknown"], ["Input Clip <b>x</b>"])
        self.assertIsNone(self.run_js(None, pkg()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
