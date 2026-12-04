"""Experiment 006: grounded visual interpretation with a local vision model (Ollama).

Usage: python3 probe.py <exp005_run_dir>  -> out/run-<ts>/results.json
Inputs are SYNTHETIC exp 005 frames + evidence. Output is model inference, checked against
ground truth and the cited evidence by deterministic code. See README for the criteria.
"""
import base64
import json
import os
import subprocess
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
EXP5 = os.path.join(HERE, "..", "005-reference-intelligence")
sys.path.insert(0, EXP5)
import semantic as SEM  # noqa: E402  (compact, check_strict, PROMPT from exp 005)

MODEL = "qwen3-vl:4b"
URL = "http://127.0.0.1:11434/api/generate"
# Attempt 2 settings. Attempt 1 used 400/900 tokens and the default 4096 context: this tag ignores
# think:false and its thinking used the whole budget (17/24 empty replies), and task B
# (about 11.4k tokens with 9 images) was rejected with HTTP 400.
LIMITS = {"timeout_s": 180, "num_predict": 1500, "brief_num_predict": 2500, "brief_num_ctx": 16384, "seed": 1}
FIXTURES = ("t1_cuts_25", "t2_hard_25", "t3_portrait_30")
CATS = ["solid_colour", "black", "colour_bars_or_stripes", "test_pattern", "fractal", "smooth_gradient", "noisy_texture"]
COLOURS = ["red", "orange", "yellow", "green", "blue", "purple", "pink", "brown", "grey", "white", "black"]
KIND_CAT = {"bars": "colour_bars_or_stripes", "rgb": "colour_bars_or_stripes", "testsrc2": "test_pattern",
            "spin": "test_pattern", "mandel": "fractal", "grad": "smooth_gradient", "life": "noisy_texture",
            "cells": "noisy_texture"}
COLOUR_NAME = {"c03030": "red", "3060c0": "blue", "40a040": "green", "a0a0a0": "grey", "3c3c3c": "grey",
               "4b4b4b": "grey", "d08020": "orange", "000000": "black"}

FRAME_PROMPT = """You are inspecting ONE frame from a video, shown in the image, together with its
measured evidence record (JSON below). Answer ONLY with JSON:
{{"category": one of {cats},
 "dominant_colour": one of {cols},
 "description": "at most 2 sentences describing only what is visible",
 "mentions_text_people_or_objects": true if the frame shows readable text, people or real-world objects, else false,
 "evidence_ids": ["the id of the evidence record"],
 "timestamps": [the t_start of that record]}}
Do not guess meaning, brand or story. EVIDENCE: {ev}"""


def call(prompt, images, num_predict, num_ctx=None):
    body = json.dumps({"model": MODEL, "prompt": prompt, "images": images, "stream": False, "format": "json",
                       "think": False, "keep_alive": 0, "options": {"temperature": 0, "seed": LIMITS["seed"],
                                                    "num_predict": num_predict,
                                                    **({"num_ctx": num_ctx} if num_ctx else {})}}).encode()
    t0 = time.time()
    req = urllib.request.Request(URL, body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=LIMITS["timeout_s"]) as r:
        res = json.load(r)
    return res, round(time.time() - t0, 2)


def jpeg512(png):
    out = subprocess.run(["ffmpeg", "-v", "error", "-i", png, "-vf", "scale=512:-2", "-q:v", "3", "-f", "mjpeg", "pipe:"],
                         capture_output=True, check=True).stdout
    return base64.b64encode(out).decode()


def gt_for(gt, frame):
    s = next(s for s in gt["shots"] if s["start"] <= frame <= s["end"])
    cat = ("black" if s.get("arg") == "000000" else "solid_colour") if s["kind"] == "color" else KIND_CAT[s["kind"]]
    return {"gt_shot": s["id"], "kind": s["kind"], "category": cat,
            "colour": COLOUR_NAME.get(s.get("arg")) if s["kind"] == "color" else None}


def main(run5):
    run = os.path.join(HERE, "out", "run-" + time.strftime("%Y%m%d-%H%M%S"))
    os.makedirs(run)
    gts = json.load(open(os.path.join(EXP5, "media", "ground_truth.json")))["fixtures"]
    task_a, t0 = [], time.time()
    for fx in FIXTURES:
        a = json.load(open(os.path.join(run5, fx, "analysis.json")))
        shot_ev = {e["value"]["id"]: e for e in a["evidence"] if e["type"] == "shot"}
        for s in a["shots"]:
            ev = shot_ev[s["id"]]
            rec = {"id": ev["id"], "type": "shot", "t_start": ev["t_start"], "t_end": ev["t_end"], "value": ev["value"]}
            png = os.path.join(run5, fx, "frames", "f%06d.png" % s["representative_frame"])
            row = {"fixture": fx, "shot": s["id"], "frame": s["representative_frame"], "evidence": rec,
                   "truth": gt_for(gts[fx], s["representative_frame"])}
            try:
                res, secs = call(FRAME_PROMPT.format(cats=CATS, cols=COLOURS, ev=json.dumps(rec)), [jpeg512(png)],
                                 LIMITS["num_predict"])
                row["seconds"], row["raw"] = secs, res.get("response", "")
                row["done_reason"], row["eval_count"] = res.get("done_reason"), res.get("eval_count")
                row["thinking_chars"] = len(res.get("thinking") or "")
                ans = json.loads(row["raw"])
                need = ("category", "dominant_colour", "description", "mentions_text_people_or_objects", "evidence_ids", "timestamps")
                row["valid"] = isinstance(ans, dict) and all(k in ans for k in need)
                row["answer"] = ans
            except Exception as e:  # noqa: BLE001 - recorded failure, not retried
                row["valid"], row["error"] = False, repr(e)
            if row.get("valid"):
                ans, tr = row["answer"], row["truth"]
                row["category_ok"] = ans["category"] == tr["category"]
                row["colour_ok"] = (ans["dominant_colour"] == tr["colour"]) if tr["colour"] else None
                ts = ans["timestamps"] if isinstance(ans["timestamps"], list) else []
                row["grounded"] = ans["evidence_ids"] == [rec["id"]] and bool(ts) and all(
                    isinstance(t, (int, float)) and abs(t - rec["t_start"]) <= 0.05 for t in ts)
                row["no_invention_flag"] = ans["mentions_text_people_or_objects"] is False
            task_a.append(row)
            print(fx, s["id"], row.get("seconds"), row["truth"]["category"], "->",
                  row.get("answer", {}).get("category"), row.get("answer", {}).get("dominant_colour"),
                  "G" if row.get("grounded") else "-", row.get("error", ""), flush=True)
    # Task B: the exp 005 R9 brief, now with the t2 representative frames attached.
    a2 = json.load(open(os.path.join(run5, "t2_hard_25", "analysis.json")))
    ev2 = SEM.compact(a2)
    imgs = [jpeg512(os.path.join(run5, "t2_hard_25", "frames", "f%06d.png" % s["representative_frame"])) for s in a2["shots"]]
    prompt = SEM.PROMPT.format(evidence=json.dumps(ev2)) + "\nThe images are the representative frames of the shots, in order."
    brief = {"input": "t2_hard_25 evidence + %d frames" % len(imgs)}
    try:
        res, secs = call(prompt, imgs, LIMITS["brief_num_predict"], LIMITS["brief_num_ctx"])
        brief.update(seconds=secs, raw=res.get("response", ""), done_reason=res.get("done_reason"),
                     thinking_chars=len(res.get("thinking") or ""))
        obs = json.loads(brief["raw"]).get("observations", [])
        brief["strict"] = SEM.check_strict(obs, ev2)
    except Exception as e:  # noqa: BLE001
        brief["error"] = repr(e)
    ok = [r for r in task_a if r.get("valid")]
    solid = [r for r in ok if r["colour_ok"] is not None]
    summary = {"calls": len(task_a), "valid": len(ok),
               "V1_category_acc": round(sum(r["category_ok"] for r in ok) / len(task_a), 3),
               "V2_colour_acc": round(sum(r["colour_ok"] for r in solid) / max(len([r for r in task_a if r["truth"]["colour"]]), 1), 3),
               "V3_flag_all_false": all(r["no_invention_flag"] for r in ok) and len(ok) == len(task_a),
               "V4_grounded": round(sum(r["grounded"] for r in ok) / len(task_a), 3),
               "V5_strict": brief.get("strict") and "%d/%d" % (sum(x["grounded_strict"] for x in brief["strict"]), len(brief["strict"])),
               "V6_valid_rate": round(len(ok) / len(task_a), 3),
               "V7": {"total_s": round(time.time() - t0, 1), "max_call_s": max([r.get("seconds") or 0 for r in task_a] + [brief.get("seconds") or 0]),
                      "mean_call_s": round(sum(r.get("seconds") or 0 for r in task_a) / len(task_a), 2)}}
    out = {"kind": "model_inference", "label": "NOT creative judgement; checked against synthetic ground truth",
           "model": MODEL, "runtime": "Ollama local", "limits": LIMITS, "source_run": os.path.basename(run5.rstrip("/")),
           "summary": summary, "task_a": task_a, "task_b": brief}
    json.dump(out, open(os.path.join(run, "results.json"), "w"), indent=1)
    print(json.dumps(summary, indent=1))
    for x in brief.get("strict", []):
        print("  [%s] %s | %s | bad %s" % ("OK" if x["grounded_strict"] else "XX", x["claim"], x["cited"], x["unsupported_numbers"]))


if __name__ == "__main__":
    main(sys.argv[1])
