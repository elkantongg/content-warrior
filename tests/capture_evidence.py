"""A11 + A12 evidence: seed FICTIONAL data into a throwaway data dir, capture real screenshots of
the running app with headless Chrome, then measure idle resource use of the server process.

Run: python3 tests/capture_evidence.py   (writes evidence/w1a/; never touches ~/Movies/CW-WORKSPACE)
"""
import hashlib
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import REPO, Client, Server, chrome  # noqa: E402
import fictional as F  # noqa: E402

OUT = REPO / "evidence" / "w1a"
SHOTS = OUT / "screenshots"
IDLE_SECONDS = 90
SAMPLE_EVERY = 3


def seed(c):
    ids = {}
    _, a = c.call("POST", "/api/brands", F.HALDEN)
    _, b = c.call("POST", "/api/brands", F.NORTHBOUND)
    ids["A"], ids["B"] = a["id"], b["id"]
    # one edit so the revision history is real
    c.call("PUT", f"/api/brands/{a['id']}", {"version": 1, "tone_of_voice": F.HALDEN["tone_of_voice"] + " Prefer verbs to adjectives."})
    _, d = c.call("POST", f"/api/brands/{a['id']}/decisions", {
        "title": "Wordmark stays hand-drawn", "decision": "Keep the hand-drawn wordmark; no geometric redraw.",
        "rationale": "It carries the made-by-hand positioning.", "status": "approved"})
    c.call("POST", f"/api/brands/{a['id']}/decisions", {
        "title": "Iron Oxide reserved for calls to action", "decision": "Use Iron Oxide only for buttons and price tags.",
        "status": "proposed"})
    c.call("POST", f"/api/brands/{b['id']}/decisions", {"title": "Orange is the only accent",
                                                         "decision": "Signal Orange only.", "status": "approved"})
    ids["pA"] = [c.call("POST", f"/api/brands/{a['id']}/projects", p)[1]["id"] for p in F.HALDEN_PROJECTS]
    ids["pB"] = [c.call("POST", f"/api/brands/{b['id']}/projects", p)[1]["id"] for p in F.NORTHBOUND_PROJECTS]
    c.call("POST", f"/api/brands/{a['id']}/projects/{ids['pA'][0]}/briefs",
           {**F.HALDEN_BRIEF, "timeline": "Shoot week of 1 March; publish 15 March.", "base_version": 0})
    c.call("POST", f"/api/brands/{a['id']}/projects/{ids['pA'][0]}/briefs", {**F.HALDEN_BRIEF, "base_version": 1})
    c.call("PUT", "/api/founder-preferences", {"working_style": "Shoots in the morning; reviews in the evening (fictional).",
                                                "taste_notes": "Natural light, real places, slow pacing.",
                                                "review_preferences": "Show me two options, never five."})
    return ids


def ps_sample(pid):
    out = subprocess.run(["ps", "-o", "rss=,%cpu=,time=", "-p", str(pid)], capture_output=True, text=True).stdout.split()
    rss_kb, cpu, t = int(out[0]), float(out[1]), out[2]
    m, s = t.split(":")
    return rss_kb, cpu, int(m) * 60 + float(s)


def main():
    SHOTS.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="cw-w1a-evidence-"))
    s = Server(tmp)
    c = Client(s)
    c.login()
    ids = seed(c)
    s.stop()
    s = Server(tmp)  # fresh launch code for the browser; also re-proves persistence
    prof = tmp / "chrome-profile"
    try:
        chrome(prof, s.url + "#/partner", "--dump-dom")
        base, A, B = s.origin, ids["A"], ids["B"]
        shots = [
            ("01-creative-partner.png", f"#/partner?brand={A}&project={ids['pA'][0]}", "1440,1500"),
            ("02-brand-knowledge.png", "#/brands", "1440,1100"),
            ("03-brand-detail.png", f"#/brand/{A}", "1440,2900"),
            ("04-brand-edit.png", f"#/brand/{A}/edit", "1440,1800"),
            ("05-projects.png", "#/projects", "1440,1000"),
            ("06-project-brief.png", f"#/brand/{A}/project/{ids['pA'][0]}", "1440,1300"),
            ("07-unavailable-references.png", "#/references", "1440,700"),
            ("08-second-brand.png", f"#/brand/{B}", "1440,1200"),
        ]
        manifest = []
        for name, frag, size in shots:
            path = SHOTS / name
            chrome(prof, f"{base}/{frag}", f"--window-size={size}", "--hide-scrollbars", f"--screenshot={path}")
            manifest.append({"file": f"screenshots/{name}", "route": frag.split("?")[0].replace(A, "<brand A>").replace(B, "<brand B>")
                             .replace(ids["pA"][0], "<project>"), "window": size,
                             "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})

        # A11: idle measurement after use. Nothing touches the server during the window.
        time.sleep(5)
        samples = []
        rss0, _, cpu_t0 = ps_sample(s.pid)
        t0 = time.time()
        while time.time() - t0 < IDLE_SECONDS:
            time.sleep(SAMPLE_EVERY)
            rss, cpu, cpu_t = ps_sample(s.pid)
            samples.append({"t": round(time.time() - t0, 1), "rss_mb": round(rss / 1024, 1), "ps_cpu_pct": cpu})
        elapsed = time.time() - t0
        _, _, cpu_t1 = ps_sample(s.pid)
        idle = {
            "measured_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "machine": "Apple M4, 16 GB (founder's Mac, ordinary apps running)",
            "process": "python3 -m cw (single process, stdlib ThreadingHTTPServer, SQLite)",
            "window_seconds": round(elapsed, 1),
            "rss_mb_max": max(x["rss_mb"] for x in samples),
            "rss_mb_mean": round(sum(x["rss_mb"] for x in samples) / len(samples), 1),
            "cpu_seconds_used_in_window": round(cpu_t1 - cpu_t0, 2),
            "cpu_pct_mean_from_cpu_time": round(100 * (cpu_t1 - cpu_t0) / elapsed, 3),
            "target": "< 60 MB RSS, < 1 % CPU (not a correctness gate)",
            "samples": samples,
        }
        (OUT / "idle_resources.json").write_text(json.dumps(idle, indent=2) + "\n")
        (OUT / "screenshots.json").write_text(json.dumps({
            "note": "Real headless Chrome screenshots of the running app. All data FICTIONAL (tests/fictional.py).",
            "chrome": subprocess.run([str(Path('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome')), "--version"],
                                     capture_output=True, text=True).stdout.strip(),
            "shots": manifest}, indent=2) + "\n")
        print(json.dumps({k: idle[k] for k in idle if k != "samples"}, indent=2))
    finally:
        code = s.stop()
        print("server exit code", code)


if __name__ == "__main__":
    main()
