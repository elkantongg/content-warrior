"""V7/V8: verify the Resolve render with ffprobe/ffmpeg only. Usage: verify_mp4.py <mp4> <expected_frames> <out.json>"""
import json, subprocess, sys
mp4, expected, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
def run(*a): return subprocess.run(a, capture_output=True, text=False)
probe = json.loads(run("ffprobe", "-v", "error", "-count_frames", "-show_streams", "-show_format", "-of", "json", mp4).stdout)
v = [s for s in probe["streams"] if s["codec_type"] == "video"][0]
a = [s for s in probe["streams"] if s["codec_type"] == "audio"]
dec = run("ffmpeg", "-v", "error", "-i", mp4, "-f", "null", "-")
# expected segments (timeline frames) and source colours (RGB) from make_media.sh
SEG = [("A_red", 0, 150, (200, 30, 30)), ("B_green", 150, 250, (30, 160, 60)),
       ("C_blue", 250, 400, (30, 70, 200)), ("D_endcard", 400, expected, (230, 200, 30))]
def sample(frame):
    raw = run("ffmpeg", "-v", "error", "-i", mp4, "-vf",
              f"select=eq(n\\,{frame}),crop=16:16:952:532,scale=1:1:flags=area,format=rgb24",
              "-frames:v", "1", "-f", "rawvideo", "-").stdout
    return tuple(raw[:3])
samples, boundaries = [], []
for name, s, e, rgb in SEG:
    got = sample((s + e) // 2)
    samples.append({"segment": name, "frame": (s + e) // 2, "expected": rgb, "got": got,
                    "ok": all(abs(g - x) <= 25 for g, x in zip(got, rgb))})
for name, s, e, rgb in SEG:  # informational: first and last frame of each segment
    for f in (s, e - 1):
        got = sample(f)
        boundaries.append({"segment": name, "frame": f, "got": got,
                           "matches_segment": all(abs(g - x) <= 25 for g, x in zip(got, rgb))})
fr = v["r_frame_rate"].split("/")
res = {
    "file": mp4, "codec": v["codec_name"], "width": v["width"], "height": v["height"],
    "fps": int(fr[0]) / int(fr[1]), "frames": int(v["nb_read_frames"]), "expected_frames": expected,
    "audio_streams": [{"codec": s["codec_name"], "rate": s.get("sample_rate")} for s in a],
    "duration_s": float(probe["format"]["duration"]), "decode_stderr": dec.stderr.decode()[:2000],
    "samples": samples, "boundaries": boundaries,
}
res["V7"] = (res["codec"] == "h264" and (res["width"], res["height"]) == (1920, 1080) and res["fps"] == 25
             and abs(res["frames"] - expected) <= 1 and dec.returncode == 0 and not dec.stderr and bool(a))
res["V8"] = all(s["ok"] for s in samples)
json.dump(res, open(out, "w"), indent=2)
print(json.dumps({k: res[k] for k in ("codec", "width", "height", "fps", "frames", "audio_streams", "duration_s", "V7", "V8")}))
for s in samples: print(s)
for b in boundaries: print(b)
