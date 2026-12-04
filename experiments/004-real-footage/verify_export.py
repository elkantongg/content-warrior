"""General export verifier (ffprobe/ffmpeg only). Content-agnostic.

Usage: verify_export.py FILE --width W --height H --fps F --frames N
                        [--frame-tol 1] [--codec h264] [--audio required|forbidden|any]
Prints one JSON object. Exit 0 = valid, 1 = invalid (any failed check or any error), 2 = usage.
"""
import argparse
import json
import os
import subprocess
import sys
from fractions import Fraction


def run(*a):
    return subprocess.run(a, capture_output=True, timeout=600)


def verify(path, width, height, fps, frames, frame_tol=1, codec="h264", audio="required"):
    res = {"file": path, "checks": {}}
    c = res["checks"]
    c["exists"] = os.path.isfile(path)
    c["non_empty"] = c["exists"] and os.path.getsize(path) > 0
    if not c["non_empty"]:
        return res, False
    res["bytes"] = os.path.getsize(path)
    pr = run("ffprobe", "-v", "error", "-count_frames", "-show_streams", "-show_format", "-of", "json", path)
    c["ffprobe_rc0"] = pr.returncode == 0
    res["ffprobe_stderr"] = pr.stderr.decode(errors="replace")[:400]
    try:
        pj = json.loads(pr.stdout)
    except ValueError:
        return res, False
    vs = [s for s in pj.get("streams", []) if s.get("codec_type") == "video"]
    aus = [s for s in pj.get("streams", []) if s.get("codec_type") == "audio"]
    c["one_video_stream"] = len(vs) == 1
    if not vs:
        return res, False
    v = vs[0]
    rate = Fraction(v.get("r_frame_rate", "0/1")) if v.get("r_frame_rate", "0/0") != "0/0" else Fraction(0)
    n = int(v.get("nb_read_frames") or 0)
    dur = float(pj.get("format", {}).get("duration") or 0)
    res.update(codec=v.get("codec_name"), width=v.get("width"), height=v.get("height"),
               fps=float(rate), frames=n, expected_frames=frames, duration=dur, audio_streams=len(aus))
    c["codec"] = v.get("codec_name") == codec
    c["dimensions"] = (v.get("width"), v.get("height")) == (width, height)
    c["fps"] = abs(float(rate) - fps) < 0.01
    c["frame_count"] = abs(n - frames) <= frame_tol
    c["duration_consistent"] = fps > 0 and abs(dur - frames / fps) <= 0.2
    c["audio"] = {"required": bool(aus), "forbidden": not aus, "any": True}[audio]
    dec = run("ffmpeg", "-v", "error", "-xerror", "-i", path, "-map", "0", "-f", "null", "-")
    c["decode_clean"] = dec.returncode == 0 and not dec.stderr.strip()
    res["decode_stderr"] = dec.stderr.decode(errors="replace")[:400]
    return res, all(c.values())


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--width", type=int, required=True)
    ap.add_argument("--height", type=int, required=True)
    ap.add_argument("--fps", type=float, required=True)
    ap.add_argument("--frames", type=int, required=True)
    ap.add_argument("--frame-tol", type=int, default=1)
    ap.add_argument("--codec", default="h264")
    ap.add_argument("--audio", choices=("required", "forbidden", "any"), default="required")
    try:
        a = ap.parse_args(argv)
    except SystemExit:
        return 2
    try:
        res, ok = verify(a.file, a.width, a.height, a.fps, a.frames, a.frame_tol, a.codec, a.audio)
    except Exception as e:  # noqa: BLE001 - any error is a failed verification, never a pass
        res, ok = {"file": a.file, "error": repr(e)}, False
    res["valid"] = ok
    print(json.dumps(res))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
