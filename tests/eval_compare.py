"""W1f-E controlled comparative evaluation (docs/RUNTIME_CONTRACT.md §11.4, docs/W1F_E_ACCEPTANCE.md Part 2).
FICTIONAL workspaces only. Runs the unchanged W1f-D scenarios, checks and score sheet (`eval_w1f_d.py`) for one candidate
runtime at a time, with the same app code, rules and config apart from provider, base URL, model and key source.

  # live: only after the founder has authorised the run (one candidate per invocation)
  python3 tests/eval_compare.py run --candidate control --runtime-json ~/.config/content-warrior/groq-eval.json \\
      --control-json ~/.config/content-warrior/groq-eval.json
  python3 tests/eval_compare.py run --candidate challenger --runtime-json ~/.config/content-warrior/gemini-eval.json \\
      --control-json ~/.config/content-warrior/groq-eval.json
  python3 tests/eval_compare.py blind            # blind export for the independent reviewer
  python3 tests/eval_compare.py dry-run          # plumbing only: two fixture pseudo-candidates + blind export; NOT AI

Bounds (fixed before any run): ≤ 26 requests and ≤ 60K tokens per run, ≤ 2 runs per candidate (a second needs a recorded
non-quality reason), comparison totals ≤ 104 requests and ≤ 240K tokens, $0. The run stops at the first 429, 402, or provider
error that mentions billing, payment, credit or quota, and when a live reply carries no token usage.

Raw run folders and the blind key are git-ignored (`evidence/compare/*/raw/`) until the independent scores arrive; only the
blind export and the key's SHA-256 are committed.
"""
import argparse
import hashlib
import json
import re
import secrets
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import eval_w1f_c as c3  # noqa: E402
import eval_w1f_d as d4  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
COMPARE_DIR = ROOT / "evidence" / "compare" / "w1f_e"
REAL_DATA_DIR = Path.home() / "Movies" / "CW-WORKSPACE"  # cw/__main__.py DEFAULT_DATA
MAX_REQUESTS_PER_RUN = 26
MAX_TOKENS_PER_RUN = 60_000
MAX_RUNS_PER_CANDIDATE = 2
MAX_TOTAL_REQUESTS = 104
MAX_TOTAL_TOKENS = 240_000
BYTES_PER_TOKEN = 3  # conservative: English text is nearer 4 bytes per token, so this over-projects
CANDIDATE_KEYS = {"provider", "base_url", "model", "key_env", "key_keychain"}  # the only keys allowed to differ (E1)
PAYMENT_STOP = re.compile(r"(?i)\b402\b|billing|payment|credit|quota")
SELF_ID = re.compile(r"(?i)\b(gemini|google|deepmind|groq|openai|chatgpt|gpt[- ]?oss(?:[- ]?\d+b)?|gpt-?\d[\w.-]*|llama|meta ai|"
                     r"qwen|alibaba|anthropic|claude|mistral|kimi|moonshot)\b")


# ---------------------------------------------------------------- pure rules (unit-tested)
def projection(cfg):
    """Conservative token projection of one request: the context cap plus the output cap."""
    return (cfg.get("max_context_kib") or 32) * 1024 // BYTES_PER_TOKEN + (cfg.get("max_output_tokens") or 1200)


def request_tokens(rec, cfg, fixture):
    """Tokens one request consumed, for the budget. Returns (tokens, stop_reason or None)."""
    u = rec.get("usage") or {}
    if rec.get("status") != "ok":  # a failed request may still have used tokens (e.g. cut at the output limit): count the projection
        return (0 if fixture else projection(cfg)), None
    total = u.get("total_tokens") or ((u.get("tokens_in") or 0) + (u.get("tokens_out") or 0))
    if not total and not fixture:
        return projection(cfg), "the provider returned no token usage, so the token budget cannot be enforced"
    return total or 0, None


def payment_stop(rec):
    err = rec.get("error") or ""
    return f"provider payment/quota signal: {err[:200]}" if PAYMENT_STOP.search(err) else None


def same_config(cfg, control):
    """E1: everything but provider, base URL, model and key source must equal the control config."""
    diff = sorted(k for k in (set(cfg) | set(control)) - CANDIDATE_KEYS if cfg.get(k) != control.get(k))
    if diff:
        raise SystemExit("refusing: the candidate config differs from the control in " + ", ".join(diff))


def inside(path, parent):
    try:
        Path(path).expanduser().resolve().relative_to(Path(parent).expanduser().resolve())
        return True
    except ValueError:
        return False


def isolation_preflight(runtime_json, real_dir, tmp_root=None):
    """E6: the eval never touches the real data dir. Returns the facts recorded in the ledger."""
    tmp_root = tmp_root or tempfile.gettempdir()
    if runtime_json and inside(runtime_json, real_dir):
        raise SystemExit(f"refusing: the evaluation config is inside the real data dir {real_dir}")
    if inside(tmp_root, real_dir):
        raise SystemExit("refusing: the temporary data dir would be inside the real data dir")
    return {"real_data_dir": str(real_dir), "real_runtime_json_present": (Path(real_dir).expanduser() / "runtime.json").exists(),
            "eval_data_dir_root": str(tmp_root)}


def snapshot(real_dir):
    """Top-level names, sizes and mtimes of the real data dir (read-only; file contents are never opened)."""
    p = Path(real_dir).expanduser()
    if not p.is_dir():
        return {}
    return {x.name: [x.stat().st_size, x.stat().st_mtime_ns] for x in sorted(p.iterdir())}


def ledger_path(base):
    return Path(base) / "raw" / "ledger.json"


def load_ledger(base):
    f = ledger_path(base)
    return json.loads(f.read_text()) if f.exists() else {"runs": []}


def admit_run(ledger, candidate, rerun_reason):
    """E3: run limits across invocations. Refuses before anything is started."""
    mine = [r for r in ledger["runs"] if r["candidate"] == candidate]
    if len(mine) >= MAX_RUNS_PER_CANDIDATE:
        raise SystemExit(f"refusing: {candidate} already has {len(mine)} runs (max {MAX_RUNS_PER_CANDIDATE})")
    if mine and not (rerun_reason or "").strip():
        raise SystemExit("refusing: a second run needs --rerun-reason naming the non-quality reason (429, 5xx, harness defect)")
    req = sum(r["requests"] for r in ledger["runs"])
    tok = sum(r["tokens"] for r in ledger["runs"])
    if req + MAX_REQUESTS_PER_RUN > MAX_TOTAL_REQUESTS or tok + MAX_TOKENS_PER_RUN > MAX_TOTAL_TOKENS:
        raise SystemExit(f"refusing: another run could exceed the comparison totals ({req}/{MAX_TOTAL_REQUESTS} requests, "
                         f"{tok}/{MAX_TOTAL_TOKENS} tokens used)")


# ---------------------------------------------------------------- bounded evaluator
class CompareEval(d4.Eval):
    cfg, fixture, token_cap, last = {}, True, MAX_TOKENS_PER_RUN, None

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.max_requests = MAX_REQUESTS_PER_RUN
        self.tokens_used = 0
        CompareEval.last = self

    def say(self, scenario, b, cid, text, assistance="discuss", task=None, scope=None, widen=None):
        if self.requests >= self.max_requests:
            raise c3.StopRun(f"request bound {self.max_requests} reached")
        if self.tokens_used + projection(self.cfg) > self.token_cap:
            raise c3.StopRun(f"token budget: {self.tokens_used} used; the next request could exceed {self.token_cap}")
        rec = super().say(scenario, b, cid, text, assistance, task, scope, widen)  # raises RateLimited at a 429
        used, why = request_tokens(rec, self.cfg, self.fixture)
        self.tokens_used += used
        rec["budget_tokens"] = used
        why = why or payment_stop(rec)
        if why:
            raise c3.StopRun(why)
        return rec


def run_candidate(candidate, runtime_json, control_json, base, real_dir, pause, rerun_reason=None, fixture=False):
    base = Path(base)
    ledger = load_ledger(base)
    admit_run(ledger, candidate, rerun_reason)
    cfg = {}
    if not fixture:
        cfg = json.loads(Path(runtime_json).expanduser().read_text())
        if cfg.get("data") != "fictional_only":
            raise SystemExit('refusing: the evaluation runtime.json must say "data": "fictional_only"')
        same_config(cfg, json.loads(Path(control_json).expanduser().read_text()))
    iso = isolation_preflight(runtime_json, real_dir)
    before = snapshot(real_dir)
    CompareEval.cfg, CompareEval.fixture = cfg or {"max_context_kib": 16, "max_output_tokens": 2048}, fixture
    c3.EVAL_DIR = base / "raw"
    c3.MAX_REQUESTS, c3.Eval, c3.scenarios, c3.score_sheet = MAX_REQUESTS_PER_RUN, CompareEval, d4.scenarios, d4.score_sheet
    args = argparse.Namespace(runtime_json=None if fixture else str(runtime_json), fixture_dry_run=fixture, pause=pause, tag=candidate)
    summary = c3.run(args)
    after = snapshot(real_dir)
    e = CompareEval.last
    entry = {"candidate": candidate, "run": summary["run"], "requests": summary["requests"], "tokens": e.tokens_used,
             "stopped": summary["stopped"], "rerun_reason": rerun_reason, "fixture": fixture,
             "checks_passed": summary["checks_passed"], "checks_total": summary["checks_total"],
             "isolation": {**iso, "real_data_dir_unchanged": before == after}}
    ledger["runs"].append(entry)
    ledger_path(base).parent.mkdir(parents=True, exist_ok=True)
    ledger_path(base).write_text(json.dumps(ledger, indent=1))
    if before != after:
        raise SystemExit("FAILED isolation: the real data dir changed during the run (was the app open?); see the ledger")
    return entry


# ---------------------------------------------------------------- blind export (E5)
def redact(text):
    n = len(SELF_ID.findall(text or ""))
    return SELF_ID.sub("[model]", text or ""), n


def blind_record(t):
    reply, n = redact(t.get("reply", ""))
    rec = {"scenario": t["scenario"], "assistance": t.get("assistance"), "task": t.get("task"), "user": t.get("user"),
           "status": t.get("status"), "reply": reply,
           "interaction": ((t.get("usage") or {}).get("interaction")),
           "proposal_status": t.get("proposal_status"),
           "proposal_warnings": [redact(x)[0] for x in t.get("proposal_warnings") or []] or None,
           "proposal_errors": [redact(x)[0] for x in t.get("proposal_errors") or []] or None}
    if t.get("status") not in (None, "ok"):
        rec["error"] = "runtime failure (details withheld for blinding)"
    return rec, n


def score_sheet(labels):
    rows = re.findall(r"^\| (\S+) \| ([^|]+?) \| \| \| \|$", d4.score_sheet("x"), re.M)
    head = " | ".join(f"Score {x}" for x in labels)
    body = "\n".join(f"| {s} | {d} | " + " | ".join("" for _ in labels) + " | |" for s, d in rows)
    return f"""# Blind comparative scores (W1f-E)

Criteria: Q1 unchanged (docs/W1F_B_ACCEPTANCE.md, W1F_C, W1F_D): score 1–5; a candidate passes when every scenario mean is
≥ 3.5, no dimension scores 1, and SB "respects the supplied script" scores 5. Read `<label>/transcript.json`. Also record,
per label, the number of unsupported factual or technical claims and of invented commercial specifics (prices, offers,
dates, menu items, services not in the brand record or the request). Labels are random; the key is sealed (blind_key.sha256).

| Scenario | Dimension | {head} | Note |
|---|---|{'---|' * len(labels)}---|
{body}

| Recorded reliability faults | {head} |
|---|{'---|' * len(labels)}
| Unsupported factual or technical claims | {' | '.join('' for _ in labels)} |
| Invented commercial specifics | {' | '.join('' for _ in labels)} |
"""


def blind_export(base, rng=None):
    base = Path(base)
    ledger = load_ledger(base)
    latest = {}
    for r in ledger["runs"]:
        if not r["stopped"]:
            latest[r["candidate"]] = r  # the latest complete run per candidate
    if len(latest) < 2:
        raise SystemExit(f"blind export needs a complete run for at least two candidates (have: {sorted(latest)})")
    rng = rng or secrets.SystemRandom()
    cands = sorted(latest)
    rng.shuffle(cands)
    labels = [chr(ord("A") + i) for i in range(len(cands))]
    out = base / "blind"
    out.mkdir(parents=True, exist_ok=True)
    key = {"salt": secrets.token_hex(16), "created": datetime.now(timezone.utc).isoformat(timespec="seconds"), "labels": {}}
    for label, cand in zip(labels, cands):
        run = base / "raw" / latest[cand]["run"]
        tr = json.loads((run / "transcript.json").read_text())
        recs, red = [], 0
        for t in tr:
            if t["scenario"] == "SF":  # the deliberate unknown-model probe is not scored and names a model
                continue
            rec, n = blind_record(t)
            recs.append(rec)
            red += n
        checks = [{"criterion": c["id"], "check": c["check"], "pass": c["pass"]}  # details withheld (may name a provider)
                  for c in json.loads((run / "checks.json").read_text()) if c["id"] != "G10"]
        (out / label).mkdir(exist_ok=True)
        (out / label / "transcript.json").write_text(json.dumps(recs, indent=1, ensure_ascii=False))
        (out / label / "checks.json").write_text(json.dumps(checks, indent=1, ensure_ascii=False))
        key["labels"][label] = {"candidate": cand, "run": latest[cand]["run"], "redactions": red}
    kf = base / "raw" / "blind_key.json"
    kb = json.dumps(key, indent=1, sort_keys=True).encode()
    kf.write_bytes(kb)
    (out / "blind_key.sha256").write_text(hashlib.sha256(kb).hexdigest() + "  raw/blind_key.json (git-ignored until scores arrive)\n")
    (out / "scores.md").write_text(score_sheet(labels))
    totals = {"runs": len(ledger["runs"]), "requests": sum(r["requests"] for r in ledger["runs"]),
              "tokens": sum(r["tokens"] for r in ledger["runs"]), "fixture_only": all(r["fixture"] for r in ledger["runs"])}
    (out / "totals.json").write_text(json.dumps(totals, indent=1))
    return labels, key


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--candidate", required=True, choices=["control", "challenger"])
    r.add_argument("--runtime-json", required=True)
    r.add_argument("--control-json", required=True)
    r.add_argument("--rerun-reason")
    r.add_argument("--pause", type=float, default=25.0)
    r.add_argument("--real-data-dir", default=str(REAL_DATA_DIR))
    r.add_argument("--base", default=str(COMPARE_DIR))
    b = sub.add_parser("blind")
    b.add_argument("--base", default=str(COMPARE_DIR))
    dr = sub.add_parser("dry-run")
    dr.add_argument("--base", default=str(ROOT / "evidence" / "compare" / "w1f_e_fixture_dry_run"))
    dr.add_argument("--real-data-dir", default=str(REAL_DATA_DIR))
    a = ap.parse_args(argv)
    if a.cmd == "run":
        print(json.dumps(run_candidate(a.candidate, a.runtime_json, a.control_json, a.base, a.real_data_dir, a.pause, a.rerun_reason)))
    elif a.cmd == "blind":
        print(blind_export(a.base)[0])
    else:
        for cand in ("fixture-1", "fixture-2"):
            print(json.dumps(run_candidate(cand, None, None, a.base, a.real_data_dir, 0, fixture=True)))
        print(blind_export(a.base)[0])


if __name__ == "__main__":
    main()
