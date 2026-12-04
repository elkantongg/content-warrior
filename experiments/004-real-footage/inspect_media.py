"""Inspect source media without modifying it: ffprobe metadata, VFR detection, display rotation,
sha256/size/mtime, and (for fixtures) reference colours as ffmpeg displays them (autorotated).
Usage: inspect_media.py <media_dir> <out.json>"""
import hashlib
import json
import os
import subprocess
import sys
from fractions import Fraction


def sh(*a):
    return subprocess.run(a, capture_output=True, timeout=300)


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def pixel(path, x_frac, y_frac, t=1.0):
    """RGB of a 16x16 area at a fractional position of the DISPLAYED (autorotated) frame."""
    vf = ("crop=16:16:trunc(iw*%f)-8:trunc(ih*%f)-8,scale=1:1:flags=area,format=rgb24" % (x_frac, y_frac))
    raw = sh("ffmpeg", "-v", "error", "-ss", str(t), "-i", path, "-vf", vf, "-frames:v", "1",
             "-f", "rawvideo", "-").stdout
    return list(raw[:3])


def inspect(path):
    pj = json.loads(sh("ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", path).stdout)
    v = [s for s in pj["streams"] if s["codec_type"] == "video"][0]
    a = [s for s in pj["streams"] if s["codec_type"] == "audio"]
    rot = 0
    for sd in v.get("side_data_list", []) or []:
        if "rotation" in sd:
            rot = int(sd["rotation"])
    pts = [float(x) for x in sh("ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                "packet=pts_time", "-of", "csv=p=0", path).stdout.decode().split() if x not in ("", "N/A")]
    pts.sort()
    deltas = [round(b - a_, 4) for a_, b in zip(pts, pts[1:])]
    uniq = sorted(set(deltas))
    w, h = v["width"], v["height"]
    dw, dh = (h, w) if abs(rot) in (90, 270) else (w, h)
    st = os.stat(path)
    return {
        "file": os.path.basename(path), "bytes": st.st_size, "mtime": st.st_mtime, "sha256": sha256(path),
        "container": pj["format"]["format_name"], "duration": float(pj["format"]["duration"]),
        "codec": v["codec_name"], "codec_tag": v.get("codec_tag_string"), "profile": v.get("profile"),
        "pix_fmt": v.get("pix_fmt"), "coded_size": [w, h], "rotation": rot, "display_size": [dw, dh],
        "orientation": "portrait" if dh > dw else "landscape",
        "r_frame_rate": v["r_frame_rate"], "avg_frame_rate": v["avg_frame_rate"],
        "avg_fps": round(float(Fraction(v["avg_frame_rate"])), 4) if v["avg_frame_rate"] != "0/0" else None,
        "frames": int(v.get("nb_frames") or 0), "frame_interval_set": uniq[:8],
        "vfr": len([d for d in uniq if abs(d - (deltas[0] if deltas else 0)) > 0.002]) > 0,
        "audio": bool(a), "audio_codec": a[0]["codec_name"] if a else None,
        "colour": {k: v.get(k) for k in ("color_space", "color_transfer", "color_primaries", "color_range")},
        # displayed reference colours (ffmpeg autorotate) at top/centre/bottom of the picture
        "ref_rgb": {"top": pixel(path, 0.5, 0.15), "centre": pixel(path, 0.5, 0.5), "bottom": pixel(path, 0.5, 0.85)},
    }


if __name__ == "__main__":
    d, out = sys.argv[1], sys.argv[2]
    res = {f: inspect(os.path.join(d, f)) for f in sorted(os.listdir(d)) if f.endswith((".mp4", ".mov"))}
    with open(out, "w") as f:
        json.dump(res, f, indent=1)
    for k, r in res.items():
        print(k, r["codec"], r["coded_size"], "rot", r["rotation"], r["orientation"], r["r_frame_rate"],
              r["avg_frame_rate"], "vfr" if r["vfr"] else "cfr", "audio" if r["audio"] else "NO-AUDIO", r["ref_rgb"])
