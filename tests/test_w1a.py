"""W1a acceptance tests (criteria: docs/W1A_ACCEPTANCE.md). Drives the real server over HTTP.

Run: python3 -m unittest discover -s tests -v
All data is FICTIONAL.
"""
import copy
import json
import os
import re
import shutil
import signal
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import CHROME, REPO, Client, Server, chrome  # noqa: E402
import fictional as F  # noqa: E402

BRAND_KEYS = ["name", "description", "story", "mission", "values", "audience", "positioning", "palette",
              "typography", "tone_of_voice", "creative_preferences", "content_pillars"]


def dump(db):
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        return "\n".join(c.iterdump())
    finally:
        c.close()


def expect_palette(p):
    return [{"name": x["name"], "hex": x["hex"].upper(), "role": x.get("role", "")} for x in p]


class A1Startup(unittest.TestCase):
    def test_a01_documented_command_starts_serves_and_stops(self):
        with tempfile.TemporaryDirectory() as d:
            s = Server(d)
            try:
                self.assertLess(s.startup_seconds, 5)
                self.assertIn("127.0.0.1 only", "".join(s.lines))
                c = Client(s)
                hdrs = c.login()
                self.assertIn("HttpOnly", hdrs["Set-Cookie"])
                self.assertIn("SameSite=Strict", hdrs["Set-Cookie"])
                status, h, body = c.raw("GET", "/")
                self.assertEqual(status, 200)
                self.assertIn(b"Content Warrior", body)
                # single-use launch code
                c2 = Client(s)
                from urllib.parse import urlsplit
                u = urlsplit(s.url)
                self.assertEqual(c2.raw("GET", f"{u.path}?{u.query}")[0], 403)
                # listening on loopback only
                out = subprocess.run(["lsof", "-nP", "-a", "-p", str(s.pid), "-iTCP", "-sTCP:LISTEN"],
                                     capture_output=True, text=True).stdout
                self.assertIn(f"127.0.0.1:{s.port}", out)
                self.assertNotIn("*:", out)
            finally:
                t0 = time.time()
                code = s.stop(signal.SIGINT)
            self.assertEqual(code, 0)
            self.assertLess(time.time() - t0, 5)
            self.assertTrue((Path(d) / "cw.sqlite3").exists())
            self.assertEqual(os.stat(Path(d) / "cw.sqlite3").st_mode & 0o077, 0, "db must be private")

    def test_a01_refuses_non_loopback_host(self):
        with tempfile.TemporaryDirectory() as d:
            r = subprocess.run([sys.executable, "-m", "cw", "--data-dir", d, "--host", "0.0.0.0", "--port", "0"],
                               cwd=REPO, capture_output=True, text=True, timeout=10)
            self.assertEqual(r.returncode, 2)
            self.assertIn("127.0.0.1 only", r.stderr)

    def test_a01_refuses_busy_port_without_killing(self):
        blocker = socket.socket()
        blocker.bind(("127.0.0.1", 0))
        blocker.listen(1)
        port = blocker.getsockname()[1]
        try:
            with tempfile.TemporaryDirectory() as d:
                r = subprocess.run([sys.executable, "-m", "cw", "--data-dir", d, "--port", str(port)],
                                   cwd=REPO, capture_output=True, text=True, timeout=10)
            self.assertEqual(r.returncode, 2)
            self.assertIn("nothing was stopped", r.stderr)
            self.assertEqual(blocker.fileno() >= 0, True)  # our listener is untouched
        finally:
            blocker.close()


class Workflow(unittest.TestCase):
    """A2–A10 against one server and one data directory, in order."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="cw-w1a-")
        cls.db = Path(cls.tmp) / "cw.sqlite3"
        cls.server = Server(cls.tmp)
        cls.c = Client(cls.server)
        cls.c.login()
        cls.ids = {}
        cls.stderr_log = ""

    @classmethod
    def tearDownClass(cls):
        cls.server.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def call(self, *a, **k):
        return self.c.call(*a, **k)

    def restart(self):
        self.assertEqual(self.server.stop(signal.SIGINT), 0)
        type(self).stderr_log += getattr(self.server, "tail", "")
        type(self).server = Server(self.tmp)
        type(self).c = Client(self.server)

    # ---------- A2 ----------
    def test_a02_two_brands(self):
        s1, a = self.call("POST", "/api/brands", F.HALDEN)
        s2, b = self.call("POST", "/api/brands", F.NORTHBOUND)
        self.assertEqual((s1, s2), (201, 201), (a, b))
        self.assertNotEqual(a["id"], b["id"])
        for brand in (a, b):
            self.assertRegex(brand["id"], r"^br_[0-9a-f]{16}$")
        self.ids.update(A=a["id"], B=b["id"])
        _, got = self.call("GET", f"/api/brands/{a['id']}")
        self.assertEqual(got["name"], F.HALDEN["name"])
        _, lst = self.call("GET", "/api/brands")
        self.assertEqual({x["id"] for x in lst["brands"]}, {a["id"], b["id"]})

    # ---------- A3 ----------
    def test_a03_edit_and_retrieve_all_fields(self):
        A = self.ids["A"]
        _, cur = self.call("GET", f"/api/brands/{A}")
        for k in BRAND_KEYS:
            exp = expect_palette(F.HALDEN[k]) if k == "palette" else (
                [{**t, "notes": t.get("notes", "")} for t in F.HALDEN[k]] if k == "typography" else F.HALDEN[k])
            self.assertEqual(cur[k], exp, k)
        edit = copy.deepcopy(F.HALDEN)
        edit.update(story=F.HALDEN["story"] + " Edited.", values=F.HALDEN["values"] + ["Local clay"],
                    palette=F.HALDEN["palette"][:4] + [{"name": "Moss", "hex": "#5a6b3c", "role": "seasonal"}],
                    typography=[{"role": "Headline", "family": "Charter", "notes": ""}],
                    tone_of_voice="Calm and specific.", content_pillars=F.HALDEN["content_pillars"][:2],
                    audience="Edited audience.", positioning="Edited positioning.", mission="Edited mission.",
                    creative_preferences="Edited prefs.", description="FICTIONAL. Edited description.")
        s, r = self.call("PUT", f"/api/brands/{A}", {**edit, "version": cur["version"]})
        self.assertEqual(s, 200, r)
        self.assertEqual(r["brand"]["version"], cur["version"] + 1)
        _, got = self.call("GET", f"/api/brands/{A}")
        for k in BRAND_KEYS:
            exp = expect_palette(edit[k]) if k == "palette" else edit[k]
            self.assertEqual(got[k], exp, k)
        # stale edit is rejected and overwrites nothing
        before = dump(self.db)
        s, r = self.call("PUT", f"/api/brands/{A}", {"tone_of_voice": "STALE", "version": cur["version"]})
        self.assertEqual(s, 409, r)
        self.assertEqual(dump(self.db), before)
        # revision keeps previous values
        _, rev = self.call("GET", f"/api/brands/{A}/revisions")
        self.assertEqual(len(rev["revisions"]), 1)
        self.assertEqual(rev["revisions"][0]["previous_values"]["tone_of_voice"], F.HALDEN["tone_of_voice"])
        self.assertIn("palette", rev["revisions"][0]["changed_fields"])

    def test_a03b_approved_decisions_are_locked(self):
        A, B = self.ids["A"], self.ids["B"]
        s, d1 = self.call("POST", f"/api/brands/{A}/decisions", {
            "title": "Logo stays hand-drawn", "decision": "Keep the hand-drawn wordmark; no geometric redraw.",
            "rationale": "Matches the made-by-hand positioning.", "status": "approved"})
        self.assertEqual(s, 201, d1)
        self.assertEqual(d1["status"], "approved")
        s, d2 = self.call("POST", f"/api/brands/{A}/decisions", {"title": "Use Moss seasonally",
                                                                  "decision": "Moss only for spring."})
        self.assertEqual((s, d2["status"]), (201, "proposed"))
        s, d2b = self.call("PUT", f"/api/brands/{A}/decisions/{d2['id']}", {"decision": "Moss for spring and autumn."})
        self.assertEqual((s, d2b["decision"]), (200, "Moss for spring and autumn."))
        s, d2c = self.call("POST", f"/api/brands/{A}/decisions/{d2['id']}/transition", {"action": "approve"})
        self.assertEqual((s, d2c["status"]), (200, "approved"))
        before = dump(self.db)
        for method, path, body in [
            ("PUT", f"/api/brands/{A}/decisions/{d1['id']}", {"decision": "silently changed"}),
            ("POST", f"/api/brands/{A}/decisions/{d1['id']}/transition", {"action": "withdraw"}),
            ("POST", f"/api/brands/{A}/decisions/{d1['id']}/transition", {"action": "approve"}),
            ("DELETE", f"/api/brands/{A}/decisions/{d1['id']}", None),
        ]:
            s, r = self.call(method, path, body)
            self.assertIn(s, (405, 409), (method, path, r))
        self.assertEqual(dump(self.db), before)
        # DB layer refuses too (bypassing the API)
        con = sqlite3.connect(self.db)
        con.execute("PRAGMA foreign_keys=ON")
        for sql in ["UPDATE decisions SET decision='x' WHERE id=?", "DELETE FROM decisions WHERE id=?",
                    "UPDATE decisions SET status='withdrawn' WHERE id=?"]:
            with self.assertRaises(sqlite3.IntegrityError, msg=sql):
                con.execute(sql, (d1["id"],))
        con.close()
        # explicit supersede
        s, d3 = self.call("POST", f"/api/brands/{A}/decisions", {
            "title": "Wordmark refined", "decision": "Hand-drawn wordmark, cleaned up for small sizes.",
            "status": "approved", "supersedes": d1["id"]})
        self.assertEqual(s, 201, d3)
        _, lst = self.call("GET", f"/api/brands/{A}/decisions")
        old = next(x for x in lst["decisions"] if x["id"] == d1["id"])
        self.assertEqual((old["status"], old["superseded_by"], old["decision"]),
                         ("superseded", d3["id"], d1["decision"]))
        s, d4 = self.call("POST", f"/api/brands/{B}/decisions", {"title": "Orange is the only accent",
                                                                  "decision": "Signal Orange only.", "status": "approved"})
        self.assertEqual(s, 201)
        self.ids.update(decA=d3["id"], decB=d4["id"], decA_old=d1["id"])

    # ---------- A4 ----------
    def test_a04_projects_per_brand(self):
        pa, pb = [], []
        for bid, plist, store in ((self.ids["A"], F.HALDEN_PROJECTS, pa), (self.ids["B"], F.NORTHBOUND_PROJECTS, pb)):
            for p in plist:
                s, r = self.call("POST", f"/api/brands/{bid}/projects", p)
                self.assertEqual(s, 201, r)
                store.append(r["id"])
        _, la = self.call("GET", f"/api/brands/{self.ids['A']}/projects")
        _, lb = self.call("GET", f"/api/brands/{self.ids['B']}/projects")
        self.assertEqual({p["id"] for p in la["projects"]}, set(pa))
        self.assertEqual({p["id"] for p in lb["projects"]}, set(pb))
        self.ids.update(pA=pa, pB=pb)
        s, r = self.call("PUT", f"/api/brands/{self.ids['A']}/projects/{pa[1]}", {"status": "active", "version": 1})  # W1b C1: version required
        self.assertEqual((s, r["status"]), (200, "active"))

    # ---------- A5 ----------
    def test_a05_briefs_persist_with_versions(self):
        A, p = self.ids["A"], self.ids["pA"][0]
        s, v1 = self.call("POST", f"/api/brands/{A}/projects/{p}/briefs", {**F.HALDEN_BRIEF, "base_version": 0})  # W1b C3
        self.assertEqual((s, v1["version"]), (201, 1), v1)
        v2body = {**F.HALDEN_BRIEF, "timeline": "Shoot week of 15 March; publish 29 March."}
        s, v2 = self.call("POST", f"/api/brands/{A}/projects/{p}/briefs", {**v2body, "base_version": 1})
        self.assertEqual((s, v2["version"]), (201, 2))
        _, lst = self.call("GET", f"/api/brands/{A}/projects/{p}/briefs")
        self.assertEqual([b["version"] for b in lst["briefs"]], [2, 1])
        self.assertEqual(lst["briefs"][1]["timeline"], F.HALDEN_BRIEF["timeline"])
        self.assertEqual(lst["briefs"][0]["timeline"], v2body["timeline"])
        s, _ = self.call("POST", f"/api/brands/{self.ids['B']}/projects/{self.ids['pB'][0]}/briefs",
                         {"objective": "Grow winter newsletter sign-ups (fictional).", "base_version": 0})
        self.assertEqual(s, 201)
        con = sqlite3.connect(self.db)
        with self.assertRaises(sqlite3.IntegrityError):
            con.execute("UPDATE briefs SET objective='x'")
        with self.assertRaises(sqlite3.IntegrityError):
            con.execute("DELETE FROM briefs")
        con.close()
        s, _ = self.call("PUT", "/api/founder-preferences", {"working_style": "Mornings for shoots (fictional).",
                                                             "taste_notes": "Natural light.", "review_preferences": ""})
        self.assertEqual(s, 200)

    # ---------- A6 ----------
    def snapshot(self, c):
        snap = {"brands": c.call("GET", "/api/brands")[1], "prefs": c.call("GET", "/api/founder-preferences")[1]}
        for b in snap["brands"]["brands"]:
            bid = b["id"]
            snap[bid] = {k: c.call("GET", f"/api/brands/{bid}{suf}")[1]
                         for k, suf in (("brand", ""), ("rev", "/revisions"), ("dec", "/decisions"), ("proj", "/projects"))}
            for p in snap[bid]["proj"]["projects"]:
                snap[bid][p["id"]] = c.call("GET", f"/api/brands/{bid}/projects/{p['id']}/briefs")[1]
        return snap

    def test_a06_survives_restart(self):
        before = self.snapshot(self.c)
        self.restart()
        self.c.login()
        after = self.snapshot(self.c)
        self.assertEqual(before, after)
        self.assertEqual(len(before["brands"]["brands"]), 2)

    # ---------- A7 ----------
    def test_a07_cross_brand_access_rejected(self):
        A, B = self.ids["A"], self.ids["B"]
        pB, pA = self.ids["pB"][0], self.ids["pA"][0]
        before = dump(self.db)
        cases = [
            ("GET", f"/api/brands/{A}/projects/{pB}", None, 404),
            ("PUT", f"/api/brands/{A}/projects/{pB}", {"name": "hijack", "version": 1}, 404),
            ("GET", f"/api/brands/{A}/projects/{pB}/briefs", None, 404),
            ("POST", f"/api/brands/{A}/projects/{pB}/briefs", {"objective": "hijack", "base_version": 0}, 404),
            ("PUT", f"/api/brands/{A}/decisions/{self.ids['decB']}", {"title": "hijack"}, 404),
            ("POST", f"/api/brands/{A}/decisions/{self.ids['decB']}/transition", {"action": "withdraw"}, 404),
            ("POST", f"/api/brands/{A}/decisions", {"title": "x", "decision": "x", "status": "approved",
                                                     "supersedes": self.ids["decB"]}, 404),
            ("GET", f"/api/brands/{B}/projects/{pA}", None, 404),
            ("POST", f"/api/brands/{A}/projects", {"name": "x", "brand_id": B}, 400),
            ("PUT", f"/api/brands/{A}/projects/{pA}", {"brand_id": B}, 400),
            ("PUT", f"/api/brands/{A}/decisions/{self.ids['decA']}", {"brand_id": B}, 400),
        ]
        for method, path, body, exp in cases:
            s, r = self.call(method, path, body)
            self.assertEqual(s, exp, (method, path, r))
            if method == "GET":
                self.assertNotIn(pB if A in path else pA, json.dumps(r))
        self.assertEqual(dump(self.db), before)
        con = sqlite3.connect(self.db)
        con.execute("PRAGMA foreign_keys=ON")
        with self.assertRaises(sqlite3.IntegrityError):
            con.execute("UPDATE projects SET brand_id=? WHERE id=?", (A, pB))
        with self.assertRaises(sqlite3.IntegrityError):
            con.execute("INSERT INTO briefs (project_id, brand_id, version, created_at) VALUES (?,?,99,'t')", (pB, A))
        with self.assertRaises(sqlite3.IntegrityError):
            con.execute("INSERT INTO decisions (id, brand_id, title, decision, status, supersedes, created_at, updated_at)"
                        " VALUES ('dc_00000000000000aa', ?, 't', 'd', 'approved', ?, 't', 't')", (A, self.ids["decB"]))
        with self.assertRaises(sqlite3.IntegrityError):
            con.execute("UPDATE decisions SET brand_id=? WHERE id=?", (A, self.ids["decB"]))
        con.close()
        self.assertEqual(dump(self.db), before)

    # ---------- A8 ----------
    def test_a08_malformed_and_malicious_inputs(self):
        A = self.ids["A"]
        _, cur = self.call("GET", f"/api/brands/{A}")
        o, csrf = self.server.origin, self.c.csrf
        good = {"Origin": o, "X-CW-CSRF": csrf, "Content-Type": "application/json"}
        J = lambda x: json.dumps(x).encode()  # noqa: E731
        cases = [  # (label, method, path, raw body, headers, expected status, use session)
            ("malformed json", "POST", "/api/brands", b'{"name": ', good, 400, True),
            ("non-object", "POST", "/api/brands", b"[]", good, 400, True),
            ("NaN", "POST", "/api/brands", b'{"name": NaN}', good, 400, True),
            ("wrong type", "POST", "/api/brands", J({"name": 5}), good, 400, True),
            ("unknown field", "POST", "/api/brands", J({"name": "x", "is_admin": True}), good, 400, True),
            ("empty name", "POST", "/api/brands", J({"name": "   "}), good, 400, True),
            ("overlong name", "POST", "/api/brands", J({"name": "x" * 121}), good, 400, True),
            ("overlong story", "POST", "/api/brands", J({"name": "x", "story": "s" * 10001}), good, 400, True),
            ("too many swatches", "POST", "/api/brands",
             J({"name": "x", "palette": [{"name": "c", "hex": "#000000"}] * 25}), good, 400, True),
            ("bad hex G", "POST", "/api/brands", J({"name": "x", "palette": [{"name": "c", "hex": "#12345G"}]}), good, 400, True),
            ("bad hex word", "POST", "/api/brands", J({"name": "x", "palette": [{"name": "c", "hex": "red"}]}), good, 400, True),
            ("css injection hex", "POST", "/api/brands",
             J({"name": "x", "palette": [{"name": "c", "hex": "#000;background:url(http://e)"}]}), good, 400, True),
            ("NUL char", "POST", "/api/brands", J({"name": "a\u0000b"}), good, 400, True),
            ("lone surrogate", "POST", "/api/brands", b'{"name": "a\\ud800b"}', good, 400, True),
            ("deep nesting", "POST", "/api/brands", b"[" * 30000 + b"]" * 30000, good, 400, True),
            ("bool version", "PUT", f"/api/brands/{A}", J({"version": True, "name": "x"}), good, 400, True),
            ("huge version", "PUT", f"/api/brands/{A}", J({"version": 10 ** 400, "name": "x"}), good, 409, True),
            ("sql in path id", "GET", f"/api/brands/br_1%27%20OR%20%271%27=%271", None, {}, 404, True),  # no route
            ("sql in path id 2", "GET", f"/api/brands/br_1%27%20OR%201--", None, {}, 400, True),
            ("sql id body", "POST", f"/api/brands/{A}/decisions",
             J({"title": "t", "decision": "d", "status": "approved", "supersedes": "dc_1' OR 1=1--"}), good, 400, True),
            ("traversal encoded", "GET", "/api/brands/..%2F..%2Fetc%2Fpasswd", None, {}, 400, True),
            ("traversal raw", "GET", "/api/brands/../../etc/passwd", None, {}, 404, True),
            ("static traversal", "GET", "/static/../store.py", None, {}, 404, True),
            ("wrong prefix id", "GET", f"/api/brands/{self.ids['pA'][0]}", None, {}, 400, True),
            ("oversized body", "POST", "/api/brands", J({"name": "x", "story": "s" * 70000}), good, 413, True),
            ("wrong content type", "POST", "/api/brands", J({"name": "x"}), {**good, "Content-Type": "text/plain"}, 415, True),
            ("form content type", "POST", "/api/brands", b"name=x",
             {**good, "Content-Type": "application/x-www-form-urlencoded"}, 415, True),
            ("chunked", "POST", "/api/brands", b"", {**good, "Transfer-Encoding": "chunked", "Content-Length": None}, 411, True),
            ("bad length", "POST", "/api/brands", b"{}", {**good, "Content-Length": "abc"}, 411, True),
            ("no session GET", "GET", "/api/brands", None, {}, 401, False),
            ("no session POST", "POST", "/api/brands", J({"name": "x"}), good, 401, False),
            ("missing origin", "POST", "/api/brands", J({"name": "x"}), {**good, "Origin": None}, 403, True),
            ("foreign origin", "POST", "/api/brands", J({"name": "x"}), {**good, "Origin": "http://evil.example"}, 403, True),
            ("null origin", "POST", "/api/brands", J({"name": "x"}), {**good, "Origin": "null"}, 403, True),
            ("missing csrf", "POST", "/api/brands", J({"name": "x"}), {**good, "X-CW-CSRF": None}, 403, True),
            ("wrong csrf", "POST", "/api/brands", J({"name": "x"}), {**good, "X-CW-CSRF": "x" * 43}, 403, True),
            ("foreign host GET", "GET", "/api/brands", None, {"Host": "evil.example:80"}, 421, True),
            ("rebinding host", "GET", "/", None, {"Host": f"attacker.example:{self.server.port}"}, 421, True),
            ("DELETE brand", "DELETE", f"/api/brands/{A}", None, good, 405, True),
        ]
        for label, method, path, body, headers, exp, sess in cases:
            before = dump(self.db)
            saved = self.c.cookie
            if not sess:
                self.c.cookie = None
            try:
                host = headers.get("Host")
                hdrs = {k: v for k, v in headers.items() if k != "Host"}
                status, h, out = self.c.raw(method, path, body, hdrs, host=host)
            finally:
                self.c.cookie = saved
            self.assertEqual(status, exp, f"{label}: {out[:200]!r}")
            self.assertLess(status, 500, label)
            self.assertEqual(dump(self.db), before, f"{label} changed the database")
        # forged session cookie
        self.c.cookie, saved = "forged" * 7, self.c.cookie
        try:
            self.assertEqual(self.c.call("GET", "/api/brands")[0], 401)
        finally:
            self.c.cookie = saved
        # SQL-looking text is stored as data and returned verbatim
        evil = "Robert'); DROP TABLE brands;-- (fictional)"
        s, r = self.call("POST", "/api/brands", {"name": evil, "description": "FICTIONAL injection probe"})
        self.assertEqual((s, r["name"]), (201, evil))
        self.assertEqual(self.call("GET", f"/api/brands/{r['id']}")[1]["name"], evil)
        self.assertEqual(len(self.call("GET", "/api/brands")[1]["brands"]), 3)
        self.ids["probe"] = r["id"]
        # security headers
        _, h, _ = self.c.raw("GET", "/")
        self.assertIn("script-src 'self'", h["Content-Security-Policy"])
        self.assertIn("frame-ancestors 'none'", h["Content-Security-Policy"])
        self.assertEqual(h["X-Content-Type-Options"], "nosniff")

    # ---------- A9 ----------
    def test_a09_navigation_matches_capabilities(self):
        _, caps = self.call("GET", "/api/capabilities")
        caps = caps["capabilities"]
        # W1.5 contract change (docs/W1_5_ACCEPTANCE.md): each workspace lists its future marketing office and
        # editing studio as honestly unavailable sections.
        self.assertEqual([c["label"] for c in caps], ["Creative partner", "Brand knowledge", "Projects", "References", "Moodboards",
                                                      "Creative consultation", "Production planning", "Production office",
                                                      "Marketing office", "Editing studio", "Production"])  # W1d, W1.5, W2-A; W4-B contract change: Production section
        status = {c["key"]: c["status"] for c in caps}
        self.assertEqual(status, {"partner": "partial", "brands": "available", "projects": "available",
                                  "references": "available", "consultation": "available", "deliverables": "available",
                                  "moodboards": "available",  # F4-C.2 contract change: the Moodboards section (docs/F4C2_ACCEPTANCE.md)
                                  "office": "available",  # W2-A contract change: the Production office section
                                  "marketing": "unavailable",
                                  "editing": "partial", "production": "partial"})  # W1d, W1.5; W4-B contract change; W3-B contract change: the Resolve bridge studio (docs/W3B_ACCEPTANCE.md)
        for c in caps:
            s, _ = self.call("GET", c["api"])
            self.assertEqual(s, 404 if c["status"] == "unavailable" else 200, c)
            s, _ = self.call("POST", c["api"], {})
            if c["status"] == "unavailable":
                self.assertEqual(s, 404, c)
        # W1e contract change (docs/W1E_ACCEPTANCE.md A12): the partner offers a MANUAL bridge; no model is connected.
        self.assertIn("none is by default, so messages are stored and not sent", caps[0]["detail"])  # W1f contract change
        self.assertIn("MANUAL AI bridge", caps[0]["detail"])

    # ---------- A10 ----------
    def test_a10_no_fake_ai_or_simulated_activity(self):
        for path in ("/api/chat", "/api/messages", "/api/partner/messages", "/api/generate", "/api/assistant",
                     "/api/activity", "/api/agents"):
            for m in ("GET", "POST"):
                self.assertEqual(self.call(m, path, {} if m == "POST" else None)[0], 404, (m, path))
        _, sess = self.call("GET", "/api/session")
        # W1f contract change: ai_runtime is the integrated runtime's real status; none is authorised here.
        self.assertEqual((sess["ai_runtime"]["mode"], sess["ai_runtime"]["integrated"], sess["ai_runtime"]["model_connected"]),
                         ("not_configured", False, False))
        self.assertEqual(sess["manual_bridge"]["mode"], "manual_bridge")
        forbidden = re.compile(r"setInterval|setTimeout|Math\.random|typing|is thinking|assistant_reply|"
                               r"fake|lorem|agent_activity|requestAnimationFrame|@keyframes|animation:", re.I)
        # W1c contract change (docs/W1C_ACCEPTANCE.md K16): a one-shot setTimeout is allowed only on a line
        # marked "// founder-started preview" (the illustrative sequence the founder plays). setInterval,
        # requestAnimationFrame and CSS animations stay forbidden everywhere.
        preview_ok = re.compile(r"\bsetTimeout\(.*// founder-started preview$")
        for f in sorted((REPO / "cw").rglob("*")):
            if f.suffix in (".py", ".js", ".html", ".css"):
                hits = [m.group(0) for line in f.read_text().splitlines() for m in forbidden.finditer(line)
                        if not (m.group(0) == "setTimeout" and preview_ok.search(line))]
                self.assertEqual(hits, [], f"{f.name}: {hits}")
        for name in ("app.js", "consult.js", "plan.js", "bridge.js", "moodboard.js", "moodlink.js"):  # F4-C.3: moodlink.js; W1d: plan.js added; W1e: bridge.js; F4-C.2: moodboard.js
            js = (REPO / "cw/web" / name).read_text()
            self.assertNotIn("innerHTML", js)
            self.assertNotIn("insertAdjacentHTML", js)
            self.assertNotIn("eval(", js)

    # ---------- A8/A9/A10 in a real browser ----------
    @unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
    def test_a12_browser_renders_real_data_safely(self):
        xss = '<img src=x onerror="document.title=\'pwned\'"><script>document.title=\'pwned2\'</script> (fictional)'
        s, b = self.call("POST", "/api/brands", {"name": xss[:120], "description": xss,
                                                 "palette": [{"name": "<b>x</b>", "hex": "#123456"}]})
        self.assertEqual(s, 201, b)
        # A fresh launch code is needed for the browser: restart the server (data persists).
        self.restart()
        prof = Path(self.tmp) / "chrome-profile"
        chrome(prof, self.server.url + "#/brands", "--dump-dom")  # redeems code; cookie kept in profile
        base = self.server.origin
        brand_dom = chrome(prof, f"{base}/#/brand/{b['id']}", "--dump-dom")
        list_dom = chrome(prof, f"{base}/#/brands", "--dump-dom")
        partner_dom = chrome(prof, f"{base}/#/partner?brand={self.ids['A']}&project={self.ids['pA'][0]}", "--dump-dom")
        refs_dom = chrome(prof, f"{base}/#/references?brand={self.ids['A']}&project={self.ids['pA'][0]}", "--dump-dom")
        for dom in (brand_dom, list_dom):
            self.assertIn("<title>Content Warrior</title>", dom)
            self.assertNotIn('<img src="x"', dom)
            self.assertNotIn("<script>document.title", dom)
            self.assertIn("&lt;img src=x onerror=", dom)
        self.assertIn("&lt;b&gt;x&lt;/b&gt;", brand_dom)
        # real data present (brand A's brief v2 and context)
        self.assertIn("Current: version 2", partner_dom)  # form values are DOM properties, not serialised
        self.assertIn("Calm and specific.", partner_dom)
        self.assertIn('data-testid="ai-unavailable"', partner_dom)
        # W1e contract change (A12/A14): the disabled conversation box is replaced by the labelled manual bridge panel.
        self.assertNotIn('id="partner-message"', partner_dom)
        self.assertIn('data-testid="runtime-status" data-mode="manual_bridge" data-integrated="false"', partner_dom)
        for key, st in (("partner", "partial"), ("brands", "available"), ("projects", "available"),
                        ("references", "available"), ("consultation", "available"), ("deliverables", "available")):  # W1d
            self.assertRegex(partner_dom, rf'data-cap="{key}" data-status="{st}"')
        # W1b: References is built; the page shows the upload zone and the honest measurement notice.
        self.assertIn('data-testid="dropzone"', refs_dom)
        self.assertIn("nothing here is AI interpretation", refs_dom)


    def test_z_no_server_errors_logged(self):
        """No request in the whole run produced a server-side exception (5xx)."""
        self.restart()
        self.c.login()
        log = self.stderr_log
        self.assertNotIn("Traceback", log)
        self.assertGreater(log.count("POST /api/brands"), 10)  # the log really captured the run


if __name__ == "__main__":
    unittest.main(verbosity=2)
