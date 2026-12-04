#!/usr/bin/env python3
"""Experiment 001 runner. Stdlib only; uses installed Chrome + ffmpeg.
Each run writes to a new timestamped directory and never overwrites prior output."""
import copy, hashlib, json, re, subprocess, tempfile, time
from pathlib import Path

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
HERE = Path(__file__).resolve().parent
TEMPLATE = (HERE / "template.html").read_text()
PHOTO = HERE / "assets" / "synthetic-photo.jpg"


def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def chrome(args, profile):
    cmd = [CHROME, "--headless", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
           "--no-default-browser-check", "--disable-extensions", f"--user-data-dir={profile}",
           "--force-device-scale-factor=1", "--virtual-time-budget=4000", *args]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
    if r.returncode != 0:
        raise RuntimeError(f"chrome exit {r.returncode}: {r.stderr[-1500:]}")
    return r.stdout


def screenshot_verified(size, png, hp, profile, max_attempts=4):
    """One-shot headless screenshots occasionally capture before an image tile is rastered
    (observed run-20261204-172342: 1 bad frame in ~42). Accept only two consecutive identical renders."""
    prev = None
    for i in range(1, max_attempts + 1):
        chrome([size, f"--screenshot={png}", hp.as_uri()], profile)
        h = sha(png)
        if h == prev:
            return i
        prev = h
    raise RuntimeError(f"{png.name}: no two consecutive identical renders in {max_attempts} attempts")


def render(spec, spec_path, out, profile):
    """Render every asset in a spec. Writes HTML (working source), PNG, PDF, manifest."""
    out.mkdir(parents=True, exist_ok=False)
    manifest = {"spec": spec_path.name, "spec_sha256": sha(spec_path), "assets": []}
    for a in spec["assets"]:
        data = {**spec["brand"], **a, "photo": PHOTO.as_uri()}
        hp = out / f"{a['id']}.html"
        hp.write_text(TEMPLATE.replace("/*SPEC*/null", json.dumps(data)))
        png, pdf, size = out / f"{a['id']}.png", out / f"{a['id']}.pdf", f"--window-size={a['w']},{a['h']}"
        attempts = screenshot_verified(size, png, hp, profile)
        chrome([size, f"--print-to-pdf={pdf}", "--no-pdf-header-footer", hp.as_uri()], profile)
        dom = chrome([size, "--dump-dom", hp.as_uri()], profile)
        m = re.search(r'<script id="layout" type="application/json">(.*?)</script>', dom, re.S)
        manifest["assets"].append({"id": a["id"], "w": a["w"], "h": a["h"],
            "png": png.name, "png_sha256": sha(png), "png_render_attempts": attempts, "pdf": pdf.name, "pdf_sha256": sha(pdf),
            "layout": json.loads(m.group(1)) if m else None})
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2))
    return manifest


def dims(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height", "-of", "csv=p=0", str(p)], capture_output=True, text=True, check=True)
    w, h = r.stdout.strip().split(",")
    return int(w), int(h)


def rgb(p):
    return subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                          capture_output=True, check=True).stdout


def diff_bbox(a, b):
    """Bounding box (x0,y0,x1,y1) and count of differing pixels between two same-size PNGs."""
    w, h = dims(a)
    ra, rb = rgb(a), rgb(b)
    assert len(ra) == len(rb) == w * h * 3
    row, box, n = w * 3, None, 0
    for y in range(h):
        sa, sb = ra[y * row:(y + 1) * row], rb[y * row:(y + 1) * row]
        if sa == sb:
            continue
        xs = [x for x in range(w) if sa[x * 3:x * 3 + 3] != sb[x * 3:x * 3 + 3]]
        n += len(xs)
        x0, x1 = xs[0], xs[-1]
        box = [x0, y, x1, y] if box is None else [min(box[0], x0), box[1], max(box[2], x1), y]
    return box, n


def pdf_pages(p):
    data = Path(p).read_bytes()
    return data[:4] == b"%PDF", len(re.findall(rb"/Type\s*/Page(?![a-zA-Z])", data))


def asset(m, i): return next(a for a in m["assets"] if a["id"] == i)


def main():
    if not PHOTO.exists():  # SYNTHETIC stand-in for founder photography
        PHOTO.parent.mkdir(exist_ok=True)
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                        "gradients=s=2160x2880:c0=0x3b2a20:c1=0xa77b52:c2=0x1d1714:n=3:seed=7:speed=0,format=rgb24",
                        "-frames:v", "1", "-q:v", "2", str(PHOTO)], check=True)
    run = HERE / "out" / time.strftime("run-%Y%m%d-%H%M%S")
    profile = tempfile.mkdtemp(prefix="exp001-chrome-")
    specs = HERE / "specs"
    v1 = json.loads((specs / "v1.json").read_text())

    # Derive v2 (targeted revision) and v3 (overflow probe) from v1; persist them as versioned specs.
    v2 = copy.deepcopy(v1); v2["version"] = 2
    asset(v2, "feed-4x5")["headline"] = "Patience, roasted light."
    v3 = copy.deepcopy(v1); v3["version"] = 3
    asset(v3, "feed-4x5")["headline"] = "An extraordinarily long headline that a client might send at the very last minute before launch."
    for n, s in (("v2", v2), ("v3", v3)):
        (specs / f"{n}.json").write_text(json.dumps(s, indent=2) + "\n")

    t0 = time.time()
    m1 = render(v1, specs / "v1.json", run / "v1", profile)
    m1r = render(v1, specs / "v1.json", run / "v1-repeat", profile)
    v1_hashes = {a["id"]: a["png_sha256"] for a in m1["assets"]}
    m2 = render(v2, specs / "v2.json", run / "v2", profile)
    m3 = render(v3, specs / "v3.json", run / "v3", profile)
    elapsed = round(time.time() - t0, 1)

    R = {}
    R["P1_dimensions"] = all(dims(run / "v1" / a["png"]) == (a["w"], a["h"]) for a in m1["assets"])
    R["P2_pdf_valid_single_page"] = all(pdf_pages(run / "v1" / a["pdf"]) == (True, 1) for a in m1["assets"])
    R["P3_deterministic"] = all(diff_bbox(run / "v1" / a["png"], run / "v1-repeat" / a["png"])[1] == 0 for a in m1["assets"])

    box, n = diff_bbox(run / "v1" / "feed-4x5.png", run / "v2" / "feed-4x5.png")
    h1, h2 = asset(m1, "feed-4x5")["layout"]["slots"]["headline"], asset(m2, "feed-4x5")["layout"]["slots"]["headline"]
    t = 2
    allowed = [min(h1["x"], h2["x"]) - t, min(h1["y"], h2["y"]) - t,
               max(h1["x"] + h1["w"], h2["x"] + h2["w"]) + t, max(h1["y"] + h1["h"], h2["y"] + h2["h"]) + t]
    R["P4_revision_scoped"] = bool(n) and box[0] >= allowed[0] and box[1] >= allowed[1] and box[2] <= allowed[2] and box[3] <= allowed[3]
    R["P5_untouched_asset_identical"] = diff_bbox(run / "v1" / "story-9x16.png", run / "v2" / "story-9x16.png")[1] == 0
    R["P6_versions_preserved"] = all(sha(run / "v1" / f"{i}.png") == h for i, h in v1_hashes.items()) and all((run / v / "manifest.json").exists() for v in ("v1", "v2", "v3"))
    R["P7_overflow_flagged"] = asset(m3, "feed-4x5")["layout"]["slots"]["headline"]["overflow"] is True and not any(
        s["overflow"] for a in m1["assets"] for s in a["layout"]["slots"].values())
    R["P8_fonts_recorded_and_resolved"] = all(all(a["layout"]["fonts"].values()) and a["layout"]["photo_loaded"] for a in m1["assets"])

    results = {"run": run.name, "render_seconds_4_versions_8_assets": elapsed, "criteria": R,
               "revision_diff": {"changed_pixels": n, "bbox": box, "allowed_bbox": allowed},
               "all_pass": all(R.values())}
    (run / "results.json").write_text(json.dumps(results, indent=2))
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
