"""CW-PARALLEL-OVERVIEW-DECISION-TRIAGE-01 (docs/PARALLEL_OVERVIEW_DECISION_TRIAGE.md OT1–OT12): decision and blocker triage on the
read-only Project overview, in headless Google Chrome (tests/cdp.py) over the FAKE Resolve. Fictional data; no model is called.

AUTHORED, NOT RUN (source-only parallel package). Two kinds of case:
- REAL ENDPOINT: every row comes from GET /overview over stored synthetic records (W4-B P10b footage sentinel, a real editing proposal).
- BROWSER-ONLY FIXTURE (labelled `synthetic_state`): the page's `api` is wrapped so the one real overview read is made, then its `state`
  (and `truncated`) is replaced by a fixed synthetic object. This exercises unknown kinds, escaping and empty/only-sentinel lists that the
  server cannot produce on demand. It is not evidence about server behaviour.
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

JS = REPO / "cw" / "web" / "overview.js"

# Browser-only fixture state (synthetic; see module docstring).
SYN_PENDING = [
    {"kind": "plan_draft", "label": "Approve plan 2 when it is ready (fictional)", "ref": {"kind": "plan", "id": "pl_syn01"}},
    {"kind": "edit_proposal", "label": "Review editing proposal ep_syn1 <b>bold</b> (fictional)", "ref": {"kind": "edit_proposal", "id": "ep_syn1"}},
    {"kind": "mystery_kind", "label": "Unknown decision (fictional)", "ref": None},
    {"kind": "edit_proposal", "label": "7 more editing proposals wait for you (not shown here)", "ref": {"kind": "edit_proposal"}, "truncated": True},
]
SYN_MISSING = [
    {"label": "Footage for shot sh_syn1 (Kiln door): no linked footage", "for": "Footage capture", "ref": {"kind": "production", "id": "sh_syn1"}},
    {"label": "Script text (fictional)", "for": "Edit the opening <img src=x onerror=window.__pwned=1>", "ref": {"kind": "task", "id": "tk_syn1"}},
    {"label": "Blocker without a reference (fictional)", "for": "Somewhere", "ref": {}},
    {"label": "5 more shots without current footage (not shown)", "for": "Footage capture", "ref": {"kind": "production"}, "truncated": True},
]
SYN_ITEMS = [
    {"key": "brief", "label": "Brief", "states": ["available"], "detail": "version 2", "record": {"kind": "brief", "version": 2}, "holder": None},
    {"key": "script", "label": "Script", "states": ["available", "locked", "delegated"], "detail": "", "record": {"kind": "task"}, "holder": None},
    {"key": "proposals", "label": "AI proposals", "states": [], "detail": "", "record": None, "holder": None},
    {"key": "plan", "label": "Plan", "states": ["proposed"], "detail": "", "record": {"kind": "plan", "id": "pl_syn01"}, "holder": None},
    {"key": "odd", "label": "Odd item", "states": ["weird_state"], "detail": "", "record": {"kind": "nonexistent", "id": "z"}, "holder": None},
]
SYN_TRUNC = {"conversations": {"total": 51, "shown": 50}, "state": ["7 more editing proposals wait for you (not shown here)"]}

INSTALL = """(() => {
  if (window.__ovOrig) return true;
  window.__ovOrig = api; window.__fetches = [];
  const f = window.fetch;
  window.fetch = (...a) => { window.__fetches.push(((a[1] || {}).method || 'GET') + ' ' + String(a[0])); return f(...a); };
  window.api = async (m, path, body) => {
    const d = await window.__ovOrig(m, path, body);
    const P = window.__ovPatch;
    if (P && m === 'GET' && /\\/overview$/.test(path)) { Object.assign(d.state, P.state); if (P.truncated) d.truncated = P.truncated; }
    return d;
  };
  return true; })()"""


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class OverviewTriage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S = Studio(prefix="cw-ovtri-ui-")
        cls.c = cls.S.c
        cls.br = Browser(width=1600, height=1100)
        cls.A, cls.B = cls.S.A, cls.S.B
        cls.p1 = cls.S.project(cls.A, name="Triage film (fictional)")
        cls.p2 = cls.S.project(cls.A, name="Second film (fictional)")
        cls.pB = cls.S.project(cls.B, name="Northbound film (fictional)")
        cls.br.navigate(new_link(cls.S.tmp / "data"))
        cls.br.wait("document.querySelector('#nav a') && document.body.dataset.workspace")

    @classmethod
    def tearDownClass(cls):
        cls.br.close()
        cls.S.close()

    # helpers (call/plan/pb borrowed from W4-B so plans are built exactly as there)
    call = W4B.W4bProduction.call
    plan = W4B.W4bProduction.plan
    pb = W4B.W4bProduction.pb

    def js(self, expr):
        return self.br.eval(expr)

    def ws(self, b):
        if self.js("document.body.dataset.workspace") != b:
            self.js(f"switchWorkspace({json.dumps(b)}, '#/brands')")
            self.br.wait_route("#/brands")

    def open(self, b, p):
        self.ws(b)
        self.js("location.hash = '#/brands'")
        self.br.wait_route("#/brands")
        h = f"#/overview?brand={b}&project={p}"
        self.js(f"location.hash = {json.dumps(h)}")
        self.br.wait_route(h)
        self.br.wait("document.querySelector('[data-testid=ov-triage]') && document.querySelector('[data-testid=ov-decision-count]').textContent")
        self.assertEqual(self.js("document.querySelector('#overview-project').value"), p)

    def patch(self, state, truncated=None):
        self.assertTrue(self.js(INSTALL))
        self.js(f"window.__ovPatch = {json.dumps({'state': state, 'truncated': truncated})}")

    def unpatch(self):
        self.js("window.__ovPatch = null")

    def set_search(self, q):
        self.js(f"(() => {{ const e = document.querySelector('[data-testid=ov-triage-search]'); e.value = {json.dumps(q)};"
                " e.dispatchEvent(new Event('input', {bubbles: true})); }})()")

    def set_select(self, testid, value):
        self.js(f"(() => {{ const e = document.querySelector('[data-testid={testid}]'); e.value = {json.dumps(value)};"
                " e.dispatchEvent(new Event('change', {bubbles: true})); }})()")

    def rows(self, box):
        return self.js(f"""[...document.querySelectorAll('[data-testid={box}] li')].map(li => ({{
          label: (li.querySelector('a, span') || li).textContent, hidden: li.hidden, sentinel: li.dataset.truncated === '1',
          pending: li.dataset.pending || null, href: (li.querySelector('a') || {{getAttribute: () => null}}).getAttribute('href')}}))""")

    def visible_labels(self, box):
        return [r["label"] for r in self.rows(box) if not r["hidden"]]

    def text(self, testid):
        return self.js(f"(document.querySelector('[data-testid={testid}]') || {{}}).textContent || null")

    def shown(self, testid):
        return self.js(f"(() => {{ const e = document.querySelector('[data-testid={testid}]'); return !!e && !e.hidden; }})()")

    def options(self, testid):
        return self.js(f"[...document.querySelectorAll('[data-testid={testid}] option')].map(o => [o.value, o.textContent])")

    # ---------- OT1/OT2/OT5/OT7/OT12: synthetic_state initial render
    def test_ot1_ot2_ot5_initial_full_lists_categories_escaping(self):
        self.patch({"pending": SYN_PENDING, "missing": SYN_MISSING, "items": SYN_ITEMS}, SYN_TRUNC)
        self.open(self.A, self.p1)
        dec, blk = self.rows("ov-decisions"), self.rows("ov-blockers")
        self.assertEqual([r["label"] for r in dec], [x["label"] for x in SYN_PENDING])  # server order, every row
        self.assertEqual([r["label"] for r in blk], [x["label"] for x in SYN_MISSING])
        self.assertFalse(any(r["hidden"] for r in dec + blk))
        self.assertEqual([r["sentinel"] for r in dec], [False, False, False, True])
        self.assertEqual([r["pending"] for r in dec], [x["kind"] for x in SYN_PENDING])  # data-pending kept
        self.assertIn("&plan=pl_syn01", dec[0]["href"])
        self.assertIsNone(dec[2]["href"])  # no ref: text only, no invented link
        self.assertEqual(self.js("document.querySelector('[data-testid=ov-decisions] li[data-pending=edit_proposal] a').dataset.ref"), "ep_syn1")
        self.assertIsNotNone(self.js("document.querySelector('[data-testid=ov-missing]')"))
        self.assertEqual(self.text("ov-decision-count"), "Showing 3 of 3 returned decisions · 1 notice of items not returned, always shown.")
        self.assertEqual(self.text("ov-blocker-count"), "Showing 3 of 3 returned blockers · 1 notice of items not returned, always shown.")
        self.assertEqual(self.options("ov-decision-cat"), [["*", "All categories"], ["k:plan_draft", "Plan draft"],
                                                          ["k:edit_proposal", "Editing proposal"], ["k:mystery_kind", "Other (mystery_kind)"]])
        self.assertEqual(self.options("ov-blocker-cat"), [["*", "All categories"], ["k:production", "Production footage"],
                                                         ["k:task", "Production task"], ["n:", "Uncategorised"]])
        # OT12: literal text, no markup from data
        self.assertEqual(self.js("document.querySelectorAll('main b, main img').length"), 0)
        self.assertIsNone(self.js("window.__pwned || null"))
        self.assertIn("<b>bold</b>", self.js("document.querySelector('[data-testid=ov-decisions]').textContent"))
        self.assertIn("<img src=x", self.js("document.querySelector('[data-testid=ov-blockers]').textContent"))
        # OT7: the server truncation notice is unchanged
        self.assertIn("conversations 50 of 51", self.text("ov-truncated"))
        # OT12: labelled native controls
        for t in ("ov-triage-search", "ov-decision-cat", "ov-blocker-cat", "ov-progress-state"):
            self.assertTrue(self.js(f"!!document.querySelector('[data-testid={t}]').getAttribute('aria-label')"), t)
        self.assertEqual(self.js("document.querySelector('[data-testid=ov-triage-reset]').tagName"), "BUTTON")
        self.unpatch()

    # ---------- OT1/OT3/OT4/OT6/OT7/OT10: combined filter, search, no match, reset, zero network
    def test_ot3_ot4_ot6_ot7_filters_search_reset_no_requests(self):
        self.patch({"pending": SYN_PENDING, "missing": SYN_MISSING, "items": SYN_ITEMS}, SYN_TRUNC)
        self.open(self.A, self.p1)
        before = self.js("window.__fetches.length")
        self.set_select("ov-decision-cat", "k:edit_proposal")
        self.assertEqual(self.visible_labels("ov-decisions"), [SYN_PENDING[1]["label"], SYN_PENDING[3]["label"]])  # sentinel stays
        self.assertEqual(len(self.visible_labels("ov-blockers")), 4)  # independent lists
        self.assertTrue(self.text("ov-decision-count").startswith("Showing 1 of 3 returned decisions"))
        self.set_search("  KILN DOOR ")  # trimmed, case-insensitive; decisions then have no real match
        self.assertEqual(self.visible_labels("ov-decisions"), [SYN_PENDING[3]["label"]])
        self.assertTrue(self.shown("ov-decision-nomatch"))
        self.assertNotIn("Nothing waits", self.js("document.querySelector('[data-testid=ov-decisions]').textContent"))
        self.assertEqual(self.visible_labels("ov-blockers"), [SYN_MISSING[0]["label"], SYN_MISSING[3]["label"]])
        self.assertTrue(self.text("ov-blocker-count").startswith("Showing 1 of 3 returned blockers"))
        self.assertFalse(self.shown("ov-blocker-nomatch"))
        self.set_select("ov-decision-cat", "*")
        self.set_search("edit the OPENING")  # matches the blocker's `for`, not its label
        self.assertEqual(self.visible_labels("ov-blockers"), [SYN_MISSING[1]["label"], SYN_MISSING[3]["label"]])
        self.set_search("production task")  # matches the category text
        self.assertEqual(self.visible_labels("ov-blockers"), [SYN_MISSING[1]["label"], SYN_MISSING[3]["label"]])
        self.set_search("")
        self.set_select("ov-blocker-cat", "n:")
        self.assertEqual(self.visible_labels("ov-blockers"), [SYN_MISSING[2]["label"], SYN_MISSING[3]["label"]])
        self.set_search("not shown")  # a sentinel's own label never counts as a match
        self.assertTrue(self.text("ov-blocker-count").startswith("Showing 0 of 3 returned blockers"))
        self.assertTrue(self.shown("ov-blocker-nomatch"))
        self.assertIn("not shown", self.visible_labels("ov-blockers")[0])
        self.set_select("ov-progress-state", "s:locked")
        self.js("document.querySelector('[data-testid=ov-triage-reset]').click()")
        self.assertEqual(self.js("document.querySelector('[data-testid=ov-triage-search]').value"), "")
        for t in ("ov-decision-cat", "ov-blocker-cat", "ov-progress-state"):
            self.assertEqual(self.js(f"document.querySelector('[data-testid={t}]').value"), "*", t)
        self.assertEqual(len(self.visible_labels("ov-decisions")), 4)
        self.assertEqual(len(self.visible_labels("ov-blockers")), 4)
        self.assertEqual(self.js("[...document.querySelectorAll('[data-testid=ov-progress] tr[data-item]')].filter(r => !r.hidden).length"), 5)
        self.assertFalse(self.shown("ov-decision-nomatch") or self.shown("ov-blocker-nomatch") or self.shown("ov-progress-nomatch"))
        self.assertEqual(self.js("window.__fetches.length"), before)  # OT10: filters make no request
        self.assertIn("conversations 50 of 51", self.text("ov-truncated"))
        self.unpatch()

    # ---------- OT6: genuine empty vs only sentinels
    def test_ot6_genuine_empty_and_only_omitted(self):
        self.patch({"pending": [], "missing": [], "items": SYN_ITEMS})
        self.open(self.A, self.p1)
        dec = self.js("document.querySelector('[data-testid=ov-decisions]').textContent")
        self.assertIn("Nothing waits for your decision.", dec)
        self.assertIn("Nothing is blocked by missing information.", self.js("document.querySelector('[data-testid=ov-blockers]').textContent"))
        self.assertFalse(self.shown("ov-decision-nomatch"))
        self.assertEqual(self.text("ov-decision-count"), "Showing 0 of 0 returned decisions.")
        self.set_search("anything")
        self.assertFalse(self.shown("ov-decision-nomatch"))  # nothing returned is not "no match"
        self.patch({"pending": [SYN_PENDING[3]], "missing": [SYN_MISSING[3]], "items": SYN_ITEMS})
        self.open(self.A, self.p2)
        self.assertTrue(self.shown("ov-decision-only-omitted"))
        self.assertTrue(self.shown("ov-blocker-only-omitted"))
        self.assertNotIn("Nothing waits", self.js("document.querySelector('[data-testid=ov-pending]').textContent"))
        self.assertEqual(self.visible_labels("ov-decisions"), [SYN_PENDING[3]["label"]])
        self.unpatch()

    # ---------- OT8/OT9: progress state filter (multi-state independent) and deep links
    def test_ot8_ot9_progress_filter_and_links(self):
        self.patch({"pending": SYN_PENDING, "missing": SYN_MISSING, "items": SYN_ITEMS}, SYN_TRUNC)
        self.open(self.A, self.p1)
        self.assertEqual([o[0] for o in self.options("ov-progress-state")],
                         ["*", "s:available", "s:proposed", "s:locked", "s:delegated", "s:weird_state", "n:"])
        vis = "[...document.querySelectorAll('[data-testid=ov-progress] tr[data-item]')].filter(r => !r.hidden).map(r => r.dataset.item)"
        self.assertEqual(self.js(vis), ["brief", "script", "proposals", "plan", "odd"])
        self.set_select("ov-progress-state", "s:available")
        self.assertEqual(self.js(vis), ["brief", "script"])
        self.set_select("ov-progress-state", "s:delegated")
        self.assertEqual(self.js(vis), ["script"])
        self.assertEqual(self.js("[...document.querySelectorAll('tr[data-item=script] [data-state]')].map(e => e.dataset.state)"),
                         ["available", "locked", "delegated"])  # every chip kept
        self.set_select("ov-progress-state", "n:")
        self.assertEqual(self.js(vis), ["proposals"])
        self.assertEqual(self.text("ov-progress-count"), "Showing 1 of 5 items.")
        link = "(k => { const a = document.querySelector(`tr[data-item=${k}] [data-testid=ov-item-link]`); return a ? a.getAttribute('href') : null; })"
        self.assertEqual(self.js(f"{link}('brief')"), f"#/partner?brand={self.A}&project={self.p1}")
        self.assertIn("&plan=pl_syn01", self.js(f"{link}('plan')"))
        for k in ("script", "proposals", "odd"):  # task without id, no record, unknown kind: explicit no link
            self.assertIsNone(self.js(f"{link}('{k}')"), k)
            self.assertEqual(self.js(f"document.querySelector('tr[data-item={k}] [data-link]').dataset.link"), "unavailable")
        self.assertEqual(self.js("[...document.querySelectorAll('[data-testid=ov-progress] button')].length"), 0)  # no mutation control
        self.unpatch()

    # ---------- OT10: project and workspace change reset controls; no cross-scope rows
    def test_ot10_project_and_workspace_switch_resets(self):
        self.patch({"pending": SYN_PENDING, "missing": SYN_MISSING, "items": SYN_ITEMS}, SYN_TRUNC)
        self.open(self.A, self.p1)
        self.set_search("kiln")
        self.set_select("ov-blocker-cat", "k:production")
        self.set_select("ov-progress-state", "s:locked")
        self.unpatch()
        h = f"#/overview?brand={self.A}&project={self.p2}"
        self.js(f"(() => {{ const s = document.querySelector('#overview-project'); s.value = {json.dumps(self.p2)};"
                " s.dispatchEvent(new Event('change', {bubbles: true})); })()")
        self.br.wait_route(h)
        self.br.wait(f"document.querySelector('#overview-project') && document.querySelector('#overview-project').value === {json.dumps(self.p2)}"
                     " && document.querySelector('[data-testid=ov-decision-count]')")
        self.assertEqual(self.js("document.querySelector('[data-testid=ov-triage-search]').value"), "")
        for t in ("ov-decision-cat", "ov-blocker-cat", "ov-progress-state"):
            self.assertEqual(self.js(f"document.querySelector('[data-testid={t}]').value"), "*", t)
        body = self.js("document.querySelector('main').textContent")
        for x in SYN_PENDING + SYN_MISSING:
            self.assertNotIn(x["label"], body)
        api = self.call("GET", f"/api/brands/{self.A}/projects/{self.p2}/overview")
        self.assertEqual([r["label"] for r in self.rows("ov-blockers")], [x["label"] for x in api["state"]["missing"]])
        self.open(self.B, self.pB)  # workspace switch
        self.assertEqual(self.js("document.querySelector('[data-testid=ov-triage-search]').value"), "")
        apiB = self.call("GET", f"/api/brands/{self.B}/projects/{self.pB}/overview")
        self.assertEqual([r["label"] for r in self.rows("ov-decisions")], [x["label"] for x in apiB["state"]["pending"]])
        self.assertNotIn("Triage film", self.js("document.querySelector('main').textContent"))

    # ---------- REAL ENDPOINT: stored records, P10b footage sentinel, real editing proposal
    def test_real_endpoint_rows_sentinel_and_links(self):
        self.unpatch()
        A, p, b, assets = self.S.studio(self.A)
        v = sorted(self.S.items(b, "V1"), key=lambda x: x["start"])[0]
        st, req = self.c.call("POST", f"{b}/assist/requests", {"instruction": "Drop the opening (fictional)", "scope": [v["uid"]],
                                                               "allowed_ops": ["remove_items"], "allow_ripple": False, "include_linked": True})
        self.assertEqual(st, 201, req)
        a = next(x for x in self.S.items(b, "A1") if x["start"] == v["start"])
        reply = {"edit_request_id": req["id"], "intent": "Remove the opening (test text, not AI)", "expected_revision": req["revision"],
                 "operation": {"op": "remove_items", "args": {"unique_ids": [v["uid"], a["uid"]], "ripple": False}},
                 "targets": [{"unique_id": v["uid"], "track": v["track"], "start": v["start"], "end": v["end"]}],
                 "linked_items": [{"unique_id": a["uid"], "track": a["track"], "start": a["start"], "end": a["end"]}],
                 "expected_effects": "Opens on shot two.", "risks": ["none"], "confirmations": [], "advisory": []}
        st, prop = self.c.call("POST", f"{b}/assist/requests/{req['id']}/import", {"reply": json.dumps(reply), "source": "founder"})
        self.assertEqual((st, prop["status"]), (201, "proposed"), prop)
        many = [W4B.shot("sh_t%04d" % i, "sc_open01", f"Shot {i} (fictional)") for i in range(25)]
        self.plan(A, p, shots=many, footage=())
        ov = self.call("GET", f"/api/brands/{A}/projects/{p}/overview")
        S = ov["state"]
        sent_m = [x for x in S["missing"] if x.get("truncated")]
        self.assertEqual(len(sent_m), 1)  # fixture prerequisite: the real P10b footage sentinel exists
        self.assertTrue(any(x["kind"] == "edit_proposal" and not x.get("truncated") for x in S["pending"]))
        self.open(A, p)
        dec, blk = self.rows("ov-decisions"), self.rows("ov-blockers")
        self.assertEqual([r["label"] for r in dec], [x["label"] for x in S["pending"]])
        self.assertEqual([r["label"] for r in blk], [x["label"] for x in S["missing"]])
        self.assertEqual([r["sentinel"] for r in blk], [bool(x.get("truncated")) for x in S["missing"]])
        real_m = len(S["missing"]) - 1
        self.assertTrue(self.text("ov-blocker-count").startswith(f"Showing {real_m} of {real_m} returned blockers"))
        self.br.wait(f"document.querySelector(\"[data-testid=ov-pending] li[data-pending=edit_proposal] a[data-ref='{prop['id']}']\")")
        self.set_search("zz-no-such-row")
        self.assertEqual(self.visible_labels("ov-blockers"), [sent_m[0]["label"]])
        self.assertTrue(self.shown("ov-blocker-nomatch"))
        self.assertIn(sent_m[0]["label"], self.text("ov-truncated") or "")  # P10b notice unchanged by filters
        for it in S["items"]:
            rec = it.get("record") or {}
            got = self.js(f"(() => {{ const a = document.querySelector('tr[data-item={it['key']}] [data-testid=ov-item-link]');"
                          " return a ? a.getAttribute('href') : null; })()")
            if rec.get("kind") == "plan":
                self.assertIn(f"&plan={rec['id']}", got)
            elif not rec:
                self.assertIsNone(got, it["key"])


class OverviewTriageSource(unittest.TestCase):
    """OT10/OT11 static guards on the presentation source (no browser)."""

    def test_ot11_guards(self):
        code = re.sub(r"//[^\n]*", "", JS.read_text())
        self.assertEqual(code.count("await api("), 1)
        for bad in ("setInterval", "setTimeout", "requestAnimationFrame", "\"POST\"", "\"PUT\"", "\"DELETE\"", "fetch(", "innerHTML",
                    "localStorage", "sessionStorage", "EventSource", "WebSocket"):
            self.assertNotIn(bad, code, bad)
        tri = code.split("const OV_CATEGORY_TEXT", 1)[1]
        self.assertNotIn("api(", tri)
        self.assertNotIn("state.", tri)  # no global app state written or read by the triage


if __name__ == "__main__":
    unittest.main()
