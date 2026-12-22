"""CW-PARALLEL-UPLOAD-RECEIPTS-01/02 (docs/PARALLEL_UPLOAD_RECEIPTS.md UR1-UR10, RC1-RC7) in headless Chrome on the F4-C.1 / storage harness
pattern (real server subprocess, fictional workspaces A and B). Upload and asset rows are a deterministic STORE FIXTURE written
directly to the database (one synthetic 16-byte file; no real upload or analysis is executed). Malformed responses are SYNTHETIC:
built here and passed to the page helper in memory, never served. AUTHORED, NOT EXECUTED (source only, UNTESTED)."""
import json
import sqlite3
import sys
import unittest
from pathlib import Path

REPO_ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO_), str(REPO_ / "tests")]
from cw import store as SM  # noqa: E402
from tests import test_f4c1 as T  # noqa: E402
from tests import test_f4c2_browser as B2  # noqa: E402
from tests.harness import CHROME, Client, Server  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402

XSS = B2.XSS
TS0, TS1 = "2026-12-21T00:00:00.000+00:00", "2026-12-21T00:00:05.000+00:00"


def up_row(c, uid, b, p, name, state, declared, received, error=None, asset=None, created=TS0, finished=None):
    c.execute("INSERT INTO uploads (id, brand_id, project_id, original_filename, declared_bytes, received_bytes, state, error, asset_id,"
              " created_at, finished_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)", (uid, b, p, name, declared, received, state, error, asset, created, finished))


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not Path(CHROME).exists():
            raise unittest.SkipTest("Google Chrome not installed")
        cls.a = a = T.App().seed()
        ref = a.reference(a.A, a.pA, "spring.mp4")  # asset row with its own upload_id (16 bytes), store fixture
        cls.asset, cls.up_done = ref["asset_id"], a.q("SELECT upload_id FROM assets WHERE id=?", ref["asset_id"])[0][0]
        cls.up_recv, cls.up_fail, cls.up_B = SM.new_id("up"), SM.new_id("up"), SM.new_id("up")
        c = sqlite3.connect(a.root / "cw.sqlite3", isolation_level=None)
        up_row(c, cls.up_done, a.A, a.pA, "spring.mp4", "completed", 16, 16, asset=cls.asset, created=TS0, finished=TS1)
        up_row(c, cls.up_fail, a.A, a.pA, XSS, "failed", 4000, 1200, error="interrupted: the application stopped during the upload",
               created="2026-12-21T00:01:00.000+00:00", finished="2026-12-21T00:01:02.000+00:00")
        c.close()
        cls.b_asset = T.App.reference(a, a.B, a.pB, "coast-secret-name.mp4")["asset_id"]
        cls.server = Server(a.root)  # startup recovery: nothing is receiving yet, so stored rows are unchanged
        c = sqlite3.connect(a.root / "cw.sqlite3", isolation_level=None)
        up_row(c, cls.up_recv, a.A, a.pA, "in-flight.mp4", "receiving", 9000, 0, created="2026-12-21T00:02:00.000+00:00")  # after startup
        up_row(c, cls.up_B, a.B, a.pB, "coast-secret-upload.mp4", "failed", 10, 0, error="refused", created=TS0, finished=TS1)
        c.close()
        cls.c = Client(cls.server)
        cls.c.timeout = 30
        cls.c.login()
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

    def sent(self, n0):
        return [e["params"]["request"] for e in self.br.events[n0:] if e.get("method") == "Network.requestWillBeSent"]

    def refs(self, ws, p):
        n0 = len(self.br.events)
        h = f"#/references?brand={ws}&project={p}"
        self.js(f"switchWorkspace({json.dumps(ws)}, {json.dumps(h)})")
        self.br.wait_route(h)
        self.br.wait("document.querySelector('[data-testid=upload-history] [data-ur-list]')")
        return self.sent(n0)


class Real(Base):
    def test_r1_receipts_states_bytes_and_link(self):
        a = self.a
        reqs = self.refs(a.A, a.pA)
        gets = [r["url"] for r in reqs if r["method"] == "GET" and "/uploads" in r["url"]]
        self.assertEqual(len(gets), 1, "UR1: the one existing uploads GET")
        ups = self.c.call("GET", f"/api/brands/{a.A}/projects/{a.pA}/uploads")[1]["uploads"]
        self.assertEqual(sorted(u["id"] for u in ups), sorted([self.up_done, self.up_fail, self.up_recv]), "prerequisite: fixture rows unchanged")
        self.assertEqual(self.js("[...document.querySelectorAll('[data-upload-state]')].map(x => x.dataset.uploadId)"), [u["id"] for u in ups], "UR2 returned order")
        self.assertEqual(self.js("document.querySelector('[data-ur-list]').dataset.urShown"), "3")
        done = f"[data-upload-id={self.up_done}]"
        self.assertEqual(self.js(f"document.querySelector('{done} [data-ur-asset]').getAttribute('href')"), f"#/brand/{a.A}/project/{a.pA}/asset/{self.asset}")
        self.assertIn("matched to the reference asset below. Not analysis and not approval", self.text(done))
        self.assertEqual(self.js(f"document.querySelector('{done} [data-ur-status]').dataset.urMatched"), "true", "RC1")
        self.assertIn("(16 bytes)", self.text(f"{done} [data-ur-bytes]"))
        self.assertIn(TS1, self.text(f"{done} [data-ur-time]"))
        rv = f"[data-upload-id={self.up_recv}]"
        self.assertIn("Not a promise of completion", self.text(rv))
        self.assertIn("not progress", self.text(f"{rv} [data-ur-bytes]"))
        self.assertEqual(self.js(f"document.querySelectorAll('{rv} a').length"), 0)
        self.assertNotIn("Nothing partial is kept", self.text("[data-testid=upload-history]"))
        fl = f"[data-upload-id={self.up_fail}]"
        self.assertIn("Recorded as failed: interrupted", self.text(fl))
        self.assertIn("(1200 bytes)", self.text(fl))
        self.assertIn(XSS, self.text(fl))
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=upload-history] img, [data-testid=upload-history] b').length"), 0, "UR9")
        self.assertIsNone(self.js("window.__pwned ?? null"))
        self.assertTrue(self.js(f"!!document.querySelector('[data-testid=ref-library] [data-asset=\"{self.asset}\"]')"), "UR10 library card kept")
        n0 = len(self.br.events)
        self.js("document.querySelector('[data-testid=upload-history] h3').click()")
        self.assertEqual([r for r in self.sent(n0) if r["method"] != "GET" or "/api/" in r["url"]], [], "UR1 panel interaction sends nothing")

    def test_r2_workspace_b_isolation(self):
        a = self.a
        self.refs(a.B, a.pB)
        t = self.text("[data-testid=upload-history]")
        self.assertIn("coast-secret-upload.mp4", t)
        for x in ("spring.mp4", "in-flight.mp4", self.up_done, self.asset):
            self.assertNotIn(x, t)
        self.assertEqual(self.js("document.querySelectorAll('[data-ur-asset]').length"), 0)
        self.refs(a.A, a.pA)
        self.assertNotIn("coast-secret", self.text("[data-testid=upload-history]"))


SB, SP, SP2 = "br_" + "b" * 16, "pr_" + "c" * 16, "pr_" + "d" * 16  # canonical synthetic scope (RC2)


def U(uid, state="completed", **kw):
    r = {"id": uid, "brand_id": SB, "project_id": SP, "original_filename": f"{uid}.mp4", "declared_bytes": 16, "received_bytes": 16,
         "state": state, "error": None, "asset_id": None, "created_at": TS0, "finished_at": TS1}
    r.update(kw)
    return r


def AS(aid, upload_id, **kw):
    r = {"id": aid, "brand_id": SB, "project_id": SP, "bytes": 16, "upload_id": upload_id}
    r.update(kw)
    return r


u1, u2, u3 = ("up_" + c * 16 for c in "123")
a1, a2 = ("as_" + c * 16 for c in "ab")


class Synthetic(Base):
    def setUp(self):
        self.refs(self.a.A, self.a.pA)
        self.n0 = len(self.br.events)

    def tearDown(self):
        try:
            self.assertEqual(self.sent(self.n0), [], "UR1: drawing a response sends nothing")
        finally:
            super().tearDown()

    def show(self, ups, assets, b=SB, p=SP):
        self.js(f"render(uploadHistory({json.dumps(ups)}, {json.dumps(assets)}, {json.dumps(b)}, {json.dumps(p)}))")
        return self.text("[data-testid=upload-history]")

    def ds(self, k):
        return self.js(f"document.querySelector('[data-ur-list]').dataset[{json.dumps(k)}]")

    def test_s1_missing_vs_empty_vs_invalid_only(self):
        self.assertIn("could not be read", self.show(None, []))
        self.assertEqual(self.ds("urList"), "unreadable")
        self.show({"uploads": []}, [])
        self.assertEqual(self.ds("urList"), "unreadable")
        self.assertIn("No upload records for this project.", self.show([], []))
        self.assertEqual(self.ds("urList"), "empty")
        self.assertEqual([self.ds(k) for k in ("urReturned", "urConsidered", "urShown", "urExcluded", "urOver")], ["0"] * 5, "RC5 explicit zeros")
        t = self.show([["x"], U("up_bad"), U(u1, state="paused")], [])
        self.assertEqual((self.ds("urList"), self.ds("urExcluded"), self.ds("urShown")), ("read", "3", "0"))
        self.assertNotIn("No upload records for this project.", t)

    def test_s2_link_only_for_consistent_pair(self):
        self.show([U(u1, asset_id=a1)], [AS(a1, u1)])
        self.assertEqual(self.js("document.querySelector('[data-ur-asset]').getAttribute('href')"), f"#/brand/{SB}/project/{SP}/asset/{a1}")
        for ups, assets, why in (
                ([U(u1, asset_id=a1)], [], "not in the library list"),
                ([U(u1, asset_id=a1)], None, "library list could not be read"),
                ([U(u1, asset_id=a1)], [AS(a1, u2)], "do not point at each other"),
                ([U(u1, asset_id=a1)], [AS(a1, u1, project_id=SP2)], "different scope"),
                ([U(u1, asset_id=a1)], [AS(a1, u1), AS(a1, u1)], "appears more than once"),
                ([U(u1, asset_id=a1)], [AS(a1, u1), {"id": a2, "upload_id": u1}], "do not point at each other"),
                ([U(u1, asset_id=a1), U(u2, state="failed", asset_id=a1)], [AS(a1, u1)], "more than one upload record"),
                ([U(u1, asset_id=a1), {"id": u2, "asset_id": a1}], [AS(a1, u1)], "more than one upload record"),
                ([U(u1, asset_id=a1, received_bytes=15)], [AS(a1, u1)], "recorded bytes differ"),
                ([U(u1, asset_id="as_<b>x</b>")], [], "no valid asset id"),
                ([U(u1, asset_id=a1)], [AS(a1, u1, bytes="16")], "asset bytes unknown"),
                ([U(u1, asset_id=a1, declared_bytes=None)], [AS(a1, u1)], "declared bytes unknown"),
                ([U(u1, asset_id=a1, declared_bytes=15)], [AS(a1, u1)], "recorded bytes differ"),
                ([U(u1, asset_id=a1, declared_bytes=0, received_bytes=0)], [AS(a1, u1, bytes=0)], "received bytes recorded as zero"),
                ([U(u1, asset_id=a1)], [{**AS(a1, u1), "upload_id": None}], "do not point at each other"),
                ([U(u1, asset_id=a1), {"x": 1, "asset_id": a1}], [AS(a1, u1)], "more than one upload record"),
                ([U(u1, asset_id=a1, finished_at=None)], [AS(a1, u1)], "finish time unknown or invalid"),
                ([U(u1, asset_id=a1, created_at="2026-13-01T00:00:00.000+00:00")], [AS(a1, u1)], "start time unknown or invalid"),
                ([U(u1, asset_id=a1, created_at=TS1, finished_at=TS0)], [AS(a1, u1)], "finished before it started"),
                ([U(u1, asset_id=a1, error="disk full")], [AS(a1, u1)], "failure reason is recorded on a completed upload")):
            with self.subTest(why=why):
                t = self.show(ups, assets)
                self.assertEqual(self.js("document.querySelectorAll('[data-ur-asset]').length"), 0)
                self.assertIn(why, t)
                self.assertIn("could not be matched", t, "RC1: no categorical completion")
                self.assertNotIn("file was stored", t)
                self.assertNotIn("failed", self.js("document.querySelector('[data-ur-status=completed]').textContent"), "no inferred failure")
                self.assertEqual(self.js("document.querySelector('[data-ur-status=completed]').dataset.urMatched"), "false")
        self.show([U(u1, state="failed", asset_id=a1)], [AS(a1, u1)])
        self.assertEqual(self.js("document.querySelectorAll('[data-ur-asset]').length"), 0, "failed never linked")
        self.assertIn("not completed; not linked", self.text("[data-testid=upload-history]"))

    def test_s3_duplicates_and_scope(self):
        t = self.show([U(u1), {"id": u1, "state": "bogus"}, U(u2, brand_id="OTHER", original_filename="other-ws.mp4"), U(u3)], [])
        self.assertEqual(self.js("[...document.querySelectorAll('[data-upload-state]')].map(x => x.dataset.uploadId)"), [u3])
        self.assertEqual(self.ds("urExcluded"), "3")
        self.assertNotIn("other-ws.mp4", t)

    def test_s4_bytes_times_and_flags(self):
        t = self.show([U(u1, declared_bytes=0, received_bytes=0, state="failed", error=None)], [])
        self.assertIn("Declared 0 KB (0 bytes)", t)
        self.assertIn("no reason recorded", t)
        for bad in (-1, 1.5, "16", None, 2 ** 53):
            with self.subTest(bad=bad):
                t = self.show([U(u1, state="failed", received_bytes=bad)], [])
                self.assertIn("received unknown", t)
                self.assertNotIn("NaN", t)
        self.show([U(u1, state="failed", declared_bytes=10, received_bytes=11)], [])
        self.assertIn("received is more than declared", self.text("[data-ur-flags]"))
        self.show([U(u1, state="receiving", finished_at=TS1, received_bytes=0)], [])
        self.assertIn("finish time is recorded on a receiving upload", self.text("[data-ur-flags]"))
        self.show([U(u1, state="failed", created_at=TS1, finished_at=TS0)], [])
        self.assertIn("finished before it started", self.text("[data-ur-flags]"))
        t = self.show([U(u1, state="failed", created_at="2026-02-30T00:00:00.000+00:00", finished_at="yesterday")], [])
        self.assertIn("Started unknown", t)
        self.assertIn("finished unknown", t)
        self.assertNotIn("Invalid Date", t)

    def test_s5_cap_and_order(self):
        ups = [U("up_" + f"{i:016x}", state="failed") for i in range(25)]
        t = self.show(ups, [])
        self.assertEqual((self.ds("urReturned"), self.ds("urShown")), ("25", "20"))
        self.assertIn("5 beyond the first 20 not shown", t)
        self.assertEqual(self.ds("urOver"), "5")
        self.assertEqual(self.js("[...document.querySelectorAll('[data-upload-state]')].map(x => x.dataset.uploadId)"), [u["id"] for u in ups[:20]])

    def test_s6_text_only(self):
        self.show([U(u1, state="failed", original_filename=XSS, error=XSS + "x" * 600)], [])
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=upload-history] img, [data-testid=upload-history] b').length"), 0)
        self.assertIsNone(self.js("window.__pwned ?? null"))
        self.assertLessEqual(len(self.text("[data-ur-status]")), len("Recorded as failed: ") + 500)

    def test_s7_scope_fails_closed(self):
        for b, p in (("B", "P"), (SB, "pr_C" + "c" * 15), (None, SP), (SB, ["pr_" + "c" * 16]), ({"toString": SB}, SP)):
            with self.subTest(b=b, p=p):
                t = self.show([U(u1, asset_id=a1)], [AS(a1, u1)], b, p)
                self.assertEqual(self.ds("urList"), "scope")
                self.assertEqual(self.js("document.querySelectorAll('[data-testid=upload-history] [data-upload-state], [data-testid=upload-history] a').length"), 0)
                self.assertNotIn(u1, t)
        t = self.show([U(u1, brand_id=["br_" + "b" * 16]), U(u2, id=None), {**U(u3), "id": ["up_" + "3" * 16]}], [])
        self.assertEqual((self.ds("urShown"), self.ds("urExcluded")), ("0", "3"), "type-coerced ids/scope are unreadable")

    def test_s8_received_zero_vs_unknown(self):
        for st in ("receiving", "failed"):
            with self.subTest(st=st):
                t = self.show([U(u1, state=st, received_bytes=0, finished_at=None if st == "receiving" else TS1, error="x" if st == "failed" else None)], [])
                self.assertIn("received 0 KB (0 bytes)", t)
                t = self.show([U(u1, state=st, received_bytes=None, finished_at=None if st == "receiving" else TS1)], [])
                self.assertIn("received unknown", t)
                self.assertEqual(self.js("document.querySelectorAll('[data-ur-asset]').length"), 0)
        t = self.show([U(u1, asset_id=a1, received_bytes=0, declared_bytes=0)], [AS(a1, u1)])
        self.assertIn("completed with zero bytes recorded", t)

    def test_s9_raw_bound_and_duplicates_beyond_cap(self):
        ups = [["bad"]] + [U("up_" + f"{i:016x}", state="failed") for i in range(1, 25)]
        self.show(ups, [])
        ids = self.js("[...document.querySelectorAll('[data-upload-state]')].map(x => x.dataset.uploadId)")
        self.assertEqual(ids, [u["id"] for u in ups[1:20]], "slot 21+ never drawn when an earlier slot is unreadable")
        self.assertEqual([self.ds(k) for k in ("urReturned", "urConsidered", "urShown", "urExcluded", "urOver")], ["25", "20", "19", "1", "5"])
        dup = [U(u1, asset_id=a1)] + [U("up_" + f"{i:016x}", state="failed") for i in range(1, 22)] + [U(u1, state="failed")]
        self.show(dup, [AS(a1, u1)])
        self.assertEqual(self.js(f"document.querySelectorAll('[data-upload-id={u1}]').length"), 0, "duplicate id beyond the cap still excludes")
        claim = [U(u1, asset_id=a1)] + [U("up_" + f"{i:016x}", state="failed") for i in range(1, 22)] + [{"id": "junk", "asset_id": a1}]
        t = self.show(claim, [AS(a1, u1)])
        self.assertEqual(self.js("document.querySelectorAll('[data-ur-asset]').length"), 0)
        self.assertIn("more than one upload record claims this asset", t)

    def test_s10_control_characters_and_length(self):
        self.show([U(u1, state="failed", original_filename="a\u202e\x00b\n" + XSS + "n" * 400, error="line1\nline2\x07" + "e" * 700)], [])
        name = self.text(f"[data-upload-id={u1}] strong")
        self.assertLessEqual(len(name), 200)
        self.assertNotIn("\x00", self.js(f"document.querySelector('[data-upload-id={u1}] strong').textContent"))
        self.assertNotIn("\x07", self.js("document.querySelector('[data-ur-status]').textContent"))
        self.assertLessEqual(len(self.js("document.querySelector('[data-ur-status]').textContent")), len("Recorded as failed: ") + 500)
        self.assertIsNone(self.js("window.__pwned ?? null"))


if __name__ == "__main__":
    unittest.main()
