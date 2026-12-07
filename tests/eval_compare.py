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
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
from datetime import date, datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
import eval_w1f_c as c3  # noqa: E402
import eval_w1f_d as d4  # noqa: E402
from harness import Client, Server  # noqa: E402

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


# ---------------------------------------------------------------- quota-aware resumable runs (W1f-E Part 3)
PT = ZoneInfo("America/Los_Angeles")  # official policy: "RPD quotas reset at midnight Pacific time"
DEFAULT_RESERVE = 2
CLIENT_TIMEOUT_S = 150  # W1f-E: Gemini took > 10 s (the harness default); must exceed any adapter timeout (≤ 120 s eval-only)


def pacific_day(now):
    return now.astimezone(PT).date().isoformat()


def utc_now():
    return datetime.now(timezone.utc)


def git_head():
    """Fingerprint of the code a run depends on: the committed trees of cw/ and tests/, plus a marker when either has
    uncommitted changes. Documentation or evidence commits between sessions do not change it (R3)."""
    def git(*a):
        return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, timeout=10).stdout.strip()
    try:
        trees = git("rev-parse", "HEAD:cw", "HEAD:tests").replace("\n", " ")
        dirty = git("status", "--porcelain", "--", "cw", "tests")
    except (OSError, subprocess.SubprocessError):
        return ""
    return trees + (" +uncommitted:" + hashlib.sha256(dirty.encode()).hexdigest()[:12] if dirty else "")


def sha256_file(p):
    return hashlib.sha256(Path(p).expanduser().read_bytes()).hexdigest()


class Paused(c3.StopRun):
    """R2/R7: the daily allowance is used up (or a 429 arrived). The checkpoint is kept; `resume` continues."""


class Divergence(Exception):
    """R5: a replayed interaction differs from its journal entry. Nothing is sent; the run cannot be resumed."""


class RunState:
    """Checkpoint (JSON, atomic writes) and append-only journal (JSON lines, fsync per entry) in raw/<run>/state/."""

    def __init__(self, folder, clock):
        self.dir, self.clock = Path(folder), clock
        self.ck_path, self.j_path = self.dir / "checkpoint.json", self.dir / "journal.jsonl"
        self.ck = json.loads(self.ck_path.read_text()) if self.ck_path.exists() else {}
        self.journal = [json.loads(x) for x in self.j_path.read_text().splitlines()] if self.j_path.exists() else []
        self.pos = 0

    def save(self):
        tmp = self.ck_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.ck, indent=1))
        os.replace(tmp, self.ck_path)

    @property
    def replaying(self):
        return self.pos < len(self.journal)

    def replay(self, kind, args):
        ent = self.journal[self.pos]
        if ent["kind"] != kind or ent["args"] != args:
            raise Divergence(f"journal entry {self.pos} was {ent['kind']} {json.dumps(ent['args'])[:160]}, "
                             f"now {kind} {json.dumps(args)[:160]}")
        self.pos += 1
        return ent

    def pending(self, kind, args):
        self.ck["pending"] = {"kind": kind, "args": args, "at": self.clock().isoformat()}
        self.save()

    def record(self, entry):
        with open(self.j_path, "a") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
            f.flush()
            os.fsync(f.fileno())
        self.journal.append(entry)
        self.pos += 1
        self.ck["pending"] = None
        self.save()

    def today_used(self):
        day = pacific_day(self.clock())
        return day, self.ck["quota"].get(day, 0) + self.ck["external"].get(day, 0)

    def allowance_left(self):
        return self.ck["rpd"] - self.ck["reserve"] - self.today_used()[1]

    def count_attempt(self):
        day = pacific_day(self.clock())
        self.ck["quota"][day] = self.ck["quota"].get(day, 0) + 1  # written BEFORE the request is sent (R2)
        self.save()


class CompareEval(d4.Eval):
    cfg, fixture, token_cap, last = {}, True, MAX_TOKENS_PER_RUN, None

    def __init__(self, server, out, pause, state):
        self.st, self.before_live = state, None
        super().__init__(server, out, pause)
        self.c.timeout = CLIENT_TIMEOUT_S
        self.max_requests = MAX_REQUESTS_PER_RUN
        self.tokens_used = 0
        CompareEval.last = self

    def _live(self):
        if self.before_live:  # e.g. the unknown-model probe needs its own server once it goes live
            f, self.before_live = self.before_live, None
            f()

    def call(self, method, path, body=None):
        args = json.loads(json.dumps([method, path, body]))
        if self.st.replaying:
            ent = self.st.replay("call", args)
            return ent["status"], ent["result"]
        self._live()
        self.st.pending("call", args)
        st, d = super().call(method, path, body) if body is not None else super().call(method, path)
        self.st.record({"kind": "call", "args": args, "status": st, "result": d})
        return st, d

    def rows(self, table):
        if self.st.replaying:
            return self.st.replay("rows", [table])["result"]
        self._live()
        n = super().rows(table)
        self.st.record({"kind": "rows", "args": [table], "result": n})
        return n

    def say(self, scenario, b, cid, text, assistance="discuss", task=None, scope=None, widen=None):
        replay = self.st.replaying  # the message POST is the first interaction of a say
        if self.requests >= self.max_requests:
            raise c3.StopRun(f"request bound {self.max_requests} reached")
        if not replay:
            if self.tokens_used + projection(self.cfg) > self.token_cap:
                raise c3.StopRun(f"token budget: {self.tokens_used} used; the next request could exceed {self.token_cap}")
            if self.st.allowance_left() < 1:
                day, used = self.st.today_used()
                raise Paused(f"daily allowance reached before {scenario}: {used} counted on Pacific day {day} "
                             f"(RPD {self.st.ck['rpd']}, reserve {self.st.ck['reserve']})")
            self.st.count_attempt()
        saved, limited = self.pause, None
        if replay:
            self.pause = 0
        try:
            rec = super().say(scenario, b, cid, text, assistance, task, scope, widen)
        except c3.RateLimited as x:  # the failed step stays recorded as failed and is never retried (R7)
            rec, limited = self.transcript[-1], x
        finally:
            self.pause = saved
        used, why = request_tokens(rec, self.cfg, self.fixture)
        self.tokens_used += used
        rec["budget_tokens"] = used
        if limited and not replay:
            raise Paused(f"429 at {scenario}: {limited}")
        why = why or payment_stop(rec)
        if why and not replay:
            raise c3.StopRun(why)
        return rec


class _FrozenDate(date):
    start = None

    @classmethod
    def today(cls):
        return date.fromisoformat(cls.start)


def script(e, args, log, data, cfg, probe):
    """The unchanged W1f-D scenarios, then the unknown-model probe (G10) as in the W1f-C runner."""
    d4.scenarios(e, args, log)
    if not probe:
        return

    def bad_server():  # only when the probe goes live; replayed probe steps need no server
        e.st.ck["probe_live"] = True
        e.st.save()
        e.s.stop()
        if cfg:
            (data / "runtime.json").write_text(json.dumps({**cfg, "model": "cw-eval-unknown-model"}))
        srv = Server(data)
        srv.data_dir = data
        e.s, e.c = srv, Client(srv)
        e.c.timeout = CLIENT_TIMEOUT_S
        e.c.login()

    if e.st.replaying or e.st.ck.get("probe_live"):
        e.before_live = bad_server
    else:
        bad_server()
    Z = e.ws({"name": "Failure probe (fictional)", "description": "FICTIONAL."})
    r = e.say("SF", Z, e.conv(Z), "Hello.")
    e.check("G10", "SF unknown model stored failed with provider error", r["status"] == "failed" and bool(r["error"]), r["error"])


def write_outputs(out, e, log, run, fixture, cfg, status, stopped):
    payloads = [json.loads(x) for x in log.read_text().splitlines()] if log.exists() else []
    (out / "transcript.json").write_text(json.dumps(e.transcript, indent=1, ensure_ascii=False))
    (out / "checks.json").write_text(json.dumps(e.checks, indent=1, ensure_ascii=False))
    (out / "payload_hashes.json").write_text(json.dumps([{"messages_sha256": p["messages_sha256"], "bytes": len(p["body"])}
                                                        for p in payloads], indent=1))
    usage = [t["usage"] for t in e.transcript if t.get("usage")]
    summary = {"run": run, "status": status, "fixture_dry_run": fixture, "stopped": stopped,
               "runtime_config": {k: v for k, v in cfg.items() if k in ("model", "reasoning_effort", "max_output_tokens", "max_context_kib")},
               "requests": e.requests, "budget_tokens": e.tokens_used, "checks_passed": sum(c["pass"] for c in e.checks),
               "checks_total": len(e.checks), "failed_checks": [c for c in e.checks if not c["pass"]],
               "tokens_in": sum(u.get("tokens_in") or 0 for u in usage), "tokens_out": sum(u.get("tokens_out") or 0 for u in usage),
               "latency_s": [u.get("wall_s") for u in usage if u.get("wall_s") is not None],
               "finish_reasons": [u.get("finish_reason") for u in usage],
               "runtime_failures": [t["scenario"] for t in e.transcript if t.get("status") == "failed" and t["scenario"] != "SF"],
               "max_context_bytes": max([t.get("context_bytes") or 0 for t in e.transcript] or [0]),
               "quota": e.st.ck["quota"], "external_usage": e.st.ck["external"], "sessions": e.st.ck["sessions"],
               "harness_today": e.st.ck["start_date"],
               "note": "FIXTURE DRY RUN: canned text, NOT AI, not evidence of capability" if fixture else
                       "Live run through the app's runtime adapter. Creative quality is scored blind (blind/scores.md)."}
    (out / "summary.json").write_text(json.dumps(summary, indent=1))
    (out / "scores.md").write_text(d4.score_sheet(run))
    return summary


def run_candidate(candidate, runtime_json, control_json, base, real_dir, pause, rpd, reserve=DEFAULT_RESERVE,
                  external=0, rerun_reason=None, fixture=False, resume=False, quota_verified=False,
                  clock=utc_now, head=git_head, probe=None):
    """Start a run, or resume a paused one (R3). One session = one server start on the persistent eval data dir."""
    base, probe = Path(base), (not fixture) if probe is None else probe
    ledger = load_ledger(base)
    mine = [r for r in ledger["runs"] if r["candidate"] == candidate]
    if resume:
        entry = next((r for r in reversed(mine) if r.get("status") == "paused"), None)
        if not entry:
            raise SystemExit(f"refusing: {candidate} has no paused run to resume")
        st = RunState(base / "raw" / entry["run"] / "state", clock)
        ck = st.ck
        if ck.get("pending"):
            raise SystemExit("refusing: an interaction was in flight when the last session ended; the state is uncertain "
                             "(founder decision: start a second run with --rerun-reason)")
        if pacific_day(clock()) <= ck["paused_day"]:
            raise SystemExit(f"refusing: the daily quota has not reset yet (paused on Pacific day {ck['paused_day']}; "
                             "RPD resets at midnight Pacific time)")
        if not quota_verified:
            raise SystemExit("refusing: pass --quota-verified after checking the AI Studio dashboard shows available quota")
        if not fixture and sha256_file(runtime_json) != ck["config_sha256"]:
            raise SystemExit("refusing: the runtime config file changed since the run started")
        if head() != ck["head"]:
            raise SystemExit("refusing: the code (git HEAD trees of cw/ and tests/) changed since the run started")
        cfg = json.loads((Path(st.dir) / "data" / "runtime.json").read_text()) if not fixture else {}
    else:
        if any(r.get("status") == "paused" for r in mine):
            raise SystemExit(f"refusing: {candidate} has a paused run; resume it instead")
        admit_run(ledger, candidate, rerun_reason)
        if type(rpd) is not int or rpd < 1 or type(reserve) is not int or reserve < 0 or rpd - reserve < 1:
            raise SystemExit("refusing: --rpd (the project's requests per day, from the dashboard) and --reserve must leave ≥ 1")
        cfg = {}
        if not fixture:
            cfg = json.loads(Path(runtime_json).expanduser().read_text())
            if cfg.get("data") != "fictional_only":
                raise SystemExit('refusing: the evaluation runtime.json must say "data": "fictional_only"')
            same_config(cfg, json.loads(Path(control_json).expanduser().read_text()))
        run = clock().strftime("%Y%m%dT%H%M%SZ") + ("-fixture-dry-run-" if fixture else "-live-") + candidate + \
            (f"-run{len(mine) + 1}" if mine else "")
        st = RunState(base / "raw" / run / "state", clock)
        st.dir.mkdir(parents=True)
        (st.dir / "data").mkdir()
        if not fixture:
            shutil.copy(Path(runtime_json).expanduser(), st.dir / "data" / "runtime.json")
        st.ck = {"candidate": candidate, "run": run, "status": "running", "rpd": rpd, "reserve": reserve, "quota": {},
                 "external": {}, "sessions": [], "pending": None, "paused_day": None, "head": head(),
                 "config_sha256": sha256_file(runtime_json) if not fixture else None,
                 "start_date": clock().date().isoformat(), "probe_live": False}
        st.save()
        entry = {"candidate": candidate, "run": run, "requests": 0, "tokens": 0, "status": "running", "stopped": None,
                 "rerun_reason": rerun_reason, "fixture": fixture}
        ledger["runs"].append(entry)
    run, data, log = entry["run"], st.dir / "data", st.dir / "payloads.jsonl"
    if not resume:  # the provider's daily quota is per project, not per run: carry today's attempts of earlier runs
        day = pacific_day(clock())
        prior = sum((r.get("quota") or {}).get(day, 0) + (r.get("external") or {}).get(day, 0)
                    for r in mine if r["run"] != run)
        if prior:
            st.ck["external"][day] = st.ck["external"].get(day, 0) + prior
    if external:
        day = pacific_day(clock())
        st.ck["external"][day] = st.ck["external"].get(day, 0) + int(external)
    iso = isolation_preflight(runtime_json, real_dir, tmp_root=st.dir)
    before = snapshot(real_dir)
    session = {"started": clock().isoformat(), "pacific_day": pacific_day(clock()), "resume": resume, "journal_at_start": len(st.journal)}
    st.ck["status"], st.ck["paused_day"] = "running", None
    st.save()
    saved_env = {k: os.environ.get(k) for k in ("CW_TEST_FIXTURE_RUNTIME", "CW_EVAL_PAYLOAD_LOG", "CW_TEST_FIXTURE_LOG")}
    os.environ["CW_EVAL_PAYLOAD_LOG"] = str(log)
    if fixture:  # the fixture is not AI and logs every request it receives (used to count model calls in tests)
        os.environ["CW_TEST_FIXTURE_RUNTIME"] = "1"
        os.environ["CW_TEST_FIXTURE_LOG"] = str(st.dir / "fixture_requests.jsonl")
    try:
        server = Server(data)
    finally:
        for k, val in saved_env.items():
            os.environ.pop(k, None) if val is None else os.environ.__setitem__(k, val)
    server.data_dir = data
    CompareEval.cfg, CompareEval.fixture = cfg or {"max_context_kib": 16, "max_output_tokens": 2048}, fixture
    e = CompareEval(server, base / "raw" / run, 0 if fixture else pause, st)
    real_date, d4.date, _FrozenDate.start = d4.date, _FrozenDate, st.ck["start_date"]  # R10
    status, stopped = "error", "harness error (unhandled exception; see the session log)"  # never 'complete' unless the script returns
    try:
        script(e, argparse.Namespace(fixture_dry_run=fixture), log, data, cfg, probe)
        status, stopped = "complete", None
    except Paused as x:
        status, stopped = "paused", None
        st.ck["paused_day"], st.ck["pause_reason"] = pacific_day(clock()), str(x)
    except Divergence as x:
        status, stopped = "broken", f"journal divergence: {x}"
    except c3.StopRun as x:
        status, stopped = "stopped", (f"stopped at a 429: {x}" if isinstance(x, c3.RateLimited) else f"stopped: {x}")
    except Exception as x:
        stopped = f"harness error: {type(x).__name__}: {str(x)[:200]}"
        raise
    finally:
        d4.date = real_date
        e.s.stop()
        pend = st.ck.get("pending") or {}
        if status == "error" and str((pend.get("args") or ["", ""])[1]).endswith("/messages"):
            e.tokens_used += projection(CompareEval.cfg)  # a model request was in flight: count it conservatively
        if cfg:
            (data / "runtime.json").write_text(json.dumps(cfg))  # undo the probe's unknown model
        session.update({"ended": clock().isoformat(), "status": status, "journal_at_end": len(st.journal),
                        "requests_total": e.requests})
        st.ck["sessions"].append(session)
        st.ck["status"] = status
        st.save()
        summary = write_outputs(base / "raw" / run, e, log, run, fixture, cfg, status, stopped or st.ck.get("pause_reason"))
        after = snapshot(real_dir)
        entry.update({"requests": e.requests, "tokens": e.tokens_used, "status": status, "stopped": stopped,
                      "checks_passed": summary["checks_passed"], "checks_total": summary["checks_total"],
                      "quota": st.ck["quota"], "external": st.ck["external"], "isolation": {**iso, "real_data_dir_unchanged": before == after}})
        if resume:
            ledger["runs"] = [entry if r["run"] == run else r for r in ledger["runs"]]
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
        if r.get("status", "complete") == "complete" and not r["stopped"]:
            latest[r["candidate"]] = r  # the latest complete run per candidate (paused, stopped or broken runs never)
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
    for name in ("run", "resume"):
        r = sub.add_parser(name)
        r.add_argument("--candidate", required=True, choices=["control", "challenger", "challenger-lite"])
        r.add_argument("--runtime-json", required=True)
        r.add_argument("--control-json", required=True)
        r.add_argument("--external-usage", type=int, default=0, help="requests already used today on this project outside the runner")
        r.add_argument("--pause", type=float, default=25.0)
        r.add_argument("--real-data-dir", default=str(REAL_DATA_DIR))
        r.add_argument("--base", default=str(COMPARE_DIR))
        if name == "run":
            r.add_argument("--rpd", type=int, required=True, help="the project's requests per day, read in the dashboard")
            r.add_argument("--reserve", type=int, default=DEFAULT_RESERVE)
            r.add_argument("--rerun-reason")
        else:
            r.add_argument("--quota-verified", action="store_true", help="the founder checked the dashboard after the reset")
    b = sub.add_parser("blind")
    b.add_argument("--base", default=str(COMPARE_DIR))
    dr = sub.add_parser("dry-run")
    dr.add_argument("--base", default=str(ROOT / "evidence" / "compare" / "w1f_e_fixture_dry_run"))
    dr.add_argument("--real-data-dir", default=str(REAL_DATA_DIR))
    a = ap.parse_args(argv)
    if a.cmd == "run":
        print(json.dumps(run_candidate(a.candidate, a.runtime_json, a.control_json, a.base, a.real_data_dir, a.pause, a.rpd,
                                       a.reserve, a.external_usage, a.rerun_reason)))
    elif a.cmd == "resume":
        print(json.dumps(run_candidate(a.candidate, a.runtime_json, a.control_json, a.base, a.real_data_dir, a.pause, None,
                                       external=a.external_usage, resume=True, quota_verified=a.quota_verified)))
    elif a.cmd == "blind":
        print(blind_export(a.base)[0])
    else:
        for cand in ("fixture-1", "fixture-2"):
            print(json.dumps(run_candidate(cand, None, None, a.base, a.real_data_dir, 0, rpd=1000, fixture=True)))
        print(blind_export(a.base)[0])


if __name__ == "__main__":
    main()
