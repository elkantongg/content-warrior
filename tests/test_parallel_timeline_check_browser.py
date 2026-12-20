"""CW-PARALLEL-TIMELINE-CHECK-TRACE-01 (docs/PARALLEL_TIMELINE_CHECK_TRACE.md TC1–TC10): read-only provenance and shot-by-shot trace
of the timeline check on Production and in the Editing studio, in headless Google Chrome (tests/cdp.py) over the FAKE Resolve.
Fictional plan; synthetic media made by the existing F4-A helper; no model is called.

AUTHORED, NOT RUN (source-only parallel package). Two kinds of case:
- REAL ENDPOINT: values come from GET/POST .../production/timeline-check over stored synthetic records built like
  tests/test_f4a_browser.py (fake Studio, founder-declared links, an assembly, `FL.gui_trim_end` as an edit in Resolve's own window).
- BROWSER-ONLY FIXTURE (labelled `synthetic_state`): the page's `api` is wrapped so the one real GET is made, then selected fields
  are replaced (or dropped) by a fixed synthetic object: ambiguous, unknown, replaced, unverified, malformed and zero-shot states.
  The server cannot produce all of these on demand. It is not evidence about server behaviour.
Evidence-write isolation: this module writes nothing under evidence/ (no screenshots); its data lives in the Studio temp dir.
"""
import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import CHROME, REPO  # noqa: E402
from test_f4a import SCENES, clip, shot  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402
from w3b_fixture import FL, Studio, rid  # noqa: E402

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402

JS = REPO / "cw" / "web" / "footage.js"

INSTALL = """(() => {
  if (window.__tlOrig) return true;
  window.__tlOrig = api; window.__fetches = [];
  const f = window.fetch;
  window.fetch = (...a) => { window.__fetches.push(((a[1] || {}).method || 'GET') + ' ' + String(a[0])); return f(...a); };
  window.api = async (m, path, body) => {
    const d = await window.__tlOrig(m, path, body);
    const P = window.__tlPatch;
    if (P && m === 'GET' && /\\/production\\/timeline-check$/.test(path) && d.available) {
      Object.assign(d, P.set || {});
      for (const k of P.drop || []) delete d[k];
    }
    return d;
  };
  return true; })()"""

ROWS = "[...document.querySelectorAll('[data-testid=tl-shots] tbody tr')]"


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class TimelineCheckTrace(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S = S = Studio(prefix="cw-tltrace-ui-")
        cls.c, cls.A, cls.B = S.c, S.A, S.B
        cls.br = Browser(width=1600, height=1200)
        cls.ops = []
        real = S.bridge.ns["dispatch"]

        def spy(op, args):
            cls.ops.append(op)
            return real(op, args)
        S.bridge.ns["dispatch"] = spy
        d = S.root / "media" / cls.A
        d.mkdir(parents=True)
        clip(d / "a.mp4", "1920x1080")
        clip(d / "b.mp4", "1920x1080")
        cls.p0 = S.project(cls.A, "No plan (fictional)")
        cls.p = p = S.project(cls.A, "Traced (fictional)")
        b = S.base(cls.A, p)
        cls.c.call("POST", f"{b}/bind", {"create": {"label": "trace", "fps": "25", "width": 1920, "height": 1080}, "request_id": rid()})
        cls.c.call("POST", f"{b}/ops", {"request_id": rid(), "op": "import_assets", "args": {"files": ["a.mp4", "b.mp4"]}})
        assets = {a["file"].split("/")[-1]: a["asset_id"] for a in cls.c.call("GET", f"{b}/media")[1]["assets"]}
        u = f"/api/brands/{cls.A}/projects/{p}/planning/plans"
        pl = cls.c.call("POST", u, {"from": "new"})[1]
        ct = pl["content"]
        ct["script"]["scenes"] = [dict(s, voiceover="", on_screen_text="", visual="", duration_s=None, origin="founder") for s in SCENES]
        ct["shot_list"]["shots"] = [shot("sh_aaaa1"), shot("sh_bbbb1"), shot("sh_cccc1")]  # sh_cccc1 is never linked: untraceable
        assert cls.c.call("PUT", f"{u}/{pl['id']}", {"revision": pl["revision"], "content": ct,
                                                     "deliverables": [{"key": "final_landscape", "target_length_s": 6}]})[0] == 200
        cls.pb = pb = f"/api/brands/{cls.A}/projects/{p}/production"
        for s, f in (("sh_aaaa1", "a.mp4"), ("sh_bbbb1", "b.mp4")):
            assert cls.c.call("POST", f"{pb}/links", {"shot_id": s, "asset_id": assets[f], "src_in": 0, "src_out": 50})[0] == 201
        pv = cls.c.call("GET", f"{pb}/assembly")[1]
        assert cls.c.call("POST", f"{pb}/assembly", {"timeline": "cut-1", "preview_digest": pv["digest"], "request_id": rid()})[0] == 200
        cls.u = f"{pb}/timeline-check"
        cls.br.navigate(new_link(S.tmp / "data"))
        cls.br.wait("document.querySelector('#nav a') && document.body.dataset.workspace")

    @classmethod
    def tearDownClass(cls):
        cls.br.close()
        cls.S.close()

    def setUp(self):
        self.js(INSTALL)
        self.js("window.__tlPatch = null; window.__fetches = []; true")

    def js(self, e):
        return self.br.eval(e)

    def text(self, sel):
        return self.js(f"document.querySelector({json.dumps(sel)})?.textContent ?? null")

    def server(self):
        st, d = self.c.call("GET", self.u)
        self.assertEqual(st, 200)
        return d

    def open(self, hash_, b=None):
        """Render `hash_` and wait for this render's timeline check (old section removed first)."""
        b = b or self.A
        if self.js("document.body.dataset.workspace") != b:
            self.js(f"switchWorkspace({json.dumps(b)}, '#/brands')")
            self.br.wait_route("#/brands")
            self.js(INSTALL)
        self.js("document.querySelectorAll('[data-testid=tl-check]').forEach(x => x.remove()); true")
        if self.js("location.hash") == hash_:
            self.js("route(); true")
        else:
            self.js(f"location.hash = {json.dumps(hash_)}")
            self.br.wait_route(hash_)
        self.br.wait("document.querySelector('[data-testid=tl-check]') && (document.querySelector('[data-testid=tl-shots-block]')"
                     " || document.querySelector('[data-testid=tl-reason]'))")

    def rows(self):
        return json.loads(self.js(f"JSON.stringify({ROWS}.map(r => [r.dataset.shot ?? null, r.dataset.trace, r.dataset.from, r.dataset.matching,"
                                  " r.dataset.result, [...r.cells].map(c => c.textContent)]))"))

    def prov(self):
        return json.loads(self.js("JSON.stringify(Object.assign({}, document.querySelector('[data-testid=tl-provenance]').dataset))"))

    def no_controls(self):
        n = self.js("[...document.querySelectorAll('[data-testid=tl-provenance], [data-testid=tl-shots-block]')]"
                    ".reduce((n, x) => n + x.querySelectorAll('button, a, input, select, textarea, img, video, b, script').length, 0)")
        self.assertEqual(n, 0)

    def legacy(self):
        for t in ("tl-summary", "tl-read-state", "tl-not-compared"):
            self.assertIsNotNone(self.text(f"[data-testid={t}]"), t)
        self.assertIsNotNone(self.js("document.querySelector('[data-testid=tl-read]')"))

    # REAL ENDPOINT -----------------------------------------------------------------------------------------------------------------
    def test_tc1_tc3_production_live_then_trim(self):
        self.open(f"#/production?brand={self.A}&project={self.p}")
        n = len(self.ops)
        self.br.click("[data-testid=tl-read]")
        self.br.wait("document.querySelector('[data-testid=tl-provenance]')?.dataset.read === 'live'")
        self.assertEqual(self.ops[n:], ["snapshot"])  # one founder click, one Resolve read
        d = self.server()
        self.assertEqual({k: self.prov()[k] for k in ("verified", "chosen", "sameAssembly")}, {"verified": "verified", "chosen": "chosen", "sameAssembly": "same"})
        pv = self.text("[data-testid=tl-provenance]")
        self.assertIn(f"plan {d['plan']['number']}, revision {d['plan']['revision']}, {d['plan']['status']}", pv)
        self.assertIn(d["revision"], pv)  # full revision, not truncated
        self.assertIn(d["identity"]["assembly_revision"], pv)
        rows = self.rows()
        self.assertEqual([r[0] for r in rows], [s["shot_id"] for s in d["shots"]])
        self.assertEqual([r[0] for r in rows], ["sh_aaaa1", "sh_bbbb1", "sh_cccc1"])
        a, b_, c = rows
        self.assertEqual(a[1:5], ["found", "assembly", "inferred", "matches"])
        self.assertEqual((a[5][1], a[5][2], a[5][3]), ("2.00 s", "2.00 s", "1"))
        self.assertEqual(c[1:5], ["untraceable", "none", "inferred", "unknown"])
        self.assertEqual((c[5][2], c[5][3]), ("—", "0"))  # measured null is a dash, zero clips is 0
        self.assertIn("cannot be traced", c[5][4])
        self.assertIn("no footage linked", self.text("[data-testid=tl-unknown]"))
        self.legacy()
        self.no_controls()
        # an edit in Resolve's own window, then one more founder read
        FL.gui_trim_end("V1", 0, 10, tl="cut-1")
        self.br.click("[data-testid=tl-read]")
        self.br.wait("document.querySelector('[data-testid=tl-check]')?.dataset.result === 'differences'")
        a = self.rows()[0]
        self.assertEqual((a[0], a[4], a[5][2]), ("sh_aaaa1", "differs", "1.60 s"))
        self.assertIn("1.60 s on the timeline; the plan says 2.00 s", self.text("[data-testid=tl-diffs]"))
        self.assertIsNotNone(self.js("document.querySelector('[data-testid=tl-mark-shorter]')"))
        self.assertEqual([f for f in json.loads(self.js("JSON.stringify(window.__fetches)")) if "timeline-check" in f],
                         [f"POST {self.u}", f"POST {self.u}"])  # no extra request; the read redraws without a reload

    def test_tc2_editing_entry_point_stored_reading(self):
        n = len(self.ops)
        self.open(f"#/editing?brand={self.A}&project={self.p}")
        self.assertEqual(self.ops[n:], [])  # opening reads nothing from Resolve
        d = self.server()
        self.assertEqual(self.prov()["read"], "stored")
        self.assertIn("stored reading", self.text("[data-testid=tl-provenance]"))
        self.assertEqual([r[0] for r in self.rows()], [s["shot_id"] for s in d["shots"]])
        self.assertTrue(all(s["ambiguous"] is False for s in d["shots"]) and d["identity"]["snapshot_verified"] is True)
        self.assertEqual([r[4] for r in self.rows()], [s["result"] for s in d["shots"]])
        self.legacy()
        self.no_controls()

    def test_tc6_tc9_scope_change_redraws(self):
        self.open(f"#/production?brand={self.A}&project={self.p}")
        self.assertTrue(self.rows())
        self.open(f"#/production?brand={self.A}&project={self.p0}")
        self.assertIn("No plan", self.text("[data-testid=tl-reason]"))
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=tl-provenance], [data-testid=tl-shots-block], [data-testid=tl-shots] tr').length"), 0)
        q = self.S.project(self.B, "Other workspace (fictional)")
        self.open(f"#/production?brand={self.B}&project={q}", b=self.B)
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=tl-shots] tr[data-shot]').length"), 0)
        self.open(f"#/production?brand={self.A}&project={self.p}", b=self.A)
        self.assertEqual([r[0] for r in self.rows()], ["sh_aaaa1", "sh_bbbb1", "sh_cccc1"])
        self.assertEqual([f for f in json.loads(self.js("JSON.stringify(window.__fetches)")) if "timeline-check" in f and f.startswith("POST")], [])

    # BROWSER-ONLY FIXTURE (synthetic_state) --------------------------------------------------------------------------------------
    def test_tc4_synthetic_state_unconfirmed_unknown_malformed(self):
        """synthetic_state: fields replaced after one real GET. Not server evidence."""
        rows = [
            {"shot_id": "sh_aaaa1", "subject": "Ambiguous (fictional)", "planned_s": 2, "actual_s": 0, "on_timeline": 2, "expected_from": "assembly",
             "ambiguous": True, "in_plan": True, "trace": "found", "result": "matches"},
            {"shot_id": "sh_bbbb1", "subject": None, "planned_s": None, "actual_s": None, "on_timeline": 0, "expected_from": "link",
             "ambiguous": False, "in_plan": True, "trace": "missing", "result": "differs"},
            {"shot_id": "<b>x</b>", "subject": "<b>bold</b>", "planned_s": -1, "actual_s": "2", "on_timeline": 1.5, "expected_from": "__proto__",
             "ambiguous": "yes", "in_plan": True, "trace": "constructor", "result": "toString"},
            {"shot_id": "sh_dddd1", "subject": {"x": 1}, "planned_s": 3, "actual_s": 3,
             "on_timeline": 1, "expected_from": "link", "ambiguous": False, "in_plan": True, "trace": "found", "result": "matches"},
        ]
        ident = {"timeline_unique_id": {"x": 1}, "snapshot_verified": False, "chosen_timeline": False, "same_timeline_as_assembly": False,
                 "assembly_revision": "not-hex"}
        self.js(f"window.__tlPatch = {{set: {{shots: {json.dumps(rows)}, identity: {json.dumps(ident)}, plan: {{id: 'pl_0000000000000000',"
                " number: 0, status: 'hasOwnProperty', revision: -1}}}}}}; true")
        self.open(f"#/production?brand={self.A}&project={self.p}")
        self.assertEqual({k: v for k, v in self.prov().items() if k in ("verified", "chosen", "sameAssembly")},
                         {"verified": "not_verified", "chosen": "replaced", "sameAssembly": "different"})
        pv = self.text("[data-testid=tl-provenance]")
        self.assertIn("Resolve timeline idunavailable", pv)
        self.assertIn("Assembly revisionunavailable", pv)
        self.assertIn("Planunavailable", pv)  # number 0 is not a valid plan number
        self.assertEqual(self.js("document.querySelector('[data-testid=tl-provenance] tr[data-plan-status]').dataset.planStatus"), "unknown")
        got = self.rows()
        self.assertEqual([r[0] for r in got], ["sh_aaaa1", "sh_bbbb1", None, "sh_dddd1"])
        a, b_, x, d_ = got
        self.assertEqual(a[1:5], ["found", "assembly", "ambiguous", "matches_unconfirmed"])  # ambiguous never a plain match
        self.assertEqual((a[5][2], a[5][7]), ("0.00 s", "matches (unconfirmed)"))  # a real zero stays zero
        self.assertEqual(b_[1:5], ["missing", "link", "inferred", "differs"])
        self.assertEqual((b_[5][0], b_[5][1], b_[5][2], b_[5][3]), ("sh_bbbb1", "—", "—", "0"))  # missing ≠ untraceable; null is a dash
        self.assertEqual(x[1:5], ["unknown", "unknown", "unknown", "unknown"])  # inherited names never match a label
        self.assertEqual(x[5][:4], ["—", "—", "—", "—"])
        self.assertEqual(d_[4], "matches_unconfirmed")  # reading not verified: no confirmed match
        self.assertEqual(d_[5][0], "sh_dddd1")  # an object subject is not printed
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=tl-check] b').length"), 0)
        self.legacy()
        self.no_controls()

    def test_tc5_synthetic_state_zero_and_absent_shots(self):
        """synthetic_state: an empty shot list and a missing one. Not server evidence."""
        self.js("window.__tlPatch = {set: {shots: []}}; true")
        self.open(f"#/production?brand={self.A}&project={self.p}")
        self.assertEqual(self.js("document.querySelector('[data-testid=tl-shots-none]').dataset.why"), "zero")
        self.assertIsNone(self.js("document.querySelector('[data-testid=tl-shots]')"))
        self.js("window.__tlPatch = {drop: ['shots', 'identity']}; true")
        self.open(f"#/production?brand={self.A}&project={self.p}")
        self.assertEqual(self.js("document.querySelector('[data-testid=tl-shots-none]').dataset.why"), "unavailable")
        self.assertEqual(self.prov()["verified"], "unavailable")
        self.legacy()

    # STATIC ------------------------------------------------------------------------------------------------------------------------
    def test_tc8_tc10_static_read_only(self):
        src = JS.read_text()
        part = src[src.index("// CW-PARALLEL-TIMELINE-CHECK-TRACE-01"):]
        for bad in ("setTimeout", "setInterval", "fetch(", "api(", "innerHTML", "href", "onclick", "localStorage", "button"):
            self.assertNotIn(bad, part, bad)
        self.assertEqual(len(re.findall(r"tlProvenance\(d\), tlShots\(d\), read, out", src)), 1)
        self.assertIn('"data-testid": "tl-read", onclick: run(() => api("POST", base, {}))', src)  # read payload unchanged
        self.assertIn('{ digest: x.digest, intended: !x.intended, revision: d.revision }', src)  # mark payload unchanged


if __name__ == "__main__":
    unittest.main()
