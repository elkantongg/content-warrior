"""CW-PARALLEL-PRODUCTION-COVERAGE-TRACE-01/-02 (docs/PARALLEL_PRODUCTION_COVERAGE_TRACE.md PT1–PT12, PC1–PC9): shot coverage filter, exact
reference plan, server totals and read-only footage declaration history on the Production page, in headless Google Chrome
(tests/cdp.py) over the FAKE Resolve. Fictional data; synthetic media; no model is called.

AUTHORED, NOT RUN (source-only parallel package). Two kinds of case:
- REAL ENDPOINT: every value comes from GET /production over stored synthetic records built with the existing W4-B helpers
  (test_w4b.W4bProduction.plan/call/pb) and existing production APIs: founder-declared links to the fake Studio assets, an explicit
  synthetic test withdrawal through POST .../links/{id}/withdraw, and a new approved plan that removes a shot (orphaned link).
- BROWSER-ONLY FIXTURE (labelled `synthetic_state`): the page's `api` is wrapped so the one real production read is made, then
  selected fields are replaced by a fixed synthetic object (withdrawn truncation, malformed rows, unknown coverage, markup in
  strings). The server cannot produce these on demand. It is not evidence about server behaviour.
Evidence-write isolation: this module writes no files under evidence/ (no screenshots) and uses its own temp data dir (Studio).
"""
import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import CHROME, REPO  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402
from w3b_fixture import Studio  # noqa: E402
import test_w4b as W4B  # noqa: E402  helpers only (module import: its test class is not re-collected here)

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402

JS = REPO / "cw" / "web" / "production.js"
COVERAGE = ("covered", "missing", "stale", "unavailable", "out_of_range")

INSTALL = """(() => {
  if (window.__prOrig) return true;
  window.__prOrig = api; window.__fetches = [];
  const f = window.fetch;
  window.fetch = (...a) => { window.__fetches.push(((a[1] || {}).method || 'GET') + ' ' + String(a[0])); return f(...a); };
  window.api = async (m, path, body) => {
    const d = await window.__prOrig(m, path, body);
    const P = window.__prPatch;
    if (P && m === 'GET' && /\\/production$/.test(path)) Object.assign(d, P);
    return d;
  };
  return true; })()"""

ROWS = "[...document.querySelectorAll('[data-testid=prod-shots] tbody tr[data-shot]')]"
VISIBLE = f"{ROWS}.filter(r => !r.hidden).map(r => r.dataset.shot).join()"


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class ProductionTrace(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S = Studio(prefix="cw-prtrace-ui-")
        cls.c = cls.S.c
        cls.br = Browser(width=1600, height=1100)
        cls.A, cls.B = cls.S.A, cls.S.B
        cls.br.navigate(new_link(cls.S.tmp / "data"))
        cls.br.wait("document.querySelector('#nav a') && document.body.dataset.workspace")

    @classmethod
    def tearDownClass(cls):
        cls.br.close()
        cls.S.close()

    call = W4B.W4bProduction.call
    plan = W4B.W4bProduction.plan
    pb = W4B.W4bProduction.pb

    def setUp(self):
        self.js("window.__prPatch = null; true")

    def js(self, expr):
        return self.br.eval(expr)

    def open(self, b, p):
        """Render the Production page for (b, p) and wait for this render's shot section and history."""
        if self.js("document.body.dataset.workspace") != b:
            self.js(f"switchWorkspace({json.dumps(b)}, '#/brands')")
            self.br.wait_route("#/brands")
        self.js(INSTALL)
        h = f"#/production?brand={b}&project={p}"
        nav = self.js("state.nav")
        if self.js("location.hash") == h:
            self.js("route(); true")
        else:
            self.js(f"location.hash = {json.dumps(h)}")
            self.br.wait_route(h)
        self.br.wait(f"state.nav > {nav} && document.querySelector('main').dataset.nav === String(state.nav)"
                     " && document.querySelector('[data-testid=prod-history]')")

    def text(self, tid):
        return self.js(f"(document.querySelector('[data-testid={tid}]') || {{}}).textContent || null")

    def set_filter(self, value=None, search=None):
        if value is not None:
            self.js("(() => { const s = document.querySelector('[data-testid=prod-cov-filter]'); s.value = %s;"
                    " s.dispatchEvent(new Event('change')); return true; })()" % json.dumps(value))
        if search is not None:
            self.js("(() => { const q = document.querySelector('[data-testid=prod-shot-search]'); q.value = %s;"
                    " q.dispatchEvent(new Event('input')); return true; })()" % json.dumps(search))

    def rerendered(self, nav):
        self.br.wait(f"state.nav > {nav} && document.querySelector('main').dataset.nav === String(state.nav)"
                     " && document.querySelector('[data-testid=prod-history]')")

    def patched(self, A, p, patch):
        """BROWSER-ONLY FIXTURE `synthetic_state`: one real production read, then `patch` replaces selected fields."""
        self.js(INSTALL + f"; window.__prPatch = {json.dumps(patch)}; true")
        self.open(A, p)

    def coverage_project(self, brand=None, assets_out=None):
        """W4-B J3 pattern: covered, out_of_range, missing; reference = approved plan 1."""
        A, p, b, assets = self.S.studio(brand or self.A)
        if assets_out is not None:
            assets_out.update(assets)
        pl = self.plan(A, p)
        base = self.pb(A, p)
        self.call("POST", f"{base}/links", {"shot_id": "sh_open01", "asset_id": assets["a"], "src_in": 0, "src_out": 40}, 201)
        self.call("POST", f"{base}/links", {"shot_id": "sh_open02", "asset_id": assets["b"], "src_in": 100, "src_out": 300}, 201)
        st = self.call("GET", base)
        self.assertEqual({s["shot_id"]: s["coverage"] for s in st["shots"]},
                         {"sh_open01": "covered", "sh_open02": "out_of_range", "sh_close1": "missing"})  # prerequisite
        return A, p, pl, st

    # ---------- PT1 PT2 PT3 PT4 PT5 PT6 PT7 PT11 (REAL ENDPOINT)
    def test_pt1_pt7_real_coverage_filter(self):
        A, p, pl, st = self.coverage_project()
        self.open(A, p)
        rp = st["reference_plan"]
        ref = self.text("prod-ref-plan")
        for part in (f"Reference plan {rp['number']}", f"id {rp['id']}", f"revision {rp['revision']}", "approved",
                     "latest approved plan is the reference", st["reference_note"]):
            self.assertIn(part, ref)
        self.assertIsNone(self.text("prod-ref-none"))
        detail = self.text("prod-totals-detail")
        t = st["coverage_totals"]
        self.assertIn(f"all {t['shots']} reference-plan shots", detail)
        labels = self.js("JSON.stringify(COVER_TEXT)")
        for k in COVERAGE:
            self.assertIn(f"{json.loads(labels)[k]} {t[k]}", detail)
        order = [s["shot_id"] for s in st["shots"]]
        self.assertEqual(self.js(f"{ROWS}.map(r => r.dataset.shot).join()"), ",".join(order))
        self.assertEqual(self.text("prod-shot-count"), "Showing 3 of 3 returned shots")
        opts = self.js("[...document.querySelectorAll('[data-testid=prod-cov-filter] option')].map(o => o.value).join()")
        self.assertEqual(opts, ",attention," + ",".join(COVERAGE))
        # unsaved draft values and row identity survive filtering (PT7)
        self.js("window.__row = document.querySelector(\"tr[data-shot='sh_close1']\");"
                "document.querySelector('[data-testid=link-in-sh_close1]').value = '7';"
                "document.querySelector('[data-testid=link-out-sh_close1]').value = '33'; window.__fetches.length = 0; true")
        totals_before = self.text("prod-totals") + self.text("prod-totals-detail")
        self.set_filter("attention")
        self.assertEqual(self.js(VISIBLE), ",".join(s for s in order if s != "sh_open01"))
        self.assertEqual(self.text("prod-shot-count"), "Showing 2 of 3 returned shots")
        self.set_filter("out_of_range")
        self.assertEqual(self.js(VISIBLE), "sh_open02")
        self.set_filter("unavailable")
        self.assertEqual(self.js(VISIBLE), "")
        self.assertFalse(self.js("document.querySelector('[data-testid=prod-shot-nomatch]').hidden"))
        self.assertIsNotNone(self.js("document.querySelector('[data-testid=prod-shots] tbody')"))
        self.set_filter("", "  KILN ")  # subject "Kiln door (fictional)"
        self.assertEqual(self.js(VISIBLE), "sh_open01")
        self.set_filter("missing", "sc_open")  # scene id is not searched; scene title "Opening (fictional)" is
        self.assertEqual(self.js(VISIBLE), "")
        self.set_filter("missing", "close")
        self.assertEqual(self.js(VISIBLE), "sh_close1")
        self.assertEqual(self.text("prod-totals") + self.text("prod-totals-detail"), totals_before)  # never recomputed
        self.js("document.querySelector('[data-testid=prod-shot-reset]').click(); true")
        self.assertEqual(self.js(VISIBLE), ",".join(order))
        self.assertTrue(self.js("document.querySelector('[data-testid=prod-shot-nomatch]').hidden"))
        self.assertEqual(self.js("[document.querySelector('[data-testid=prod-cov-filter]').value,"
                                 " document.querySelector('[data-testid=prod-shot-search]').value].join('|')"), "|")
        self.assertTrue(self.js("window.__row === document.querySelector(\"tr[data-shot='sh_close1']\")"))
        self.assertEqual(self.js("document.querySelector('[data-testid=link-in-sh_close1]').value + ','"
                                 " + document.querySelector('[data-testid=link-out-sh_close1]').value"), "7,33")
        self.assertEqual(self.js("window.__fetches.length"), 0)  # PT11: no request, no submit
        self.assertEqual(self.call("GET", self.pb(A, p))["shots"], st["shots"])  # nothing written
        # PT8: a re-render starts unfiltered
        self.set_filter("missing")
        self.open(A, p)
        self.assertEqual(self.js("document.querySelector('[data-testid=prod-cov-filter]').value"), "")
        self.assertEqual(self.js(VISIBLE), ",".join(order))

    # ---------- PT9 PT10 (REAL ENDPOINT): withdrawn and orphaned declarations
    def test_pt9_real_declaration_history(self):
        A, p, b, assets = self.S.studio(self.A)
        pl = self.plan(A, p)
        base = self.pb(A, p)
        keep = self.call("POST", f"{base}/links", {"shot_id": "sh_open01", "asset_id": assets["a"], "src_in": 0, "src_out": 40}, 201)
        gone = self.call("POST", f"{base}/links", {"shot_id": "sh_close1", "asset_id": assets["b"], "src_in": 2, "src_out": 20}, 201)
        keep_id, gone_id = keep["id"], gone["id"]
        self.call("POST", f"{base}/links/{gone_id}/withdraw", {"reason": "synthetic test withdrawal (fictional)"})
        self.plan(A, p, shots=[s for s in W4B.SHOTS if s["id"] != "sh_open01"], src=pl["id"], footage=())  # removes a shot
        st = self.call("GET", base)
        self.assertEqual(st["reference_plan"]["number"], 2)  # prerequisites from the real endpoint
        self.assertEqual([x["id"] for x in st["orphaned_links"]], [keep_id])
        self.assertEqual([x["id"] for x in st["withdrawn_links"]], [gone_id])
        self.assertNotIn("withdrawn_links", st["truncated"])
        self.assertNotIn("sh_open01", [s["shot_id"] for s in st["shots"]])
        self.open(A, p)
        o = self.js("[...document.querySelectorAll('[data-testid=prod-orphaned] li')].map(li => [li.dataset.link, li.textContent])")
        self.assertEqual([x[0] for x in o], [keep_id])
        for part in ("Shot sh_open01", f"link {keep_id}", f"asset {assets['a']}", "frames 0–40", f"declared against plan {pl['id']}"):
            self.assertIn(part, o[0][1])
        self.assertIn("1 returned", self.text("prod-orphaned-count"))
        self.assertIn("not claimed to be complete", self.text("prod-orphaned-count"))
        w = self.js("[...document.querySelectorAll('[data-testid=prod-withdrawn] li')].map(li => [li.dataset.link, li.textContent])")
        self.assertEqual([x[0] for x in w], [gone_id])
        for part in ("Shot sh_close1", f"asset {assets['b']}", "frames 2–20", "reason: synthetic test withdrawal (fictional)"):
            self.assertIn(part, w[0][1])
        self.assertIn("Showing 1 of 1 withdrawn links", self.text("prod-withdrawn-count"))
        hist = self.text("prod-history")
        for f in st["footage"]:  # no filenames or paths from Resolve import metadata
            if f.get("file"):
                self.assertNotIn(f["file"], hist)
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=prod-history] :is(a,button,input,select,form,textarea,img,video)').length"), 0)
        # existing controls are unchanged: the remaining shots keep their link forms
        self.assertIsNotNone(self.js("document.querySelector('[data-testid=link-save-sh_close1]')"))

    # ---------- PT1 PT6 PT9 (REAL ENDPOINT): no plan, draft-only reference, approved reference with a newer draft
    def test_pt1_reference_variants(self):
        A = self.A
        p0 = self.S.project(A, name="No plan film (fictional)")
        self.open(A, p0)
        st0 = self.call("GET", self.pb(A, p0))
        self.assertIsNone(st0["reference_plan"])
        self.assertIn(st0["reference_note"], self.text("prod-ref-none"))
        self.assertIsNone(self.text("prod-ref-plan"))
        self.assertIsNone(self.js("document.querySelector('[data-testid=prod-shot-filter]')"))  # existing empty text only
        self.assertIn("No shot list yet", self.text("prod-shots"))
        self.assertEqual(self.text("prod-orphaned-empty"), "No active links outside the reference plan were returned.")
        self.assertEqual(self.text("prod-withdrawn-empty"), "No withdrawn links were returned.")
        self.assertIn("Showing 0 of 0", self.text("prod-withdrawn-count"))
        # draft only
        p1 = self.S.project(A, name="Draft film (fictional)")
        pbase = f"/api/brands/{A}/projects/{p1}/planning/plans"
        d1 = self.call("POST", pbase, {"from": "new"}, 201)
        st1 = self.call("GET", self.pb(A, p1))
        self.assertEqual((st1["reference_plan"]["id"], st1["reference_plan"]["status"]), (d1["id"], "draft"))
        self.open(A, p1)
        ref = self.text("prod-ref-plan")
        self.assertIn(f"id {d1['id']}", ref)
        self.assertIn("no approved plan exists, so the latest draft is the reference", ref)
        # approved plan 1 stays the reference when a newer draft exists
        A2, p2, b2, _ = self.S.studio(A)
        pl = self.plan(A2, p2)
        newer = self.call("POST", f"/api/brands/{A2}/projects/{p2}/planning/plans", {"from": pl["id"]}, 201)
        st2 = self.call("GET", self.pb(A2, p2))
        self.assertEqual(st2["reference_plan"]["id"], pl["id"])
        self.assertNotEqual(newer["id"], pl["id"])
        self.open(A2, p2)
        ref = self.text("prod-ref-plan")
        self.assertIn(f"id {pl['id']}", ref)
        self.assertNotIn(newer["id"], ref)
        self.assertIn("a newer draft, if any, is not used", ref)

    # ---------- PT3 PT9 PT10 PT12 (BROWSER-ONLY FIXTURE `synthetic_state`)
    def test_pt9_pt12_synthetic_state(self):
        A, p, pl, st = self.coverage_project()
        shots = [dict(s) for s in st["shots"]]
        shots[2] = dict(shots[2], coverage="weird_state", subject="<b>Bold</b> subject (fictional)")
        withdrawn = [{"id": "fl_%016x" % i, "shot_id": "sh_syn%02d" % i, "asset_id": "ea%012x" % i, "src_in": 0, "src_out": 9,
                      "created_at": "2026-12-01T10:00:00Z", "withdrawn_at": "2026-12-02T10:00:00Z", "withdraw_reason": None}
                     for i in range(3)]
        withdrawn[0]["withdraw_reason"] = "<img src=x onerror=window.__pwned=1> (fictional)"  # valid literal string: shown as text
        withdrawn[1]["withdraw_reason"] = 42  # PC4: not a string, not shown
        withdrawn.append("not a record")
        orphans = [{"id": "fl_%016x" % 99, "plan_id": None, "shot_id": "<script>x</script>", "asset_id": 5, "src_in": "a",
                    "src_out": None, "created_at": "not-a-date"},
                   {"id": 7, "plan_id": "pl_../../etc", "shot_id": "sh_ok01", "asset_id": "../x/y.mov", "src_in": -1, "src_out": 2.5,
                    "created_at": "2026-13-45T99:99:00Z"}]
        patch = {"shots": shots, "orphaned_links": orphans, "withdrawn_links": withdrawn,
                 "truncated": {"withdrawn_links": 137, "renders": 140}}
        self.js(INSTALL + f"; window.__prPatch = {json.dumps(patch)}; true")
        self.open(A, p)
        self.assertEqual(self.js(f"{ROWS}.length"), 3)
        self.set_filter("attention")
        self.assertIn(shots[2]["shot_id"], self.js(VISIBLE))  # unknown coverage: under "needs attention"
        for k in COVERAGE:
            self.set_filter(k)
            self.assertNotIn(shots[2]["shot_id"], self.js(VISIBLE).split(","))  # never classified as a known state
        self.set_filter("", "bold")
        self.assertEqual(self.js(VISIBLE), shots[2]["shot_id"])
        self.assertIn("Showing 4 of 137 withdrawn links", self.text("prod-withdrawn-count"))
        self.assertIn("The rest are not shown.", self.text("prod-withdrawn-count"))
        self.assertIn("withdrawn_links (137 in total)", self.text("prod-truncated"))  # PT10 notice unchanged
        self.set_filter("unavailable")
        self.assertIsNotNone(self.text("prod-truncated"))
        wl = self.js("[...document.querySelectorAll('[data-testid=prod-withdrawn] li')].map(li => li.textContent)")
        self.assertEqual(len(wl), 4)
        self.assertIn("reason: <img src=x onerror=window.__pwned=1> (fictional)", wl[0])
        self.assertNotIn("reason", wl[1])
        self.assertNotIn("reason", wl[2])
        self.assertIn("Shot sh_syn01 · link fl_%016x · asset ea%012x · frames 0–9" % (1, 1), wl[1])  # valid fields kept
        self.assertIn("Shot — · link — · asset — · frames —–— · declared — · withdrawn —", wl[3])
        ol = self.js("[...document.querySelectorAll('[data-testid=prod-orphaned] li')].map(li => [li.dataset.link || null, li.textContent])")
        self.assertEqual([x[0] for x in ol], ["fl_%016x" % 99, None])  # PC1: invalid id gets no data-link
        self.assertIn("Shot — · link fl_%016x · asset — · frames —–— · declared — · declared against plan —" % 99, ol[0][1])
        self.assertIn("Shot sh_ok01 · link — · asset — · frames —–— · declared — · declared against plan —", ol[1][1])
        hist = self.text("prod-history")
        for bad in ("<script>", "../", "y.mov", "Invalid Date", "2.5", "-1", "42", "frames a"):
            self.assertNotIn(bad, hist, bad)
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=prod-history] img, [data-testid=prod-history] script,"
                                 " [data-testid=prod-shots] b').length"), 0)
        self.assertIsNone(self.js("window.__pwned || null"))
        self.js("window.__prPatch = null; true")

    # ---------- PC5 (BROWSER-ONLY FIXTURE `synthetic_state`): malformed vs valid withdrawn totals
    def test_pc5_withdrawn_total(self):
        A, p, pl, st = self.coverage_project()
        wd = [{"id": "fl_%016x" % i, "shot_id": "sh_syn%02d" % i, "asset_id": "ea%012x" % i, "src_in": 0, "src_out": 9,
               "created_at": "2026-12-01T10:00:00Z", "withdrawn_at": "2026-12-02T10:00:00Z", "withdraw_reason": "synthetic (fictional)"}
              for i in range(4)]
        for raw in (-1, 2, 3.5, "137", None, True):
            self.patched(A, p, {"withdrawn_links": wd, "truncated": {"withdrawn_links": raw}})
            c = self.text("prod-withdrawn-count")
            self.assertEqual(c, "Showing 4 returned withdrawn links; the total is unavailable.", repr(raw))
            self.assertEqual(self.js("document.querySelectorAll('[data-testid=prod-withdrawn] li').length"), 4)
        for raw, want in ((4, "Showing 4 of 4 withdrawn links"), (9, "Showing 4 of 9 withdrawn links")):
            self.patched(A, p, {"withdrawn_links": wd, "truncated": {"withdrawn_links": raw}})
            c = self.text("prod-withdrawn-count")
            self.assertIn(want, c)
            self.assertEqual("The rest are not shown." in c, raw > 4)
            self.assertIsNotNone(self.text("prod-truncated"))  # PT10 notice unchanged
        self.patched(A, p, {"withdrawn_links": wd, "truncated": {}})
        self.assertIn("Showing 4 of 4 withdrawn links", self.text("prod-withdrawn-count"))
        self.js("window.__prPatch = null; true")

    # ---------- PC6 (BROWSER-ONLY FIXTURE `synthetic_state`): unknown, inherited-name and non-string coverage
    def test_pc6_unknown_coverage(self):
        A, p, pl, st = self.coverage_project()
        odd = ["weird_state", "constructor", "toString", "__proto__", "hasOwnProperty", 7, {"x": 1}, None, ""]
        extra = [dict(st["shots"][2], shot_id="sh_unk%02d" % i, coverage=v, link=None) for i, v in enumerate(odd)]
        self.patched(A, p, {"shots": st["shots"] + extra})
        unk = [x["shot_id"] for x in extra]
        cells = self.js("%s.map(r => [r.dataset.shot, r.dataset.coverage, r.querySelector('td .tag').className,"
                        " r.querySelector('td .tag').textContent])" % ROWS)
        by = {c[0]: c[1:] for c in cells}
        for sid in unk:
            self.assertEqual(by[sid], ["unrecognised", "tag", "Unrecognised coverage state"], sid)
        labels = json.loads(self.js("JSON.stringify(COVER_TEXT)"))
        for s in st["shots"]:  # known rows keep label, class and data-coverage
            self.assertEqual(by[s["shot_id"]], [s["coverage"], f"tag cov-{s['coverage']}", labels[s["coverage"]]])
        self.assertEqual(self.js(f"{ROWS}.map(r => r.dataset.shot).join()"), ",".join([s["shot_id"] for s in st["shots"]] + unk))
        self.js("window.__fetches.length = 0; true")
        self.set_filter("attention")
        self.assertEqual(self.js(VISIBLE).split(","), [s["shot_id"] for s in st["shots"] if s["coverage"] != "covered"] + unk)
        for k in COVERAGE:
            self.set_filter(k)
            self.assertEqual(self.js(VISIBLE).split(",") if self.js(VISIBLE) else [],
                             [s["shot_id"] for s in st["shots"] if s["coverage"] == k], k)
        self.set_filter("", "")
        self.assertEqual(self.text("prod-shot-count"), f"Showing {3 + len(odd)} of {3 + len(odd)} returned shots")
        self.assertEqual(self.js("window.__fetches.length"), 0)
        self.js("window.__prPatch = null; true")

    # ---------- PC7 (BROWSER-ONLY FIXTURE `synthetic_state`): search uses returned strings only
    def test_pc7_search_strings_only(self):
        A, p, pl, st = self.coverage_project()
        shots = [dict(s) for s in st["shots"]]
        shots[0]["subject"], shots[1]["subject"], shots[1]["scene"] = 12345, None, {"t": "12345"}
        shots[2]["subject"] = "Take 12345 (fictional)"
        self.patched(A, p, {"shots": shots})
        self.set_filter("", "12345")
        self.assertEqual(self.js(VISIBLE), shots[2]["shot_id"])  # number subject not coerced into the haystack
        self.js("window.__prPatch = null; true")

    # ---------- PC8 PC9 (REAL ENDPOINT + labelled synthetic `unavailable`): all five states, values, scope reset
    def test_pc9_states_values_scope(self):
        assets = {}
        A, p, pl, st = self.coverage_project(assets_out=assets)
        order = [s["shot_id"] for s in st["shots"]]
        self.open(A, p)
        # asset selection, in/out and row identity survive hide/show (PT7/PC8)
        self.js("window.__row = document.querySelector(\"tr[data-shot='sh_close1']\");"
                "const a = document.querySelector('[data-testid=link-asset-sh_close1]'); a.value = %s;"
                "document.querySelector('[data-testid=link-in-sh_close1]').value = '3';"
                "document.querySelector('[data-testid=link-out-sh_close1]').value = '21'; window.__fetches.length = 0; true"
                % json.dumps(assets["b"]))
        self.set_filter("covered")
        self.assertEqual(self.js(VISIBLE), "sh_open01")
        self.set_filter("", "kiln")
        self.js("document.querySelector('[data-testid=prod-shot-reset]').click(); true")
        self.assertEqual(self.js(VISIBLE), ",".join(order))
        self.assertTrue(self.js("window.__row === document.querySelector(\"tr[data-shot='sh_close1']\")"))
        self.assertEqual(self.js("['asset','in','out'].map(k => document.querySelector(`[data-testid=link-${k}-sh_close1]`).value).join()"),
                         f"{assets['b']},3,21")
        self.assertEqual(self.js("window.__fetches.length"), 0)
        # real J3 stale: the shot changes in a new approved plan
        changed = [dict(s, subject="Kiln door, closer (fictional)") if s["id"] == "sh_open01" else s for s in W4B.SHOTS]
        pl2 = self.plan(A, p, shots=changed, src=pl["id"])
        st2 = self.call("GET", self.pb(A, p))
        self.assertEqual({s["shot_id"]: s["coverage"] for s in st2["shots"]},
                         {"sh_open01": "stale", "sh_open02": "out_of_range", "sh_close1": "missing"})  # prerequisite
        self.open(A, p)
        self.assertEqual(self.js("document.querySelector('[data-testid=prod-ref-plan]').dataset.plan"), pl2["id"])
        o2 = [s["shot_id"] for s in st2["shots"]]
        for k, want in (("stale", ["sh_open01"]), ("out_of_range", ["sh_open02"]), ("missing", ["sh_close1"]), ("covered", [])):
            self.set_filter(k)
            self.assertEqual(self.js(VISIBLE).split(",") if self.js(VISIBLE) else [], want, k)
        self.set_filter("attention")
        self.assertEqual(self.js(VISIBLE), ",".join(o2))
        t2 = st2["coverage_totals"]
        self.assertIn(f"Re-confirm (shot changed) {t2['stale']}", self.text("prod-totals-detail"))
        # labelled synthetic `unavailable` (the server produces it only without a CW import record); totals kept consistent
        shots = [dict(s, coverage="unavailable") if s["shot_id"] == "sh_open02" else dict(s) for s in st2["shots"]]
        tot = {k: sum(s["coverage"] == k for s in shots) for k in COVERAGE}
        tot["shots"] = len(shots)
        self.patched(A, p, {"shots": shots, "coverage_totals": tot})
        self.set_filter("unavailable")
        self.assertEqual(self.js(VISIBLE), "sh_open02")
        self.assertIn("Not in Resolve project 1", self.text("prod-totals-detail"))
        self.assertIn("Range past clip end 0", self.text("prod-totals-detail"))
        self.js("window.__prPatch = null; true")
        # project switch: filter resets, only the new project's plan and rows
        A3, p3, pl3, st3 = self.coverage_project()
        self.assertEqual(A3, A)
        self.open(A, p)
        self.set_filter("missing", "close")
        nav = self.js("state.nav")
        self.js("(() => { const s = document.getElementById('prod-project'); s.value = %s; s.dispatchEvent(new Event('change')); return true; })()"
                % json.dumps(p3))
        self.rerendered(nav)
        self.assertIn(f"project={p3}", self.js("location.hash"))
        self.assertEqual(self.js("document.querySelector('[data-testid=prod-ref-plan]').dataset.plan"), pl3["id"])
        self.assertEqual(self.js("[document.querySelector('[data-testid=prod-cov-filter]').value,"
                                 " document.querySelector('[data-testid=prod-shot-search]').value].join('|')"), "|")
        self.assertEqual(self.js(VISIBLE), ",".join(s["shot_id"] for s in st3["shots"]))
        self.assertEqual(self.js(f"{ROWS}.length"), len(st3["shots"]))
        # workspace switch: filter resets, only workspace B's plan and rows
        self.set_filter("covered")
        B, pB, plB, stB = self.coverage_project(brand=self.B)
        self.assertNotEqual(B, A)
        self.open(B, pB)
        self.assertEqual(self.js("document.body.dataset.workspace"), B)
        self.assertEqual(self.js("document.querySelector('[data-testid=prod-ref-plan]').dataset.plan"), plB["id"])
        self.assertNotIn(pl3["id"], self.text("prod-ref-plan"))
        self.assertEqual(self.js("document.querySelector('[data-testid=prod-cov-filter]').value"), "")
        self.assertEqual(self.js(VISIBLE), ",".join(s["shot_id"] for s in stB["shots"]))

    # ---------- PT7 PT11 PT12 static source guards
    def test_static_guards(self):
        js = JS.read_text()
        body = js.split("async function productionPage", 1)[1].split("const show = async", 1)[0]
        self.assertEqual(len(re.findall(r'api\("GET"', body)), 1)  # W4-B guard: one production read per render
        new = js.split("CW-PARALLEL-PRODUCTION-COVERAGE-TRACE-01", 1)[1]
        for bad in ("api(", "fetch(", "setTimeout", "setInterval", "requestAnimationFrame", "localStorage", "sessionStorage",
                    "innerHTML", "outerHTML", "insertAdjacentHTML", "location.hash", "route(", "submit", "href"):
            self.assertNotIn(bad, new, bad)
        hist = new.split("function prodHistory", 1)[1]
        for bad in ('"button"', '"a"', '"input"', '"select"', '"form"', "onclick", "file"):
            self.assertNotIn(bad, hist, bad)
        flt = new.split("function prodShotFilter", 1)[1].split("function prodHistory", 1)[0]
        self.assertIn('type: "button"', flt)
        self.assertNotIn("replaceChildren", flt)
        self.assertNotIn(".remove(", flt)
        self.assertIn("r.tr.hidden", flt)
        for bad in ("COVER_TEXT[s.coverage]", "cov-${s.coverage}", "prodTxt", "String(v) :"):  # PC6/PC7
            self.assertNotIn(bad, js, bad)
        self.assertIn('typeof v === "string" && COVER_ORDER.includes(v)', js)
        for tid in ("data-shot", "data-coverage", "link-asset-", "link-in-", "link-out-", "link-save-", "shot-boards-", "prod-totals",
                    "prod-truncated", "prod-preview-btn", "prod-assemble"):
            self.assertIn(tid, js, tid)


if __name__ == "__main__":
    unittest.main()
