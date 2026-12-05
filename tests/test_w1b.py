"""W1b acceptance tests (criteria: docs/W1B_ACCEPTANCE.md) against the real server process.

All brands are FICTIONAL. All media is SYNTHETIC: exp 005 fixtures plus files generated here with
ffmpeg (labelled). Fixture-based verification only.
"""
import hashlib
import json
import os
import re
import shutil
import signal
import socket
import sqlite3
import statistics
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import REPO, Client, Server  # noqa: E402

MEDIA = REPO / "experiments" / "005-reference-intelligence" / "media"
T1, T3, T4 = MEDIA / "t1_cuts_25.mp4", MEDIA / "t3_portrait_30.mp4", MEDIA / "t4_counter_2997.mp4"
TERMINAL = ("completed", "failed", "cancelled")


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def ff(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, args)], check=True)


def make_media(d):
    """Synthetic test files (labelled), generated locally with the installed ffmpeg."""
    d = Path(d)
    m = {}
    m["long"] = d / "synthetic_long_60s.mp4"  # long enough to observe processing, cancel and interrupt
    ff("-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=25:duration=60", "-f", "lavfi", "-i", "sine=frequency=440:duration=60",
       "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", "-shortest", m["long"])
    m["long2"] = d / "synthetic_long_b_40s.mp4"
    ff("-f", "lavfi", "-i", "mandelbrot=size=640x360:rate=25", "-t", "40", "-c:v", "libx264", "-preset", "ultrafast", m["long2"])
    m["audio_only"] = d / "synthetic_audio_only.m4a"
    ff("-f", "lavfi", "-i", "sine=frequency=440:duration=2", "-c:a", "aac", m["audio_only"])
    m["mkv"] = d / "synthetic.mkv"
    ff("-f", "lavfi", "-i", "testsrc2=size=320x180:rate=25:duration=2", "-c:v", "libx264", m["mkv"])
    m["rot"] = d / "synthetic_rot90.mp4"
    ff("-display_rotation", "90", "-i", T4, "-c", "copy", m["rot"])
    m["faststart_trunc"] = d / "synthetic_faststart_truncated.mp4"
    fs = d / "fs.mp4"
    ff("-i", T1, "-c", "copy", "-movflags", "+faststart", fs)
    m["faststart_trunc"].write_bytes(fs.read_bytes()[: fs.stat().st_size // 2])
    m["trunc"] = d / "truncated.mp4"
    m["trunc"].write_bytes(T1.read_bytes()[: T1.stat().st_size * 6 // 10])
    m["random"] = d / "random.mp4"
    m["random"].write_bytes(os.urandom(300_000))
    m["text"] = d / "notes.mp4"
    m["text"].write_bytes(b"This is a text file pretending to be a video.\n" * 200)
    m["fake_sig"] = d / "fake_ftyp.mp4"
    m["fake_sig"].write_bytes(b"\x00\x00\x00\x20ftypisom" + os.urandom(200_000))
    return m


def raw_upload(c, path, data, headers):
    """POST over a raw socket. The server may answer and close before the whole body is sent (that
    is the intended early refusal); the response is read after the send stops."""
    s = socket.create_connection(("127.0.0.1", c.server.port), timeout=60)
    hdr = {"Host": f"127.0.0.1:{c.server.port}", "Cookie": f"cw_session={c.cookie}", "Content-Length": str(len(data)), **headers}
    s.sendall((f"POST {path} HTTP/1.1\r\n" + "".join(f"{k}: {v}\r\n" for k, v in hdr.items()) + "\r\n").encode())
    try:
        for i in range(0, len(data), 1 << 20):
            s.sendall(data[i:i + (1 << 20)])
    except (BrokenPipeError, ConnectionResetError):
        pass
    buf = b""
    try:
        while True:
            chunk = s.recv(65536)
            if not chunk:
                break
            buf += chunk
            head, sep, body = buf.partition(b"\r\n\r\n")
            if sep:
                m = re.search(rb"Content-Length: (\d+)", head)
                if m and len(body) >= int(m.group(1)):
                    break
    except ConnectionResetError:
        pass
    s.close()
    head, _, body = buf.partition(b"\r\n\r\n")
    return int(head.split(b" ")[1]), body


class Base:
    @staticmethod
    def upload(c, b, p, path=None, data=None, name=None, headers=None, auth=True):
        data = data if data is not None else Path(path).read_bytes()
        from urllib.parse import quote
        h = {"Origin": c.server.origin, "X-CW-CSRF": c.csrf, "Content-Type": "application/octet-stream",
             "X-CW-Filename": quote(name or Path(path).name)}
        if auth:
            h["X-CW-Authorisation"] = "confirmed"
        h.update(headers or {})
        h = {k: v for k, v in h.items() if v is not None}
        st, out = raw_upload(c, f"/api/brands/{b}/projects/{p}/assets", data, h)
        try:
            return st, json.loads(out)
        except ValueError:
            return st, out

    @staticmethod
    def wait_job(c, b, p, jid, until=TERMINAL, timeout=120):
        t0 = time.time()
        while time.time() - t0 < timeout:
            _, j = c.call("GET", f"/api/brands/{b}/projects/{p}/jobs/{jid}")
            if j["state"] in until:
                return j
            time.sleep(0.1)
        raise AssertionError(f"job {jid} still {j['state']}")

    @staticmethod
    def wait_processing(c, b, p, jid, timeout=60):
        t0 = time.time()
        while time.time() - t0 < timeout:
            _, j = c.call("GET", f"/api/brands/{b}/projects/{p}/jobs/{jid}")
            if j["state"] == "processing" and j["stages_done"]:
                return j
            if j["state"] in TERMINAL:
                raise AssertionError(f"job finished before it could be observed: {j['state']}")
            time.sleep(0.05)
        raise AssertionError("never processing")

    @staticmethod
    def leftovers(d):
        return sorted(str(p.relative_to(d)) for p in (Path(d) / "partial").rglob("*"))


def group_gone(pgid):
    try:
        os.killpg(pgid, 0)  # existence check only: signal 0 sends nothing
        return False
    except ProcessLookupError:
        return True
    except PermissionError:  # macOS: only an unreaped zombie leader remains
        return False


class W1b(unittest.TestCase, Base):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="cw-w1b-")
        cls.mdir = tempfile.mkdtemp(prefix="cw-w1b-media-")
        cls.m = make_media(cls.mdir)
        cls.server = Server(cls.tmp)
        cls.c = Client(cls.server)
        cls.c.login()
        cls.log = ""
        c = cls.c
        cls.A = c.call("POST", "/api/brands", {"name": "Halden Ceramics (fictional)"})[1]["id"]
        cls.B = c.call("POST", "/api/brands", {"name": "Northbound Cycle Co. (fictional)"})[1]["id"]
        cls.pA = c.call("POST", f"/api/brands/{cls.A}/projects", {"name": "Spring reel (fictional)"})[1]["id"]
        cls.pA2 = c.call("POST", f"/api/brands/{cls.A}/projects", {"name": "Second project (fictional)"})[1]["id"]
        cls.pB = c.call("POST", f"/api/brands/{cls.B}/projects", {"name": "Winter (fictional)"})[1]["id"]
        cls.assets = {}

    @classmethod
    def tearDownClass(cls):
        cls.server.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)
        shutil.rmtree(cls.mdir, ignore_errors=True)

    def restart(self):
        self.assertEqual(self.server.stop(signal.SIGINT), 0)
        type(self).log += getattr(self.server, "tail", "")
        type(self).server = Server(self.tmp)
        cookie, csrf = self.c.cookie, self.c.csrf
        type(self).c = Client(self.server)
        self.c.cookie, self.c.csrf = cookie, csrf  # C4: the stored session survives the restart

    def dbdump(self):
        c = sqlite3.connect(f"file:{self.tmp}/cw.sqlite3?mode=ro", uri=True)
        try:
            return "\n".join(c.iterdump())
        finally:
            c.close()

    def asset_url(self, b, p, a):
        return f"/api/brands/{b}/projects/{p}/assets/{a}"

    # ---------- B1–B5 ----------
    def test_b01_b05_upload_analyse_and_store_unchanged(self):
        A, pA = self.A, self.pA
        for key, path in (("t1", T1), ("t3", T3), ("t4", T4), ("rot", self.m["rot"])):
            st, r = self.upload(self.c, A, pA, path)
            self.assertEqual(st, 201, r)
            a = r["asset"]
            self.assertEqual((a["brand_id"], a["project_id"]), (A, pA))  # B2
            self.assertEqual(a["sha256"], sha(path))  # B3
            self.assertEqual(a["original_filename"], Path(path).name)
            self.assertRegex(a["storage_name"], r"^original\.(mp4|mov)$")
            stored = Path(self.tmp) / "media" / a["id"] / a["storage_name"]
            self.assertEqual(stored.stat().st_mode & 0o777, 0o400)
            self.assertEqual(r["job"]["state"], "queued")
            j = self.wait_job(self.c, A, pA, r["job"]["id"])
            self.assertEqual(j["state"], "completed", j)
            self.assertEqual(j["stages_done"], ["probe", "frame_timestamps", "decode_measure", "detect_shots",
                                                "extract_frames", "audio", "evidence"])
            self.assertEqual(sha(stored), sha(path))  # unchanged after analysis
            type(self).assets[key] = a
        self.assertEqual(self.assets["rot"]["media"]["rotation"] % 180 != 0, True)
        self.assertEqual(self.assets["t3"]["media"]["display_width"], 720)
        # B4: evidence carries source ids and timestamps, and matches the module-level ground truth
        _, v = self.c.call("GET", self.asset_url(A, pA, self.assets["t1"]["id"]))
        ev = v["analysis"]["evidence"]
        self.assertTrue(all(e["source"]["asset_id"] == self.assets["t1"]["id"] and "t_start" in e and e["method"] for e in ev))
        self.assertEqual(len([e for e in ev if e["type"] == "hard_cut"]), 11)
        self.assertEqual(len([e for e in ev if e["type"] == "shot"]), 12)
        self.assertEqual(len([e for e in ev if e["type"] == "audio_silence"]), 1)
        # B5: every shot's thumbnail is that shot's representative frame, at the recorded timestamp
        frames = {e["value"]["frame"]: e for e in ev if e["type"] == "frame_image"}
        for s in (e for e in ev if e["type"] == "shot"):
            fi = frames[s["value"]["representative_frame"]]
            self.assertTrue(s["t_start"] <= fi["t_start"] < s["t_end"])
            st, h, img = self.c.raw("GET", f"{self.asset_url(A, pA, self.assets['t1']['id'])}/jobs/{v['analysis']['job_id']}/frames/{fi['value']['jpg']}")
            self.assertEqual((st, h["Content-Type"], img[:3]), (200, "image/jpeg", b"\xff\xd8\xff"))
        # duplicates in the same project are refused; nothing left behind
        st, r = self.upload(self.c, A, pA, T1)
        self.assertEqual(st, 409, r)
        self.assertEqual(self.leftovers(self.tmp), ["partial/jobs", "partial/uploads"])

    def test_b02_db_refuses_asset_in_other_brands_project(self):
        c = sqlite3.connect(f"{self.tmp}/cw.sqlite3")
        c.execute("PRAGMA foreign_keys=ON")
        with self.assertRaises(sqlite3.IntegrityError):
            c.execute("INSERT INTO assets (id, brand_id, project_id, original_filename, storage_name, container, bytes,"
                      " sha256, media, authorisation, authorised_at, upload_id, created_at) VALUES"
                      " ('as_0000000000000001', ?, ?, 'x', 'original.mp4', 'mp4', 1, ?, '{}', 'x', 'x', 'up_0000000000000001', 'x')",
                      (self.A, self.pB, "0" * 64))
        c.close()

    # ---------- B9 ----------
    def test_b09_invalid_uploads_rejected_and_nothing_kept(self):
        A, pA2 = self.A, self.pA2
        before = self.c.call("GET", f"/api/brands/{A}/projects/{pA2}/assets")[1]["assets"]
        cases = [("random", 415), ("text", 415), ("fake_sig", 422), ("trunc", 422), ("faststart_trunc", 422),
                 ("audio_only", 422), ("mkv", 415)]
        for key, want in cases:
            st, r = self.upload(self.c, A, pA2, self.m[key])
            self.assertEqual(st, want, (key, r))
        st, r = self.upload(self.c, A, pA2, T3, auth=False)
        self.assertEqual(st, 403, r)
        st, r = self.upload(self.c, A, pA2, T3, headers={"X-CW-CSRF": "forged"})
        self.assertEqual(st, 403)
        st, r = self.upload(self.c, A, pA2, T3, headers={"Origin": "http://evil.example"})
        self.assertEqual(st, 403)
        st, r = self.upload(self.c, A, pA2, T3, headers={"Content-Type": "application/json"})
        self.assertEqual(st, 415)
        st, r = self.upload(self.c, A, pA2, T3, name="bad\nname.mp4")
        self.assertEqual(st, 400)
        st, r = self.upload(self.c, A, pA2, T3, headers={"X-CW-Filename": None})
        self.assertEqual(st, 400)
        # missing and chunked Content-Length (raw socket)
        for extra in (b"", b"Transfer-Encoding: chunked\r\n"):
            s = socket.create_connection(("127.0.0.1", self.server.port))
            s.sendall(b"POST /api/brands/%s/projects/%s/assets HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nCookie: cw_session=%s\r\n"
                      b"Origin: %s\r\nX-CW-CSRF: %s\r\nContent-Type: application/octet-stream\r\nX-CW-Filename: a.mp4\r\n"
                      b"X-CW-Authorisation: confirmed\r\n%s\r\n" % (A.encode(), pA2.encode(), self.server.port, self.c.cookie.encode(),
                                                                       self.server.origin.encode(), self.c.csrf.encode(), extra))
            self.assertIn(b" 411 ", s.recv(4096))
            s.close()
        # under-declared Content-Length: only the declared bytes are read, the rest is never parsed
        data = T3.read_bytes()
        st, out = raw_upload(self.c, f"/api/brands/{A}/projects/{pA2}/assets", data,
                             {"Origin": self.server.origin, "X-CW-CSRF": self.c.csrf, "Content-Type": "application/octet-stream",
                              "X-CW-Filename": "short.mp4", "X-CW-Authorisation": "confirmed", "Content-Length": str(len(data) // 2)})
        self.assertEqual(st, 422, out)
        self.assertIn(b"truncated", out)
        self.assertEqual(self.c.call("GET", "/api/brands")[0], 200)
        # unauthenticated
        anon = Client(self.server)
        st, _, _ = anon.raw("POST", f"/api/brands/{A}/projects/{pA2}/assets", b"x" * 10,
                            {"Origin": self.server.origin, "Content-Type": "application/octet-stream"})
        self.assertEqual(st, 401)
        # path-like and HTML filenames are metadata only
        st, r = self.upload(self.c, A, pA2, T3, name="../../../etc/<b>passwd</b>.mp4")
        self.assertEqual(st, 201, r)
        self.assertEqual(r["asset"]["original_filename"], "../../../etc/<b>passwd</b>.mp4")
        self.assertEqual(r["asset"]["storage_name"], "original.mp4")
        self.assertFalse((Path(self.tmp).parent / "etc").exists())
        self.wait_job(self.c, A, pA2, r["job"]["id"])
        after = self.c.call("GET", f"/api/brands/{A}/projects/{pA2}/assets")[1]["assets"]
        self.assertEqual(len(after), len(before) + 1)
        ups = self.c.call("GET", f"/api/brands/{A}/projects/{pA2}/uploads")[1]["uploads"]
        self.assertTrue(all(u["state"] in ("failed", "completed") for u in ups))
        self.assertGreaterEqual(sum(u["state"] == "failed" for u in ups), len(cases))
        self.assertEqual(self.leftovers(self.tmp), ["partial/jobs", "partial/uploads"])
        media_dirs = sorted(p.name for p in (Path(self.tmp) / "media").iterdir())
        with sqlite3.connect(f"file:{self.tmp}/cw.sqlite3?mode=ro", uri=True) as c:
            self.assertEqual(media_dirs, sorted(r[0] for r in c.execute("SELECT id FROM assets")))

    # ---------- B10 ----------
    def test_b10_cross_brand_media_access_rejected(self):
        a = self.assets.get("t4") or self.c.call("GET", f"/api/brands/{self.A}/projects/{self.pA}/assets")[1]["assets"][0]
        _, v = self.c.call("GET", self.asset_url(self.A, self.pA, a["id"]))
        jid = v["jobs"][0]["id"]
        frame = next(iter(v["analysis"]["summary"]["extracted"].values()))["jpg"] if v["analysis"] else "f000000.jpg"
        before = self.dbdump()
        for b, p in ((self.B, self.pB), (self.A, self.pB), (self.B, self.pA), (self.A, self.pA2)):
            base = self.asset_url(b, p, a["id"])
            for method, path, hdr in (("GET", base, None), ("GET", f"{base}/video", None), ("GET", f"{base}/video", {"Range": "bytes=0-10"}),
                                      ("GET", f"{base}/jobs/{jid}/evidence", None), ("GET", f"{base}/jobs/{jid}/frames/{frame}", None),
                                      ("GET", f"/api/brands/{b}/projects/{p}/jobs/{jid}", None),
                                      ("GET", f"/api/brands/{b}/projects/{p}/jobs/{jid}/wait?since=x", None)):
                st, _, _ = self.c.raw(method, path, None, hdr)
                self.assertEqual(st, 404, (b, p, path))
            for path in (f"{base}/analyse", f"/api/brands/{b}/projects/{p}/jobs/{jid}/cancel"):
                st, _ = self.c.call("POST", path, {})
                self.assertEqual(st, 404, path)
        st, _ = self.upload(self.c, self.A, self.pB, T3, name="wrong-brand.mp4")
        self.assertEqual(st, 404)
        self.assertEqual(self.dbdump(), before)

    # ---------- B19 ----------
    def test_b19_range_and_storage_safety(self):
        a = self.c.call("GET", f"/api/brands/{self.A}/projects/{self.pA}/assets")[1]["assets"][-1]
        url = self.asset_url(self.A, self.pA, a["id"]) + "/video"
        size = a["bytes"]
        st, h, body = self.c.raw("GET", url, None, {"Range": "bytes=0-"})
        self.assertEqual(st, 206)
        self.assertLessEqual(len(body), 8 << 20)
        self.assertEqual(h["Content-Range"], f"bytes 0-{len(body) - 1}/{size}")
        self.assertEqual(body, (Path(self.tmp) / "media" / a["id"] / a["storage_name"]).read_bytes()[:len(body)])
        st, h, body = self.c.raw("GET", url, None, {"Range": "bytes=-100"})
        self.assertEqual((st, len(body)), (206, 100))
        for bad in ("bytes=abc", f"bytes={size}-", "bytes=5-2", "bytes=0-1,4-5", "items=0-1", "bytes=-0", "bytes=-"):
            st, h, _ = self.c.raw("GET", url, None, {"Range": bad})
            self.assertEqual(st, 416, bad)
        jid = self.c.call("GET", self.asset_url(self.A, self.pA, a["id"]))[1]["jobs"][0]["id"]
        for name in ("..%2F..%2Fcw.sqlite3", "f000001.png.bak", "analysis.json", "..", "%2e%2e"):
            st, _, _ = self.c.raw("GET", f"{self.asset_url(self.A, self.pA, a['id'])}/jobs/{jid}/frames/{name}")
            self.assertEqual(st, 404, name)
        for path in ("/media/", f"/media/{a['id']}/original.mp4", "/analysis/", "/partial/", "/cw.sqlite3"):
            self.assertEqual(self.c.raw("GET", path)[0], 404, path)
        anon = Client(self.server)
        self.assertEqual(anon.raw("GET", url, None, {"Range": "bytes=0-10"})[0], 401)
        st, h, _ = self.c.raw("GET", url, None, {"Range": "bytes=0-10"})
        self.assertIn("media-src 'self'", h["Content-Security-Policy"])

    # ---------- C1 / C3 ----------
    def test_c01_project_update_needs_current_version(self):
        url = f"/api/brands/{self.A}/projects/{self.pA2}"
        _, p = self.c.call("GET", url)
        st, p2 = self.c.call("PUT", url, {"version": p["version"], "summary": "First edit (fictional)."})
        self.assertEqual((st, p2["version"]), (200, p["version"] + 1))
        before = self.dbdump()
        st, r = self.c.call("PUT", url, {"version": p["version"], "summary": "Stale edit (fictional)."})
        self.assertEqual(st, 409, r)
        self.assertEqual(self.dbdump(), before)
        self.assertEqual(self.c.call("PUT", url, {"summary": "no version"})[0], 400)

    def test_c03_duplicate_brief_submissions_create_one_version(self):
        url = f"/api/brands/{self.A}/projects/{self.pA2}/briefs"
        results = []
        body = {"objective": "Same text, submitted twice at once (fictional).", "base_version": 0}
        ts = [threading.Thread(target=lambda: results.append(Client.call(self.c, "POST", url, body)[0])) for _ in range(2)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        self.assertEqual(sorted(results), [201, 409])
        self.assertEqual([b["version"] for b in self.c.call("GET", url)[1]["briefs"]], [1])
        self.assertEqual(self.c.call("POST", url, body)[0], 409)

    # ---------- C4 ----------
    def test_c04_new_link_without_restart(self):
        r = subprocess.run([sys.executable, "-m", "cw", "--new-link", "--data-dir", self.tmp], cwd=REPO,
                           capture_output=True, text=True, timeout=10)
        self.assertEqual(r.returncode, 0, r.stderr)
        url = re.search(r"(http://127\.0\.0\.1:(\d+)/launch\?code=\S+)", r.stdout)
        self.assertEqual(int(url.group(2)), self.server.port)
        fresh = Client(self.server)
        from urllib.parse import urlsplit
        u = urlsplit(url.group(1))
        st, h, _ = fresh.raw("GET", f"{u.path}?{u.query}")
        self.assertEqual(st, 303)
        self.assertEqual(Client(self.server).raw("GET", f"{u.path}?{u.query}")[0], 403)  # single use
        r = subprocess.run([sys.executable, "-m", "cw", "--new-link", "--data-dir", tempfile.mkdtemp()], cwd=REPO,
                           capture_output=True, text=True, timeout=10)
        self.assertEqual(r.returncode, 2)
        with sqlite3.connect(f"file:{self.tmp}/cw.sqlite3?mode=ro", uri=True) as c:
            hashes = [x[0] for x in c.execute("SELECT token_hash FROM sessions")]
        self.assertNotIn(self.c.cookie, hashes)
        self.assertIn(hashlib.sha256(self.c.cookie.encode()).hexdigest(), hashes)

    # ---------- C5 ----------
    def test_c05_bounded_request_threads(self):
        socks, got503 = [], 0
        for _ in range(40):
            s = socket.create_connection(("127.0.0.1", self.server.port))
            socks.append(s)
        time.sleep(0.5)
        for s in socks:
            s.setblocking(False)
            try:
                if s.recv(100).startswith(b"HTTP/1.1 503"):
                    got503 += 1
            except BlockingIOError:
                pass
        self.assertGreaterEqual(got503, 8)
        for s in socks:
            s.close()
        time.sleep(0.5)
        self.assertEqual(self.c.call("GET", "/api/brands")[0], 200)

    # ---------- B12, B13, B16 ----------
    def test_b12_b13_cancel_and_responsiveness(self):
        A, pA2 = self.A, self.pA2
        st, r = self.upload(self.c, A, pA2, self.m["long"])
        self.assertEqual(st, 201, r)
        jid = r["job"]["id"]
        self.wait_processing(self.c, A, pA2, jid)
        lat = []
        for _ in range(30):  # B13
            t0 = time.time()
            self.assertEqual(self.c.call("GET", "/api/brands")[0], 200)
            lat.append(time.time() - t0)
        _, j = self.c.call("GET", f"/api/brands/{A}/projects/{pA2}/jobs/{jid}")
        self.assertEqual(j["state"], "processing", "responsiveness must be measured while processing")
        self.assertLess(max(lat), 0.5)
        type(self).latency = {"n": 30, "max_ms": round(max(lat) * 1000, 1), "p95_ms": round(sorted(lat)[28] * 1000, 1),
                              "median_ms": round(statistics.median(lat) * 1000, 1)}
        t0 = time.time()
        st, j = self.c.call("POST", f"/api/brands/{A}/projects/{pA2}/jobs/{jid}/cancel", {})
        self.assertEqual(st, 200)
        j = self.wait_job(self.c, A, pA2, jid, timeout=10)
        self.assertLess(time.time() - t0, 5)
        self.assertEqual(j["state"], "cancelled")
        self.assertTrue(group_gone(j["resources"]["worker_pid"]))
        self.assertFalse(j["resources"]["worker_group_alive_after"])
        self.assertEqual(self.leftovers(self.tmp), ["partial/jobs", "partial/uploads"])
        self.assertFalse((Path(self.tmp) / "analysis" / r["asset"]["id"] / jid).exists())
        self.assertEqual(self.c.call("GET", f"/api/brands/{A}/projects/{pA2}/jobs/{jid}/cancel")[0], 405)
        self.assertEqual(self.c.call("POST", f"/api/brands/{A}/projects/{pA2}/jobs/{jid}/cancel", {})[0], 409)
        # queued jobs can be cancelled too: queue a second behind a running one
        st, r2 = self.c.call("POST", self.asset_url(A, pA2, r["asset"]["id"]) + "/analyse", {})
        self.assertEqual(st, 201)
        st, r3 = self.upload(self.c, A, pA2, self.m["long2"])
        self.assertEqual(r3["job"]["state"], "queued")
        st, j3 = self.c.call("POST", f"/api/brands/{A}/projects/{pA2}/jobs/{r3['job']['id']}/cancel", {})
        self.assertEqual(j3["state"], "cancelled")
        self.c.call("POST", f"/api/brands/{A}/projects/{pA2}/jobs/{r2['id']}/cancel", {})
        self.wait_job(self.c, A, pA2, r2["id"], timeout=10)

    # ---------- B11 / B8 ----------
    def test_b11_interrupted_upload_has_honest_state(self):
        A, pA2 = self.A, self.pA2
        s = socket.create_connection(("127.0.0.1", self.server.port))
        s.sendall(b"POST /api/brands/%s/projects/%s/assets HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nCookie: cw_session=%s\r\n"
                  b"Origin: %s\r\nX-CW-CSRF: %s\r\nContent-Type: application/octet-stream\r\nX-CW-Filename: cut-off.mp4\r\n"
                  b"X-CW-Authorisation: confirmed\r\nContent-Length: %d\r\n\r\n" % (
                      A.encode(), pA2.encode(), self.server.port, self.c.cookie.encode(), self.server.origin.encode(),
                      self.c.csrf.encode(), T1.stat().st_size))
        s.sendall(T1.read_bytes()[:3_000_000])
        time.sleep(0.3)
        s.close()
        t0 = time.time()
        while time.time() - t0 < 10:
            ups = self.c.call("GET", f"/api/brands/{A}/projects/{pA2}/uploads")[1]["uploads"]
            u = next(x for x in ups if x["original_filename"] == "cut-off.mp4")
            if u["state"] != "receiving":
                break
            time.sleep(0.1)
        self.assertEqual(u["state"], "failed")
        self.assertIn("interrupted", u["error"])
        self.assertIsNone(u["asset_id"])
        names = [a["original_filename"] for a in self.c.call("GET", f"/api/brands/{A}/projects/{pA2}/assets")[1]["assets"]]
        self.assertNotIn("cut-off.mp4", names)
        self.assertEqual(self.leftovers(self.tmp), ["partial/jobs", "partial/uploads"])

    def test_y_interrupted_job_and_restart(self):
        """B11 + B8: stop the app mid-job; after restart the job is failed (interrupted), a queued job
        runs, completed results and hashes are unchanged, the session cookie still works (C4)."""
        A, pA2 = self.A, self.pA2
        snap = {k: self.c.call("GET", self.asset_url(A, self.pA, a["id"]))[1] for k, a in self.assets.items()}
        st, r = self.upload(self.c, A, pA2, self.m["long"], name="interrupt-me.mp4")
        if st == 409:  # same bytes as the cancelled asset: start a new job on it instead
            aid = next(a["id"] for a in self.c.call("GET", f"/api/brands/{A}/projects/{pA2}/assets")[1]["assets"]
                       if a["sha256"] == sha(self.m["long"]))
            st, job = self.c.call("POST", self.asset_url(A, pA2, aid) + "/analyse", {})
        else:
            job = r["job"]
        self.assertEqual(st, 201)
        j = self.wait_processing(self.c, A, pA2, job["id"])
        aid2 = next(a["id"] for a in self.c.call("GET", f"/api/brands/{A}/projects/{pA2}/assets")[1]["assets"]
                    if a["sha256"] == sha(self.m["long2"]))
        st, queued = self.c.call("POST", self.asset_url(A, pA2, aid2) + "/analyse", {})
        self.assertEqual((st, queued["state"]), (201, "queued"))
        self.restart()
        self.assertIn("marked failed (interrupted)", "".join(self.server.lines))
        self.assertEqual(self.c.call("GET", "/api/session")[0], 200)  # C4: session survived
        _, j = self.c.call("GET", f"/api/brands/{A}/projects/{pA2}/jobs/{job['id']}")
        self.assertEqual(j["state"], "failed")
        self.assertIn("interrupted", j["error"])
        jobs = self.c.call("GET", self.asset_url(A, pA2, j["asset_id"]))[1]["jobs"]
        self.assertFalse(any(x["state"] == "completed" and x["id"] == job["id"] for x in jobs))
        q = self.wait_job(self.c, A, pA2, queued["id"], timeout=120)
        self.assertEqual(q["state"], "completed")
        st, again = self.c.call("POST", self.asset_url(A, pA2, j["asset_id"]) + "/analyse", {})
        self.assertEqual(st, 201)
        self.c.call("POST", f"/api/brands/{A}/projects/{pA2}/jobs/{again['id']}/cancel", {})
        self.wait_job(self.c, A, pA2, again["id"], timeout=15)
        for k, a in self.assets.items():  # B8: unchanged after restart
            self.assertEqual(self.c.call("GET", self.asset_url(A, self.pA, a["id"]))[1], snap[k], k)
            self.assertEqual(sha(Path(self.tmp) / "media" / a["id"] / a["storage_name"]), a["sha256"])
        self.assertEqual(self.leftovers(self.tmp), ["partial/jobs", "partial/uploads"])

    def test_z_no_server_errors_logged(self):
        self.restart()
        log = self.log
        i = log.find("Traceback")
        self.assertEqual(i, -1, log[i:i + 1500])
        self.assertGreater(log.count("POST /api/brands"), 5)


class Limits(unittest.TestCase, Base):
    """B9 limits on a server started with small limits (flags documented in README)."""

    def test_b09_size_limit_refused_before_body_and_duration_limit(self):
        with tempfile.TemporaryDirectory() as d:
            s = Server(d, extra=("--max-upload-mb", "1", "--max-duration-s", "5"))
            try:
                c = Client(s)
                c.login()
                b = c.call("POST", "/api/brands", {"name": "Limits (fictional)"})[1]["id"]
                p = c.call("POST", f"/api/brands/{b}/projects", {"name": "P"})[1]["id"]
                sock = socket.create_connection(("127.0.0.1", s.port))
                sock.sendall(b"POST /api/brands/%s/projects/%s/assets HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nCookie: cw_session=%s\r\n"
                             b"Origin: %s\r\nX-CW-CSRF: %s\r\nContent-Type: application/octet-stream\r\nX-CW-Filename: big.mp4\r\n"
                             b"X-CW-Authorisation: confirmed\r\nContent-Length: %d\r\n\r\n" % (
                                 b.encode(), p.encode(), s.port, c.cookie.encode(), s.origin.encode(), c.csrf.encode(), 3 << 30))
                sock.settimeout(5)
                self.assertIn(b" 413 ", sock.recv(4096))  # answered without sending any body
                sock.close()
                st, r = self.upload(c, b, p, T1)  # 25 MB > 1 MiB
                self.assertEqual(st, 413)
            finally:
                s.stop()
            s = Server(d, extra=("--max-duration-s", "5"))
            try:
                c = Client(s)
                c.login()
                st, ok = self.upload(c, b, p, T3)  # 4.5 s: allowed
                self.assertEqual(st, 201, ok)
                st, r = self.upload(c, b, p, T1)  # 21.56 s > 5 s
                self.assertEqual(st, 422, r)
                self.assertIn("duration", r["error"])
                self.assertEqual(self.wait_job(c, b, p, ok["job"]["id"])["state"], "completed")
                self.assertEqual(Base.leftovers(d), ["partial/jobs", "partial/uploads"])
            finally:
                s.stop()


class HardKill(unittest.TestCase, Base):
    """B11/B12: if the application process is killed outright (SIGKILL), the analysis worker it
    started stops itself (parent watchdog) and the job is recorded failed at the next start."""

    def test_b12_worker_does_not_outlive_a_killed_app(self):
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as md:
            long = Path(md) / "synthetic_long_60s.mp4"
            ff("-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=25:duration=60", "-c:v", "libx264", "-preset", "ultrafast", long)
            s = Server(d)
            c = Client(s)
            c.login()
            b = c.call("POST", "/api/brands", {"name": "Kill (fictional)"})[1]["id"]
            p = c.call("POST", f"/api/brands/{b}/projects", {"name": "P"})[1]["id"]
            st, r = self.upload(c, b, p, long)
            self.wait_processing(c, b, p, r["job"]["id"])
            # find the worker: the only child of our server process running cw.analysis
            out = subprocess.run(["ps", "-o", "pid=,ppid=,command=", "-ax"], capture_output=True, text=True).stdout
            worker = [int(l.split()[0]) for l in out.splitlines() if l.split()[1] == str(s.pid) and "cw.analysis" in l]
            self.assertEqual(len(worker), 1)
            s.stop(signal.SIGKILL)  # our own server, by its exact PID
            t0 = time.time()
            while time.time() - t0 < 5 and not group_gone(worker[0]):
                time.sleep(0.1)
            self.assertTrue(group_gone(worker[0]), "worker group outlived the killed app")
            s = Server(d)
            try:
                c2 = Client(s)
                c2.cookie, c2.csrf = c.cookie, c.csrf
                _, j = c2.call("GET", f"/api/brands/{b}/projects/{p}/jobs/{r['job']['id']}")
                self.assertEqual(j["state"], "failed")
                self.assertIn("interrupted", j["error"])
                self.assertEqual(Base.leftovers(d), ["partial/jobs", "partial/uploads"])
            finally:
                s.stop()


if __name__ == "__main__":
    unittest.main(verbosity=2)
