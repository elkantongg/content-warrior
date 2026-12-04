"""EXPLORATORY (not an acceptance criterion; added after run 2 passed, because a perfect score on
clean synthetic fixtures is weak evidence). Re-encodes the test fixtures at low resolution and
very low quality, plus a frame-rate change, and re-scores hard cuts with the FROZEN params.
Usage: python3 explore_compression.py <run_dir>"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import analyze as A  # noqa: E402
import evaluate as E  # noqa: E402

VARIANTS = {"crf40_480p": ["-vf", "scale=480:-2", "-crf", "40"],
            "crf28_noise": ["-vf", "noise=alls=18:allf=t", "-crf", "28"]}
run = sys.argv[1]
out = {"note": "EXPLORATORY stress test on degraded copies of synthetic fixtures", "results": []}
for name in ("t1_cuts_25", "t2_hard_25"):
    g = E.GT[name]
    for v, args in VARIANTS.items():
        src = os.path.join(E.MEDIA, "x_%s_%s.mp4" % (name, v))
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(E.MEDIA, name + ".mp4"), "-c:v", "libx264"]
                       + args + ["-an", src], check=True)
        a, _ = A.analyze(src, os.path.join(run, "explore", "%s_%s" % (name, v)), E.PARAMS)
        tp, fn, fp = E.match(g["boundaries"], [c["frame"] for c in a["cuts"]], 1)
        grad = [any(d["start"] <= w["end"] + 2 and d["end"] >= w["start"] - 2 for d in a["gradual"]) for w in g["gradual"]]
        out["results"].append({"fixture": name, "variant": v, "gt_cuts": len(g["boundaries"]), "tp": len(tp), "fn": fn,
                               "fp": fp, "low_margin": [c["frame"] for c in a["cuts"] if c["low_margin"]],
                               "gradual_detected": grad, "flashes": a["flashes"], "sustained": a["sustained"]})
        os.remove(src)
json.dump(out, open(os.path.join(run, "explore_compression.json"), "w"), indent=1)
for r in out["results"]:
    print(r["fixture"], r["variant"], "tp %d/%d fn %s fp %s low %s grad %s flash %d" % (
        r["tp"], r["gt_cuts"], r["fn"], r["fp"], r["low_margin"], r["gradual_detected"], len(r["flashes"])))
