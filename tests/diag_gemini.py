"""W1f-E Part 4: bounded Gemini runtime diagnostics (docs/W1F_E_ACCEPTANCE.md Part 4). FICTIONAL data only.

At most three requests per model (G1 minimal text through the adapter, G2 representative Creative Partner context and G3
structured proposal through the unchanged app paths), with the founder's `gemini-eval.json` and only `model` and the
evaluation-only `timeout_s` changed. Diagnostics are NOT creative-quality evidence.

  python3 tests/diag_gemini.py --authorised        # live; only after founder approval
"""
import argparse
import json
import os
import shutil
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import eval_compare as cmp  # noqa: E402
from eval_w1f_b import SCENES, WS_X  # noqa: E402
from harness import Client, Server  # noqa: E402

from cw.runtime import Runtime, RuntimeFailed, RuntimeUnavailable, validate_config  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "evidence" / "w1f_e" / "diag"
MODELS = ("gemini-3.8-flash", "gemini-3.5-flash-lite")
MAX_PER_MODEL, MAX_TOKENS, PAUSE_S, EVAL_TIMEOUT_S = 3, 50_000, 25.0, 120
G1_MESSAGES = [{"role": "system", "content": "You are a test endpoint."},
               {"role": "user", "content": "Reply with the single word READY."}]
S1 = "Brainstorm six short-video ideas for this winter. No plan, just ideas."
SBP = "Propose a shot list for my three scenes: 2 shots per scene."
UNREADABLE = ("contains no JSON object", "not valid JSON", "different request id", "ops must be a list", "the reply exceeds")  # cw/proposals.py wording


class Stop(Exception):
    pass


def derive(base_cfg, model, timeout_s):
    cfg = {**base_cfg, "model": model, "timeout_s": timeout_s}
    validate_config(cfg, {})  # refuses non-fictional data with timeout_s, out-of-range values, unknown keys
    return cfg


class Diag:
    def __init__(self, base_cfg, out, real_dir, pause, timeout_s, env_extra=None):
        self.base_cfg, self.out, self.real_dir, self.pause, self.timeout_s = base_cfg, out, real_dir, pause, timeout_s
        self.env_extra = env_extra or {}
        self.records, self.tokens, self.sent = [], 0, 0

    def _wait(self):
        if self.sent:
            time.sleep(self.pause)

    def _count(self, rec, cfg):
        u = rec.get("usage") or {}
        proj = (cfg.get("max_output_tokens") or 2048) + 100 if rec["request"] == "G1" else cmp.projection(cfg)  # G1 context is tiny
        if rec["outcome"] == "ok":
            self.tokens += u.get("total_tokens") or ((u.get("tokens_in") or 0) + (u.get("tokens_out") or 0)) or proj
        else:
            self.tokens += proj
        if cmp.payment_stop({"error": rec.get("error")}) or "429" in (rec.get("error") or ""):
            raise Stop(f"{rec['model']} {rec['request']}: {rec.get('error')}")

    def _budget(self, cfg):
        if self.tokens + cmp.projection(cfg) > MAX_TOKENS:
            raise Stop(f"token budget: {self.tokens} counted; the next request could exceed {MAX_TOKENS}")

    def g1(self, model, cfg, data):
        self._budget(cfg)
        self._wait()
        (data / "runtime.json").write_text(json.dumps(cfg))
        rec = {"model": model, "request": "G1", "path": "adapter"}
        saved = {k: os.environ.get(k) for k in self.env_extra}  # tests only: the stub's key variable
        os.environ.update(self.env_extra)
        t0 = time.time()
        self.sent += 1
        try:
            r = Runtime(data).complete(G1_MESSAGES)
            rec.update(outcome="ok", reply=r["text"][:2000], usage=r["usage"], adapter_wall_s=r["wall_s"])
        except (RuntimeFailed, RuntimeUnavailable) as x:
            rec.update(outcome="failed", error=str(x))
        finally:
            for k, v in saved.items():
                os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        rec["wall_s"] = round(time.time() - t0, 2)
        rec["pass"] = rec["outcome"] == "ok" and bool((rec.get("reply") or "").strip())
        self.records.append(rec)
        self._count(rec, cfg)
        return rec["pass"]

    def app(self, model, cfg, data):
        """G2 and G3 through `python3 -m cw` on a fresh fictional data dir with this model's config."""
        (data / "runtime.json").write_text(json.dumps(cfg))
        saved = {k: os.environ.get(k) for k in self.env_extra}
        os.environ.update(self.env_extra)
        try:
            srv = Server(data)
        finally:
            for k, v in saved.items():
                os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        c = Client(srv)
        c.timeout = cmp.CLIENT_TIMEOUT_S
        try:
            c.login()
            X = c.call("POST", "/api/brands", WS_X)[1]["id"]
            ok = self._say(model, cfg, c, "G2", X, c.call("POST", f"/api/brands/{X}/conversations", {})[1]["id"],
                           {"text": S1, "assistance": "discuss"}, None)
            if not ok:
                return
            P = c.call("POST", f"/api/brands/{X}/projects", {"name": "Clay to coffee reel (fictional)"})[1]["id"]
            pl = c.call("POST", f"/api/brands/{X}/projects/{P}/planning/plans", {"from": "new"})[1]
            ct = pl["content"]
            ct["script"]["scenes"] = json.loads(json.dumps(SCENES))
            st, pl = c.call("PUT", f"/api/brands/{X}/projects/{P}/planning/plans/{pl['id']}",
                            {"revision": pl["revision"], "deliverables": pl["deliverables"], "content": ct})
            assert st == 200, pl
            cid = c.call("POST", f"/api/brands/{X}/conversations", {"project_id": P})[1]["id"]
            self._say(model, cfg, c, "G3", X, cid, {"text": SBP, "assistance": "propose", "task": "shot_list"}, P)
        finally:
            srv.stop()

    def _say(self, model, cfg, c, name, b, cid, body, project):
        self._budget(cfg)
        self._wait()
        rec = {"model": model, "request": name, "path": "app conversation" if name == "G2" else "app proposal"}
        t0 = time.time()
        self.sent += 1
        st, d = c.call("POST", f"/api/brands/{b}/conversations/{cid}/messages", body)
        rec["wall_s"] = round(time.time() - t0, 2)
        m = d["messages"][-1] if st == 201 else {"status": f"http {st}", "error": json.dumps(d)[:300]}
        rec.update(outcome="ok" if m.get("status") == "ok" else "failed", error=m.get("error"), reply=(m.get("text") or "")[:4000],
                   usage=m.get("usage"), context_bytes=m.get("context_bytes"))
        if name == "G3" and m.get("proposal_id"):
            p = c.call("GET", f"/api/brands/{b}/projects/{project}/proposals/{m['proposal_id']}")[1]
            rec.update(proposal_status=p.get("status"), proposal_errors=p.get("errors"))
        if name == "G2":
            rec["pass"] = rec["outcome"] == "ok"
        else:
            errs = " ".join(rec.get("proposal_errors") or [])
            rec["pass"] = rec["outcome"] == "ok" and rec.get("proposal_status") in ("proposed", "invalid") and \
                not any(w.lower() in errs.lower() for w in UNREADABLE)
        self.records.append(rec)
        self._count(rec, cfg)
        return rec["pass"]

    def run(self, models):
        stopped = None
        try:
            for model in models:
                cfg = derive(self.base_cfg, model, self.timeout_s)
                tmp = Path(tempfile.mkdtemp(prefix="cw-diag-"))
                try:
                    if self.g1(model, cfg, tmp):
                        d2 = tmp / "app"
                        d2.mkdir()
                        self.app(model, cfg, d2)
                finally:
                    shutil.rmtree(tmp, ignore_errors=True)
        except Stop as x:
            stopped = str(x)
        return stopped


def reading(recs):
    by = {}
    for r in recs:
        by.setdefault(r["model"], {})[r["request"]] = r
    out = {}
    for m, rs in by.items():
        g1 = rs.get("G1")
        if g1 and not g1["pass"]:
            err = g1.get("error") or ""
            out[m] = "unavailable" if ("503" in err or "timeout" in err or "unavailable" in err) else \
                     "incompatible" if "provider error 4" in err else "failed"
        elif all(rs.get(k, {}).get("pass") for k in ("G1", "G2", "G3")):
            slow = [k for k in ("G2", "G3") if rs[k]["wall_s"] > 60]
            out[m] = "operational for evaluation" + (f" (latency-bound: {', '.join(slow)} > 60 s)" if slow else "")
        else:
            out[m] = "partial: " + ", ".join(f"{k} {'pass' if r['pass'] else 'fail'}" for k, r in rs.items())
    return out


def main(argv=None, env_extra=None, clock=cmp.utc_now):
    ap = argparse.ArgumentParser()
    ap.add_argument("--authorised", action="store_true", help="the founder approved these live diagnostic requests")
    ap.add_argument("--base-config", default=str(Path.home() / ".config" / "content-warrior" / "gemini-eval.json"))
    ap.add_argument("--models", nargs="+", default=list(MODELS))
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--real-data-dir", default=str(cmp.REAL_DATA_DIR))
    ap.add_argument("--pause", type=float, default=PAUSE_S)
    ap.add_argument("--rerun-reason")
    a = ap.parse_args(argv)
    if not a.authorised:
        raise SystemExit("refusing: live diagnostics need the founder's approval (--authorised)")
    out = Path(a.out)
    ledger_f = out / "ledger.json"
    ledger = json.loads(ledger_f.read_text()) if ledger_f.exists() else {"runs": []}
    done = {m for r in ledger["runs"] for m in r["models"]}
    if set(a.models) & done and not a.rerun_reason:
        raise SystemExit(f"refusing: one diagnostic run per model ({sorted(set(a.models) & done)} already ran)")
    base_cfg = json.loads(Path(a.base_config).expanduser().read_text())
    if base_cfg.get("data") != "fictional_only":
        raise SystemExit('refusing: the base config must say "data": "fictional_only"')
    cmp.isolation_preflight(a.base_config, a.real_data_dir)
    before = cmp.snapshot(a.real_data_dir)
    stamp = clock().strftime("%Y%m%dT%H%M%SZ")
    d = Diag(base_cfg, out, a.real_data_dir, a.pause, EVAL_TIMEOUT_S, env_extra)
    stopped = d.run(a.models)
    unchanged = cmp.snapshot(a.real_data_dir) == before
    res = {"run": stamp, "models": a.models, "timeout_s": EVAL_TIMEOUT_S, "requests": d.sent, "tokens_counted": d.tokens,
           "stopped": stopped, "reading": reading(d.records), "real_data_dir_unchanged": unchanged,
           "rerun_reason": a.rerun_reason, "records": d.records,
           "note": "Diagnostics only: availability and compatibility, NOT creative quality."}
    run_dir = out / stamp
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "diagnostic.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
    ledger["runs"].append({k: res[k] for k in ("run", "models", "requests", "tokens_counted", "stopped", "reading")})
    ledger_f.write_text(json.dumps(ledger, indent=1))
    if not unchanged:
        raise SystemExit("FAILED isolation: the real data dir changed during the diagnostic")
    print(json.dumps({k: res[k] for k in ("run", "requests", "tokens_counted", "stopped", "reading")}))
    return res


if __name__ == "__main__":
    main()
