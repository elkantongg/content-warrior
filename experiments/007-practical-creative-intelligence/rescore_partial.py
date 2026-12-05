"""Score Suite A calls recorded in a session log when a stop rule ended the job before
run.py could score them (attempt 1 bug: rows were lost on StopRule; raw responses were kept).
Uses exactly the exp 006 checks. Denominator stays the planned 24 for V-criteria.
Usage: python3 -I rescore_partial.py out/<run>/results.json"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "006-visual-interpretation"))
import probe as P6  # noqa: E402

d = json.load(open(sys.argv[1]))
RUN5 = os.path.join(HERE, "..", "005-reference-intelligence", "out", "run-20261205-013748")
gts = json.load(open(os.path.join(P6.EXP5, "media", "ground_truth.json")))["fixtures"]
rows = []
for c in d["session"]["calls"]:
    if not c["tag"].startswith("A:t"):
        continue
    _, fx, shot = c["tag"].split(":")
    a = json.load(open(os.path.join(RUN5, fx, "analysis.json")))
    s = next(x for x in a["shots"] if x["id"] == shot)
    ev = next(e for e in a["evidence"] if e["type"] == "shot" and e["value"]["id"] == shot)
    tr = P6.gt_for(gts[fx], s["representative_frame"])
    row = {"fixture": fx, "shot": shot, "truth": tr, "wall_s": c["wall_s"], "done_reason": c.get("done_reason")}
    try:
        ans = json.loads(c.get("raw") or "")
        need = ("category", "dominant_colour", "description", "mentions_text_people_or_objects", "evidence_ids", "timestamps")
        row["valid"] = isinstance(ans, dict) and all(k in ans for k in need) and c.get("done_reason") != "length"
        row["answer"] = ans
    except Exception as e:  # noqa: BLE001
        row["valid"], row["parse_error"] = False, repr(e)
    if row["valid"]:
        row["category_ok"] = ans["category"] == tr["category"]
        row["colour_ok"] = (ans["dominant_colour"] == tr["colour"]) if tr["colour"] else None
        ts = ans["timestamps"] if isinstance(ans["timestamps"], list) else []
        row["grounded"] = ans["evidence_ids"] == [ev["id"]] and bool(ts) and all(
            isinstance(t, (int, float)) and abs(t - ev["t_start"]) <= 0.05 for t in ts)
        row["no_invention_flag"] = ans["mentions_text_people_or_objects"] is False
    rows.append(row)
ok = [r for r in rows if r["valid"]]
summ = {"label": "PARTIAL: job stopped by a resource rule; %d of 24 planned frames executed" % len(rows),
        "executed": len(rows), "valid": len(ok),
        "category_correct": sum(r["category_ok"] for r in ok), "colour_correct": sum(bool(r["colour_ok"]) for r in ok if r["colour_ok"] is not None),
        "colour_frames": sum(1 for r in rows if r["truth"]["colour"]), "grounded": sum(r["grounded"] for r in ok),
        "flag_true": [r["fixture"] + ":" + r["shot"] for r in ok if not r["no_invention_flag"]],
        "wrong": [(r["fixture"], r["shot"], r["truth"]["category"], r["answer"]["category"]) for r in ok if not r["category_ok"]]}
out = os.path.join(os.path.dirname(sys.argv[1]), "suite_a_partial_rescore.json")
json.dump({"summary": summ, "rows": rows}, open(out, "w"), indent=1)
print(json.dumps(summ, indent=1))
for r in ok:
    print(r["fixture"], r["shot"], "|", r["answer"]["description"][:140])
