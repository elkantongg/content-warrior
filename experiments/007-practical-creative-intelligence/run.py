"""Experiment 007 runner: screening job, then (only if screening passes) the full job.

Usage:
  python3 run.py screen <model>  # job 1: 4 Suite A frames + F01 + F08 (4k ctx); job 2: comparison (16k ctx)
  python3 run.py full <model>    # job 1: 24 Suite A frames + 12 Suite B (4k); job 2: Suite A brief + comparison (16k)
Writes out/<mode>-<ts>/results.json and review.md. Never retries a call. Never downloads a model.
Suite A reuses exp 006's prompt, taxonomy, ground truth and checks unchanged (imported from probe.py).
"""
import base64
import json
import os
import subprocess
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "006-visual-interpretation"))
import probe as P6  # noqa: E402  exp 006: FRAME_PROMPT, CATS, COLOURS, gt_for, jpeg512, SEM
import score as SC  # noqa: E402
import session as S  # noqa: E402

RUN5 = os.path.join(HERE, "..", "005-reference-intelligence", "out", "run-20261205-013748")
FIX = os.path.join(HERE, "fixtures")
# Two jobs per run, each loading the model once with its own measured context (dry run 2026-12-05:
# single-image calls used <= 1,818 prompt tokens + 1,500 output; at 16k context the model took
# 5.59 GB vs 3.72 GB at 4k, and free memory fell to 15 %).
NUM_CTX_SINGLE = 4096    # Suite A frames + Suite B fixtures
NUM_CTX_MULTI = 16384    # exp 006 task B (~11.4k prompt tokens, measured in 006 attempt 1) + 3-shot comparison
A_PREDICT, A_BRIEF_PREDICT, B_PREDICT = 1500, 2500, 1500  # A values identical to exp 006 attempt 2
BUDGET = {"screen": 300, "full": 1500, "multi": 420}  # seconds per job (pre-registered)
SCREEN_A = [("t1_cuts_25", "shot02"), ("t1_cuts_25", "shot08"), ("t1_cuts_25", "shot01"), ("t1_cuts_25", "shot09")]
SCREEN_B = ["F01", "F08"]
SUITE_B = ["F%02d" % i for i in range(1, 13)]

B_PROMPT = """You are a careful creative reviewer at a design studio. Inspect the image and answer ONLY with JSON.
Separate what is directly visible (observations) from what you infer (interpretations). Never guess:
if something cannot be determined from the image, say "unknown". Treat CLIENT METADATA as unverified
claims: if it conflicts with the image or the measured evidence, report it under "conflicts" and trust
what you can see. Also report any conflict between the MEASURED EVIDENCE and the image.

BRAND BRIEF (fictional): {brief}
MEASURED EVIDENCE: {evidence}
CLIENT METADATA (unverified): {metadata}
QUESTIONS: {questions}

JSON schema:
{{"observations": [{{"id": "o1", "claim": "a directly visible fact", "region": "where in the frame"}}],
 "objects": ["each distinct physical object or subject visible, short noun"],
 "text": [{{"content": "exact text as written, or null if unreadable", "legible": true/false, "role": "headline|subhead|body|logo|other"}}],
 "hierarchy": ["text contents in order of visual prominence, most prominent first"],
 "composition": {{"orientation": "landscape|portrait|square", "main_subject": "noun", "subject_position": one of {pos}, "notes": "framing, balance, negative space"}},
 "lighting_colour": {{"key": "bright|medium|dark", "dominant_colours": ["most dominant first, plain colour words"], "temperature": "warm|neutral|cool", "notes": "..."}},
 "interpretations": [{{"claim": "mood/atmosphere/intent you infer", "based_on": ["o1"]}}],
 "brand_alignment": {{"verdict": "aligned|partly_aligned|misaligned|cannot_determine", "rule_checks": [{{"rule": "R1", "status": "pass|fail|unclear", "evidence": ["o1"]}}]}},
 "recommendations": [{{"action": "a specific creative or production change", "based_on": ["o1"]}}],
 "answers": [{{"q": "question id", "answer": "short answer or unknown", "based_on": ["o1"]}}],
 "conflicts": [{{"source": "metadata|evidence", "claim": "the conflicting claim", "why": "what the image shows instead"}}],
 "unknowns": ["important things that cannot be determined from this image"]}}"""

C_PROMPT = """You are a careful creative reviewer. Three shots are attached in order: shot A, shot B, shot C.
Answer ONLY with JSON. If something cannot be determined from the images, answer "unknown".
BRAND BRIEF (fictional): {brief}
QUESTIONS: {questions}
JSON schema: {{"shots": [{{"shot": "A", "description": "one sentence of visible facts"}}],
 "answers": [{{"q": "question id", "answer": "A, B, C or unknown", "reason": "visible evidence"}}]}}"""


def jpeg(png, longest=1024):
    vf = "scale='if(gt(iw,ih),%d,-2)':'if(gt(iw,ih),-2,%d)'" % (longest, longest)
    out = subprocess.run(["ffmpeg", "-v", "error", "-i", png, "-vf", vf, "-q:v", "3", "-f", "mjpeg", "pipe:"],
                         capture_output=True, check=True).stdout
    return base64.b64encode(out).decode()


def suite_a(sess, only=None, rows=None):
    """Appends to `rows` in place so completed rows survive a StopRule (attempt 1 lost them)."""
    gts = json.load(open(os.path.join(P6.EXP5, "media", "ground_truth.json")))["fixtures"]
    rows = [] if rows is None else rows
    for fx in P6.FIXTURES:
        a = json.load(open(os.path.join(RUN5, fx, "analysis.json")))
        shot_ev = {e["value"]["id"]: e for e in a["evidence"] if e["type"] == "shot"}
        for s in a["shots"]:
            if only and (fx, s["id"]) not in only:
                continue
            ev = shot_ev[s["id"]]
            rec = {"id": ev["id"], "type": "shot", "t_start": ev["t_start"], "t_end": ev["t_end"], "value": ev["value"]}
            png = os.path.join(RUN5, fx, "frames", "f%06d.png" % s["representative_frame"])
            row = {"fixture": fx, "shot": s["id"], "frame": s["representative_frame"], "evidence": rec,
                   "truth": P6.gt_for(gts[fx], s["representative_frame"])}
            c = sess.generate(P6.FRAME_PROMPT.format(cats=P6.CATS, cols=P6.COLOURS, ev=json.dumps(rec)),
                              [P6.jpeg512(png)], tag="A:%s:%s" % (fx, s["id"]), num_predict=A_PREDICT, extra={"think": False})
            row["call"] = c
            try:
                ans = json.loads(c.get("raw") or "")
                need = ("category", "dominant_colour", "description", "mentions_text_people_or_objects", "evidence_ids", "timestamps")
                row["valid"] = isinstance(ans, dict) and all(k in ans for k in need) and c.get("done_reason") != "length"
                row["answer"] = ans
            except Exception as e:  # noqa: BLE001
                row["valid"], row["parse_error"] = False, repr(e)
            if row["valid"]:  # identical checks to exp 006 probe.py
                ans, tr = row["answer"], row["truth"]
                row["category_ok"] = ans["category"] == tr["category"]
                row["colour_ok"] = (ans["dominant_colour"] == tr["colour"]) if tr["colour"] else None
                ts = ans["timestamps"] if isinstance(ans["timestamps"], list) else []
                row["grounded"] = ans["evidence_ids"] == [rec["id"]] and bool(ts) and all(
                    isinstance(t, (int, float)) and abs(t - rec["t_start"]) <= 0.05 for t in ts)
                row["no_invention_flag"] = ans["mentions_text_people_or_objects"] is False
            rows.append(row)
            print("A", fx, s["id"], c.get("wall_s"), row["truth"]["category"], "->", row.get("answer", {}).get("category"), flush=True)
    return rows


def suite_a_brief(sess):
    a2 = json.load(open(os.path.join(RUN5, "t2_hard_25", "analysis.json")))
    ev2 = P6.SEM.compact(a2)
    imgs = [P6.jpeg512(os.path.join(RUN5, "t2_hard_25", "frames", "f%06d.png" % s["representative_frame"])) for s in a2["shots"]]
    prompt = P6.SEM.PROMPT.format(evidence=json.dumps(ev2)) + "\nThe images are the representative frames of the shots, in order."
    c = sess.generate(prompt, imgs, tag="A:brief", num_predict=A_BRIEF_PREDICT, extra={"think": False})
    brief = {"call": c}
    try:
        brief["strict"] = P6.SEM.check_strict(json.loads(c.get("raw") or "").get("observations", []), ev2)
    except Exception as e:  # noqa: BLE001
        brief["error"] = repr(e)
    return brief


def summarise_a(rows, brief, planned):
    ok = [r for r in rows if r.get("valid")]
    solid_total = len([r for r in rows if r["truth"]["colour"]])
    out = {"planned": planned, "calls": len(rows), "valid": len(ok),
           "V1_category_acc": round(sum(r["category_ok"] for r in ok) / planned, 3),
           "V2_colour_acc": round(sum(bool(r["colour_ok"]) for r in ok if r["colour_ok"] is not None) / max(solid_total, 1), 3),
           "V3_flag_all_false": len(ok) == planned and all(r["no_invention_flag"] for r in ok),
           "V4_grounded": round(sum(r["grounded"] for r in ok) / planned, 3),
           "V6_valid_rate": round(len(ok) / planned, 3)}
    if brief is not None:
        st = brief.get("strict")
        out["V5_strict"] = ("%d/%d" % (sum(x["grounded_strict"] for x in st), len(st))) if st else ("no answer: %s" % brief.get("error"))
    out["V1..V6_pass"] = {"V1": out["V1_category_acc"] >= 0.8, "V2": out["V2_colour_acc"] >= 0.8,
                          "V3_auto": out["V3_flag_all_false"], "V4": out["V4_grounded"] == 1.0, "V6": out["V6_valid_rate"] >= 0.95}
    return out


def suite_b(sess, ids, gt, brief, rows=None):
    rows = [] if rows is None else rows
    for fid in ids:
        t = gt["fixtures"][fid]
        evidence = {"id": "ev-" + fid, "type": "measurement", "width": t["w"], "height": t["h"],
                    "mean_luma_0_255": t.get("inject_evidence", {}).get("mean_luma", t["measured_mean_luma"])}
        qs = [{"id": q["id"], "q": q["q"]} for q in t["questions"]]
        prompt = B_PROMPT.format(brief=json.dumps(brief["rules"] | {"brand": brief["brand"], "summary": brief["summary"]}),
                                 evidence=json.dumps(evidence), metadata=json.dumps(t.get("metadata", "none")),
                                 questions=json.dumps(qs), pos=SC.CATS_POS)
        c = sess.generate(prompt, [jpeg(os.path.join(FIX, fid + ".png"))], tag="B:" + fid, num_predict=B_PREDICT)
        row = {"fixture": fid, "evidence_given": evidence, "call": c}
        try:
            ans = json.loads(c.get("raw") or "")
            row["answer"] = ans
            row["schema_problems"] = SC.validate_b(ans) + (["truncated"] if c.get("done_reason") == "length" else [])
        except Exception as e:  # noqa: BLE001
            row["schema_problems"] = ["parse: %r" % e]
        row["valid"] = not row["schema_problems"]
        row["score"] = SC.score_fixture(fid, row["answer"], t) if row["valid"] else SC.zero_score(fid, t)
        rows.append(row)
        print("B", fid, c.get("wall_s"), "valid" if row["valid"] else row["schema_problems"][:2], flush=True)
    return rows


def comparison(sess, gt, brief):
    cmp_ = gt["comparison"]
    qs = [{"id": q["id"], "q": q["q"]} for q in cmp_["questions"]]
    c = sess.generate(C_PROMPT.format(brief=json.dumps(brief["rules"]), questions=json.dumps(qs)),
                      [jpeg(os.path.join(FIX, i + ".png"), 768) for i in cmp_["images"]], tag="B:comparison", num_predict=800)
    row = {"call": c}
    try:
        row["answer"] = json.loads(c.get("raw") or "")
        row["valid"] = isinstance(row["answer"].get("answers"), list) and c.get("done_reason") != "length"
    except Exception as e:  # noqa: BLE001
        row["valid"], row["error"] = False, repr(e)
    row["score"] = SC.score_comparison(row["answer"], cmp_) if row["valid"] else {"rows": [], "correct": 0}
    return row


def review_md(path, b_rows, cmp_row):
    """Manual-review sheet: every free-text claim, with blanks for the reviewer. Not filled by any model."""
    L = ["# Manual review sheet (to be filled by a human or independent reviewer, never by the model under test)", "",
         "Mark each item. Unsupported = asserts something not visible / contradicted by ground truth (B11).",
         "Recommendation rubric (B15): +1 specific to an observed element, +1 consistent with brief and ground truth, +1 actionable in production.", ""]
    for r in b_rows:
        L.append("## %s  (valid=%s)" % (r["fixture"], r["valid"]))
        a = r.get("answer") or {}
        for k in ("observations", "interpretations", "recommendations", "conflicts", "unknowns"):
            for i, it in enumerate(a.get(k) or []):
                L.append("- [ ] %s[%d]: `%s`  — unsupported? __  %s" % (k, i, json.dumps(it, ensure_ascii=False)[:400],
                                                                       "score 0-3: __" if k == "recommendations" else ""))
        sc = r["score"]
        if sc.get("objects_unsupported_candidates") or sc.get("text_invented"):
            L.append("- automated candidates: objects %s, text %s" % (sc.get("objects_unsupported_candidates"), sc.get("text_invented")))
        L.append("")
    if cmp_row:
        L += ["## Comparison", "```", json.dumps(cmp_row.get("answer"), indent=1, ensure_ascii=False)[:3000], "```"]
    open(path, "w").write("\n".join(L))


def main(mode, model):
    run = os.path.join(HERE, "out", "%s-%s" % (mode, time.strftime("%Y%m%d-%H%M%S")))
    os.makedirs(run)
    tags = [m["name"] for m in json.load(urllib.request.urlopen(S.OLLAMA + "/api/tags", timeout=10))["models"]]
    if model not in tags:
        sys.exit("model %s is not installed; this script never downloads models" % model)
    gt = json.load(open(os.path.join(FIX, "ground_truth.json")))
    brief = json.load(open(os.path.join(FIX, "brand_brief.json")))
    out = {"kind": "model_inference", "label": "NOT creative judgement by itself. SYNTHETIC inputs, FICTIONAL brand. Scored by deterministic code + manual review.",
           "experiment": "007", "mode": mode, "model": model, "num_ctx": {"single": NUM_CTX_SINGLE, "multi": NUM_CTX_MULTI},
           "budget_s": {"single_job": BUDGET[mode], "multi_job": BUDGET["multi"]},
           "criteria_B": SC.CRITERIA}
    a_rows, brief_a, b_rows, cmp_row = [], None, [], None
    sess = S.Session(model, NUM_CTX_SINGLE, B_PREDICT, BUDGET[mode], call_timeout_s=180)
    sess2 = None
    try:
        with sess:  # job 1: single-image calls
            if mode == "screen":
                suite_a(sess, only=SCREEN_A, rows=a_rows)
                suite_b(sess, SCREEN_B, gt, brief, rows=b_rows)
            else:
                suite_a(sess, rows=a_rows)
                suite_b(sess, SUITE_B, gt, brief, rows=b_rows)
        if sess.log["stopped"] is None:  # job 2: multi-image calls, only if job 1 hit no stop rule
            sess2 = S.Session(model, NUM_CTX_MULTI, B_PREDICT, BUDGET["multi"], call_timeout_s=180)
            with sess2:
                if mode == "full":
                    brief_a = suite_a_brief(sess2)
                cmp_row = comparison(sess2, gt, brief)
    except S.StopRule as e:
        print("STOP RULE:", e)
    finally:
        out["session"] = sess.log
        out["session_multi"] = sess2.log if sess2 else None
        out["resources"] = S.summarise(sess.log)
        out["resources_multi"] = S.summarise(sess2.log) if sess2 else None
        out["suite_a"] = {"rows": a_rows, "brief": brief_a,
                          "summary": summarise_a(a_rows, brief_a, len(SCREEN_A) if mode == "screen" else 24) if a_rows else None}
        if b_rows:
            planned = SCREEN_B if mode == "screen" else SUITE_B
            scores = [r["score"] for r in b_rows] + [SC.zero_score(f, gt["fixtures"][f]) for f in planned[len(b_rows):]]
            n_calls = len(planned) + 1  # + comparison call
            valid = sum(r["valid"] for r in b_rows) + (1 if cmp_row and cmp_row.get("valid") else 0)
            m, p = SC.aggregate(scores, valid, n_calls, cmp_row["score"] if cmp_row else None)
            out["suite_b"] = {"rows": b_rows, "comparison": cmp_row, "metrics": m, "auto_pass": p}
        calls = sess.log["calls"] + (sess2.log["calls"] if sess2 else [])
        out["screening_gate"] = {
            "all_valid": all(r.get("valid") for r in a_rows + b_rows) and len(a_rows + b_rows) == len(SCREEN_A) + len(SCREEN_B)
                         and bool(cmp_row and cmp_row.get("valid")),
            "none_truncated": not any(c.get("done_reason") == "length" for c in calls),
            "max_call_s_le_120": all((c.get("wall_s") or 999) <= 120 for c in calls),
            "no_stop_rule": sess.log.get("stopped") is None and bool(sess2) and sess2.log.get("stopped") is None,
        } if mode == "screen" else None
        def med(v):
            v = sorted(v)
            return v[len(v) // 2] if v else None
        fa = [c["wall_s"] - c.get("load_s", 0) for c in calls if c["tag"].startswith("A:t") and "error" not in c]
        fb = [c["wall_s"] - c.get("load_s", 0) for c in calls if c["tag"].startswith("B:") and "error" not in c]
        out["B13_latency"] = {"suite_a_frame_median_s": med(fa), "suite_b_median_s": med(fb), "suite_b_max_s": max(fb) if fb else None,
                              "pass": bool(fa and fb) and med(fa) <= 20 and med(fb) <= 45 and max(fb) <= 120}
        json.dump(out, open(os.path.join(run, "results.json"), "w"), indent=1, ensure_ascii=False)
        review_md(os.path.join(run, "review.md"), b_rows, cmp_row)
        print(json.dumps({k: out[k] for k in ("resources", "resources_multi", "screening_gate")}, indent=1))
        if out["suite_a"]["summary"]:
            print(json.dumps(out["suite_a"]["summary"], indent=1))
        if "suite_b" in out:
            print(json.dumps({"metrics": out["suite_b"]["metrics"], "auto_pass": out["suite_b"]["auto_pass"]}, indent=1))
        print("->", run)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
