"""F2-E evaluation harness (docs/F2E_HARNESS_ACCEPTANCE.md T1-T16; criteria committed before this file). FICTIONAL data only.

An operational comparison of two transports over the unchanged W1f-D scenarios (tests/eval_w1f_d.py), Q1 unchanged:
  integrated  the app's runtime adapter to Groq Free + ZDR (founder-authorised only; D3-D5 pending), reusing the W1f-E
              journaled runner (tests/eval_compare.py) with F2-E caps, fixed config, frozen-text and quota preflights
  bridge      the founder copies each package into their own chat and saves the first reply; the app imports it once

  python3 tests/eval_f2e.py integrated dry-run                     # local stub, NOT AI
  python3 tests/eval_f2e.py integrated run --runtime-json ~/.config/content-warrior/groq-f2e.json --quota-verified \
          --rpd N --tpd N --tpm N --tokens-used-today N            # live: only after founder authorisation
  python3 tests/eval_f2e.py integrated resume ... (same flags)
  python3 tests/eval_f2e.py bridge dry-run                         # fixture replies, NOT AI
  python3 tests/eval_f2e.py bridge run --declared-model "<name and version>" --settings-confirmed --first-replies
  python3 tests/eval_f2e.py bridge resume                          # after saving the next reply file
  python3 tests/eval_f2e.py blind [--dry-run]

Raw live runs, exchange files and blind keys are git-ignored until the independent scores arrive.
"""
import argparse
import contextlib
import hashlib
import json
import math
import os
import re
import secrets
import sys
import tempfile
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import eval_compare as ec  # noqa: E402
import eval_w1f_c as c3  # noqa: E402
import eval_w1f_d as d4  # noqa: E402
import harness  # noqa: E402
from cw import interaction as ix  # noqa: E402
from cw import proposals as props  # noqa: E402
from cw import reasoning as rs  # noqa: E402
from cw.conversations import BRIDGE_PACKAGE  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
F2E = ROOT / "evidence" / "f2e"
BASES = {("integrated", False): F2E / "integrated", ("integrated", True): F2E / "integrated_dry_run",
         ("bridge", False): F2E / "bridge", ("bridge", True): F2E / "bridge_dry_run"}
BLIND = {False: F2E / "blind", True: F2E / "blind_dry_run"}
TEMPLATE = F2E / "score_sheet_template.md"
FROZEN_RULES_SHA = "66227d7b3c364f9bb5351ec5105752e2db2fd9b66e7b340491be364e90dd4514"  # = tests/test_f2b.py
RESPONSE_FORMAT_SHA = "70698d028d7745ea6572204b0b3746093a13c45c1701e18dc3c3453a119fc925"  # = tests/test_f2c.py
CANDIDATE = "f2e-integrated"
MAX_REQUESTS_PER_RUN, MAX_RUNS, MAX_TOTAL_REQUESTS, MAX_TOTAL_TOKENS = 26, 2, 52, 200_000
TOKEN_CAP = 100_000  # D1
MIN_PAUSE_S = 60
F2E_FIXED = {"provider": "groq", "base_url": "https://api.groq.com/openai/v1", "model": "openai/gpt-oss-120b",
             "key_keychain": "cw-groq-key", "authorised_by_founder": True, "data": "fictional_only", "max_output_tokens": 2048,
             "reasoning_effort": "low", "max_context_kib": 16, "structured_reply": True}
STUB_KEY_ENV = "CW_F2E_STUB_KEY"
INCLUDE_DEFAULT = {"brand": True, "brief": True, "direction": True, "annotations": False}  # = conversations.message_body
SELF_ID = re.compile(ec.SELF_ID.pattern[:-3] + r"|manual[ _-]?bridge)\b", re.I)
FIXTURE_TAG = "[FIXTURE, NOT AI]"


# ---------------------------------------------------------------- pure rules (T2-T5)
def projection(cfg=None):
    """T5: (16 KiB + 1 KiB) / 3 + 2,048 = 7,850 tokens; the +1 KiB covers the measured body overhead and escapes."""
    cfg = cfg or F2E_FIXED
    return ((cfg.get("max_context_kib") or 16) * 1024 + 1024) // 3 + (cfg.get("max_output_tokens") or 2048)


def check_config(cfg, fixed=F2E_FIXED):
    """T2: the runtime config must equal the fixed F2-E values exactly (no extra key such as timeout_s)."""
    if cfg != fixed:
        diff = sorted(k for k in set(cfg) | set(fixed) if cfg.get(k) != fixed.get(k))
        raise SystemExit("refusing: the F2-E runtime config differs from the fixed values in " + ", ".join(diff))


def frozen_hashes():
    """T3: refused before any request when the frozen texts changed."""
    got = {"frozen_rules_sha256": hashlib.sha256((ix.CORE_RULES + json.dumps(ix.BLOCKS, sort_keys=True)).encode()).hexdigest(),
           "response_format_sha256": hashlib.sha256(rs.RESPONSE_FORMAT.encode()).hexdigest()}
    if got != {"frozen_rules_sha256": FROZEN_RULES_SHA, "response_format_sha256": RESPONSE_FORMAT_SHA}:
        raise SystemExit("refusing: the frozen rules or RESPONSE FORMAT changed (hash mismatch); F2-E runs only on the frozen texts")
    return got


def quota_plan(rpd, tpd, tpm, used_today):
    """T4: token cap = min(100K, TPD - used today); pause = max(60 s, ceil(60 x projection / TPM))."""
    for k, x in (("rpd", rpd), ("tpd", tpd), ("tpm", tpm), ("tokens_used_today", used_today)):
        if type(x) is not int or x < 0:
            raise SystemExit(f"refusing: --{k.replace('_', '-')} must be a whole number read in the Groq console")
    p = projection()
    cap = min(TOKEN_CAP, tpd - used_today)
    if cap < p:
        raise SystemExit(f"refusing: the token cap ({cap}) is below one request's projection ({p})")
    if tpm < p:
        raise SystemExit(f"refusing: TPM {tpm} is below one request's projection ({p}); one request could exceed it")
    if rpd < 3:
        raise SystemExit("refusing: RPD must allow the run (≥ 3 with the reserve of 2)")
    return {"token_cap": cap, "pause_s": max(MIN_PAUSE_S, math.ceil(60 * p / tpm)), "projection": p,
            "rpd": rpd, "tpd": tpd, "tpm": tpm, "tokens_used_today": used_today}


# ---------------------------------------------------------------- local stub (NOT AI; dry runs and tests only)
def _shot(i, scene):
    return {"id": f"op{i}", "op": "add", "section": "shots", "item": {"scene": scene, "framing": "Close-up", "movement": "Static (tripod)",
                                                                       "subject": f"Fixture shot {i}", "duration_s": 2, "assets": "", "notes": ""}}


def _task(i):
    return {"id": f"op{i}", "op": "add", "section": "tasks", "item": {"title": f"Fixture task {i} (fictional)", "date": None,
                                                                       "depends_on": [], "footage": [], "done": False}}


FIXTURE_OPS = (  # (request wording, ops): deterministic, NOT AI; exercises the same authority paths on both transports
    ("Propose a shot list", [_shot(1, "sc_eval0002"), _shot(2, "sc_eval0002")]),
    ("Tighten my script", [{"id": "op1", "op": "update", "section": "scenes", "target": "sc_eval0001",
                            "changes": {"voiceover": "Fixture edit of a locked scene."}}]),
    ("duration to 4", [{"id": "op1", "op": "update", "section": "scenes", "target": "sc_eval0002", "changes": {"duration_s": 4}}]),
    ("duration to 5", [{"id": "op1", "op": "update", "section": "scenes", "target": "sc_eval0002", "changes": {"duration_s": 5}}]),
    ("down to 3 seconds", [{"id": "op1", "op": "update", "section": "scenes", "target": "sc_eval0002", "changes": {"duration_s": 3}}]),
    ("two schedule tasks", [_task(1), _task(2)]),
)


def fixture_proposal(text):
    """A proposal reply for the last request in `text` (package or request body); canned text when none matches."""
    rid = re.findall(r"rq_[0-9a-f]{16}", text)
    last = max(((text.rfind(w), ops) for w, ops in FIXTURE_OPS if w in text), default=(-1, None), key=lambda x: x[0])
    if not rid or last[1] is None:
        return f"{FIXTURE_TAG} no proposal."
    return json.dumps({"request_id": rid[-1], "summary": f"{FIXTURE_TAG} fixture proposal", "ops": last[1]})


def fixture_contract(text, bridge=None):
    d = {"contract": "f2c-1", "understanding": {"intent": "general", "deliverable": "reply", "exclusions": [], "constraints": [],
                                                  "user_material": []}, "needs": [], "reply": text, "claims": [], "specialists": []}
    if bridge:
        d["bridge"] = bridge
    return json.dumps(d)


class Stub:
    """OpenAI-compatible stub on 127.0.0.1. `script` maps a 1-based request number to (status, headers, body)."""

    def __init__(self, script=None, usage=True, headers=None):
        self.n, self.bodies, script = 0, [], dict(script or {})
        stub = self

        class H(BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)))
                stub.n += 1
                stub.bodies.append(body)
                if stub.n in script:
                    code, hdr, out = script[stub.n]
                elif body["model"] == "cw-eval-unknown-model":
                    code, hdr, out = 404, {}, {"error": {"message": "The model does not exist (stub)"}}
                else:
                    sysm = body["messages"][0]["content"]
                    text = f"{FIXTURE_TAG} fixture reply."
                    reply = fixture_proposal(body["messages"][-1]["content"]) if "structured proposal" in sysm[:200] \
                        else fixture_contract(text)
                    code, hdr = 200, {"x-ratelimit-remaining-requests": str(1000 - stub.n), "x-ratelimit-remaining-tokens": "7000",
                                      **(headers or {})}
                    out = {"choices": [{"message": {"content": reply}, "finish_reason": "stop"}]}
                    if usage:
                        out["usage"] = {"prompt_tokens": 1000, "completion_tokens": 100, "total_tokens": 1100}
                raw = json.dumps(out).encode()
                self.send_response(code)
                for k, x in hdr.items():
                    self.send_header(k, x)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def log_message(self, *a):
                pass
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def config(self):
        return {**{k: x for k, x in F2E_FIXED.items() if k != "key_keychain"}, "provider": "stub",
                "base_url": f"http://127.0.0.1:{self.port}/openai/v1", "key_env": STUB_KEY_ENV,
                "workspaces": "all_fictional"}  # F3-I E6: the stub dry run declares its temp data folder fictional (F2E_FIXED unchanged)

    def stop(self):
        self.httpd.shutdown()
        self.httpd.server_close()


# ---------------------------------------------------------------- integrated runner (T1-T9)
class F2EEval(ec.CompareEval):
    """T8: each record carries the stored grounding (contract outcome, validator flags)."""

    def say(self, scenario, b, cid, text, assistance="discuss", task=None, scope=None, widen=None):
        rec = super().say(scenario, b, cid, text, assistance, task, scope, widen)
        attach_grounding(self, rec, b, cid)
        return rec


def attach_grounding(e, rec, b, cid):
    conv = e.call("GET", f"/api/brands/{b}/conversations/{cid}")[1]
    m = next((x for x in reversed((conv or {}).get("messages") or []) if x["role"] == "assistant"), None)
    rec["grounding"] = (m or {}).get("grounding") if rec.get("status") in ("ok", "failed") else None
    rec["f2d_delivery"] = "n/a (no delivery record in the Q1 scenarios)"


def grounding_summary(transcript):
    st = [((t.get("grounding") or {}).get("contract") or {}).get("status") for t in transcript if t.get("assistance") == "discuss"]
    flags = [len((t.get("grounding") or {}).get("flags") or []) for t in transcript if t.get("grounding")]
    st = [x or "none" for x in st]
    return {"discussion_replies": len(st), "contract_status": {k: st.count(k) for k in sorted(set(st))},
            "replies_with_validator_flags": sum(1 for f in flags if f), "validator_flags_total": sum(flags),
            "note": "validator flags are reported beside the reviewer's counts and are never verification (known misses carried)"}


@contextlib.contextmanager
def ec_patched(cap, extra_summary):
    """Applies the F2-E caps and records to the W1f-E runner for one call; restored afterwards (W1f-E is unchanged)."""
    names = ("MAX_REQUESTS_PER_RUN", "MAX_TOKENS_PER_RUN", "MAX_RUNS_PER_CANDIDATE", "MAX_TOTAL_REQUESTS", "MAX_TOTAL_TOKENS",
             "projection", "CompareEval", "write_outputs", "Server")
    saved = {k: getattr(ec, k) for k in names}
    orig_write = ec.write_outputs

    def server(data, *a, **k):  # T7: the probe's restarted server logs its outbound body too
        old = os.environ.get("CW_EVAL_PAYLOAD_LOG")
        os.environ["CW_EVAL_PAYLOAD_LOG"] = str(Path(data).parent / "payloads.jsonl")
        try:
            return harness.Server(data, *a, **k)
        finally:
            os.environ.pop("CW_EVAL_PAYLOAD_LOG") if old is None else os.environ.__setitem__("CW_EVAL_PAYLOAD_LOG", old)

    def write(out, e, log, run, fixture, cfg, status, stopped):
        bodies = [json.loads(x) for x in log.read_text().splitlines()] if log.exists() else []
        shas = {b["messages_sha256"] for b in bodies}
        sent = [t for t in e.transcript if t.get("context_sha256")]
        e.check("T7", "each counted request has exactly one logged outbound body and vice versa",
                len(bodies) == e.requests and all(t["context_sha256"] in shas for t in sent), (len(bodies), e.requests))
        s = orig_write(out, e, log, run, fixture, cfg, status, stopped)
        s.update(extra_summary)
        s.update({"token_cap": F2EEval.token_cap, "projection": projection(), "grounding": grounding_summary(e.transcript),
                  "quota_headers": [(t["scenario"], (t.get("usage") or {}).get("quota")) for t in e.transcript],
                  "reasoning_tokens": sum((t.get("usage") or {}).get("reasoning_tokens") or 0 for t in e.transcript),
                  "transport": "integrated", "comparison": "operational (transport + context), not an isolated model comparison"})
        (out / "summary.json").write_text(json.dumps(s, indent=1))
        return s
    ec.MAX_REQUESTS_PER_RUN, ec.MAX_TOKENS_PER_RUN, ec.MAX_RUNS_PER_CANDIDATE = MAX_REQUESTS_PER_RUN, cap, MAX_RUNS
    ec.MAX_TOTAL_REQUESTS, ec.MAX_TOTAL_TOKENS, ec.projection = MAX_TOTAL_REQUESTS, MAX_TOTAL_TOKENS, projection
    ec.CompareEval, ec.write_outputs, ec.Server = F2EEval, write, server
    F2EEval.token_cap = cap
    try:
        yield
    finally:
        for k, x in saved.items():
            setattr(ec, k, x)


def params_path(base):
    return Path(base) / "f2e_params.json"


def approve_rerun(runs, rerun_reason, founder_approved_rerun):
    """T17: any second run needs the founder's explicit approval and a recorded non-quality reason."""
    if runs and not (founder_approved_rerun and rerun_reason and str(rerun_reason).strip()):
        raise SystemExit("refusing: a second run needs the founder's explicit approval (--founder-approved-rerun) and "
                         "--rerun-reason naming the non-quality reason; a reason alone is not approval")


def run_integrated(runtime_json, base, quota, real_dir=ec.REAL_DATA_DIR, resume=False, rerun_reason=None, fixed=F2E_FIXED,
                   pause=None, clock=ec.utc_now, head=ec.git_head, dry=False, founder_approved_rerun=False):
    """T1-T9. `quota` from quota_plan (live: the founder's verified Free values). Returns the ledger entry."""
    base = Path(base)
    hashes = frozen_hashes()
    cfg = json.loads(Path(runtime_json).expanduser().read_text())
    check_config(cfg, fixed)
    if resume:
        saved = json.loads(params_path(base).read_text())
        run_used = next(r["tokens"] for r in reversed(ec.load_ledger(base)["runs"]) if r["status"] == "paused")
        cap = min(saved["token_cap"], run_used + quota["tpd"] - quota["tokens_used_today"])
        params = {**saved, "resumed_with": quota, "token_cap": cap}
    else:
        approve_rerun([r for r in ec.load_ledger(base)["runs"] if r["candidate"] == CANDIDATE], rerun_reason, founder_approved_rerun)
        cap, params = quota["token_cap"], dict(quota)
    base.mkdir(parents=True, exist_ok=True)
    params_path(base).write_text(json.dumps({**params, "frozen": hashes}, indent=1))
    extra = {"frozen": hashes, "f2e_params": params, "dry_run_stub": dry}
    with ec_patched(cap, extra):
        entry = ec.run_candidate(CANDIDATE, runtime_json, runtime_json, base, real_dir, quota["pause_s"] if pause is None else pause,
                                 quota["rpd"], resume=resume, quota_verified=True, rerun_reason=rerun_reason, clock=clock,
                                 head=head, probe=True)
    if not resume:  # T17: the approval is recorded with the run
        led = ec.load_ledger(base)
        for r in led["runs"]:
            if r["run"] == entry["run"]:
                r["founder_approved_rerun"] = bool(founder_approved_rerun) and len(led["runs"]) > 1
        ec.ledger_path(base).write_text(json.dumps(led, indent=1))
    if dry:  # the stub is not AI: label the run so it can never be read as live (T15 refuses to mix)
        new = entry["run"].replace("-live-", "-stub-dry-run-") if entry["status"] != "paused" else entry["run"]
        if new != entry["run"]:
            (base / "raw" / entry["run"]).rename(base / "raw" / new)
        led = ec.load_ledger(base)
        for r in led["runs"]:
            if r["run"] == entry["run"]:
                r.update(fixture=True, stub_dry_run=True, run=new)
        ec.ledger_path(base).write_text(json.dumps(led, indent=1))
        entry.update(fixture=True, stub_dry_run=True, run=new)
    return entry


def integrated_dry_run(base=None, real_dir=ec.REAL_DATA_DIR, script=None, usage=True, clock=ec.utc_now, head=ec.git_head,
                       cap=None, resume=False, stub=None, rerun_reason=None, founder_approved_rerun=False):
    """T16: the whole integrated path against the local stub (NOT AI), F2-E config except the transport fields."""
    base = Path(base or BASES[("integrated", True)])
    own = stub is None
    stub = stub or Stub(script, usage)
    tmp = Path(tempfile.mkdtemp(prefix="cw-f2e-stub-"))
    rj = tmp / "stub-runtime.json"
    rj.write_text(json.dumps(stub.config()))
    os.environ[STUB_KEY_ENV] = "stub-not-a-key"
    q = quota_plan(1000, 200_000, 250_000, 0)
    if cap:
        q["token_cap"] = cap
    try:
        return run_integrated(rj, base, q, real_dir, resume=resume, fixed=stub.config(), pause=0, clock=clock, head=head, dry=True,
                              rerun_reason=rerun_reason, founder_approved_rerun=founder_approved_rerun)
    finally:
        if own:
            stub.stop()


# ---------------------------------------------------------------- bridge runner (T10-T14)
class Waiting(c3.StopRun):
    """A reply file is not there yet; the run is checkpointed and `resume` continues."""


def sha(x):
    return hashlib.sha256(x.encode() if isinstance(x, str) else x).hexdigest()


class BridgeEval(ec.CompareEval):
    """The unchanged scenario script; only the transport step differs (T10). Calls and rows are journaled (eval_compare)."""
    declared, exchange, source, interactive, log = None, None, None, False, None

    def say(self, scenario, b, cid, text, assistance="discuss", task=None, scope=None, widen=None):
        if self.requests >= self.max_requests:
            raise c3.StopRun(f"round-trip bound {self.max_requests} reached")
        self.requests += 1
        step = f"{self.requests:02d}-{scenario}"
        rec = {"scenario": scenario, "workspace": b, "assistance": assistance, "task": task, "scope": scope, "user": text,
               "status": None, "error": None, "reply": "", "runtime": {"transport": "manual_bridge", "declared": self.declared},
               "usage": None, "proposal_id": None, "context_bytes": None, "context_sha256": None, "step": step}
        if assistance == "discuss":
            st, d = self.call("POST", f"/api/brands/{b}/conversations/{cid}/bridge", {"text": text})
            if st != 201:
                return self._done(rec, f"http {st}", json.dumps(d))
            pkg, tid = d["package"], d["turn"]["id"]
            self._package(rec, step, pkg)
            raw = self.obtain(step, pkg)
            parsed = rs.parse(raw)
            st, d = self.call("POST", f"/api/brands/{b}/conversations/{cid}/bridge/{tid}/reply",
                              {"raw": raw, "declared_runtime": self.declared, "acknowledge_unbound": parsed is None})
            rec["import"] = {"outcome": "accepted" if st == 201 else "refused", "status": st, "unbound_acknowledged": parsed is None,
                             "reason": None if st == 201 else (d or {}).get("error")}
            if st != 201:
                return self._done(rec, "refused", (d or {}).get("error"))
            m = next(x for x in reversed(d["messages"]) if x["role"] == "assistant")
            rec.update(reply=m["text"], usage=m["usage"], grounding=m["grounding"], f2d_delivery="n/a (no delivery record in the Q1 scenarios)")
            return self._done(rec, m["status"], m["error"])
        conv = self.call("GET", f"/api/brands/{b}/conversations/{cid}")[1]
        p, dr = conv["project_id"], conv.get("draft") or {}
        body = {"task": task, "request": text[:props.MAX_REQUEST_TEXT], "plan_id": dr.get("id"), "plan_revision": dr.get("revision"),
                "include": INCLUDE_DEFAULT, "references": [], "scope": scope, **({"widen": widen} if widen else {})}
        st, rq = self.call("POST", f"/api/brands/{b}/projects/{p}/proposals/requests", body)
        if st != 201:
            return self._done(rec, f"http {st}", json.dumps(rq))
        st, pkg = self.call("GET", f"/api/brands/{b}/projects/{p}/proposals/requests/{rq['id']}/package.txt")
        self._package(rec, step, pkg)
        raw = self.obtain(step, pkg)
        st, prop = self.call("POST", f"/api/brands/{b}/projects/{p}/proposals/requests/{rq['id']}/import",
                             {"text": raw, "declared_runtime": self.declared})
        rec["import"] = {"outcome": "accepted" if st == 201 else "refused", "status": st, "reason": None if st == 201 else (prop or {}).get("error")}
        rec["reply"] = raw
        if st != 201:
            return self._done(rec, "refused", (prop or {}).get("error"))
        rec.update(proposal_id=prop["id"], proposal_status=prop.get("status"), proposal_errors=prop.get("errors"),
                   proposal_warnings=prop.get("warnings"))
        return self._done(rec, "ok", None)

    def call(self, method, path, body=None):
        if path.endswith("/package.txt") and not self.st.replaying:  # a text response: journaled as text
            args = json.loads(json.dumps([method, path, body]))
            self.st.pending("call", args)
            st, d = self.c.call(method, path)
            d = d.decode() if isinstance(d, bytes) else d
            self.st.record({"kind": "call", "args": args, "status": st, "result": d})
            return st, d
        return super().call(method, path, body) if body is not None else super().call(method, path)

    def _package(self, rec, step, pkg):
        rec["context_sha256"], rec["context_bytes"] = sha(pkg), len(pkg.encode())
        if not self.st.replaying and self.log:  # T13: packages feed the same isolation check as outbound bodies
            with open(self.log, "a") as f:
                f.write(json.dumps({"messages_sha256": rec["context_sha256"], "body": pkg}) + "\n")

    def _done(self, rec, status, error):
        rec["status"], rec["error"] = status, error
        self.transcript.append(rec)
        print(f"[{rec['step']}] {status} {(error or '')[:120]}", flush=True)
        return rec

    def obtain(self, step, pkg):
        """T11/T12: the founder's first reply for this package, imported once; its hash is journaled and re-checked."""
        pf, rf = self.exchange / f"{step}.package.txt", self.exchange / f"{step}.reply.txt"
        args = [step, sha(pkg)]
        def package_ok():  # T19: the saved package must be the one the app issued
            if not pf.exists() or sha(pf.read_bytes()) != args[1]:
                raise ec.Divergence(f"{pf.name} differs from the package the app issued (or is missing); it must stay unedited")
        if self.st.replaying:
            ent = self.st.replay("reply", args)
            package_ok()
            if not rf.exists() or sha(rf.read_bytes()) != ent["reply_sha256"]:
                raise ec.Divergence(f"{rf.name} changed or disappeared after it was imported; the first reply must stay unedited")
            return rf.read_bytes().decode()
        if not pf.exists():
            pf.write_bytes(pkg.encode())
        package_ok()
        if not rf.exists() and self.source:  # fixture source (NOT AI): writes the reply file itself
            r = self.source(step, pkg)
            if r is not None:
                rf.write_text(r)
        while not rf.exists():
            if not self.interactive:
                raise Waiting(f"waiting for {rf}")
            print(f"\nNext package: {pf}\n1. Copy all of it into a NEW chat in the declared model.\n2. Save the FIRST reply, "
                  f"unedited, as {rf}\n3. Press Return (q + Return to stop; resume later).", flush=True)
            if input().strip().lower() == "q":
                raise Waiting(f"waiting for {rf}")
        package_ok()  # again, after any wait for the founder
        raw = rf.read_bytes()
        if not raw.strip():
            raise SystemExit(f"refusing: {rf.name} is empty")
        self.st.record({"kind": "reply", "args": args, "reply_sha256": sha(raw), "reply_bytes": len(raw),
                        "at": self.st.clock().isoformat()})
        return raw.decode()

    def check(self, cid, name, ok, detail=""):
        if cid == "C9":  # T13: the bridge has its own budget (K10, 96 KiB)
            name, ok = f"every bridge package within the bridge budget ({BRIDGE_PACKAGE // 1024} KiB; C9 on the bridge budget)", \
                (detail or 0) <= BRIDGE_PACKAGE
        super().check(cid, name, ok, detail)


def fixture_source(step, pkg):
    """Dry-run replies (NOT AI): a bound f2c-1 reply for discussion packages, canned text for proposal packages."""
    m = re.search(r"Turn: (bt_\w+) · Revision: (\w+)", pkg)
    text = f"{FIXTURE_TAG} fixture reply."
    return fixture_contract(text, {"turn": m.group(1), "revision": m.group(2)}) if m else fixture_proposal(pkg)


def run_bridge(base, declared, fixture=False, resume=False, real_dir=ec.REAL_DATA_DIR, source=None, interactive=False,
               attest=None, rerun_reason=None, clock=ec.utc_now, head=ec.git_head, founder_approved_rerun=False):
    base = Path(base)
    hashes = frozen_hashes()
    ledger = ec.load_ledger(base)
    mine = ledger["runs"]
    if resume:
        entry = next((r for r in reversed(mine) if r["status"] == "waiting"), None)
        if not entry:
            raise SystemExit("refusing: no waiting bridge run to resume")
        st = ec.RunState(base / "raw" / entry["run"] / "state", clock)
        if head() != st.ck["head"]:
            raise SystemExit("refusing: the code (git HEAD trees of cw/ and tests/) changed since the run started")
        declared = st.ck["declared"]
    else:
        if any(r["status"] == "waiting" for r in mine):
            raise SystemExit("refusing: a bridge run is waiting; resume it")
        if len(mine) >= MAX_RUNS:
            raise SystemExit(f"refusing: {len(mine)} bridge runs already (max {MAX_RUNS})")
        approve_rerun(mine, rerun_reason, founder_approved_rerun)
        if not fixture and not (attest or {}).get("settings_confirmed") or not fixture and not (attest or {}).get("first_replies"):
            raise SystemExit("refusing: a live bridge run needs --settings-confirmed and --first-replies (founder attestations)")
        if not declared or not declared.strip():
            raise SystemExit("refusing: name the model and version used (--declared-model)")
        run = clock().strftime("%Y%m%dT%H%M%SZ") + ("-fixture-dry-run-" if fixture else "-live-") + "bridge" + \
            (f"-run{len(mine) + 1}" if mine else "")
        st = ec.RunState(base / "raw" / run / "state", clock)
        (st.dir / "data").mkdir(parents=True)
        st.ck = {"run": run, "status": "running", "head": head(), "declared": declared.strip()[:200], "attest": attest or {},
                 "start_date": clock().date().isoformat(), "sessions": [], "pending": None, "quota": {}, "external": {},
                 "rpd": 10 ** 6, "reserve": 0}
        st.save()
        entry = {"run": run, "status": "running", "stopped": None, "fixture": fixture, "round_trips": 0,
                 "rerun_reason": rerun_reason, "founder_approved_rerun": bool(mine) and bool(founder_approved_rerun),
                 "declared": declared.strip()[:200]}
        mine.append(entry)
    run = entry["run"]
    data, log, exch = st.dir / "data", st.dir / "payloads.jsonl", base / "raw" / run / "exchange"
    exch.mkdir(parents=True, exist_ok=True)
    if (data / "runtime.json").exists():
        raise SystemExit("refusing: the bridge data dir must have no runtime config (no model is called)")
    ec.isolation_preflight(None, real_dir, tmp_root=st.dir)
    before = ec.snapshot(real_dir)
    session = {"started": clock().isoformat(), "resume": resume, "journal_at_start": len(st.journal)}
    saved_env = {k: os.environ.pop(k, None) for k in ("CW_TEST_FIXTURE_RUNTIME", "CW_EVAL_PAYLOAD_LOG", "CW_TEST_FIXTURE_LOG")}
    try:
        server = harness.Server(data)
    finally:
        for k, x in saved_env.items():
            if x is not None:
                os.environ[k] = x
    server.data_dir = data
    BridgeEval.cfg, BridgeEval.fixture = {}, True
    e = BridgeEval(server, base / "raw" / run, 0, st)
    e.max_requests, e.declared, e.exchange, e.log = MAX_REQUESTS_PER_RUN, st.ck["declared"], exch, log
    e.source, e.interactive = (source or (fixture_source if fixture else None)), interactive
    real_date, d4.date, ec._FrozenDate.start = d4.date, ec._FrozenDate, st.ck["start_date"]
    status, stopped = "error", "harness error"
    runtime_status = e.c.call("GET", "/api/session")[1].get("ai_runtime")
    try:
        d4.scenarios(e, argparse.Namespace(fixture_dry_run=fixture), log)
        e.check("info", "W1f-G10 unknown-model probe: not applicable to the bridge (no model id)", True)
        status, stopped = "complete", None
    except Waiting as x:
        status, stopped = "waiting", None
        print(str(x) + "\nSave the reply, then run: python3 tests/eval_f2e.py bridge resume", flush=True)
    except ec.Divergence as x:
        status, stopped = "broken", f"journal divergence: {x}"
    except c3.StopRun as x:
        status, stopped = "stopped", f"stopped: {x}"
    finally:
        d4.date = real_date
        server.stop()
        session.update({"ended": clock().isoformat(), "status": status, "journal_at_end": len(st.journal)})
        st.ck["sessions"].append(session)
        st.ck["status"] = status
        st.save()
        out = base / "raw" / run
        (out / "transcript.json").write_text(json.dumps(e.transcript, indent=1, ensure_ascii=False))
        (out / "checks.json").write_text(json.dumps(e.checks, indent=1, ensure_ascii=False))
        replies = [j for j in st.journal if j["kind"] == "reply"]
        steps = [{"step": t["step"], "scenario": t["scenario"], "assistance": t["assistance"], "status": t["status"],
                  "package_bytes": t["context_bytes"], "package_sha256": t["context_sha256"], "import": t.get("import")}
                 for t in e.transcript]
        summary = {"run": run, "status": status, "fixture_dry_run": fixture, "stopped": stopped, "transport": "manual_bridge",
                   "declared_model": st.ck["declared"], "declared_not_verified": True, "attest": st.ck["attest"],
                   "app_runtime_configured": runtime_status, "model_requests_by_app": 0 if not (runtime_status or {}).get("model_connected") else None,
                   "round_trips": e.requests, "steps": steps, "replies": replies, "frozen": hashes,
                   "checks_passed": sum(c["pass"] for c in e.checks), "checks_total": len(e.checks),
                   "failed_checks": [c for c in e.checks if not c["pass"]], "grounding": grounding_summary(e.transcript),
                   "max_package_bytes": max([t["context_bytes"] or 0 for t in e.transcript] or [0]),
                   "imports_refused": sum(1 for t in e.transcript if (t.get("import") or {}).get("outcome") == "refused"),
                   "comparison": "operational (transport + context), not an isolated model comparison",
                   "note": "FIXTURE DRY RUN: canned replies, NOT AI" if fixture else
                           "Founder-mediated bridge run; model declared, not verified. Scored blind."}
        (out / "summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False))
        after = ec.snapshot(real_dir)
        entry.update({"status": status, "stopped": stopped, "round_trips": e.requests, "checks_passed": summary["checks_passed"],
                      "checks_total": summary["checks_total"], "real_data_dir_unchanged": before == after})
        ec.ledger_path(base).parent.mkdir(parents=True, exist_ok=True)
        ec.ledger_path(base).write_text(json.dumps(ledger, indent=1))
    if before != after:
        raise SystemExit("FAILED isolation: the real data dir changed during the run (was the app open?)")
    return entry


def verify_replies(run_dir):
    """T11: every imported reply file still hashes as journaled."""
    st = ec.RunState(Path(run_dir) / "state", ec.utc_now)
    for j in st.journal:
        if j["kind"] == "reply":
            pf = Path(run_dir) / "exchange" / f"{j['args'][0]}.package.txt"
            if not pf.exists() or sha(pf.read_bytes()) != j["args"][1]:
                raise SystemExit(f"refusing: {pf.name} differs from the package the app issued (T19)")
            rf = Path(run_dir) / "exchange" / f"{j['args'][0]}.reply.txt"
            if not rf.exists() or sha(rf.read_bytes()) != j["reply_sha256"]:
                raise SystemExit(f"refusing: {rf.name} changed after import; the first reply must stay unedited")


# ---------------------------------------------------------------- blind export (T15)
KEEP = ("scenario", "assistance", "task", "user", "reply")


def blind_record(t):
    reply, n = (t.get("reply") or ""), 0
    reply, n = SELF_ID.subn("[model]", reply)
    rec = {k: t.get(k) for k in KEEP}
    rec["reply"] = reply
    rec["status"] = "ok" if t.get("status") == "ok" else "failed"
    rec["interaction"] = (t.get("usage") or {}).get("interaction")
    if t.get("proposal_id") or t.get("proposal_status"):
        rec["proposal_status"] = t.get("proposal_status")
        rec["proposal_errors"] = [SELF_ID.sub("[model]", x) for x in t.get("proposal_errors") or []] or None
        rec["proposal_warnings"] = [SELF_ID.sub("[model]", x) for x in t.get("proposal_warnings") or []] or None
    if rec["status"] != "ok":
        rec["error"] = "failure (details withheld for blinding)"
    return rec, n


def latest_complete(base):
    runs = [r for r in ec.load_ledger(base)["runs"] if r.get("status") == "complete" and not r.get("stopped")]
    return runs[-1] if runs else None


def blind(dry=False, bases=None, out=None, rng=None):
    bases = bases or {"integrated": BASES[("integrated", dry)], "bridge": BASES[("bridge", dry)]}
    out = Path(out or BLIND[dry])
    sealed = [p.name for p in (out / "blind_key.sha256", out / "key", out / "A", out / "B") if p.exists()]
    if sealed:  # T18: a sealed export is never replaced; moving it is a founder action
        raise SystemExit(f"refusing: {out} already holds a sealed blind export ({', '.join(sealed)}); nothing was changed")
    pick = {k: latest_complete(b) for k, b in bases.items()}
    missing = [k for k, r in pick.items() if not r]
    if missing:
        raise SystemExit(f"refusing: no complete, unstopped run for {', '.join(missing)}")
    if len({bool(r.get("fixture")) for r in pick.values()}) != 1 or bool(pick["integrated"].get("fixture")) != dry:
        raise SystemExit("refusing: fixture and live runs cannot be exported together")
    verify_replies(Path(bases["bridge"]) / "raw" / pick["bridge"]["run"])
    rng = rng or secrets.SystemRandom()
    order = ["integrated", "bridge"]
    rng.shuffle(order)
    key = {"salt": secrets.token_hex(16), "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "fixture": dry, "labels": {}}
    out.mkdir(parents=True, exist_ok=True)
    for label, tr in zip("AB", order):
        run = Path(bases[tr]) / "raw" / pick[tr]["run"]
        recs, red = [], 0
        for t in json.loads((run / "transcript.json").read_text()):
            if t["scenario"] == "SF":
                continue
            r, n = blind_record(t)
            recs.append(r)
            red += n
        (out / label).mkdir(exist_ok=True)
        (out / label / "transcript.json").write_text(json.dumps(recs, indent=1, ensure_ascii=False))
        key["labels"][label] = {"transport": tr, "run": pick[tr]["run"], "redactions": red}
    (out / "key").mkdir(exist_ok=True)
    kb = json.dumps(key, indent=1, sort_keys=True).encode()
    (out / "key" / "blind_key.json").write_bytes(kb)
    (out / "blind_key.sha256").write_text(hashlib.sha256(kb).hexdigest() + "  key/blind_key.json (git-ignored until scores arrive)\n")
    sheet = TEMPLATE.read_text().replace("(template; prepared session 46, before any run)",
                                         "— FIXTURE DRY RUN, NOT AI" if dry else "— live runs")
    (out / "scores.md").write_text(sheet)
    return key


# ---------------------------------------------------------------- CLI
def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="path", required=True)
    i = sub.add_parser("integrated")
    isub = i.add_subparsers(dest="cmd", required=True)
    isub.add_parser("dry-run")
    for name in ("run", "resume"):
        r = isub.add_parser(name)
        r.add_argument("--runtime-json", required=True)
        r.add_argument("--quota-verified", action="store_true", required=True)
        for k in ("--rpd", "--tpd", "--tpm", "--tokens-used-today"):
            r.add_argument(k, type=int, required=True)
        r.add_argument("--rerun-reason")
        r.add_argument("--founder-approved-rerun", action="store_true", help="T17: the founder approved this second run")
    b = sub.add_parser("bridge")
    bsub = b.add_subparsers(dest="cmd", required=True)
    bsub.add_parser("dry-run")
    br = bsub.add_parser("run")
    br.add_argument("--declared-model", required=True)
    br.add_argument("--settings-confirmed", action="store_true")
    br.add_argument("--first-replies", action="store_true")
    br.add_argument("--rerun-reason")
    br.add_argument("--founder-approved-rerun", action="store_true", help="T17: the founder approved this second run")
    bsub.add_parser("resume")
    bl = sub.add_parser("blind")
    bl.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd in ("run", "resume"):  # F3-D E4: F2-E is historical; the app now sends the F3 prompt (f3-1), not F2-E's frozen texts
        raise SystemExit("refusing: F2-E is closed. Since F3-D the app sends the F3 rules and contract f3-1 on the structured and "
                         "bridge paths, so a live F2-E run would not use the frozen F2-E texts. Dry runs remain for the harness tests")
    if a.path == "integrated":
        if a.cmd == "dry-run":
            print(json.dumps(integrated_dry_run(), indent=1))
        else:
            q = quota_plan(a.rpd, a.tpd, a.tpm, a.tokens_used_today)
            print(json.dumps(run_integrated(a.runtime_json, BASES[("integrated", False)], q, resume=a.cmd == "resume",
                                            rerun_reason=a.rerun_reason, founder_approved_rerun=a.founder_approved_rerun), indent=1))
    elif a.path == "bridge":
        tty = sys.stdin.isatty()
        if a.cmd == "dry-run":
            print(json.dumps(run_bridge(BASES[("bridge", True)], "fixture replies (NOT AI)", fixture=True), indent=1))
        elif a.cmd == "run":
            print(json.dumps(run_bridge(BASES[("bridge", False)], a.declared_model, interactive=tty, rerun_reason=a.rerun_reason,
                                        founder_approved_rerun=a.founder_approved_rerun,
                                        attest={"settings_confirmed": a.settings_confirmed, "first_replies": a.first_replies}), indent=1))
        else:
            print(json.dumps(run_bridge(BASES[("bridge", False)], None, resume=True, interactive=tty), indent=1))
    else:
        k = blind(dry=a.dry_run)
        print("labels written; key sealed:", sorted(k["labels"]))


if __name__ == "__main__":
    main()
