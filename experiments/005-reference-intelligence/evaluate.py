"""Experiment 005 evaluation: run analyze.py on the TEST fixtures with frozen params and score
the criteria in README.md against ground truth. Every miss and false detection is kept.

Usage: python3 evaluate.py  -> out/run-<timestamp>/results.json (+ per-fixture analysis/report)
"""
import json
import os
import resource
import statistics
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import analyze as A  # noqa: E402
import report as REP  # noqa: E402

MEDIA = os.path.join(HERE, "media")
GT = json.load(open(os.path.join(MEDIA, "ground_truth.json")))["fixtures"]
PARAMS = dict(A.DEFAULT_PARAMS, **json.load(open(os.path.join(HERE, "params.json")))["params"])
TESTS = ["t1_cuts_25", "t2_hard_25", "t3_portrait_30", "t4_counter_2997", "t5_counter_vfr"]
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
REQUIRED_NOT_MEASURED = ("camera_or_subject_motion", "typography_text_overlays", "objects_faces_people",
                         "transcription_speech", "music_structure_beats", "narrative_story_structure",
                         "style_mood_quality_brand_fit")


def pacing_unit_tests():
    """R5a: hand-computed expectations."""
    out = []
    p = A.pacing([1.0, 2.0, 3.0, 6.0], 12.0)
    # mean 3, median 2.5, pstdev sqrt(((4+1+0+9)/4)) = sqrt(3.5), cuts/min 3/12*60 = 15
    exp = {"shots": 4, "cuts": 3, "mean_s": 3.0, "median_s": 2.5, "min_s": 1.0, "max_s": 6.0,
           "stdev_s": 3.5 ** 0.5, "shots_per_min": 20.0, "cuts_per_min": 15.0}
    out.append(("4 shots", all(abs(p[k] - v) < 1e-9 for k, v in exp.items())))
    out.append(("histogram bins", p["length_histogram"] == {"0-0.5s": 0, "0.5-1s": 0, "1-2s": 1, "2-4s": 2,
                                                            "4-8s": 1, ">=8s": 0}))
    p = A.pacing([0.32], 0.32)
    out.append(("single shot", p["cuts"] == 0 and p["cuts_per_min"] == 0 and abs(p["mean_s"] - 0.32) < 1e-12))
    p = A.pacing([0.5, 0.5, 8.0], 9.0)  # edges: 0.5 is in [0.5,1), 8.0 in >=8
    out.append(("bin edges", p["length_histogram"]["0.5-1s"] == 2 and p["length_histogram"][">=8s"] == 1
                and abs(p["median_s"] - 0.5) < 1e-12))
    return [{"test": n, "pass": ok} for n, ok in out]


def match(gt, det, tol):
    gt, det, tp, used = sorted(gt), sorted(det), [], set()
    for g in gt:
        best = next((d for d in det if d not in used and abs(d - g) <= tol), None)
        if best is not None:
            used.add(best)
            tp.append((g, best))
    return tp, [g for g in gt if g not in {t[0] for t in tp}], [d for d in det if d not in used]


def gt_boundaries(g):
    return sorted(g["boundaries"] + [(x["start"] + x["end"] + 1) // 2 for x in g["gradual"]])


def durations(starts, pts, end_t):
    """Independent recomputation (R5c): separate code path from analyze.analyze."""
    out = []
    for i, s in enumerate(starts):
        nxt = pts[starts[i + 1]] if i + 1 < len(starts) else end_t
        out.append(nxt - pts[s])
    return out


def counter_check(name, path, outdir, a):
    """R2: extract a spread of exact frames and compare the encoded counter level and pts."""
    g = GT[name]
    n = g["frames"]
    idx = sorted(set(list(range(0, n, 7)) + [1, n - 1, 99, 100, 101] + [int(k) for k in a["extracted"]]))
    idx = [i for i in idx if i < n]
    ex = A.extract(path, idx, os.path.join(outdir, "r2_frames"))
    rows, bad = [], []
    for k in idx:
        e = ex.get(k, {})
        if "png" not in e:
            bad.append({"frame": k, "error": "missing"})
            continue
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", os.path.join(outdir, "r2_frames", e["png"]),
                              "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:"], capture_output=True).stdout
        mean_r = sum(raw[0::3]) / (len(raw) // 3)
        y_est = 16 + mean_r * 219 / 255
        y_exp = 16 + 4 * (k % 50)
        rec = {"frame": k, "y_est": round(y_est, 2), "y_expected": y_exp, "pts_recorded": a["pts"][k],
               "pts_decoder": e.get("decoder_pts"), "pts_truth": g["pts"][k]}
        ok = (abs(y_est - y_exp) <= 2 and abs(a["pts"][k] - g["pts"][k]) <= 0.001
              and e.get("decoder_pts") is not None and abs(e["decoder_pts"] - g["pts"][k]) <= 0.001)
        rows.append(rec)
        if not ok:
            bad.append(rec)
    return {"frames_checked": len(idx), "failures": bad, "sample": rows[:5] + rows[-3:]}


def eval_fixture(name, run_dir):
    g = GT[name]
    path = os.path.join(MEDIA, name + ".mp4")
    outdir = os.path.join(run_dir, name)
    a, x = A.analyze(path, outdir, PARAMS)
    e = {"fixture": name, "synthetic": True}
    e["R1_source_unchanged"] = a["source_before"] == a["source_after"]
    if name.startswith(("t4", "t5")):
        e["R2_counter"] = counter_check(name, path, outdir, a)
        e["frame_count_match"] = a["frame_count"] == g["frames"]
        e["pts_all_match_truth"] = all(abs(p - t) <= 0.001 for p, t in zip(a["pts"], g["pts"]))
        e["detected_cuts_on_counter"] = [c["frame"] for c in a["cuts"]]  # counter has no shots; informational
    else:
        cuts = [c["frame"] for c in a["cuts"]]
        tp, fn, fp = match(g["boundaries"], cuts, 1)
        fp_notes = []
        for f in fp:
            gw = next((w for w in g["gradual"] if w["start"] - 2 <= f <= w["end"] + 2), None)
            ev = next((v for v in g["events"] if v["start"] - 1 <= f <= v["end"] + 1), None)
            fp_notes.append({"frame": f, "t": a["pts"][f], "inside_gt_gradual": gw, "inside_gt_event": ev})
        e["hard_cuts"] = {"gt": len(g["boundaries"]), "tp": len(tp), "fn": [{"frame": f, "t": a["pts"][f]} for f in fn],
                          "fp": fp_notes, "low_margin_detections": [c for c in a["cuts"] if c["low_margin"]]}
        grad = []
        for w in g["gradual"]:
            hit = next((d for d in a["gradual"] if d["start"] <= w["end"] + 2 and d["end"] >= w["start"] - 2), None)
            grad.append({"gt": w, "detected": hit, "result": "detected" if hit else "missed"})
        e["gradual"] = grad
        e["gradual_false"] = [d for d in a["gradual"] if not any(d["start"] <= w["end"] + 2 and d["end"] >= w["start"] - 2
                                                                  for w in g["gradual"])]
        e["events"] = [{"gt": v, "suppressed_as_flash": any(f["start"] <= v["end"] and f["end"] >= v["start"]
                                                            for f in a["flashes"]),
                        "cut_reported_inside": [c for c in cuts if v["start"] - 1 <= c <= v["end"] + 1]}
                       for v in g["events"]]
        e["scdet_baseline"] = baseline(a, g)
        # R5b / R5c
        starts = [0] + sorted([c["frame"] for c in a["cuts"]] + [(d["start"] + d["end"] + 1) // 2 for d in a["gradual"]])
        indep = durations(starts, a["pts"], a["duration_s"])
        e["R5c_independent_durations_equal"] = len(indep) == len(a["shots"]) and all(
            abs(i - s["duration_s"]) <= 1e-4 + 1e-6 for i, s in zip(indep, a["shots"]))
        gstarts = [0] + gt_boundaries(g)
        fr = g["frames"] / g["duration"]
        gt_pace = A.pacing([d for d in durations(gstarts, [i / fr for i in range(g["frames"] + 1)], g["duration"])],
                           g["duration"])
        same = starts == gstarts
        e["R5b"] = {"boundary_sets_identical": same, "gt_pacing": gt_pace, "detected_pacing": a["pacing"],
                    "equal": (all(abs(gt_pace[k] - a["pacing"][k]) < 1e-3 for k in ("mean_s", "median_s", "stdev_s",
                              "cuts_per_min", "min_s", "max_s")) and gt_pace["shots"] == a["pacing"]["shots"]) if same else None}
        # R11 colour
        col = []
        for s in g["shots"]:
            if "rgb" not in s:
                continue
            mid = (s["start"] + s["end"]) // 2
            det = next((d for d in a["shots"] if d["start_frame"] <= mid <= d["end_frame"]), None)
            diff = [abs(p - q) for p, q in zip(det["mean_rgb"], s["rgb"])] if det else None
            col.append({"gt_shot": s["id"], "gt_rgb": s["rgb"], "detected_shot": det and det["id"],
                        "measured_rgb": det and det["mean_rgb"], "max_abs_diff": max(diff) if diff else None,
                        "pass": bool(diff) and max(diff) <= 8})
        e["R11_colour"] = col
    # R11 audio
    if g.get("audio"):
        au = a["audio"]
        segs = [{"gt": s, "measured_rms_dbfs": A.segment_rms(x, s["start"] + 0.2, s["end"] - 0.2)} for s in g["audio"]["segments"]]
        for s in segs:
            s["pass"] = abs(s["measured_rms_dbfs"] - s["gt"]["rms_dbfs"]) <= 0.5
        sil = [{"gt": gsil, "measured": au["silence_intervals_s"],
                "pass": any(abs(m[0] - gsil[0]) <= 0.1 and abs(m[1] - gsil[1]) <= 0.1 for m in au["silence_intervals_s"])}
               for gsil in g["audio"]["silence"]]
        e["R11_audio"] = {"present": au is not None, "segments": segs, "silence": sil,
                          "extra_silence": [m for m in au["silence_intervals_s"]
                                            if not any(abs(m[0] - s[0]) <= 0.1 for s in g["audio"]["silence"])],
                          "duration": {"measured": au["decoded_duration_s"], "gt": g["audio"]["duration"],
                                       "pass": abs(au["decoded_duration_s"] - g["audio"]["duration"]) <= 0.05},
                          "integrated_lufs_reported": au["integrated_lufs"]}
    elif name in GT and "audio" in GT[name]:
        e["R11_audio"] = {"present": a["audio"] is not None, "expected_present": False,
                          "pass": a["audio"] is None and any(v["type"] == "audio_absent" for v in a["evidence"])}
    e["R7_capabilities"] = all(a["capabilities"].get(k, "").startswith("not_measured") for k in REQUIRED_NOT_MEASURED)
    e["R10_all_measurement"] = all(v["kind"] == "measurement" for v in a["evidence"]) and \
        a["labels"]["is_creative_judgement"] is False
    e["R8_resources"] = a["resources"]
    e["evidence_records"] = len(a["evidence"])
    e["warnings"] = a["warnings"]
    summary = {k: v for k, v in e.items() if k in ("hard_cuts", "R1_source_unchanged")}
    if "hard_cuts" in e:
        summary = {"hard cuts": "%d/%d found, %d false" % (e["hard_cuts"]["tp"], e["hard_cuts"]["gt"], len(e["hard_cuts"]["fp"])),
                   "gradual": [x["gt"]["type"] + ": " + x["result"] for x in e["gradual"]],
                   "flash events": [("suppressed" if v["suppressed_as_flash"] and not v["cut_reported_inside"] else "NOT suppressed")
                                    for v in e["events"]] or "none",
                   "false gradual": len(e["gradual_false"]), "colour checks": ["%s %s" % (c["gt_shot"], "ok" if c["pass"] else "FAIL")
                                                                                for c in e["R11_colour"]]}
    json.dump(e, open(os.path.join(outdir, "eval.json"), "w"), indent=1, default=str)
    REP_PATH = os.path.join(outdir, "report.html")
    open(REP_PATH, "w").write(REP.build(outdir, summary))
    pdf = os.path.join(outdir, "report.pdf")
    subprocess.run([CHROME, "--headless", "--disable-gpu", "--no-first-run", "--user-data-dir=" + os.path.join(run_dir, ".chrome"),
                    "--no-pdf-header-footer", "--print-to-pdf=" + pdf, "file://" + REP_PATH], capture_output=True, timeout=120)
    e["R6_report"] = {"html": os.path.exists(REP_PATH), "pdf": os.path.exists(pdf),
                      "html_bytes": os.path.getsize(REP_PATH), "inspected": "see README inspection notes"}
    return e


def baseline(a, g):
    pts = a["pts"]
    det = [min(range(len(pts)), key=lambda i: abs(pts[i] - t)) for t in a["scdet_baseline_times"]]
    tp, fn, fp = match(g["boundaries"], det, 1)
    return {"tool": "ffmpeg scdet threshold=10 (default settings, not tuned)", "tp": len(tp), "fn": fn, "fp": fp}


def main():
    run_dir = os.path.join(HERE, "out", "run-" + time.strftime("%Y%m%d-%H%M%S"))
    os.makedirs(run_dir)
    t0 = time.time()
    res = {"run": os.path.basename(run_dir), "params": PARAMS, "media": "SYNTHETIC fixtures (make_fixtures.py)",
           "R5a_pacing_unit_tests": pacing_unit_tests(), "fixtures": {}}
    for name in TESTS:
        res["fixtures"][name] = eval_fixture(name, run_dir)
    F = res["fixtures"]
    shot_fx = [f for f in F.values() if "hard_cuts" in f]
    tp = sum(f["hard_cuts"]["tp"] for f in shot_fx)
    gt = sum(f["hard_cuts"]["gt"] for f in shot_fx)
    fp = sum(len(f["hard_cuts"]["fp"]) for f in shot_fx)
    recall, precision = tp / gt, tp / (tp + fp) if tp + fp else 0.0
    r2 = [f["R2_counter"] for f in F.values() if "R2_counter" in f]
    col = [c for f in shot_fx for c in f["R11_colour"]]
    aud = [f["R11_audio"] for f in F.values() if "R11_audio" in f]
    aud_ok = all((x.get("pass") if "pass" in x else (x["present"] and all(s["pass"] for s in x["segments"]) and
                  all(s["pass"] for s in x["silence"]) and x["duration"]["pass"])) for x in aud)
    crit = {
        "R1": all(f["R1_source_unchanged"] for f in F.values()),
        "R2": all(not r["failures"] for r in r2) and all(F[k]["pts_all_match_truth"] and F[k]["frame_count_match"] for k in ("t4_counter_2997", "t5_counter_vfr")),
        "R3": {"hard_cut_recall": round(recall, 4), "hard_cut_precision": round(precision, 4), "tp": tp, "gt": gt, "fp": fp,
               "pass": recall >= 0.95 and precision >= 0.95,
               "gradual": [(k, x["gt"]["type"], x["result"]) for k, f in F.items() if "gradual" in f for x in f["gradual"]]},
        "R4": "every FP/FN/low-margin item is listed per fixture under hard_cuts/gradual/events (check by inspection)",
        "R5": {"a": all(t["pass"] for t in res["R5a_pacing_unit_tests"]),
               "b": [(k, f["R5b"]["boundary_sets_identical"], f["R5b"]["equal"]) for k, f in F.items() if "R5b" in f],
               "c": all(f["R5c_independent_durations_equal"] for f in shot_fx)},
        "R6": all(f["R6_report"]["html"] and f["R6_report"]["pdf"] for f in F.values()),
        "R7": all(f["R7_capabilities"] for f in F.values()),
        "R8": {k: f["R8_resources"] for k, f in F.items()},
        "R10": all(f["R10_all_measurement"] for f in F.values()),
        "R11": {"colour_pass": all(c["pass"] for c in col), "colour_checks": len(col), "audio_pass": aud_ok},
    }
    crit["R5"]["pass"] = crit["R5"]["a"] and crit["R5"]["c"] and all(e in (True, None) for _, _, e in crit["R5"]["b"])
    res["criteria"] = crit
    ru_s, ru_c = resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN)
    res["run_resources"] = {"wall_s": round(time.time() - t0, 2), "peak_rss_self_mb": round(ru_s.ru_maxrss / 2**20, 1),
                            "peak_rss_largest_child_mb": round(ru_c.ru_maxrss / 2**20, 1),
                            "bytes_written": sum(os.path.getsize(os.path.join(dp, f)) for dp, _, fs in os.walk(run_dir) for f in fs)}
    json.dump(res, open(os.path.join(run_dir, "results.json"), "w"), indent=1, default=str)
    print(json.dumps({"run": res["run"], "criteria": {k: (v if not isinstance(v, dict) else
                      {kk: vv for kk, vv in v.items() if kk not in ("gradual",)}) for k, v in crit.items() if k != "R8"},
                      "resources": res["run_resources"]}, indent=1, default=str))


if __name__ == "__main__":
    main()
