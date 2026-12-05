"""Bounded local inference session (experiment 007). Stdlib only.

One session = one analysis job:
  * the model is loaded once (an explicit, timed load request) and kept only for this job;
  * inputs are processed sequentially;
  * the context size is fixed per job (num_ctx) and recorded;
  * the model is unloaded in `finally` (keep_alive 0) when the job completes OR fails,
    and the unload is verified via /api/ps;
  * load time, prompt-eval time and generation time are recorded separately (Ollama durations);
  * system memory, swap, memory pressure, thermal notes and the runner's RSS are sampled
    before load, after load, after every call and after unload;
  * the job aborts (and still unloads) when a stop rule fires: wall-clock budget, per-call timeout,
    swap growth, low free memory, or a thermal warning.

The provider interface is just `generate(prompt, images) -> dict`; Ollama is the only backend
implemented. Nothing here is specific to a model family. Founder rule: never touch processes we
didn't start, so the Ollama server is read (ps/RSS) but never started, stopped or signalled.
"""
import json
import re
import subprocess
import time
import urllib.request

OLLAMA = "http://127.0.0.1:11434"
NS = 1e9


class StopRule(Exception):
    """A pre-registered resource/time stop condition fired. The job must stop."""


def _sh(cmd, timeout=10):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout
    except Exception as e:  # noqa: BLE001 - sampling must never crash the job
        return "ERR %r" % e


def sample_system():
    """Read-only system snapshot. Values in MB unless stated."""
    s = {"t": round(time.time(), 2)}
    m = re.search(r"used = ([\d.]+)M", _sh(["sysctl", "vm.swapusage"]))
    s["swap_used_mb"] = float(m.group(1)) if m else None
    m = re.search(r"free percentage: (\d+)%", _sh(["memory_pressure", "-Q"]))
    s["mem_free_pct"] = int(m.group(1)) if m else None
    vm = _sh(["vm_stat"])
    page = int(re.search(r"page size of (\d+)", vm).group(1)) if "page size" in vm else 16384
    for key, name in (("Pages wired down", "wired_mb"), ("Pages active", "active_mb"),
                      ("Pages free", "free_mb"), ("Pages occupied by compressor", "compressed_mb")):
        m = re.search(key + r":\s+(\d+)", vm)
        s[name] = round(int(m.group(1)) * page / 2**20) if m else None
    la = _sh(["sysctl", "-n", "vm.loadavg"]).split()
    s["loadavg_1m"] = float(la[1]) if len(la) > 1 else None  # recorded only; not a stop rule
    therm = _sh(["pmset", "-g", "therm"])
    s["thermal_warning"] = not ("No thermal warning level has been recorded" in therm
                                and "No performance warning level has been recorded" in therm)
    s["thermal_raw"] = " | ".join(l.strip() for l in therm.splitlines() if l.strip())[:300]
    # Model memory is NOT visible as process RSS (dry run: ollama RSS 13-19 MB with a 5.6 GB model on
    # the GPU). Use /api/ps `size_vram` (recorded at load) and wired memory from vm_stat instead.
    return s


def resolve_busy():
    """True if a DaVinci Resolve process is using substantial CPU (proxy for a render)."""
    for line in _sh(["ps", "-axo", "pcpu=,comm="]).splitlines():
        parts = line.split(None, 1)
        if len(parts) == 2 and "Resolve" in parts[1]:
            try:
                if float(parts[0]) > 30:
                    return True
            except ValueError:
                pass
    return False


def _post(path, body, timeout):
    req = urllib.request.Request(OLLAMA + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def _get(path, timeout=10):
    with urllib.request.urlopen(OLLAMA + path, timeout=timeout) as r:
        return json.load(r)


class Session:
    """Use as a context manager. See module docstring for the contract."""

    def __init__(self, model, num_ctx, num_predict, budget_s, call_timeout_s=180, max_load_swap_mb=4096,
                 max_swap_growth_mb=1024, min_mem_free_pct=10, options=None, keep_alive="15m"):
        self.model, self.num_ctx, self.num_predict = model, num_ctx, num_predict
        self.budget_s, self.call_timeout_s = budget_s, call_timeout_s
        # Two swap rules (harness check 2026-12-05: loading a 3.7 GB model displaced ~3 GB of other
        # apps into swap on this already-oversubscribed machine). Load displacement is a one-time
        # cost; growth after load means the job itself keeps the machine thrashing.
        self.max_load_swap_mb = max_load_swap_mb
        self.max_swap_growth_mb, self.min_mem_free_pct = max_swap_growth_mb, min_mem_free_pct
        # keep_alive is a safety net only: if this process dies, the server unloads within this
        # window even though `finally` never ran. Normal exit unloads immediately.
        self.keep_alive = keep_alive
        self.options = {"temperature": 0, "seed": 1, **(options or {})}
        self.log = {"model": model, "num_ctx": num_ctx, "num_predict": num_predict, "budget_s": budget_s,
                    "call_timeout_s": call_timeout_s, "options": self.options,
                    "stop_rules": {"max_load_swap_mb": max_load_swap_mb, "max_swap_growth_after_load_mb": max_swap_growth_mb, "min_mem_free_pct": min_mem_free_pct,
                                   "thermal_warning": "stop", "budget_s": budget_s},
                    "samples": [], "calls": [], "stopped": None}

    # -- lifecycle -------------------------------------------------------------------------
    def __enter__(self):
        if resolve_busy():
            raise StopRule("Resolve appears busy (CPU > 30 %); refusing to run concurrently")
        if _get("/api/ps").get("models"):
            raise StopRule("another model is already loaded on the server; refusing to add memory load")
        self.t0 = time.time()
        self._sample("before_load")
        try:
            self._load()
        except BaseException as e:
            # __exit__ is not called when __enter__ raises: unload here, then re-raise.
            self.__exit__(type(e), e, None)
            raise
        return self

    def _load(self):
        t = time.time()
        res = _post("/api/generate", {"model": self.model, "prompt": "", "keep_alive": self.keep_alive,
                                       "options": {"num_ctx": self.num_ctx}}, self.call_timeout_s)
        ps = _get("/api/ps").get("models", [])
        self.log["load"] = {"wall_s": round(time.time() - t, 2),
                            "load_duration_s": round(res.get("load_duration", 0) / NS, 2),
                            "ps": [{k: m.get(k) for k in ("name", "size", "size_vram", "context_length")} for m in ps]}
        self._sample("after_load")

    def __exit__(self, exc_type, exc, tb):
        if exc is not None and self.log["stopped"] is None:
            self.log["stopped"] = "%s: %s" % (type(exc).__name__, exc)
        t = time.time()
        try:
            _post("/api/generate", {"model": self.model, "prompt": "", "keep_alive": 0}, 60)
        except Exception as e:  # noqa: BLE001
            self.log["unload_error"] = repr(e)
        loaded = []
        for _ in range(20):  # verify the unload, up to ~10 s
            loaded = [m.get("name") for m in _get("/api/ps").get("models", [])]
            if self.model not in loaded:
                break
            time.sleep(0.5)
        self.log["unload"] = {"wall_s": round(time.time() - t, 2), "still_loaded": loaded}
        self._sample("after_unload")
        self.log["job_wall_s"] = round(time.time() - self.t0, 1)
        return exc_type is StopRule  # a fired stop rule is recorded, not re-raised

    # -- calls -----------------------------------------------------------------------------
    def generate(self, prompt, images=(), tag="", fmt="json", num_predict=None, extra=None):
        """One sequential call. Returns the call record; never retries."""
        if time.time() - self.t0 > self.budget_s:
            raise StopRule("job wall-clock budget %d s exceeded" % self.budget_s)
        body = {"model": self.model, "prompt": prompt, "images": list(images), "stream": False,
                "keep_alive": self.keep_alive,
                "options": {**self.options, "num_ctx": self.num_ctx, "num_predict": num_predict or self.num_predict}}
        if fmt:
            body["format"] = fmt
        body.update(extra or {})
        rec = {"tag": tag, "n_images": len(images)}
        t = time.time()
        try:
            res = _post("/api/generate", body, self.call_timeout_s)
            rec.update(raw=res.get("response", ""), thinking_chars=len(res.get("thinking") or ""),
                       done_reason=res.get("done_reason"), prompt_tokens=res.get("prompt_eval_count"),
                       output_tokens=res.get("eval_count"),
                       load_s=round(res.get("load_duration", 0) / NS, 2),
                       prompt_eval_s=round(res.get("prompt_eval_duration", 0) / NS, 2),
                       generate_s=round(res.get("eval_duration", 0) / NS, 2))
            if rec["prompt_tokens"] and rec["prompt_tokens"] >= self.num_ctx:
                rec["context_overflow"] = True
        except Exception as e:  # noqa: BLE001 - recorded failure, never retried silently
            rec["error"] = repr(e)
        rec["wall_s"] = round(time.time() - t, 2)
        self.log["calls"].append(rec)
        self._sample("after_call:%s" % tag)
        return rec

    # -- stop rules --------------------------------------------------------------------------
    def _sample(self, label):
        s = sample_system()
        s["label"] = label
        self.log["samples"].append(s)
        if label in ("before_load", "after_unload"):
            return
        sw = lambda lab: next((x["swap_used_mb"] for x in self.log["samples"] if x["label"] == lab), None)  # noqa: E731
        before, loaded = sw("before_load"), sw("after_load")
        if label == "after_load" and None not in (s["swap_used_mb"], before) \
                and s["swap_used_mb"] - before > self.max_load_swap_mb:
            raise StopRule("model load displaced %.0f MB into swap (> %d)" % (s["swap_used_mb"] - before, self.max_load_swap_mb))
        if label != "after_load" and None not in (s["swap_used_mb"], loaded) \
                and s["swap_used_mb"] - loaded > self.max_swap_growth_mb:
            raise StopRule("swap grew %.0f MB after load (> %d)" % (s["swap_used_mb"] - loaded, self.max_swap_growth_mb))
        if s["mem_free_pct"] is not None and s["mem_free_pct"] < self.min_mem_free_pct:
            raise StopRule("system memory free %d %% (< %d)" % (s["mem_free_pct"], self.min_mem_free_pct))
        if s["thermal_warning"]:
            raise StopRule("thermal/performance warning: " + s["thermal_raw"])


def summarise(log):
    """Deterministic resource summary for the results file."""
    calls = [c for c in log["calls"] if "error" not in c]
    smp = log["samples"]
    def rng(k):
        v = [s[k] for s in smp if s.get(k) is not None]
        return {"min": min(v), "max": max(v)} if v else None
    walls = sorted(c["wall_s"] for c in calls)
    return {"load_wall_s": log.get("load", {}).get("wall_s"), "model_ps": log.get("load", {}).get("ps"),
            "calls": len(log["calls"]), "call_errors": len(log["calls"]) - len(calls),
            "truncated": sum(c.get("done_reason") == "length" for c in calls),
            "per_call_load_s_max": max([c.get("load_s", 0) for c in calls] or [0]),
            "wall_s_median": walls[len(walls) // 2] if walls else None, "wall_s_max": walls[-1] if walls else None,
            "prompt_tokens_max": max([c.get("prompt_tokens") or 0 for c in calls] or [0]),
            "swap_used_mb": rng("swap_used_mb"),
            "load_swap_displacement_mb": _delta(smp, "before_load", "after_load"),
            "swap_growth_after_load_mb": _delta(smp, "after_load", None), "mem_free_pct": rng("mem_free_pct"),
            "wired_mb": rng("wired_mb"), "loadavg_1m": rng("loadavg_1m"), "compressed_mb": rng("compressed_mb"),
            "thermal_warning_seen": any(s.get("thermal_warning") for s in smp),
            "unload": log.get("unload"), "job_wall_s": log.get("job_wall_s"), "stopped": log.get("stopped")}


def _delta(smp, a, b):
    """swap(b) - swap(a); b None = the max over samples after `a` (excluding after_unload)."""
    v = {x["label"]: x["swap_used_mb"] for x in smp}
    if v.get(a) is None:
        return None
    if b:
        return None if v.get(b) is None else round(v[b] - v[a])
    after = [x["swap_used_mb"] for x in smp if x["label"].startswith("after_call") and x["swap_used_mb"] is not None]
    return round(max(after) - v[a]) if after else None
