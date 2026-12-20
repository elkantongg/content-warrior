"""CW-PARALLEL-TIMELINE-CHECK-TRACE-01/-02 (docs/PARALLEL_TIMELINE_CHECK_TRACE.md TC1–TC15): read-only provenance and shot-by-shot trace
of the timeline check on Production and in the Editing studio, in headless Google Chrome (tests/cdp.py) over the FAKE Resolve.
Fictional plan; synthetic media made by the existing F4-A helper; no model is called.

AUTHORED, NOT RUN (source-only parallel package). Two kinds of case:
- REAL ENDPOINT: values come from GET/POST .../production/timeline-check over stored synthetic records built like
  tests/test_f4a_browser.py (fake Studio, founder-declared links, an assembly, `FL.gui_trim_end` as an edit in Resolve's own window).
- BROWSER-ONLY FIXTURE (labelled `synthetic_state`): the page's `api` is wrapped so the one real GET is made, then selected fields
  are replaced (or dropped) by a fixed synthetic object: ambiguous, unknown, replaced, unverified, malformed and zero-shot states.
  The server cannot produce all of these on demand. It is not evidence about server behaviour. Each synthetic report keeps its own
  result/counts/unknown/discrepancies consistent, and the legacy blocks are asserted to show exactly the supplied values.
TRACE-02 (TC15): opening a page is counted (one GET), the baseline is taken before each click, `open()` never deletes nodes and waits
for the current route's render (state.nav / main.dataset.nav), and the trim journey builds its own fresh project.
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


def plan_project(S, brand, name, timeline, target=4):
    """F4-A browser journey records (tests/test_f4a_browser.py): plan of three shots, two linked, assembled into `timeline`; target 4 s."""
    c = S.c
    p = S.project(brand, name)
    b = S.base(brand, p)
    c.call("POST", f"{b}/bind", {"create": {"label": timeline, "fps": "25", "width": 1920, "height": 1080}, "request_id": rid()})
    c.call("POST", f"{b}/ops", {"request_id": rid(), "op": "import_assets", "args": {"files": ["a.mp4", "b.mp4"]}})
    assets = {a["file"].split("/")[-1]: a["asset_id"] for a in c.call("GET", f"{b}/media")[1]["assets"]}
    u = f"/api/brands/{brand}/projects/{p}/planning/plans"
    pl = c.call("POST", u, {"from": "new"})[1]
    ct = pl["content"]
    ct["script"]["scenes"] = [dict(x, voiceover="", on_screen_text="", visual="", duration_s=None, origin="founder") for x in SCENES]
    ct["shot_list"]["shots"] = [shot("sh_aaaa1"), shot("sh_bbbb1"), shot("sh_cccc1")]  # sh_cccc1 is never linked: untraceable
    assert c.call("PUT", f"{u}/{pl['id']}", {"revision": pl["revision"], "content": ct,
                                             "deliverables": [{"key": "final_landscape", "target_length_s": target}]})[0] == 200
    pb = f"/api/brands/{brand}/projects/{p}/production"
    for sh, f in (("sh_aaaa1", "a.mp4"), ("sh_bbbb1", "b.mp4")):
        assert c.call("POST", f"{pb}/links", {"shot_id": sh, "asset_id": assets[f], "src_in": 0, "src_out": 50})[0] == 201
    pv = c.call("GET", f"{pb}/assembly")[1]
    assert c.call("POST", f"{pb}/assembly", {"timeline": timeline, "preview_digest": pv["digest"], "request_id": rid()})[0] == 200
    return p, f"{pb}/timeline-check"


SHOT = {"subject": "Fictional", "planned_s": 2, "actual_s": 2, "on_timeline": 1, "expected_from": "assembly", "ambiguous": False,
        "in_plan": True, "trace": "found", "result": "matches"}
GOOD_ID = {"binding_id": "synthetic", "timeline": "cut-1", "timeline_unique_id": "tl-uid.0001", "revision": "0" * 64, "snapshot_verified": True,
           "assembly_revision": "a" * 64, "same_timeline_as_assembly": True, "chosen_timeline": True}


def synthetic(shots, identity, **extra):
    """synthetic_state report fields with consistent result/counts/unknown/discrepancies (not server evidence)."""
    diffs = [{"kind": "longer", "shot_id": s["shot_id"], "text": f"Synthetic: {s['shot_id']} differs.", "digest": "f" * 64, "intended": False,
              "uncertain": False, "since": None} for s in shots if s.get("result") == "differs"]
    unk = [{"what": "synthetic", "shot_id": None, "text": "Synthetic unknown (fictional)."}] if any(s.get("result") == "unknown" for s in shots) else []
    d = {"shots": shots, "identity": identity, "discrepancies": diffs, "unknown": unk, "notes": [], "truncated": {},
         "counts": {"open": len(diffs), "intended": 0, "unknown": len(unk)},
         "result": "differences" if diffs else "incomplete" if unk else "matches"}
    d.update(extra)
    return d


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
        cls.p, cls.u = plan_project(S, cls.A, "Stored (fictional)", "cut-stored")  # never trimmed, never read by a test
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

    def server(self, u=None):
        st, d = self.c.call("GET", u or self.u)
        self.assertEqual(st, 200)
        return d

    def calls(self):
        return [f for f in json.loads(self.js("JSON.stringify(window.__fetches)")) if "/production/timeline-check" in f]

    def clear(self):
        self.js("window.__fetches = []; true")

    def open(self, hash_, b=None):
        """Route to `hash_` and wait for THIS route's render (state.nav / main.dataset.nav, cdp.wait_route); nothing is deleted by hand."""
        b = b or self.A
        if self.js("document.body.dataset.workspace") != b:
            self.js(f"switchWorkspace({json.dumps(b)}, '#/brands')")
            self.br.wait_route("#/brands")
            self.js(INSTALL)
        n0 = self.js("state.nav")
        self.clear()
        if self.js("location.hash") == hash_:
            self.js("route(); true")
        else:
            self.js(f"location.hash = {json.dumps(hash_)}")
        h_ = json.dumps(hash_)
        self.br.wait(f"state.nav > {n0} && location.hash === {h_} && state.shownHash === {h_}"
                     " && document.querySelector('main').dataset.nav === String(state.nav)")
        self.br.wait("document.querySelector('main [data-testid=tl-check]')")

    def rows(self):
        return json.loads(self.js(f"JSON.stringify({ROWS}.map(r => [r.dataset.shot ?? null, r.dataset.trace, r.dataset.from, r.dataset.matching,"
                                  " r.dataset.result, [...r.cells].map(c => c.textContent), r.dataset.serverResult]))"))

    def prov(self):
        return json.loads(self.js("JSON.stringify(Object.assign({}, document.querySelector('[data-testid=tl-provenance]').dataset))"))

    def prov_rows(self):
        return dict(json.loads(self.js("JSON.stringify([...document.querySelectorAll('[data-testid=tl-provenance] tbody tr')]"
                                       ".map(r => [r.cells[0].textContent, r.cells[1].textContent]))")))

    def no_controls(self):
        n = self.js("[...document.querySelectorAll('[data-testid=tl-provenance], [data-testid=tl-shots-block]')]"
                    ".reduce((n, x) => n + x.querySelectorAll('button, a, input, select, textarea, img, video, b, script').length, 0)")
        self.assertEqual(n, 0)

    def legacy(self, d):
        """The pre-existing blocks show exactly the supplied report (real or synthetic)."""
        self.assertEqual(self.js("document.querySelector('[data-testid=tl-check]').dataset.result"), d["result"])
        self.assertIsNotNone(self.text("[data-testid=tl-summary]"))
        self.assertIn(f"revision {d['revision'][:10]} · plan {d['plan']['number']} ({d['plan']['status']})", self.text("[data-testid=tl-read-state]"))
        self.assertEqual(json.loads(self.js("JSON.stringify([...document.querySelectorAll('[data-testid=tl-diffs] li')].map(x => x.dataset.kind))")),
                         [x["kind"] for x in d["discrepancies"]])
        self.assertEqual(json.loads(self.js("JSON.stringify([...document.querySelectorAll('[data-testid=tl-unknown] li')].map(x => x.textContent))")),
                         [x["text"] for x in d["unknown"]])
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=tl-notes] li').length"), len(d["notes"]))
        self.assertIsNotNone(self.text("[data-testid=tl-not-compared]"))
        self.assertIsNotNone(self.js("document.querySelector('[data-testid=tl-read]')"))
        for x in d["discrepancies"]:
            if not x.get("uncertain"):
                self.assertIsNotNone(self.js(f"document.querySelector('[data-testid=tl-mark-{x['kind']}]')"))

    def patched(self, fields):
        """synthetic_state: the real GET's report with `fields` replaced (what the page will draw)."""
        d = dict(self.server(), **fields)
        self.js(f"window.__tlPatch = {{set: {json.dumps(fields)}}}; true")
        return d

    # REAL ENDPOINT -----------------------------------------------------------------------------------------------------------------
    def test_tc1_tc3_production_live_then_trim(self):
        """Self-contained: its own fresh project and timeline; one founder click per Resolve read."""
        p, u = plan_project(self.S, self.A, "Trimmed (fictional)", "cut-trim")
        d0 = self.server(u)
        # prerequisites (F4-A journey, 4 s target): nothing differs yet; the never-linked shot is unknown, not missing
        self.assertEqual((d0["result"], d0["counts"]["open"]), ("incomplete", 0))
        self.assertEqual([s["result"] for s in d0["shots"]], ["matches", "matches", "unknown"])
        self.open(f"#/production?brand={self.A}&project={p}")
        self.assertEqual(self.calls(), [f"GET {u}"])  # opening the page: exactly one GET, no Resolve read
        self.legacy(d0)
        self.clear()
        n = len(self.ops)
        self.br.click("[data-testid=tl-read]")
        self.br.wait("document.querySelector('[data-testid=tl-provenance]')?.dataset.read === 'live'")
        self.assertEqual(self.ops[n:], ["snapshot"])
        self.assertEqual(self.calls(), [f"POST {u}"])
        d = self.server(u)
        self.assertEqual({k: self.prov()[k] for k in ("verified", "chosen", "sameAssembly", "identity")},
                         {"verified": "verified", "chosen": "chosen", "sameAssembly": "same", "identity": "established"})
        pr = self.prov_rows()
        self.assertEqual(pr["Plan id"], d["plan"]["id"])
        self.assertRegex(d["plan"]["id"], r"^pl_[0-9a-f]{16}$")
        self.assertEqual(pr["Plan"], f"plan {d['plan']['number']}, revision {d['plan']['revision']}, {d['plan']['status']}")
        self.assertEqual(pr["Timeline revision"], d["revision"])  # full, not truncated
        self.assertEqual(pr["Assembly revision"], d["identity"]["assembly_revision"])
        uid = d["identity"]["timeline_unique_id"]
        self.assertEqual(pr["Resolve timeline id"], uid if isinstance(uid, str) and uid and "/" not in uid and "\\" not in uid else "unavailable")
        rows = self.rows()
        self.assertEqual([r[0] for r in rows], [s["shot_id"] for s in d["shots"]])
        self.assertEqual([r[0] for r in rows], ["sh_aaaa1", "sh_bbbb1", "sh_cccc1"])
        a, _, c = rows
        self.assertEqual(a[1:5] + [a[6]], ["found", "assembly", "inferred", "matches", "matches"])  # verified known match stays a match
        self.assertEqual((a[5][1], a[5][2], a[5][3], a[5][7]), ("2.00 s", "2.00 s", "1", "matches"))
        self.assertEqual(c[1:5], ["untraceable", "none", "inferred", "unknown"])
        self.assertEqual((c[5][2], c[5][3]), ("—", "0"))  # measured null is a dash, zero clips is 0
        self.assertIn("cannot be traced", c[5][4])
        self.legacy(d)
        self.no_controls()
        # an edit in Resolve's own window, then one more founder read: wait for the NEW revision and the changed row
        old = d["revision"]
        FL.gui_trim_end("V1", 0, 10, tl="cut-trim")
        self.clear()
        n = len(self.ops)
        self.br.click("[data-testid=tl-read]")
        self.br.wait(f"(() => {{ const r = [...document.querySelectorAll('[data-testid=tl-provenance] tbody tr')].find(x => x.cells[0].textContent === 'Timeline revision');"
                     f" const s = document.querySelector('[data-testid=tl-shots] tr[data-shot=sh_aaaa1]');"
                     f" return r && /^[0-9a-f]{{64}}$/.test(r.cells[1].textContent) && r.cells[1].textContent !== {json.dumps(old)}"
                     f" && s && s.dataset.serverResult === 'differs'; }})()")
        self.assertEqual(self.ops[n:], ["snapshot"])
        self.assertEqual(self.calls(), [f"POST {u}"])  # no extra request; the read redraws without a reload
        d2 = self.server(u)
        self.assertNotEqual(d2["revision"], old)
        self.assertEqual(self.prov_rows()["Timeline revision"], d2["revision"])
        a = self.rows()[0]
        self.assertEqual((a[0], a[4], a[5][2]), ("sh_aaaa1", "differs", "1.60 s"))
        self.assertIn("1.60 s on the timeline; the plan says 2.00 s", self.text("[data-testid=tl-diffs]"))
        self.legacy(d2)

    def test_tc2_editing_entry_point_stored_reading(self):
        n = len(self.ops)
        self.open(f"#/editing?brand={self.A}&project={self.p}")
        self.assertEqual(self.ops[n:], [])  # opening reads nothing from Resolve
        self.assertEqual(self.calls(), [f"GET {self.u}"])
        d = self.server()
        self.assertEqual(self.prov()["read"], "stored")
        self.assertIn("stored reading", self.text("[data-testid=tl-provenance]"))
        self.assertEqual(self.prov_rows()["Plan id"], d["plan"]["id"])
        self.assertEqual([r[0] for r in self.rows()], [s["shot_id"] for s in d["shots"]])
        self.assertEqual([r[6] for r in self.rows()], [s["result"] for s in d["shots"]])  # server value kept on every row
        self.legacy(d)
        self.no_controls()

    def test_tc6_tc9_scope_change_redraws(self):
        self.open(f"#/production?brand={self.A}&project={self.p}")
        self.assertTrue(self.rows())
        self.open(f"#/production?brand={self.A}&project={self.p0}")  # the route render replaces the old section unaided
        self.assertIn("No plan", self.text("[data-testid=tl-reason]"))
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=tl-check]').length"), 1)
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=tl-provenance], [data-testid=tl-shots-block], [data-testid=tl-shots] tr').length"), 0)
        q = self.S.project(self.B, "Other workspace (fictional)")
        self.open(f"#/production?brand={self.B}&project={q}", b=self.B)
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=tl-shots] tr[data-shot]').length"), 0)
        self.open(f"#/production?brand={self.A}&project={self.p}", b=self.A)
        self.assertEqual([r[0] for r in self.rows()], ["sh_aaaa1", "sh_bbbb1", "sh_cccc1"])
        self.assertEqual(self.calls(), [f"GET {self.u}"])

    # BROWSER-ONLY FIXTURE (synthetic_state) --------------------------------------------------------------------------------------
    def test_tc13_synthetic_state_confirmed_vs_unconfirmed(self):
        """synthetic_state: report-level identity established; per-row facts decide. Not server evidence."""
        shots = [
            dict(SHOT, shot_id="sh_aaaa1"),                                         # verified known match via assembly
            dict(SHOT, shot_id="sh_bbbb1", expected_from="link"),                   # verified known match via link
            dict(SHOT, shot_id="sh_cccc1", trace="untraceable"),                    # inconsistent on purpose
            dict(SHOT, shot_id="sh_dddd1", expected_from=None),                     # no basis
            dict(SHOT, shot_id="not a shot"),                                       # invalid id
            dict(SHOT, shot_id="sh_eeee1", trace="constructor"),                    # inherited name
            dict(SHOT, shot_id="sh_ffff1", ambiguous=True, actual_s=0),             # ambiguous; a real zero
            dict(SHOT, shot_id="sh_gggg1", result="differs"),
            dict(SHOT, shot_id="sh_hhhh1", subject="<b>bold</b> & <i>x</i>", result="unknown", trace="missing"),
        ]
        d = self.patched(synthetic(shots, GOOD_ID))
        self.open(f"#/production?brand={self.A}&project={self.p}")
        self.assertEqual(self.calls(), [f"GET {self.u}"])
        self.assertEqual(self.prov()["identity"], "established")
        got = self.rows()
        self.assertEqual([r[0] for r in got], ["sh_aaaa1", "sh_bbbb1", "sh_cccc1", "sh_dddd1", None, "sh_eeee1", "sh_ffff1", "sh_gggg1", "sh_hhhh1"])
        self.assertEqual([r[4] for r in got], ["matches", "matches"] + ["matches_unconfirmed"] * 5 + ["differs", "unknown"])
        self.assertEqual([r[6] for r in got], ["matches"] * 7 + ["differs", "unknown"])  # canonical server value never reclassified
        self.assertEqual([r[5][7] for r in got[:3]], ["matches", "matches", "matches (unconfirmed)"])
        self.assertEqual((got[3][2], got[5][1], got[6][3], got[6][5][2]), ("none", "unknown", "ambiguous", "0.00 s"))
        self.assertEqual(got[8][5][0], "sh_hhhh1 · <b>bold</b> & <i>x</i>")  # hostile text shown literally
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=tl-check] b, [data-testid=tl-check] i').length"), 0)
        self.assertIn("1 difference to look at.", self.text("[data-testid=tl-summary]"))
        self.legacy(d)
        self.no_controls()

    def test_tc13_tc14_synthetic_state_identity_variants(self):
        """synthetic_state: one assembly-based and one link-based verified row under each identity variant. Not server evidence."""
        shots = [dict(SHOT, shot_id="sh_aaaa1"), dict(SHOT, shot_id="sh_bbbb1", expected_from="link")]
        cases = [  # identity change, expected (assembly row, link row), provenance identity
            ({}, ("matches", "matches"), "established"),
            ({"same_timeline_as_assembly": None}, ("matches_unconfirmed", "matches"), "established"),
            ({"same_timeline_as_assembly": False}, ("matches_unconfirmed", "matches_unconfirmed"), "established"),
            ({"snapshot_verified": False}, ("matches_unconfirmed", "matches_unconfirmed"), "not_established"),
            ({"chosen_timeline": False}, ("matches_unconfirmed", "matches_unconfirmed"), "not_established"),
            ({"snapshot_verified": "true"}, ("matches_unconfirmed", "matches_unconfirmed"), "not_established"),
        ]
        for change, want, ident in cases:
            with self.subTest(change=change):
                d = self.patched(synthetic(shots, dict(GOOD_ID, **change)))
                self.open(f"#/production?brand={self.A}&project={self.p}")
                self.assertEqual(tuple(r[4] for r in self.rows()), want)
                self.assertEqual([r[6] for r in self.rows()], ["matches", "matches"])
                self.assertEqual(self.prov()["identity"], ident)
                self.assertEqual(self.calls(), [f"GET {self.u}"])
                self.legacy(d)

    def test_tc11_tc12_synthetic_state_plan_id_and_timeline_id(self):
        """synthetic_state: valid and malformed plan ids and timeline ids; each plan field independent. Not server evidence."""
        shots = [dict(SHOT, shot_id="sh_aaaa1")]
        for plan, uid, want_id, want_plan, want_uid in (
            ({"id": "pl_0123456789abcdef", "number": 2, "status": "approved", "revision": 3}, "tl-uid.0001",
             "pl_0123456789abcdef", "plan 2, revision 3, approved", "tl-uid.0001"),
            ({"id": "pl_XYZ", "number": 0, "status": "hasOwnProperty", "revision": 3}, "../etc/x",
             "unavailable", "plan unavailable, revision 3, unrecognised status", "unavailable"),
            ({"id": {"x": 1}, "number": 2, "status": "draft", "revision": -1}, {"x": 1},
             "unavailable", "plan 2, revision unavailable, draft", "unavailable"),
            ({"id": "pl_0123456789abcdef0", "number": 1.5, "status": "superseded", "revision": 1}, "a\\b",
             "unavailable", "plan unavailable, revision 1, superseded", "unavailable"),
            ({"id": "pl_0123456789abcdef", "number": 1, "status": "draft", "revision": 1}, "<b>uid",  # literal text, no element
             "pl_0123456789abcdef", "plan 1, revision 1, draft", "<b>uid"),
        ):
            with self.subTest(plan=plan, uid=uid):
                d = self.patched(synthetic(shots, dict(GOOD_ID, timeline_unique_id=uid), plan=plan))
                self.open(f"#/production?brand={self.A}&project={self.p}")
                pr = self.prov_rows()
                self.assertEqual((pr["Plan id"], pr["Plan"], pr["Resolve timeline id"]), (want_id, want_plan, want_uid))
                self.assertEqual(self.js("document.querySelectorAll('[data-testid=tl-check] b').length"), 0)
                self.legacy(d)  # legacy tl-read-state still prints the supplied plan number/status (unchanged by scope)

    def test_tc5_synthetic_state_zero_and_absent_shots(self):
        """synthetic_state: an empty shot list and a missing one. Not server evidence."""
        d = self.patched(synthetic([], GOOD_ID))
        self.open(f"#/production?brand={self.A}&project={self.p}")
        self.assertEqual(self.js("document.querySelector('[data-testid=tl-shots-none]').dataset.why"), "zero")
        self.assertIsNone(self.js("document.querySelector('[data-testid=tl-shots]')"))
        self.legacy(d)
        d = dict(self.server(), **synthetic([], GOOD_ID))
        del d["shots"], d["identity"]
        self.js("window.__tlPatch = {set: " + json.dumps({k: v for k, v in synthetic([], GOOD_ID).items() if k not in ("shots", "identity")})
                + ", drop: ['shots', 'identity']}; true")
        self.open(f"#/production?brand={self.A}&project={self.p}")
        self.assertEqual(self.js("document.querySelector('[data-testid=tl-shots-none]').dataset.why"), "unavailable")
        self.assertEqual((self.prov()["verified"], self.prov()["identity"]), ("unavailable", "not_established"))
        self.legacy(d)

    # STATIC ------------------------------------------------------------------------------------------------------------------------
    def test_tc8_tc10_static_read_only(self):
        src = JS.read_text()
        part = src[src.index("// CW-PARALLEL-TIMELINE-CHECK-TRACE-01"):]
        for bad in ("setTimeout", "setInterval", "fetch(", "api(", "innerHTML", "href", "onclick", "localStorage", "button"):
            self.assertNotIn(bad, part, bad)
        self.assertEqual(len(re.findall(r"tlProvenance\(d\), tlShots\(d\), read, out", src)), 1)
        self.assertIn('"data-testid": "tl-read", onclick: run(() => api("POST", base, {}))', src)  # read payload unchanged
        self.assertIn('{ digest: x.digest, intended: !x.intended, revision: d.revision }', src)  # mark payload unchanged
        self.assertIn("TL_PLAN_ID = /^pl_[0-9a-f]{16}$/", part)
        self.assertIn('"data-server-result": res', part)


if __name__ == "__main__":
    unittest.main()
