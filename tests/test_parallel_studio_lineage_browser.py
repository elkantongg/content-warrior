"""CW-PARALLEL-STUDIO-OPERATION-LINEAGE-01 (docs/PARALLEL_STUDIO_OPERATION_LINEAGE.md OL1–OL10): read-only operation lineage in the
Editing studio history, in headless Google Chrome (tests/cdp.py) over the FAKE Resolve (bridge v2.3). Fictional workspaces, synthetic
media (tests/w3b_fixture.py); no model is called and nothing here is evidence of Resolve's behaviour.

AUTHORED, NOT RUN (source-only parallel package). Two kinds of case:
- REAL ENDPOINT: a built studio, an import, a `place_clip` with its exact expected/result revisions and matching revision record, then a
  GUI edit in the fake Resolve followed by a stale `add_track`, which CW refuses before sending and logs as an external revision.
- BROWSER-ONLY FIXTURE (`synthetic_state`): the page's `api` is wrapped so the one real GET of the studio overview is made, then `ops`,
  `revisions` and/or `snapshot.revision` are replaced by fixed synthetic values (equal hashes, malformed fields, similar ids/prefixes,
  unknown status, hostile strings). The server cannot produce these on demand. It is not evidence about server behaviour.
Evidence-write isolation: this module writes nothing under evidence/ (no screenshots); its data lives in the Studio temp dir.
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import CHROME  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402
from w3b_fixture import FL, Studio  # noqa: E402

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

    def real_project(self):
        S = self.S
        A, p, b, assets = S.studio()
        rev0 = S.snap(b)["revision"]
        st, placed = S.op(b, "place_clip", {"asset_id": assets["s"], "src_in": 0, "src_out": 20, "track": 2, "record_frame": 60,
                                             "media": "video"}, rev=rev0)
        self.assertEqual((st, placed["status"]), (200, "done"), placed)
        FL.gui_clip_color("V1", 0, "Orange")  # a human edit in Resolve, behind CW's back
        st, refused = S.op(b, "add_track", {"kind": "audio"})
        self.assertEqual(st, 409)
        refused = refused["op"]
        self.assertEqual(refused["status"], "refused")
        ov = S.c.call("GET", b)[1]
        return A, p, b, ov, placed, refused, rev0

    # ---------- real endpoint first
    def test_l1_real_place_clip_and_refusal(self):
        A, p, b, ov, placed, refused, rev0 = self.real_project()
        self.assertEqual(placed["expected_revision"], rev0)
        self.assertRegex(placed["result_revision"], r"^[0-9a-f]{64}$")
        linked = [r for r in ov["revisions"] if r["op_id"] == placed["id"]]
        self.assertEqual(len(linked), 1, "prerequisite: exactly one revision record for the placement")
        ext = [r for r in ov["revisions"] if r["source"] == "external"]
        self.assertTrue(ext and ext[0]["op_id"] is None, "prerequisite: the GUI edit is logged as external with no op id")
        self.open(A, p)
        r = row(placed["id"])
        self.assertEqual(self.js(f"{r}.dataset.status"), "done")
        lin = f"{r}.querySelector('[data-testid=op-lineage]')"
        self.assertEqual(self.js(f"{lin}.querySelector('[data-k=op-id] code').textContent"), placed["id"])
        self.assertEqual(self.js(f"{lin}.querySelector('[data-k=expected] code').textContent"), rev0)
        self.assertEqual(self.js(f"{lin}.querySelector('[data-k=result] code').textContent"), placed["result_revision"])
        self.assertEqual(self.js(f"{lin}.dataset.compare"), "different")
        self.assertEqual(self.js(f"{lin}.dataset.linked"), "1")
        codes = self.js(f"[...{lin}.querySelectorAll('[data-testid=op-linked] code')].map(c => c.textContent)")
        self.assertEqual(codes, [linked[0]["prev_revision"], linked[0]["revision"]])
        # refused before send: exact expected revision, no result, never linked to the external record
        rr = row(refused["id"])
        lin2 = f"{rr}.querySelector('[data-testid=op-lineage]')"
        self.assertEqual(self.js(f"{rr}.dataset.status"), "refused")
        self.assertEqual(self.js(f"{lin2}.querySelector('[data-k=result] code').textContent"), "not recorded")
        self.assertEqual(self.js(f"{lin2}.dataset.compare"), "unknown")
        self.assertEqual(self.js(f"{lin2}.dataset.linked"), "0")
        self.assertTrue(self.js(f"!!{lin2}.querySelector('[data-testid=op-linked-none]')"))
        # import takes no expected revision
        imp = [o for o in ov["ops"] if o["op"] == "import_assets"][0]
        self.assertIn("none sent with this operation", self.js(f"{row(imp['id'])}.querySelector('[data-k=expected] code').textContent"))
        # revision history: external says no studio operation; the placement record names its op id
        self.assertEqual(self.js("document.querySelector('[data-testid=revision-history] li[data-source=external] [data-testid=rev-lineage] [data-k=op] code').textContent"),
                         "no studio operation")
        self.assertIn(placed["id"], self.js("[...document.querySelectorAll('[data-testid=revision-history] [data-k=op] code')].map(c => c.textContent)"))
        # cap wording with returned counts; old overstatement gone
        note = self.js("document.querySelector('[data-testid=op-history-note]').textContent")
        self.assertIn(f"{len(ov['ops'])} operation record(s) returned", note)
        self.assertIn("at most 100", note)
        self.assertNotIn("Every request sent", self.js("document.body.textContent"))
        self.assertIn("at most 50", self.js("document.querySelector('[data-testid=events-note]').textContent"))
        # status tags and recovery text unchanged against the server rows
        for o in ov["ops"]:
            self.assertEqual(self.js(f"{row(o['id'])}.querySelector('.tag').textContent"), o["status"].replace("_", " "))
            self.assertEqual(self.js(f"{row(o['id'])}.querySelectorAll('td')[4].querySelector('.muted').textContent"), o["recovery"])

    def test_l2_details_toggle_sends_nothing(self):
        A, p, b, ov, placed, refused, rev0 = self.real_project()
        self.open(A, p)
        self.js("window.__fetches.length = 0")
        n = self.S.bridge.requests
        for sel in ("[data-testid=op-lineage] summary", "[data-testid=rev-lineage] summary"):
            self.br.click(sel)
            self.br.click(sel)
        self.br.pump(0.5)
        self.assertEqual(self.js("window.__fetches"), [])
        self.assertEqual(self.S.bridge.requests, n)
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=op-lineage] button, [data-testid=op-lineage] a, [data-testid=op-lineage] input').length"), 0)

    def test_l3_scope_redraw_on_other_project(self):
        A, p, b, ov, placed, refused, rev0 = self.real_project()
        A2, p2, b2, _ = self.S.studio(self.S.B)
        ov2 = self.S.c.call("GET", b2)[1]
        self.open(A, p)
        self.assertTrue(self.js(f"!!{row(placed['id'])}"))
        self.open(A2, p2)
        self.assertFalse(self.js(f"!!{row(placed['id'])}"))
        self.assertEqual(self.js("[...document.querySelectorAll('[data-testid=op-history] tr[data-op]')].map(r => r.dataset.op)"),
                         [o["id"] for o in ov2["ops"]])

    # ---------- browser-only synthetic_state (not server evidence)
    def test_l4_synthetic_equal_unknown_and_exact_join(self):
        A, p, b, ov, placed, refused, rev0 = self.real_project()
        ts = "2026-12-21T00:00:00+00:00"
        ops = [
            {"id": OP("a"), "op": "add_track", "timeline": "main", "status": "done", "expected_revision": H("1"), "result_revision": H("1"),
             "created_at": ts, "finished_at": ts, "error": None, "recovery": "r", "result": {}},
            {"id": OP("b"), "op": "remove_items", "timeline": "main", "status": "done", "expected_revision": H("1"), "result_revision": H("2"),
             "created_at": ts, "finished_at": ts, "error": None, "recovery": "r", "result": {}},
            {"id": "eo_" + "b" * 15 + "c", "op": "add_track", "timeline": 7, "status": "mystery", "expected_revision": "abc",
             "result_revision": 5, "created_at": ts, "finished_at": "not a date", "error": None, "recovery": "r", "result": {}},
            {"id": OP("d"), "op": "place_clip", "timeline": "<img src=x onerror=alert(1)>", "status": "failed",
             "expected_revision": None, "result_revision": None, "created_at": ts, "finished_at": None, "error": "x", "recovery": "r", "result": {}},
        ]
        revs = [
            {"id": 3, "timeline": "main", "revision": H("2"), "prev_revision": H("1"), "source": "cw_op", "op_id": OP("b"), "diff": {}, "created_at": ts},
            {"id": 2, "timeline": "main", "revision": H("2"), "prev_revision": H("1"), "source": "cw_op", "op_id": "eo_" + "b" * 15, "diff": "bad", "created_at": ts},
            {"id": 1, "timeline": "main", "revision": "short", "prev_revision": None, "source": "weird", "op_id": None, "diff": None, "created_at": ts},
        ]
        self.open(A, p, {"ops": ops, "revisions": revs, "snapshot_revision": H("2")})
        la = f"{row(OP('a'))}.querySelector('[data-testid=op-lineage]')"
        self.assertEqual(self.js(f"{la}.dataset.compare"), "equal")
        self.assertIn("not proof of no side effect", self.js(f"{la}.textContent"))
        self.assertEqual(self.js(f"{la}.dataset.linked"), "0")  # equal hashes, no record: never inferred
        lb = f"{row(OP('b'))}.querySelector('[data-testid=op-lineage]')"
        self.assertEqual(self.js(f"{lb}.dataset.compare"), "different")
        self.assertEqual(self.js(f"{lb}.dataset.linked"), "1")  # exact join only; the prefix-similar id is not linked
        self.assertIn("not a live reading", self.js(f"{lb}.querySelector('[data-k=snapshot]').textContent"))
        lc = f"{row('eo_' + 'b' * 15 + 'c')}.querySelector('[data-testid=op-lineage]')"
        self.assertEqual(self.js(f"{lc}.querySelector('[data-k=op-id] code').textContent"), "eo_" + "b" * 15 + "c")
        self.assertEqual(self.js(f"{lc}.dataset.linked"), "0")
        self.assertEqual(self.js(f"{lc}.dataset.compare"), "unknown")
        self.assertEqual(self.js(f"{lc}.querySelector('[data-k=expected] code').textContent"), "unrecognised value")
        self.assertEqual(self.js(f"{lc}.querySelector('[data-k=result] code').textContent"), "unrecognised value")
        self.assertEqual(self.js(f"{lc}.querySelector('[data-k=timeline] code').textContent"), "not recorded")
        self.assertEqual(self.js(f"{lc}.querySelector('[data-k=finished] code').textContent"), "not finished or not recorded")
        self.assertEqual(self.js(f"{row('eo_' + 'b' * 15 + 'c')}.querySelector('.tag').textContent"), "mystery")
        ld = f"{row(OP('d'))}.querySelector('[data-testid=op-lineage]')"
        self.assertEqual(self.js(f"{ld}.querySelector('[data-k=timeline] code').textContent"), "<img src=x onerror=alert(1)>")
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=op-history] img').length"), 0)
        self.assertEqual(self.js(f"{ld}.querySelector('[data-k=expected] code').textContent"), "not recorded")
        self.assertFalse(self.js(f"!!{row(OP('d'))}.querySelector('[data-testid=revert]')"))  # failed placement: no revert
        recs = self.js("[...document.querySelectorAll('[data-testid=revision-history] [data-k=op] code')].map(c => c.textContent)")
        self.assertEqual(recs, [OP("b"), "unrecognised identifier", "no studio operation"])
        self.assertEqual(self.js("[...document.querySelectorAll('[data-testid=revision-history] [data-k=to] code')].map(c => c.textContent)"),
                         [H("2"), H("2"), "unrecognised value"])
        self.assertIn("3 revision record(s) returned", self.js("document.querySelector('[data-testid=revision-history-note]').textContent"))


if __name__ == "__main__":
    unittest.main()
