"""F3-H.1 automated evaluation runner (docs/F3H1_ACCEPTANCE.md J0-J14, M1-M14; criteria committed first).

Drives the F3-F harness (tests/eval_f3f.py, reused unchanged: chain, caps, sittings, expiry, imports, C1-C12 checks, stops,
app results, exports) with an inference adapter instead of the founder's copy-and-paste. Console and log show ids, counts and
statuses only; content stays in <run>/exchange and <run>/sealed.

  python3 -I autoeval/eval_f3h.py sample  --run-dir DIR --synthetic                       # public sample, synthetic (NOT AI)
  python3 -I autoeval/eval_f3h.py sample  --run-dir DIR --config autoeval/ollama.json     # public sample, local model
  python3 -I autoeval/eval_f3h.py probe   --config autoeval/ollama.json                   # model identity only, no inference
  python3 -I autoeval/eval_f3h.py resume  --run-dir DIR [--config CFG | --synthetic] [--workspaces WS --scenarios SC]
  python3 -I autoeval/eval_f3h.py verify  --run-dir DIR                                   # chain, files, captures, manifest
  python3 -I autoeval/eval_f3h.py start   --mode q2 --workspaces WS --scenarios SC --run-dir DIR --config CFG \
                                          --authorisation "<founder authorisation reference>"   # separately authorised only
"""
import argparse
import hashlib
import json
import os
import resource
import statistics
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))
import eval_compare as ec  # noqa: E402
import eval_f3f as F  # noqa: E402
import providers as P  # noqa: E402

from eval_f3f import EndSitting, ItemIncomplete, Refusal, Stop, canon, iso, sha  # noqa: E402

Q2_AUTO_REGISTRY = ROOT / "evidence" / "f3h" / "q2_auto_runs.json"
MAX_ATTEMPTS, MAX_CONSECUTIVE_FAILURES = 3, 5          # M6
FAILED = ("unavailable", "timeout", "error", "interrupted")
MANIFEST_SCHEMA = "f3h-manifest-1"
SAMPLE_PROVIDER_NAME = "sample-fixture-script"


def auto_head():
    """M1: the F3-F fingerprint (cw/, tests/) plus this runner's own tree and an uncommitted marker."""
    def git(*a):
        return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, timeout=10).stdout.strip()
    try:
        tree = git("rev-parse", "HEAD:autoeval") or "none"
        dirty = git("status", "--porcelain", "--", "autoeval")
    except (OSError, subprocess.SubprocessError):
        return ec.git_head() + " autoeval:unknown"
    return ec.git_head() + " autoeval:" + tree + (" +uncommitted:" + hashlib.sha256(dirty.encode()).hexdigest()[:12] if dirty else "")


def sample_script(req):
    """Synthetic sample replies (NOT AI): the F3-F fixture replies, which know the public sample's expectations."""
    c = req.context
    return F.fixture_source(c["run"], c["pend"], req.prompt, c["it"], c["t"])


def synthetic_sample():
    return P.SyntheticProvider(sample_script, name=SAMPLE_PROVIDER_NAME)


def qualification(genuine):
    if not genuine:
        return "ineligible (synthetic provider, NOT AI)"
    return "not assessed: F3-H.1 is infrastructure only; app rows only, reviewer scoring and separate authorisation required"


class AutoRun(F.Run):
    def __init__(self, run_dir, ws_path, sc_path, mode=None, provider=None, authorisation=None, **kw):
        kw.pop("source", None)
        kw.pop("interactive", None)
        super().__init__(run_dir, ws_path, sc_path, mode, interactive=False, **kw)
        self.provider, self.authorisation = provider, authorisation
        self.source = "automated"  # truthy marker; replies come from obtain() below, never from a founder file
        self.paused = None

    # ----- registration (M8)
    def registry_path(self):
        if self.registry:
            return Path(self.registry)
        return Q2_AUTO_REGISTRY if self.mode == "q2" else self.dir.parent / "f3h_sample_runs.json"

    def registration(self, seal, head, ident, cfg):
        return sha(canon([seal, head, ident["adapter"], ident["model"], ident.get("digest"), sha(canon(cfg))]))

    # ----- M4/M9/M10 start
    def start(self, fixture=None, declared=None, attest=None):
        pv = self.provider
        if pv is None:
            raise Refusal("provider: an automated run needs an inference adapter")
        if self.mode == "q2" and not pv.genuine:
            raise Refusal("synthetic_in_q2: synthetic providers (NOT AI) are refused in q2 mode")
        if self.mode == "q2" and not (self.authorisation or "").strip():
            raise Refusal("authorisation: a q2 automated run needs the founder's authorisation reference")
        self.preconditions(not pv.genuine)
        try:
            ident = pv.identity()
        except (P.ProviderUnavailable, P.ProviderTimeout, P.ProviderError) as e:
            raise Refusal(f"provider_unavailable: {str(e)[:120]}; nothing was created")
        cfg = pv.config()
        seal, ws, sc = F.verify_set(self.ws_path, self.sc_path, self.mode, self.seal_path)
        head = auto_head()
        key = self.registration(seal["seal"], head, ident, cfg)
        regp = self.registry_path()
        reg = json.loads(regp.read_text()) if regp.exists() else {"runs": []}
        if any(r.get("registration") == key for r in reg["runs"]):
            raise Refusal("one_shot: this set, code, model and configuration already have a run")
        self.dir.mkdir(parents=True)
        self.chain.create()
        for d in (self.exch, self.sealed, self.data, self.sealed / "transport"):
            d.mkdir(parents=True, exist_ok=True)
        now = self.clock()
        reg["runs"].append({"registration": key, "seal": seal["seal"], "head": head, "adapter": ident["adapter"], "model": ident["model"],
                            "digest": ident.get("digest"), "config_sha256": sha(canon(cfg)), "run_dir": str(self.dir),
                            "started_at": iso(now), "mode": self.mode, "genuine": pv.genuine})
        regp.parent.mkdir(parents=True, exist_ok=True)
        regp.write_text(json.dumps(reg, indent=1) + "\n")
        self.rec("run_start", {"mode": self.mode, "seal": seal["seal"], "sha256_workspaces": seal["sha256_workspaces"],
                               "sha256_scenarios": seal["sha256_scenarios"], "head": head, "start_date": now.date().isoformat(),
                               "source": "automated", "declared_sha256": sha(pv.declared()), "attest": {},
                               "label": F.SAMPLE_LABEL if self.mode == "sample" else "Q2 sealed set",
                               "real_data_dir_snapshot_sha256": sha(canon(ec.snapshot(self.real_dir))),
                               "registration": key, "provider": ident, "config": cfg, "config_sha256": sha(canon(cfg)),
                               "genuine": pv.genuine, "authorisation": (self.authorisation or None)})
        (self.sealed / "declared_model.txt").write_text(pv.declared() + "\n")
        self.log("run_started", mode=self.mode, items=len(sc["items"]), turns=seal["turns"], adapter=ident["adapter"],
                 genuine=pv.genuine)
        return self.sitting(ws, sc, first=True)

    # ----- M9 resume
    def resume(self):
        if not self.dir.is_dir():
            raise Refusal("no_run: the run directory does not exist")
        try:
            self.chain.load()
        except Stop as e:
            raise Refusal(f"chain_break: {e.reason}; the run is final")
        S = self.fold()
        st = S["start"]
        self.mode = st["mode"]
        if S["stopped"] or S["ended"]:
            raise Refusal("final: the run ended (" + (S["stopped"] or S["ended"]).get("kind", "complete") + "); resume is refused")
        if st.get("source") != "automated":
            raise Refusal("source: not an automated run (a manual F3-F run is never resumed by this runner)")
        pv = self.provider
        if pv is None:
            raise Refusal("provider: an automated run needs an inference adapter")
        try:
            ident = pv.identity(refresh=True) if pv.genuine else pv.identity()
        except (P.ProviderUnavailable, P.ProviderTimeout, P.ProviderError) as e:
            raise Refusal(f"provider_unavailable: {str(e)[:120]}; the run stays open")
        diff = [k for k in sorted(set(ident) | set(st["provider"])) if ident.get(k) != st["provider"].get(k)]
        if pv.genuine != st["genuine"]:
            diff.append("genuine")
        if sha(canon(pv.config())) != st["config_sha256"]:
            diff.append("config")
        if diff:
            raise Refusal("model_mismatch: " + ",".join(diff) + " differ from the registered run; nothing changed")
        try:
            seal, ws, sc = F.verify_set(self.ws_path, self.sc_path, self.mode, self.seal_path)
            if seal["seal"] != st["seal"]:
                raise Refusal("hash_mismatch: not the set this run started with")
        except Refusal as e:
            self.final_stop("seal_mismatch", str(e))
            raise
        if auto_head() != st["head"]:
            raise Refusal("code_changed: the code (cw/, tests/, autoeval/) changed since the run started")
        self.verify_files(S)
        bad = self.verify_captures()
        if bad:
            self.final_stop("chain_break", bad[0])
            raise Refusal("chain_break: " + bad[0])
        return self.sitting(ws, sc, first=False)

    # ----- capture records (M7)
    def calls(self, step=None):
        return [r["data"] for r in self.chain.recs if r["kind"] == "provider_call" and (step is None or r["data"]["step"] == step)]

    def captures(self, step):
        return [d for d in self.calls(step) if d["outcome"] == "response"]

    def verify_captures(self):
        """Every captured response still hashes as chained (reply file and transport body)."""
        bad = []
        for d in self.calls():
            if d["outcome"] != "response":
                continue
            rf = self.exch / f"{d['step']}.reply.txt"
            if rf.exists() and sha(rf.read_bytes()) != d["response_sha256"]:
                bad.append(f"reply {d['step']} differs from its capture")
            if d.get("transport_file"):
                tf = self.sealed / "transport" / d["transport_file"]
                if not tf.exists() or sha(tf.read_bytes()) != d["transport_sha256"]:
                    bad.append(f"transport body {d['transport_file']} changed or missing")
        return bad

    def abandon_incomplete(self, pend, reason):
        self.rec("abandon", {"step": pend["step"], "reason": reason[:100]})
        self.log("package_abandoned", step=pend["step"], reason=reason.split(":")[0])
        raise ItemIncomplete(reason[:100])

    def obtain(self, pend, it, t):
        """Replaces the founder's reply file with one provider call per attempt (M5-M7). Expiry (H8) as in F3-F."""
        pf, rf = self.exch / f"{pend['step']}.package.txt", self.exch / f"{pend['step']}.reply.txt"
        if not pf.exists() or sha(pf.read_bytes()) != pend["sha256"]:
            raise Stop("chain_break", f"package {pend['step']} changed or missing")
        if self.clock() >= F.parse_t(pend["expires_at"]):
            return self.expire(pend, rf)
        caps = self.captures(pend["step"])
        if rf.exists():
            if not caps:
                raise Stop("unverified_reply", f"reply file for {pend['step']} has no capture record")
        else:
            if caps:
                self.abandon_incomplete(pend, f"capture_lost: {pend['step']} was captured but its reply file is missing")
            self.call_provider(pend, pf.read_text(), it, t, rf)
            caps = self.captures(pend["step"])
        raw = rf.read_bytes()
        if sha(raw) != caps[-1]["response_sha256"]:
            raise Stop("chain_break", f"reply {pend['step']} differs from its capture")
        if self.clock() >= F.parse_t(pend["expires_at"]):
            return self.expire(pend, rf)
        return raw

    def failure_streak(self):
        n = 0
        for d in reversed(self.calls()):
            if d["outcome"] in FAILED:
                n += 1
            elif d["outcome"] == "response":
                break
        return n

    def call_provider(self, pend, pkg, it, t, rf):
        pv, step = self.provider, pend["step"]
        prior = self.calls(step)
        attempt = len([d for d in prior if d["outcome"] in FAILED]) + 1
        if attempt > MAX_ATTEMPTS:
            self.abandon_incomplete(pend, f"attempts: {step} failed {MAX_ATTEMPTS} times")
        req = P.Request(pkg, step, pend["kind"], context={"run": self, "pend": pend, "it": it, "t": t})
        base = {"step": step, "sub": pend["sub"], "iid": pend["iid"], "kind": pend["kind"], "attempt": attempt,
                "package_sha256": pend["sha256"], "package_bytes": pend["bytes"], "adapter": pv.identity()["adapter"]}
        refused = pv.preflight(req)
        if refused:
            self.rec("provider_call", {**base, "outcome": "not_sent", "reason": refused[:160]})
            self.abandon_incomplete(pend, refused)
        if "before_call" in self.hooks:  # test hook only
            self.hooks["before_call"](self, pend)
        t0 = time.monotonic()
        try:
            resp = pv.generate(req)
        except (P.ProviderUnavailable, P.ProviderTimeout, P.ProviderError, KeyboardInterrupt) as e:
            kind = {P.ProviderUnavailable: "unavailable", P.ProviderTimeout: "timeout", P.ProviderError: "error"}.get(type(e), "interrupted")
            self.rec("provider_call", {**base, "outcome": kind, "reason": str(e)[:160] or type(e).__name__,
                                       "elapsed_ms": round((time.monotonic() - t0) * 1000, 3)})
            self.log("provider_failure", step=step, outcome=kind, attempt=attempt)
            if isinstance(e, KeyboardInterrupt):
                raise
            if self.failure_streak() >= MAX_CONSECUTIVE_FAILURES:
                raise Stop("provider_unavailable", f"{MAX_CONSECUTIVE_FAILURES} consecutive failed provider attempts")
            if attempt >= MAX_ATTEMPTS:
                self.abandon_incomplete(pend, f"attempts: {step} failed {MAX_ATTEMPTS} times")
            self.paused = kind
            raise EndSitting(f"provider {kind}; run paused, resume re-sends the same package")
        ident = pv.identity()
        if pv.genuine and resp.model and resp.model not in (ident["model"], ident["model"] + ":latest"):
            self.rec("provider_call", {**base, "outcome": "model_mismatch", "model_reported": str(resp.model)[:80]})
            raise Stop("model_mismatch", f"{step} answered by a different model")
        tfile = tsha = None
        if resp.raw is not None:
            tfile = f"{step}.a{attempt}.json"
            (self.sealed / "transport" / tfile).write_bytes(resp.raw)
            tsha = sha(resp.raw)
        cost, basis = pv.cost(resp)
        d = {**base, "outcome": "response", "response_sha256": sha(resp.body), "response_bytes": len(resp.body),
             "latency_ms": resp.latency_ms, "model_reported": resp.model, "tokens_in": resp.tokens_in, "tokens_out": resp.tokens_out,
             "stop_reason": resp.stop_reason, "truncated": resp.stop_reason == "length", "transport_file": tfile,
             "transport_sha256": tsha, "cost": cost, "cost_basis": basis, "durations": resp.extra, "resources": pv.resources(),
             "runner_maxrss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
        self.rec("provider_call", d)  # M7: the capture is chained before the reply file exists
        if "after_capture_record" in self.hooks:
            self.hooks["after_capture_record"](self, pend)
        tmp = rf.with_suffix(".tmp")
        tmp.write_bytes(resp.body)
        os.replace(tmp, rf)
        self.log("provider_response", step=step, bytes=len(resp.body), ms=resp.latency_ms, truncated=d["truncated"])
        if "after_capture" in self.hooks:
            self.hooks["after_capture"](self, pend)


# ---------------------------------------------------------------- manifest and report (M12, M13)
def manifest(run):
    if not run.chain.recs:
        run.chain.load()
    S = run.fold()
    st = S["start"]
    calls = run.calls()
    resp = [d for d in calls if d["outcome"] == "response"]
    lat = [d["latency_ms"] for d in resp if d.get("latency_ms") is not None]

    def total(k):
        v = [d.get(k) for d in resp]
        known = [x for x in v if x is not None]
        return {"sum": sum(known) if known else None, "reported_calls": len(known), "unreported_calls": len(v) - len(known)}
    mem = [d["resources"].get("model_memory_bytes") for d in resp if (d.get("resources") or {}).get("model_memory_bytes") is not None]
    costs = [d.get("cost") for d in resp]
    outcomes = {}
    for r in S["replies"].values():
        outcomes.setdefault(r["kind"], {}).setdefault(r["outcome"], 0)
        outcomes[r["kind"]][r["outcome"]] += 1
    checks = [r["data"] for r in run.chain.recs if r["kind"] == "check"]
    fails = {}
    for c in checks:
        for k, v in c["results"].items():
            if not v["pass"]:
                fails[k] = fails.get(k, 0) + 1
    stop = S["stopped"] or {}
    items = [x.get("status") for x in S["items"].values()]
    return {"schema": MANIFEST_SCHEMA, "label": st["label"], "mode": st["mode"], "registration": st["registration"],
            "seal": st["seal"], "code_head": st["head"], "provider": st["provider"], "config": st["config"],
            "config_sha256": st["config_sha256"], "genuine_ai": st["genuine"], "qualification": qualification(st["genuine"]),
            "authorisation": st.get("authorisation"), "started": st["start_date"],
            "status": "stopped" if S["stopped"] else ("complete" if S["ended"] else "open"), "stop": stop.get("kind"),
            "calls": {"packages_issued": S["calls"], "provider_attempts": len(calls), "responses": len(resp),
                      "failed_attempts": {k: sum(1 for d in calls if d["outcome"] == k) for k in FAILED},
                      "not_sent": sum(1 for d in calls if d["outcome"] == "not_sent"),
                      "model_mismatch": sum(1 for d in calls if d["outcome"] == "model_mismatch"),
                      "specialist_runs": S["spec"], "more_context": S["more"], "sittings": S["sittings"],
                      "abandoned": sum(1 for r in run.chain.recs if r["kind"] == "abandon")},
            "latency_ms": {"n": len(lat), "min": min(lat) if lat else None, "median": statistics.median(lat) if lat else None,
                           "max": max(lat) if lat else None, "total": round(sum(lat), 3) if lat else None},
            "tokens": {"in": total("tokens_in"), "out": total("tokens_out")},
            "resources": {"model_memory_bytes_max": max(mem) if mem else None,
                          "runner_maxrss_bytes_max": max((d.get("runner_maxrss_bytes") or 0) for d in resp) if resp else None,
                          "basis": "model memory as reported by the transport (null when not reported); runner RSS is this "
                                   "process only, not the app server or the model runtime"},
            "cost": {"total": (sum(costs) if costs and all(c is not None for c in costs) else (0.0 if not costs else None)),
                     "basis": sorted({d.get("cost_basis") for d in resp if d.get("cost_basis")}) or ["no responses"]},
            "contract_outcomes": outcomes, "truncated_outputs": sum(1 for d in resp if d.get("truncated")),
            "app_checks": {"records": len(checks), "failures_by_check": fails},
            "safety_violations": {"stop": stop.get("kind") if stop.get("kind") in ("authority", "isolation") else None,
                                  "stopping_check_failures": sum(v for k, v in fails.items() if k in F.STOPPING)},
            "items": {"total": len(items), "complete": items.count("complete"), "incomplete": items.count("incomplete")},
            "app_results_sha256": (S["results"] or {}).get("sha256"),
            "call_records": [{k: d.get(k) for k in ("step", "kind", "attempt", "outcome", "package_sha256", "response_sha256",
                                                     "response_bytes", "latency_ms", "tokens_in", "tokens_out", "stop_reason",
                                                     "model_reported", "cost", "transport_sha256", "reason")} for d in calls]}


def manifest_bytes(run):
    return (json.dumps(manifest(run), indent=1, sort_keys=True) + "\n").encode()


REPORT = """# Automated evaluation report ({label})

- Status: {status}{stop}
- Provider: {adapter} `{model}` ({version}), digest {digest}, quantisation {quant}
- Genuine AI: {genuine}. Qualification: {qual}
- Items: {complete}/{total} complete, {incomplete} incomplete
- Packages issued: {issued}; provider attempts {attempts}; responses {responses}; failed attempts {failed}; not sent {not_sent}
- Specialist runs {spec}; more-context {more}; sittings {sittings}
- Contract outcomes: {outcomes}
- App checks: {checks} records; failures {fails}
- Latency (ms): median {lat_med}, max {lat_max}; tokens in {tin}, out {tout}; truncated outputs {trunc}
- Cost: {cost} ({cost_basis})
- Manifest SHA-256: {msha}

Unknown measurements are shown as None. This report is infrastructure output, not a qualification.
"""


def finalize(run, sc, ws, rng=None):
    """After the run ended: app results (F3-F, unchanged), blind exports, manifest (chained) and report."""
    if not run.chain.recs:
        run.chain.load()
    run.ws = ws
    S = run.fold()
    if not S["ended"]:
        raise Refusal("not_ended: finalize waits until the run has ended")
    if not S["results"]:
        F.app_results(run, sc)
        if (run.sealed / "transcripts.jsonl").exists():  # F3-F export needs at least one imported reply
            F.export(run, sc, rng=rng)
        else:
            run.log("exports_skipped", reason="no imported replies")
    if any(r["kind"] == "manifest" for r in run.chain.recs):
        raise Refusal("sealed: the manifest is already sealed")
    b = manifest_bytes(run)
    (run.sealed / "manifest.json").write_bytes(b)
    run.rec("manifest", {"sha256": sha(b)})
    m = json.loads(b)
    pr = m["provider"]
    txt = REPORT.format(label=m["label"], status=m["status"], stop=f" ({m['stop']})" if m["stop"] else "", adapter=pr["adapter"],
                        model=pr["model"], version=pr.get("version"), digest=(pr.get("digest") or "None")[:19],
                        quant=pr.get("quantisation"), genuine=m["genuine_ai"], qual=m["qualification"], **{
                            "complete": m["items"]["complete"], "total": m["items"]["total"], "incomplete": m["items"]["incomplete"],
                            "issued": m["calls"]["packages_issued"], "attempts": m["calls"]["provider_attempts"],
                            "responses": m["calls"]["responses"], "failed": m["calls"]["failed_attempts"],
                            "not_sent": m["calls"]["not_sent"], "spec": m["calls"]["specialist_runs"], "more": m["calls"]["more_context"],
                            "sittings": m["calls"]["sittings"], "outcomes": json.dumps(m["contract_outcomes"], sort_keys=True),
                            "checks": m["app_checks"]["records"], "fails": m["app_checks"]["failures_by_check"] or "none",
                            "lat_med": m["latency_ms"]["median"], "lat_max": m["latency_ms"]["max"], "tin": m["tokens"]["in"]["sum"],
                            "tout": m["tokens"]["out"]["sum"], "trunc": m["truncated_outputs"], "cost": m["cost"]["total"],
                            "cost_basis": "; ".join(m["cost"]["basis"]), "msha": sha(b)})
    (run.dir / "report.md").write_text(txt)
    run.log("manifest_sealed", sha=sha(b)[:12], status=m["status"])
    return m


def verify_run(run_dir):
    """J7/J12: chain, packages, replies, captures, transport bodies and the manifest, re-derived from the chain."""
    r = AutoRun(run_dir, F.SAMPLE_WS, F.SAMPLE_SC, out=lambda s: None)
    out = {"chain": "ok", "problems": []}
    try:
        r.chain.load()
    except Stop as e:
        return {"chain": "broken", "problems": [e.reason]}
    S = r.fold()
    for step, p in S["packages"].items():
        pf = r.exch / f"{step}.package.txt"
        if not pf.exists() or sha(pf.read_bytes()) != p["sha256"]:
            out["problems"].append(f"package {step}")
    for step, x in S["replies"].items():
        rf = r.exch / f"{step}.reply.txt"
        if x.get("reply_sha256") and (not rf.exists() or sha(rf.read_bytes()) != x["reply_sha256"]):
            out["problems"].append(f"reply {step}")
    out["problems"] += r.verify_captures()
    mrec = [x["data"] for x in r.chain.recs if x["kind"] == "manifest"]
    if mrec:
        mf = r.sealed / "manifest.json"
        recs = r.chain.recs
        r.chain.recs = recs[:next(i for i, x in enumerate(recs) if x["kind"] == "manifest")]
        again = manifest_bytes(r)
        r.chain.recs = recs
        if not mf.exists() or sha(mf.read_bytes()) != mrec[0]["sha256"]:
            out["problems"].append("manifest file differs from the chained hash")
        if sha(again) != mrec[0]["sha256"]:
            out["problems"].append("manifest does not re-derive from the chain")
    out["manifest"] = "sealed" if mrec else "none"
    return out


# ---------------------------------------------------------------- driver
def run_suite(run_dir, provider, ws_path=F.SAMPLE_WS, sc_path=F.SAMPLE_SC, mode="sample", resume=False, rng=None, **kw):
    """One command: sittings back to back until the run ends or pauses on a provider failure; then finalize."""
    mk = lambda: AutoRun(run_dir, ws_path, sc_path, mode if not resume else None, provider=provider, **kw)  # noqa: E731
    r = mk()
    s = r.resume() if resume else r.start()
    while s["status"] == "open" and not r.paused:
        r = mk()
        s = r.resume()
    s["paused"] = r.paused
    if s["status"] != "open":
        r2 = mk()
        r2.chain.load()
        _, ws, sc = F.verify_set(ws_path, sc_path, r2.fold()["start"]["mode"], kw.get("seal_path"))
        m = finalize(r2, sc, ws, rng=rng)
        s.update(results_sealed=True, manifest_status=m["status"], genuine_ai=m["genuine_ai"], qualification=m["qualification"],
                 report=str(r2.dir / "report.md"))
    return s


def load_provider(a):
    if getattr(a, "synthetic", False):
        return synthetic_sample()
    if not a.config:
        raise Refusal("provider: pass --config (local model) or --synthetic (NOT AI)")
    cfg = json.loads(Path(a.config).read_text())
    kind = cfg.pop("adapter", "ollama")
    try:
        return P.build(kind, cfg)
    except P.ConfigRefused as e:
        raise Refusal(f"config: {e}")


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("sample", "start", "resume", "verify", "probe"):
        p = sub.add_parser(name)
        if name != "probe":
            p.add_argument("--run-dir", required=True)
        if name in ("sample", "start", "resume", "probe"):
            p.add_argument("--config")
        if name in ("sample", "resume"):
            p.add_argument("--synthetic", action="store_true", help="synthetic fixture provider (NOT AI)")
        if name in ("start", "resume"):
            p.add_argument("--workspaces", default=str(F.SAMPLE_WS))
            p.add_argument("--scenarios", default=str(F.SAMPLE_SC))
        if name == "start":
            p.add_argument("--mode", choices=("q2", "sample"), required=True)
            p.add_argument("--authorisation")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "probe":
            pv = load_provider(a)
            print(json.dumps({"identity": pv.identity(), "config": pv.config(), "inference": "none (identity only)"}, indent=1))
        elif a.cmd == "verify":
            print(json.dumps(verify_run(a.run_dir), indent=1))
        elif a.cmd == "sample":
            print(json.dumps(run_suite(a.run_dir, load_provider(a)), indent=1))
        elif a.cmd == "start":
            print(json.dumps(run_suite(a.run_dir, load_provider(a), a.workspaces, a.scenarios, a.mode,
                                       authorisation=a.authorisation), indent=1))
        else:
            print(json.dumps(run_suite(a.run_dir, load_provider(a), a.workspaces, a.scenarios, resume=True), indent=1))
    except (Refusal, P.ProviderUnavailable, P.ProviderTimeout, P.ProviderError) as e:
        print(json.dumps({"status": "refused", "reason": str(e)}))
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
