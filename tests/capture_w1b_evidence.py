"""B16 + B17 evidence: run the real app on a throwaway data folder with FICTIONAL brands and SYNTHETIC
exp 005 fixtures, drive it in headless Chrome, capture screenshots, and measure resources.

Run: python3 tests/capture_w1b_evidence.py   (writes evidence/w1b/; never touches ~/Movies/CW-WORKSPACE)
"""
import json
import shutil
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import REPO, Client, Server  # noqa: E402
from cdp import Browser  # noqa: E402
from test_w1b import Base, ff, raw_upload  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402

OUT = REPO / "evidence" / "w1b"
SHOTS = OUT / "screenshots"
MEDIA = REPO / "experiments" / "005-reference-intelligence" / "media"


def ps(pid):
    out = subprocess.run(["ps", "-o", "rss=,%cpu=", "-p", str(pid)], capture_output=True, text=True).stdout.split()
    return (int(out[0]) / 1024, float(out[1])) if out else (None, None)


class Sampler(threading.Thread):
    def __init__(self, pid, every=0.5):
        super().__init__(daemon=True)
        self.pid, self.every, self.samples, self.stop_ev = pid, every, [], threading.Event()

    def run(self):
        while not self.stop_ev.is_set():
            rss, cpu = ps(self.pid)
            if rss is not None:
                self.samples.append((time.time(), rss, cpu))
            time.sleep(self.every)

    def summary(self):
        r = [s[1] for s in self.samples]
        return {"samples": len(r), "rss_mb_max": round(max(r), 1), "rss_mb_median": round(statistics.median(r), 1)}


def main():
    SHOTS.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="cw-w1b-evidence-"))
    mdir = Path(tempfile.mkdtemp(prefix="cw-w1b-evidence-media-"))
    long = mdir / "synthetic_test_pattern_60s.mp4"
    ff("-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=25:duration=60", "-c:v", "libx264", "-preset", "ultrafast", long)
    junk = mdir / "not-a-video (synthetic).mp4"
    junk.write_bytes(b"plain text, not a video\n" * 500)
    s = Server(tmp)
    c = Client(s)
    c.login()
    A = c.call("POST", "/api/brands", {"name": "Halden Ceramics (fictional)", "description": "FICTIONAL brand used for W1b evidence.",
                                       "palette": [{"name": "Kiln Red", "hex": "#B5452B"}, {"name": "Slip", "hex": "#EDE6D8"}]})[1]["id"]
    B = c.call("POST", "/api/brands", {"name": "Northbound Cycle Co. (fictional)"})[1]["id"]
    pA = c.call("POST", f"/api/brands/{A}/projects", {"name": "Spring launch reel (fictional)"})[1]["id"]
    c.call("POST", f"/api/brands/{B}/projects", {"name": "Winter campaign (fictional)"})
    c.call("POST", f"/api/brands/{A}/projects/{pA}/briefs", {"objective": "Show the making of the spring glaze range (fictional).", "base_version": 0})
    res = {"note": "Synthetic fixtures, fictional brands, throwaway data folder. Apple M4, 16 GB.", "jobs": {}}
    sampler = Sampler(s.pid)
    sampler.start()
    br = Browser()
    try:
        br.navigate(new_link(tmp))
        br.wait("document.querySelector('#nav a[data-cap=references]')")
        br.navigate(f"{s.origin}/#/references?brand={A}&project={pA}")
        br.wait("document.querySelector('[data-testid=dropzone]')")
        br.click("#ref-authorised")
        # 1. a rejected upload through the real UI
        br.set_files("#ref-file", [junk])
        br.wait("document.querySelector('[data-testid=upload-status] .error')")
        br.screenshot(SHOTS / "01-rejected-upload.png")
        # 2. upload the long pattern; capture the job while it processes; then cancel it in the UI
        br.set_files("#ref-file", [long])
        br.wait("document.querySelector('[data-testid=job]') && document.querySelector('[data-testid=job]').dataset.jobState === 'processing' && document.querySelectorAll('.stages li.done').length >= 2", 60)
        lat = []
        for _ in range(30):
            t0 = time.time()
            c.call("GET", "/api/brands")
            lat.append((time.time() - t0) * 1000)
        res["latency_during_job_ms"] = {"n": 30, "median": round(statistics.median(lat), 1), "p95": round(sorted(lat)[28], 1), "max": round(max(lat), 1)}
        br.screenshot(SHOTS / "02-processing-real-stages.png")
        br.click("#job-cancel")
        br.wait("document.querySelector('[data-testid=job]').dataset.jobState === 'cancelled'", 15)
        br.screenshot(SHOTS / "03-cancelled.png")
        # 3. upload fixtures through the UI and wait for each analysis
        for f in ("t1_cuts_25.mp4", "t2_hard_25.mp4", "t3_portrait_30.mp4"):
            br.navigate(f"{s.origin}/#/references?brand={A}&project={pA}")
            br.wait("document.querySelector('[data-testid=dropzone]')")
            br.click("#ref-authorised")
            br.set_files("#ref-file", [MEDIA / f])
            br.wait("document.querySelector('[data-testid=job]') && document.querySelector('[data-testid=job]').dataset.jobState === 'completed'", 120)
            aid = br.eval("location.hash").split("/asset/")[1]
            view = c.call("GET", f"/api/brands/{A}/projects/{pA}/assets/{aid}")[1]
            res["jobs"][f] = {"asset_bytes": view["asset"]["bytes"], "duration_s": view["asset"]["media"]["duration_s"],
                              **view["jobs"][0]["resources"]}
            res.setdefault("assets", {})[f] = aid
        sampler.stop_ev.set()
        sampler.join()
        res["server_during_jobs"] = sampler.summary()
        # 4. library, partner, asset views
        br.navigate(f"{s.origin}/#/references?brand={A}&project={pA}")
        br.wait("document.querySelectorAll('.ref-card').length >= 4")
        br.screenshot(SHOTS / "04-references-library.png", full=True)
        br.navigate(f"{s.origin}/#/partner?brand={A}&project={pA}")
        br.wait("document.querySelector('[data-testid=partner-references]')")
        br.screenshot(SHOTS / "05-partner-with-references.png")
        aid = res["assets"]["t1_cuts_25.mp4"]
        br.navigate(f"{s.origin}/#/brand/{A}/project/{pA}/asset/{aid}")
        br.wait("[...document.querySelectorAll('.shot-card img')].every(i => i.complete && i.naturalWidth > 0) && document.querySelector('#ref-video').readyState >= 2", 30)
        br.click(".shot-card[data-shot-index='5']")
        br.wait("!document.querySelector('#ref-video').seeking && document.querySelector('#ref-video').readyState >= 2", 10)
        br.pump(0.5)
        res["seek_example"] = br.eval("({currentTime: document.querySelector('#ref-video').currentTime, shot6_t_start: Number(document.querySelector('.shot-card[data-shot-index=\"5\"]').dataset.tStart)})")
        br.screenshot(SHOTS / "06-asset-player-timeline-metadata.png")
        br.screenshot(SHOTS / "07-asset-full-page-t1.png", full=True)
        br.click("#open-frame")
        br.wait("(() => { const i = document.querySelector('#frame-full'); return i && i.complete && i.naturalWidth > 0; })()")
        br.screenshot(SHOTS / "08-representative-frame-inspector.png")
        br.click("[data-testid=frame-dialog] button")
        aid2 = res["assets"]["t2_hard_25.mp4"]
        br.navigate(f"{s.origin}/#/brand/{A}/project/{pA}/asset/{aid2}")
        br.wait("[...document.querySelectorAll('.shot-card img')].every(i => i.complete && i.naturalWidth > 0) && document.querySelector('#ref-video').readyState >= 2", 30)
        br.screenshot(SHOTS / "09-asset-full-page-t2-gradual-no-audio.png", full=True)
        # 5. idle
        idle = Sampler(s.pid, every=3)
        idle.start()
        t0c = subprocess.run(["ps", "-o", "time=", "-p", str(s.pid)], capture_output=True, text=True).stdout.strip()
        time.sleep(60)
        t1c = subprocess.run(["ps", "-o", "time=", "-p", str(s.pid)], capture_output=True, text=True).stdout.strip()
        idle.stop_ev.set()
        idle.join()

        def secs(t):
            m, sec = t.split(":")
            return int(m) * 60 + float(sec)
        res["server_idle_60s"] = {**idle.summary(), "cpu_s_used": round(secs(t1c) - secs(t0c), 3),
                                  "avg_cpu_percent": round((secs(t1c) - secs(t0c)) / 60 * 100, 3)}
        res["data_folder_bytes"] = sum(f.stat().st_size for f in tmp.rglob("*") if f.is_file())
        errs = [e for e in br.events if e.get("method") == "Runtime.exceptionThrown"]
        res["browser_js_exceptions"] = len(errs)
    finally:
        br.close()
        s.stop()
        shutil.rmtree(tmp, ignore_errors=True)
        shutil.rmtree(mdir, ignore_errors=True)
    (OUT / "resources.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
