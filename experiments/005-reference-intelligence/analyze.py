"""Deterministic reference-video inspection (experiment 005). Python stdlib + ffmpeg/ffprobe only.

Produces MEASUREMENTS with source timestamps. It does not interpret meaning, style or quality.
Usage: python3 analyze.py <video> <outdir> [params.json]
Writes <outdir>/analysis.json and <outdir>/frames/*.png|*.jpg. The source is opened read-only.
"""
import array
import hashlib
import json
import math
import os
import re
import resource
import statistics
import subprocess
import sys
import time

S = 64  # analysis raster (S x S, area-averaged)
BINS = 16
VERSION = "005-analyze/1"

DEFAULT_PARAMS = {  # overwritten by params.json (calibrated on the DEV fixture only)
    "t_cut": 0.35, "ratio": 3.0, "window": 8, "t_low": 0.06, "flash_lookahead": 4,
    "gradual_min": 4, "gradual_max": 50, "low_margin": 1.25, "silence_dbfs": -50.0, "silence_min_s": 0.3,
    "black_luma": 16.0, "max_extract": 120, "merge_gap": 2,
}

CAPABILITIES = {  # what this pipeline does and does NOT measure (R7)
    "metadata": "measured (ffprobe)",
    "frame_timestamps": "measured (ffprobe best_effort_timestamp; VFR-safe)",
    "hard_cuts": "measured (histogram distance; accuracy only known on synthetic fixtures)",
    "gradual_transitions": "measured, low confidence (twin comparison; dissolve/fade not distinguished)",
    "colour_brightness": "measured (decoded RGB means; SDR decode; HDR not tone-mapped, unverified)",
    "audio_levels_silence": "measured (RMS/peak/silence/EBU R128 integrated)",
    "camera_or_subject_motion": "not_measured",
    "typography_text_overlays": "not_measured (no OCR installed)",
    "objects_faces_people": "not_measured",
    "transcription_speech": "not_measured (no ASR installed)",
    "music_structure_beats": "not_measured",
    "narrative_story_structure": "not_measured",
    "style_mood_quality_brand_fit": "not_measured (requires model inference or human judgement)",
}


def sh(*a, **k):
    return subprocess.run(a, capture_output=True, **k)


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def fingerprint(p):
    st = os.stat(p)
    return {"sha256": sha256(p), "size": st.st_size, "mtime_ns": st.st_mtime_ns}


# ---- metadata -------------------------------------------------------------------------------
def probe(path):
    pj = json.loads(sh("ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", path,
                       check=True).stdout)
    v = next((s for s in pj["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in pj["streams"] if s["codec_type"] == "audio"), None)
    rot = 0
    for sd in (v or {}).get("side_data_list", []):
        if "rotation" in sd:
            rot = int(sd["rotation"])
    meta = {"format": pj["format"].get("format_name"), "duration_s": float(pj["format"].get("duration", 0)),
            "bytes": int(pj["format"].get("size", 0)), "video": None, "audio": None}
    if v:
        meta["video"] = {k: v.get(k) for k in ("codec_name", "profile", "width", "height", "pix_fmt", "r_frame_rate",
                                                "avg_frame_rate", "color_transfer", "color_primaries", "color_space",
                                                "color_range", "bits_per_raw_sample")}
        meta["video"]["rotation"] = rot
        meta["video"]["hdr_transfer"] = v.get("color_transfer") in ("smpte2084", "arib-std-b67")
    if a:
        meta["audio"] = {k: a.get(k) for k in ("codec_name", "channels", "channel_layout", "sample_rate", "duration")}
    return meta


def frame_pts(path):
    out = sh("ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
             "frame=best_effort_timestamp_time,duration_time", "-of", "csv=p=0", path, check=True).stdout.decode()
    pts, durs = [], []
    for line in out.split():
        f = line.split(",")
        pts.append(float(f[0]))
        durs.append(float(f[1]) if len(f) > 1 and f[1] not in ("", "N/A") else None)
    return pts, durs


# ---- per-frame measurements -----------------------------------------------------------------


def frame_stats(path):
    """Decode every frame at S x S RGB through a pipe (passthrough: no frame drop/dup)."""
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", path, "-map", "0:v:0", "-vf",
                          "scale=%d:%d:flags=area,format=rgb24" % (S, S), "-fps_mode", "passthrough",
                          "-f", "rawvideo", "pipe:"], stdout=subprocess.PIPE)
    size, n, out = S * S * 3, S * S, []
    table = bytes(min(i * BINS // 256, BINS - 1) for i in range(256))
    while True:
        buf = p.stdout.read(size)
        if len(buf) < size:
            break
        st = {}
        hist = []
        for c, name in enumerate("rgb"):
            ch = buf[c::3]
            st[name] = sum(ch) / n
            t = ch.translate(table)
            hist.append([t.count(bytes([b])) for b in range(BINS)])
        st["luma"] = 0.2126 * st["r"] + 0.7152 * st["g"] + 0.0722 * st["b"]
        st["hist"] = hist
        out.append(st)
    p.wait()
    return out, p.returncode


def hdist(h1, h2):
    """Histogram L1 distance, normalised to [0, 1] (mean over channels)."""
    tot = 0
    for c in range(3):
        tot += sum(abs(x - y) for x, y in zip(h1[c], h2[c]))
    return tot / (2 * S * S * 3)


# ---- shot boundaries ------------------------------------------------------------------------
def detect(frames, P):
    n = len(frames)
    d = [0.0] + [hdist(frames[i]["hist"], frames[i - 1]["hist"]) for i in range(1, n)]
    cuts, flashes, gradual, sustained, skip = [], [], [], [], set()
    W = P["window"]
    for i in range(1, n):
        if i in skip:
            continue
        s = d[i]
        neigh = [d[j] for j in range(max(1, i - W), min(n, i + W + 1)) if j != i]
        med = statistics.median(neigh) if neigh else 0.0
        if s >= P["t_cut"] and s >= P["ratio"] * max(med, 0.01):
            back = None
            for j in range(1, P["flash_lookahead"] + 1):
                if i + j < n and hdist(frames[i - 1]["hist"], frames[i + j]["hist"]) < P["t_low"]:
                    back = j
                    break
            if back:
                flashes.append({"start": i, "end": i + back - 1, "score": round(s, 4)})
                skip.update(range(i, i + back + 1))
                continue
            margin = s / P["t_cut"]
            cuts.append({"frame": i, "score": round(s, 4), "local_median": round(med, 4),
                         "margin": round(margin, 3), "low_margin": margin < P["low_margin"]})
            skip.add(i)
    cut_set = {c["frame"] for c in cuts}
    blocked = cut_set | {f for fl in flashes for f in range(fl["start"], fl["end"] + 2)}
    i = 1
    while i < n:  # twin comparison over frames that are not hard cuts / flashes
        if i in blocked or d[i] < P["t_low"]:
            i += 1
            continue
        j = i
        while j + 1 < n and j + 1 not in blocked and d[j + 1] >= P["t_low"]:
            j += 1
        length = j - i + 1
        total = hdist(frames[i - 1]["hist"], frames[j]["hist"])
        if length >= P["gradual_min"] and total >= P["t_cut"]:
            rec = {"start": i, "end": j, "frames": length, "start_to_end_distance": round(total, 4),
                   "accumulated": round(sum(d[i:j + 1]), 4)}
            (gradual if length <= P["gradual_max"] else sustained).append(rec)
        i = j + 1
    # Calibration finding (dev fixture): a fade from black often starts with one large histogram
    # jump (all pixels leave the black bin), which looks like a hard cut next to the fade. A cut
    # within `merge_gap` frames of a gradual window is merged into that window.
    for g in gradual:
        near = [c for c in cuts if g["start"] - P["merge_gap"] <= c["frame"] <= g["end"] + P["merge_gap"]]
        for c in near:
            cuts.remove(c)
            g["start"], g["end"] = min(g["start"], c["frame"]), max(g["end"], c["frame"])
            g["frames"] = g["end"] - g["start"] + 1
            g.setdefault("merged_cuts", []).append(c)
    return d, cuts, flashes, gradual, sustained


# ---- pacing ---------------------------------------------------------------------------------
HIST_EDGES = (0.5, 1, 2, 4, 8)


def pacing(durations, total_s):
    """Pure arithmetic over shot durations (seconds). Tested against hand-computed values."""
    n = len(durations)
    if n == 0:
        return {"shots": 0}
    hist, lo = {}, 0.0
    for e in HIST_EDGES + (math.inf,):
        key = "%g-%gs" % (lo, e) if e != math.inf else ">=%gs" % lo
        hist[key] = sum(1 for x in durations if lo <= x < e)
        lo = e
    return {"shots": n, "cuts": n - 1, "total_s": total_s, "mean_s": sum(durations) / n,
            "median_s": statistics.median(durations), "min_s": min(durations), "max_s": max(durations),
            "stdev_s": statistics.pstdev(durations), "shots_per_min": n / total_s * 60,
            "cuts_per_min": (n - 1) / total_s * 60, "length_histogram": hist}


# ---- frame extraction ------------------------------------------------------------------------
def extract(path, indices, outdir):
    """Extract exact frame indices as PNG (lossless) + JPEG thumbnail; return decoder-side pts."""
    idx = sorted(set(indices))
    if not idx:
        return {}
    os.makedirs(outdir, exist_ok=True)
    out = {}
    # Run 1 finding: a select expression with ~144 terms made ffmpeg fail ("Cannot allocate
    # memory") and every frame came back missing. Extract in chunks of 40.
    for c0 in range(0, len(idx), 40):
        out.update(_extract_chunk(path, idx[c0:c0 + 40], outdir))
    return out


def _extract_chunk(path, idx, outdir):
    expr = "+".join("eq(n\\,%d)" % k for k in idx)
    r = sh("ffmpeg", "-v", "info", "-y", "-i", path, "-map", "0:v:0", "-vf", "select='%s',showinfo" % expr,
           "-fps_mode", "passthrough", os.path.join(outdir, "tmp_%04d.png"))
    shown = [float(m) for m in re.findall(r"\bpts_time:\s*([-\d.e]+)", r.stderr.decode(errors="replace"))]
    out = {}
    for j, k in enumerate(idx):
        tmp, png = os.path.join(outdir, "tmp_%04d.png" % (j + 1)), os.path.join(outdir, "f%06d.png" % k)
        if not os.path.exists(tmp):
            out[k] = {"error": "not extracted"}
            continue
        os.replace(tmp, png)
        jpg = png[:-4] + ".jpg"
        sh("ffmpeg", "-v", "error", "-y", "-i", png, "-vf", "scale=320:-2", "-q:v", "4", jpg)
        out[k] = {"png": os.path.basename(png), "jpg": os.path.basename(jpg),
                  "decoder_pts": shown[j] if j < len(shown) else None}
    return out


# ---- audio -----------------------------------------------------------------------------------
AR = 16000


def audio_measure(path, P):
    raw = sh("ffmpeg", "-v", "error", "-i", path, "-map", "0:a:0", "-ac", "1", "-ar", str(AR), "-f", "s16le",
             "pipe:").stdout
    x = array.array("h")
    x.frombytes(raw[: len(raw) // 2 * 2])
    win, wins = AR // 10, []
    for k in range(0, len(x) - win + 1, win):
        seg = x[k:k + win]
        ms = sum(v * v for v in seg) / win
        pk = max(abs(min(seg)), abs(max(seg)))
        wins.append({"t": k / AR, "rms_dbfs": db(math.sqrt(ms) / 32768), "peak_dbfs": db(pk / 32768)})
    silence, run = [], None
    for w in wins:
        if w["rms_dbfs"] < P["silence_dbfs"]:
            run = run or [w["t"], w["t"]]
            run[1] = w["t"] + 0.1
        elif run:
            silence.append(run) if run[1] - run[0] >= P["silence_min_s"] else None
            run = None
    if run and run[1] - run[0] >= P["silence_min_s"]:
        silence.append(run)
    lufs = re.findall(r"I:\s+(-?[\d.]+|-inf) LUFS", sh("ffmpeg", "-nostats", "-i", path, "-map", "0:a:0", "-af",
                                                        "ebur128", "-f", "null", "-").stderr.decode(errors="replace"))
    return {"decoded_duration_s": len(x) / AR, "sample_rate_analysis": AR, "downmix": "mono average",
            "windows_100ms": wins, "silence_intervals_s": [[round(a, 2), round(b, 2)] for a, b in silence],
            "integrated_lufs": float(lufs[-1]) if lufs and lufs[-1] != "-inf" else None,
            "overall_rms_dbfs": db(math.sqrt(sum(v * v for v in x) / max(len(x), 1)) / 32768)}, x


def db(v):
    return round(20 * math.log10(v), 3) if v > 0 else -120.0


def segment_rms(x, t0, t1):
    seg = x[int(t0 * AR):int(t1 * AR)]
    return db(math.sqrt(sum(v * v for v in seg) / max(len(seg), 1)) / 32768)


def scdet_baseline(path):
    r = sh("ffmpeg", "-v", "info", "-i", path, "-map", "0:v:0", "-vf", "scdet=threshold=10", "-f", "null", "-")
    return [float(t) for t in re.findall(r"lavfi\.scd\.time:\s*([\d.]+)", r.stderr.decode(errors="replace"))]


# ---- main -----------------------------------------------------------------------------------
def analyze(path, outdir, P):
    t0 = time.time()
    os.makedirs(outdir, exist_ok=True)
    before = fingerprint(path)
    meta = probe(path)
    pts, durs = frame_pts(path)
    frames, rc = frame_stats(path)
    warnings = []
    if rc != 0:
        warnings.append("decoder exited %d" % rc)
    if len(frames) != len(pts):
        warnings.append("decoded %d frames but ffprobe listed %d timestamps" % (len(frames), len(pts)))
    n = min(len(frames), len(pts))
    frames, pts = frames[:n], pts[:n]
    last_dur = durs[n - 1] if n and durs[n - 1] else (pts[-1] - pts[-2] if n > 1 else 0)
    end_t = pts[-1] + last_dur if n else 0.0
    d, cuts, flashes, gradual, sustained = detect(frames, P)

    bnds = sorted([(c["frame"], "cut") for c in cuts] + [((g["start"] + g["end"] + 1) // 2, "gradual") for g in gradual])
    starts = [0] + [b for b, _ in bnds]
    trans = {f for g in gradual for f in range(g["start"], g["end"] + 1)} | \
            {f for fl in flashes for f in range(fl["start"], fl["end"] + 1)}
    shots = []
    for k, s0 in enumerate(starts):
        s1 = starts[k + 1] - 1 if k + 1 < len(starts) else n - 1
        t_start, t_end = pts[s0], (pts[s1 + 1] if s1 + 1 < n else end_t)
        interior = [f for f in range(s0, s1 + 1) if f not in trans] or list(range(s0, s1 + 1))
        mid = interior[len(interior) // 2]
        mean = {c: round(sum(frames[f][c] for f in interior) / len(interior), 2) for c in ("r", "g", "b", "luma")}
        shots.append({"id": "shot%02d" % (k + 1), "start_frame": s0, "end_frame": s1, "t_start": round(t_start, 4),
                      "t_end": round(t_end, 4), "duration_s": round(t_end - t_start, 4),
                      "starts_with": "file_start" if k == 0 else bnds[k - 1][1],
                      "mean_rgb": [mean["r"], mean["g"], mean["b"]], "mean_luma": mean["luma"],
                      "frame_luma_min": round(min(frames[f]["luma"] for f in interior), 2),
                      "frame_luma_max": round(max(frames[f]["luma"] for f in interior), 2),
                      "interior_frames": len(interior), "representative_frame": mid})
    blacks, run = [], None
    for i, f in enumerate(frames):
        if f["luma"] < P["black_luma"]:
            run = run or [i, i]
            run[1] = i
        elif run:
            blacks.append(run) if run[1] - run[0] >= 2 else None
            run = None
    if run and run[1] - run[0] >= 2:
        blacks.append(run)

    want = [s["representative_frame"] for s in shots]
    for c in cuts:
        want += [c["frame"] - 1, c["frame"]]
    for g in gradual:
        want += [g["start"] - 1, g["end"] + 1]
    want = [w for w in want if 0 <= w < n][: P["max_extract"]]
    extracted = extract(path, want, os.path.join(outdir, "frames"))
    for k, e in extracted.items():
        e["frame"], e["pts"] = k, pts[k]
        if "error" in e:
            warnings.append("frame %d not extracted" % k)

    audio, x = (audio_measure(path, P) if meta["audio"] else (None, None))
    ev, eid = [], 0

    def add(type_, t0_, t1_, value, method, frames_=None, uncertainty=None):
        nonlocal eid
        eid += 1
        ev.append({"id": "E%04d" % eid, "kind": "measurement", "type": type_, "t_start": round(t0_, 4),
                   "t_end": round(t1_, 4), "frames": frames_, "value": value, "method": method,
                   "uncertainty": uncertainty})

    add("metadata", 0, end_t, meta, "ffprobe")
    for c in cuts:
        add("hard_cut", pts[c["frame"] - 1], pts[c["frame"]], {"score": c["score"], "margin": c["margin"]},
            "histogram L1 distance >= t_cut and >= ratio x local median", [c["frame"] - 1, c["frame"]],
            "low margin: may be a false cut or a strong in-shot change" if c["low_margin"] else None)
    for g in gradual:
        add("gradual_transition", pts[g["start"]], pts[g["end"]], g, "twin comparison",
            [g["start"], g["end"]], "type (dissolve/fade/wipe) not determined; boundary placed at midpoint")
    for fl in flashes:
        add("transient_flash", pts[fl["start"]], pts[min(fl["end"] + 1, n - 1)], fl,
            "large change that returns to the prior look within %d frames" % P["flash_lookahead"],
            [fl["start"], fl["end"]], "treated as in-shot event, not a cut")
    for s_ in sustained:
        add("sustained_change", pts[s_["start"]], pts[s_["end"]], s_, "twin comparison (longer than gradual_max)",
            [s_["start"], s_["end"]], "possibly motion or a very slow transition; not counted as a boundary")
    for s in shots:
        add("shot", s["t_start"], s["t_end"], {k: s[k] for k in ("id", "duration_s", "mean_rgb", "mean_luma",
            "frame_luma_min", "frame_luma_max")}, "frames between detected boundaries; colour = mean of interior frames",
            [s["start_frame"], s["end_frame"]])
    for b in blacks:
        add("black_interval", pts[b[0]], pts[b[1]], {"frames": b[1] - b[0] + 1}, "frame mean luma < %g" % P["black_luma"], b)
    for k, e in sorted(extracted.items()):
        add("frame_image", e["pts"], e["pts"], e, "ffmpeg select=eq(n,K); pts from ffprobe, cross-checked with showinfo", [k])
    if audio:
        add("audio_summary", 0, audio["decoded_duration_s"], {k: audio[k] for k in ("decoded_duration_s",
            "integrated_lufs", "overall_rms_dbfs", "silence_intervals_s")}, "decoded PCM 16 kHz mono; ffmpeg ebur128")
        for a, b in audio["silence_intervals_s"]:
            add("audio_silence", a, b, {"below_dbfs": P["silence_dbfs"]}, "100 ms RMS windows")
    else:
        add("audio_absent", 0, end_t, {"audio_streams": 0}, "ffprobe")

    dur_list = [s["duration_s"] for s in shots]
    pace = pacing(dur_list, end_t)
    add("pacing", 0, end_t, pace, "arithmetic over detected shot durations",
        uncertainty="inherits every boundary error; gradual boundaries placed at transition midpoints")
    after = fingerprint(path)
    ru_s, ru_c = resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN)
    res = {"version": VERSION, "source": os.path.abspath(path), "params": P, "capabilities": CAPABILITIES,
           "labels": {"evidence_kind": "measurement", "is_creative_judgement": False,
                      "note": "Deterministic measurements only. No semantic or creative interpretation."},
           "source_before": before, "source_after": after, "metadata": meta, "frame_count": n,
           "duration_s": end_t, "warnings": warnings, "pts": pts, "scores": [round(v, 4) for v in d],
           "frame_luma": [round(f["luma"], 2) for f in frames], "cuts": cuts, "gradual": gradual,
           "flashes": flashes, "sustained": sustained, "black_intervals": blacks, "shots": shots,
           "pacing": pace, "extracted": {str(k): v for k, v in extracted.items()}, "audio": audio,
           "scdet_baseline_times": scdet_baseline(path), "evidence": ev}
    res["resources"] = {"wall_s": round(time.time() - t0, 3), "peak_rss_self_mb": round(ru_s.ru_maxrss / 2**20, 1),
                        "peak_rss_largest_child_mb": round(ru_c.ru_maxrss / 2**20, 1)}
    with open(os.path.join(outdir, "analysis.json"), "w") as f:
        json.dump(res, f, indent=1)
    res["resources"]["bytes_written"] = sum(os.path.getsize(os.path.join(dp, fn)) for dp, _, fns in os.walk(outdir)
                                            for fn in fns)
    with open(os.path.join(outdir, "analysis.json"), "w") as f:
        json.dump(res, f, indent=1)
    return res, x


if __name__ == "__main__":
    P = dict(DEFAULT_PARAMS)
    if len(sys.argv) > 3:
        P.update(json.load(open(sys.argv[3]))["params"])
    r, _ = analyze(sys.argv[1], sys.argv[2], P)
    print(json.dumps({"shots": len(r["shots"]), "cuts": len(r["cuts"]), "gradual": len(r["gradual"]),
                      "resources": r["resources"], "warnings": r["warnings"]}))
