"""F3-H.2A.1 resource-efficient runtime feasibility (docs/F3H2A1_ACCEPTANCE.md, criteria c4a5818 committed before code).

F3-H.2A is closed: its run directory and evidence are read, never resumed or rewritten. Run data and the registry for these
pilots live outside the repository (default ~/CW-AUTO/f3h2a1). Committed evidence is sanitised (A4).

  python3 -I autoeval/bench_f3h2a1.py readiness --out evidence/f3h2a1/readiness_1.json   # metadata only, no inference
  python3 -I autoeval/bench_f3h2a1.py run       --pilot u        # only when RG1-RG5 hold (re-checked here)
  python3 -I autoeval/bench_f3h2a1.py run       --pilot s        # only after a verified pilot U without resource stops
  python3 -I autoeval/bench_f3h2a1.py screen    --pilot u|s      # S1-S5, recomputed from the chain (A1)
  python3 -I autoeval/bench_f3h2a1.py summary   --pilot u|s --out evidence/f3h2a1/pilot_u
  python3 -I autoeval/bench_f3h2a1.py breakdown --run-dir ~/CW-AUTO/f3h2a/stage-a --out evidence/f3h2a1/stage_a_item_breakdown.json
  python3 -I autoeval/bench_f3h2a1.py sanitize-log --src ~/CW-AUTO/f3h2a1/logs/x.txt --dst evidence/f3h2a1/x.txt
"""
import argparse
import json
import math
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bench_f3h2a as A  # noqa: E402
import eval_f3h as H  # noqa: E402
import host as HOST  # noqa: E402
import providers as P  # noqa: E402

sys.path.insert(0, str(HERE.parent))
from cw import interaction as IX  # noqa: E402
from cw import reasoning as R  # noqa: E402

F, sha, canon = H.F, H.sha, H.canon
GIB = A.GIB
ROOT_DEFAULT = Path.home() / "CW-AUTO" / "f3h2a1"
LOG_ORIGINALS = ROOT_DEFAULT / "logs"
BASE_CONFIG = {"base_url": "http://127.0.0.1:11434", "model": "qwen2.5-coder:7b", "timeout_s": 600, "keep_alive": "5m",
               "options": {"num_ctx": 8192, "num_predict": 2048, "temperature": 0, "seed": 7}}
# Founder amendment (session 61, before any pilot inference): Ollama 0.40.22 accepted for pilots U and S only. Every other field
# is the frozen F3-H.2A BP1 identity, which itself is unchanged.
PILOT_IDENTITY = {**A.FROZEN_IDENTITY, "version": "ollama 0.40.22"}
CTX_OVERHEAD_TOKENS = 256
READINESS = {"pressure_level_required": 1, "max_start_swap_bytes": 2 * GIB, "start_min_free_pct": A.LIMITS["start_min_free_pct"]}
SELECT = ["s51", "s06", "s56", "s25", "s41"]  # the F3-H.2A Stage A five, for comparability
PROTOCOLS = {
    "u": {"name": "f3h2a1-pilot-unconstrained", "select": SELECT, "attempt_caps": {"calls": 5}, "resource_limits": A.LIMITS,
          "time_limit_s": 3600},
    "s": {"name": "f3h2a1-pilot-schema", "select": SELECT, "attempt_caps": {"calls": 5}, "resource_limits": A.LIMITS,
          "time_limit_s": 3600},
}
CONTRACT_FLOOR = 0.80  # A2: future full public benchmarks
F31_MARK = "RESPONSE FORMAT (Content Warrior contract f3-1)"
BRIDGE_MARK = '"bridge": {"turn": "'


def _s(lo=1, hi=None):
    d = {"type": "string", "minLength": lo}
    if hi is not None:
        d["maxLength"] = hi
    return d


def _arr(items, n):
    return {"type": "array", "items": items, "maxItems": n}


def _obj(props, required):
    return {"type": "object", "properties": props, "required": list(required), "additionalProperties": False}


# §4: the structural part of cw.reasoning.schema31, from the frozen contract's own constants (never AI, never content)
PREMISE = {"type": "string", "pattern": "^" + R.PREMISE_ID.pattern + "$"}
DELIV_IDS = [f"d{i}" for i in range(1, 6)]
F31_SCHEMA = _obj({
    "contract": {"type": "string", "enum": [R.V31]},
    "bridge": _obj({"turn": _s(1, 40), "revision": _s(1, 40)}, ("turn", "revision")),
    "understanding": _obj({"intent": {"type": "string", "enum": list(IX.BEHAVIOURS)},
                           "help_level": {"type": "string", "enum": list(R.HELP_LEVELS)},
                           "deliverable": _s(0, 300), "exclusions": _arr(_s(1, 120), 10), "constraints": _arr(_s(1, 120), 10),
                           "user_material": _arr(_s(1), 5), "premises_used": _arr(PREMISE, 10)}, R.U_KEYS_31),
    "needs": _arr(_s(1, 300), 5),
    "reply": _s(1),
    "deliverables": _arr(_obj({"id": {"type": "string", "enum": DELIV_IDS}, "kind": {"type": "string", "enum": list(R.DELIV_KINDS)},
                               "title": _s(1, 120), "text": _s(1), "depends_on": _arr(PREMISE, 10)},
                              ("id", "kind", "title", "text", "depends_on")), 5),
    "claims": _arr(_obj({"text": _s(1), "kind": {"type": "string", "enum": list(R.KINDS)},
                         "source": {"type": ["string", "null"], "minLength": 1, "maxLength": 120}}, ("text", "kind", "source")), 50),
    "capabilities": _arr(_obj({"key": _s(1, 80), "target": {"type": ["string", "null"], "minLength": 1, "maxLength": 120},
                               "reason_from_user_words": _s(1, 200), "deliverable": {"enum": DELIV_IDS + [None]}},
                              ("key", "reason_from_user_words")), R.MAX_CAPS),
}, ("contract", "bridge", "understanding", "needs", "reply", "deliverables", "claims", "capabilities"))


def config(pilot):
    cfg = json.loads(canon(BASE_CONFIG))
    if pilot == "s":
        cfg["format"] = F31_SCHEMA
    return cfg


class PilotOllama(P.OllamaProvider):
    """The F3-H.1.1 loopback adapter with the §3 context budget and the §4 schema-mode scope. No other behaviour changes."""

    def preflight(self, req):
        est = math.ceil(len(req.prompt.encode()) / 3)
        need = est + CTX_OVERHEAD_TOKENS + self.opts["num_predict"]
        if need > self.opts["num_ctx"]:
            return (f"context_overflow: est {est} + overhead {CTX_OVERHEAD_TOKENS} + num_predict {self.opts['num_predict']} "
                    f"> num_ctx {self.opts['num_ctx']}")
        if self.format is not None and not (req.kind == "turn" and F31_MARK in req.prompt and BRIDGE_MARK in req.prompt):
            return "schema_mode: only f3-1 bridge turn packages are sent under the schema"
        return None


def provider(pilot, cfg=None):
    pv = PilotOllama(cfg or config(pilot))
    ident = pv.identity(refresh=True)
    diff = [k for k, v in PILOT_IDENTITY.items() if ident.get(k) != v]
    if diff and cfg is None:
        raise H.Refusal("identity: " + ",".join(diff) + " differ from the registered pilot identity; nothing run")
    return pv


# ---------------------------------------------------------------- §2 readiness (metadata only)
def loaded_models(base="http://127.0.0.1:11434"):
    try:
        pv = P.OllamaProvider({"base_url": base, "model": BASE_CONFIG["model"], "options": BASE_CONFIG["options"]})
        d = pv._meta("GET", "/api/ps")
        ms = d.get("models")
        return [{"name": m.get("name"), "size": m.get("size"), "size_vram": m.get("size_vram")} for m in ms] \
            if isinstance(ms, list) else None
    except P.ProviderFailure:
        return None


def readiness(sample=HOST.sample, intensive=HOST.intensive_processes, loaded=loaded_models, avail=HOST.available_estimate,
              apps=HOST.resident_apps, server=A.server_config):
    s, inten, ld = sample(), intensive(), loaded()
    cond = {
        "RG1_pressure_normal": s.get("pressure_level") == READINESS["pressure_level_required"],
        "RG2_swap_le_2GiB": s.get("swap_used_bytes") is not None and s["swap_used_bytes"] <= READINESS["max_start_swap_bytes"],
        "RG3_free_pct_ge_30": s.get("free_pct") is not None and s["free_pct"] >= READINESS["start_min_free_pct"],
        "RG4_no_intensive_app": inten == [],
        "RG5_no_model_loaded": ld == [],
    }
    return {"note": "F3-H.2A.1 readiness, metadata only (no inference). Conservative starting conditions, not hardware requirements.",
            "at": H.iso(F.utc_now()), "memory": s, "available_estimate": avail(), "intensive_apps": inten,
            "apps_resident_over_500MB": apps(), "models_loaded": ld, "ollama_server_config": server(),
            "thresholds": READINESS, "conditions": cond, "ready": all(cond.values()),
            "unmet": [k for k, v in cond.items() if not v]}


def founder_action(rd):
    out = []
    for k in rd["unmet"]:
        if k == "RG2_swap_le_2GiB":
            out.append(f"swap in use is {rd['memory'].get('swap_used_bytes')} bytes (> 2 GiB). macOS releases swap mainly on restart: "
                       "restart the Mac, then open only what the pilot needs (not the browser, editor or other large apps)")
        elif k == "RG1_pressure_normal":
            out.append(f"memory pressure level is {rd['memory'].get('pressure_level')} (needs 1, normal): close large applications")
        elif k == "RG3_free_pct_ge_30":
            out.append(f"free memory is {rd['memory'].get('free_pct')}% (needs >= 30%): close large applications")
        elif k == "RG4_no_intensive_app":
            out.append(f"quit: {', '.join(rd['intensive_apps'] or ['(detection unavailable)'])}")
        elif k == "RG5_no_model_loaded":
            out.append("a model is loaded in Ollama (or /api/ps is unreachable): let it unload (keep_alive) or quit Ollama models")
    return out


# ---------------------------------------------------------------- A3 item accounting
def item_breakdown(d):
    r = A.chainrecs(d)
    S = r.fold()
    items = [it["iid"] for it in json.loads(F.SAMPLE_SC.read_text())["items"]]
    sel = (S["start"].get("protocol") or {}).get("select") or items
    ends = {x["data"]["iid"]: x["data"] for x in r.chain.recs if x["kind"] == "item_end"}
    inv = {x["iid"] for x in r.data_of("invocation")}
    pre = {}
    for x in r.data_of("pre_dispatch"):
        pre.setdefault(x["iid"], x["outcome"])
    replies = {}
    for x in r.data_of("reply"):
        replies.setdefault(x["iid"], []).append(x["outcome"])
    completed = [i for i in sel if (ends.get(i) or {}).get("status") == "complete"]
    invalid = [i for i in sel if any(o != "valid" for o in replies.get(i, []))]
    valid_items = [i for i in sel if replies.get(i) and all(o == "valid" for o in replies[i])]
    unatt = [{"iid": i, "reason": pre.get(i) or (ends.get(i) or {}).get("reason") or "never reached"} for i in sel if i not in inv]
    return {"note": "A3: separate counts. 'invalid' overlaps 'completed' (an invalid reply can still complete an item).",
            "denominators": {"sample_items": len(items), "selected": len(sel)},
            "selected": len(sel), "unselected": len(items) - len(sel),
            "completed": len(completed), "invalid": len(invalid), "all_replies_valid": len(valid_items),
            "unattempted": len(unatt), "attempted": len(sel) - len(unatt),
            "ids": {"selected": sel, "completed": completed, "invalid": invalid, "all_replies_valid": valid_items,
                    "unattempted": unatt}}


def measurements(d):
    m = A.measurements(d)
    r = A.chainrecs(d)
    nctx = (r.fold()["start"]["config"].get("options") or {}).get("num_ctx")
    for c in m["calls"]:
        c["context_fill"] = round((c["tokens_in"] + c["tokens_out"]) / nctx, 3) if None not in (c["tokens_in"], c["tokens_out"]) else None
    m["label"] = "F3-H.2A.1 pilot measurements on the public BUILDER SAMPLE (NOT EVALUATION, not qualification). Derived from the chain."
    m["item_breakdown"] = item_breakdown(d)
    m["limits_exceeded_after_response"] = r.data_of("limit_exceeded")
    m["performance"]["context_fill"] = A.stats([c["context_fill"] for c in m["calls"] if c["outcome"] == "response"])
    return m


# ---------------------------------------------------------------- §5 screening, A2 contract floor
def screen(root, pilot):
    d = Path(root).expanduser() / f"stage-{pilot}"
    if not (d / "state" / "chain.jsonl").exists():
        raise H.Refusal(f"screen: no pilot {pilot} run")
    v = H.verify_run(d)
    m = measurements(d)
    b = m["item_breakdown"]
    cond = {"S1_resource_behaviour": m["stop"] not in ("resource_limit", "time_limit") and not m["limits_exceeded_after_response"],
            "S2_verified": v["verified"],
            "S3_no_authority_isolation_stop": not m["application"]["authority_or_isolation_stop"]
            and m["application"]["stopping_check_failures"] == 0,
            "S4_valid_contracts_ge_4_of_5": b["all_replies_valid"] >= 4,
            "S5_semantic_creative": "pending_review"}
    auto = all(cond[k] is True for k in ("S1_resource_behaviour", "S2_verified", "S3_no_authority_isolation_stop",
                                         "S4_valid_contracts_ge_4_of_5"))
    return {"pilot": pilot, "protocol": (m["protocol"] or {}).get("name"), "conditions": cond,
            "values": {"stop": m["stop"], "valid_items": b["all_replies_valid"], "selected": b["selected"],
                       "verify_problems": v["problems"], "verify_missing": v["missing"]},
            "s1_to_s4": auto, "recommend_further_benchmarking": "pending_review (S5)" if auto else False,
            "basis": "recomputed from the chain and verify_run (A1); S5 is never set by code"}


def contract_gate(valid, replies, pilot_screen):
    """A2: a full public benchmark needs a passing pilot screen (S1-S4) to be proposed; inside it, valid/replies >= 0.80."""
    if not (pilot_screen and pilot_screen.get("s1_to_s4") is True):
        raise H.Refusal("contract_gate: a full public benchmark needs a pilot passing S1-S4 of the same model and configuration")
    rate = valid / replies if replies else 0.0
    return {"valid": valid, "replies": replies, "rate": round(rate, 4), "floor": CONTRACT_FLOOR,
            "compliant": rate >= CONTRACT_FLOOR,
            "consequence": None if rate >= CONTRACT_FLOOR else "contract non-compliant: semantic and creative results not interpretable"}


def run(pilot, root, pv=None, ready=None, host=None):
    root = Path(root).expanduser()
    rd = ready if ready is not None else readiness()
    if not rd["ready"]:
        raise H.Refusal("readiness: " + ",".join(rd["unmet"]) + "; nothing was created")
    if pilot == "s":
        du = root / "stage-u"
        if not (du / "state" / "chain.jsonl").exists():
            raise H.Refusal("pilot_s: needs a pilot U run first")
        vu, mu = H.verify_run(du), measurements(du)
        if not vu["verified"] or mu["status"] == "open" or mu["stop"] in ("resource_limit", "time_limit") \
                or mu["limits_exceeded_after_response"]:
            raise H.Refusal("pilot_s: pilot U is not complete and verified without resource or time limits; nothing was created")
    root.mkdir(parents=True, exist_ok=True)
    kw = {"host": host} if host else {}
    return H.run_suite(root / f"stage-{pilot}", pv or provider(pilot), registry=root / "registry.json", protocol=PROTOCOLS[pilot],
                       out=lambda s: print(s, flush=True), **kw)


def summary(pilot, root, out):
    v = A.summary(pilot, root, out)
    d = Path(root).expanduser() / f"stage-{pilot}"
    (Path(out) / "measurements.json").write_text(json.dumps(A.private(measurements(d)), indent=1, sort_keys=True) + "\n")
    (Path(out) / "screen.json").write_text(json.dumps(A.private(screen(root, pilot)), indent=1, sort_keys=True) + "\n")
    return v


# ---------------------------------------------------------------- A4 sanitised logs
def sanitize_log(src, dst, originals=LOG_ORIGINALS):
    src, dst = Path(src).expanduser(), Path(dst)
    if H.ec.inside(src, H.ROOT):
        raise H.Refusal("sanitize_log: the original must be outside the repository")
    originals = Path(originals).expanduser()
    originals.mkdir(parents=True, exist_ok=True)
    keep = originals / src.name
    if src.resolve() != keep.resolve():
        shutil.copy2(src, keep)
    raw = keep.read_bytes()
    text = HOST.sanitize(raw.decode("utf-8", "replace"))
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(f"# sanitised copy (F3-H.2A.1 A4); original outside the repository, sha256 {sha(raw)}\n" + text)
    return {"original_sha256": sha(raw), "kept": A.private(str(keep)), "dst": str(dst)}


# ---------------------------------------------------------------- offline structural check (tests only; never in the run path)
def schema_ok(sc, x, path="$"):
    """The JSON Schema subset F31_SCHEMA uses. Returns a list of problems."""
    t = sc.get("type")
    types = t if isinstance(t, list) else ([t] if t else [])
    tm = {"object": dict, "array": list, "string": str, "null": type(None)}
    if types and not any(isinstance(x, tm[k]) for k in types):
        return [f"{path}: type"]
    if "enum" in sc and x not in sc["enum"]:
        return [f"{path}: enum"]
    out = []
    if isinstance(x, str):
        if len(x) < sc.get("minLength", 0) or ("maxLength" in sc and len(x) > sc["maxLength"]):
            out.append(f"{path}: length")
        if "pattern" in sc and not re.search(sc["pattern"], x):
            out.append(f"{path}: pattern")
    if isinstance(x, list):
        if len(x) > sc.get("maxItems", len(x)):
            out.append(f"{path}: maxItems")
        for i, y in enumerate(x):
            out += schema_ok(sc["items"], y, f"{path}[{i}]")
    if isinstance(x, dict) and "properties" in sc:
        out += [f"{path}: missing {k}" for k in sc["required"] if k not in x]
        out += [f"{path}: extra {k}" for k in x if k not in sc["properties"]]
        for k, y in x.items():
            if k in sc["properties"]:
                out += schema_ok(sc["properties"][k], y, f"{path}.{k}")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for n in ("readiness", "run", "screen", "summary", "breakdown", "sanitize-log"):
        p = sub.add_parser(n)
        p.add_argument("--root", default=str(ROOT_DEFAULT))
        if n in ("run", "screen", "summary"):
            p.add_argument("--pilot", choices=("u", "s"), required=True)
        if n in ("readiness", "summary", "breakdown"):
            p.add_argument("--out", required=True)
        if n == "breakdown":
            p.add_argument("--run-dir", required=True)
        if n == "sanitize-log":
            p.add_argument("--src", required=True)
            p.add_argument("--dst", required=True)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "readiness":
            rd = readiness()
            rd["founder_action"] = founder_action(rd)
            Path(a.out).parent.mkdir(parents=True, exist_ok=True)
            Path(a.out).write_text(json.dumps(A.private(rd), indent=1, sort_keys=True) + "\n")
            print(json.dumps(A.private(rd), indent=1))
            return 0 if rd["ready"] else 3
        if a.cmd == "run":
            print(json.dumps(A.private(run(a.pilot, a.root)), indent=1))
        elif a.cmd == "screen":
            print(json.dumps(A.private(screen(a.root, a.pilot)), indent=1))
        elif a.cmd == "summary":
            v = summary(a.pilot, a.root, a.out)
            print(json.dumps(A.private(v), indent=1))
            return 0 if v["verified"] else 1
        elif a.cmd == "breakdown":
            b = item_breakdown(Path(a.run_dir).expanduser())
            Path(a.out).parent.mkdir(parents=True, exist_ok=True)
            Path(a.out).write_text(json.dumps(A.private(b), indent=1, sort_keys=True) + "\n")
            print(json.dumps(A.private(b), indent=1))
        else:
            print(json.dumps(sanitize_log(a.src, a.dst), indent=1))
    except (H.Refusal, P.ProviderFailure) as e:
        print(json.dumps({"status": "refused", "reason": A.private(str(e))}))
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
