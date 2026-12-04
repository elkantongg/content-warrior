"""R9 probe: can the only installed, free, on-device model turn the evidence into GROUNDED
observations? Model: Ollama qwen2.5-coder:7b (Apache-2.0, text-only, a coding model).

Inputs are SYNTHETIC evidence only (no client or personal data). Nothing leaves the machine.
Output is stored as kind "model_inference" and is checked by deterministic code: every cited
evidence id must exist, every cited timestamp must match that evidence (±0.05 s), and every number
in a claim must equal a value present in the evidence. Criteria are in README (R9), set before
this ran. Usage: python3 semantic.py <analysis_dir> [repeats]
"""
import json
import re
import sys
import time
import urllib.request

MODEL = "qwen2.5-coder:7b"
URL = "http://127.0.0.1:11434/api/generate"
LIMITS = {"timeout_s": 300, "num_predict": 900, "repeats_max": 3}


def compact(a):
    ev = []
    for e in a["evidence"]:
        if e["type"] in ("shot", "hard_cut", "gradual_transition", "transient_flash", "pacing", "audio_absent",
                         "audio_summary", "black_interval"):
            v = e["value"]
            if e["type"] == "pacing":
                v = {k: (round(x, 3) if isinstance(x, float) else x) for k, x in v.items()}
            if e["type"] == "gradual_transition":
                v = {"frames": v["frames"]}
            ev.append({"id": e["id"], "type": e["type"], "t_start": e["t_start"], "t_end": e["t_end"], "value": v})
    return ev


PROMPT = """You are assisting a video editor. Below is MEASURED evidence from one reference video
(deterministic measurements, JSON). Using ONLY this evidence, write 4 to 6 short observations
about its editing rhythm, pacing and colour/brightness that would help brief an editor.
Rules: every observation must cite the evidence ids it relies on and the exact t_start values of
those records; every number you write must be copied from the evidence; do not guess content,
mood, objects or meaning. Respond as JSON: {{"observations": [{{"claim": str, "evidence_ids": [str],
"timestamps": [number]}}]}}

EVIDENCE:
{evidence}
"""


def numbers_in(obj, acc):
    if isinstance(obj, bool):
        return acc
    if isinstance(obj, (int, float)):
        acc.add(round(float(obj), 3))
    elif isinstance(obj, dict):
        for v in obj.values():
            numbers_in(v, acc)
    elif isinstance(obj, list):
        for v in obj:
            numbers_in(v, acc)
    return acc


def check_strict(obs, ev):
    """v2 checker (written after a manual read showed v1 was too lenient): numbers must come from
    the CITED records (value, t_start, t_end) or from whole-evidence counts, not from anywhere."""
    by_id = {e["id"]: e for e in ev}
    counts = {float(sum(1 for e in ev if e["type"] == t)) for t in ("shot", "hard_cut", "gradual_transition")}
    out = []
    for o in obs:
        ids = [i for i in (o.get("evidence_ids") or []) if i in by_id]
        nums = set(counts)
        for i in ids:
            numbers_in([by_id[i]["value"], by_id[i]["t_start"], by_id[i]["t_end"]], nums)
        claim = o.get("claim", "")
        found = [float(x) for x in re.findall(r"(?<![A-Za-z0-9])\d+(?:\.\d+)?", re.sub(r"\bE\d{4}\b|\bshot\d+\b", "", claim))]
        bad = [x for x in found if not any(abs(x - n) <= 0.011 for n in nums)]
        out.append({"claim": claim, "cited": {i: by_id[i]["type"] for i in ids}, "unsupported_numbers": bad,
                    "grounded_strict": bool(ids) and len(ids) == len(o.get("evidence_ids") or []) and not bad})
    return out


def check(obs, ev):
    by_id = {e["id"]: e for e in ev}
    nums = numbers_in(ev, set())
    # Derived integer counts that are directly countable from the evidence are allowed.
    nums |= {float(sum(1 for e in ev if e["type"] == t)) for t in ("shot", "hard_cut", "gradual_transition")}
    out = []
    for o in obs:
        ids = o.get("evidence_ids") or []
        bad_ids = [i for i in ids if i not in by_id]
        ts_ok = []
        for t in o.get("timestamps") or []:
            ts_ok.append(isinstance(t, (int, float)) and any(abs(by_id[i]["t_start"] - t) <= 0.05 or
                                                             abs(by_id[i]["t_end"] - t) <= 0.05 for i in ids if i in by_id))
        claim = o.get("claim", "")
        found = [float(x) for x in re.findall(r"(?<![A-Za-z0-9])\d+(?:\.\d+)?", re.sub(r"\bE\d{4}\b|\bshot\d+\b", "", claim))]
        bad_nums = [x for x in found if not any(abs(x - n) <= 0.011 for n in nums)]
        ok = bool(ids) and not bad_ids and bool(ts_ok) and all(ts_ok) and not bad_nums
        out.append({"claim": claim, "evidence_ids": ids, "unknown_ids": bad_ids, "timestamps_ok": ts_ok,
                    "unsupported_numbers": bad_nums, "grounded": ok})
    return out


def ask(prompt, seed):
    body = json.dumps({"model": MODEL, "prompt": prompt, "stream": False, "format": "json", "keep_alive": 0,
                       "options": {"temperature": 0, "seed": seed, "num_predict": LIMITS["num_predict"]}}).encode()
    req = urllib.request.Request(URL, body, {"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=LIMITS["timeout_s"]) as r:
        res = json.load(r)
    return res, time.time() - t0


if __name__ == "__main__" and sys.argv[-1] == "--recheck":
    d = sys.argv[1]
    a, out = json.load(open(d + "/analysis.json")), json.load(open(d + "/semantic.json"))
    ev = compact(a)
    for r in out["runs"]:
        r["strict"] = check_strict([{"claim": o["claim"], "evidence_ids": o["evidence_ids"]} for o in r.get("observations", [])], ev)
        print(r["seed"], "%d/%d strict-grounded" % (sum(x["grounded_strict"] for x in r["strict"]), len(r["strict"])))
        for x in r["strict"]:
            print("  [%s] %s | cited %s | bad %s" % ("OK" if x["grounded_strict"] else "XX", x["claim"][:90], x["cited"], x["unsupported_numbers"]))
    json.dump(out, open(d + "/semantic.json", "w"), indent=1)
    sys.exit(0)

if __name__ == "__main__":
    d = sys.argv[1]
    reps = min(int(sys.argv[2]) if len(sys.argv) > 2 else 2, LIMITS["repeats_max"])
    a = json.load(open(d + "/analysis.json"))
    ev = compact(a)
    prompt = PROMPT.format(evidence=json.dumps(ev))
    runs = []
    for seed in range(1, reps + 1):
        try:
            res, secs = ask(prompt, seed)
            parsed = json.loads(res["response"])
            obs = parsed.get("observations", [])
            checked = check(obs, ev)
            runs.append({"seed": seed, "seconds": round(secs, 1), "eval_count": res.get("eval_count"),
                         "prompt_eval_count": res.get("prompt_eval_count"), "observations": checked,
                         "grounded": sum(c["grounded"] for c in checked), "total": len(checked)})
        except Exception as e:  # noqa: BLE001 - a failed call is a recorded failure, never skipped
            runs.append({"seed": seed, "error": repr(e)})
    out = {"kind": "model_inference", "label": "NOT verified creative judgement; model output checked only for grounding",
           "model": MODEL, "runtime": "Ollama (local, on-device; no data sent off the machine)",
           "input": "SYNTHETIC evidence from " + a["source"].split("/")[-1], "limits": LIMITS, "runs": runs}
    json.dump(out, open(d + "/semantic.json", "w"), indent=1)
    for r in runs:
        print(r.get("seed"), r.get("seconds"), "%s/%s grounded" % (r.get("grounded"), r.get("total")), r.get("error", ""))
        for c in r.get("observations", []):
            print("  [%s] %s | bad nums %s ts %s" % ("OK" if c["grounded"] else "XX", c["claim"][:150], c["unsupported_numbers"], c["timestamps_ok"]))
