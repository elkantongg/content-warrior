"""Verify a render with ffprobe/ffmpeg only. Usage: verify_mp4.py <mp4> <w> <h> <expected_frames>
Segments and source colours come from ../002-editable-video-roundtrip/make_media.sh. Timeline: A0-150 B150-250 C250-400 D400-450."""
import json, subprocess, sys
mp4, W, H, N = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
run = lambda *a: subprocess.run(a, capture_output=True)
pr = run("ffprobe", "-v", "error", "-count_frames", "-show_streams", "-show_format", "-of", "json", mp4)
res = {"file": mp4.rsplit("/", 1)[-1], "ffprobe_rc": pr.returncode, "ffprobe_err": pr.stderr.decode()[:500]}
try:
    pj = json.loads(pr.stdout)
    v = [s for s in pj["streams"] if s["codec_type"] == "video"][0]
except Exception as e:
    res.update(valid=False, reason="unreadable: %r" % e)
    print(json.dumps(res)); sys.exit(0)
a = [s for s in pj["streams"] if s["codec_type"] == "audio"]
dec = run("ffmpeg", "-v", "error", "-i", mp4, "-f", "null", "-")
n, d = v["r_frame_rate"].split("/")
res.update(codec=v["codec_name"], width=v["width"], height=v["height"], fps=int(n) / int(d),
           frames=int(v.get("nb_read_frames", 0)), expected_frames=N, audio=bool(a),
           decode_clean=(dec.returncode == 0 and not dec.stderr))
SEG = [("A_red", 0, 150, (200, 30, 30)), ("B_green", 150, 250, (30, 160, 60)),
       ("C_blue", 250, 400, (30, 70, 200)), ("D_endcard", 400, 450, (230, 200, 30))]
def px(f):
    raw = run("ffmpeg", "-v", "error", "-i", mp4, "-vf",
              f"select=eq(n\\,{f}),crop=16:16:{W//2-8}:{H//2-8},scale=1:1:flags=area,format=rgb24",
              "-frames:v", "1", "-f", "rawvideo", "-").stdout
    return tuple(raw[:3])
res["samples"] = []
for name, s, e, rgb in SEG:
    for f in (s, (s + e) // 2, e - 1):
        got = px(f)
        res["samples"].append({"seg": name, "frame": f, "got": got,
                               "ok": len(got) == 3 and all(abs(g - x) <= 25 for g, x in zip(got, rgb))})
res["valid"] = (res["codec"] == "h264" and (res["width"], res["height"]) == (W, H) and res["fps"] == 25
                and abs(res["frames"] - N) <= 1 and res["decode_clean"] and res["audio"]
                and all(s["ok"] for s in res["samples"]))
print(json.dumps(res))
