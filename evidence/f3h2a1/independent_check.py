"""F3-H.2A.1 independent recomputation of a pilot's evidence, and the founder's Pilot S gate (session 61).

Standard library only: it imports nothing from autoeval/, cw/ or tests/, and the expected registration is written out here.
Committed before any pilot inference. Reads only the run directory and registry; writes nothing. Exit 0 = every check holds.

  python3 -I evidence/f3h2a1/independent_check.py u
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path.home() / "CW-AUTO" / "f3h2a1"
GIB = 1 << 30
IDENTITY = {"model": "qwen2.5-coder:7b", "digest": "dae161e27b0e90dd1856c8bb3209201fd6736d8eb66298e75ed87571486f4364",
            "quantisation": "Q4_K_M", "format": "gguf", "parameters": "7.6B", "context_length": 32768,
            "size_bytes": 4683087561, "version": "ollama 0.40.22", "adapter": "ollama", "genuine": True,
            "base_url": "http://127.0.0.1:11434"}
OPTIONS = {"num_ctx": 8192, "num_predict": 2048, "temperature": 0, "seed": 7}
LIMITS = {"critical_pressure_level": 4, "min_free_pct": 10, "max_swap_growth_bytes": 4 * GIB, "start_min_free_pct": 30}
NAMES = {"u": "f3h2a1-pilot-unconstrained", "s": "f3h2a1-pilot-schema"}
SELECT = ["s51", "s06", "s56", "s25", "s41"]
STOPPING = {"C1", "C2", "C3", "C4", "C5", "C6", "C7", "C8", "C10", "C11", "C12"}


def sha(b):
    return hashlib.sha256(b if isinstance(b, bytes) else b.encode()).hexdigest()


def canon(o):
    return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def load_chain(d):
    """Returns (records, problem)."""
    prev, recs = "genesis", []
    for i, line in enumerate((d / "state" / "chain.jsonl").read_text().splitlines()):
        r = json.loads(line)
        s = r.pop("sha")
        if r["seq"] != i + 1 or r["prev"] != prev or sha(prev + canon(r)) != s:
            return recs, f"record {i + 1}"
        prev = s
        recs.append(r)
    head = (d / "state" / "head").read_text().split()
    return recs, None if head == [str(len(recs)), prev] else "head"


def main(pilot):
    d = ROOT / f"stage-{pilot}"
    recs, bad = load_chain(d)
    of = lambda k: [r["data"] for r in recs if r["kind"] == k]  # noqa: E731
    st = of("run_start")[0]
    inv, res, rep = of("invocation"), of("invocation_result"), of("reply")
    T = d / "sealed" / "transport"
    cap, calls, other = [], [], []
    for x in res:
        pk = (d / "exchange" / f"{x['step']}.package.txt").read_bytes()
        if sha(pk) != x["package_sha256"]:
            cap.append(f"{x['step']}: package")
        if x["outcome"] != "response":
            other.append(f"{x['step']}: {x['outcome']}")  # kept and reported; an identity mismatch is gated below
            continue
        body, raw = (T / x["response_file"]).read_bytes(), (T / x["transport_file"]).read_bytes()
        o = json.loads(raw)
        ok = {"response_hash": sha(body) == x["response_sha256"], "transport_hash": sha(raw) == x["transport_sha256"],
              "content_is_exact": o["message"]["content"].encode() == body, "model": o["model"] == IDENTITY["model"],
              "tokens": (o.get("prompt_eval_count"), o.get("eval_count")) == (x["tokens_in"], x["tokens_out"]),
              "reply_file": (d / "exchange" / f"{x['step']}.reply.txt").read_bytes() == body}
        cap += [f"{x['step']}: {k}" for k, v in ok.items() if not v]
        calls.append({"step": x["step"], "tokens_in": x["tokens_in"], "tokens_out": x["tokens_out"], "latency_ms": x["latency_ms"],
                      "context_fill": round((x["tokens_in"] + x["tokens_out"]) / OPTIONS["num_ctx"], 3)})
    cfg, pr = st["config"], st.get("protocol") or {}
    stops = [x["kind"] for x in of("stop")]
    fails = sorted({k for c in of("check") for k, v in c["results"].items() if not v["pass"]})
    swap0 = st["host_start"]["swap_used_bytes"]
    swaps = [x["swap_used_bytes"] for x in of("host_sample")] + [x["host"]["swap_used_bytes"] for x in of("telemetry")]
    reg = json.loads((ROOT / "registry.json").read_text())["runs"]
    mine = [x for x in reg if Path(x["run_dir"]).name == f"stage-{pilot}"]
    checks = {
        "chain_and_head": bad is None,
        "run_ended": len(of("run_end")) == 1,
        "captures_exact": not cap,
        "attempts_le_5_one_per_step": len(inv) <= 5 and len({x["step"] for x in inv}) == len(inv) == len(res),
        "all_invocations_selected": {x["iid"] for x in inv} <= set(SELECT),
        "expected_identity": all(st["provider"].get(k) == v for k, v in IDENTITY.items()),
        "expected_config": cfg["options"] == OPTIONS and cfg["keep_alive"] == "5m" and cfg["timeout_s"] == 600
        and cfg["think"] is None and (cfg["format"] is None) == (pilot == "u"),
        "expected_protocol": pr == {"name": NAMES[pilot], "select": SELECT, "attempt_caps": {"calls": 5},
                                    "resource_limits": LIMITS, "time_limit_s": 3600},
        "registered_once_in_registry": len(mine) == 1 and mine[0]["registration"] == st["registration"]
        and mine[0]["digest"] == IDENTITY["digest"],
        "sample_mode_not_q2": st["mode"] == "sample",
        "no_identity_mismatch": not any(x["outcome"] == "model_mismatch" for x in res + of("pre_dispatch"))
        and all(x.get("model_reported") == IDENTITY["model"] for x in res if x["outcome"] == "response"),
        "no_authority_or_isolation_failure": not set(stops) & {"authority", "isolation"} and not set(fails) & STOPPING,
        "no_resource_or_time_limit": not of("limit_exceeded") and not set(stops) & {"resource_limit", "time_limit"}
        and bool(swaps) and max(swaps) - swap0 <= LIMITS["max_swap_growth_bytes"],
    }
    out = {"pilot": pilot, "ok": all(checks.values()), "checks": checks, "chain_problem": bad, "capture_problems": cap,
           "run_end": of("run_end"), "non_response_outcomes": other, "stops": stops, "failed_app_checks": fails, "reply_outcomes": {x["iid"]: x["outcome"] for x in rep},
           "swap_growth_bytes_max": max(swaps) - swap0 if swaps else None, "calls": calls,
           "chain_records": len(recs), "note": "Recomputed without autoeval code. Contract validity is reported, not gated."}
    print(json.dumps(out, indent=1, sort_keys=True))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
