"""W1b click-through tests in headless Google Chrome over the DevTools protocol (tests/cdp.py).

Real mouse clicks, a real file input, a real drop event and the real <video> element. Brands are
FICTIONAL; media is SYNTHETIC (exp 005 fixtures, plus a generated 60 s test pattern).
"""
import json
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import CHROME, REPO, Client, Server  # noqa: E402
from test_w1b import T1, T3, Base, ff  # noqa: E402

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402


def js_fixed(v, n):
    """Number.prototype.toFixed: exact binary value, ties away from zero (half up for positives)."""
    return str(Decimal(v).quantize(Decimal(1).scaleb(-n), rounding=ROUND_HALF_UP)) if n else str(Decimal(v).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def js_round(v):
    return int(Decimal(v).quantize(Decimal(1), rounding=ROUND_HALF_UP)) if v >= 0 else -int(Decimal(-v).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def fmt(kind, v):
    """Python mirror of FMT in cw/web/app.js."""
    if kind == "s3":
        return f"{js_fixed(v, 3)} s"
    if kind == "tc":
        t = max(0.0, float(v))
        m = int(t // 60)
        return f"{m:02d}:{js_fixed(t - m * 60, 3).rjust(6, '0')}"
    if kind == "f1":
        return js_fixed(v, 1)
    if kind == "db":
        return "not measured" if v is None else f"{js_fixed(v, 1)} dBFS"
    if kind == "lufs":
        return "not measurable" if v is None else f"{js_fixed(v, 1)} LUFS"
    if kind == "int":
        return str(js_round(v))
    if kind == "hex":
        return "#" + "".join(f"{max(0, min(255, js_round(c))):02X}" for c in v)
    if kind == "rgb":
        return " / ".join(js_fixed(c, 1) for c in v)
    if kind == "pm":
        return f"{js_fixed(v, 1)} / min"
    raise ValueError(kind)


def new_link(data_dir):
    out = subprocess.run([sys.executable, "-m", "cw", "--new-link", "--data-dir", str(data_dir)], cwd=REPO,
                         capture_output=True, text=True, timeout=10).stdout
    return re.search(r"(http://\S+)", out).group(1)


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class ClickThrough(unittest.TestCase, Base):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="cw-w1b-ui-")
        cls.mdir = Path(tempfile.mkdtemp(prefix="cw-w1b-ui-media-"))
        cls.long = cls.mdir / "synthetic_long_60s.mp4"
        ff("-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=25:duration=60", "-c:v", "libx264", "-preset", "ultrafast", cls.long)
        cls.server = Server(cls.tmp)
        cls.c = Client(cls.server)
        cls.c.login()
        c = cls.c
        cls.A = c.call("POST", "/api/brands", {"name": "Halden Ceramics (fictional)"})[1]["id"]
        cls.B = c.call("POST", "/api/brands", {"name": "Northbound Cycle Co. (fictional)"})[1]["id"]
        cls.pA = c.call("POST", f"/api/brands/{cls.A}/projects", {"name": "Spring launch reel (fictional)"})[1]["id"]
        cls.pB = c.call("POST", f"/api/brands/{cls.B}/projects", {"name": "Winter campaign (fictional)"})[1]["id"]
        cls.br = Browser()
        cls.br.navigate(new_link(cls.tmp))
        cls.br.wait("document.querySelector('#nav a[data-cap=references]')")
        cls.state = {}

    @classmethod
    def tearDownClass(cls):
        cls.br.close()
        cls.server.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)
        shutil.rmtree(cls.mdir, ignore_errors=True)

    def go(self, hash_):
        self.br.navigate(f"{self.server.origin}/{hash_}")

    def video_time(self):
        self.br.wait("!document.querySelector('#ref-video').seeking", 10)
        return self.br.eval("document.querySelector('#ref-video').currentTime")

    # ---------- B15 / B1 / B6 ----------
    def test_a_b15_full_click_through(self):
        br, A, pA = self.br, self.A, self.pA
        # occupy the single job slot so the browser upload is visibly queued first
        st, busy = self.upload(self.c, A, pA, self.long)
        self.assertEqual(st, 201)
        self.go(f"#/partner?brand={A}&project={pA}")
        br.wait("document.querySelector('[data-testid=open-references]')")
        br.click("[data-testid=open-references]")  # references reachable from the creative partner
        br.wait("document.querySelector('[data-testid=dropzone]') && location.hash.startsWith('#/references')")
        self.assertEqual(br.eval("document.querySelector('#ref-brand').value"), A)
        self.assertEqual(br.eval("document.querySelector('#ref-project').value"), pA)
        # without the authorisation tick, nothing is uploaded
        n_up = len(self.c.call("GET", f"/api/brands/{A}/projects/{pA}/uploads")[1]["uploads"])
        br.set_files("#ref-file", [T1])
        br.wait("document.querySelector('[data-testid=upload-status]').textContent.includes('authorised')")
        self.assertEqual(len(self.c.call("GET", f"/api/brands/{A}/projects/{pA}/uploads")[1]["uploads"]), n_up)
        br.click("#ref-authorised")
        br.set_files("#ref-file", [T1])
        seen = set()
        t0 = time.time()
        while time.time() - t0 < 180:
            st_ = br.eval("(() => { const j = document.querySelector('[data-testid=job]'); return j ? j.dataset.jobState : null; })()")
            if st_:
                seen.add(st_)
            if st_ == "queued" and busy:
                self.c.call("POST", f"/api/brands/{A}/projects/{pA}/jobs/{busy['job']['id']}/cancel", {})
                busy = None
            if st_ in ("completed", "failed"):
                break
            br.pump(0.1)
        self.assertEqual(st_, "completed")
        self.assertTrue({"queued", "processing", "completed"} <= seen, seen)
        aid = re.search(r"asset/(as_[0-9a-f]{16})", br.eval("location.hash")).group(1)
        type(self).state["t1"] = aid
        _, view = self.c.call("GET", f"/api/brands/{A}/projects/{pA}/assets/{aid}")
        self.assertEqual(view["asset"]["original_filename"], "t1_cuts_25.mp4")
        ev = view["analysis"]["evidence"]
        shots = [e for e in ev if e["type"] == "shot"]
        br.wait("document.querySelectorAll('.shot-card img').length === %d && [...document.querySelectorAll('.shot-card img')].every(i => i.complete && i.naturalWidth > 0)" % len(shots))
        br.wait("document.querySelector('#ref-video').readyState >= 1", 20)
        # B5 in the page: each thumbnail shows that shot's representative frame
        frames = br.eval("[...document.querySelectorAll('.shot-card')].map(c => [Number(c.dataset.shotIndex), Number(c.querySelector('img').dataset.frame), Number(c.dataset.tStart)])")
        for i, frame, t in frames:
            self.assertEqual(frame, shots[i]["value"]["representative_frame"])
            self.assertEqual(t, shots[i]["t_start"])
        half = 0.5 / view["asset"]["media"]["fps"]
        seeks = []
        for sel, i in ((".shot-card", 3), (".shot-card", 7), (".shot-card", 10), (".tl-seg", 5), (".tl-seg", 1)):
            br.click(f"{sel}[data-shot-index='{i}']")
            ct = self.video_time()
            seeks.append({"via": sel, "shot": i, "t_start": shots[i]["t_start"], "currentTime": ct})
            self.assertLessEqual(abs(ct - (shots[i]["t_start"] + half)), 0.05, (sel, i, ct))
            self.assertIn(f"Selected shot {i + 1}", br.eval("document.querySelector('#shot-detail').textContent"))
        type(self).state["seeks"] = seeks
        # inspect the extracted representative frame at full resolution
        br.click("#open-frame")
        br.wait("(() => { const i = document.querySelector('#frame-full'); return i && i.complete && i.naturalWidth === 1280; })()")
        br.click("[data-testid=frame-dialog] button")
        br.wait("!document.querySelector('[data-testid=frame-dialog]')")

    def test_b_b07_displayed_values_equal_evidence(self):
        aid = self.state.get("t1")
        self.assertIsNotNone(aid, "depends on test_b15")
        self.go(f"#/brand/{self.A}/project/{self.pA}/asset/{aid}")
        self.br.wait("document.querySelectorAll('[data-ev]').length > 50")
        cells = self.br.eval("[...document.querySelectorAll('[data-ev]')].map(e => [e.dataset.ev, e.dataset.path, e.dataset.fmt, e.textContent])")
        ev = {e["ref"]: e for e in self.c.call("GET", f"/api/brands/{self.A}/projects/{self.pA}/assets/{aid}")[1]["analysis"]["evidence"]}
        kinds = set()
        for ref, path, kind, text in cells:
            v = ev[ref]
            parts = path.split(".", 2) if path.startswith("value.length_histogram.") else path.split(".")
            for k in parts:  # histogram bin keys ("0-0.5s") contain dots
                v = v[k]
            self.assertEqual(text, fmt(kind, v), (ref, path))
            kinds.add(path.split(".")[-1])
        for must in ("t_start", "duration_s", "mean_rgb", "mean_luma", "mean_s", "median_s", "cuts_per_min",
                     "integrated_lufs", "overall_rms_dbfs"):
            self.assertIn(must, kinds)
        type(self).state["b7_cells"] = len(cells)

    def test_c_b01_drop_upload_and_unsafe_filename(self):
        br, B, pB = self.br, self.B, self.pB
        self.go(f"#/references?brand={B}&project={pB}")
        br.wait("document.querySelector('[data-testid=dropzone]') && document.querySelector('#ref-brand').value === '%s'" % B)
        br.click("#ref-authorised")
        br.drop_file("[data-testid=dropzone]", T3)
        br.wait("location.hash.includes('/asset/')", 30)
        self.assertIn(f"#/brand/{B}/project/{pB}/asset/", br.eval("location.hash"))
        aid = br.eval("location.hash").split("/asset/")[1]
        a = self.c.call("GET", f"/api/brands/{B}/projects/{pB}/assets/{aid}")[1]["asset"]
        self.assertEqual((a["brand_id"], a["project_id"], a["original_filename"]), (B, pB, "t3_portrait_30.mp4"))
        type(self).state["t3"] = aid
        # untrusted filename renders as text
        name = '<img src=x onerror="document.title=\'pwned\'">clip (synthetic).mp4'
        from test_w1b import raw_upload
        from urllib.parse import quote
        data = (T1.read_bytes())
        st, out = raw_upload(self.c, f"/api/brands/{B}/projects/{pB}/assets", data,
                             {"Origin": self.server.origin, "X-CW-CSRF": self.c.csrf, "Content-Type": "application/octet-stream",
                              "X-CW-Filename": quote(name), "X-CW-Authorisation": "confirmed"})
        self.assertEqual(st, 201, out)
        aid2 = json.loads(out)["asset"]["id"]
        self.go(f"#/brand/{B}/project/{pB}/asset/{aid2}")
        br.wait("document.querySelector('h1') && document.querySelector('h1').textContent.includes('onerror')")
        self.assertEqual(br.eval("document.querySelectorAll('img[src=\"x\"]').length"), 0)
        self.assertEqual(br.eval("document.title"), "Content Warrior")

    # ---------- C2 ----------
    def test_d_c02_stale_response_does_not_render(self):
        br, A, B, pB = self.br, self.A, self.B, self.pB
        self.go(f"#/references?brand={B}&project={pB}")
        br.wait("document.querySelector('#ref-brand') && document.querySelector('#ref-brand').value === '%s' && document.querySelector('[data-testid=dropzone]')" % B)
        br.send("Fetch.enable", {"patterns": [{"urlPattern": f"*/api/brands/{A}/projects*", "requestStage": "Request"}]})
        br.events.clear()
        br.eval(f"(() => {{ const s = document.querySelector('#ref-brand'); s.value = '{A}'; s.dispatchEvent(new Event('change')); }})()")
        t0 = time.time()
        paused = None
        while time.time() - t0 < 10 and not paused:
            br.pump(0.1)
            paused = next((e for e in br.events if e.get("method") == "Fetch.requestPaused"), None)
        self.assertIsNotNone(paused, "brand A request was not intercepted")
        br.eval(f"(() => {{ const s = document.querySelector('#ref-brand'); s.value = '{B}'; s.dispatchEvent(new Event('change')); }})()")
        br.wait("location.hash.includes('brand=%s') && document.querySelector('#ref-project') && document.querySelector('#ref-project').value === '%s'" % (B, pB))
        br.send("Fetch.continueRequest", {"requestId": paused["params"]["requestId"]})
        br.send("Fetch.disable")
        br.pump(1.5)
        self.assertEqual(br.eval("document.querySelector('#ref-brand').value"), B)
        self.assertIn("Northbound", br.eval("document.querySelector('.upload .kicker').textContent"))
        self.assertIsNone(br.eval(f"document.querySelector('[data-asset=\"{self.state['t1']}\"]')"))  # brand A's asset never rendered
        self.assertIn(self.state["t3"], br.eval("[...document.querySelectorAll('[data-asset]')].map(e => e.dataset.asset).join(',')"))

    # ---------- B8 / C4 in the browser ----------
    def test_z_reload_and_restart(self):
        aid = self.state.get("t1")
        self.assertIsNotNone(aid)
        br, A, pA = self.br, self.A, self.pA
        self.go(f"#/brand/{A}/project/{pA}/asset/{aid}")
        br.wait("document.querySelectorAll('.shot-card').length > 0")
        before = br.eval("[...document.querySelectorAll('[data-ev]')].map(e => e.textContent).join('|')")
        br.send("Page.reload")
        br.wait("document.querySelectorAll('.shot-card').length > 0")
        self.assertEqual(br.eval("[...document.querySelectorAll('[data-ev]')].map(e => e.textContent).join('|')"), before)
        self.assertEqual(type(self).server.stop(signal.SIGINT), 0)
        type(self).server = Server(self.tmp)  # new port; the stored session cookie is still valid (C4)
        self.go(f"#/brand/{A}/project/{pA}/asset/{aid}")
        br.wait("document.querySelectorAll('.shot-card').length > 0", 20)
        self.assertEqual(br.eval("[...document.querySelectorAll('[data-ev]')].map(e => e.textContent).join('|')"), before)
        br.wait("document.querySelector('#ref-video').readyState >= 1", 20)
        js_errors = [e for e in br.events if e.get("method") == "Runtime.exceptionThrown"]
        self.assertEqual(js_errors, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
