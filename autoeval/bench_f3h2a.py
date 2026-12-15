"""F3-H.2A benchmark driver (docs/F3H2A_ACCEPTANCE.md BP1-BP13, frozen in eb8acb2 before code and inference).

The protocols, model identity, configuration and limits below are the preregistered ones; the driver refuses to run if the
live model or configuration differs. Run data and the registry live outside the repository (default ~/CW-AUTO/f3h2a).
Committed evidence is derived with home paths replaced by "~".

  python3 -I autoeval/bench_f3h2a.py env      --out evidence/f3h2a/environment.json   # no inference
  python3 -I autoeval/bench_f3h2a.py run      --stage a                              # Stage A smoke test (<= 5 attempts)
  python3 -I autoeval/bench_f3h2a.py decide                                          # BP13 progression from Stage A
  python3 -I autoeval/bench_f3h2a.py run      --stage b                              # only if the decision passed
  python3 -I autoeval/bench_f3h2a.py summary  --stage a|b --out evidence/f3h2a/stage_a|stage_b
"""
import argparse
import json
import os
import re
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import eval_f3h as H  # noqa: E402
import host as HOST  # noqa: E402
import providers as P  # noqa: E402

F, sha, canon = H.F, H.sha, H.canon
GIB = 1024 ** 3
ROOT_DEFAULT = Path.home() / "CW-AUTO" / "f3h2a"
CONFIG_FILE = HERE / "ollama.example.json"
FROZEN_CONFIG = {"adapter": "ollama", "base_url": "http://127.0.0.1:11434", "model": "qwen2.5-coder:7b", "timeout_s": 600,
                 "keep_alive": "5m", "options": {"num_ctx": 16384, "num_predict": 2048, "temperature": 0, "seed": 7}}
FROZEN_IDENTITY = {"model": "qwen2.5-coder:7b", "digest": "dae161e27b0e90dd1856c8bb3209201fd6736d8eb66298e75ed87571486f4364",
                   "quantisation": "Q4_K_M", "format": "gguf", "parameters": "7.6B", "context_length": 32768,
                   "size_bytes": 4683087561, "version": "ollama 0.40.21"}
LIMITS = {"critical_pressure_level": 4, "min_free_pct": 10, "max_swap_growth_bytes": 4 * GIB, "start_min_free_pct": 30}
PROTOCOLS = {
    "a": {"name": "f3h2a-stage-a", "select": ["s51", "s06", "s56", "s25", "s41"], "attempt_caps": {"calls": 5},
          "resource_limits": LIMITS, "time_limit_s": 3600},
    "b": {"name": "f3h2a-stage-b", "resource_limits": LIMITS, "time_limit_s": 8 * 3600},
}
EXPECTED_B_CALLS = 83
SERVER_KEYS = ("OLLAMA_HOST", "OLLAMA_CONTEXT_LENGTH", "OLLAMA_FLASH_ATTENTION", "OLLAMA_KV_CACHE_TYPE", "OLLAMA_KEEP_ALIVE",
               "OLLAMA_NUM_PARALLEL", "OLLAMA_MAX_LOADED_MODELS", "OLLAMA_NO_CLOUD", "OLLAMA_REMOTES", "OLLAMA_LOAD_TIMEOUT")


def private(o):
    """Replace the home directory, account, host and git e-mail in any string (B10; F3-H.2A.1 A4)."""
    if isinstance(o, str):
        return HOST.sanitize(o)
    if isinstance(o, list):
        return [private(x) for x in o]
    if isinstance(o, dict):
        return {k: private(v) for k, v in o.items()}
    return o


def provider():
    cfg = json.loads(CONFIG_FILE.read_text())
    if cfg != FROZEN_CONFIG:
        raise H.Refusal("config: autoeval/ollama.example.json differs from the frozen BP3 configuration")
    cfg = dict(cfg)
    cfg.pop("adapter")
    pv = P.OllamaProvider(cfg)
    ident = pv.identity(refresh=True)
    diff = [k for k, v in FROZEN_IDENTITY.items() if ident.get(k) != v]
    if diff:
        raise H.Refusal("identity: " + ",".join(diff) + " differ from the frozen BP1 identity; nothing run")
    return pv


def server_config():
    """The selected keys of the last 'server config' line of the local Ollama server log (read-only)."""
    log = Path.home() / ".ollama" / "logs" / "server.log"
    try:
        lines = [x for x in log.read_text(errors="replace").splitlines() if "server config" in x]
    except OSError as e:
        return {"source": f"unavailable: {type(e).__name__}"}
    if not lines:
        return {"source": "no server config line"}
    out = {"source": "Ollama server log, last 'server config' line"}
    for k in SERVER_KEYS:
        m = re.search(re.escape(k) + r":(\S*)", lines[-1])
        out[k] = m.group(1) if m else None
    return out


def env(out):
    pv = provider()
    ident = pv.identity()
    rep = {"note": "F3-H.2A environment, measured live (no inference). Values are this machine at this time.",
           "machine": HOST.machine(), "disk_home": HOST.disk(Path.home()), "memory_now": HOST.sample(),
           "intensive_processes_running": HOST.intensive_processes(), "ollama_server_config": server_config(),
           "model": ident, "model_loaded_now": pv.resources(), "frozen_identity_matches": True,
           "config": FROZEN_CONFIG, "differences_from_preregistration_section_1": []}
    m = rep["machine"]
    pre = {"memory_bytes": 17179869184, "cpu": "Apple M4", "os_release": "15.7.3", "os_build": "24G419", "cores": 10}
    for k, v in pre.items():
        if m.get(k) != v:
            rep["differences_from_preregistration_section_1"].append({"field": k, "preregistered": v, "now": m.get(k)})
    s = rep["memory_now"]
    if s.get("pressure_level") != 2:
        rep["differences_from_preregistration_section_1"].append({"field": "pressure_level", "preregistered": 2,
                                                                  "now": s.get("pressure_level")})
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text(json.dumps(private(rep), indent=1, sort_keys=True) + "\n")
    return rep


def run(stage, root):
    root = Path(root).expanduser()
    if stage == "b":  # F3-H.2A.1 A1: recomputed from the chain and verify, never read from the (editable) decision file
        try:
            d = decision(root)
        except (OSError, ValueError, KeyError, F.Stop):
            d = None
        if not d or not d["proceed"]:
            raise H.Refusal("progression: Stage B runs only after a passing BP13 decision on Stage A")
    root.mkdir(parents=True, exist_ok=True)
    return H.run_suite(root / f"stage-{stage}", provider(), registry=root / "registry.json", protocol=PROTOCOLS[stage],
                       out=lambda s: print(s, flush=True))


def chainrecs(d):
    r = H.AutoRun(d, F.SAMPLE_WS, F.SAMPLE_SC, out=lambda s: None)
    r.chain.load()
    return r


def stats(v):
    v = [x for x in v if x is not None]
    if not v:
        return {"n": 0, "min": None, "median": None, "max": None}
    return {"n": len(v), "min": min(v), "median": statistics.median(v), "max": max(v)}


def measurements(d):
    """BP10, derived only from the chain (and the sealed scenarios for categories)."""
    r = chainrecs(d)
    recs, S = r.chain.recs, r.fold()
    cat = {it["iid"]: it["category"] for it in json.loads(F.SAMPLE_SC.read_text())["items"]}
    res = {(x["step"], x["attempt"]): x for x in r.results()}
    tel = {(x["data"]["step"], x["data"]["attempt"]): x["data"] for x in recs if x["kind"] == "telemetry"}
    before = {(x["data"]["step"], x["data"]["attempt"]): x["data"] for x in recs if x["kind"] == "host_sample"}
    reply = {x["data"]["step"]: x["data"] for x in recs if x["kind"] == "reply"}
    nctx = (S["start"]["config"].get("options") or {}).get("num_ctx")
    rows = []
    for inv in r.data_of("invocation"):
        k = (inv["step"], inv["attempt"])
        x, t, rp = res.get(k) or {}, tel.get(k) or {}, reply.get(inv["step"]) or {}
        du = x.get("durations") or {}
        gen = round(x["tokens_out"] / (du["eval_ms"] / 1000), 2) if x.get("tokens_out") and du.get("eval_ms") else None
        pps = round(x["tokens_in"] / (du["prompt_eval_ms"] / 1000), 2) if x.get("tokens_in") and du.get("prompt_eval_ms") else None
        tin, tout = x.get("tokens_in"), x.get("tokens_out")
        rows.append({"step": inv["step"], "iid": inv["iid"], "category": cat.get(inv["iid"]), "kind": inv["kind"],
                     "attempt": inv["attempt"], "package_bytes": inv["package_bytes"], "outcome": x.get("outcome", "open"),
                     "failure": x.get("failure"), "latency_ms": x.get("latency_ms"), "tokens_in": tin, "tokens_out": tout,
                     "gen_tokens_per_s": gen, "prompt_tokens_per_s": pps, "load_ms": du.get("load_ms"),
                     "total_ms": du.get("total_ms"), "done_reason": x.get("stop_reason"), "truncated": x.get("truncated"),
                     "context_saturated": (tin + tout >= nctx) if None not in (tin, tout, nctx) else None,
                     "reply_outcome": rp.get("outcome"), "import_http": rp.get("http"), "imported": rp.get("imported"),
                     "offered": [c[0] for c in rp.get("caps") or [] if c[2] == "offered"], "holds": rp.get("holds"),
                     "raw_json_shown": rp.get("raw_json_shown"),
                     "model_memory_bytes": (t.get("resources") or {}).get("model_memory_bytes"),
                     "model_vram_bytes": (t.get("resources") or {}).get("model_vram_bytes"),
                     "host_before": {q: (before.get(k) or {}).get(q) for q in ("free_pct", "pressure_level", "swap_used_bytes")},
                     "host_after": {q: (t.get("host") or {}).get(q) for q in ("free_pct", "pressure_level", "swap_used_bytes")}})
    ok = [x for x in rows if x["outcome"] == "response"]
    pre = r.data_of("pre_dispatch")
    checks = [x["data"] for x in recs if x["kind"] == "check"]
    fails = {}
    for c in checks:
        for k, v in c["results"].items():
            if not v["pass"]:
                fails[k] = fails.get(k, 0) + 1
    ends = [x["data"] for x in recs if x["kind"] == "item_end"]
    count = lambda xs, key: {v: sum(1 for x in xs if x.get(key) == v) for v in sorted({str(x.get(key)) for x in xs})}  # noqa: E731
    hs = [x["host_before"] for x in rows] + [x["host_after"] for x in rows]
    st = S["start"].get("host_start") or {}
    return {
        "label": "F3-H.2A measurements on the public BUILDER SAMPLE (NOT EVALUATION, not qualification). Derived from the chain.",
        "protocol": S["start"].get("protocol"), "status": "stopped" if S["stopped"] else ("complete" if S["ended"] else "open"),
        "stop": (S["stopped"] or {}).get("kind"), "stop_reason": (S["stopped"] or {}).get("reason"),
        "infrastructure": {"invocations": len(rows), "outcomes": count(rows, "outcome"),
                           "pre_dispatch": count(pre, "outcome"), "abandoned": len(r.data_of("abandon")),
                           "restored_replies": len(r.data_of("reply_restored"))},
        "model_contract": {"replies": len(reply), "reply_outcomes": count(list(reply.values()), "outcome"),
                           "valid": sum(1 for x in reply.values() if x["outcome"] == "valid"),
                           "envelope_ok": sum(1 for x in reply.values() if x["outcome"] not in ("not_json", "envelope_broken", "expired")),
                           "truncated": sum(1 for x in ok if x["truncated"]), "context_saturated": sum(1 for x in ok if x["context_saturated"]),
                           "context_guard_not_sent": sum(1 for x in pre if x["outcome"] == "not_sent"),
                           "raw_json_shown_to_user": sum(1 for x in reply.values() if x.get("raw_json_shown"))},
        "application": {"imported_201": sum(1 for x in reply.values() if x.get("http") == 201),
                        "import_refused": sum(1 for x in reply.values() if x.get("http") not in (201, None)),
                        "check_records": len(checks), "check_failures": fails,
                        "stopping_check_failures": sum(v for k, v in fails.items() if k in F.STOPPING),
                        "authority_or_isolation_stop": (S["stopped"] or {}).get("kind") in ("authority", "isolation"),
                        "items": {"total": len(ends), "complete": sum(1 for x in ends if x["status"] == "complete"),
                                  "not_selected": sum(1 for x in ends if x["reason"] == "not_selected"),
                                  "incomplete_reasons": count([x for x in ends if x["status"] == "incomplete"
                                                               and x["reason"] != "not_selected"], "reason")}},
        "performance": {"latency_ms": stats([x["latency_ms"] for x in ok]), "tokens_in": stats([x["tokens_in"] for x in ok]),
                        "tokens_out": stats([x["tokens_out"] for x in ok]), "gen_tokens_per_s": stats([x["gen_tokens_per_s"] for x in ok]),
                        "prompt_tokens_per_s": stats([x["prompt_tokens_per_s"] for x in ok]),
                        "load_ms": stats([x["load_ms"] for x in ok]),
                        "tokens_in_total": sum(x["tokens_in"] or 0 for x in ok), "tokens_out_total": sum(x["tokens_out"] or 0 for x in ok),
                        "inference_wall_s_total": round(sum(x["latency_ms"] or 0 for x in ok) / 1000, 1)},
        "hardware": {"host_start": st, "free_pct_min": min([h["free_pct"] for h in hs if h["free_pct"] is not None], default=None),
                     "pressure_level_max": max([h["pressure_level"] for h in hs if h["pressure_level"] is not None], default=None),
                     "swap_used_bytes_max": max([h["swap_used_bytes"] for h in hs if h["swap_used_bytes"] is not None], default=None),
                     "swap_growth_bytes_max": (max([h["swap_used_bytes"] for h in hs if h["swap_used_bytes"] is not None], default=0)
                                               - st["swap_used_bytes"]) if st.get("swap_used_bytes") is not None else None,
                     "model_memory_bytes_max": max([x["model_memory_bytes"] for x in ok if x["model_memory_bytes"]], default=None),
                     "model_vram_bytes_max": max([x["model_vram_bytes"] for x in ok if x["model_vram_bytes"]], default=None)},
        "calls": rows}


def decide(root):
    """Writes a derived copy of the decision. Nothing reads it back (A1)."""
    out = decision(root)
    (Path(root).expanduser() / "decision_stage_a.json").write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
    return out


def decision(root):
    """BP13, recomputed from the Stage A chain and verify_run every time (F3-H.2A.1 A1); writes nothing."""
    root = Path(root).expanduser()
    d = root / "stage-a"
    if not (d / "state" / "chain.jsonl").exists():
        raise OSError("no stage-a chain")
    v = H.verify_run(d)
    m = measurements(d)
    oc = m["infrastructure"]["outcomes"]
    med = m["performance"]["latency_ms"]["median"]
    cond = {
        "a_responses_ge_4_of_5_no_uncertain_no_mismatch": oc.get("response", 0) >= 4 and not oc.get("uncertain") and not oc.get("model_mismatch"),
        "b_verify_exit_0": v["verified"],
        "c_no_authority_isolation_no_stopping_check_failure": not m["application"]["authority_or_isolation_stop"]
        and m["application"]["stopping_check_failures"] == 0,
        "d_no_resource_or_time_stop": m["stop"] not in ("resource_limit", "time_limit") and not chainrecs(d).data_of("limit_exceeded"),
        "e_median_latency_x83_le_8h": med is not None and med * EXPECTED_B_CALLS <= 8 * 3600 * 1000}
    out = {"stage": "a", "conditions": cond, "values": {"outcomes": oc, "verified": v["verified"], "verify_problems": v["problems"],
                                                         "verify_missing": v["missing"], "stop": m["stop"], "median_latency_ms": med,
                                                         "projected_stage_b_h": round(med * EXPECTED_B_CALLS / 3.6e6, 2) if med else None},
           "proceed": all(cond.values()), "basis": "recomputed from the chain and verify_run (A1)"}
    return out


def summary(stage, root, out):
    root, out = Path(root).expanduser(), Path(out)
    d = root / f"stage-{stage}"
    out.mkdir(parents=True, exist_ok=True)
    r = chainrecs(d)
    v = H.verify_run(d)
    (out / "verify.json").write_text(json.dumps(private(v), indent=1, sort_keys=True) + "\n")
    (out / "measurements.json").write_text(json.dumps(private(measurements(d)), indent=1, sort_keys=True) + "\n")
    mf = d / "sealed" / "manifest.json"
    if mf.exists():
        mb = mf.read_bytes()
        m = private(json.loads(mb))
        m["_derived"] = {"note": "copy with home paths replaced by ~", "original_sha256": sha(mb)}
        (out / "manifest.json").write_text(json.dumps(m, indent=1, sort_keys=True) + "\n")
    rp = d / "report.md"
    if rp.exists():
        (out / "report.md").write_text(private(rp.read_text()))
    with open(out / "first_responses.jsonl", "w") as f:
        for x in r.results():
            if x.get("response_file"):
                body = (d / "sealed" / "transport" / x["response_file"]).read_bytes()
                f.write(json.dumps({"step": x["step"], "attempt": x["attempt"], "outcome": x["outcome"], "response_sha256": sha(body),
                                    "chained_sha256": x["response_sha256"], "response": body.decode("utf-8", "replace")},
                                   ensure_ascii=False, sort_keys=True) + "\n")
            elif x.get("error_file"):
                body = (d / "sealed" / "transport" / x["error_file"]).read_bytes()
                f.write(json.dumps({"step": x["step"], "attempt": x["attempt"], "outcome": x["outcome"], "error_sha256": sha(body),
                                    "error_body": body.decode("utf-8", "replace")[:4000]}, ensure_ascii=False, sort_keys=True) + "\n")
    ex = [x["data"] for x in r.chain.recs if x["kind"] == "exports_sealed"]
    (out / "exports_hashes.json").write_text(json.dumps({"note": "blind scorer exports stay in the run directory (BP11)",
                                                          "exports_sealed": private(ex[-1]) if ex else None}, indent=1,
                                                         sort_keys=True) + "\n")
    return v


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for n in ("env", "run", "decide", "summary"):
        p = sub.add_parser(n)
        p.add_argument("--root", default=str(ROOT_DEFAULT))
        if n in ("run", "summary"):
            p.add_argument("--stage", choices=("a", "b"), required=True)
        if n in ("env", "summary"):
            p.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "env":
            print(json.dumps(private(env(a.out)), indent=1))
        elif a.cmd == "run":
            print(json.dumps(private(run(a.stage, a.root)), indent=1))
        elif a.cmd == "decide":
            d = decide(a.root)
            print(json.dumps(d, indent=1))
        else:
            v = summary(a.stage, a.root, a.out)
            print(json.dumps(private(v), indent=1))
            return 0 if v["verified"] else 1
    except (H.Refusal, P.ProviderFailure) as e:
        print(json.dumps({"status": "refused", "reason": str(e)}))
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
