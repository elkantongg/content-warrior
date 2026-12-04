"""Fixture-specific content checks, separate from the general verifier.

Expected segments come from the FINAL bridge snapshot of the rendered timeline (not hardcoded),
and expected colours from the fixture inspection (ffmpeg's own displayed/autorotated frame).
Checks per V1 segment: centre colour; fit bars (black) where the displayed aspect differs from
the output; upright orientation for clips whose top and bottom differ.
Usage: fixture_checks.py <mp4> <snapshot.json> <media_before.json> <registry.json>
Exit 0 = all pass, 1 = any failure or error."""
import json
import subprocess
import sys

TOL, BLACK = 30, 25


def frame_rgb(mp4, n, W, H):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", mp4, "-vf", "select=eq(n\\,%d)" % n, "-frames:v", "1",
                          "-pix_fmt", "rgb24", "-f", "rawvideo", "-"], capture_output=True, timeout=300).stdout
    if len(raw) != W * H * 3:
        raise ValueError("frame %d: got %d bytes" % (n, len(raw)))
    return raw


def avg(raw, W, x, y, r=8):
    x, y = int(x), int(y)
    acc = [0, 0, 0]
    for yy in range(y - r, y + r):
        row = raw[(yy * W + x - r) * 3:(yy * W + x + r) * 3]
        for i in range(0, len(row), 3):
            for c in range(3):
                acc[c] += row[i + c]
    k = (2 * r) * (2 * r)
    return [round(a / k) for a in acc]


def near(a, b, tol=TOL):
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def check(mp4, snap, media, registry):
    pj = json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                    "stream=width,height", "-of", "json", mp4], capture_output=True).stdout)
    W, H = pj["streams"][0]["width"], pj["streams"][0]["height"]
    out = []
    for it in snap["tracks"]["V1"]["items"]:
        aid = it.get("asset_id")
        f = registry["assets"][aid]["file"]
        m = media[f]
        dw, dh = m["display_size"]
        s = min(W / dw, H / dh)
        rw, rh = dw * s, dh * s
        left, top = (W - rw) / 2, (H - rh) / 2
        ref = m["ref_rgb"]
        a, b = it["start"], it["end"]
        frames = sorted({a + 2, (a + b) // 2, b - 3}) if b - a > 6 else [(a + b) // 2]
        for n in frames:
            raw = frame_rgb(mp4, n, W, H)
            pts = [("centre", W / 2, H / 2, ref["centre"], TOL)]
            if left >= 16:
                pts.append(("bar_left", left / 2, H / 2, [0, 0, 0], BLACK))
            if top >= 16:
                pts.append(("bar_top", W / 2, top / 2, [0, 0, 0], BLACK))
            if not near(ref["top"], ref["bottom"], 60):
                pts += [("upright_top", W / 2, top + 0.15 * rh, ref["top"], TOL),
                        ("upright_bottom", W / 2, top + 0.85 * rh, ref["bottom"], TOL)]
            for name, x, y, exp, tol in pts:
                got = avg(raw, W, x, y)
                out.append({"asset": aid, "file": f, "frame": n, "point": name, "expected": exp, "got": got,
                            "ok": near(got, exp, tol)})
    return {"file": mp4, "size": [W, H], "samples": len(out), "failed": [o for o in out if not o["ok"]],
            "fit": "scale-to-fit (letterbox/pillarbox), not a reframe", "all": out}


if __name__ == "__main__":
    try:
        snap = json.load(open(sys.argv[2]))
        snap = snap.get("snapshot", snap)
        res = check(sys.argv[1], snap, json.load(open(sys.argv[3])), json.load(open(sys.argv[4])))
        res["valid"] = res["samples"] > 0 and not res["failed"]
    except Exception as e:  # noqa: BLE001
        res = {"file": sys.argv[1] if len(sys.argv) > 1 else None, "error": repr(e), "valid": False}
    print(json.dumps({k: v for k, v in res.items() if k != "all"}))
    if len(sys.argv) > 5:
        json.dump(res, open(sys.argv[5], "w"), indent=1)
    sys.exit(0 if res["valid"] else 1)
