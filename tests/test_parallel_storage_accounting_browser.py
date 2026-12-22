"""CW-PARALLEL-STORAGE-ACCOUNTING-01 (docs/PARALLEL_STORAGE_ACCOUNTING.md SA1-SA12) in headless Chrome on the F4-C.2 harness pattern (real
server subprocess, fictional workspaces A and B). Board pictures: real HTTP upload route, synthetic PNG bytes. References: F4-C.1
`App.reference` STORE FIXTURE (rows + one synthetic frame file; no video is analysed). One `unknown.bin` in boards/ before the server
starts gives a real startup scan. Malformed responses are SYNTHETIC: built here and passed to the page helper in memory, never served.
CW-PARALLEL-STORAGE-ACCOUNTING-02 adds SC1-SC9 (S9-S12; S1 disk and notice, S7 cap). AUTHORED, NOT EXECUTED (source only, UNTESTED)."""
import json
import re
import sys
import unittest
from pathlib import Path
from urllib.parse import urlsplit

REPO_ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO_), str(REPO_ / "tests")]
from tests import test_f4c1 as T  # noqa: E402
from tests import test_f4c2_browser as B2  # noqa: E402
from tests.harness import CHROME, Client, Server  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402

UNKNOWN = b"123"
XSS = B2.XSS


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not Path(CHROME).exists():
            raise unittest.SkipTest("Google Chrome not installed")
        cls.a = a = T.App().seed()
        cls.refA = a.reference(a.A, a.pA, "spring.mp4")
        cls.refA2 = a.reference(a.A, a.pA2, "autumn.mp4")
        cls.refB = a.reference(a.B, a.pB, "coast-secret-name.mp4")
        (a.root / "boards").mkdir(exist_ok=True)
        (a.root / "boards" / "unknown.bin").write_bytes(UNKNOWN)  # measured by the real startup scan, never touched
        cls.server = Server(a.root)
        cls.c = Client(cls.server)
        cls.c.timeout = 30
        cls.c.login()
        for b, p, seed in ((a.A, a.pA, 1), (a.B, a.pB, 2)):  # real upload route: nonzero board_images in both workspaces
            st, _, out = cls.c.raw("POST", f"/api/brands/{b}/projects/{p}/board-images", B2.noisy(64, 40, seed),
                                   {"Origin": cls.server.origin, "X-CW-CSRF": cls.c.csrf, "Content-Type": "application/octet-stream",
                                    "X-CW-Filename": f"p{seed}.png", "X-CW-Authorisation": "confirmed"})
            assert st in (200, 201), out
        cls.br = Browser()
        cls.br.navigate(new_link(a.root))
        cls.br.wait("document.querySelector('#nav a') && document.body.dataset.workspace")

    @classmethod
    def tearDownClass(cls):
        cls.br.close()
        cls.server.stop()
        cls.a.close()

    def tearDown(self):
        self.js("location.hash = '#/projects'")
        self.br.wait_route("#/projects")

    def js(self, x):
        return self.br.eval(x)

    def text(self, sel="#main"):
        return self.js(f"(document.querySelector({json.dumps(sel)}) || {{innerText: ''}}).innerText")

    def attr(self, sel, k):
        return self.js(f"(document.querySelector({json.dumps(sel)}) || {{dataset: {{}}}}).dataset[{json.dumps(k)}] ?? null")

    def sent(self, n0):
        return [e["params"]["request"] for e in self.br.events[n0:] if e.get("method") == "Network.requestWillBeSent"]

    def storage(self, ws):
        """Switch to `ws` and open Storage through the app's own route; returns (requests sent, the actual response)."""
        n0 = self.route_n0 = len(self.br.events)
        self.js(f"switchWorkspace({json.dumps(ws)}, '#/storage')")
        self.br.wait_route("#/storage")
        self.br.wait("document.querySelector('[data-testid=storage-total]')")
        return self.sent(n0), self.c.call("GET", f"/api/storage?workspace={ws}")[1]

    def page_body(self, n0=0):
        """SC9: the body of the page's own last /api/storage response, read back through CDP (None if the browser no longer holds it)."""
        rid = [e["params"]["requestId"] for e in self.br.events[n0:] if e.get("method") == "Network.requestWillBeSent"
               and urlsplit(e["params"]["request"]["url"]).path == "/api/storage"]
        if not rid:
            return None
        try:
            return json.loads(self.br.send("Network.getResponseBody", {"requestId": rid[-1]})["body"])
        except Exception:  # noqa: BLE001 - CDPError when the body was evicted; the fallback below is stated, not silent
            return None


class Real(Base):
    def test_s1_three_parts_reconcile_and_scope(self):
        a = self.a
        reqs, s = self.storage(a.A)
        u = s["usage"]
        img = a.q("SELECT coalesce(sum(bytes), 0) FROM picture_files WHERE state='present'")[0][0]
        self.assertEqual(u["board_images"], img, "prerequisite: board images are present picture files")
        self.assertTrue(u["originals"] > 0 and u["analysis"] > 0 and u["board_images"] > 0, u)
        self.assertEqual(u["originals"] + u["analysis"] + u["board_images"], u["total"])
        self.assertEqual(self.attr("[data-testid=storage]", "usage"), "reconciled")
        for k in ("originals", "analysis", "board_images"):
            self.assertIn(f"({u[k]} bytes)", self.text(f"[data-st-legend={k}]"), f"SA3 exact bytes for {k}")
        self.assertIn("add up to the reported total, ", self.text("[data-testid=st-reconcile]"))
        self.assertIn(f"({u['total']} bytes)", self.text("[data-testid=st-reconcile]"))
        q = s["quota_bytes"]
        self.assertTrue(q > u["total"], "prerequisite: default quota not exceeded")
        widths = self.js("[...document.querySelectorAll('[data-testid=st-bar] [data-st-part]')].map(x => [x.dataset.stPart, parseFloat(x.style.width)])")
        self.assertEqual([k for k, _ in widths], ["originals", "analysis", "board_images"], "SA4 three labelled segments")
        for k, w in widths:
            self.assertAlmostEqual(w, u[k] / q * 100, places=6)
        self.assertIn("Moodboard picture files", self.js("document.querySelector('[data-testid=st-bar]').getAttribute('aria-label')"))
        self.assertEqual(self.attr("[data-testid=st-quota]", "over"), "false")
        self.assertIn(f"({q - u['total']} bytes) remaining", self.text("[data-testid=st-quota]"))
        # SA6: disk figures as reported, not an admission claim
        disk = self.text("[data-testid=st-disk]")
        own = self.page_body(self.route_n0)
        if own is not None:  # SC9: the page's own captured response, not a second volatile reading
            self.assertIn(f"({own['disk_free_bytes']} bytes)", disk)
            self.assertIn(f"({own['disk_reserve_bytes']} bytes)", disk)
        free, reserve = (int(x) for x in re.findall(r"\((\d+) bytes\)", self.text("[data-st-disk=free]"))[:2])
        margin = re.search(r"\((\d+) bytes\) (above|below) the reserve", self.text("[data-st-disk=free]"))
        self.assertIsNotNone(margin)
        self.assertEqual(int(margin.group(1)), abs(free - reserve), "SC9 internally consistent margin")
        self.assertEqual(margin.group(2), "above" if free >= reserve else "below")
        self.assertIn(f"({s['max_job_output_bytes']} bytes)", disk)  # a fixed configured limit, not volatile
        self.assertIn("not a guarantee", disk)
        # SA7: workspace rows are originals + analysis only; board images are not attributed to a workspace
        rows = {b["id"]: b for b in s["brands"]}
        self.assertEqual(self.js("[...document.querySelectorAll('[data-storage-ws]')].map(x => x.dataset.storageWs)"), [b["id"] for b in s["brands"]], "existing order kept")
        for bid, b in rows.items():
            self.assertIn(f"({b['original_bytes'] + b['analysis_bytes']} bytes)", self.text(f"[data-storage-ws={bid}] h3"))
        self.assertIn("not broken down by workspace", self.text())
        self.assertEqual((self.attr("[data-testid=st-ws-originals]", "match"), self.attr("[data-testid=st-ws-analysis]", "match")), ("match", "match"))
        self.assertEqual((self.attr("[data-testid=st-ws-projects-originals]", "match"), self.attr("[data-testid=st-ws-projects-analysis]", "match")), ("match", "match"), "SC5 real")
        # SA8: only the active workspace's references, exact scoped links
        want = {(p["id"], x["asset_id"]) for p in rows[a.A]["projects"] for x in p["assets"]}
        self.assertEqual({x["asset_id"] for x in (self.refA, self.refA2)}, {x for _, x in want})
        got = self.js("[...document.querySelectorAll('[data-storage-asset]')].map(x => [x.dataset.storageAsset, x.querySelector('a').getAttribute('href')])")
        self.assertEqual(sorted(got), sorted([aid, f"#/brand/{a.A}/project/{pid}/asset/{aid}"] for pid, aid in want))
        self.assertNotIn("coast-secret-name.mp4", self.text())
        self.assertEqual(rows[a.B]["projects"], [], "server already reduces other workspaces")
        # SA1: one storage GET for this route; other traffic is the app's existing route bookkeeping only
        calls = [(r["method"], urlsplit(r["url"]).path, urlsplit(r["url"]).query) for r in reqs]
        self.assertEqual([c for c in calls if c[1] == "/api/storage"], [("GET", "/api/storage", f"workspace={a.A}")])
        self.assertEqual([c for c in calls if c[0] != "GET" and c[1] != "/api/workspace-state"], [], calls)
        n1 = len(self.br.events)
        self.js("document.querySelector('[data-testid=st-legend]').textContent")  # reading the drawn page sends nothing
        self.assertEqual(self.sent(n1), [])
        # SA10: existing selectors and the notice
        self.assertEqual(self.text("[data-testid=no-delete]"), "Nothing is deleted automatically. Deleting references is not built yet.", "SC8")
        self.assertNotRegex(self.text("[data-testid=no-delete]"), r"(?i)remove|folder|free space|backup")

    def test_s2_switch_to_b_shows_only_b(self):
        a = self.a
        _, s = self.storage(a.B)
        got = self.js("[...document.querySelectorAll('[data-storage-asset]')].map(x => x.dataset.storageAsset)")
        self.assertEqual(got, [self.refB["asset_id"]])
        for x in (self.refA, self.refA2):
            self.assertNotIn(x["asset_id"], self.js("document.querySelector('main').innerHTML"))
        self.assertNotIn("spring.mp4", self.text())
        self.assertIn("active workspace", self.text(f"[data-storage-ws={a.B}] h3"))
        self.assertEqual(s["usage"], self.c.call("GET", f"/api/storage?workspace={a.A}")[1]["usage"], "global usage is not per workspace")

    def test_s3_real_startup_scan(self):
        a = self.a
        _, s = self.storage(a.A)
        sc = s["scan"]
        self.assertIn(("boards", "unknown.bin", len(UNKNOWN)), [(o["area"], o["name"], o["bytes"]) for o in sc["unaccounted"]])
        self.assertEqual(self.attr("[data-scan-at]", "scanAt"), sc["scanned_at"], "SA9 exact recorded instant")
        self.assertEqual(self.attr("[data-scan]", "scan"), "found")
        t = self.text("[data-testid=unaccounted]")
        self.assertIn("boards/unknown.bin", t)
        self.assertIn("Not a live scan and not part of the quota", t)
        self.assertIn(f"{len(sc['unaccounted'])} listed of {sc['unaccounted_count']} reported", t)
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=unaccounted] a').length"), 0, "never a link")
        self.assertEqual((a.root / "boards" / "unknown.bin").read_bytes(), UNKNOWN, "left untouched")


def good(ws, **over):
    """A well-formed SYNTHETIC response for workspace `ws` (never served)."""
    pid, aid = "pr_" + "1" * 16, "as_" + "2" * 16
    s = {"usage": {"originals": 1000, "analysis": 500, "board_images": 250, "total": 1750}, "quota_bytes": 10000,
         "disk_free_bytes": 9000, "disk_reserve_bytes": 2000, "max_job_output_bytes": 700,
         "brands": [{"id": ws, "name": "Synthetic A", "original_bytes": 1000, "analysis_bytes": 500,
                     "projects": [{"id": pid, "name": "P", "original_bytes": 1000, "analysis_bytes": 500,
                                   "assets": [{"asset_id": aid, "original_filename": "s.mp4", "original_bytes": 1000, "analysis_bytes": 500, "completed_jobs": 1, "jobs": 1}]}]}],
         "scan": {"scanned_at": "2026-12-21T00:00:00.000+00:00", "unaccounted": [], "unaccounted_count": 0, "unaccounted_bytes": 0}}
    s.update(over)
    return s


class Synthetic(Base):
    def show(self, resp):
        self.js(f"render(...storageView({json.dumps(resp)}))")
        return self.text()

    def setUp(self):
        self.storage(self.a.A)
        self.n0 = len(self.br.events)

    def tearDown(self):
        try:
            self.assertEqual(self.sent(self.n0), [], "SA1: drawing a response sends nothing")
        finally:
            super().tearDown()

    def test_s4_usage_states(self):
        A = self.a.A
        cases = [({"usage": {"originals": 1, "analysis": 1, "board_images": 1, "total": 4}}, "inconsistent"),
                 ({"usage": {"originals": -1, "analysis": 1, "board_images": 1, "total": 1}}, "unknown"),
                 ({"usage": {"originals": 1.5, "analysis": 1, "board_images": 1, "total": 3}}, "unknown"),
                 ({"usage": {"originals": "1", "analysis": 1, "board_images": 1, "total": 3}}, "unknown"),
                 ({"usage": {"originals": 2 ** 53, "analysis": 0, "board_images": 0, "total": 2 ** 53}}, "unknown"),
                 ({"usage": {"originals": 1, "analysis": 1, "total": 2}}, "unknown"),  # board_images missing
                 ({"usage": None}, "unknown")]
        for over, want in cases:
            with self.subTest(over=over):
                t = self.show(good(A, **over))
                self.assertEqual(self.attr("[data-testid=storage]", "usage"), want)
                self.assertEqual(self.js("document.querySelectorAll('[data-testid=st-bar]').length"), 0)
                self.assertEqual(self.attr("[data-testid=st-no-bar]", "reason"), want)
                self.assertNotIn("NaN", t)
                self.assertNotIn("Infinity", t)
        self.show(good(A, usage={"originals": 1, "analysis": 1, "board_images": 1, "total": 4}))
        self.assertIn("(3 bytes) but the reported total is", self.text("[data-testid=st-reconcile]"))
        self.show(good(A, usage={"originals": -1, "analysis": 1, "board_images": 1, "total": 1}))
        self.assertIn("unknown (no valid recorded value)", self.text("[data-st-legend=originals]"))
        self.assertEqual(self.text("[data-st-stat=originals] .stat-v"), "unknown", "never shown as 0")

    def test_s5_quota_and_disk(self):
        A = self.a.A
        self.show(good(A, quota_bytes=0, usage={"originals": 0, "analysis": 0, "board_images": 0, "total": 0}))
        self.assertEqual((self.attr("[data-testid=st-no-bar]", "reason"), self.attr("[data-testid=st-quota]", "over")), ("zero-quota", "false"))
        self.assertIn("0 KB (0 bytes)", self.text("[data-st-legend=originals]"), "valid zero is zero")
        self.show(good(A, quota_bytes=0))
        self.assertEqual(self.attr("[data-testid=st-quota]", "over"), "true")
        self.assertIn("over the quota by", self.text("[data-testid=st-quota]"))
        self.show(good(A, quota_bytes=1000))
        self.assertEqual((self.attr("[data-testid=st-bar]", "scale"), self.attr("[data-testid=st-quota]", "over")), ("usage", "true"))
        self.assertIn("(750 bytes)", self.text("[data-testid=st-quota]"))
        self.assertAlmostEqual(self.js("[...document.querySelectorAll('[data-st-part]')].reduce((t, x) => t + parseFloat(x.style.width), 0)"), 100, places=6)
        self.show(good(A, quota_bytes="10000"))
        self.assertEqual(self.attr("[data-testid=st-no-bar]", "reason"), "no-quota")
        self.show(good(A, disk_free_bytes=1500))
        d = self.text("[data-testid=st-disk]")
        self.assertIn("(500 bytes) below the reserve (deficit)", d)
        self.assertIn("not a guarantee", d)
        self.assertNotRegex(d, r"(?i)will be admitted\.|safe to run|can delete")
        self.show(good(A, disk_free_bytes=None))
        self.assertIn("margin above the reserve is unknown", self.text("[data-testid=st-disk]"))

    def test_s6_workspace_rows_and_scope(self):
        A, B = self.a.A, self.a.B
        r = good(A)
        r["brands"].append({"id": B, "name": "Synthetic B", "original_bytes": 1, "analysis_bytes": 0,
                            "projects": [{"id": "pr_" + "3" * 16, "name": "Leak", "original_bytes": 1, "analysis_bytes": 0,
                                          "assets": [{"asset_id": "as_" + "4" * 16, "original_filename": "other-workspace.mp4", "original_bytes": 1, "analysis_bytes": 0}]}]})
        t = self.show(r)
        self.assertNotIn("other-workspace.mp4", t)
        self.assertNotIn("as_" + "4" * 16, self.js("document.querySelector('main').innerHTML"))
        self.assertEqual(self.js("[...document.querySelectorAll('[data-storage-asset]')].map(x => x.dataset.storageAsset)"), ["as_" + "2" * 16])
        self.assertEqual(self.attr("[data-testid=st-ws-originals]", "match"), "differ", "1001 listed vs 1000 global")
        self.assertIn("no correction is assumed", self.text("[data-testid=st-ws-originals]"))
        r = good(A)
        r["brands"] += [{"id": B, "name": "dup 1", "original_bytes": 0, "analysis_bytes": 0}, {"id": B, "name": "dup 2", "original_bytes": 0, "analysis_bytes": 0},
                        {"id": "br_<b>x</b>", "name": XSS}, ["array"], {"id": "br_" + "5" * 16, "name": 7}]
        t = self.show(r)
        self.assertIn("5 workspace row(s) could not be read", t)
        self.assertNotIn("dup 1", t)
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=st-ws-originals]').length"), 0)
        self.assertTrue(self.js("!!document.querySelector('[data-testid=st-ws-unchecked]')"))
        r = good(A)
        r["brands"][0]["name"] = XSS
        r["brands"][0]["projects"][0]["assets"] += [{"asset_id": "as_bad\"><img src=x>", "original_filename": "bad.mp4"},
                                                    {"asset_id": "as_" + "6" * 16, "original_filename": XSS, "original_bytes": "9"}]
        t = self.show(r)
        self.assertEqual(self.js("document.querySelectorAll('main img, main b').length"), 0, "SA11 text only")
        self.assertIsNone(self.js("window.__pwned ?? null"))
        self.assertIn(XSS, t)
        self.assertNotIn("bad.mp4", t)
        self.assertEqual(self.js("[...document.querySelectorAll('[data-storage-asset] a')].map(x => x.getAttribute('href'))"),
                         [f"#/brand/{A}/project/{'pr_' + '1' * 16}/asset/{'as_' + '2' * 16}", f"#/brand/{A}/project/{'pr_' + '1' * 16}/asset/{'as_' + '6' * 16}"])
        self.assertIn("1 reference row(s) could not be read", t)
        self.js("state.ws = 'br_not-valid'")
        try:
            self.show(good(A))
            self.assertEqual(self.js("document.querySelectorAll('[data-storage-asset]').length"), 0, "invalid active id shows no detail")
        finally:
            self.js(f"state.ws = {json.dumps(A)}")
        self.show(good(A, brands={"not": "a list"}))
        self.assertTrue(self.js("!!document.querySelector('[data-testid=st-ws-unknown]')"))

    def test_s7_scan_states(self):
        A = self.a.A
        cases = [({"scan": None}, "missing"), ({"scan": ["x"]}, "malformed"),
                 ({"scan": {"scanned_at": "2026-12-21T00:00:00.000+00:00", "unaccounted": [], "unaccounted_count": 0, "unaccounted_bytes": 0}}, "empty"),
                 ({"scan": {"scanned_at": "2026-12-21T00:00:00.000+00:00", "unaccounted": [], "unaccounted_count": "0", "unaccounted_bytes": 0}}, "partial")]
        for over, want in cases:
            with self.subTest(want=want):
                self.show(good(A, **over))
                self.assertEqual(self.attr("[data-scan]", "scan"), want)
        r = good(A)
        del r["scan"]
        self.show(r)
        self.assertEqual(self.attr("[data-scan]", "scan"), "missing")
        listed = [{"area": "media", "name": f"x{i:03d}", "bytes": 10} for i in range(197)]
        bad = [{"area": "etc", "name": "passwd", "bytes": 1}, {"area": "boards", "name": "a\nb", "bytes": 1}, {"area": "boards", "name": "n", "bytes": -1}]
        self.show(good(A, scan={"scanned_at": "2026-02-30T00:00:00.000+00:00", "unaccounted": listed + bad, "unaccounted_count": 250, "unaccounted_bytes": 9999}))
        t = self.text("[data-testid=unaccounted]")
        self.assertEqual(self.attr("[data-scan-at]", "scanAt"), "unknown", "invalid calendar date")
        self.assertEqual(self.attr("[data-scan]", "scan"), "partial", "SC7 invalid timestamp is never found/empty")
        self.assertIn("197 listed (3 entry(ies) could not be read and are not shown) of 250 reported", t)
        self.assertIn("(1970 bytes) of ", t)
        self.assertIn("(9999 bytes) reported", t)
        self.assertNotIn("passwd", t)
        for ts in ("2026-12-21T00:00:00Z", "2026-12-21T00:00:00.000+08:00", "2026-12-21 00:00:00.000+00:00", "2026-12-21T24:00:00.000+00:00"):
            self.show(good(A, scan={**good(A)["scan"], "scanned_at": ts}))
            self.assertEqual(self.attr("[data-scan-at]", "scanAt"), "unknown", ts)

    def test_s9_identity_before_payload(self):
        """SC1/SC2: duplicates are excluded before name/payload filtering, references unique across the active workspace."""
        A, B = self.a.A, self.a.B
        p1, p2, a1, a2 = "pr_" + "1" * 16, "pr_" + "7" * 16, "as_" + "2" * 16, "as_" + "8" * 16
        r = good(A)
        r["brands"].append({"id": A, "name": 5})  # malformed duplicate of the active workspace id
        t = self.show(r)
        self.assertEqual(self.js("document.querySelectorAll('[data-storage-ws], [data-storage-asset]').length"), 0, "both rows sharing the id are excluded")
        self.assertIn("2 workspace row(s) could not be read", t)
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=st-ws-originals]').length"), 0)
        self.assertTrue(self.js("!!document.querySelector('[data-testid=st-ws-unchecked]')"))
        self.assertNotIn("No references", t)
        r = good(A)
        r["brands"].append({"id": B, "name": "B", "original_bytes": 0, "analysis_bytes": 0, "projects": []})
        r["brands"].append({"id": B})  # malformed duplicate of a valid other workspace
        self.show(r)
        self.assertEqual(self.js("[...document.querySelectorAll('[data-storage-ws]')].map(x => x.dataset.storageWs)"), [A])
        r = good(A)
        r["brands"][0]["projects"].append({"id": p1})  # malformed duplicate project id
        t = self.show(r)
        self.assertEqual(self.js("document.querySelectorAll('[data-st-project], [data-storage-asset]').length"), 0)
        self.assertIn("2 project row(s) could not be read", t)
        self.assertTrue(self.js("!!document.querySelector('[data-testid=st-ws-projects-unchecked]')"))
        r = good(A)
        pr = r["brands"][0]["projects"]
        pr[0]["assets"].append({"asset_id": a1})  # malformed duplicate reference id in the same project
        self.show(r)
        self.assertEqual(self.js("document.querySelectorAll('[data-storage-asset]').length"), 0)
        self.assertEqual(self.attr("[data-testid=st-project-unchecked]", "testid"), "st-project-unchecked")
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=st-project-originals]').length"), 0)
        r = good(A)
        pr = r["brands"][0]["projects"]
        pr.append({"id": p2, "name": "Q", "original_bytes": 1000, "analysis_bytes": 500, "assets": [dict(pr[0]["assets"][0]), {"asset_id": a2, "original_filename": "keep.mp4", "original_bytes": 0, "analysis_bytes": 0}]})
        r["brands"][0]["original_bytes"], r["brands"][0]["analysis_bytes"] = 2000, 1000
        t = self.show(r)
        self.assertEqual(self.js("[...document.querySelectorAll('[data-storage-asset] a')].map(x => x.getAttribute('href'))"),
                         [f"#/brand/{A}/project/{p2}/asset/{a2}"], "SC2 the id in two projects gets no link at all")
        self.assertNotIn(a1, self.js("document.querySelector('main').innerHTML"))
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=st-asset-bad]').length"), 2)

    def test_s10_missing_vs_empty_and_reconciliation(self):
        """SC3/SC4/SC5."""
        A = self.a.A
        t = self.show(good(A, brands=[]))
        self.assertTrue(self.js("!!document.querySelector('[data-testid=st-ws-empty]')"))
        self.assertEqual(self.attr("[data-testid=st-ws-originals]", "match"), "differ", "valid empty list against 1000 global originals")
        self.assertEqual(self.attr("[data-testid=st-ws-analysis]", "match"), "differ")
        self.show(good(A, brands=[], usage={"originals": 0, "analysis": 0, "board_images": 250, "total": 250}))
        self.assertEqual((self.attr("[data-testid=st-ws-originals]", "match"), self.attr("[data-testid=st-ws-analysis]", "match")), ("match", "match"))
        t = self.show(good(A, brands=[{"id": 1}, None, "x"]))
        self.assertIn("3 workspace row(s) could not be read", t)
        self.assertTrue(self.js("!!document.querySelector('[data-testid=st-ws-none-readable]')"))
        self.assertNotIn("No references", t)
        self.assertNotIn("no references are listed", t)
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=st-ws-originals]').length"), 0)
        for v in (None, "x", {"0": 1}):
            with self.subTest(projects=v):
                r = good(A)
                if v is None:
                    del r["brands"][0]["projects"]
                else:
                    r["brands"][0]["projects"] = v
                t = self.show(r)
                self.assertTrue(self.js("!!document.querySelector('[data-testid=st-project-unknown]')"))
                self.assertEqual(self.js("document.querySelectorAll('[data-testid=st-ws-projects-originals], [data-testid=st-project-originals]').length"), 0)
                self.assertNotIn("No projects listed", t)
            with self.subTest(assets=v):
                r = good(A)
                if v is None:
                    del r["brands"][0]["projects"][0]["assets"]
                else:
                    r["brands"][0]["projects"][0]["assets"] = v
                self.show(r)
                self.assertTrue(self.js("!!document.querySelector('[data-testid=st-asset-unknown]')"))
                self.assertEqual(self.js("document.querySelectorAll('[data-testid=st-project-originals]').length"), 0, "no matched zero")
        r = good(A)
        r["brands"][0]["original_bytes"] = 1200  # active project subtotal mismatch (1000 listed in projects)
        self.show(r)
        self.assertEqual(self.attr("[data-testid=st-ws-projects-originals]", "match"), "differ")
        self.assertEqual(self.attr("[data-testid=st-ws-projects-analysis]", "match"), "match")
        r = good(A)
        r["brands"][0]["projects"][0]["original_bytes"] = "1000"
        self.show(r)
        self.assertEqual(self.attr("[data-testid=st-ws-projects-originals]", "match"), "unknown")
        r = good(A)
        r["brands"][0]["projects"] = []
        r["brands"][0]["original_bytes"] = r["brands"][0]["analysis_bytes"] = 0
        r["usage"] = {"originals": 0, "analysis": 0, "board_images": 0, "total": 0}
        self.show(r)
        self.assertTrue(self.js("!!document.querySelector('[data-testid=st-project-empty]')"))
        self.assertEqual(self.attr("[data-testid=st-ws-projects-originals]", "match"), "match", "valid zero is zero")

    def test_s11_scan_cap_and_mismatch(self):
        """SC6/SC7."""
        A = self.a.A
        ts = "2026-12-21T00:00:00.000+00:00"
        many = [{"area": "media", "name": f"y{i:03d}", "bytes": 1} for i in range(205)]
        t = self.show(good(A, scan={"scanned_at": ts, "unaccounted": many, "unaccounted_count": 205, "unaccounted_bytes": 205}))
        self.assertEqual(self.attr("[data-scan-overflow]", "scanOverflow"), "5")
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=unaccounted] li').length"), 200, "SC6 at most 200 shown")
        self.assertNotIn("y200", t)
        self.assertEqual(self.attr("[data-scan]", "scan"), "found", "200 of 205 listed is consistent")
        cases = [({"unaccounted": [], "unaccounted_count": 0, "unaccounted_bytes": 0, "scanned_at": "bad"}, "partial"),
                 ({"unaccounted": "x", "unaccounted_count": 0, "unaccounted_bytes": 0, "scanned_at": ts}, "partial"),
                 ({"unaccounted": [], "unaccounted_bytes": 0, "scanned_at": ts}, "partial"),
                 ({"unaccounted": [{"area": "media", "name": "a", "bytes": 1}] * 3, "unaccounted_count": 2, "unaccounted_bytes": 9, "scanned_at": ts}, "mismatch"),
                 ({"unaccounted": [{"area": "media", "name": "a", "bytes": 50}], "unaccounted_count": 1, "unaccounted_bytes": 9, "scanned_at": ts}, "mismatch"),
                 ({"unaccounted": [{"area": "media", "name": "a", "bytes": 5}], "unaccounted_count": 1, "unaccounted_bytes": 9, "scanned_at": ts}, "mismatch"),
                 ({"unaccounted": [], "unaccounted_count": 2, "unaccounted_bytes": 9, "scanned_at": ts}, "mismatch"),
                 ({"unaccounted": [], "unaccounted_count": 0, "unaccounted_bytes": 9, "scanned_at": ts}, "mismatch"),
                 ({"unaccounted": [{"area": "media", "name": "e", "bytes": 0}], "unaccounted_count": 1, "unaccounted_bytes": 0, "scanned_at": ts}, "found"),
                 ({"unaccounted": [{"area": "etc", "name": "e", "bytes": 1}], "unaccounted_count": 1, "unaccounted_bytes": 1, "scanned_at": ts}, "found"),
                 ({"unaccounted": [], "unaccounted_count": 0, "unaccounted_bytes": 0, "scanned_at": ts}, "empty")]
        for sc, want in cases:
            with self.subTest(sc=sc):
                t = self.show(good(A, scan=sc))
                self.assertEqual(self.attr("[data-scan]", "scan"), want)
                if want != "empty":
                    self.assertNotIn("None found", t)
        self.show(good(A, scan=cases[0][0]))
        self.assertIn("not confirmed as none", self.text("[data-testid=unaccounted]"))
        self.show(good(A, scan=cases[1][0]))
        self.assertIn("listed total is unknown", self.text("[data-testid=unaccounted]"))
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=unaccounted] a').length"), 0)

    def test_s12_scope_stable_and_notice(self):
        """Stable A/B scope with valid rows; SC8 notice on synthetic responses too."""
        A, B = self.a.A, self.a.B
        r = good(A)
        r["brands"].append({"id": B, "name": "B", "original_bytes": 0, "analysis_bytes": 0, "projects": []})
        self.show(r)
        self.assertEqual(self.js("[...document.querySelectorAll('[data-storage-ws]')].map(x => x.dataset.storageWs)"), [A, B], "order kept")
        self.assertEqual(self.js("[...document.querySelectorAll('[data-storage-asset]')].map(x => x.dataset.storageAsset)"), ["as_" + "2" * 16])
        self.js(f"state.ws = {json.dumps(B)}")
        try:
            self.show(r)
            self.assertEqual(self.js("document.querySelectorAll('[data-storage-asset]').length"), 0, "B active: A's detail is not shown")
        finally:
            self.js(f"state.ws = {json.dumps(A)}")
        self.assertEqual(self.text("[data-testid=no-delete]"), "Nothing is deleted automatically. Deleting references is not built yet.")

    def test_s8_unreadable_response(self):
        for resp in (None, [], "x", 3):
            with self.subTest(resp=resp):
                t = self.show(resp)
                self.assertTrue(self.js("!!document.querySelector('[data-testid=st-unreadable]')"))
                self.assertEqual(self.js("document.querySelectorAll('[data-testid=storage-total]').length"), 0)
                self.assertNotRegex(t, r"\b0 KB\b")


if __name__ == "__main__":
    unittest.main(verbosity=2)
