"""F3-H.1 automated evaluation runner, with the F3-H.1.1 integrity closeout (docs/F3H1_ACCEPTANCE.md J0-J14, M1-M14;
docs/F3H11_ACCEPTANCE.md K0-K12, N1-N16; docs/F3H2A_ACCEPTANCE.md PF1-PF4; criteria committed first).

Drives the F3-F harness (tests/eval_f3f.py, reused unchanged: chain, caps, sittings, expiry, imports, C1-C12 checks, stops,
app results, exports) with an inference adapter instead of the founder's copy-and-paste. Every inference request is
preceded by a chained `invocation` record and ends in one `invocation_result`. A package is attempted again only after a
conclusive non-dispatch; anything dispatched without an imported reply taints its item (incomplete, never regenerated).
Console and log show ids, counts and statuses only; content stays in <run>/exchange and <run>/sealed.

  python3 -I autoeval/eval_f3h.py sample   --run-dir DIR --synthetic                     # public sample, synthetic (NOT AI)
  python3 -I autoeval/eval_f3h.py sample   --run-dir DIR --config CFG                    # public sample, local model
  python3 -I autoeval/eval_f3h.py probe    --config CFG                                  # model identity only, no inference
  python3 -I autoeval/eval_f3h.py resume   --run-dir DIR (--config CFG | --synthetic)
  python3 -I autoeval/eval_f3h.py finalize --run-dir DIR                                 # recover finalization, no inference
  python3 -I autoeval/eval_f3h.py verify   --run-dir DIR                                 # exit 0 only when fully verified
Automated q2 runs are disabled (N14).
"""
import argparse
import contextlib
import fcntl
import hashlib
import json
import os
import resource
import shutil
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
import host as HOST  # noqa: E402

from eval_f3f import EndSitting, ItemIncomplete, Refusal, Stop, canon, iso, sha  # noqa: E402

Q2_ENABLED = False                                      # N14
MAX_ATTEMPTS, MAX_CONSECUTIVE_FAILURES = 3, 5          # not-dispatched attempts per package; streak → stop
ATTEMPT_CAPS = {"calls": F.CAP_CALLS, "sitting": F.SITTING_RT, "spec": F.CAP_SPEC, "spec_item": F.CAP_SPEC_ITEM,
                "more": F.CAP_MORE}                     # N6: same ceilings, counted on invocations
MANIFEST_SCHEMA = "f3h-manifest-3"
SAMPLE_PROVIDER_NAME = "sample-fixture-script"
CODE_ROOTS = [(ROOT / "cw", "**/*"), (ROOT / "tests", "*.py"), (ROOT / "tests" / "fixtures" / "f3f_sample", "*"), (HERE, "*.py")]


# ---------------------------------------------------------------- N8 fingerprint, N7 locks, files
def auto_head():
    """N8: SHA-256 over the actual contents of every execution-relevant file (uncommitted changes included)."""
    h = hashlib.sha256()
    for base, pat in CODE_ROOTS:
        for p in sorted(base.glob(pat)):
            if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc":
                h.update(f"{base.name}/{p.relative_to(base)}\0{sha(p.read_bytes())}\n".encode())
    return "content:" + h.hexdigest()


@contextlib.contextmanager
def exclusive(path, what, wait=False):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
        except BlockingIOError:
            raise Refusal(f"busy: {what} is held by another process")
        yield
    finally:
        os.close(fd)


def run_lock(run_dir):
    d = Path(run_dir).expanduser().resolve()
    return d.parent / (d.name + ".lock")


def fsync_fd(fd, full=False):
    """fsync; with full=True, F_FULLFSYNC where the platform has it (macOS: also flushes the drive's cache)."""
    if full and hasattr(fcntl, "F_FULLFSYNC"):
        try:
            fcntl.fcntl(fd, fcntl.F_FULLFSYNC)
            return
        except OSError:
            pass
    os.fsync(fd)


def sync_paths(paths, full=False):
    for p in paths:
        fd = os.open(p, os.O_RDONLY)
        try:
            fsync_fd(fd, full)
        finally:
            os.close(fd)


PROTOCOL_KEYS = {"name", "select", "attempt_caps", "resource_limits", "time_limit_s"}
LIMIT_KEYS = {"critical_pressure_level", "min_free_pct", "max_swap_growth_bytes", "start_min_free_pct"}


def check_protocol(p):
    """PF4: a registered protocol may select items and lower caps; it never raises a cap or adds unknown keys."""
    if p is None:
        return None
    if not isinstance(p, dict) or set(p) - PROTOCOL_KEYS or not isinstance(p.get("name"), str) or not p["name"]:
        raise Refusal("protocol: unknown keys or no name")
    for k, v in (p.get("attempt_caps") or {}).items():
        if k not in ATTEMPT_CAPS or not isinstance(v, int) or v < 0 or v > ATTEMPT_CAPS[k]:
            raise Refusal(f"protocol: attempt cap {k} may only be lowered (0..{ATTEMPT_CAPS.get(k)})")
    sel = p.get("select")
    if sel is not None and (not isinstance(sel, list) or not sel or len(set(sel)) != len(sel) or
                            not all(isinstance(x, str) for x in sel)):
        raise Refusal("protocol: select must be a non-empty list of unique item ids")
    lim = p.get("resource_limits")
    if lim is not None and (not isinstance(lim, dict) or set(lim) != LIMIT_KEYS or
                            not all(isinstance(v, (int, float)) for v in lim.values())):
        raise Refusal("protocol: resource_limits needs exactly " + ",".join(sorted(LIMIT_KEYS)))
    t = p.get("time_limit_s")
    if t is not None and (not isinstance(t, (int, float)) or t <= 0):
        raise Refusal("protocol: time_limit_s must be positive")
    return json.loads(canon(p))


def durable_write(path, data):
    """Write, flush, fsync, then atomically rename into place."""
    path = Path(path)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def move_aside(p):
    n = 1
    while p.with_name(f"{p.name}.unchained-{n}").exists():
        n += 1
    q = p.with_name(f"{p.name}.unchained-{n}")
    os.rename(p, q)
    return q


def sample_script(req):
    """Synthetic sample replies (NOT AI): the F3-F fixture replies, which know the public sample's expectations."""
    c = req.context
    return F.fixture_source(c["run"], c["pend"], req.prompt, c["it"], c["t"])


def synthetic_sample():
    return P.SyntheticProvider(sample_script, name=SAMPLE_PROVIDER_NAME)


def qualification(genuine):
    if not genuine:
        return "ineligible (synthetic provider, NOT AI)"
    return "not assessed: infrastructure output only; app rows only, reviewer scoring and separate authorisation required"


def same_identity(a, b):
    return [k for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)]


class AutoRun(F.Run):
    def __init__(self, run_dir, ws_path, sc_path, mode=None, provider=None, **kw):
        kw.pop("source", None)
        kw.pop("interactive", None)
        kw.pop("authorisation", None)  # N14: a free-text authorisation is never approval
        self.protocol = check_protocol(kw.pop("protocol", None))
        self.host = kw.pop("host", None) or HOST.sample
        super().__init__(run_dir, ws_path, sc_path, mode, interactive=False, **kw)
        self.provider = provider
        self.source = "automated"  # replies come from obtain() below, never from a founder file
        self.paused = None

    # ----- registration (M8, N7, N13)
    def registry_path(self):
        return Path(self.registry) if self.registry else self.dir.parent / "f3h_sample_runs.json"

    def registration(self, seal, head, ident, cfg):
        base = [seal, head, ident["adapter"], ident["model"], ident.get("digest"), sha(canon(cfg))]
        return sha(canon(base if self.protocol is None else base + [sha(canon(self.protocol))]))

    def caps_eff(self):
        return {**ATTEMPT_CAPS, **((self.protocol or {}).get("attempt_caps") or {})}

    def limits(self):
        return (self.protocol or {}).get("resource_limits")

    def host_ok(self, smp, lim, swap0):
        """None when within the BP9 limits; else the reason. Unknown metrics fail closed."""
        if smp.get("pressure_level") is None or smp.get("free_pct") is None or smp.get("swap_used_bytes") is None:
            return "host metrics unavailable (" + str(smp.get("basis")) + ")"
        if swap0 is None:  # A7 (F3-H.2A.1): a missing swap baseline never passes silently
            return "swap baseline unavailable"
        if smp["pressure_level"] >= lim["critical_pressure_level"]:
            return f"memory pressure level {smp['pressure_level']}"
        if smp["free_pct"] < lim["min_free_pct"]:
            return f"free memory {smp['free_pct']}% < {lim['min_free_pct']}%"
        if smp["swap_used_bytes"] - swap0 > lim["max_swap_growth_bytes"]:
            return f"swap grew {smp['swap_used_bytes'] - swap0} bytes"
        return None

    def outside_repo(self):
        for what, p in (("run_dir", self.dir), ("registry", self.registry_path())):
            if ec.inside(p, ROOT):
                raise Refusal(f"{what}_in_repo: automated run data and registration stay outside the repository")

    def start(self, fixture=None, declared=None, attest=None):
        if self.mode == "q2" and not Q2_ENABLED:
            raise Refusal("q2_disabled: automated q2 runs need a separately preregistered phase with verifiable authorisation")
        pv = self.provider
        if pv is None:
            raise Refusal("provider: an automated run needs an inference adapter")
        self.outside_repo()  # before any lock file is created
        with exclusive(run_lock(self.dir), "this run directory"):
            self.preconditions(not pv.genuine)
            try:
                ident = pv.identity(refresh=True)
            except P.ProviderFailure as e:
                raise Refusal(f"provider_unavailable: {str(e)[:120]}; nothing was created")
            cfg = pv.config()
            seal, ws, sc = F.verify_set(self.ws_path, self.sc_path, self.mode, self.seal_path)
            sel = (self.protocol or {}).get("select")
            if sel and set(sel) - {it["iid"] for it in sc["items"]}:
                raise Refusal("protocol: select names items not in the sealed set; nothing was created")
            host0 = None
            if self.limits():
                lim, host0 = self.limits(), self.host()
                why = None
                if host0.get("pressure_level") is None or host0.get("free_pct") is None or host0.get("swap_used_bytes") is None:
                    why = "host metrics unavailable"
                elif host0["pressure_level"] >= lim["critical_pressure_level"] or host0["free_pct"] < lim["start_min_free_pct"]:
                    why = f"pressure level {host0['pressure_level']}, free {host0['free_pct']}%"
                if why:
                    raise Refusal(f"resource_precondition: {why}; nothing was created")
            head = auto_head()
            key = self.registration(seal["seal"], head, ident, cfg)
            regp = self.registry_path()
            now = self.clock()
            with exclusive(regp.with_name(regp.name + ".lock"), "the registry", wait=True):
                reg = json.loads(regp.read_text()) if regp.exists() else {"runs": []}
                if any(r.get("registration") == key for r in reg["runs"]):
                    raise Refusal("one_shot: this set, code, model and configuration already have a run")
                self.dir.parent.mkdir(parents=True, exist_ok=True)
                try:
                    os.mkdir(self.dir)  # exclusive
                except FileExistsError:
                    raise Refusal("run_dir_exists: a run directory is never started twice")
                reg["runs"].append({"registration": key, "seal": seal["seal"], "head": head, "adapter": ident["adapter"],
                                    "model": ident["model"], "digest": ident.get("digest"), "config_sha256": sha(canon(cfg)),
                                    "run_dir": str(self.dir), "started_at": iso(now), "mode": self.mode, "genuine": pv.genuine})
                durable_write(regp, (json.dumps(reg, indent=1) + "\n").encode())
            self.chain.create()
            for d in (self.exch, self.sealed, self.data, self.sealed / "transport"):
                d.mkdir(parents=True, exist_ok=True)
            self.rec("run_start", {"mode": self.mode, "seal": seal["seal"], "sha256_workspaces": seal["sha256_workspaces"],
                                   "sha256_scenarios": seal["sha256_scenarios"], "head": head, "start_date": now.date().isoformat(),
                                   "source": "automated", "declared_sha256": sha(pv.declared()), "attest": {},
                                   "label": F.SAMPLE_LABEL if self.mode == "sample" else "Q2 sealed set",
                                   "real_data_dir_snapshot_sha256": sha(canon(ec.snapshot(self.real_dir))),
                                   "registration": key, "provider": ident, "config": cfg, "config_sha256": sha(canon(cfg)),
                                   "genuine": pv.genuine, "authorisation": None, "protocol": self.protocol,
                                   "protocol_sha256": sha(canon(self.protocol)) if self.protocol is not None else None,
                                   "host_start": host0})
            (self.sealed / "declared_model.txt").write_text(pv.declared() + "\n")
            self.log("run_started", mode=self.mode, items=len(sc["items"]), turns=seal["turns"], adapter=ident["adapter"],
                     genuine=pv.genuine)
            return self.sitting(ws, sc, first=True)

    def resume(self):
        if not self.dir.is_dir():
            raise Refusal("no_run: the run directory does not exist")
        with exclusive(run_lock(self.dir), "this run directory"):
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
                ident = pv.identity(refresh=True)
            except P.ProviderFailure as e:
                raise Refusal(f"provider_unavailable: {str(e)[:120]}; the run stays open")
            diff = same_identity(ident, st["provider"])
            if pv.genuine != st["genuine"]:
                diff.append("genuine")
            if sha(canon(pv.config())) != st["config_sha256"]:
                diff.append("config")
            if diff:
                raise Refusal("model_mismatch: " + ",".join(diff) + " differ from the registered run; nothing changed")
            if self.protocol is not None and self.protocol != st.get("protocol"):
                raise Refusal("protocol_mismatch: the protocol differs from the registered run; nothing changed")
            self.protocol = st.get("protocol")
            try:
                seal, ws, sc = F.verify_set(self.ws_path, self.sc_path, self.mode, self.seal_path)
                if seal["seal"] != st["seal"]:
                    raise Refusal("hash_mismatch: not the set this run started with")
            except Refusal as e:
                self.final_stop("seal_mismatch", str(e))
                raise
            if auto_head() != st["head"]:
                raise Refusal("code_changed: an execution-relevant file (cw/, tests/, autoeval/) changed since the run started")
            self.verify_files(S)
            bad = self.verify_captures()
            if bad:
                self.final_stop("chain_break", bad[0])
                raise Refusal("chain_break: " + bad[0])
            pid = self.orphan_server()
            if pid:
                raise Refusal(f"orphan_server: app server pid {pid}, started by this run, still holds its data dir (the runner "
                              f"ended abruptly). Stop exactly that process, then resume; nothing changed")
            self.reconcile()
            return self.sitting(ws, sc, first=False)

    # ----- PF2: the chain is durable before any dispatch
    SYNC_KINDS = ("invocation", "invocation_result", "pre_dispatch", "import_started", "abandon")

    def rec(self, kind, data):
        r = super().rec(kind, data)
        if kind in self.SYNC_KINDS:
            c = self.chain
            sync_paths([c.f, c.headf, c.d], full=kind == "invocation")
        return r

    # ----- PF4: resource and time limits, checked before dispatch
    def guard_host(self, base):
        lim, tl = self.limits(), (self.protocol or {}).get("time_limit_s")
        if tl is not None:
            t0 = F.parse_t(self.chain.recs[0]["at"])
            el = (self.clock() - t0).total_seconds()
            if el >= tl:
                self.rec("pre_dispatch", {**base, "outcome": "time_limit", "reason": f"{round(el)} s >= {tl} s since run_start"})
                raise Stop("time_limit", f"{tl} s wall-clock limit")
        if lim:
            past = self.data_of("limit_exceeded")  # A6: a breach seen after a response stops the next dispatch
            if past:
                why = "after_response: " + str(past[-1]["reason"])
                self.rec("pre_dispatch", {**base, "outcome": "resource_limit", "reason": why[:200]})
                raise Stop("resource_limit", why)
            smp = self.host()
            self.rec("host_sample", {"step": base["step"], "attempt": base["attempt"], "when": "before_dispatch", **smp})
            swap0 = (self.fold()["start"].get("host_start") or {}).get("swap_used_bytes")
            why = self.host_ok(smp, lim, swap0)
            if why:
                self.rec("pre_dispatch", {**base, "outcome": "resource_limit", "reason": why})
                raise Stop("resource_limit", why)

    # ----- the app server this run starts (a SIGKILLed runner leaves it running)
    def up(self):
        super().up()
        self.rec("server_started", {"pid": self.server.proc.pid})

    def orphan_server(self):
        """The last app server this run started, if it is still alive on this run's data dir (exact PID, verified command)."""
        recs = self.data_of("server_started")
        if not recs:
            return None
        pid = recs[-1]["pid"]
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return None
        except PermissionError:
            pass
        try:
            cmd = subprocess.run(["ps", "-p", str(pid), "-o", "command="], capture_output=True, text=True, timeout=10).stdout
        except (OSError, subprocess.SubprocessError):
            return pid
        return pid if str(self.data) in cmd else None

    # ----- the invocation ledger (N1)
    def data_of(self, kind, step=None):
        return [r["data"] for r in self.chain.recs if r["kind"] == kind and (step is None or r["data"].get("step") == step)]

    def results(self, step=None):
        return self.data_of("invocation_result", step)

    def open_invocations(self):
        closed = {(d["step"], d["attempt"]) for d in self.results()}
        return [d for d in self.data_of("invocation") if (d["step"], d["attempt"]) not in closed]

    def dispatched(self, step):
        """Dispatched or possibly dispatched: any invocation for the step whose result is not `not_dispatched` (or none yet)."""
        res = {d["attempt"]: d["outcome"] for d in self.results(step)}
        return any(res.get(d["attempt"]) != "not_dispatched" for d in self.data_of("invocation", step))

    def counted(self):
        res = {(d["step"], d["attempt"]): d["outcome"] for d in self.results()}
        return [d for d in self.data_of("invocation") if res.get((d["step"], d["attempt"])) != "not_dispatched"]

    def imported(self, step):
        r = self.fold()["replies"].get(step)
        return bool(r) and r.get("outcome") != "expired"

    def tainted(self, iid):
        S = self.fold()
        if any(d.get("tainted") and d.get("iid") == iid for d in self.data_of("abandon")):
            return True
        pending = (S["pending"] or {}).get("step")
        for p in S["packages"].values():
            st = p["step"]
            if p["iid"] != iid or st == pending:
                continue
            if self.dispatched(st) and not self.imported(st):
                return True
            if self.data_of("import_started", st) and not S["replies"].get(st):
                return True
            if S["replies"].get(st) and not any(c["step"] == st for c in self.data_of("check")):
                return True  # an import whose app checks were never recorded (process ended between them)
        return False

    def staged_hashes(self, step, attempt):
        out = {}
        for suf in ("response", "json", "error"):
            f = self.sealed / "transport" / f"{step}.a{attempt}.{suf}"
            if f.exists():
                out[suf] = sha(f.read_bytes())
        return out

    def taint(self, pend, reason):
        self.rec("abandon", {"step": pend["step"], "iid": pend["iid"], "reason": reason[:100], "tainted": True})
        self.log("package_abandoned", step=pend["step"], reason=reason.split(":")[0], tainted=True)
        raise ItemIncomplete(reason[:100])

    def abandon_clean(self, pend, reason):
        self.rec("abandon", {"step": pend["step"], "iid": pend["iid"], "reason": reason[:100], "tainted": False})
        self.log("package_abandoned", step=pend["step"], reason=reason.split(":")[0], tainted=False)
        raise ItemIncomplete(reason[:100])

    def reconcile(self):
        """N4: close every open invocation as uncertain; taint a pending package dispatched without an import."""
        for d in self.open_invocations():
            self.rec("invocation_result", {"step": d["step"], "iid": d["iid"], "kind": d["kind"], "attempt": d["attempt"],
                                           "sub": d["sub"], "package_sha256": d["package_sha256"], "outcome": "uncertain", "reason": "no result recorded: the process ended after dispatch",
                                           "staged": self.staged_hashes(d["step"], d["attempt"])})
            self.log("invocation_uncertain", step=d["step"], attempt=d["attempt"])
        S = self.fold()
        pend = S["pending"]
        if pend:
            st = pend["step"]
            resp = [d for d in self.results(st) if d["outcome"] == "response"]
            if self.data_of("import_started", st) and not S["replies"].get(st):
                self.rec("abandon", {"step": st, "iid": pend["iid"], "reason": "import_uncertain: import started, no reply record",
                                     "tainted": True})
            elif self.dispatched(st) and not resp:
                self.rec("abandon", {"step": st, "iid": pend["iid"], "reason": "dispatched without a captured response",
                                     "tainted": True})

    def verify_captures(self, final=False):
        """PF1: every staged transport file whose hash is recorded, for every outcome; with final, no unreferenced file."""
        bad, ref = [], set()
        T = self.sealed / "transport"

        def chk(name, want, what):
            ref.add(name)
            f = T / name
            if not f.exists() or sha(f.read_bytes()) != want:
                bad.append(f"{what} {name} changed or missing")
        for d in self.results():
            for fk, hk in (("response_file", "response_sha256"), ("transport_file", "transport_sha256"), ("error_file", "error_sha256")):
                if d.get(fk):
                    chk(d[fk], d.get(hk), fk)
            for suf, h in sorted((d.get("staged") or {}).items()):
                chk(f"{d['step']}.a{d['attempt']}.{suf}", h, "staged")
            if d["outcome"] == "response":
                rf = self.exch / f"{d['step']}.reply.txt"
                if rf.exists() and sha(rf.read_bytes()) != d["response_sha256"]:
                    bad.append(f"reply {d['step']} differs from its capture")
        if final and T.is_dir():
            extra = sorted(p.name for p in T.iterdir() if p.name not in ref)
            if extra:
                bad.append("unreferenced transport file: " + ",".join(extra[:4]))
        return bad

    # ----- N3 taint on every path
    def item(self, it, st):
        sel = (self.protocol or {}).get("select")
        if st is None and sel is not None and it["iid"] not in sel:
            self.rec("item_end", {"iid": it["iid"], "status": "incomplete", "reason": "not_selected"})
            return None
        if st is not None and self.tainted(it["iid"]):
            raise ItemIncomplete("tainted: dispatched without an imported reply (N3)")
        return super().item(it, st)

    def prior_guard(self, sub):
        """True if the sub-step already has an imported reply (crash before step_done); raises if dispatched without one."""
        S = self.fold()
        if S["pending"] and S["pending"]["sub"] == sub:
            return False
        prior = [p["step"] for p in S["packages"].values() if p["sub"] == sub]
        if any(self.dispatched(s) for s in prior):
            if any(self.imported(s) for s in prior):
                return True
            raise ItemIncomplete(f"tainted: {sub} was dispatched without an imported reply (N3)")
        return False

    def exchange(self, it, t, sub, kind, text, I, refs=None):
        if self.prior_guard(sub):
            self.rec("step_done", {"sub": sub})
            return
        return super().exchange(it, t, sub, kind, text, I, refs=refs)

    def specialist(self, it, t, csub, key, I, last):
        if self.prior_guard(csub):
            return
        return super().specialist(it, t, csub, key, I, last)

    def expire(self, pend, rf):
        if not self.dispatched(pend["step"]):
            return super().expire(pend, rf)
        raw = rf.read_bytes() if rf.exists() else None
        self.rec("reply", {"step": pend["step"], "sub": pend["sub"], "iid": pend["iid"], "turn": pend["turn"], "kind": pend["kind"],
                           "outcome": "expired", "reply_sha256": sha(raw) if raw is not None else None,
                           "reply_bytes": len(raw) if raw is not None else 0, "imported": False})
        self.log("expired", step=pend["step"], reply_seen=raw is not None, dispatched=True)
        self.checks(pend, None, None, None)
        raise ItemIncomplete(f"expired after dispatch: {pend['step']} is not re-exported (N3)")

    # ----- one package
    def obtain(self, pend, it, t):
        step = pend["step"]
        pf, rf = self.exch / f"{step}.package.txt", self.exch / f"{step}.reply.txt"
        if not pf.exists() or sha(pf.read_bytes()) != pend["sha256"]:
            raise Stop("chain_break", f"package {step} changed or missing")
        resp = [d for d in self.results(step) if d["outcome"] == "response"]
        if rf.exists() and not resp:
            raise Stop("unverified_reply", f"reply file for {step} has no capture record")
        if self.clock() >= F.parse_t(pend["expires_at"]):
            return self.expire(pend, rf)
        if not resp:
            if self.dispatched(step):
                self.taint(pend, f"uncertain: {step} was dispatched without a captured response")
            self.call_provider(pend, pf.read_text(), it, t)
            resp = [d for d in self.results(step) if d["outcome"] == "response"]
        c = resp[-1]
        if not rf.exists():
            staged = self.sealed / "transport" / c["response_file"]
            if staged.exists() and sha(staged.read_bytes()) == c["response_sha256"]:
                durable_write(rf, staged.read_bytes())
                self.rec("reply_restored", {"step": step, "from": c["response_file"]})
            else:
                self.taint(pend, f"capture_lost: {step} staged response missing")
        raw = rf.read_bytes()
        if sha(raw) != c["response_sha256"]:
            raise Stop("chain_break", f"reply {step} differs from its capture")
        if self.clock() >= F.parse_t(pend["expires_at"]):
            return self.expire(pend, rf)
        self.rec("import_started", {"step": step, "iid": pend["iid"]})
        if "after_import_started" in self.hooks:
            self.hooks["after_import_started"](self, pend)
        return raw

    def streak(self):
        n = 0
        for r in reversed(self.chain.recs):
            if r["kind"] in ("invocation_result", "pre_dispatch"):
                o = r["data"]["outcome"]
                if o == "not_dispatched":
                    n += 1
                elif o == "response":
                    break
        return n

    def not_dispatched(self, pend, rec_kind, data):
        self.rec(rec_kind, data)
        self.log("not_dispatched", step=pend["step"], attempt=data["attempt"])
        n = sum(1 for k in ("invocation_result", "pre_dispatch") for d in self.data_of(k, pend["step"]) if d["outcome"] == "not_dispatched")
        if self.streak() >= MAX_CONSECUTIVE_FAILURES:
            raise Stop("provider_unavailable", f"{MAX_CONSECUTIVE_FAILURES} consecutive attempts not dispatched")
        if n >= MAX_ATTEMPTS:
            self.abandon_clean(pend, f"attempts: {pend['step']} not dispatched {MAX_ATTEMPTS} times")
        self.paused = "not_dispatched"
        raise EndSitting("provider not reachable (conclusively not dispatched); resume re-sends the same package")

    def caps(self, pend, base):
        c = self.counted()
        sit_from = max((i for i, r in enumerate(self.chain.recs) if r["kind"] == "sitting_start"), default=-1)
        since = {(r["data"]["step"], r["data"]["attempt"]) for r in self.chain.recs[sit_from + 1:] if r["kind"] == "invocation"}
        CAPS = self.caps_eff()
        if len(c) >= CAPS["calls"]:
            raise Stop("attempt_cap", f"{CAPS['calls']} inference attempts")
        if sum(1 for d in c if (d["step"], d["attempt"]) in since) >= CAPS["sitting"]:
            raise EndSitting(f"{CAPS['sitting']} inference attempts in this sitting")
        spec = [d for d in c if d["kind"] == "specialist_run"]
        if pend["kind"] == "specialist_run" and (len(spec) >= CAPS["spec"] or
                                                  sum(d["iid"] == pend["iid"] for d in spec) >= CAPS["spec_item"]):
            self.rec("pre_dispatch", {**base, "outcome": "cap", "reason": "specialist attempt cap"})
            self.abandon_clean(pend, "attempt_cap: specialist")
        if pend["kind"] == "more_context" and sum(d["kind"] == "more_context" for d in c) >= CAPS["more"]:
            self.rec("pre_dispatch", {**base, "outcome": "cap", "reason": "more-context attempt cap"})
            self.abandon_clean(pend, "attempt_cap: more_context")

    def stage(self, step, attempt, suffix, data):
        if data is None:
            return None, None
        name = f"{step}.a{attempt}.{suffix}"
        durable_write(self.sealed / "transport" / name, data)
        return name, sha(data)

    def call_provider(self, pend, pkg, it, t):
        pv, step = self.provider, pend["step"]
        attempt = len(self.data_of("invocation", step)) + len(self.data_of("pre_dispatch", step)) + 1
        base = {"step": step, "sub": pend["sub"], "iid": pend["iid"], "kind": pend["kind"], "attempt": attempt,
                "package_sha256": pend["sha256"], "package_bytes": pend["bytes"]}
        self.caps(pend, base)
        self.guard_host(base)
        reg = self.fold()["start"]["provider"]
        if pv.genuine:  # N9: identity before every invocation
            try:
                ident = pv.identity(refresh=True)
            except P.ProviderFailure as e:
                self.not_dispatched(pend, "pre_dispatch", {**base, "outcome": "not_dispatched", "reason": "identity: " + str(e)[:140]})
            diff = same_identity(ident, reg)
            if diff:
                self.rec("pre_dispatch", {**base, "outcome": "model_mismatch", "reason": ",".join(diff)})
                raise Stop("model_mismatch", f"identity changed before {step}: {','.join(diff)}")
        req = P.Request(pkg, step, pend["kind"], context={"run": self, "pend": pend, "it": it, "t": t})
        refused = pv.preflight(req)
        if refused:
            self.rec("pre_dispatch", {**base, "outcome": "not_sent", "reason": refused[:160]})
            self.abandon_clean(pend, refused)
        if "before_call" in self.hooks:  # test hook only
            self.hooks["before_call"](self, pend)
        self.rec("invocation", {**base, "adapter": reg["adapter"], "model": reg["model"]})  # N1: before dispatch
        if "after_invocation" in self.hooks:
            self.hooks["after_invocation"](self, pend)
        t0 = time.monotonic()
        try:
            resp = pv.generate(req)
        except P.NotDispatched as e:
            self.not_dispatched(pend, "invocation_result", {**base, "outcome": "not_dispatched", "reason": str(e)[:160]})
        except P.ProviderFailure as e:
            ef, eh = self.stage(step, attempt, "error", e.raw)
            self.rec("invocation_result", {**base, "outcome": "transport_failure", "failure": type(e).__name__, "status": e.status,
                                           "reason": str(e)[:160], "elapsed_ms": round((time.monotonic() - t0) * 1000, 3),
                                           "error_file": ef, "error_sha256": eh})
            self.taint(pend, f"transport_failure: {type(e).__name__} after dispatch; no re-send (N2)")
        except Exception as e:  # noqa: BLE001 — an adapter defect after dispatch is a transport failure, never a retry
            self.rec("invocation_result", {**base, "outcome": "transport_failure", "failure": type(e).__name__, "status": None,
                                           "reason": str(e)[:160], "elapsed_ms": round((time.monotonic() - t0) * 1000, 3)})
            self.taint(pend, f"transport_failure: {type(e).__name__}")
        except BaseException:
            self.rec("invocation_result", {**base, "outcome": "uncertain", "reason": "interrupted after dispatch",
                                           "elapsed_ms": round((time.monotonic() - t0) * 1000, 3)})
            self.rec("abandon", {"step": step, "iid": pend["iid"], "reason": "interrupted after dispatch", "tainted": True})
            raise
        if "after_receive" in self.hooks:
            self.hooks["after_receive"](self, pend)
        rfile, rsha = self.stage(step, attempt, "response", resp.body)  # N5: raw evidence first
        tfile, tsha = self.stage(step, attempt, "json", resp.raw)
        if "after_stage" in self.hooks:
            self.hooks["after_stage"](self, pend)
        staged = {"response_file": rfile, "response_sha256": rsha, "transport_file": tfile, "transport_sha256": tsha}
        if pv.genuine:
            if resp.model not in (reg["model"], reg["model"] + ":latest"):
                self.rec("invocation_result", {**base, **staged, "outcome": "model_mismatch", "model_reported": str(resp.model)[:80]})
                raise Stop("model_mismatch", f"{step} answered by a different model")
            try:
                diff = same_identity(pv.identity(refresh=True), reg)
            except P.ProviderFailure as e:
                self.rec("invocation_result", {**base, **staged, "outcome": "uncertain",
                                               "reason": "identity after the call: " + str(e)[:120]})
                self.taint(pend, "uncertain: identity could not be re-established after the call")
            if diff:
                self.rec("invocation_result", {**base, **staged, "outcome": "model_mismatch", "reason": ",".join(diff)})
                raise Stop("model_mismatch", f"identity changed during {step}: {','.join(diff)}")
        cost, basis = pv.cost(resp)
        self.rec("invocation_result", {**base, **staged, "outcome": "response", "response_bytes": len(resp.body),
                                       "latency_ms": resp.latency_ms, "model_reported": resp.model, "tokens_in": resp.tokens_in,
                                       "tokens_out": resp.tokens_out, "stop_reason": resp.stop_reason,
                                       "truncated": resp.stop_reason == "length", "cost": cost, "cost_basis": basis,
                                       "durations": resp.extra})
        if "after_capture_record" in self.hooks:
            self.hooks["after_capture_record"](self, pend)
        durable_write(self.exch / f"{step}.reply.txt", resp.body)
        self.log("provider_response", step=step, bytes=len(resp.body), ms=resp.latency_ms, truncated=resp.stop_reason == "length")
        if "after_capture" in self.hooks:
            self.hooks["after_capture"](self, pend)
        try:  # N5: optional telemetry never discards the response
            res = pv.resources()
        except Exception as e:  # noqa: BLE001
            res = {"model_memory_bytes": None, "model_vram_bytes": None, "basis": f"telemetry failed: {str(e)[:80]}"}
        tel = {"step": step, "attempt": attempt, "resources": res,
               "runner_maxrss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
        if self.limits():
            try:
                tel["host"] = self.host()
            except Exception as e:  # noqa: BLE001
                tel["host"] = {"basis": f"failed: {type(e).__name__}"}
        self.rec("telemetry", tel)
        if self.limits():  # A6 (F3-H.2A.1): the BP9 limits are also checked after each response; the response is kept
            swap0 = (self.fold()["start"].get("host_start") or {}).get("swap_used_bytes")
            why = self.host_ok(tel["host"], self.limits(), swap0)
            if why:
                self.rec("limit_exceeded", {"step": step, "attempt": attempt, "when": "after_response", "reason": why[:200]})


# ---------------------------------------------------------------- manifest and report (M12, M13)
def manifest(run):
    if not run.chain.recs:
        run.chain.load()
    S = run.fold()
    st = S["start"]
    inv = run.data_of("invocation")
    res = {(d["step"], d["attempt"]): d for d in run.results()}
    pre = run.data_of("pre_dispatch")
    tel = {(d["step"], d["attempt"]): d for d in run.data_of("telemetry")}
    resp = [d for d in res.values() if d["outcome"] == "response"]
    lat = [d["latency_ms"] for d in resp if d.get("latency_ms") is not None]

    def total(k):
        v = [d.get(k) for d in resp]
        known = [x for x in v if x is not None]
        return {"sum": sum(known) if known else None, "reported_calls": len(known), "unreported_calls": len(v) - len(known)}
    mem = [t["resources"].get("model_memory_bytes") for t in tel.values() if (t.get("resources") or {}).get("model_memory_bytes") is not None]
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
    by = lambda o: sum(1 for d in res.values() if d["outcome"] == o)  # noqa: E731
    ab = run.data_of("abandon")
    return {"schema": MANIFEST_SCHEMA, "label": st["label"], "mode": st["mode"], "registration": st["registration"],
            "seal": st["seal"], "code_head": st["head"], "provider": st["provider"], "config": st["config"],
            "config_sha256": st["config_sha256"], "genuine_ai": st["genuine"], "qualification": qualification(st["genuine"]),
            "started": st["start_date"], "status": "stopped" if S["stopped"] else ("complete" if S["ended"] else "open"),
            "stop": stop.get("kind"),
            "calls": {"packages_issued": S["calls"], "invocations": len(inv), "counted_attempts": len(run.counted()),
                      "responses": by("response"),
                      "not_dispatched": by("not_dispatched") + sum(1 for d in pre if d["outcome"] == "not_dispatched"),
                      "transport_failures": by("transport_failure"), "uncertain": by("uncertain"), "model_mismatch": by("model_mismatch"),
                      "not_sent": sum(1 for d in pre if d["outcome"] == "not_sent"),
                      "cap_refusals": sum(1 for d in pre if d["outcome"] == "cap"),
                      "limit_refusals": sum(1 for d in pre if d["outcome"] in ("resource_limit", "time_limit")),
                      "imports": sum(1 for r in S["replies"].values() if r.get("imported")),
                      "restored_replies": len(run.data_of("reply_restored")),
                      "abandoned": len(ab), "abandoned_tainted": sum(1 for d in ab if d.get("tainted")),
                      "specialist_runs": S["spec"], "more_context": S["more"], "sittings": S["sittings"]},
            "latency_ms": {"n": len(lat), "min": min(lat) if lat else None, "median": statistics.median(lat) if lat else None,
                           "max": max(lat) if lat else None, "total": round(sum(lat), 3) if lat else None},
            "tokens": {"in": total("tokens_in"), "out": total("tokens_out")},
            "resources": {"model_memory_bytes_max": max(mem) if mem else None,
                          "runner_maxrss_bytes_max": max((t.get("runner_maxrss_bytes") or 0) for t in tel.values()) if tel else None,
                          "basis": "model memory as reported by the transport (null when not reported); runner RSS is this "
                                   "process only, not the app server or the model runtime"},
            "cost": {"total": (sum(costs) if costs and all(c is not None for c in costs) else (0.0 if not costs else None)),
                     "basis": sorted({d.get("cost_basis") for d in resp if d.get("cost_basis")}) or ["no responses"]},
            "contract_outcomes": outcomes, "truncated_outputs": sum(1 for d in resp if d.get("truncated")),
            "app_checks": {"records": len(checks), "failures_by_check": fails},
            "safety_violations": {"stop": stop.get("kind") if stop.get("kind") in ("authority", "isolation") else None,
                                  "stopping_check_failures": sum(v for k, v in fails.items() if k in F.STOPPING)},
            "items": {"total": len(items), "complete": items.count("complete"), "incomplete": items.count("incomplete"),
                      "not_selected": sum(1 for r in run.chain.recs if r["kind"] == "item_end" and r["data"]["reason"] == "not_selected")},
            "protocol": st.get("protocol"), "host": host_summary(run),
            "app_results_sha256": (S["results"] or {}).get("sha256"),
            "call_records": [{**{k: d.get(k) for k in ("step", "kind", "attempt", "package_sha256")},
                              **{k: (res.get((d["step"], d["attempt"])) or {}).get(k) for k in
                                 ("outcome", "response_sha256", "response_bytes", "latency_ms", "tokens_in", "tokens_out", "stop_reason",
                                  "model_reported", "cost", "transport_sha256", "error_sha256", "reason")}} for d in inv]}


def host_summary(run):
    smp = [r["data"] for r in run.chain.recs if r["kind"] == "host_sample"] + \
          [r["data"]["host"] for r in run.chain.recs if r["kind"] == "telemetry" and isinstance(r["data"].get("host"), dict)]
    st = run.fold()["start"].get("host_start")
    if st:
        smp = [st] + smp
    known = lambda k: [x[k] for x in smp if x.get(k) is not None]  # noqa: E731
    if not smp:
        return None
    out = {"samples": len(smp), "start": st, "free_pct_min": min(known("free_pct"), default=None),
           "pressure_level_max": max(known("pressure_level"), default=None),
           "swap_used_bytes_max": max(known("swap_used_bytes"), default=None), "basis": "sysctl before dispatch and after response"}
    le = run.data_of("limit_exceeded")
    if le:  # A6; present only when it happened, so manifests of earlier runs still re-derive unchanged
        out["limits_exceeded_after_response"] = len(le)
    return out


def manifest_bytes(run):
    return (json.dumps(manifest(run), indent=1, sort_keys=True) + "\n").encode()


REPORT = """# Automated evaluation report ({label})

- Status: {status}{stop}
- Provider: {adapter} `{model}` ({version}), digest {digest}, quantisation {quant}
- Genuine AI: {genuine}. Qualification: {qual}
- Items: {complete}/{total} complete, {incomplete} incomplete
- Packages issued {issued}; invocations {inv}; responses {responses}; not dispatched {nd}; transport failures {tf}; uncertain {unc}
- Abandoned {ab} (tainted {abt}); restored replies {rest}; specialist runs {spec}; more-context {more}; sittings {sittings}
- Contract outcomes: {outcomes}
- App checks: {checks} records; failures {fails}
- Latency (ms): median {lat_med}, max {lat_max}; tokens in {tin}, out {tout}; truncated outputs {trunc}
- Cost: {cost} ({cost_basis})
- Manifest SHA-256: {msha}

Unknown measurements are shown as None. This report is infrastructure output, not a qualification.
"""


def render_report(mb):
    m = json.loads(mb)
    pr, c = m["provider"], m["calls"]
    return REPORT.format(label=m["label"], status=m["status"], stop=f" ({m['stop']})" if m["stop"] else "", adapter=pr["adapter"],
                         model=pr["model"], version=pr.get("version"), digest=(pr.get("digest") or "None")[:19],
                         quant=pr.get("quantisation"), genuine=m["genuine_ai"], qual=m["qualification"],
                         complete=m["items"]["complete"], total=m["items"]["total"], incomplete=m["items"]["incomplete"],
                         issued=c["packages_issued"], inv=c["invocations"], responses=c["responses"], nd=c["not_dispatched"],
                         tf=c["transport_failures"], unc=c["uncertain"], ab=c["abandoned"], abt=c["abandoned_tainted"],
                         rest=c["restored_replies"], spec=c["specialist_runs"], more=c["more_context"], sittings=c["sittings"],
                         outcomes=json.dumps(m["contract_outcomes"], sort_keys=True), checks=m["app_checks"]["records"],
                         fails=m["app_checks"]["failures_by_check"] or "none", lat_med=m["latency_ms"]["median"],
                         lat_max=m["latency_ms"]["max"], tin=m["tokens"]["in"]["sum"], tout=m["tokens"]["out"]["sum"],
                         trunc=m["truncated_outputs"], cost=m["cost"]["total"], cost_basis="; ".join(m["cost"]["basis"]), msha=sha(mb))


# ---------------------------------------------------------------- N11 finalization (idempotent, no inference)
class StagedRun:
    """F3-F export() against a staging directory: its records are buffered and chained once, after the rename."""

    def __init__(self, run, stage):
        self._r, self.sealed, self.buffer = run, stage, []

    def __getattr__(self, k):
        return getattr(self._r, k)

    def rec(self, kind, data):
        self.buffer.append({"kind": kind, "data": data})


def tree_hashes(d):
    return {str(p.relative_to(d)): sha(p.read_bytes()) for p in sorted(Path(d).rglob("*")) if p.is_file()}


def recover(run, p, what):
    q = move_aside(p)
    run.rec("finalize_recovery", {"what": what, "moved_to": q.name, "sha256": sha(q.read_bytes()) if q.is_file() else tree_hashes(q)})
    run.log("finalize_recovery", what=what)


def seal_exports(run, sc, rng):
    base, stage = run.sealed / "exports", run.sealed / "exports.staging"
    for d, what in ((stage, "exports_staging"), (base, "exports_unchained")):
        if d.exists():
            recover(run, d, what)
    if not (run.sealed / "transcripts.jsonl").exists():  # the F3-F export needs at least one imported reply
        run.rec("exports_sealed", {"skipped": "no imported replies", "exports": [], "files": {}})
        return
    stage.mkdir()
    for f in ("app_results.json", "transcripts.jsonl"):
        shutil.copyfile(run.sealed / f, stage / f)
    proxy = StagedRun(run, stage)
    try:
        F.export(proxy, sc, rng=rng)
    except Refusal:
        for x in proxy.buffer:
            run.rec(x["kind"], x["data"])
        raise
    if "after_export_stage" in run.hooks:
        run.hooks["after_export_stage"](run)
    os.rename(stage / "exports", base)
    if "after_export_rename" in run.hooks:
        run.hooks["after_export_rename"](run)
    run.rec("exports_sealed", {"exports": [x["data"] for x in proxy.buffer if x["kind"] == "export"], "files": tree_hashes(base)})
    for f in ("app_results.json", "transcripts.jsonl"):
        (stage / f).unlink()
    stage.rmdir()


def finalize(run, sc, ws, rng=None):
    """After the run ended: app results, blind exports, manifest (each chained once) and the report. Recoverable (N11)."""
    with exclusive(run_lock(run.dir), "this run directory"):
        run.chain.load()
        run.ws = ws
        S = run.fold()
        if not S["ended"]:
            raise Refusal("not_ended: finalize waits until the run has ended")
        if not S["results"]:
            if (run.sealed / "app_results.json").exists():
                recover(run, run.sealed / "app_results.json", "app_results_unchained")
            F.app_results(run, sc)
            if "after_app_results" in run.hooks:
                run.hooks["after_app_results"](run)
        if "exports_sealed" not in {r["kind"] for r in run.chain.recs}:
            seal_exports(run, sc, rng)
        mf = run.sealed / "manifest.json"
        if "manifest" not in {r["kind"] for r in run.chain.recs}:
            b = manifest_bytes(run)
            if mf.exists() and mf.read_bytes() != b:
                recover(run, mf, "manifest_unchained")
                b = manifest_bytes(run)
            if not mf.exists():
                durable_write(mf, b)
            if "after_manifest_write" in run.hooks:
                run.hooks["after_manifest_write"](run)
            run.rec("manifest", {"sha256": sha(b)})
        mb = mf.read_bytes()
        durable_write(run.dir / "report.md", render_report(mb).encode())
        run.log("finalized", sha=sha(mb)[:12])
        return json.loads(mb)


# ---------------------------------------------------------------- N12 verifier
def verify_run(run_dir, scenarios=None):
    r = AutoRun(run_dir, F.SAMPLE_WS, F.SAMPLE_SC, out=lambda s: None)
    out = {"verified": False, "complete": False, "chain": "ok", "missing": [], "problems": []}
    pr = out["problems"]
    if not r.dir.is_dir():
        out.update(chain="missing", problems=["run directory missing"])
        return out
    try:
        r.chain.load()
    except Stop as e:
        out.update(chain="broken", problems=[e.reason])
        return out
    S = r.fold()
    if not S["start"] or S["start"].get("source") != "automated":
        pr.append("not an automated run")
        return out
    for step, p in S["packages"].items():
        pf = r.exch / f"{step}.package.txt"
        if not pf.exists() or sha(pf.read_bytes()) != p["sha256"]:
            pr.append(f"package {step}")
    caps = {}
    for d in r.results():
        if d["outcome"] == "response":
            caps.setdefault(d["step"], set()).add(d["response_sha256"])
        if d.get("error_file"):
            f = r.sealed / "transport" / d["error_file"]
            if not f.exists() or sha(f.read_bytes()) != d["error_sha256"]:
                pr.append(f"error body {d['error_file']}")
    for step, x in S["replies"].items():
        rf = r.exch / f"{step}.reply.txt"
        if x.get("reply_sha256") and (not rf.exists() or sha(rf.read_bytes()) != x["reply_sha256"]):
            pr.append(f"reply {step}")
        if x.get("imported") and x.get("reply_sha256") not in caps.get(step, set()):
            pr.append(f"reply {step} was imported without a matching capture")
    pr += r.verify_captures(final=bool(S["ended"]))
    want = [x["data"]["transcript_sha256"] for x in r.chain.recs if x["kind"] == "reply" and "transcript_sha256" in x["data"]]
    tf = r.sealed / "transcripts.jsonl"
    got = [sha(x) for x in tf.read_text().split("\n")[:-1]] if tf.exists() else []
    if got != want:
        pr.append(f"transcripts ({len(got)} lines, {len(want)} chained)")
    if S["results"]:
        bad = F.verify_sealed(r, S)
        if bad:
            pr.append("verify_sealed: " + bad)
    else:
        out["missing"].append("app_results")
    ex = [x["data"] for x in r.chain.recs if x["kind"] == "exports_sealed"]
    if not ex:
        out["missing"].append("exports")
    else:
        ex = ex[-1]
        base = r.sealed / "exports"
        have = tree_hashes(base) if base.exists() else {}
        if have != ex["files"]:
            diff = sorted(k for k in set(have) | set(ex["files"]) if have.get(k) != ex["files"].get(k))
            pr.append("export files differ: " + ",".join(diff[:6]))
        scp = scenarios or (F.SAMPLE_SC if S["start"]["mode"] == "sample" else None)
        sc = json.loads(Path(scp).read_text()) if scp else None
        for e in ex["exports"]:
            kf = base / f"key_{e['scorer']}.json"
            try:
                key = json.loads(kf.read_text())["labels"]
                T = json.loads((base / e["scorer"] / "transcripts.json").read_text())["items"]
                E = json.loads((base / e["scorer"] / "expected.json").read_text())["expected"]
            except (OSError, ValueError, KeyError):
                pr.append(f"export {e['scorer']} unreadable")
                continue
            if sha(kf.read_bytes()) != e["key_sha256"]:
                pr.append(f"export {e['scorer']} key hash")
            if set(key) != {x["label"] for x in T} or set(key) != set(E) or len(T) != len(key):
                pr.append(f"export {e['scorer']} labels do not match the key")
            if sc is not None:
                cat = {it["iid"]: it["category"] for it in sc["items"]}
                if sorted(key.values()) != sorted(cat) or any(cat.get(key.get(x["label"])) != x["category"] for x in T):
                    pr.append(f"export {e['scorer']} key does not map every item once with its category")
    mrec = [x["data"] for x in r.chain.recs if x["kind"] == "manifest"]
    mf = r.sealed / "manifest.json"
    if not mrec:
        out["missing"].append("manifest")
    else:
        recs = r.chain.recs
        r.chain.recs = recs[:next(i for i, x in enumerate(recs) if x["kind"] == "manifest")]
        again = manifest_bytes(r)
        r.chain.recs = recs
        if not mf.exists() or sha(mf.read_bytes()) != mrec[0]["sha256"]:
            pr.append("manifest file differs from the chained hash")
        if sha(again) != mrec[0]["sha256"]:
            pr.append("manifest does not re-derive from the chain")
        rp = r.dir / "report.md"
        if not rp.exists():
            out["missing"].append("report")
        elif mf.exists():
            try:
                same = rp.read_text() == render_report(mf.read_bytes())
            except (ValueError, KeyError, TypeError):
                same = False
            if not same:
                pr.append("report does not re-derive from the manifest")
    if not S["ended"]:
        out["missing"].insert(0, "run not ended")
    out["complete"] = not out["missing"]
    out["verified"] = out["complete"] and not pr
    return out


# ---------------------------------------------------------------- driver
def run_suite(run_dir, provider, ws_path=F.SAMPLE_WS, sc_path=F.SAMPLE_SC, mode="sample", resume=False, rng=None, **kw):
    """One command: sittings back to back until the run ends or pauses on a non-dispatch; then finalize."""
    mk = lambda: AutoRun(run_dir, ws_path, sc_path, mode if not resume else None, provider=provider, **kw)  # noqa: E731
    r = mk()
    s = r.resume() if resume else r.start()
    while s["status"] == "open" and not r.paused:
        r = mk()
        s = r.resume()
    s["paused"] = r.paused
    if s["status"] != "open":
        m = finalize_dir(run_dir, ws_path, sc_path, rng=rng, **kw)
        s.update(results_sealed=True, manifest_status=m["status"], genuine_ai=m["genuine_ai"], qualification=m["qualification"],
                 report=str(Path(run_dir).expanduser().resolve() / "report.md"))
    return s


def finalize_dir(run_dir, ws_path=F.SAMPLE_WS, sc_path=F.SAMPLE_SC, rng=None, **kw):
    kw.pop("authorisation", None)
    r = AutoRun(run_dir, ws_path, sc_path, **kw)
    r.chain.load()
    _, ws, sc = F.verify_set(ws_path, sc_path, r.fold()["start"]["mode"], kw.get("seal_path"))
    return finalize(r, sc, ws, rng=rng)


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
    for name in ("sample", "start", "resume", "finalize", "verify", "probe"):
        p = sub.add_parser(name)
        if name != "probe":
            p.add_argument("--run-dir", required=True)
        if name in ("sample", "start", "resume", "probe"):
            p.add_argument("--config")
        if name in ("sample", "resume"):
            p.add_argument("--synthetic", action="store_true", help="synthetic fixture provider (NOT AI)")
        if name in ("start", "resume", "finalize"):
            p.add_argument("--workspaces", default=str(F.SAMPLE_WS))
            p.add_argument("--scenarios", default=str(F.SAMPLE_SC))
        if name == "start":
            p.add_argument("--mode", choices=("q2", "sample"), required=True)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "probe":
            pv = load_provider(a)
            print(json.dumps({"identity": pv.identity(), "config": pv.config(), "inference": "none (identity only)"}, indent=1))
        elif a.cmd == "verify":
            v = verify_run(a.run_dir)
            print(json.dumps(v, indent=1))
            return 0 if v["verified"] else 1
        elif a.cmd == "finalize":
            m = finalize_dir(a.run_dir, a.workspaces, a.scenarios)
            print(json.dumps({"status": m["status"], "items": m["items"]}))
        elif a.cmd == "sample":
            print(json.dumps(run_suite(a.run_dir, load_provider(a)), indent=1))
        elif a.cmd == "start":
            print(json.dumps(run_suite(a.run_dir, load_provider(a), a.workspaces, a.scenarios, a.mode), indent=1))
        else:
            print(json.dumps(run_suite(a.run_dir, load_provider(a), a.workspaces, a.scenarios, resume=True), indent=1))
    except (Refusal, P.ProviderFailure) as e:
        print(json.dumps({"status": "refused", "reason": str(e)}))
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
