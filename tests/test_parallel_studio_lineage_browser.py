"""CW-PARALLEL-STUDIO-OPERATION-LINEAGE-01/-02 (docs/PARALLEL_STUDIO_OPERATION_LINEAGE.md OL1–OL18): read-only operation lineage in the
Editing studio history, in headless Google Chrome (tests/cdp.py) over the FAKE Resolve (bridge v2.3). Fictional workspaces, synthetic
media (tests/w3b_fixture.py); no model is called and nothing here is evidence of Resolve's behaviour.

AUTHORED, NOT RUN (source-only parallel package). Each test builds its own studio project (no cross-test state). Kinds of case:
- REAL ENDPOINT (L1–L4): a built studio, an import, a `place_clip` on V1 at the free frame 150 (the W3-B F16 arguments) with exact
  expected/result revisions and its revision record; then (L2) a CW stale preflight (no op row, no bridge request) and a GUI edit followed
  by a bridge-refused `add_track` (W3-B F7), logged as an external revision without op id.
- BROWSER-ONLY FIXTURE (L5, `synthetic_state`): the page's `api` is wrapped so the one real GET of the studio overview is made, then
  `ops`, `revisions`, `events` and/or `snapshot.revision` are replaced by fixed synthetic values. The server cannot produce these on demand
  (unknown statuses, malformed fields, caps). It is not evidence about server behaviour; `blocked` and other overview fields stay real.
- STATIC (L6): source guard on the new helpers.
Evidence-write isolation: this module writes nothing under evidence/ (no screenshots); its data lives in the Studio temp dir.
"""
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import CHROME  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402
from w3b_fixture import FL, Studio  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
STUDIO_JS = REPO / "cw" / "web" / "studio.js"

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402

INSTALL = """(() => {
  if (window.__linOrig) return true;
  window.__linOrig = api; window.__fetches = [];
  const f = window.fetch;
  window.fetch = (...a) => { window.__fetches.push(((a[1] || {}).method || 'GET') + ' ' + String(a[0])); return f(...a); };
  window.api = async (m, path, body) => {
    const d = await window.__linOrig(m, path, body);
    const P = window.__linPatch;
    if (P && m === 'GET' && /\\/editing$/.test(path) && d && d.snapshot) {
      if (P.ops) d.ops = P.ops;
      if (P.revisions) d.revisions = P.revisions;
      if (P.events) d.events = P.events;
      if (P.snapshot_revision) d.snapshot.revision = P.snapshot_revision;
    }
    return d;
  };
  return true; })()"""

H = lambda c: c * 64  # noqa: E731  synthetic full hashes
OP = lambda c: "eo_" + c * 16  # noqa: E731


def row(oid):
    return f"document.querySelector('[data-testid=op-history] tr[data-op={json.dumps(oid)}]')"


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class StudioLineage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S = Studio(prefix="cw-lineage-ui-")
        cls.br = Browser(width=1600, height=1100)
        cls.br.navigate(new_link(cls.S.tmp / "data"))
        cls.br.wait("document.querySelector('#nav a') && document.body.dataset.workspace")

    @classmethod
    def tearDownClass(cls):
        cls.br.close()
        cls.S.close()

    def js(self, expr):
        return self.br.eval(expr)

    def open(self, brand, proj, patch=None):
        """Open the studio for (brand, proj); `patch` installs a synthetic_state rewrite for the next overview GET."""
        self.js(INSTALL)
        self.js(f"window.__linPatch = {json.dumps(patch)}")
        self.js("window.__oldHist = document.querySelector('[data-testid=op-history]')")
        target = f"#/editing?brand={brand}&project={proj}"
        self.assertNotEqual(self.js("location.hash"), target, "open() needs a route change")
        self.js(f"location.hash = {json.dumps(target)}")  # in-page route change: no reload, so the wrapper and patch persist
        self.br.wait_route(target)
        self.br.wait("document.querySelector('[data-testid=op-history]') && document.querySelector('[data-testid=op-history]') !== window.__oldHist")
        self.assertTrue(self.js("window.api !== window.__linOrig"), "prerequisite: synthetic wrapper still installed")

    def away(self):
        """Leave the studio route in-page (no reload), so the next open() is a real route change."""
        self.js("location.hash = '#/brands'")
        self.br.wait_route("#/brands")

    def lin(self, oid):
        return f"{row(oid)}.querySelector('[data-testid=op-lineage]')"

    def real_project(self, brand=None):
        """Fresh bound project with a V1 placement at the free frame 150 (W3-B F16 arguments); asserts every prerequisite."""
        S = self.S
        A, p, b, assets = S.studio(brand)
        snap = S.snap(b)
        rev0 = snap["revision"]
        self.assertIn("V1", snap["tracks"], "prerequisite: the built timeline has V1")
        self.assertTrue(all(i["end"] <= 150 for i in S.items(b, "V1")), "prerequisite: V1 is free from frame 150")
        st, placed = S.op(b, "place_clip", {"asset_id": assets["b"], "src_in": 10, "src_out": 30, "track": 1, "record_frame": 150,
                                             "media": "both"}, rev=rev0)
        self.assertEqual((st, placed["status"]), (200, "done"), placed)
        self.assertEqual(placed["expected_revision"], rev0)
        self.assertRegex(placed["result_revision"], r"^[0-9a-f]{64}$")
        self.assertNotEqual(placed["result_revision"], rev0)
        self.assertIn(150, [i["start"] for i in S.items(b, "V1")], "prerequisite: the clip is on V1 at 150")
        return A, p, b, assets, placed, rev0

    # ---------- real endpoint first
    def test_l1_real_placement_current(self):
        A, p, b, assets, placed, rev0 = self.real_project()
        ov = self.S.c.call("GET", b)[1]
        self.assertEqual(ov["snapshot"]["revision"], placed["result_revision"], "prerequisite: the placement is the current stored reading")
        linked = [r for r in ov["revisions"] if r["op_id"] == placed["id"]]
        self.assertEqual(len(linked), 1, "prerequisite: exactly one revision record for the placement")
        self.assertEqual((linked[0]["source"], linked[0]["prev_revision"], linked[0]["revision"]), ("cw_op", rev0, placed["result_revision"]))
        self.open(A, p)
        r, lin = row(placed["id"]), self.lin(placed["id"])
        self.assertEqual(self.js(f"{r}.dataset.status"), "done")
        self.assertEqual(self.js(f"{r}.querySelector('.tag').className"), "tag op-done")
        self.assertEqual(self.js(f"{lin}.querySelector('[data-k=op-id] code').textContent"), placed["id"])
        self.assertEqual(self.js(f"{lin}.querySelector('[data-k=expected] code').textContent"), rev0)
        self.assertEqual(self.js(f"{lin}.querySelector('[data-k=result] code').textContent"), placed["result_revision"])
        self.assertEqual(self.js(f"{lin}.querySelector('[data-k=status] code').textContent"), "done")
        self.assertEqual(self.js(f"{lin}.dataset.compare"), "different")
        self.assertEqual(self.js(f"{lin}.dataset.linked"), "1")
        self.assertEqual(self.js(f"[...{lin}.querySelectorAll('[data-testid=op-linked] code')].map(c => c.textContent)"), [rev0, placed["result_revision"]])
        self.assertIn("studio operation", self.js(f"{lin}.querySelector('[data-testid=op-linked]').textContent"))
        self.assertIn("not a live reading", self.js(f"{lin}.querySelector('[data-k=snapshot]').textContent"))
        self.assertTrue(self.js(f"!!{r}.querySelector('[data-testid=revert]')"), "current placement keeps its Revert placement control")
        imp = [o for o in ov["ops"] if o["op"] == "import_assets"][0]
        self.assertIn("none sent with this operation", self.js(f"{self.lin(imp['id'])}.querySelector('[data-k=expected] code').textContent"))
        recs = self.js("[...document.querySelectorAll('[data-testid=revision-history] li')].map(li => [li.dataset.source, li.querySelector('[data-k=op] code').textContent])")
        self.assertEqual(recs, [[x["source"], x["op_id"] if x["op_id"] else ("no studio operation" if x["source"] in ("external", "initial") else "not recorded")]
                                for x in ov["revisions"]])
        note = self.js("document.querySelector('[data-testid=op-history-note]').textContent")
        self.assertIn(f"{len(ov['ops'])} operation record(s) returned", note)
        self.assertIn("older records may be omitted", note)
        self.assertIn("refusals returned by Resolve's bridge", note)
        body = self.js("document.body.textContent")
        for gone in ("Every request sent", "never sent to Resolve", "older ones are not shown"):
            self.assertNotIn(gone, body)
        for o in ov["ops"]:
            self.assertEqual(self.js(f"{row(o['id'])}.querySelector('.tag').textContent"), o["status"].replace("_", " "))
            self.assertEqual(self.js(f"{row(o['id'])}.querySelectorAll('td')[4].querySelector('.muted').textContent"), o["recovery"])

    def test_l2_real_cw_stale_then_bridge_refusal(self):
        S = self.S
        A, p, b, assets, placed, rev0 = self.real_project()
        ids0 = [o["id"] for o in S.c.call("GET", b)[1]["ops"]]
        n, j = S.bridge.requests, len(S.bridge.ns["JRN"])
        st, d = S.op(b, "add_track", {"kind": "audio"}, rev=rev0)  # CW knows a newer revision: refused by CW before sending
        self.assertEqual(st, 409)
        self.assertTrue(d["stale"])
        self.assertNotIn("op", d, "CW preflight stale refusal persists no operation")
        self.assertEqual((S.bridge.requests, len(S.bridge.ns["JRN"])), (n, j))
        self.assertEqual([o["id"] for o in S.c.call("GET", b)[1]["ops"]], ids0)
        uid = FL.gui_clip_color("V1", 0, "Orange")  # a human edit in Resolve, behind CW's back
        n, j = S.bridge.requests, len(S.bridge.ns["JRN"])
        st, d = S.op(b, "add_track", {"kind": "audio"})  # CW's latest revision, stale for Resolve: refused by the bridge
        self.assertEqual(st, 409)
        self.assertTrue(d["stale"])
        refused = d["op"]
        self.assertEqual(refused["status"], "refused")
        self.assertIn("revision mismatch", refused["error"])
        self.assertGreater(S.bridge.requests, n, "the request reached the bridge")
        self.assertEqual(len(S.bridge.ns["JRN"]), j, "no mutation journaled by the fake")
        self.assertEqual(d["diff"]["changed"][uid]["fields"]["clip_color"], ["", "Orange"])
        ov = S.c.call("GET", b)[1]
        ext = ov["revisions"][0]
        self.assertEqual((ext["source"], ext["op_id"], ext["revision"]), ("external", None, ov["snapshot"]["revision"]))
        self.assertNotEqual(ov["snapshot"]["revision"], placed["result_revision"], "prerequisite: the placement is no longer current")
        self.open(A, p)
        rr, lin2 = row(refused["id"]), self.lin(refused["id"])
        self.assertEqual(self.js(f"{rr}.dataset.status"), "refused")
        self.assertIn("Refused before sending or by Resolve's bridge", self.js(f"{lin2}.querySelector('[data-k=status]').textContent"))
        self.assertEqual(self.js(f"{lin2}.querySelector('[data-k=expected] code').textContent"), refused["expected_revision"])
        self.assertEqual(self.js(f"{lin2}.querySelector('[data-k=result] code').textContent"),
                         refused["result_revision"] if refused["result_revision"] else "not recorded")
        self.assertEqual(self.js(f"{lin2}.dataset.linked"), "0")
        self.assertTrue(self.js(f"!!{lin2}.querySelector('[data-testid=op-linked-none]')"))
        self.assertEqual(len(ov["ops"]), len(ids0) + 1)
        lp = self.lin(placed["id"])
        self.assertFalse(self.js(f"!!{row(placed['id'])}.querySelector('[data-testid=revert]')"), "historical placement: no Revert")
        self.assertFalse(self.js(f"!!{lp}.querySelector('[data-k=snapshot]')"))
        self.assertEqual(self.js(f"{lp}.dataset.linked"), "1")
        first = "document.querySelector('[data-testid=revision-history] li')"
        self.assertEqual(self.js(f"{first}.dataset.source"), "external")
        self.assertEqual(self.js(f"{first}.querySelector('[data-k=op] code').textContent"), "no studio operation")
        self.assertEqual(self.js(f"{first}.querySelector('[data-k=to] code').textContent"), ext["revision"])
        self.assertTrue(self.js(f"!!{first}.querySelector('[data-testid=diff-list]')"), "valid external diff keeps What changed")

    def test_l3_details_toggle_sends_nothing(self):
        A, p, b, assets, placed, rev0 = self.real_project()
        self.open(A, p)
        self.js("window.__fetches.length = 0")
        n = self.S.bridge.requests
        for testid in ("op-lineage", "rev-lineage"):
            el = f"document.querySelector('[data-testid={testid}]')"
            self.assertFalse(self.js(f"{el}.open"))
            self.br.click(f"[data-testid={testid}] summary")
            self.br.wait(f"{el}.open === true")
            self.br.click(f"[data-testid={testid}] summary")
            self.br.wait(f"{el}.open === false")
        self.assertEqual(self.js("window.__fetches"), [])
        self.assertEqual(self.S.bridge.requests, n)
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=op-lineage] button, [data-testid=op-lineage] a, [data-testid=op-lineage] input,"
                                 " [data-testid=rev-lineage] button, [data-testid=rev-lineage] a, [data-testid=rev-lineage] input').length"), 0)

    def test_l4_scope_project_then_workspace(self):
        S = self.S
        A, p, b, assets, placed, rev0 = self.real_project()
        A2, p2, b2, _ = S.studio(S.A)  # same workspace, other project
        B, p3, b3, _ = S.studio(S.B)  # other workspace
        ids = lambda base: [o["id"] for o in S.c.call("GET", base)[1]["ops"]]  # noqa: E731
        shown = "[...document.querySelectorAll('[data-testid=op-history] tr[data-op]')].map(r => r.dataset.op)"
        self.open(A, p)
        self.assertEqual(self.js(shown), ids(b))
        self.open(A2, p2)
        self.assertEqual(self.js(shown), ids(b2))
        self.assertFalse(self.js(f"!!{row(placed['id'])}"))
        self.js(f"void switchWorkspace({json.dumps(B)}, '#/brands')")
        self.br.wait(f"document.body.dataset.workspace === {json.dumps(B)}")
        self.br.wait_route("#/brands")
        self.open(B, p3)
        self.assertEqual(self.js(shown), ids(b3))
        self.assertFalse(set(self.js(shown)) & set(ids(b) + ids(b2)))

    # ---------- browser-only synthetic_state (not server evidence)
    def test_l5_synthetic_states(self):
        A, p, b, assets, placed, rev0 = self.real_project()
        ts = "2026-12-21T00:00:00.000+00:00"

        def op(i, **kw):
            o = {"id": OP(i), "op": "add_track", "timeline": "main", "status": "done", "expected_revision": H("1"), "result_revision": H("2"),
                 "created_at": ts, "finished_at": ts, "error": None, "recovery": f"recovery {i}", "result": {}}
            o.update(kw)
            return o
        odd = "eo_" + "b" * 15 + "c"
        ops = [
            op("a", result_revision=H("1")),  # equal hashes, no record
            op("b"),  # exact join
            {**op("b"), "id": odd, "timeline": 7, "status": "mystery", "expected_revision": "abc", "result_revision": 5, "finished_at": "21 Dec 2026"},
            op("d", op="place_clip", timeline="<img src=x onerror=alert(1)>", status="failed", expected_revision=None, result_revision=None,
               finished_at=None, error="x"),
            op("e", op="place_clip", status="done", result_revision=H("3")),  # done, current: Revert shown
            op("f", op="render", status="pending", expected_revision=None, result_revision=None, finished_at=None),
            op("1", status="needs_reconciliation", error="no answer after sending (x): outcome unknown", result_revision=None),
            op("2", status="cancelled", op="render"), op("3", status="reconciled"),
            op("4", status={"x": 1}, op={"y": 2}, finished_at="2026-12-21T00:00:00+00:00 trailing"),
            op("5", status="toString"),
        ]
        revs = [
            {"id": 9, "timeline": "main", "revision": H("2"), "prev_revision": H("1"), "source": "cw_op", "op_id": OP("b"),
             "diff": {"tracks": {"V2": "added"}}, "created_at": ts},
            {"id": 8, "timeline": "main", "revision": H("2"), "prev_revision": H("1"), "source": "cw_op", "op_id": "eo_" + "b" * 15, "diff": "bad", "created_at": ts},
            {"id": 7, "timeline": "main", "revision": H("2"), "prev_revision": H("1"), "source": "cw_op", "op_id": OP("b").upper(), "diff": {}, "created_at": ts},
            {"id": 6, "timeline": {"o": 1}, "revision": "short", "prev_revision": None, "source": "weird", "op_id": None, "diff": None, "created_at": ts},
            {"id": 5, "timeline": "main", "revision": H("4"), "prev_revision": H("3"), "source": "external", "op_id": None,
             "diff": {"changed": {"u1": {"track": "V1", "name": "n"}}}, "created_at": ts},  # changed entry without fields: malformed
            {"id": 4, "timeline": "main", "revision": H("5"), "prev_revision": H("4"), "source": "toString", "op_id": None, "diff": {"tracks": {"V1": None}}, "created_at": ts},
            {"id": 3, "timeline": "main", "revision": H("6"), "prev_revision": None, "source": "initial", "op_id": OP("e"), "diff": {}, "created_at": ts},
            {"id": 2, "timeline": "main", "revision": H("7"), "prev_revision": H("6"), "source": None, "op_id": None, "diff": {}, "created_at": ts},
        ]
        self.open(A, p, {"ops": ops, "revisions": revs, "snapshot_revision": H("3")})
        la, lb, lc = self.lin(OP("a")), self.lin(OP("b")), self.lin(odd)
        self.assertEqual(self.js(f"{la}.dataset.compare"), "equal")
        self.assertIn("not proof of no side effect", self.js(f"{la}.textContent"))
        self.assertEqual(self.js(f"{la}.dataset.linked"), "0")
        self.assertEqual(self.js(f"{lb}.dataset.compare"), "different")
        self.assertEqual(self.js(f"{lb}.dataset.linked"), "1")  # prefix-similar and upper-case ids are not linked
        self.assertIn("tracks: V2 added", self.js(f"{lb}.querySelector('[data-testid=op-linked]').textContent"))
        self.assertFalse(self.js(f"!!{lb}.querySelector('[data-k=snapshot]')"), "result differs from the stored snapshot")
        self.assertEqual(self.js(f"{self.lin(OP('e'))}.dataset.linked"), "1")  # initial record with a valid op id: exact join
        self.assertTrue(self.js(f"!!{self.lin(OP('e'))}.querySelector('[data-k=snapshot]')"))
        self.assertIn("first reading", self.js(f"{self.lin(OP('e'))}.querySelector('[data-testid=op-linked]').textContent"))
        # unknown / malformed fields
        self.assertEqual(self.js(f"{row(odd)}.dataset.status"), "mystery")
        self.assertEqual(self.js(f"{row(odd)}.querySelector('.tag').className"), "tag op-unknown")
        self.assertEqual(self.js(f"{row(odd)}.querySelector('.tag').textContent"), "mystery")
        for k, v in (("op-id", odd), ("expected", "unrecognised value"), ("result", "unrecognised value"), ("timeline", "not recorded"),
                     ("finished", "not finished or not recorded")):
            self.assertEqual(self.js(f"{lc}.querySelector('[data-k={k}] code').textContent"), v, k)
        self.assertEqual((self.js(f"{lc}.dataset.compare"), self.js(f"{lc}.dataset.linked")), ("unknown", "0"))
        r4 = row(OP("4"))
        self.assertEqual(self.js(f"{r4}.dataset.status"), "unknown")
        self.assertEqual(self.js(f"{r4}.querySelector('.tag').textContent"), "unknown status")
        self.assertEqual(self.js(f"{r4}.querySelector('.tag').className"), "tag op-unknown")
        self.assertEqual(self.js(f"{r4}.querySelectorAll('td')[1].textContent"), "unknown operation")
        self.assertEqual(self.js(f"{self.lin(OP('4'))}.querySelector('[data-k=finished] code').textContent"), "not finished or not recorded")
        self.assertEqual(self.js(f"{row(OP('5'))}.querySelector('.tag').className"), "tag op-unknown")  # inherited name, not own key
        self.assertNotIn("[object Object]", self.js("document.querySelector('[data-testid=op-history]').textContent"))
        ld = self.lin(OP("d"))
        self.assertEqual(self.js(f"{ld}.querySelector('[data-k=timeline] code').textContent"), "<img src=x onerror=alert(1)>")
        self.assertEqual(self.js("document.querySelectorAll('.studio-history img').length"), 0)
        # recovery gating unchanged (asserted, never clicked)
        has = lambda oid, sel: self.js(f"!!{row(oid)}.querySelector({json.dumps(sel)})")  # noqa: E731
        self.assertFalse(has(OP("d"), "[data-testid=revert]"))
        self.assertTrue(has(OP("e"), "[data-testid=revert]"))
        self.assertTrue(has(OP("f"), "[data-testid=render-check]") and has(OP("f"), "[data-testid=render-cancel]"))
        self.assertFalse(has(OP("2"), "[data-testid=render-cancel]"))
        self.assertTrue(self.js(f"[...{row(OP('1'))}.querySelectorAll('button')].some(b => /Check outcome/.test(b.textContent))"))
        self.assertEqual(self.js(f"{row(OP('3'))}.querySelectorAll('button').length"), 0)
        for o in ops:
            if isinstance(o["status"], str) and o["status"] in ("done", "failed", "pending", "needs_reconciliation", "cancelled", "reconciled"):
                self.assertEqual(self.js(f"{row(o['id'])}.querySelector('.tag').className"), f"tag op-{o['status']}")
                self.assertEqual(self.js(f"{row(o['id'])}.querySelector('.tag').textContent"), o["status"].replace("_", " "))
        # revision history: sources, joins, diffs
        items = "[...document.querySelectorAll('[data-testid=revision-history] li[data-source]')]"
        self.assertEqual(self.js(f"{items}.map(li => li.dataset.source)"),
                         ["cw_op", "cw_op", "cw_op", "weird", "external", "toString", "initial", "unknown"])
        self.assertEqual(self.js(f"{items}.map(li => li.querySelector('[data-k=op] code').textContent)"),
                         [OP("b"), "unrecognised identifier", "unrecognised identifier", "not recorded (source unknown)", "no studio operation",
                          "not recorded (source unknown)", OP("e"), "not recorded (source unknown)"])
        tags = self.js(f"{items}.map(li => li.querySelector('.tag').textContent)")
        self.assertEqual(tags[3], "source not recorded")
        self.assertEqual(tags[5], "source not recorded")
        self.assertEqual(tags[7], "source not recorded")
        self.assertEqual(tags.count("first reading"), 1)
        self.assertEqual(self.js(f"{items}[5].querySelector('.tag').className"), "tag src-unknown")
        text = self.js(f"{items}.map(li => li.textContent)")
        self.assertIn("diff not recognised", text[1])
        self.assertIn("timeline not recorded", text[3])
        self.assertIn("no diff recorded", text[3])
        self.assertIn("diff not recognised", text[4])
        self.assertFalse(self.js(f"!!{items}[4].querySelector('[data-testid=diff-list]')"), "malformed external diff: no What changed")
        self.assertIn("diff not recognised", text[5])
        self.assertNotIn("[object Object]", "".join(text))
        self.assertEqual(self.js(f"{items}.map(li => li.querySelector('[data-k=to] code').textContent)")[3], "unrecognised value")
        # empty lists, then caps
        self.away()
        self.open(A, p, {"ops": [], "revisions": [], "events": []})
        for t in ("op-history-empty", "revision-history-empty", "events-empty"):
            self.assertIn("not proof that none ever existed", self.js(f"document.querySelector('[data-testid={t}]').textContent"))
        self.assertIn("0 operation record(s) returned", self.js("document.querySelector('[data-testid=op-history-note]').textContent"))
        self.away()
        many = [op("0", id="eo_%016x" % i, recovery="r") for i in range(100)]
        rv = [{"id": i, "timeline": "main", "revision": H("2"), "prev_revision": H("1"), "source": "cw_op", "op_id": "eo_%016x" % i, "diff": {},
               "created_at": ts} for i in range(100)]
        ev = [{"created_at": ts, "kind": "op_done", "actor": "founder", "detail": {}} for _ in range(50)]
        self.open(A, p, {"ops": many, "revisions": rv, "events": ev})
        self.assertIn("100 operation record(s) returned", self.js("document.querySelector('[data-testid=op-history-note]').textContent"))
        self.assertIn("100 revision record(s) returned", self.js("document.querySelector('[data-testid=revision-history-note]').textContent"))
        en = self.js("document.querySelector('[data-testid=events-note]').textContent")
        self.assertIn("50 event(s) returned", en)
        self.assertIn("older events may be omitted", en)
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=op-history-empty], [data-testid=events-empty]').length"), 0)
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=op-lineage][data-linked=\"1\"]').length"), 100)


class StudioLineageStatic(unittest.TestCase):
    """L6 static guard: runs without Chrome."""

    def test_l6_static_helpers_read_only(self):
        src = STUDIO_JS.read_text()
        a = src.index("// CW-PARALLEL-STUDIO-OPERATION-LINEAGE-01")
        z = src.index("function historyPanels(")
        block = src[a:z]
        for bad in ("api(", "fetch(", "onclick", "addEventListener", "setTimeout", "setInterval", "localStorage", "sessionStorage", "innerHTML",
                    "route()", "XMLHttpRequest"):
            self.assertNotIn(bad, block, bad)
        main = subprocess.run(["git", "show", "3a63246:cw/web/studio.js"], cwd=REPO, capture_output=True, text=True)
        self.assertEqual(main.returncode, 0, "prerequisite: main 3a63246 is in local history")

        def fn(text, name):
            m = re.search(r"^function %s\(.*?^}\n" % name, text, re.S | re.M)
            self.assertIsNotNone(m, name)
            return m.group(0)
        for name in ("diffSummary", "diffDetail", "short"):
            self.assertEqual(fn(src, name) if name != "short" else re.search(r"^function short\(.*$", src, re.M).group(0),
                             fn(main.stdout, name) if name != "short" else re.search(r"^function short\(.*$", main.stdout, re.M).group(0), name)


if __name__ == "__main__":
    unittest.main()
