"""Capture W1c evidence: real screenshots of the running app (K15) and resource measurements (K16).

Fictional brands, synthetic media, temp workspace; the server is a child process stopped by its own PID.
Run: python3 tests/capture_w1c_evidence.py  ->  evidence/w1c/screenshots/*.png, evidence/w1c/resources.json
"""
import json
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cdp import Browser  # noqa: E402
from test_w1c import T2  # noqa: E402
from test_w1b import ff  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402
from test_w1c import Seeded  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "evidence/w1c"
SHOTS = OUT / "screenshots"


def rss_mb(pid):
    return int(subprocess.run(["ps", "-o", "rss=", "-p", str(pid)], capture_output=True, text=True).stdout) / 1024


def cpu_seconds(pid):
    t = subprocess.run(["ps", "-o", "cputime=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
    parts = [float(x) for x in t.replace("-", ":").split(":")]
    s = 0.0
    for x in parts:
        s = s * 60 + x
    return s


class S(Seeded):
    pass


def main():
    SHOTS.mkdir(parents=True, exist_ok=True)
    S.seed()
    c, A, pA, pA2, R = S.c, S.A, S.pA, S.pA2, S.ref["A"]
    pid = S.server.proc.pid
    mdir = Path(tempfile.mkdtemp(prefix="cw-w1c-cap-"))
    br = None
    res = {"note": "Measured on the founder's Mac (Apple M4, 16 GB); fictional brands, synthetic media. Targets are reported, not gates."}
    try:
        mp4v = mdir / "synthetic_mpeg4_part2.mp4"
        ff("-f", "lavfi", "-i", "testsrc2=size=640x360:rate=25:duration=3", "-c:v", "mpeg4", "-q:v", "5", mp4v)
        st, r = S.upload(c, A, pA2, mp4v)
        S.wait_job(c, A, pA2, r["job"]["id"])
        mp4v_asset = r["asset"]["id"]
        base = f"/api/brands/{A}/projects/{pA}"
        for i, (kind, text) in enumerate((("keep", "Keep this slow hold on the glaze (fictional note)."),
                                          ("avoid", "Avoid this abrupt colour jump (fictional note)."),
                                          ("note", "Light here matches the brand's warm neutrals (fictional note)."))):
            s = R["shots"][i * 3]
            c.call("POST", f"{base}/assets/{R['asset']}/annotations",
                   {"job_id": R["job"], "shot_ref": s["ref"], "t_s": s["t_start"], "kind": kind, "text": text})

        # idle measurements (no browser connected)
        time.sleep(2)
        c0, t0 = cpu_seconds(pid), time.time()
        time.sleep(10)
        res["server_idle"] = {"rss_mb": round(rss_mb(pid), 1),
                              "cpu_percent_over_10s": round(100 * (cpu_seconds(pid) - c0) / (time.time() - t0), 2)}
        lat = []
        for _ in range(20):
            t = time.perf_counter()
            assert c.call("GET", f"{base}/consultation")[0] == 200
            lat.append((time.perf_counter() - t) * 1000)
        res["consultation_api_latency_ms"] = {"n": 20, "median": round(statistics.median(lat), 1), "max": round(max(lat), 1)}

        br = Browser()
        br.navigate(new_link(S.tmp))
        br.wait("document.querySelector('#nav a')")

        def go(h, ready):
            br.eval(f"location.hash = {json.dumps(h)}")
            br.wait(ready)
            br.pump(0.4)

        def shot(name, full=False):
            br.pump(0.3)
            br.screenshot(SHOTS / name, full=full)

        go(f"#/consult?brand={A}&project={pA}", "document.querySelector('#start-draft')")
        shot("w1c_01_start.png")
        br.click("#start-draft")
        br.wait("document.querySelector('[data-dir-status=draft]') && document.querySelector('.stage-head')")
        br.type_into("#ty-headline-text", "Shoreline glazes, made slowly")
        for i, (tab, ready) in enumerate((
                ("typography", "#ty-headline-family"), ("colour", "[data-testid=ref-swatches]"),
                ("composition", "[data-testid=frame-pick] .fp"), ("rhythm", "[data-testid=rhythm] svg.measured"),
                ("transitions", "[data-testid=transitions] [data-play]"), ("atmosphere", "#atmo-word"),
                ("evidence", ".cs-shots .shot-card")), start=2):
            br.click(f"[data-tab={tab}]")
            br.wait(f"document.querySelector({json.dumps(ready)})")
            if tab == "colour":
                br.click("[data-role=background]")
                br.click("[data-source=brand][data-hex='#4F6B6A']")
                br.click("[data-role=text]")
                br.click("[data-source=brand][data-hex='#E9E4DA']")
            if tab == "composition":
                br.click("[data-testid=frame-pick] .fp")
            if tab == "rhythm":
                br.eval("(() => { const e = document.querySelector('#rh-median'); e.value = '2.5'; e.dispatchEvent(new Event('input', {bubbles: true})); })()")
            if tab == "transitions":
                br.click("[data-play=push]")
                br.pump(0.25)
            if tab == "atmosphere":
                br.type_into("#atmo-word", "unhurried")
                br.click("#atmo-add")
                br.click(".frame-pick .fp")
            if tab == "evidence":
                br.click(".cs-shots [data-shot-index='3']")
                br.wait("document.querySelector('[data-testid=annotations] [data-annotation]')")
                br.click("#link-shot")
            shot(f"w1c_{i:02d}_{tab}.png", full=tab in ("evidence", "colour"))
        br.click("#save-draft")
        br.wait("document.querySelector('[data-testid=saved]')")
        br.click("#approve-direction")
        br.wait("document.querySelector('#dialog-confirm')")
        shot("w1c_09_approve_dialog.png")
        br.click("#dialog-confirm")
        br.wait("document.querySelector('[data-dir-status=approved]')")
        br.click("#show-history")
        br.wait("document.querySelector('.cw-dialog')")
        shot("w1c_10_history.png")
        br.eval("document.querySelector('.cw-dialog').close()")
        br.wait("document.querySelector('#promote')")
        br.click("#promote")
        br.wait("document.querySelector('#promote-submit')")
        br.click("[data-item=palette]")
        shot("w1c_11_promotion_dialog.png")
        br.eval("document.querySelector('.cw-dialog').close()")
        go(f"#/partner?brand={A}&project={pA}", "document.querySelector('[data-testid=direction-summary]')")
        shot("w1c_12_partner_approved_direction.png", full=True)
        go("#/storage", "document.querySelector('[data-testid=storage-total]')")
        shot("w1c_13_storage.png", full=True)
        go(f"#/brand/{A}/project/{pA2}/asset/{mp4v_asset}",
           "document.querySelector('[data-testid=playback-unsupported]') && !document.querySelector('[data-testid=playback-unsupported]').hidden")
        shot("w1c_14_codec_notice.png")
        res["page_js_heap_mb_after_tour"] = round(br.eval("performance.memory.usedJSHeapSize") / 2**20, 1)

        # RSS while an analysis job runs (a second copy of the synthetic T2 fixture)
        st, r = S.upload(c, A, pA2, T2)
        samples = []
        while True:
            j = c.call("GET", f"/api/brands/{A}/projects/{pA2}/jobs/{r['job']['id']}")[1]
            samples.append(rss_mb(pid))
            if j["state"] in ("completed", "failed", "cancelled"):
                break
            time.sleep(0.25)
        res["server_during_analysis"] = {"job_state": j["state"], "samples": len(samples), "rss_mb_max": round(max(samples), 1),
                                         "note": "ffmpeg/ffprobe run as child processes; their memory is not in the server RSS"}
        (OUT / "resources.json").write_text(json.dumps(res, indent=2) + "\n")
        print(json.dumps(res, indent=2))
        print("screenshots:", sorted(p.name for p in SHOTS.glob("w1c_*.png")))
    finally:
        if br:
            br.close()
        S.server.stop()
        shutil.rmtree(S.tmp, ignore_errors=True)
        shutil.rmtree(mdir, ignore_errors=True)


if __name__ == "__main__":
    main()
