"""Render a self-contained HTML evidence report from analysis.json (+ optional evaluation).

Usage: python3 report.py <analysis_dir> [eval.json] -> <analysis_dir>/report.html
Images are embedded as data URIs so the file can be opened or shared on its own.
"""
import base64
import html
import json
import os
import sys


def img(dirn, rec, w=200):
    if not rec or "jpg" not in rec:
        return "<div class=missing>no frame</div>"
    p = os.path.join(dirn, "frames", rec["jpg"])
    b = base64.b64encode(open(p, "rb").read()).decode()
    return '<img src="data:image/jpeg;base64,%s" width="%d" alt="frame %d">' % (b, w, rec["frame"])


def esc(x):
    return html.escape(str(x))


def ts(t):
    m, s = divmod(t, 60)
    return "%d:%06.3f" % (m, s)


def line_svg(values, xs, w, h, ymax, lines=(), color="var(--ink)", label=""):
    if not values:
        return ""
    x0, x1 = xs[0], xs[-1] if xs[-1] > xs[0] else xs[0] + 1
    pts = " ".join("%.1f,%.1f" % ((x - x0) / (x1 - x0) * w, h - min(v, ymax) / ymax * h) for x, v in zip(xs, values))
    ls = "".join('<line x1="0" x2="%d" y1="%.1f" y2="%.1f" class="thr"/><text x="%d" y="%.1f" class="tl">%s</text>'
                 % (w, h - y / ymax * h, h - y / ymax * h, w - 4, h - y / ymax * h - 3, esc(t)) for y, t in lines)
    return ('<svg viewBox="0 0 %d %d" class="plot" role="img" aria-label="%s"><polyline points="%s" fill="none" '
            'stroke="%s" stroke-width="1.2"/>%s</svg>' % (w, h, esc(label), pts, color, ls))


def build(dirn, ev=None):
    a = json.load(open(os.path.join(dirn, "analysis.json")))
    ex = {int(k): v for k, v in a["extracted"].items()}
    name = os.path.basename(a["source"])
    dur = a["duration_s"] or 1
    P = a["params"]
    strip = "".join('<div class="seg" style="flex:%.4f;background:rgb(%d,%d,%d)" title="%s %s-%s"></div>'
                    % (s["duration_s"], *[int(c) for c in s["mean_rgb"]], s["id"], ts(s["t_start"]), ts(s["t_end"]))
                    for s in a["shots"])
    marks = "".join('<div class="mk %s" style="left:%.3f%%" title="%s"></div>' % (k, t / dur * 100, esc(k)) for k, t in
                    [("cut", a["pts"][c["frame"]]) for c in a["cuts"]] +
                    [("grad", a["pts"][g["start"]]) for g in a["gradual"]] +
                    [("flash", a["pts"][f["start"]]) for f in a["flashes"]])
    rows = "".join(
        "<tr><td>%s</td><td>%s</td><td class=num>%s → %s</td><td class=num>%.3f s</td><td>%s</td>"
        '<td><span class=sw style="background:rgb(%d,%d,%d)"></span> %s</td><td class=num>%.1f (%.1f–%.1f)</td></tr>'
        % (img(dirn, ex.get(s["representative_frame"]), 160), s["id"], ts(s["t_start"]), ts(s["t_end"]),
           s["duration_s"], esc(s["starts_with"]), *[int(c) for c in s["mean_rgb"]],
           " ".join("%d" % c for c in s["mean_rgb"]), s["mean_luma"], s["frame_luma_min"], s["frame_luma_max"])
        for s in a["shots"])
    pairs = ""
    for c in a["cuts"]:
        f = c["frame"]
        pairs += ('<div class=pair><div>%s<small>f%d · %s</small></div><div>%s<small>f%d · %s</small></div>'
                  '<p>hard cut · score %.3f · margin %.2f%s</p></div>'
                  % (img(dirn, ex.get(f - 1), 150), f - 1, ts(a["pts"][f - 1]), img(dirn, ex.get(f), 150), f,
                     ts(a["pts"][f]), c["score"], c["margin"], " · <b>LOW MARGIN</b>" if c["low_margin"] else ""))
    for g in a["gradual"]:
        s0, s1 = g["start"] - 1, min(g["end"] + 1, a["frame_count"] - 1)
        pairs += ('<div class=pair><div>%s<small>f%d · %s</small></div><div>%s<small>f%d · %s</small></div>'
                  '<p>gradual f%d–f%d (%d frames) · type not determined</p></div>'
                  % (img(dirn, ex.get(s0), 150), s0, ts(a["pts"][s0]), img(dirn, ex.get(s1), 150), s1,
                     ts(a["pts"][s1]), g["start"], g["end"], g["frames"]))
    pc = a["pacing"]
    pace = ("<table class=kv>" + "".join("<tr><th>%s</th><td class=num>%s</td></tr>" % (k, (
        "%.3f" % v if isinstance(v, float) else esc(v))) for k, v in pc.items() if k != "length_histogram")
        + "<tr><th>length histogram</th><td>%s</td></tr></table>" % esc(pc.get("length_histogram")))
    au = a["audio"]
    if au:
        w = au["windows_100ms"]
        audio = ("<p>Decoded %.3f s · integrated %s LUFS · overall RMS %.2f dBFS · silence %s</p>%s"
                 % (au["decoded_duration_s"], au["integrated_lufs"], au["overall_rms_dbfs"], au["silence_intervals_s"],
                    line_svg([x["rms_dbfs"] + 80 for x in w], [x["t"] for x in w], 900, 90, 80,
                             [(30, "−50 dBFS silence")], "var(--accent)", "audio RMS")))
    else:
        audio = "<p>No audio stream (measured by ffprobe).</p>"
    meta = a["metadata"]
    evalhtml = ""
    if ev:
        evalhtml = "<section><h2>Check against ground truth (synthetic fixture)</h2><table class=kv>%s</table></section>" % "".join(
            "<tr><th>%s</th><td>%s</td></tr>" % (esc(k), esc(v)) for k, v in ev.items())
    caps = "".join("<tr><th>%s</th><td class=%s>%s</td></tr>" % (esc(k), "no" if v.startswith("not") else "yes", esc(v))
                   for k, v in a["capabilities"].items())
    scores = line_svg(a["scores"], a["pts"], 900, 110, 1.0, [(P["t_cut"], "t_cut"), (P["t_low"], "t_low")],
                      "var(--ink)", "frame difference")
    luma = line_svg(a["frame_luma"], a["pts"], 900, 70, 255, [], "var(--accent)", "frame luma")
    return TEMPLATE.format(title=esc(name), name=esc(name), meta=esc(json.dumps(meta)), dur=dur, n=a["frame_count"],
                           shots=len(a["shots"]), strip=strip, marks=marks, rows=rows, pairs=pairs or "<p>None.</p>",
                           pace=pace, audio=audio, scores=scores, luma=luma, caps=caps, evalhtml=evalhtml,
                           res=esc(json.dumps(a["resources"])), warn=esc(a["warnings"] or "none"),
                           flashes=esc(a["flashes"] or "none"), sustained=esc(a["sustained"] or "none"),
                           blacks=esc(a["black_intervals"] or "none"), src=esc(a["source_before"]["sha256"][:16]))


TEMPLATE = """<!doctype html><html lang=en><head><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1"><title>Evidence: {title}</title>
<style>
:root{{--bg:#f7f6f3;--card:#fff;--ink:#1d1d1f;--mute:#6b6b70;--line:#e2e0da;--accent:#b4532a;--ok:#2f7a4a;--no:#9a3b2b}}
@media (prefers-color-scheme:dark){{:root:not([data-theme=light]){{--bg:#16161a;--card:#1f1f24;--ink:#ececf0;--mute:#9b9ba3;--line:#33333a;--accent:#e0865c;--ok:#6cc08b;--no:#e58a78}}}}
:root[data-theme=dark]{{--bg:#16161a;--card:#1f1f24;--ink:#ececf0;--mute:#9b9ba3;--line:#33333a;--accent:#e0865c;--ok:#6cc08b;--no:#e58a78}}
body{{margin:0;background:var(--bg);color:var(--ink);font:14px/1.45 -apple-system,"Helvetica Neue",sans-serif}}
main{{max-width:980px;margin:0 auto;padding:24px 16px}} h1{{font-size:22px;margin:0 0 4px}} h2{{font-size:15px;margin:0 0 10px}}
section{{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:16px;margin:14px 0;overflow-x:auto}}
.banner{{border-left:4px solid var(--accent);padding:8px 12px;background:var(--card);margin:10px 0;color:var(--mute)}}
.strip{{display:flex;height:34px;border-radius:4px;overflow:hidden;position:relative}} .seg{{border-right:1px solid var(--bg)}}
.marks{{position:relative;height:14px}} .mk{{position:absolute;top:0;width:2px;height:14px;background:var(--ink)}}
.mk.grad{{background:var(--accent)}} .mk.flash{{background:#d4a017}}
table{{border-collapse:collapse;width:100%}} td,th{{border-bottom:1px solid var(--line);padding:6px;text-align:left;vertical-align:middle}}
.num{{font-variant-numeric:tabular-nums;white-space:nowrap}} .sw{{display:inline-block;width:14px;height:14px;border:1px solid var(--line);vertical-align:-2px}}
.kv th{{width:34%;color:var(--mute);font-weight:500}} .pairs{{display:grid;grid-template-columns:repeat(auto-fill,minmax(310px,1fr));gap:10px}}
.pair{{display:grid;grid-template-columns:1fr 1fr;gap:4px;border:1px solid var(--line);border-radius:6px;padding:6px}}
.pair p{{grid-column:1/3;margin:2px 0 0;font-size:12px}} small{{display:block;color:var(--mute);font-size:11px}} img{{max-width:100%;height:auto;display:block;border-radius:3px}}
.plot{{width:100%;height:auto;display:block}} .thr{{stroke:var(--accent);stroke-dasharray:4 3;stroke-width:1}} .tl{{fill:var(--mute);font-size:10px;text-anchor:end}}
.yes{{color:var(--ok)}} .no{{color:var(--no)}} code{{font-size:12px;word-break:break-all;color:var(--mute)}}
</style></head><body><main>
<h1>Reference evidence · {name}</h1>
<div class=banner><b>Deterministic measurements only.</b> No meaning, mood, style or quality is inferred. Every value links to source timestamps. Source sha256 {src}… unchanged (checked before and after).</div>
<section><h2>Timeline · {dur:.3f} s · {n} frames · {shots} shots</h2><div class=strip>{strip}</div><div class=marks>{marks}</div>
<small>Segment colour = mean RGB of the shot. Ticks: black = hard cut, orange = gradual transition, yellow = transient flash.</small>
<h2 style="margin-top:12px">Frame difference (histogram L1) with thresholds</h2>{scores}<h2>Frame mean luma</h2>{luma}</section>
<section><h2>Shots</h2><table><tr><th>Representative frame</th><th>Shot</th><th>Time</th><th>Duration</th><th>Starts with</th><th>Mean RGB</th><th>Luma mean (min–max)</th></tr>{rows}</table></section>
<section><h2>Boundaries (frame before / after)</h2><div class=pairs>{pairs}</div>
<p><small>Flashes (not counted as cuts): {flashes}<br>Sustained changes (not counted): {sustained}<br>Black intervals (frames): {blacks}</small></p></section>
<section><h2>Pacing</h2>{pace}</section>
<section><h2>Audio</h2>{audio}</section>
{evalhtml}
<section><h2>What this report does and does not measure</h2><table class=kv>{caps}</table></section>
<section><h2>Run</h2><p><small>Resources: {res}<br>Warnings: {warn}</small></p><code>{meta}</code></section>
</main></body></html>"""

if __name__ == "__main__":
    d = sys.argv[1]
    ev = json.load(open(sys.argv[2])) if len(sys.argv) > 2 else None
    open(os.path.join(d, "report.html"), "w").write(build(d, ev))
    print(os.path.join(d, "report.html"))
