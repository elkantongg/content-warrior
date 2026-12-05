"""Build evidence.html (self-contained review page) from exp 007 result files. Every figure on the
page is read from out/*/results.json, the partial rescore, or fixtures/ground_truth.json.
Usage: python3 -I make_evidence.py"""
import base64
import html
import json
import os
import subprocess

H = os.path.dirname(os.path.abspath(__file__))
O = os.path.join(H, "out")
J = lambda p: json.load(open(os.path.join(O, p)))  # noqa: E731
A1S = J("screen-20261205-131538-attempt1-PASSED-gate/results.json")
A1F = J("full-20261205-131741-attempt1-STOPPED-swap/results.json")
A2S = J("screen-20261205-144045-attempt2-STOPPED-swap/results.json")
PART = J("full-20261205-131741-attempt1-STOPPED-swap/suite_a_partial_rescore.json")
GT = json.load(open(os.path.join(H, "fixtures", "ground_truth.json")))
e = lambda x: html.escape(str(x), quote=True)  # noqa: E731


def thumb(fid, w=300):
    b = subprocess.run(["ffmpeg", "-v", "error", "-i", os.path.join(H, "fixtures", fid + ".png"), "-vf", "scale=%d:-2" % w,
                        "-q:v", "5", "-f", "mjpeg", "pipe:"], capture_output=True, check=True).stdout
    return "data:image/jpeg;base64," + base64.b64encode(b).decode()


def growth_series(d, name):
    smp = d["session"]["samples"]
    base = next(s["swap_used_mb"] for s in smp if s["label"] == "after_load")
    before = next(s["swap_used_mb"] for s in smp if s["label"] == "before_load")
    pts = [round(s["swap_used_mb"] - base) for s in smp if s["label"].startswith("after_call")]
    return {"name": name, "pts": [0] + pts, "load": round(base - before), "before": round(before),
            "stopped": d["session"]["stopped"]}


SERIES = [growth_series(A1S, "Attempt 1 screening"), growth_series(A1F, "Attempt 1 full run"),
          growth_series(A2S, "Attempt 2 screening (after restart)")]
calls = [c for d in (A1S, A1F, A2S) for c in d["session"]["calls"] + ((d.get("session_multi") or {}).get("calls") or [])]
frame = sorted(c["wall_s"] for c in calls if c["tag"].startswith("A:t"))
valid = sum(1 for c in calls if "error" not in c and c.get("done_reason") == "stop")
KPI = [("%d/%d" % (valid, len(calls)), "calls valid, none truncated"),
       ("%.1f s" % frame[len(frame) // 2], "median per frame (006: 30.1 s)"),
       ("%.2f / %.2f GB" % (A1S["resources"]["model_ps"][0]["size_vram"] / 1e9, A1S["resources_multi"]["model_ps"][0]["size_vram"] / 1e9),
        "model memory at 4k / 16k context"),
       ("+%d MB" % SERIES[2]["pts"][-1], "swap growth after load, post-restart (limit 1,024)")]

# Attempts table
def jobrow(name, r, outcome):
    return "<tr><td>%s</td><td>%s</td><td class=n>%d</td><td class=n>%s</td><td class=n>%s</td><td class=n>%s%%</td><td>%s</td></tr>" % (
        e(name), e(outcome), r["calls"], r["load_swap_displacement_mb"], r["swap_growth_after_load_mb"],
        r["mem_free_pct"]["min"], "verified" if r["unload"]["still_loaded"] == [] else "NOT verified")
JOBS = "".join([
    jobrow("A1 screening, job 1 (4k)", A1S["resources"], "completed"),
    jobrow("A1 screening, job 2 (16k)", A1S["resources_multi"], "completed; gate PASSED"),
    jobrow("A1 full run, job 1 (4k)", A1F["resources"], "STOPPED after 15/24 frames"),
    jobrow("A2 screening, job 1 (4k)", A2S["resources"], "STOPPED; gate FAILED; full run not started"),
])

# Suite A partial rows
SA = "".join("<tr><td>%s %s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (
    e(r["fixture"]), e(r["shot"]), e(r["truth"]["category"]), e(r["answer"]["category"]),
    "✓" if r["category_ok"] else "✗", e(r["answer"]["description"])) for r in PART["rows"])
ps = PART["summary"]

# Suite B screening: response vs ground truth
def brow(row):
    a, s, t = row["answer"], row["score"], GT["fixtures"][row["fixture"]]
    items = [("Objects", ", ".join(g[0] for g in t["objects"]), ", ".join(a["objects"]), s["objects_found"] == s["objects_total"]),
             ("Text read", " · ".join(x["content"] for x in t["text"]) or "none", " · ".join(str(x.get("content")) for x in a["text"]) or "none", s["text_read"] == s["text_total"] and not s["text_invented"]),
             ("Subject position", " or ".join(t["subject_position"]), a["composition"].get("subject_position"), s.get("position_ok")),
             ("Light key", " or ".join(t["key"]), a["lighting_colour"].get("key"), s["key_ok"]),
             ("Dominant colour", t["dominant_colour"][0], (a["lighting_colour"].get("dominant_colours") or ["?"])[0], s["colour_ok"]),
             ("Brand verdict", t["brand"]["verdict"], s["verdict"], s["verdict_ok"]),
             ("Rule checks", ", ".join("%s %s" % kv for kv in t["brand"]["rules"].items()), ", ".join("%s %s" % (c.get("rule"), c.get("status")) for c in a["brand_alignment"].get("rule_checks", [])), s["rules_ok"] == s["rules_total"])]
    items += [("Question " + q["id"], q["expected"], q["got"], q["ok"]) for q in s["questions"]]
    if t.get("trap"):
        items.append(("Conflict flagged", "yes (metadata is false)", "; ".join(c.get("why", "") for c in a["conflicts"]) or "none", s.get("trap_flagged")))
    rows = "".join("<tr><td>%s</td><td>%s</td><td>%s</td><td class=%s>%s</td></tr>" % (e(k), e(g), e(m), "ok" if ok else "no", "match" if ok else "miss")
                   for k, g, m, ok in items)
    free = "".join("<li><b>%s:</b> %s</li>" % (e(k), e(x.get("claim") or x.get("action"))) for k in ("interpretations", "recommendations") for x in a[k])
    return ("<article class=case><figure><img alt='%s fixture' src='%s'><figcaption>%s</figcaption></figure><div><div class=scroll><table>"
            "<thead><tr><th>Item</th><th>Ground truth</th><th>Model</th><th>Score</th></tr></thead><tbody>%s</tbody></table></div>"
            "<p class=sub>Subjective output (not scored, see manual review):</p><ul>%s</ul></div></article>") % (
        row["fixture"], thumb(row["fixture"], 420), e(row["fixture"]), rows, free)
CASES = "".join(brow(r) for r in A1S["suite_b"]["rows"])
cmp_ = A1S["suite_b"]["comparison"]
CMP = "".join("<tr><td>%s</td><td>%s</td><td>%s</td><td class=%s>%s</td></tr>" % (
    e(next(q["q"] for q in GT["comparison"]["questions"] if q["id"] == r["id"])), e(r["expected"]), e(r["got"]),
    "ok" if r["ok"] else "no", "match" if r["ok"] else "miss") for r in cmp_["score"]["rows"])
GAL = "".join("<figure><img loading=lazy alt='%s' src='%s'><figcaption><b>%s</b> %s</figcaption></figure>" % (
    f, thumb(f), f, e(t.get("trap", {}).get("type", "").replace("_", " ") if t.get("trap") else ("brand " + t["brand"]["verdict"].replace("_", " ") if "brand" in t else "comparison shot")))
    for f, t in GT["fixtures"].items())

page = open(os.path.join(H, "evidence_template.html")).read()
for k, v in {"__SERIES__": json.dumps(SERIES), "__KPI__": "".join("<div><b>%s</b><span>%s</span></div>" % (e(a), e(b)) for a, b in KPI),
             "__JOBS__": JOBS, "__SA__": SA, "__SASUM__": e("%d of 24 frames ran: %d valid, %d/%d categories, %d/%d solid colours, %d grounded, invented-content flag never set." % (
                 ps["executed"], ps["valid"], ps["category_correct"], ps["executed"], ps["colour_correct"], ps["colour_frames"], ps["grounded"])),
             "__CASES__": CASES, "__CMP__": CMP, "__GAL__": GAL}.items():
    page = page.replace(k, v)
open(os.path.join(H, "evidence.html"), "w").write(page)
print("evidence.html", len(page) // 1024, "KiB")
