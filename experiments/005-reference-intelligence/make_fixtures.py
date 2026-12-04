"""Generate LABELLED SYNTHETIC fixtures with known ground truth for experiment 005.

Writes media/<name>.mp4 (gitignored, reproducible) and media/ground_truth.json (kept).
Frame indices are 0-based output frame numbers. A hard cut boundary is the index of the first
frame of the new shot. A gradual transition is an inclusive window [start, end] of mixed frames.
Usage: python3 make_fixtures.py [outdir]
"""
import json
import math
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "media")
G = "640x360"  # generated size; scaled to the fixture size


def src(kind, rate, arg=""):
    """A lavfi video source. Every shot gets temporal noise so frames are never identical."""
    base = {
        "testsrc2": "testsrc2=s=%s:r=%s" % (G, rate),
        "bars": "smptehdbars=s=%s:r=%s" % (G, rate),
        "mandel": "mandelbrot=s=%s:r=%s" % (G, rate),
        "cells": "cellauto=s=%s:r=%s:rule=%s" % (G, rate, arg or "30"),
        "life": "life=s=%s:r=%s:mold=10:ratio=0.2:life_color=#40c070:death_color=#202040" % (G, rate),
        "rgb": "rgbtestsrc=s=%s:r=%s" % (G, rate),
        "grad": "gradients=s=%s:r=%s:speed=0.02:seed=%s" % (G, rate, arg or "7"),
        "color": "color=c=0x%s:s=%s:r=%s" % (arg, G, rate),
        "spin": "testsrc2=s=%s:r=%s,rotate=a=5*t:c=0x303030" % (G, rate),
    }[kind]
    noise = ",noise=alls=6:allf=t" if kind in ("color", "bars", "rgb") else ""
    return base + noise


# Each element: (shot_id, kind, arg, frames, opts). Consecutive elements with the same shot_id
# are one shot (used for the flash). opts: "dissolve": d frames into this element;
# "fade_in"/"fade_out": k frames; "event": label recorded as a non-boundary event.
FIXTURES = {
    # DEV: used ONLY to calibrate thresholds. Never scored.
    "dev_mixed_25": {"size": "1280x720", "rate": "25", "audio": "tone", "elements": [
        ("a", "grad", "3", 40, {}), ("b", "bars", "", 30, {}), ("c", "life", "", 55, {}),
        ("d", "testsrc2", "", 45, {"dissolve": 20}), ("e", "color", "806040", 20, {}),
        ("e", "color", "ffffff", 2, {"event": "flash"}), ("e", "color", "806040", 25, {}),
        ("f", "color", "707070", 30, {}), ("g", "color", "828282", 30, {}),
        ("h", "mandel", "", 40, {"fade_out": 12}), ("k", "color", "000000", 8, {}),
        ("m", "cells", "90", 35, {"fade_in": 12}), ("n", "spin", "", 50, {}), ("o", "rgb", "", 15, {})]},
    # TEST 1: hard cuts of varied length (incl. an 8-frame shot), flat-colour shots with known RGB.
    "t1_cuts_25": {"size": "1280x720", "rate": "25", "audio": "tone_gap", "elements": [
        ("s1", "testsrc2", "", 50, {}), ("s2", "color", "c03030", 23, {}), ("s3", "mandel", "", 75, {}),
        ("s4", "color", "3060c0", 12, {}), ("s5", "life", "", 40, {}), ("s6", "grad", "11", 100, {}),
        ("s7", "color", "40a040", 31, {}), ("s8", "bars", "", 8, {}), ("s9", "cells", "30", 60, {}),
        ("s10", "color", "a0a0a0", 45, {}), ("s11", "rgb", "", 25, {}), ("s12", "spin", "", 70, {})]},
    # TEST 2: hard cases. Dissolve, flash inside a shot, fade-out/black/fade-in, low-contrast cut,
    # fast rotation without a cut. No audio stream.
    "t2_hard_25": {"size": "1280x720", "rate": "25", "audio": None, "elements": [
        ("A", "testsrc2", "", 60, {}), ("B", "mandel", "", 60, {"dissolve": 25}),
        ("C", "bars", "", 35, {}), ("C", "color", "ffffff", 3, {"event": "flash"}),
        ("C", "bars", "", 35, {"fade_out": 15}), ("K", "color", "000000", 10, {}),
        ("D", "cells", "110", 50, {"fade_in": 15}), ("E1", "color", "3c3c3c", 40, {}),
        ("E2", "color", "4b4b4b", 40, {}), ("F", "spin", "", 75, {}), ("G", "grad", "5", 40, {})]},
    # TEST 3: portrait 30 fps, no audio, three shots.
    "t3_portrait_30": {"size": "720x1280", "rate": "30", "audio": None, "elements": [
        ("p1", "grad", "21", 45, {}), ("p2", "color", "d08020", 30, {}), ("p3", "testsrc2", "", 60, {})]},
}


def build(name, fx):
    rate = fx["rate"]
    w, h = fx["size"].split("x")
    fr = eval(rate)  # noqa: S307 - constant from this file
    num, _, den = rate.partition("/")
    tb = "%s/%s" % (den or "1", num)  # timebase 1/fps, so xfade inputs match
    inputs, chains, gt = [], [], {"name": name, "synthetic": True, "rate": rate, "size": fx["size"],
                                  "boundaries": [], "gradual": [], "events": [], "shots": []}
    for i, (sid, kind, arg, n, o) in enumerate(fx["elements"]):
        inputs += ["-f", "lavfi", "-i", src(kind, rate, arg)]
        f = "[%d:v]trim=end_frame=%d,setpts=PTS-STARTPTS,scale=%s:%s:flags=bicubic,format=yuv420p,setsar=1,settb=%s" % (i, n, w, h, tb)
        if o.get("fade_out"):
            f += ",fade=t=out:start_frame=%d:nb_frames=%d" % (n - o["fade_out"], o["fade_out"])
        if o.get("fade_in"):
            f += ",fade=t=in:start_frame=0:nb_frames=%d" % o["fade_in"]
        chains.append(f + "[e%d]" % i)
    pos, cur, prev_sid, shot_start = 0, None, None, 0
    for i, (sid, kind, arg, n, o) in enumerate(fx["elements"]):
        if cur is None:
            cur, pos = "[e0]", n
            prev_sid = sid
            gt["shots"].append({"id": sid, "start": 0, "kind": kind, "arg": arg})
            continue
        lab = "[c%d]" % i
        if o.get("dissolve"):
            d = o["dissolve"]
            chains.append("%s[e%d]xfade=transition=fade:duration=%f:offset=%f,settb=%s%s" % (cur, i, d / fr, (pos - d) / fr, tb, lab))
            gt["gradual"].append({"type": "dissolve", "start": pos - d, "end": pos - 1, "into": sid})
            start = pos - d
            pos = pos - d + n
        else:
            chains.append("%s[e%d]concat=n=2:v=1:a=0,settb=%s%s" % (cur, i, tb, lab))
            start = pos
            pos += n
        cur = lab
        if o.get("event"):
            gt["events"].append({"type": o["event"], "start": start, "end": start + n - 1, "shot": sid})
        if sid != prev_sid:
            if o.get("fade_in"):
                gt["gradual"].append({"type": "fade_in", "start": start, "end": start + o["fade_in"] - 1, "into": sid})
            elif fx["elements"][i - 1][4].get("fade_out"):
                k = fx["elements"][i - 1][4]["fade_out"]
                gt["gradual"].append({"type": "fade_out", "start": start - k, "end": start - 1, "into": sid})
            elif not o.get("dissolve"):
                gt["boundaries"].append(start)
            gt["shots"].append({"id": sid, "start": start, "kind": kind, "arg": arg})
        prev_sid = sid
    gt["frames"] = pos
    gt["duration"] = pos / fr
    for j, s in enumerate(gt["shots"]):
        s["end"] = (gt["shots"][j + 1]["start"] if j + 1 < len(gt["shots"]) else pos) - 1
        if s["kind"] == "color":
            s["rgb"] = [int(s["arg"][k:k + 2], 16) for k in (0, 2, 4)]
    cmd = ["ffmpeg", "-v", "error", "-y"] + inputs
    amap = []
    if fx["audio"]:
        dur = pos / fr
        if fx["audio"] == "tone":
            expr = "0.3*sin(2*PI*330*t)"
            gt["audio"] = {"segments": [{"start": 0, "end": dur, "amp": 0.3}], "silence": []}
        else:  # tone_gap: 440 Hz amp 0.5 until 6 s, silence 6-8 s, 880 Hz amp 0.25 after
            expr = "0.5*sin(2*PI*440*t)*lt(t\\,6)+0.25*sin(2*PI*880*t)*gte(t\\,8)"
            gt["audio"] = {"segments": [{"start": 0, "end": 6, "amp": 0.5}, {"start": 8, "end": dur, "amp": 0.25}],
                           "silence": [[6.0, 8.0]]}
        for seg in gt["audio"]["segments"]:
            seg["rms_dbfs"] = round(20 * math.log10(seg["amp"] / math.sqrt(2)), 3)
        gt["audio"]["duration"] = dur
        cmd += ["-f", "lavfi", "-i", "aevalsrc=%s:s=48000:d=%f" % (expr, dur)]
        amap = ["-map", "%d:a" % len(fx["elements"]), "-c:a", "aac", "-b:a", "192k"]
    else:
        gt["audio"] = None
    cmd += ["-filter_complex", ";".join(chains), "-map", cur, "-c:v", "libx264", "-preset", "fast", "-crf", "18",
            "-pix_fmt", "yuv420p", "-r", rate] + amap + [os.path.join(OUT, name + ".mp4")]
    subprocess.run(cmd, check=True)
    return gt


def counter(name, rate, vfr=False):
    """Frame-counter fixture: frame n has luma Y = 16 + 4*(n mod 50) (lossless x264, no B-frames)."""
    n = 200 if vfr else 300
    vf = "color=c=black:s=320x180:r=%s,trim=end_frame=%d,format=yuv420p,geq=lum='16+4*mod(N\\,50)':cb=128:cr=128" % (
        "50" if vfr else rate, n)
    gt = {"name": name, "synthetic": True, "frames": n, "counter": "Y = 16 + 4*(n mod 50)"}
    if vfr:  # frames 0-99 at 25 fps spacing, 100-199 at 50 fps spacing
        # Integer ticks of the 1/50 source timebase. (Run 1 used N/25/TB, which float-truncated 24
        # frames to 20 ms early, so the intended schedule was not what the file stored.)
        vf += ",setpts='if(lt(N\\,100)\\,2*N\\,100+N)'"
        gt["pts"] = [i / 25 if i < 100 else 4 + (i - 100) / 50 for i in range(n)]
        extra = ["-fps_mode", "passthrough", "-video_track_timescale", "1000"]
    else:
        fr = eval(rate)  # noqa: S307
        gt["pts"] = [i / fr for i in range(n)]
        extra = []
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", vf, "-c:v", "libx264", "-qp", "0",
                    "-bf", "0", "-pix_fmt", "yuv420p"] + extra + [os.path.join(OUT, name + ".mp4")], check=True)
    gt["rate"], gt["vfr"] = rate, vfr
    return gt


if __name__ == "__main__" and sys.argv[-1] == "--only-vfr":
    # Regenerate only the VFR counter (other fixtures use unseeded random sources and are kept).
    OUT = os.path.join(HERE, "media")
    p = os.path.join(OUT, "t5_counter_vfr.mp4")
    if os.path.exists(p):
        os.remove(p)
    allgt = json.load(open(os.path.join(OUT, "ground_truth.json")))
    allgt["fixtures"]["t5_counter_vfr"] = counter("t5_counter_vfr", None, vfr=True)
    os.chmod(p, 0o444)
    json.dump(allgt, open(os.path.join(OUT, "ground_truth.json"), "w"), indent=1)
    sys.exit(0)

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for f in os.listdir(OUT):  # regenerate from scratch (sources are made read-only below)
        if f.endswith(".mp4"):
            os.remove(os.path.join(OUT, f))
    allgt = {"note": "SYNTHETIC fixtures with known ground truth (experiment 005).", "fixtures": {}}
    for name, fx in FIXTURES.items():
        allgt["fixtures"][name] = build(name, fx)
    allgt["fixtures"]["t4_counter_2997"] = counter("t4_counter_2997", "30000/1001")
    allgt["fixtures"]["t5_counter_vfr"] = counter("t5_counter_vfr", None, vfr=True)
    for f in os.listdir(OUT):
        if f.endswith(".mp4"):
            os.chmod(os.path.join(OUT, f), 0o444)  # sources are read-only from here on
    json.dump(allgt, open(os.path.join(OUT, "ground_truth.json"), "w"), indent=1)
    print(json.dumps({k: (v.get("frames"), len(v.get("boundaries", [])), len(v.get("gradual", [])))
                      for k, v in allgt["fixtures"].items()}))
